"""The brands: the ad's kits, plus those only the animation engine knows."""
from __future__ import annotations

import json
from pathlib import Path

from ..contract import BRAND_RULE, item
from . import Export, channel, tags

MODULE = "brands"
KITS = "skills/clipforge-vertical-ad/brands"


def _kits(root: Path) -> list[Path]:
    return sorted((root / KITS).glob("*/brand.json"))


def _manifest(root: Path) -> Path:
    return root / "animation/dist/animation.manifest.json"


def inputs(root: Path) -> list[Path]:
    return [*_kits(root), _manifest(root)]


def export(root: Path) -> Export:
    """The terms of a logo are the brand's own and are not kept here: every card says so, and invents no condition."""
    out, seen = Export(), set()
    for path in _kits(root):
        kit, slug = json.loads(path.read_text(encoding="utf-8")), path.parent.name
        seen.add(slug)
        logos = {k: v for k, v in kit["logos"].items() if k != "onDark"}       # onDark names one of the others
        main = path.parent / logos.get("vertical", "")
        out.items.append(item(MODULE, "brand", slug, kit["name"], owner=channel(slug), license=BRAND_RULE, tags=tags("kit de anúncio", *logos),
                              summary=f"cor {kit['colors']['accent']} · fonte {kit['font']['family']} · {len(logos)} logotipos",
                              source=f"{KITS}/{slug}/brand.json",
                              preview=f"{KITS}/{slug}/{main.name}" if main.is_file() else ""))
    if _manifest(root).is_file():                           # its absence is said by the animation exporter
        for brand in json.loads(_manifest(root).read_text(encoding="utf-8"))["brands"]:
            if brand["id"] not in seen:
                font = next((f["family"] for f in brand["fonts"] if f["token"] == "display"), "")
                out.items.append(item(MODULE, "brand", brand["id"], brand["name"], owner=channel(brand["id"]), license=BRAND_RULE,
                                      summary=f"cor {brand['colors']['accent']} · fonte {font}", tags=["só no motor de animação"],
                                      source=f"animation/src/brand/{brand['id']}.ts"))
    return out
