"""What the document takes from the catalog: the reference to an asset, and the video memory a room adds up to."""
from __future__ import annotations

import re

from scene3d.library.catalog import Library, license_message
from scene3d.library.imagesize import TEXTURE_2K_PIXELS
from . import registry as R
from . import screen
from .fields import Checker
from .issues import Issues

ASSET_RE = re.compile(R.ASSET_ID_PATTERN)


def asset_ref(c: Checker, library: Library, aid, path: str, kind: str) -> str | None:
    if not isinstance(aid, str) or not ASSET_RE.match(aid):
        c.iss.error("id.invalid", path, "id de asset inválido")
        return None
    asset = library.get(aid)
    if asset is None:
        c.iss.error("ref.asset_unknown", path, f"o catálogo não tem o asset {aid!r}")
        return None
    if asset.kind != kind:
        c.iss.error("asset.kind_mismatch", path, f"{aid!r} é {asset.kind}; aqui vale {kind}")
        return None
    if not asset.license_accepted:
        c.iss.error("asset.license_not_accepted", path, license_message(aid, asset.license_id))
        return None
    return aid


def room_budget(library: Library, kit: str, assets: list[str], prop_assets: list[str],
                procedural: list[str] = (), screens: list[str] = ()) -> dict:
    """Video-memory budget of a room in F0's units: textures of the DISTINCT assets (an instance
    shares its images) and triangles of EVERY prop instance (catalog and procedural) plus the kit's
    own geometry. Procedural props are shader-only: no texture memory, except the frame of the video on
    each live screen (`screens`: the kind of the prop that carries it), one image at a time."""
    tex = sum(library.get(a).texture_2k for a in assets)
    tex += sum(w * h for w, h in map(screen.frame_size, screens)) / TEXTURE_2K_PIXELS
    tri = (sum(library.get(a).triangles for a in prop_assets) + sum(R.PROCEDURAL_PROPS[k]["triangles"] for k in procedural)
           + R.KITS[kit]["triangles"])
    return {"texture2k": round(tex, 4), "triangles": tri}


def check_budget(iss: Issues, p: str, rid: str, budget: dict) -> bool:
    over = {k: budget[k] > R.ROOM_BUDGET[k]["error"] for k in R.ROOM_BUDGET}
    near = {k: budget[k] > R.ROOM_BUDGET[k]["warning"] for k in R.ROOM_BUDGET}
    if not any(near.values()):
        return True
    forecast = ", ".join(f"{e} ~{R.vram_forecast_mib(e, budget['texture2k'], budget['triangles'])} MiB"
                         for e in ("cycles", "eevee"))
    what = (f"a sala {rid!r} soma {budget['texture2k']:g} equivalentes 2k de textura e "
            f"{budget['triangles'] / 1e6:.2f} M de triângulos (VRAM prevista: {forecast})")
    limits = (f"{R.ROOM_BUDGET['texture2k']['error']} equivalentes e "
              f"{R.ROOM_BUDGET['triangles']['error'] / 1e6:g} M de triângulos")
    if any(over.values()):
        iss.error("budget.vram_exceeded", p, f"{what}; o limite por sala é {limits}")
        return False
    iss.warning("budget.vram_near_limit", p,
                f"{what}; perto do limite de {limits}: prefira normal e rugosidade em 8 bits a EXR")
    return True
