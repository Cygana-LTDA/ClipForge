"""Recording sheet (ficha de gravação) generated from the scene document (docs/index.html#cenario-3d-ficha):
what the user takes to the shoot, so the filmed person and the 3D room match.

For every take with a person (`rooms[].cast[]`) it says:
- the phone: height of the lens, floor distance to the mark, lateral offset, the lens (35 mm
  equivalent; iPhone 1x = 26 mm), portrait, tripod and tilt. With these the phone sees the person
  as the scene's camera would (scene3d/person/placement.py: the identity layer puts her on the mark);
- the key light: direction from the person and colour temperature, the same as the room's
  strongest light under the scene's look (builder/looks.py), so light and shadow agree;
- the floor mark, where to look and the expected framing (head and feet rows of the planned figure
  in the 1080x1920 frame, body share in frame);
- the background: a plain wall contrasting with the clothes, for the RVM cut;
- the take's planned duration and line (from the edit.json, the time authority), with the N0 lint
  warnings of that take.

Pure Python (runs on the notebooks). Writes HTML (no web fonts, no external resources) and Markdown
with the same content, plus the JSON it was made from.
"""
from __future__ import annotations

import html
import math
from pathlib import Path

from scene3d.builder.looks import LOOKS
from scene3d.builder.plan import PRESET_WATTS
from scene3d.lint.geometry import lint_scene
from scene3d.person import placement
from scene3d.lint import boxes
from scene3d.validate.front import front_props, top_strip
from scene3d.validate import moves
from scene3d.validate import registry as R
from scene3d.validate.issues import loads_strict, read_text

IPHONE_1X_MM = 26.0
# The presets' base power comes from the builder's plan (pure Python). Their default spot lives in
# scene3d/builder/lights.py, which needs bpy, so default_light_at() mirrors it (used only when the
# document gives no `at`; test_sheet pins it to lights.py).
LIGHT_POWER_W = PRESET_WATTS


def default_light_at(preset: str, size) -> tuple[float, float, float]:
    w, d, h = size
    return {"teto-fluorescente": (0.0, h - 0.06, -d * 0.5), "luz-pratica-teto": (0.0, h - 0.65, -d * 0.5),
            "luz-de-tela": (0.0, 1.1, -d * 0.6), "janela-dia": (-w / 2 + 0.05, min(1.6, h - 0.7), -d * 0.5),
            "luz-de-lupa": (0.0, min(1.3, h - 0.5), -d * 0.8)}[preset]


def kelvin_words(k: float) -> str:
    if k < 3300:
        return "quente (amarelada)"
    if k < 5000:
        return "neutra"
    if k < 6800:
        return "fria (branca, de escritório)"
    return "bem fria (azulada)"


def lens_words(focal: float) -> str:
    z = focal / IPHONE_1X_MM
    if abs(z - 1) < 0.05:
        return f"{focal:g} mm equivalentes: a lente 1x do iPhone, sem zoom"
    return f"{focal:g} mm equivalentes: zoom {z:.1f}x no iPhone (1x = 26 mm)"


def _fmt(v: float, unit: str = "m") -> str:
    return f"{v:.2f}".replace(".", ",") + f" {unit}"


def direction_words(light_at, mark, chest: float = 1.4) -> dict:
    """Direction of a light seen from the person (front = towards the camera), in words."""
    dx = light_at[0] - mark[0]
    dz = light_at[2] - mark[2]
    dy = light_at[1] - (mark[1] + chest)
    horiz = math.hypot(dx, dz)
    elev = math.degrees(math.atan2(dy, horiz))
    az = math.degrees(math.atan2(dx, dz))           # 0 = in front (camera side), +90 = right of the frame
    if horiz < 0.35:
        where = "logo acima da pessoa"
    else:
        side = "à direita" if dx > 0.25 else "à esquerda" if dx < -0.25 else ""
        depth = "à frente" if dz > 0.25 else "atrás" if dz < -0.25 else ""
        where = " e ".join(x for x in (depth, side) if x) or "ao lado"
        where += " dela (vista pela câmera)"
    return {"text": f"{where}, {abs(elev):.0f}° {'acima' if elev >= 0 else 'abaixo'} do peito",
            "azimuthDeg": round(az, 1), "elevationDeg": round(elev, 1), "distance": round(math.hypot(horiz, dy), 2)}


def key_light(room: dict, look: str) -> dict | None:
    best = None
    for light in room.get("lights", []):
        preset = light["preset"]
        power = LIGHT_POWER_W[preset] * LOOKS[look]["power"][preset]
        if best is None or power > best["power"]:
            best = {"id": light.get("id", preset), "preset": preset, "power": power,
                    "at": list(light.get("at") or default_light_at(preset, room["size"])),
                    "kelvin": LOOKS[look]["kelvin"][preset]}
    return best


def _take_text(edit_path: Path, take_id: str) -> str:
    data = loads_strict(read_text(Path(edit_path)))
    t = next((t for t in data.get("takes", []) if t.get("id") == take_id), {})
    return " ".join(t.get("text", "").replace("|", " ").replace("*", "").split())


