"""Where each cut-out person or picture of takes[].layers goes on the frame, and how big: the plan of one layer (its FFmpeg
inputs, its filters, its place in the cache key), made by layer_plans().

The ad (build.py) composes the plates with it and the 3D room (scene3d/person, by the door for_scene3d.py) reads the same plan to know
where the person stands, so there is one calculation. Nothing here imports build.py: the room needs the position of the
person, not the program that puts the ad together. The size a recording has once normalized is here too, because the
place of a layer is counted on it.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adcolor
import adlib
import contact_shadow
import scene_light
import scene_move
from media import media_cache, media_tools
from media.keys import input_key, tool_stamp

# v2 source normalization (contract clipforge.vertical-ad-edit v2): every raw file becomes a
# 1080-px-wide plate at the output fps BEFORE frame.scale/crop, so frame.scale means the same thing
# for a 1080x1920@30 take and a 2160x3840@60 one (the 4K60 Cygana take needed scale 0.65 in v1).
# Order: fps first (a 60 fps source is halved before any per-pixel work), then the downscale, then
# the HDR tonemap, which runs in float RGB and would cost 4x on a 4K plate. For a 1080-wide source
# the scale is a pass-through and fps only selects whole frames, so the pixels equal v1's.
# Rotation needs no filter: FFmpeg autorotates on decode (iPhone 1920x1080 at -90 deg -> 1080x1920).
NORMALIZE_WIDTH = 1080


def normalize_filters(fps: int) -> list[str]:
    return [f"fps={fps}", f"scale={NORMALIZE_WIDTH}:-2:flags=lanczos"]


def normalized_size(width: int, height: int) -> tuple[int, int]:
    """Size after normalize_filters for a decoded (rotation applied) width x height; -2 rounds the
    height to an even number the way the scale filter does."""
    h = int(round(height * NORMALIZE_WIDTH / width / 2.0)) * 2
    return NORMALIZE_WIDTH, h


def wants_tonemap(tonemap: str, hdr) -> bool:
    """`hdr` is a bool or a zero-argument callable (probing is skipped when tonemap is on/off)."""
    return tonemap == "on" or (tonemap == "auto" and (hdr() if callable(hdr) else hdr))


CONTACT_SHADOW_SCALE = 3             # the soft shadow is computed at 1/3 of the output frame and scaled up


def _smooth_edge(d: str, f: int) -> str:
    # smoothstep of the distance to an edge over `f` px (plate.py of 08/12: a hand leaving the iPhone
    # frame faded out instead of ending in a straight line)
    u = f"min(1,({d})/{f})"
    return f"pow({u},2)*(3-2*{u})"


def feather_edges(layer: dict, size: tuple[int, int], shown: tuple[int, int]) -> dict:
    """Feather px per edge of the layer's SOURCE frame (`size`). A number fades the edges that fall
    inside the output frame (x, y and the scaled size `shown`); an edge on or past the frame border
    is cut by the frame anyway. An object names the edges itself."""
    f = layer["feather"]
    if isinstance(f, dict):
        return dict(f)
    if not f:
        return {e: 0 for e in adlib.LAYER_FEATHER_EDGES}
    x, y = layer["x"], layer["y"]
    w, h = shown
    inside = {"left": x > 0, "right": x + w < adlib.OUTPUT_W, "top": y > 0, "bottom": y + h < adlib.OUTPUT_H}
    return {e: (f if inside[e] else 0) for e in adlib.LAYER_FEATHER_EDGES}


def feather_mask(edges: dict, size: tuple[int, int], fps: int, label: str) -> str | None:
    """A looped grey mask (one frame computed by geq, then repeated) that fades the given edges,
    or None when nothing is feathered."""
    w, h = size
    dist = {"left": "X", "right": "W-1-X", "top": "Y", "bottom": "H-1-Y"}
    terms = [_smooth_edge(dist[e], px) for e, px in edges.items() if px > 0]
    if not terms:
        return None
    return (f"color=c=white:s={w}x{h}:r={fps},format=gray,trim=end_frame=1,"
            f"geq=lum='255*{'*'.join(terms)}',loop=loop=-1:size=1:start=0[{label}]")


class LayerPlan:
    """How one takes[].layers entry enters a plate: its FFmpeg inputs (with placeholders for files
    that may not exist yet), the filter chain ending in [L<i>], and the identity used in the cache
    key (content ids, never paths). resolve() produces the files (an automatic matte runs here, only
    on a plate cache miss) and returns placeholder -> path."""

    def __init__(self, ed: adlib.Edit, k: adlib.Take, i: int, layer: dict, frames: int, lead: int, first_input: int,
                 contact: dict | None = None, light: "scene_light.PersonLight | None" = None,
                 move: "scene_move.LayerMove | None" = None):
        self.i, self.layer, self.fps = i, layer, ed.fps
        self.move = move                     # how she grows with the push-in of the room, or None
        self.contact = contact               # contact_shadow.settings of a person over a room, or None
        self.light = light                   # how lit the room leaves her, frame by frame, or None
        src = ed.sources[layer["source"]]
        if not src.path.is_file():
            raise FileNotFoundError(f"take {k.id}: layers[{i}].source {layer['source']}: {src.path} not found")
        self.src = src.path
        # first frame of the layer = the take's first plate frame (the intro lead of the first take
        # included); before the file start the first frame is held (tpad)
        s0 = layer["start"] - lead / ed.fps
        self.pad = max(0, math.ceil(-s0 * ed.fps - 1e-6))
        self.seek = s0 + self.pad / ed.fps
        self.frames = frames - self.pad
        if self.frames < 1:
            raise ValueError(f"take {k.id}: layers[{i}] começa antes do arquivo {src.id} pela duração inteira do trecho")
        probe = media_tools.probe_source(str(self.src))
        self.hdr = wants_tonemap(src.tonemap, probe["hdr"])
        self.colour = adcolor.layer(ed, src, self.hdr, f"cam{i}")
        self.matte = layer["matte"]
        self.folder = None
        if self.matte and self.matte != "auto":
            from media import matte as mattelib
            self.folder = mattelib.read_matte_folder(ed.rel(self.matte))
            info = self.folder["info"]
            if int(info["fps"]) != ed.fps:
                raise ValueError(f"take {k.id}: layers[{i}].matte tem {info['fps']} qps, o edit {ed.fps}")
            same = Path(str(info.get("source", ""))).resolve() == self.src.resolve() if info.get("source") else False
            if not same and info.get("sourceId") != media_cache.source_id(self.src):
                raise ValueError(f"take {k.id}: layers[{i}].matte foi recortado de {info.get('source')}, não de {self.src}")
            if (info.get("conversion") or "") != self.colour.convert:
                raise ValueError(f"take {k.id}: layers[{i}].matte foi feito com outra conversão da gravação, e a pessoa sairia com cor diferente "
                                 f"da tomada. Refaça a pasta com matte.py --edit {ed.path.name}, ou use \"matte\": \"auto\"")
            self.offset = int(round((self.seek - float(info["start"])) * ed.fps))
            if self.offset < 0 or self.offset + self.frames > int(info["frames"]):
                have = (float(info["start"]), float(info["start"]) + int(info["frames"]) / ed.fps)
                raise ValueError(f"take {k.id}: layers[{i}].matte cobre {have[0]:.2f}-{have[1]:.2f} s de {src.id}; "
                                 f"a camada pede {self.seek:.2f}-{self.seek + self.frames / ed.fps:.2f} s")
            self.size = (int(info.get("width") or 0), int(info.get("height") or 0))
            if not all(self.size):
                p = media_tools.probe_source(str(self.folder["fgr"]))
                self.size = (p["width"], p["height"])
        else:
            self.size = normalized_size(probe["width"], probe["height"])
        sc = layer["scale"]
        self.shown = (max(2, int(round(self.size[0] * sc / 2)) * 2), max(2, int(round(self.size[1] * sc / 2)) * 2))
        x, y = layer["x"], layer["y"]
        if x + self.shown[0] <= 0 or y + self.shown[1] <= 0:
            raise ValueError(f"take {k.id}: layers[{i}] em ({x}, {y}) com {self.shown[0]}x{self.shown[1]} px fica fora do quadro")
        self.first_input = first_input
        self.token = {"fgr": f"<layer{i}.fgr>", "pha": f"<layer{i}.pha>", "src": f"<layer{i}.source>",
                      "contact": f"<layer{i}.contact>", "light": f"<layer{i}.light>"}

    @property
    def at(self) -> tuple[int, int]:
        """Where [L<i>] goes on the frame: a layer that moves with the camera already fills it."""
        return (0, 0) if self.move else (self.layer["x"], self.layer["y"])

    @property
    def inputs(self) -> list[str]:
        if self.matte:
            return ["-i", self.token["fgr"], "-i", self.token["pha"], *(["-i", self.token["contact"]] if self.contact else []),
                    *(self.light.inputs(self.token["light"], self.fps) if self.light else [])]
        return ["-ss", f"{self.seek:.4f}", "-i", self.token["src"]]

    def chain(self) -> str:
        i, n, fps = self.i, self.frames, self.fps
        w, h = self.size
        tail = (f"tpad=start={self.pad}:start_mode=clone," if self.pad else "")
        mask = feather_mask(feather_edges(self.layer, self.size, self.shown), self.size, fps, f"lm{i}")
        scale = f"scale={self.shown[0]}:{self.shown[1]}:flags=lanczos"
        if not self.matte:
            src = (f"[{self.first_input}:v]{','.join(normalize_filters(fps))}"
                   f"{',' + self.colour.under if self.colour.under else ''},scale={w}:{h}:flags=lanczos,"
                   f"trim=end_frame={n},setpts=PTS-STARTPTS,{tail}format=yuv444p")
            if mask is None:
                return f"{src},{scale}[L{i}]"
            return f"{mask};{src}[ls{i}];[ls{i}][lm{i}]alphamerge,{scale}[L{i}]"
        cut = (f"trim=start_frame={self.offset}:end_frame={self.offset + n}," if self.folder else f"trim=end_frame={n},")
        f_in, p_in = self.first_input, self.first_input + 1
        parts = [f"[{f_in}:v]{cut}setpts=PTS-STARTPTS,{tail}format=yuv444p,scale={w}:{h}[l{'n' if self.light else 'f'}{i}]"]
        if self.light:
            parts.append(scene_light.chain(f"ln{i}", p_in + (2 if self.contact else 1), (w, h), f"lf{i}"))
        alpha = f"[{p_in}:v]{cut}setpts=PTS-STARTPTS,{tail}format=gray,scale={w}:{h}"
        if self.layer["alpha"]:
            lo, hi = self.layer["alpha"]
            alpha += f",lut=c0='clip((val-{lo})*255/{hi - lo},0,255)'"
        if mask is None:
            parts.append(f"{alpha}[la{i}]")
        else:
            parts += [mask, f"{alpha}[lp{i}]", f"[lp{i}][lm{i}]blend=all_mode=multiply:shortest=1[la{i}]"]
        move = (f",{scene_move.full_frame(self.shown, self.layer['x'], self.layer['y'])},{self.move.filter()}" if self.move else "")
        parts.append(f"[lf{i}][la{i}]alphamerge,format=yuva444p,{scale}{move}[L{i}]")
        return ";".join(parts)

    def contact_chain(self) -> str:
        """[S<i>]: the black layer of the contact shadow, in output coordinates and already padded."""
        i = self.i
        return (f"[{self.first_input + 2}:v]setpts=PTS-STARTPTS,format=gray,"
                f"scale={adlib.OUTPUT_W}:{adlib.OUTPUT_H}:flags=bicubic,split[sa{i}][sb{i}];"
                f"[sa{i}]lut=c0=0,format=yuv444p[sc{i}];[sc{i}][sb{i}]alphamerge,format=yuva444p"
                f"{',' + self.move.filter() if self.move else ''}[S{i}]")

    def contact_identity(self) -> list:
        """What decides the shadow's pixels: the matte, its place on the frame and the settings."""
        matte = self.matte_key()[1] if not self.folder else media_cache.source_id(self.folder["pha"])
        return ["contact", contact_shadow.VERSION, CONTACT_SHADOW_SCALE, matte, self.offset if self.folder else 0, self.frames,
                self.pad, self.shown, self.layer["x"], self.layer["y"], self.layer["alpha"], self.fps, self.contact,
                *([self.light.identity()] if self.light else [])]

    def contact_video(self, pha: Path) -> Path:
        """The shadow of every plate frame of the layer (grey, lossless), in the shared cache."""
        if self.light:
            self.light.check()
        key = input_key("contact-shadow", tool_stamp("ffmpeg"), self.contact_identity())
        cached = media_cache.entry("shadows", media_cache.source_id(self.src), key, ".mkv")
        if media_cache.has_file(cached):
            return cached
        s = CONTACT_SHADOW_SCALE
        w, h = adlib.OUTPUT_W // s, adlib.OUTPUT_H // s
        lw, lh = max(1, round(self.shown[0] / s)), max(1, round(self.shown[1] / s))
        x, y = round(self.layer["x"] / s), round(self.layer["y"] / s)
        start = self.offset if self.folder else 0
        xa, xb, ya, yb = max(0, x), min(w, x + lw), max(0, y), min(h, y + lh)
        tmp = media_cache.temp_for(cached)
        read = write = None
        try:
            read = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(pha), "-vf",
                                     f"trim=start_frame={start}:end_frame={start + self.frames},setpts=PTS-STARTPTS,"
                                     f"format=gray,scale={lw}:{lh}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                                    stdout=subprocess.PIPE)
            write = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}",
                                      "-r", str(self.fps), "-i", "-", "-c:v", "ffv1", "-pix_fmt", "gray", str(tmp)],
                                     stdin=subprocess.PIPE)
            for n in range(self.frames):
                raw = read.stdout.read(lw * lh)
                if len(raw) != lw * lh:
                    raise RuntimeError(f"recorte {pha}: {n} quadros lidos, esperados {self.frames}")
                a = np.frombuffer(raw, np.uint8).reshape(lh, lw).astype(np.float32)
                if self.layer["alpha"]:
                    lo, hi = self.layer["alpha"]
                    a = np.clip((a - lo) * 255.0 / (hi - lo), 0, 255)
                full = np.zeros((h, w), np.float32)
                if xa < xb and ya < yb:
                    full[ya:yb, xa:xb] = a[ya - y:yb - y, xa - x:xb - x] / 255.0
                dark = contact_shadow.shadow(full, **self.contact, floor=yb)
                if self.light:                                # no light, no shadow
                    dark = dark * scene_light.luma(self.light.gains[self.pad + n])
                img = (dark * 255 + 0.5).astype(np.uint8).tobytes()
                write.stdin.write(img * (1 + (self.pad if n == 0 else 0)))       # the first frame held, as in chain()
            write.stdin.close()
            if write.wait() != 0:
                raise RuntimeError("não consegui gravar a sombra de contato (ffmpeg)")
            return media_cache.publish(tmp, cached)
        finally:
            for p in (read, write):
                if p is not None:
                    if p.poll() is None:
                        p.kill()
                    p.wait()
                    for pipe in (p.stdin, p.stdout):
                        if pipe is not None:
                            try:
                                pipe.close()
                            except OSError:
                                pass                      # FFmpeg already gone: its error is the one raised
            tmp.unlink(missing_ok=True)

    def identity(self, k: adlib.Take) -> list:
        if not self.matte:
            return ["source", media_cache.source_id(self.src)]
        if self.folder:
            return ["folder", media_cache.source_id(self.folder["fgr"]), media_cache.source_id(self.folder["pha"])]
        return ["auto", self.matte_key()[1]]

    def matte_key(self) -> tuple:
        """matte.matte_key of an "auto" layer: the request resolve() makes."""
        from media import matte as mattelib
        return mattelib.matte_key(self.src, self.seek, self.frames, **self._matte_request())

    def _matte_request(self) -> dict:
        return {"fps": self.fps, "tonemap": self.hdr, "warmup": self.layer["warmup"],
                **({"convert": self.colour.convert} if self.colour.convert else {})}

    def resolve(self, folder: Path | None = None) -> dict:
        """`folder`: where the gains of the room's light are written. Without it (before the room is
        rendered, so nothing is measured yet) only what comes from the recording is made."""
        if not self.matte:
            return {self.token["src"]: str(self.src)}
        if self.folder:
            r = self.folder
        else:
            from media import matte as mattelib
            r = mattelib.matte_frames(self.src, self.seek, self.frames, **self._matte_request())
        files = {self.token["fgr"]: str(r["fgr"]), self.token["pha"]: str(r["pha"])}
        if self.contact and (folder or not self.light):
            files[self.token["contact"]] = str(self.contact_video(Path(r["pha"])))
        if self.light and folder:
            files[self.token["light"]] = str(self.light.write(folder / f"luz_{self.light.take}_{self.i}.rgb"))
        return files


