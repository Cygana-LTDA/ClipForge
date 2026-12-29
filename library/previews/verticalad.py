"""The interface scenes and the caption looks of the ad, drawn by its own command: `verticalad/scripts/revisao/library_page.py`."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from ..exporters import verticalad as exporter
from ..exporters.brands import KITS
from . import Want, lines, outcome

MODULE, BATCH = "verticalad", 20
PAGE, SAMPLES = "verticalad/scripts/revisao/library_page.py", "verticalad/scripts/revisao/library_samples.js"
# The page moved to the ad and draws the same: its stamp is still the one of the code as it was in library/previews/, or every picture would be
# made again. (what it says now, what it said there). When the page changes what it draws, the pictures are made again anyway: then this list
# goes away, with the test of it (test_previews.py).
MOVED = ((b"python verticalad/scripts/revisao/library_page.py", b"python library/previews/verticalad_page.py"),
         (b"sys.path.insert(0, str(Path(__file__).resolve().parents[1]))\n",
          b'ROOT = Path(__file__).resolve().parents[2]\nsys.path.insert(0, str(ROOT / "verticalad/scripts"))\n'),
         (b'with_name("library_samples.js")', b'with_name("verticalad_samples.js")'),
         (', help="pasta onde gravar as imagens")'.encode(), b")"),
         (', help="uma cena ou legenda, como element/chat (repetível)")'.encode(), b")"))


def _code(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def _page(root: Path) -> bytes:
    code = _code(root / PAGE)
    for now, before in MOVED:
        code = code.replace(now, before)
    return code


def _digest(page: bytes, *paths: Path, extra: str = "") -> str:
    sha = hashlib.sha256(extra.encode() + page)
    for path in paths:
        sha.update(_code(path))
    return sha.hexdigest()[:24]


def wants(root: Path) -> dict[str, Want]:
    template = root / "verticalad/template"
    shared = [_page(root), root / KITS / "pixel/brand.json", template / "engine.js", template / "overlay.html"]
    looks = {k["id"]: k for k in json.loads((root / exporter.LOOKS).read_text(encoding="utf-8"))["looks"]}
    scene = [root / SAMPLES, root / exporter.SCENES / "core.js", root / exporter.SCENES / "scenes.css"]
    style = root / "verticalad/scripts/comum/capstyle.py"
    return {**{f"{MODULE}/element/{p.stem}": Want(_digest(*shared, *scene, p)) for p in exporter._scripts(root)},
            **{f"{MODULE}/caption/{i}": Want(_digest(*shared, style, extra=json.dumps(k["captions"], sort_keys=True))) for i, k in looks.items()}}


def draw(root: Path, cards: list[str], out: Path):
    asked = [a for card in cards for a in ("--item", card.split("/", 1)[1])]
    for line in lines([sys.executable, str(root / PAGE), "--out", str(out), *asked], root, 300):
        yield f"{MODULE}/{line['item']}", outcome(line)