def build_sheet(scene, *, provisional: bool = False) -> dict:
    """The sheet as data (also what the HTML and the Markdown show)."""
    cam = scene.data["camera"]
    look = scene.data["look"]["preset"]
    report = lint_scene(scene)
    out = {"title": scene.data.get("title") or "Cenário 3D", "brand": scene.data["brand"], "look": look,
           "provisional": provisional, "takes": []}
    for room in scene.rooms:
        rd = room.data
        for person in rd.get("cast", []):
            mark = person["mark"]
            height = float(person.get("height", R.TYPICAL_PERSON_HEIGHT_M))
            entry = {"take": room.take, "room": room.id, "slot": person["slot"], "mode": person["mode"],
                     "seconds": round(room.frames / scene.fps, 2), "frames": room.frames,
                     "line": _take_text(scene.edit.path, room.take) if room.take else ""}
            if moves.holds_layer(cam):       # the push-in starts at the document's camera
                fig = placement.figure(cam, mark, height)
                entry["camera"] = {
                    "height": float(cam["height"]), "floorDistance": round(placement.horizontal_distance(cam, mark), 2),
                    "lateral": round(float(mark[0]) - float(cam.get("x", 0.0)), 2), "focal": float(cam["focal"]),
                    "lens": lens_words(float(cam["focal"])), "tilt": float(cam.get("tilt", 0.0))}
                entry["framing"] = fig
            else:
                entry["camera"] = None
                entry["framing"] = None
            kl = key_light(rd, look)
            if kl:
                kl["direction"] = direction_words(kl["at"], mark)
                kl["colour"] = kelvin_words(kl["kelvin"])
            entry["keyLight"] = kl
            entry["otherLights"] = [light.get("id", light["preset"]) for light in rd.get("lights", [])
                                    if kl and light.get("id", light["preset"]) != kl["id"]]
            entry["height"] = height
            entry["front"] = _front(scene, room, person["slot"])
            entry["lint"] = [f"{f.code}: quadros {f.first}-{f.last}" + (f" ({f.detail})" if f.detail else "")
                             for f in report.findings if f.room == room.id and f.slot == person["slot"]]
            out["takes"].append(entry)
    return out


def _front(scene, room, slot: str) -> list[dict]:
    """The furniture this person stands behind (props[].front): its top above the floor and the strip of top
    where her body stays visible (validate/front.py)."""
    if not front_props(room.data):
        return []
    top = {pl.id: pl.top for pl in boxes.placements(room.data, scene.library)}
    return [{"id": pid, "top": round(top[pid], 2), "depth": round(depth, 2), "stripPx": round(px)}
            for pid, who, px, depth in top_strip(scene, room) if who == slot]


def _items(t: dict, provisional: bool) -> list[tuple[str, list[str]]]:
    c, fr, kl = t["camera"], t["framing"], t["keyLight"]
    sec = []
    if c:
        side = ("centralizado na marca" if abs(c["lateral"]) < 0.05 else
                f"a marca fica {_fmt(abs(c['lateral']))} à {'direita' if c['lateral'] > 0 else 'esquerda'} do centro da lente")
        sec.append(("Câmera (celular)", [
            f"Lente a {_fmt(c['height'])} do chão, no tripé, em pé (vertical, 9:16), {lens_words(c['focal'])}.",
            f"Distância da lente à marca, medida no chão: {_fmt(c['floorDistance'])}; {side}.",
            "Celular nivelado (inclinação 0°): use o nível da câmera." if abs(c["tilt"]) < 0.5 else
            f"Celular inclinado {abs(c['tilt']):g}° para {'cima' if c['tilt'] > 0 else 'baixo'}.",
            "30 qps, 1080p ou 4K; HDR pode ficar ligado (o anúncio converte). Trave foco e exposição (toque e segure).",
        ]))
    else:
        sec.append(("Câmera (celular)", ["A câmera da cena se move: esta ficha ainda não diz onde pôr o celular para ela."]))
    if kl:
        sec.append(("Luz principal (igual à da sala)", [
            f"Vem {kl['direction']['text']}, a ~{_fmt(kl['direction']['distance'])} dela.",
            f"Cor {kl['colour']}, ~{kl['kelvin']:.0f} K: lâmpadas dessa temperatura, sem misturar luz amarela com branca.",
            "Sem luz forte de frente no rosto se a sala não tem: a pessoa precisa da mesma luz que o cenário.",
        ] + ([f"Outras luzes da sala: {', '.join(t['otherLights'])}."] if t["otherLights"] else [])))
    else:
        sec.append(("Luz principal", ["A sala não declara luz: use luz suave e neutra."]))
    if fr:
        body = ("corpo inteiro, com os pés no quadro" if fr["cutAtMetres"] is None else
                f"o quadro corta o corpo a ~{_fmt(fr['cutAtMetres'])} do chão")
        sec.append(("Marca, olhar e enquadramento", [
            f"Fita no chão na marca; os pés em cima dela. Altura prevista da pessoa: {_fmt(t['height'])}.",
            "Olhar para a lente (fala direto para quem assiste).",
            f"No quadro de 1080×1920: topo da cabeça em y ≈ {fr['topV']:.0f} px ({fr['topV'] / 19.2:.0f}% da altura), "
            f"pés em y ≈ {fr['feetV']:.0f} px; {body}.",
            "Não saia da marca nem passe da borda do quadro com as mãos: a mão cortada pela borda vira linha reta no recorte.",
        ]))
    for f in t.get("front") or []:
        sec.append((f"Móvel na frente da pessoa ({f['id']})", [
            f"Na cena há um móvel com o tampo a {_fmt(f['top'])} do chão, entre a pessoa e a câmera.",
            f"Grave atrás de uma mesa coberta com o mesmo pano do fundo, com o tampo de {_fmt(f['top'] + 0.01)} a "
            f"{_fmt(f['top'] + 0.02)} do chão (1 a 2 cm mais alta que a da cena): ela esconde o quadril e dá apoio às mãos.",
            f"Sem a mesa, a roupa entre as mãos e a borda do móvel aparece por cima do tampo ({f['stripPx']} px do quadro).",
            "Câmera de 1,0 a 1,2 m do chão e tampo raso (0,40 a 0,60 m) diminuem essa faixa.",
            "Mãos por cima do tampo, sem descer pela frente dele: abaixo da borda da frente elas somem.",
        ]))
    sec.append(("Fundo (para o recorte)", [
        "Parede lisa, sem objetos, quadros ou portas atrás, a 1 m ou mais da pessoa.",
        "Cor que contraste com a roupa e o cabelo: roupa escura → parede clara; roupa clara → parede média ou escura. "
        "Nada da cor da pele.",
        "Sem sombra dura na parede: a sombra no chão sai do cenário 3D.",
    ]))
    sec.append(("Fala e duração", [
        f"Duração prevista do take: {t['seconds']:.2f} s ({t['frames']} quadros a 30 qps).".replace(".", ",", 1),
        (f"Fala: «{t['line']}»" + (" (texto provisório: confirme antes de gravar)." if provisional else ".")) if t["line"] else "Take sem fala.",
        "Grave 1 s antes e 0,5 s depois da fala, parado na marca (aquecimento do recorte).",
    ]))
    if t["lint"]:
        sec.append(("Avisos do lint (N0)", t["lint"]))
    return sec


