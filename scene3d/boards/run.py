"""One round of boards for one preview level (see scene3d/boards/__init__.py)."""
from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

import numpy as np

from scene3d.checks import caption as cap_check
from scene3d.checks import feet as feet_check
from scene3d.checks import image as img_check
from scene3d.checks import matte as matte_check
from scene3d.checks import motion as motion_check
from scene3d.person import adlink, colour, composite, fit, media, stance
from scene3d.person.footage import cast_footage
from scene3d.preview import moments
from scene3d.preview.frames import board_rooms, hook_take_of, select_board_frames, select_piece_frames
from scene3d.render import masks, pipeline, relight
from scene3d.render.tools import ffmpeg_path
from scene3d.validate import moves
from scene3d.validate import registry as R
from scene3d.validate.document import validate_file
from scene3d.validate.edit import load_edit, load_words
from scene3d.validate.issues import ValidationFailed

from . import draw

BOARDS_SCHEMA = "clipforge.scene3d-boards"
# N4 renders at most 3 frames per take (registry): the board keeps the most telling ones.
PRIORITY = ("durante", "início", "fim do take", "último quadro", "gesto", "cabeça mais alta", "antes", "depois",
            "palavra em destaque", "meio", "legenda troca", "gancho")


def _rank(reason: str) -> int:
    reason = re.sub("«[^»]*»", "", reason)              # a caption that says «antes» is not a moment
    for i, word in enumerate(PRIORITY):
        if word in reason:
            return i
    return len(PRIORITY)


def limit_per_take(frames: list[dict], n: int) -> list[dict]:
    out = []
    for take in dict.fromkeys(f["board"] for f in frames):
        mine = [f for f in frames if f["board"] == take]
        keep = sorted(mine, key=lambda f: (_rank(f["reason"]), f["frame"]))[:n]
        out += sorted(keep, key=lambda f: f["frame"])
    return out


