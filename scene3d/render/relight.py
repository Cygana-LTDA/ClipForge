"""The person follows the light of the room (`cast[].relight`; docs/index.html#cenario-3d-luz-pessoa).

One gain per channel and room frame, 0-255 over the room with every light on, for each person whose cast
entry asks for it. The room does not change, so the field stays out of the take hash. The gains go in the
manifest (`relight[]`), and whoever composes multiplies the person by them: the ad's plate, the boards.

- N3 and up: measured by a grey column on the mark (builder/probe.py), in a short Cycles session of its own
  on the room without her shadow. The same numbers serve the EEVEE draft and the Cycles delivery, so the piece
  the user approves darkens her as the delivery does. Cached by the hash of the room without the recording:
  a new recording measures nothing again.
- N1 and N2: estimated from the watts of the lights (builder/plan.light_factor), as the exposure of the
  sketch is. No Blender.
- A room whose lights never change needs neither: every gain is 255, except in a blackout, which is 0.
"""
from __future__ import annotations

import hashlib
from itertools import groupby

from scene3d.builder import looks, plan, probe
from scene3d.validate import registry as R
from scene3d.validate.issues import canonical_json

KEY_SCHEMA = "scene3d-relight-key/1"
MEASURED = ("N3", "N4", "N5", "N6", "N7")
DISPLAY_GAMMA = 2.2


class RelightError(RuntimeError):
    code = "builder.probe_invalid"


def people(room: dict) -> list[dict]:
    """Cast entries of a document room that follow its light."""
    return [p for p in room.get("cast", []) if p.get("relight") is True and p["mode"] == "layer"]


def height(person: dict) -> float:
    return float(person.get("height", R.TYPICAL_PERSON_HEIGHT_M))


def key(clean_take_hash: str) -> str:
    material = {"schema": KEY_SCHEMA, "take": clean_take_hash, "floor": [probe.FLOOR, probe.FLOOR_SHARE], "blender": R.BLENDER_VERSION, "builder": R.BUILDER_VERSION}
    return hashlib.sha256(canonical_json(material)).hexdigest()


def light_ids(room: dict, room_in: dict) -> list[str]:
    """Every light and LED group an event of the room can act on."""
    ids = [lt.get("id", lt["preset"]) for lt in room.get("lights", [])]
    return ids + sorted({e["target"] for e in room_in["events"] if e.get("target")} - set(ids))


def without_blender(room: dict, room_in: dict, seed: int, look: str, estimate: bool) -> tuple[str, list] | None:
    """(source, gains) that need no measure, or None when the room has to be probed."""
    ids = light_ids(room, room_in)
    levels, black = plan.light_levels(room_in["events"], ids, room_in["frames"], seed, room_in["id"])
    frames = range(room_in["frames"])
    if all(v == 1.0 for row in levels.values() for v in row):
        return "still", [[0 if k in black else 255] * 3 for k in frames]
    if not estimate:
        return None
    weights = {lt.get("id", lt["preset"]): plan.PRESET_WATTS[lt["preset"]] * looks.power(look, lt["preset"])
               for lt in room.get("lights", [])}
    def gain(k):
        share = plan.light_factor(levels, weights, k)
        return probe.visible([round(255 * share ** (1 / DISPLAY_GAMMA))] * 3, share)
    return "estimate", [[0, 0, 0] if k in black else gain(k) for k in frames]


def check(gains, frames: int) -> list:
    """The gains of builder/probe.py, untrusted process output."""
    good = (isinstance(gains, list) and len(gains) == frames and all(
        isinstance(g, list) and len(g) == 3 and all(type(v) is int and 0 <= v <= 255 for v in g) for g in gains))
    if not good:
        raise RelightError(f"a medida da luz da pessoa não tem um ganho RGB de 0 a 255 para cada um dos {frames} quadros")
    return gains


def pack(gains: list) -> list:
    """[[frames, r, g, b], ...]: equal neighbours together."""
    return [[len(list(run)), *g] for g, run in groupby(gains)]


def unpack(packed: list) -> list:
    return [g for n, *g in packed for _ in range(n)]


def of_manifest(manifest: dict) -> dict[tuple[str, str], list]:
    """{(room id, slot): gains per room frame} of a render manifest."""
    return {(e["room"], e["slot"]): unpack(e["gains"]) for e in manifest.get("relight", [])}
