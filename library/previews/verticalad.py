"""The interface scenes and the caption looks of the ad, on its own template (verticalad_page.py, beside this file)."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from ..exporters import verticalad as exporter
from ..exporters.brands import KITS
from . import Want, lines, outcome

MODULE, BATCH = "verticalad", 20
HERE = Path(__file__).resolve().parent
PAGE, SAMPLES = HERE / "verticalad_page.py", HERE / "verticalad_samples.js"


def _digest(*paths: Path, extra: str = "") -> str:
    sha = hashlib.sha256(extra.encode())
    for path in paths:
        sha.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return sha.hexdigest()[:24]


def wants(root: Path) -> dict[str, Want]:
    template = root / "verticalad/template"
    shared = [PAGE, root / KITS / "pixel/brand.json", template / "engine.js", template / "overlay.html"]
    looks = {k["id"]: k for k in json.loads((root / exporter.LOOKS).read_text(encoding="utf-8"))["looks"]}
    scene = [SAMPLES, root / exporter.SCENES / "core.js", root / exporter.SCENES / "scenes.css"]
    style = root / "verticalad/scripts/comum/capstyle.py"
    return {**{f"{MODULE}/element/{p.stem}": Want(_digest(*shared, *scene, p)) for p in exporter._scripts(root)},
            **{f"{MODULE}/caption/{i}": Want(_digest(*shared, style, extra=json.dumps(k["captions"], sort_keys=True))) for i, k in looks.items()}}


def draw(root: Path, cards: list[str], out: Path):
    asked = [a for card in cards for a in ("--item", card.split("/", 1)[1])]
    for line in lines([sys.executable, str(PAGE), "--out", str(out), *asked], root, 300):
        yield f"{MODULE}/{line['item']}", outcome(line)