def _fit(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def light_event_active(events: list[dict], k: int) -> bool:
    """True while a flicker or blackout lasts, or while a light is off (until its "on")."""
    off = False
    for e in sorted(events, key=lambda e: e["frame"]):
        if e["frame"] > k:
            break
        if e["do"] in ("flicker", "blackout") and k < e["frame"] + (e["frames"] or 1):
            return True
        if e["do"] == "off":
            off = True
        elif e["do"] == "on":
            off = False
    return off


def graded_flags(raw: list[str], graded: list[str]) -> list[str]:
    """The exposure flags of a frame under the ad's colour, which is what the video shows; one the bare render
    does not have says so, because then it is the colour, not the light of the room, that has to give."""
    kinds = {f.split(" (")[0] for f in raw}
    return [f if f.split(" (")[0] in kinds else f"{f}, só com a cor do anúncio" for f in graded]


def _scene(document: Path, edit: Path | None):
    ed = load_edit(Path(edit).resolve()) if edit else None
    res = validate_file(Path(document), edit=ed)
    if not res.valid:
        raise ValidationFailed("documento de cena", res.issues)
    return res.resolved


def _unsafe(scene) -> list:
    zones = adlink.zones()
    return [rect for _, _, rect in zones.unsafe_rects(zones.destinations_of(scene.edit.destinations))]


def make_boards(document: Path, profile: str, out: Path, *, words: Path | None = None, edit: Path | None = None,
                matte: dict | None = None, before: Path | None = None, video: bool = False, cache: bool = True,
                queue: bool = True, blender=None, captions: Path | None = None, log=print) -> dict:
    t0 = time.monotonic()
    document, out = Path(document).resolve(), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    scene = _scene(document, edit)
    pid = R.canonical_profile(profile)
    if pid is None or R.PROFILES[pid]["engine"] is None:
        raise ValueError(f"perfil {profile!r}: as pranchas usam N1 a N6 (N0 é o lint; N7 é a entrega)")
    spec = R.PROFILES[pid]
    w = load_words(Path(words), scene.edit) if words else None
    rooms = board_rooms(scene, w)
    moments.enrich(rooms, scene, words=words, captions=captions, overrides=matte, log=log)
    board = select_board_frames(rooms, scene.fps, hook_take_of(scene), scene.scene_start_frame)
    piece = select_piece_frames(rooms, scene.fps, scene.scene_start_frame)
    if spec.get("perTake"):
        board = limit_per_take(board, spec["maxFrames"])
        kept = {f["frame"] for f in board}
        piece = [p for p in piece if p["frame"] in kept] or [next(f for f in board if f["board"] == b)
                                                            for b in dict.fromkeys(f["board"] for f in board)]
    wanted = sorted({f["frame"] for f in board} | {f["frame"] for f in piece})
    req = pipeline.Request(document=document, profile=pid, out_dir=out / "render", words=words, edit=edit,
                           queue=queue, cache=cache, log=log, matte=matte,
                           frames=wanted if spec["select"] == "frames" else None)
    manifest = pipeline.render(req, blender)
    # the rendered frames, at the profile's size
    if spec["select"] == "frames":
        frames = {f["frame"]: media.read_image(Path(f["file"])) for f in manifest["frames"]}
    else:
        frames = media.decode_indices(Path(manifest["mp4"]), [f - manifest["profile"]["range"][0] for f in wanted])
        frames = {f + manifest["profile"]["range"][0]: v for f, v in frames.items()}
    W = spec["width"]
    # the furniture in front of the person (props[].front): the levels from N3 on have its mask
    front = {rid: (masks.read(p, (W, spec["height"])), masks.read(p, (360, 640)))
             for rid, p in masks.of_manifest(manifest).items()}
    lights = relight.of_manifest(manifest)
    people = {cf.room: cf for cf in cast_footage(scene, matte) if cf.mode == "layer"}
    unsafe = _unsafe(scene)
    # the clay levels show neither the light nor the colour of the room, so the ad's grade says nothing there
    grade = None if spec["engine"] == "workbench" else colour.grade_of(scene.edit.path)
    by_room = {r.id: r for r in scene.rooms}
    report: dict = {"schema": BOARDS_SCHEMA, "version": 1, "document": str(document), "profile": pid,
                    "render": str(out / "render"), "mp4": manifest.get("mp4"), "grade": grade, "boards": {}, "piece": None,
                    "takes": {}, "frames": []}
    tiles_dir = out / "tiles" / pid
    tiles_dir.mkdir(parents=True, exist_ok=True)
    take_checks: dict = {}
    for room in scene.rooms:
        take = scene.edit.take(room.take) if room.take else None
        band = cap_check.caption_band(take)
        cf = people.get(room.id)
        entry = {"room": room.id, "take": room.take, "band": band, "person": None}
        if cf is not None and cf.footage is not None:
            f = cf.footage
            alphas = composite.output_alpha(f, list(range(room.frames)), (360, 640))
            planned = fit.planned(scene.data["camera"], cf)
            feet_hidden = room.id in front and feet_check.hidden(front[room.id][1], planned)
            if room.id in front:                         # what the counter covers is no head, neck or foot
                alphas = {k: a * (1 - front[room.id][1]) for k, a in alphas.items()}
            entry["person"] = {"fgr": str(f.fgr), "pha": str(f.pha), "origin": f.origin}
            body = fit.body_height(scene.data["camera"], cf)
            entry["captionFace"] = cap_check.caption_face(alphas, band, 360 / 1080, body) if band else None
            entry["heads"] = {k: cap_check.head_neck(a, 360 / 1080, body) for k, a in alphas.items()}
            entry["contact"] = composite.contact_of(scene, cf)
            followed, note = None, None
            if entry["contact"] and not feet_hidden and moves.holds_layer(scene.data["camera"]):
                followed, note = stance.follow(f, scene.data["camera"], cf.mark)
            still = alphas                               # the mark and the soles are those of the document's camera
            if f.zoom:
                still = composite.output_alpha(f, list(range(room.frames)), (360, 640), still=True)
            entry["feetShadow"] = feet_check.feet_shadow(
                still, None if feet_hidden else planned, cf.height, entry["contact"], composite.visible_floor(f, 640),
                stance.start_rows(followed, scene.data["camera"], cf.mark) if followed else None)
            if note:
                entry["feetShadow"]["flags"].append(note)
            if feet_hidden:
                entry["feetShadow"]["hidden"] = True
            entry["matteEdge"] = matte_check.edge_report(
                f, full_body=not feet_hidden and fit.feet_expected(scene.data["camera"], cf))
        elif cf is not None:
            entry["personMissing"] = cf.reason
        take_checks[room.id] = entry
    composed: dict = {}
    for fr in sorted(frames):
        room = next(r for r in scene.rooms if r.start_frame <= fr < r.end_frame)
        k = fr - room.start_frame
        base = frames[fr]
        cf = people.get(room.id)
        img = base
        if cf is not None and cf.footage is not None:
            img = composite.composite(base, cf.footage, k, contact=take_checks[room.id]["contact"],
                                      mask=front[room.id][0] if room.id in front else None,
                                      gain=_gain(lights, cf, k))
        composed[fr] = img
    plain, lit_rooms = composed, frames                  # as rendered; below, what the video will show
    if grade:
        order = sorted(frames)
        composed = dict(zip(order, colour.graded([plain[fr] for fr in order], grade)))
        lit_rooms = dict(zip(order, colour.graded([frames[fr] for fr in order], grade)))
    for fr in sorted(frames):
        media.write_png(tiles_dir / f"f{fr:06d}.png", composed[fr])
        if grade:
            media.write_png(tiles_dir / f"f{fr:06d}-sem-cor.png", plain[fr])
    # per-frame checks and the labelled tiles
    labelled: dict = {}
    for item in board + [p for p in piece if p["frame"] not in {b["frame"] for b in board}]:
        fr = item["frame"]
        room = by_room[item["room"]]
        tc = take_checks[room.id]
        k = fr - room.start_frame
        exp = img_check.exposure(frames[fr])
        # a light event of the document darkens the room on purpose: no exposure flag then
        planned = light_event_active(next(r for r in rooms if r["id"] == room.id)["events"], k)
        exp_ad = img_check.exposure(lit_rooms[fr]) if grade else None
        flags = [] if planned else graded_flags(exp["flags"], exp_ad["flags"]) if grade else list(exp["flags"])
        head = tc.get("heads", {}).get(k)
        hit = next((h for h in (tc.get("captionFace") or {}).get("hits", []) if h["frame"] == k), None)
        if hit:
            small = composite.output_alpha(people[room.id].footage, [k], (360, 640))[k]
            if room.id in front:
                small = small * (1 - front[room.id][1])
            hit["detector"] = cap_check.face_opinion(draw.resize(plain[fr], 360, 640), small, tc["band"])
            seen = hit["detector"]
            flags.append(f"legenda × cabeça: {'~' if hit['estimated'] else ''}{hit['px']} px"
                         + (", rosto confirma" if seen and seen["over"] else ", rosto livre" if seen else ""))
        tile = draw.guides(draw.resize(composed[fr], draw.TILE_W, draw.TILE_H), unsafe=unsafe, band=tc["band"],
                           head=head.box if head else None, estimated=bool(head and head.estimated))
        name = f"{item['board']} #{item['number']}" if item.get("number") else item["board"]
        lines = [f"{name} · quadro {fr} · {item['time']:.2f} s".replace(".", ",", 1),
                 _fit(item["reason"], 50)]
        if flags:
            lines.append(_fit("! " + "; ".join(flags), 50))
        labelled[fr] = (tile, lines)
        report["frames"].append({"frame": fr, "room": room.id, "take": room.take, "frameInTake": k,
                                 "board": item["board"], "number": item.get("number"), "time": item["time"],
                                 "reason": item["reason"], "exposure": exp, "exposureGraded": exp_ad, "flags": flags,
                                 "tile": str(tiles_dir / f"f{fr:06d}.png"),
                                 "plainTile": str(tiles_dir / f"f{fr:06d}{'-sem-cor' if grade else ''}.png")})
    note = ("composição aproximada" if people else "sala sem pessoa") + (
        " (com a cor do anúncio)" if grade else " (sem a cor do anúncio)")
    for take in dict.fromkeys(b["board"] for b in board):
        items = [labelled[b["frame"]] for b in board if b["board"] == take]
        path = draw.board(items, out / "boards" / f"{take}-{pid}.png",
                          f"{take} · {pid} {spec['label']} · {note}")
        report["boards"][take] = str(path)
    report["piece"] = str(draw.board([labelled[p["frame"]] for p in piece], out / "boards" / f"peca-{pid}.png",
                                     f"peça inteira · {pid} {spec['label']} · {note}", cols=6))
    if grade:
        pairs = []
        for p in piece:
            tile, lines = labelled[p["frame"]]
            pairs += [(draw.resize(plain[p["frame"]], draw.TILE_W, draw.TILE_H), [lines[0], "como o render saiu"]),
                      (draw.resize(composed[p["frame"]], draw.TILE_W, draw.TILE_H),
                       [lines[0], "com a cor do anúncio", *lines[2:]])]
        report["colour"] = str(draw.board(pairs, out / "boards" / f"cor-{pid}.png",
                                          f"sem × com a cor do anúncio · {pid} {spec['label']}", cols=4))
    # take-level findings
    for rid, tc in take_checks.items():
        cf_ = tc.get("captionFace")
        frames_k = [f for f in report["frames"] if f["room"] == rid]
        cont = None
        if tc["band"] is not None and frames_k:
            cont = cap_check.contrast([draw.resize(composed[f["frame"]], 1080 // 3, 1920 // 3) for f in frames_k],
                                      tc["band"])
        report["takes"][rid] = {
            "take": tc["take"], "person": tc["person"], "personMissing": tc.get("personMissing"),
            "captionBand": tc["band"], "captionContrast": cont,
            "captionFace": {"frames": cf_["frames"], "runs": cf_["runs"],
                            "estimated": sum(h["estimated"] for h in cf_["hits"]),
                            "detector": [{"frame": h["frame"], **(h["detector"] or {"over": None})}
                                         for h in cf_["hits"] if "detector" in h]} if cf_ else None,
            "feetShadow": tc.get("feetShadow"), "matteEdge": tc.get("matteEdge")}
    # video levels: flashes and static stretches over the whole MP4, and the MP4 with the guides
    if spec["select"] == "range":
        mp4 = Path(manifest["mp4"])
        n = manifest["frames"]
        grids = [motion_check.grid(fr) for fr in media.decode_range(mp4, 0, n, (270, 480))]
        report["motion"] = {"flash": motion_check.flashes(grids, scene.fps),
                            "static": motion_check.static_runs(grids, scene.fps, manifest["profile"]["range"][0])}
        if video:
            report["video"] = str(guides_video(scene, manifest, people, unsafe, out / "boards" / f"guias-{pid}.mp4", grade))
            if any(cf.footage is not None for cf in people.values()):
                report["cleanVideo"] = str(person_video(scene, manifest, people, out / "boards" / f"pessoa-{pid}.mp4",
                                                        grade=grade))
    if before:
        report["beforeAfter"] = before_after(Path(before), report, out / "boards" / "antes-depois")
    report["seconds"] = round(time.monotonic() - t0, 1)
    (out / f"boards-{pid}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str) + "\n",
                                            encoding="utf-8")
    return report


def _gain(lights: dict, cf, k: int):
    """The person's light in frame k of her room (cast[].relight), None when she does not follow it."""
    gains = lights.get((cf.room, cf.slot))
    return gains[k] if gains else None


def person_video(scene, manifest: dict, people: dict, dest: Path, chunk: int = 48, grade: str | None = None) -> Path:
    """The level's MP4 with the person over the room (composite.py), under the ad's `grade`, and nothing
    else. The file name carries the label: this is not the ad's plate (no punch-in or sharpening), and a
    clean video travels without its board."""
    W, H = manifest["profile"]["width"], manifest["profile"]["height"]
    first, n = manifest["profile"]["range"][0], manifest["frames"]
    front = {rid: masks.read(p, (W, H)) for rid, p in masks.of_manifest(manifest).items()}
    lights = relight.of_manifest(manifest)
    dest = dest.with_name(f"{dest.stem}-composicao-aproximada.mp4")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.stem}.part.mp4")
    enc = subprocess.Popen([ffmpeg_path(), "-hide_banner", "-nostats", "-v", "error", "-y", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(scene.fps), "-i", "-", "-i", manifest["mp4"],
                            "-map", "0:v", "-map", "1:a?", "-vf", colour.TO_PLATE + (f",{grade}" if grade else ""),
                            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:v",
                            "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy",
                            "-metadata", f"title=composição aproximada ({'com' if grade else 'sem'} a cor do anúncio)", str(tmp)],
                           stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for room in scene.rooms:
            a, b = max(first, room.start_frame), min(first + n, room.end_frame)
            cf = people.get(room.id)
            contact = composite.contact_of(scene, cf) if cf is not None else None
            for s in range(a, b, chunk):
                e = min(b, s + chunk)
                base = media.decode_range(Path(manifest["mp4"]), s - first, e - s, (W, H))
                ks = [f - room.start_frame for f in range(s, e)]
                layer = composite.person_frames(cf.footage, ks, W) if cf is not None and cf.footage is not None else None
                for k, img in zip(ks, base):
                    enc.stdin.write((composite.composite(img, cf.footage, k, layer, contact, front.get(room.id),
                                                          _gain(lights, cf, k))
                                     if layer else img).tobytes())
        _, err = enc.communicate()
    except BaseException:
        enc.kill()
        enc.communicate()
        tmp.unlink(missing_ok=True)
        raise
    if enc.returncode != 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"vídeo com a pessoa: {err.decode('utf-8', 'replace')[-400:]}")
    tmp.replace(dest)
    return dest


def guides_video(scene, manifest: dict, people: dict, unsafe: list, dest: Path, grade: str | None = None) -> Path:
    """The level's MP4 with the person composed (layer mode), under the ad's `grade`, and the guides burned
    in over it, for viewing."""
    W, H = manifest["profile"]["width"], manifest["profile"]["height"]
    overlay = np.zeros((H, W, 4), np.uint8)
    s = W / 1080.0
    for box in unsafe:
        x0, y0, x1, y1 = (int(round(v * s)) for v in box)
        overlay[max(0, y0):y1, max(0, x0):x1] = (*draw.UNSAFE, 40)
    tmp = dest.with_suffix(".guides.png")
    dest.parent.mkdir(parents=True, exist_ok=True)
    media.write_png(tmp, overlay)
    inputs = ["-i", manifest["mp4"]]
    graph = []
    last = "[0:v]"
    front = masks.of_manifest(manifest)
    lights = relight.of_manifest(manifest)
    raws = []
    first = manifest["profile"]["range"][0]
    i = 1
    for room in scene.rooms:
        cf = people.get(room.id)
        if cf is None or cf.footage is None:
            continue
        f = cf.footage
        x, y, w, h = composite.scaled_rect(f, W)
        a, b = max(first, room.start_frame), min(first + manifest["frames"], room.end_frame)
        if a >= b:
            continue
        k0 = a - room.start_frame
        start = f.index(k0)
        hold = max(0, (f.pad - f.lead) - k0)
        lv = f"lut=c0='clip((val-{f.alpha[0]})*255/{f.alpha[1] - f.alpha[0]},0,255)'," if f.alpha else ""
        inputs += ["-i", str(f.fgr), "-i", str(f.pha)]
        trim = f"trim=start_frame={start}:end_frame={start + (b - a) - hold},setpts=PTS-STARTPTS"
        pad = f",tpad=start={hold}:start_mode=clone" if hold else ""
        delay = f",setpts=PTS+{(a - first)}/{scene.fps}/TB"
        gains = [_gain(lights, cf, k) for k in range(k0, k0 + b - a)]
        colour = "null"
        if any(g and min(g) < 255 for g in gains):       # cast[].relight: one 2x2 frame of gains per frame
            raws.append(dest.with_suffix(f".luz{i}.rgb"))
            raws[-1].write_bytes(b"".join(bytes(g) * 4 for g in gains))
            inputs += ["-f", "rawvideo", "-pix_fmt", "rgb24", "-video_size", "2x2", "-framerate", str(scene.fps),
                       "-i", str(raws[-1])]
            graph.append(f"[{i + 2}:v]scale={w}:{h}:flags=neighbor,format=gbrp[g{i}]")
            colour = f"format=gbrp[n{i}];[n{i}][g{i}]blend=all_mode=multiply"
        graph.append(f"[{i}:v]{trim}{pad},scale={w}:{h},{colour},format=rgb24[c{i}];[{i + 1}:v]{trim}{pad},format=gray,{lv}"
                     f"scale={w}:{h}[a{i}];[c{i}][a{i}]alphamerge{delay}[p{i}]")
        if f.zoom:                                       # the push-in enlarges her, as in the ad's plate
            move = adlink.scene_move().LayerMove(scene.data["camera"], cf.mark, room.frames, k0)
            graph[-1] = graph[-1].removesuffix(f"{delay}[p{i}]") + (
                f",format=yuva444p,scale={f.shown[0]}:{f.shown[1]},{adlink.scene_move().full_frame(f.shown, f.x, f.y)},"
                f"{move.filter()},scale={W}:{H}{delay}[p{i}]")
            x = y = 0
        graph.append(f"{last}[p{i}]overlay=x={x}:y={y}:eof_action=pass[v{i}]")
        last = f"[v{i}]"
        i += 2 + (colour != "null")
        if room.id in front:
            # the room itself, cut by the mask, over the person of this take
            inputs += ["-loop", "1", "-framerate", str(scene.fps), "-t", f"{manifest['frames'] / scene.fps:.6f}",
                       "-i", str(front[room.id])]
            graph.append(f"[0:v]format=rgb24[r{i}];[{i}:v]scale={W}:{H}:flags=area,format=gray[m{i}];"
                         f"[r{i}][m{i}]alphamerge[f{i}];"
                         f"{last}[f{i}]overlay=0:0:enable='between(n,{a - first},{b - first - 1})'[v{i}]")
            last = f"[v{i}]"
            i += 1
    inputs += ["-i", str(tmp)]
    if grade:
        graph.append(f"{last}format=yuv420p,{grade}[cor]")
        last = "[cor]"
    graph.append(f"{last}[{i}:v]overlay=0:0,format=yuv420p[out]")
    run = subprocess.run([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-y", *inputs, "-filter_complex",
                          ";".join(graph), "-map", "[out]", "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                          str(dest)], capture_output=True, timeout=1800)
    for f in (tmp, *raws):
        f.unlink(missing_ok=True)
    if run.returncode != 0:
        raise RuntimeError(f"vídeo com guias: {run.stderr.decode('utf-8', 'replace')[-400:]}")
    return dest


def before_after(previous: Path, report: dict, folder: Path) -> list:
    """Side by side of the frames present in both rounds (same frame numbers). A round made under another
    grade, or before the boards had the ad's colour, is compared as rendered: the pair shows what changed in
    the room, never a change of colour."""
    prev = json.loads(previous.read_text(encoding="utf-8"))
    tile = "tile" if prev.get("grade") == report["grade"] else "plainTile"
    old = {f["frame"]: f for f in prev.get("frames", [])}
    out = []
    for f in report["frames"]:
        o = old.get(f["frame"])
        if not o:
            continue
        was = Path(o.get(tile, o["tile"]))
        if not was.is_file():
            continue
        a = draw.resize(media.read_image(was), draw.TILE_W, draw.TILE_H)
        b = draw.resize(media.read_image(Path(f[tile])), draw.TILE_W, draw.TILE_H)
        plain = " · sem a cor do anúncio" if tile == "plainTile" else ""
        p = draw.side_by_side(a, b, (f"antes ({prev.get('profile')}) quadro {f['frame']}{plain}",
                                     f"depois ({report['profile']}) quadro {f['frame']}{plain}"),
                              folder / f"{f['board']}-f{f['frame']:06d}.png")
        out.append(str(p))
    return out
