"""What the builder implements for each entry of validate/registry.py.

registry.py is the contract between the validator and the builder: a name the validator accepts
must have code here, and the builder must refuse a name it lacks instead of guessing. The tables
below point at that code; test_builder.py keeps every registry entry either implemented or listed
in DEFERRED with the phase that brings it (and keeps DEFERRED to exactly those).
"""
from __future__ import annotations

from . import camera, engines, kits, lights, looks, plan


def cast_layer(ctx, person: dict) -> None:
    """Layer mode (docs/modulo-cenario-3d.md, 7.5): the room renders WITHOUT the person, who is
    composed later by the vertical ad as a matted layer. Nothing enters the room. The contact
    shadow (a shadow-only card cut from the matte, F0 section 7) needs the RVM matte and comes
    with the pilot (F2)."""
    ctx.facts.setdefault("cast", []).append({"slot": person["slot"], "mode": "layer"})


KITS = kits.KITS
SURFACES = kits.SURFACES
RIGS = camera.RIGS
LOOKS = looks.LOOKS
LIGHT_PRESETS = lights.PRESETS
EVENT_ACTIONS = (*plan.LIGHT_ACTIONS, *plan.FRAME_ACTIONS)
ENGINES = engines.ENGINES
CAST_MODES = {"layer": cast_layer}

# Registry entries the validator knows but the builder does not build yet, with the phase. The
# validator already refuses the dolly (camera.rig_not_available); the card mode passes the
# validator (the lint plans it) and run.py refuses it before building anything.
DEFERRED = {
    ("rig", "dolly-lateral"): "F3: deslize lateral com pilastra",
    ("cast", "card"): "F2 (teste descartável de cartão parado) e F4 (pessoa dentro da cena)",
}
