"""N0 geometric lint (docs/index.html#cenario-3d-lint): the camera projection of EVERY frame,
without rendering. Pixel 07/12 showed why every frame: the key-frame sheet saw +9 px, the full
render +86 px.

For each person (`cast[]`) of each room, a standing figure of the cast height (or the typical
height) on its floor mark is projected and checked against:

- the frame: the head inside the 1080x1920 frame, the person in front of the lens;
- the safe zones of the ad's destinations (the same rectangles as the ad, read from
  verticalad/scripts/comum/zones.py so there is one source of truth);
- the caption of the take: the caption band (edit.json `captions.style` / `takes[].caption`, or the
  template's y 1180 and 64 px) must keep MARGIN px from the head and the neck. The caption never
  sits over the head, the face or the neck.

Since F3 also, for the whole scene: the lateral dolly (the camera of every frame on its room's
path, scene3d.lint.dolly; the pillar cover of each cut, already enforced by the validator; the
image speed of the back wall behind the caption; a layer person, who gets no parallax) and the
flash rule forecast from the light events (scene3d.lint.flash, the animation engine's rule).
Since the 68-asset catalog also the printed text of catalog models near the camera
(scene3d.lint.text), and the box of every prop against the walls, the other props and the person
(scene3d.lint.collision).

These are warnings for the user to judge, never errors and never fixed in silence. The
figure is a planning model, not the recorded person: the alpha of the real cut-out replaces it in
the later levels (capface.py with the layer's matte).
"""
from __future__ import annotations

import importlib.util
import math
from dataclasses import dataclass, field
from pathlib import Path

from scene3d.builder import looks, plan
from scene3d.library import credits
from scene3d.validate import front, moves
from scene3d.validate import registry as R
from scene3d.validate.document import ResolvedScene

from . import collision, dolly, flash, text
from .projection import NEAR_M, camera_at

# Flash forecast (N0): relative luminance of a room with every light on. A planning figure, about a
# lit office in the F1 renders; the real frames are measured after the render.
PREDICT_LIT_LUMINANCE = 0.25
LOOK_POWER = {name: spec["power"] for name, spec in looks.LOOKS.items()}

# Body proportions of the planning figure, as fractions of its height (feet at 0).
CHIN = 0.87              # the head is about 13% of the height
SHOULDER = 0.82          # bottom of the neck
HEAD_WIDTH = 0.095
NECK_WIDTH = 0.07
# Distance kept between caption and head/neck, as capface.MARGIN of the vertical ad (a test keeps
# the two equal).
MARGIN = 12
# The caption is centred and its width depends on the words; the lint assumes the widest
# caption the safe area allows, which is the conservative choice for the head check.
CAPTION_X = (120, 960)
CAPTION_LINE = 1.3       # line box height / font size (pill and outline included)

# Strip of the front counter's top above which the body behind it gives the cut away. The proof of 19/12/2026
# (0.74 m of top, lens at 1.35 m) left 85 px of trousers and read as wrong; a 0.5 m top seen from 1.2 m leaves 30.
TOP_STRIP_WARN_PX = 40
_ZONES = None


