"""Cenário 3D, always through its own commands and the machine queue: `scene3d.library inspect` for models and
materials, `scene3d.render` for the furniture drawn by code and the ready rooms. Nothing is downloaded: an asset that is
not installed stays without a picture, and the reason says which file is missing."""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

from . import SIDE, Want

MODULE, BATCH = "scene3d", 8
VERSION = 1                              # bump it when the views or the cuts below change
FPS, TILT, TURN = 30, -14.0, 28          # the camera looks a little down at furniture turned a little to the side
W, H = 540, 960                          # frame of the profile N3
ROOM = {"kit": "escritorio-pequeno", "size": [3.2, 3.0, 2.6],
        "surfaces": {"floor": "concrete_floor_painted", "walls": "paintedplaster017", "ceiling": "officeceiling001"},
        "lights": [{"id": "teto", "preset": "teto-fluorescente", "at": [0.0, 2.55, -0.9]}]}


def _digest(value) -> str:
    return hashlib.sha256(json.dumps([VERSION, value], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:24]


def _library():
    from scene3d.library.catalog import load_library
    return load_library()


def _missing(asset) -> str:
    """What this machine lacks of the asset, by presence; the module's command checks the SHA-256."""
    from scene3d.library.catalog import default_assets_root
    absent = [f.path for f in asset.files if not (default_assets_root() / f.path).is_file()]
    return f"arquivo do asset não está nesta máquina: {absent[0]}; veja `python -m scene3d.library fetch`" if absent else ""


def _view(asset) -> str:
    """Which picture of `inspect` shows the asset: paper and pens lying down are a line when seen from the front."""
    if asset.kind != "model":
        return "perto"
    width, depth, height = asset.size or (1.0, 1.0, 1.0)
    if height < 0.35 * min(width, depth) and height < 0.1:
        return "cima"
    return "lado" if depth >= 1.5 * width else "frente"      # a long one seen from its narrow end says nothing


def wants(root: Path) -> dict[str, Want]:
    from scene3d import rooms
    from scene3d.validate import registry as R
    from ..exporters.scene3d import KIND
    library, out = _library(), {}
    for asset in library.assets.values():
        lack = _missing(asset)
        facts = [asset.kind, [f.sha256 for f in asset.files], getattr(asset, "size", None), getattr(asset, "tile", None), getattr(asset, "scale", None)]
        if _view(asset) in ("cima", "lado"):
            facts.append(_view(asset))
        out[f"{MODULE}/{KIND[asset.kind]}/{asset.id}"] = Want(why=lack) if lack else Want(_digest(facts))
    for name, spec in R.PROCEDURAL_PROPS.items():
        out[f"{MODULE}/object/{name}"] = Want(_digest([R.BUILDER_VERSION, spec, _prop_room(name)]))
    for name in rooms.names():
        out[f"{MODULE}/place/{name}"] = Want(_digest([R.BUILDER_VERSION, rooms.load(name).sha256]))
    return out


def draw(root: Path, cards: list[str], out: Path):
    from scene3d import rooms
    from scene3d.library.catalog import default_assets_root
    library, looked = _library(), []
    for card in cards:
        name = card.split("/", 2)[2]
        asset = library.get(name)
        if asset is None:
            yield card, _attempt(lambda: _rendered(name, root, out, name in rooms.names()))
        elif asset.kind == "hdri":
            yield card, _attempt(lambda: _panorama(default_assets_root() / asset.files[0].path, out / f"{name}.jpg"))
        else:
            looked.append((card, asset))
    if looked:
        yield from _inspected(looked, root, out)


def _attempt(make) -> Path | str:
    try:
        return make()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        return f"não desenhou: {error}"[:300]


def _command(args: list[str], root: Path, seconds: float) -> str:
    """The module's own command takes its turn in the machine queue, so the limit here covers the wait too."""
    done = subprocess.run([sys.executable, "-X", "utf8", "-m", *args], cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=seconds)
    if done.returncode:
        raise RuntimeError((done.stderr or done.stdout).strip()[-300:])
    return done.stdout


def _inspected(looked: list, root: Path, out: Path):
    _command(["scene3d.library", "inspect", *(a.id for _, a in looked), "--out", str(out), "--pixels", str(SIDE + 1)], root, 3600)
    errors = {e["asset"]: e["error"] for e in json.loads((out / "inspecao.json").read_text(encoding="utf-8"))["assets"] if "error" in e}
    for card, asset in looked:
        view = out / f"{asset.id}-{_view(asset)}.png"
        yield card, errors.get(asset.id) or (view if view.is_file() else "o comando não gravou a vista")


def _panorama(hdri: Path, target: Path) -> Path:
    curve = ":".join(f"{c}=65535*pow(val/65535\\,1/2.2)" for c in "rgb")      # the file keeps linear light, the screen does not
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(hdri), "-vf",
                    f"scale={SIDE}:-2,format=gbrp16le,lutrgb={curve},format=yuvj420p", "-frames:v", "1", "-update", "1", str(target)], check=True, capture_output=True, timeout=60)
    return target