def invented_layers(full: bool) -> list[LayerPlan]:
    """A picture and a cut-out person that exist nowhere, for base_stage.code_filters() to draw: a filter of the layers changed in the code is
    seen there. `full`: with everything a layer may have (feather, alpha, shadow, light, move, a held start), or with nothing. No file is
    opened, so __init__ stays out: an attribute that chain() starts to read has to be here too."""
    move, light = scene_move.LayerMove.__new__(scene_move.LayerMove), scene_light.PersonLight.__new__(scene_light.PersonLight)
    vars(move).update(frames=60, at=-5, gain=0.1)
    plans = []
    for i, matte in enumerate((None, "<folder>" if full else "auto")):
        p = LayerPlan.__new__(LayerPlan)
        placed = {"x": 40, "y": -30, "scale": 0.5, "feather": 24 if full else 0, "alpha": [20, 235] if full else None}
        vars(p).update(i=i, layer=placed, fps=30, frames=50, pad=10 if full else 0, seek=0.0, size=(1080, 1920), shown=(540, 960), matte=matte,
                       folder={"info": {}} if full and matte else None, offset=7, colour=adcolor.Colour("<under>" if full else "", ""), first_input=1 + i,
                       contact={"strength": 1} if full and matte else None, light=light if full and matte else None, move=move if full and matte else None,
                       token={name: f"<{name}>" for name in ("src", "fgr", "pha", "contact", "light")})
        plans.append(p)
    return plans