def zones_module():
    """The vertical ad's zones.py, loaded by path (the ad's scripts are not a package)."""
    global _ZONES
    if _ZONES is None:
        path = Path(__file__).resolve().parents[2] / "verticalad" / "scripts" / "comum" / "zones.py"
        if not path.is_file():
            raise FileNotFoundError(f"zones.py do anúncio vertical não encontrado em {path}")
        spec = importlib.util.spec_from_file_location("scene3d_va_zones", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _ZONES = mod
    return _ZONES


@dataclass
class PersonBoxes:
    head: tuple[float, float, float, float] | None      # x0, y0, x1, y1 in output pixels
    neck: tuple[float, float, float, float] | None
    behind: bool


def _box(points, cam, w, h):
    proj = [cam.project(p, w, h) for p in points]
    if any(d <= NEAR_M for _, _, d in proj):
        return None, True
    us = [u for u, _, _ in proj]
    vs = [v for _, v, _ in proj]
    return (min(us), min(vs), max(us), max(vs)), False


def person_boxes(mark, height: float, cam, w: int, h: int) -> PersonBoxes:
    x, y, z = mark
    hw, nw = HEAD_WIDTH * height / 2, NECK_WIDTH * height / 2
    top, chin, shoulder = y + height, y + CHIN * height, y + SHOULDER * height
    head, b1 = _box([(x - hw, top, z), (x + hw, top, z), (x - hw, chin, z), (x + hw, chin, z)], cam, w, h)
    neck, b2 = _box([(x - nw, chin, z), (x + nw, chin, z), (x - nw, shoulder, z), (x + nw, shoulder, z)], cam, w, h)
    return PersonBoxes(head, neck, b1 or b2)


def _union(a, b):
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def _gap(a, b) -> float:
    """Distance between two boxes; negative = overlap depth."""
    dx = max(b[0] - a[2], a[0] - b[2])
    dy = max(b[1] - a[3], a[1] - b[3])
    return max(dx, dy)


@dataclass
class Finding:
    code: str
    room: str
    take: str | None
    slot: str
    first: int                 # scene frame
    last: int
    px: int = 0
    detail: str = ""
    where: str = ""            # "<destination>/<zone>" for person.head_unsafe


@dataclass
class LintReport:
    fps: int
    total_frames: int
    scene_start_frame: int
    checks: list[tuple[str, str, str]] = field(default_factory=list)   # (name, "ok"|"aviso", detail)
    findings: list[Finding] = field(default_factory=list)

    def lines(self) -> list[str]:
        out = [f"N0 lint geométrico: {self.total_frames} quadros ({self.total_frames / self.fps:.2f} s), "
               "todos projetados"]
        for name, status, detail in self.checks:
            out.append(f"[{status}] {name}" + (f": {detail}" if detail else ""))
        return out


MESSAGES = {
    **collision.MESSAGES,
    "person.behind_camera": "a pessoa fica atrás da câmera",
    "person.out_of_frame": "a cabeça da pessoa fica fora do quadro",
    "person.head_cut": "o quadro corta a cabeça da pessoa",
    "person.head_unsafe": "cabeça ou pescoço na área coberta",
    "caption.over_head": "a legenda encosta na cabeça ou no pescoço",
    "camera.speed_high": "a câmera anda rápido atrás da legenda e pode atrapalhar a leitura",
    "person.enlarged": "a pessoa aparece maior do que foi gravada e pode perder nitidez: diminua travel, afaste a marca "
                       "ou grave com ela maior no quadro",
    "asset.credit_required": credits.CREDIT_MESSAGE,
    "person.top_strip": ("o corpo aparece por cima do tampo do móvel da frente, entre a borda de trás e a da frente: "
                         "use tampo mais raso (0,40 a 0,60 m), câmera mais baixa (1,0 a 1,2 m) ou, na gravação, uma "
                         "mesa coberta com o pano do fundo, 1 a 2 cm mais alta que o tampo"),
    "cast.layer_on_dolly": ("a pessoa em camada não tem paralaxe no deslize e fica na frente da pilastra "
                            "(o cartão, que passa atrás dela, é da F4)"),
    "cast.layer_on_move": "a pessoa em camada fica parada enquanto a sala se move atrás dela, e não projeta sombra; "
                          "na órbita, ponha o eixo na marca dela, senão o chão corre sob os pés",
    "cast.feet_slide": "o chão corre sob os pés da pessoa: ponha o eixo da órbita na marca dela (pivot no z da marca, "
                       "x no x dela)",
    "flash.too_many": "mais de 3 flashes em 1 s pelos eventos de luz (WCAG 2.3.1)",
    "flash.screen": "o vídeo da tela pisca mais de 3 vezes em 1 s numa área que conta (WCAG 2.3.1)",
    "prop.text_legible": "o texto impresso no objeto pode ficar legível perto da câmera",
}


def _runs(per_frame: dict[tuple, list[tuple[int, int, str]]]) -> list[tuple[tuple, int, int, int, str]]:
    """{key: [(frame, px, detail), ...]} -> runs of consecutive frames (key, first, last, max px, detail)."""
    out = []
    for key, hits in per_frame.items():
        hits.sort()
        start = prev = hits[0][0]
        best, detail = hits[0][1], hits[0][2]
        for f, px, d in hits[1:]:
            if f != prev + 1:
                out.append((key, start, prev, best, detail))
                start, best, detail = f, px, d
            elif px > best:
                best, detail = px, d
            prev = f
        out.append((key, start, prev, best, detail))
    return out


def lint_scene(scene: ResolvedScene, words: dict | None = None) -> LintReport:
    """`words` (edit.load_words) resolves the events anchored to a word for the flash forecast;
    without it those rooms are listed as not forecast."""
    zones = zones_module()
    w, h = R.FRAME["width"], R.FRAME["height"]
    dests = zones.destinations_of(scene.edit.destinations)
    unsafe = zones.unsafe_rects(dests)
    report = LintReport(scene.fps, scene.total_frames, scene.scene_start_frame)
    report.checks.append(("validação", "ok", "schema, referências, licença aceita (CC0 ou CC BY), tempo e memória de vídeo"))
    camera = scene.data["camera"]
    paths = dolly.scene_paths(scene)
    if paths:
        _lint_dolly(scene, paths, report)
    if moves.is_move(camera):
        _lint_move(scene, report)
    _lint_flash(scene, words, report)
    _lint_text(scene, paths, report)
    _lint_boxes(scene, paths, report)
    _lint_front(scene, report)
    _lint_enlarged(scene, report)
    _lint_credit(scene, report)
    for room in scene.rooms:
        cast = room.data.get("cast", [])
        if not cast:
            report.checks.append((f"sala {room.id}", "ok", "sem pessoa: nada a projetar"))
            continue
        take = scene.edit.take(room.take) if room.take else None
        cap = None
        if take is not None and not take.caption_hidden and take.has_words:
            half = take.caption_size * CAPTION_LINE / 2
            cap = (CAPTION_X[0], take.caption_y - half, CAPTION_X[1], take.caption_y + half)
        for person in cast:
            slot = person["slot"]
            height = float(person.get("height", R.TYPICAL_PERSON_HEIGHT_M))
            hits: dict[tuple, list] = {}
            for i in range(room.frames):
                cam = camera_at(camera, i, room.frames, path=paths.get(room.id))
                b = person_boxes(person["mark"], height, cam, w, h)
                f = room.start_frame + i
                if b.behind:
                    hits.setdefault(("person.behind_camera",), []).append((f, 0, ""))
                    continue
                head = b.head
                inside_x = min(head[2], w) - max(head[0], 0)
                inside_y = min(head[3], h) - max(head[1], 0)
                if inside_x <= 0 or inside_y <= 0:
                    hits.setdefault(("person.out_of_frame",), []).append((f, 0, ""))
                    continue
                if head[0] < 0 or head[1] < 0 or head[2] > w or head[3] > h:
                    cut = int(math.ceil(max(-head[0], -head[1], head[2] - w, head[3] - h)))
                    hits.setdefault(("person.head_cut",), []).append((f, cut, f"{cut} px fora"))
                hn = _union(head, b.neck)
                for dest, zone, rect in unsafe:
                    pen = zones.penetration(hn, rect)
                    if pen > zones.TOLERANCE:
                        hits.setdefault(("person.head_unsafe", dest, zone), []).append(
                            (f, pen, f"{zones.DESTINATIONS[dest]['label']} {zone}: {pen} px"))
                if cap is not None:
                    g = _gap(cap, hn)
                    if g < MARGIN:
                        over = int(math.ceil(MARGIN - g))
                        hits.setdefault(("caption.over_head",), []).append(
                            (f, over, f"legenda y {take.caption_y:.0f}, cabeça e pescoço y {hn[1]:.0f}-{hn[3]:.0f}"))
            runs = _runs(hits) if hits else []
            for key, first, last, px, detail in runs:
                where = f"{key[1]}/{key[2]}" if len(key) == 3 else ""
                report.findings.append(Finding(key[0], room.id, room.take, slot, first, last, px, detail, where))
            codes = {k[0] for k in hits}
            label = f"sala {room.id}, {slot}"
            report.checks.append((f"{label}: pessoa no quadro", "aviso" if codes & {
                "person.behind_camera", "person.out_of_frame", "person.head_cut"} else "ok", ""))
            report.checks.append((f"{label}: área segura", "aviso" if "person.head_unsafe" in codes else "ok",
                                  ", ".join(dests)))
            if cap is None:
                report.checks.append((f"{label}: legenda × cabeça e pescoço", "ok", "take sem legenda"))
            else:
                report.checks.append((f"{label}: legenda × cabeça e pescoço",
                                      "aviso" if "caption.over_head" in codes else "ok", ""))
    for fd in report.findings:
        t0 = (scene.scene_start_frame + fd.first) / scene.fps
        t1 = (scene.scene_start_frame + fd.last + 1) / scene.fps
        who = f"sala {fd.room}, {fd.slot}" if fd.slot else f"sala {fd.room}"
        report.checks.append((f"aviso {fd.code}", "aviso",
                              f"{who}, quadros {fd.first}-{fd.last} da cena "
                              f"({t0:.2f}-{t1:.2f} s do anúncio): {MESSAGES[fd.code]}"
                              + (f" ({fd.detail})" if fd.detail else "")))
    return report


def _lint_dolly(scene: ResolvedScene, paths: dict, report: LintReport) -> None:
    """Lateral dolly (F3): the pillar cover of each cut (already a hard rule of the validator, so
    here it is the N0 checklist line with the numbers), the image speed of the back wall behind the
    caption (warning) and a person in layer mode, who neither gets parallax nor passes behind
    the pillar (warning: the dolly is for the card, F4)."""
    camera = scene.data["camera"]
    ordered = [paths[r.id] for r in scene.rooms]
    for cut in dolly.cuts(camera, ordered):
        report.checks.append((f"pilastra {cut.left} → {cut.right}", "ok",
                              f"cobre {cut.cover_before} + {cut.cover_after} quadros em volta do corte "
                              f"(mínimo {R.PILLAR_MIN_COVER_FRAMES}, {R.PILLAR_MIN_SIDE_FRAMES} de cada lado)"))
    for room in scene.rooms:
        pth = paths[room.id]
        depth = float(camera["distance"]) + float(room.data["size"][1])
        hits = []
        for k in range(room.frames):
            px = dolly.image_speed_px(camera, pth, k, depth)
            if px > R.DOLLY_SPEED_WARN_PX:
                # milli-pixels so _runs keeps the detail of the true peak of each run
                hits.append((room.start_frame + k, int(px * 1000), f"até {px:.1f} px/quadro na parede do fundo"))
        for key, first, last, mpx, detail in _runs({("camera.speed_high",): hits} if hits else {}):
            report.findings.append(Finding(key[0], room.id, room.take, "", first, last,
                                           int(math.ceil(mpx / 1000)), detail))
        peak = max(dolly.image_speed_px(camera, pth, k, depth) for k in range(room.frames))
        report.checks.append((f"sala {room.id}: velocidade do deslize", "aviso" if hits else "ok",
                              f"até {peak:.1f} px/quadro na parede do fundo (aviso acima de "
                              f"{R.DOLLY_SPEED_WARN_PX:g})"))
        for person in room.data.get("cast", []):
            if person.get("mode") == "layer":
                report.findings.append(Finding("cast.layer_on_dolly", room.id, room.take, person["slot"],
                                               room.start_frame, room.end_frame - 1))


def _lint_move(scene: ResolvedScene, report: LintReport) -> None:
    """Push-in and orbit (validate/moves.py): the dolly's speed limit on the back wall behind the caption,
    and a person in layer mode, who grows with the room in the push-in and stays still in the orbit."""
    camera = scene.data["camera"]
    for room in scene.rooms:
        speed = [moves.image_speed_px(camera, k, room.frames, float(room.data["size"][1])) for k in range(room.frames)]
        hits = [(room.start_frame + k, int(px * 1000), f"até {px:.1f} px/quadro na parede do fundo")
                for k, px in enumerate(speed) if px > R.DOLLY_SPEED_WARN_PX]
        for key, first, last, mpx, detail in _runs({("camera.speed_high",): hits} if hits else {}):
            report.findings.append(Finding(key[0], room.id, room.take, "", first, last, int(math.ceil(mpx / 1000)), detail))
        report.checks.append((f"sala {room.id}: velocidade da câmera", "aviso" if hits else "ok",
                              f"até {max(speed):.1f} px/quadro na parede do fundo (aviso acima de {R.DOLLY_SPEED_WARN_PX:g})"))
        for person in room.data.get("cast", []):
            if person.get("mode") == "layer" and moves.holds_layer(camera):
                grows = moves.layer_zoom(camera, person["mark"], room.frames)[-1]
                report.checks.append((f"sala {room.id}, {person['slot']}: pessoa na aproximação", "ok",
                                      f"a camada cresce com a sala, até {(grows - 1) * 100:.0f}%"))
            elif person.get("mode") == "layer":
                report.findings.append(Finding("cast.layer_on_move", room.id, room.take, person["slot"],
                                               room.start_frame, room.end_frame - 1))
                slide = moves.feet_slide_px(camera, person["mark"], room.frames)
                if slide > R.FEET_SLIDE_WARN_PX and moves.feet_seen(
                        camera, person["mark"], room.frames):
                    report.findings.append(Finding("cast.feet_slide", room.id, room.take, person["slot"],
                                                   room.start_frame, room.end_frame - 1, int(math.ceil(slide)),
                                                   f"{slide:.0f} px durante a sala (aviso acima de {R.FEET_SLIDE_WARN_PX:g})"))


def predicted_luminance(scene: ResolvedScene, room, words: dict | None) -> list[float] | None:
    """Forecast of the relative luminance of every frame of a room, from its light events: a room
    with every light on is PREDICT_LIT_LUMINANCE, its lights dim it by builder.plan.light_factor and a
    blackout frame is 0. A planning figure for the N0 flash forecast (the render measures the real
    frames, scene3d/render/flashcheck.py). None when an event needs words that were not given."""
    from scene3d.validate.resolve import ResolveError, event_frames
    try:
        events = event_frames(scene, room, words)
    except ResolveError:
        return None
    lights = room.data.get("lights", [])
    look = scene.data["look"]["preset"]
    ids = [lt.get("id", lt["preset"]) for lt in lights]
    # events may also switch the LEDs of procedural equipment; they light nothing (weight 0)
    ids += [q.get("id", q["procedural"]) for q in room.data.get("props", [])
            if "procedural" in q and R.PROCEDURAL_PROPS[q["procedural"]]["leds"]]
    levels, black = plan.light_levels(events, ids, room.frames, int(scene.data["look"]["seed"]), room.id)
    weights = {lt.get("id", lt["preset"]): plan.PRESET_WATTS[lt["preset"]] * LOOK_POWER[look][lt["preset"]]
               for lt in lights}
    return [0.0 if k in black else PREDICT_LIT_LUMINANCE * plan.light_factor(levels, weights, k)
            for k in range(room.frames)]


def _lint_text(scene: ResolvedScene, paths: dict, report: LintReport) -> None:
    """Visible text of catalog models (scene3d.lint.text): a third-party brand above the limit is
    already an error of the validator, so here it is the checklist line; other text is a warning
    whose `slot` is the prop id."""
    texted = sum(1 for r in scene.rooms for pl in text.placements(r.data, scene.library) if pl.asset.has_text)
    if not texted:
        return
    runs = text.text_runs(scene, paths)
    for run in runs:
        if not run.brand:
            report.findings.append(Finding("prop.text_legible", run.room, run.take, run.prop, run.first, run.last,
                                           int(round(run.px)), f"{run.asset}: maior letra até {run.px:.2f} px"
                                           + ("" if run.faced else f"; {text.ROTATION_IGNORED}")))
    report.checks.append(("texto impresso nos objetos do catálogo", "aviso" if runs else "ok",
                          f"{texted} objeto(s) com texto; maior letra até {R.TEXT_MAX_GLYPH_PX:g} px "
                          "(marca de terceiros acima disso é erro do validador)"))


def _lint_boxes(scene: ResolvedScene, paths: dict, report: LintReport) -> None:
    """The box warnings (scene3d.lint.collision), the same the validator gives, as findings of the N0
    whose `slot` is the prop id."""
    for room in scene.rooms:
        if not room.data.get("props"):
            continue
        found = collision.room_findings(scene, room, paths)
        views = collision.room_views(room.data, scene.library, collision.room_cameras(scene, room, paths))
        cut = [pid for pid, (view, _) in views.items() if view == "cut"]
        for f in found:
            report.findings.append(Finding(f.code, room.id, room.take, f.prop, f.first, f.last, detail=f.detail))
        report.checks.append((f"sala {room.id}: caixas dos objetos", "aviso" if found else "ok",
                              f"{len(room.data['props'])} objeto(s) contra as paredes, entre si, com a pessoa e com o quadro"
                              + (f"; cortados pela borda: {', '.join(cut)}" if cut else "")))


def _lint_front(scene: ResolvedScene, report: LintReport) -> None:
    """The strip of top where the body behind the counter stays visible (validate/front.py): a limit of
    the method that only the furniture, the camera or the recording can make smaller."""
    for room in scene.rooms:
        for pid, slot, px, depth in front.top_strip(scene, room):
            wide = px > TOP_STRIP_WARN_PX
            detail = f"{px:.0f} px de {pid!r}, tampo de {depth:.2f} m".replace(".", ",")
            if wide:
                report.findings.append(Finding("person.top_strip", room.id, room.take, slot, room.start_frame,
                                               room.end_frame - 1, int(round(px)), detail))
            report.checks.append((f"sala {room.id}, {slot}: faixa do tampo", "aviso" if wide else "ok",
                                  detail + f" (aviso acima de {TOP_STRIP_WARN_PX} px)"))


def recording_growth(width: int | None) -> float:
    """How much the ad enlarges a recording `width` px wide to work on it (1 from 1080 px up, or unknown)."""
    full = R.FRAME["width"]
    return full / min(width, full) if width else 1.0


def _lint_enlarged(scene: ResolvedScene, report: LintReport) -> None:
    """How much larger than recorded each person in layer mode gets: her layer's scale in the edit times the
    growth of the push-in and by how much the ad already widened a narrow recording (cast[].recordedWidth; 1080 px
    without it). registry.PERSON_ENLARGE_WARN. Without a layer in the edit there is nothing to say."""
    camera = scene.data["camera"]
    for room in scene.rooms:
        scales = scene.edit.take(room.take).person_scales if room.take else ()
        for person, scale in zip(room.data.get("cast", []), scales):
            if person["mode"] != "layer":
                continue
            grows = moves.layer_zoom(camera, person["mark"], room.frames) if camera["rig"] == "push-in" else [1.0] * room.frames
            widened = recording_growth(person.get("recordedWidth"))
            hits = [k for k, z in enumerate(grows) if scale * z * widened > R.PERSON_ENLARGE_WARN]
            peak = scale * max(grows) * widened
            size = (f"até {(peak - 1) * 100:.0f}% maior que a gravação" if peak >= 1.005 else "nunca maior que a gravação")
            if hits:
                report.findings.append(Finding(
                    "person.enlarged", room.id, room.take, person["slot"], room.start_frame + hits[0],
                    room.start_frame + hits[-1], int(round((peak - 1) * 100)),
                    f"{size} (escala {scale:g} da camada, aproximação de {(max(grows) - 1) * 100:.0f}%"
                    + (f", gravação de {person['recordedWidth']} px de largura)" if widened > 1 else ")")))
            report.checks.append((f"sala {room.id}, {person['slot']}: resolução da pessoa", "aviso" if hits else "ok",
                                  f"{size} (aviso acima de {(R.PERSON_ENLARGE_WARN - 1) * 100:.0f}%)"))


def _lint_credit(scene: ResolvedScene, report: LintReport) -> None:
    """The validator's CC BY warning (document._warn_credit), as findings of the N0."""
    first = scene.rooms[0]
    for _, room, prop, asset in credits.credit_uses(scene):
        at = room or first
        last = at.end_frame if room else scene.total_frames
        report.findings.append(Finding("asset.credit_required", at.id, at.take, prop, at.start_frame, last - 1,
                                       detail=f"{asset.id}, {asset.license_id}"))


def _lint_flash(scene: ResolvedScene, words: dict | None, report: LintReport) -> None:
    """Flash forecast (WCAG 2.3.1, scene3d.lint.flash) on the predicted luminance of every frame.
    A pillar is not forecast: it is a single dark pass per cut, one flash."""
    detector = flash.FlashDetector(scene.fps)
    missing = []
    for room in scene.rooms:
        series = predicted_luminance(scene, room, words)
        if series is None:
            missing.append(room.id)
            series = [PREDICT_LIT_LUMINANCE] * room.frames
        for k, value in enumerate(series):
            detector.add(room.start_frame + k, [value])
    worst = detector.too_many()
    if worst is not None:
        room = next(r for r in scene.rooms if r.start_frame <= worst.frame < r.end_frame)
        last = min(scene.total_frames - 1, worst.frame + scene.fps - 1)
        report.findings.append(Finding("flash.too_many", room.id, room.take, "", worst.frame, last,
                                       int(worst.flashes), f"{worst.flashes:g} flashes em 1 s"))
    detail = ("" if not missing else f"sem o words.json, salas {', '.join(missing)} ficaram sem previsão")
    report.checks.append(("regra de flash (previsão pelos eventos de luz)", "aviso" if worst or missing else "ok",
                          detail or f"no máximo {flash.MAX_FLASHES_PER_SECOND} flashes por segundo"))
