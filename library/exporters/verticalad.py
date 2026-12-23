"""The vertical ad: the interface scenes of the template and the starting points for the caption."""
from __future__ import annotations

import json
import re
from pathlib import Path

from ..contract import FREE, OWN_WORK, item
from . import Export

MODULE = "verticalad"
LOOKS = "verticalad/caption-looks.json"
SCENES = "verticalad/template/scenes"
SCENES_DOC = "skills/clipforge-vertical-ad/references/scenes.md"
# core.js holds the tools of the scenes; page.js and avoid follow a filmed website and draw nothing of their own
NOT_SCENES = {"core", "page"}


def _scripts(root: Path) -> list[Path]:
    return [p for p in sorted((root / SCENES).glob("*.js")) if p.stem not in NOT_SCENES]


def inputs(root: Path) -> list[Path]:
    return [root / LOOKS, root / SCENES_DOC, *_scripts(root)]


def documented(text: str) -> dict[str, tuple[str, str]]:
    """{scene: (title, first paragraph)} from the headings «### `Scenes.x`: title» of the Skill's catalogue."""
    found = {}
    for m in re.finditer(r"^### `Scenes\.(\w+)`: *(.+?) *$\n+([^\n#-][^\n]*)?", text, re.M):
        found[m[1]] = (m[2], re.sub(r"\[([^\]]+)\]\([^)]*\)|`", lambda k: k[1] or "", m[3] or ""))
    return found


def export(root: Path) -> Export:
    out = Export()
    known = documented((root / SCENES_DOC).read_text(encoding="utf-8"))
    for script in _scripts(root):
        title, summary = known.get(script.stem, (script.stem, ""))
        out.items.append(item(MODULE, "element", script.stem, title, summary=summary, tags=["cena de interface"], owner=FREE,
                              license=OWN_WORK, source=f"{SCENES}/{script.name}"))
    for look in json.loads((root / LOOKS).read_text(encoding="utf-8"))["looks"]:
        out.items.append(item(MODULE, "caption", look["id"], look["name"], summary=look["note"],
                              owner=FREE, license=OWN_WORK, source=LOOKS))
    return out