def to_markdown(sheet: dict) -> str:
    out = [f"# Ficha de gravação: {sheet['title']}", "",
           f"Marca {sheet['brand']}, visual `{sheet['look']}`. Gerada do documento de cena; "
           "não edite à mão, gere de novo quando a cena mudar.", ""]
    if sheet["provisional"]:
        out += ["> Texto das falas provisório: confirme com o roteiro aprovado antes de gravar.", ""]
    for t in sheet["takes"]:
        out += [f"## Take {t['take']} — sala `{t['room']}`, {t['slot']} ({'camada' if t['mode'] == 'layer' else 'cartão'})", ""]
        for title, items in _items(t, sheet["provisional"]):
            out += [f"### {title}", ""] + [f"- {i}" for i in items] + [""]
    if not sheet["takes"]:
        out.append("Nenhum take com pessoa nesta cena.")
    return "\n".join(out).rstrip() + "\n"


def to_html(sheet: dict) -> str:
    e = html.escape
    parts = ["<!DOCTYPE html>", '<html lang="pt-BR"><head><meta charset="utf-8">',
             f"<title>Ficha de gravação: {e(sheet['title'])}</title>",
             "<style>body{font-family:system-ui,Segoe UI,Arial,sans-serif;max-width:760px;margin:24px auto;"
             "padding:0 16px;color:#1b1b1b;line-height:1.45}h1{font-size:1.5em}h2{margin-top:1.6em;"
             "border-bottom:2px solid #ddd;padding-bottom:4px}h3{font-size:1em;margin:1em 0 .3em}"
             ".note{background:#fff4d6;padding:8px 12px;border-left:4px solid #e0a800}"
             "@media print{h2{page-break-before:always}h2:first-of-type{page-break-before:auto}}</style>",
             "</head><body>", f"<h1>Ficha de gravação: {e(sheet['title'])}</h1>",
             f"<p>Marca {e(sheet['brand'])}, visual <code>{e(sheet['look'])}</code>. Gerada do documento de cena.</p>"]
    if sheet["provisional"]:
        parts.append('<p class="note">Texto das falas provisório: confirme com o roteiro aprovado antes de gravar.</p>')
    for t in sheet["takes"]:
        mode = "camada" if t["mode"] == "layer" else "cartão"
        parts.append(f"<h2>Take {e(str(t['take']))} — sala <code>{e(t['room'])}</code>, {e(t['slot'])} ({mode})</h2>")
        for title, items in _items(t, sheet["provisional"]):
            parts.append(f"<h3>{e(title)}</h3><ul>" + "".join(f"<li>{e(i)}</li>" for i in items) + "</ul>")
    if not sheet["takes"]:
        parts.append("<p>Nenhum take com pessoa nesta cena.</p>")
    parts.append("</body></html>")
    return "\n".join(parts) + "\n"