def take_contact_shadows(ed: adlib.Edit, k: adlib.Take) -> list[dict | None]:
    """contact_shadow.settings per takes[].layers entry. The switch is in the scene document of the room
    the take shows (`cast[].contactShadow`, docs/index.html#cenario-3d-pessoa): the n-th person of the
    take's room is its n-th layer with `matte`, as in scene3d/person/footage.py. Absent = no shadow, so
    the plates of the pieces made before the field keep their pixels and cache keys."""
    out: list[dict | None] = [None] * len(k.layers or [])
    src = ed.sources.get(k.video_source)
    if src is None or src.kind != "scene3d" or not any(layer["matte"] for layer in k.layers or []):
        return out
    document = src.scene3d["document"]
    try:
        rooms = json.loads(document.read_text(encoding="utf-8")).get("rooms") or []
        cast = next((r.get("cast") or [] for r in rooms if r.get("take") == k.id), [])
        people = [(p.get("mode", "layer"), p.get("contactShadow")) for p in cast]
    except (OSError, ValueError, AttributeError, TypeError):
        return out                                   # not a scene document: ensure_scene3d refuses it with the reason
    for i, (mode, value) in zip([i for i, layer in enumerate(k.layers) if layer["matte"]], people):
        if mode == "layer":
            out[i] = contact_shadow.settings(value, f"{document.name}: contactShadow do take {k.id}")
    return out


def lead_frames(ed: adlib.Edit, k: adlib.Take) -> int:
    """Frames of the intro before the take in its plate: only the first take has them."""
    return int(round(ed.lead * ed.fps)) if ed.takes and ed.takes[0].id == k.id else 0


def layer_plans(ed: adlib.Edit, k: adlib.Take, frames: int, lead: int) -> list[LayerPlan]:
    plans, nxt = [], 1                    # input 0 is the take's image
    contact = take_contact_shadows(ed, k)
    lights = scene_light.take_lights(ed, k, frames, lead)
    moves = scene_move.take_moves(ed, k, lead)
    for i, layer in enumerate(k.layers or []):
        plans.append(LayerPlan(ed, k, i, layer, frames, lead, nxt, contact[i], lights[i], moves[i]))
        nxt += 2 + bool(contact[i]) + bool(lights[i]) if layer["matte"] else 1
    return plans