# --- what is drawn by code: a small scene of one still

def _prop_room(name: str) -> dict:
    """The room with the prop in it, and the camera that frames it."""
    from scene3d.validate.registry import PROCEDURAL_PROPS
    spec = PROCEDURAL_PROPS[name]
    width, depth, height = spec["size"]
    middle, z = height / 2, -1.5
    if spec["mount"] == "floor":
        props = [{"id": "peca", "procedural": name, "at": [0.0, 0.0, z], "rotation": TURN}]
        seen = (width + depth * 0.5, height + depth * 0.25)
    else:                                                   # equipment is looked at where it lives: in an open rack
        props = [{"id": "rack", "procedural": "rack-19-aberto", "at": [0.0, 0.0, z]}]
        if spec["mount"] == "rack":
            slot = 30
            props.append({"id": "peca", "procedural": name, "parent": "rack", "slot": slot})
            middle, seen = 0.1 + (slot - 1) * 0.04445 + height / 2, (0.62, 0.3)
        else:
            props += [{"id": f"p{k}", "procedural": kind, "parent": "rack", "slot": 26 + k}
                      for k, kind in enumerate(("patch-panel-24", "switch-24", "organizador-cabos", "patch-panel-24", "switch-48"))]
            props.append({"id": "peca", "procedural": name, "parent": "rack"})
            middle, seen = 0.1 + 24 * 0.04445, (0.7, 1.0)
    away = 2.6                                              # from the lens to the prop, metres
    tilt = math.radians(TILT)
    # focal length that makes the prop take four fifths of the frame (scene3d/lint/projection.focal_px)
    pixels = min(0.8 * W / seen[0], 0.6 * H / seen[1]) * away
    return {"room": {**ROOM, "props": props}, "seen": seen,
            "camera": {"rig": "static", "height": round(middle - away * math.sin(tilt), 3), "distance": round(z + away * math.cos(tilt), 3),
                       "focal": round(min(190.0, max(14.0, pixels * 43.2666 / math.hypot(W, H))), 1), "tilt": TILT}}


def _rendered(name: str, root: Path, out: Path, ready: bool) -> Path:
    from scene3d import rooms
    from scene3d.author.starters import camera
    if ready:
        base = rooms.load(name)
        room = {"kit": base.data["kit"], **{k: base.data[k] for k in ("seed",) if k in base.data}, **rooms.resolve(base)[0]}
        lens, brand, crop = camera("static"), base.data.get("brand", "pixel"), None
    else:
        plan = _prop_room(name)
        room, lens, brand = plan["room"], plan["camera"], "pixel"
        across = min(0.8 * W / plan["seen"][0], 0.6 * H / plan["seen"][1])
        w, h = (min(limit, max(300, round(s * across * 1.2))) for s, limit in zip(plan["seen"], (W, H)))
        crop = f"crop={w // 2 * 2}:{h // 2 * 2}"
    room.pop("mark", None)
    look = "sala-servidor-fria" if ready and "servidor" in name else "escritorio-dia"
    folder = out / name
    folder.mkdir()
    (folder / "edit.json").write_text(json.dumps({
        "schema": "clipforge.vertical-ad-edit", "version": 2, "title": "Imagem da biblioteca", "brand": brand, "language": "pt", "fps": FPS,
        "sources": {"CAM": {"file": "sem-gravacao.mov"}}, "destinations": ["reels"],
        "takes": [{"id": "T1", "source": "CAM", "start": 0.0, "end": 1.0, "zoom": 1.0, "text": "", "audio": "mute"}],
        "overlay": {"timeline": "timeline.js"}, "output": "nada.mp4"}, ensure_ascii=False), encoding="utf-8")
    document = folder / "scene.json"
    document.write_text(json.dumps({
        "schema": "clipforge.scene3d-document", "version": 1, "brand": brand, "title": f"Biblioteca: {name}",
        "frame": {"width": 1080, "height": 1920, "fps": FPS}, "timing": {"edit": "edit.json"},
        "look": {"preset": look, "seed": 7, "environment": "storeroom"}, "camera": lens,
        "rooms": [{"id": "sala", "take": "T1", **room}]}, ensure_ascii=False), encoding="utf-8")
    _command(["scene3d.render", "--document", str(document), "--profile", "N3", "--frames", "0", "--out", str(folder)], root, 3600)
    made = sorted(p for p in folder.rglob("*.png") if "partial" not in p.as_posix())
    if not made:
        raise RuntimeError("o render não gravou o quadro")
    if not crop:
        return made[0]
    target = out / f"{name}.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(made[0]), "-vf", crop, "-q:v", "3", "-update", "1", str(target)],
                   check=True, capture_output=True, timeout=60)
    return target
