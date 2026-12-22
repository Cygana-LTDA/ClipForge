"""What the builder implements for each entry of validate/registry.py.

registry.py is the contract between the validator and the builder: a name the validator accepts
must have code here, and the builder must refuse a name it lacks instead of guessing. The tables
below point at that code; test_builder.py keeps every registry entry either implemented or listed
in DEFERRED with the phase that brings it (and keeps DEFERRED to exactly those).
"""
from __future__ import annotations

from scene3d.validate import registry as R

from . import camera, engines, equipment, kits, lights, looks, person, plan


KITS = kits.KITS
SURFACES = kits.SURFACES
RIGS = camera.RIGS
LOOKS = looks.LOOKS
LIGHT_PRESETS = lights.PRESETS
EVENT_ACTIONS = (*plan.LIGHT_ACTIONS, *plan.FRAME_ACTIONS)
# registry.PROCEDURAL_PROPS -> equipment generator (pure Python; builder/procedural.py makes the object)
PROCEDURAL_PROPS = equipment.GENERATORS
ENGINES = engines.ENGINES
# Layer mode (docs/index.html#cenario-3d-pessoa): the room renders without the person, who is composed
# later by the vertical ad as a matted layer; since F2 the room carries her shadow (a shadow-only
# plane cut from her alpha) when the recording exists. Card mode: the person on a visible plane in
# the room, only with the static camera (the disposable F2 test).
CAST_MODES = {"layer": person.layer, "card": person.card}
# Rigs each mode accepts today. The card with a moving camera is F4 (angle limit, occlusion by
# the pillar); the render command and run.py refuse it before building anything.
CAST_MODE_RIGS = {"layer": None, "card": person.CARD_RIGS}

# Registry entries the validator knows but nothing may render yet, with the phase: the rigs the registry
# marks as not available. A future mode that the validator accepts before the builder has it goes here.
DEFERRED: dict = {("rig", rig): spec["phase"] for rig, spec in R.RIGS.items() if not spec["available"]}


def cast_refusal(mode: str, rig: str, has_footage: bool) -> tuple[str, str] | None:
    """(code, message) when a cast entry cannot be built with this rig or without its recording;
    None when it can. Shared by run.py and the render command (scene3d/render/pipeline.py)."""
    rigs = CAST_MODE_RIGS.get(mode)
    if rigs is not None and rig not in rigs:
        return ("cast.card_needs_static_camera",
                f"o modo {mode!r} só existe com a câmera parada ({', '.join(rigs)}); com o rig {rig!r} ele "
                "entra na F4 (pessoa dentro da cena)")
    if mode == "card" and not has_footage:
        return ("cast.card_without_footage",
                "o cartão mostra a gravação recortada: falta o recorte do take (takes[].layers[].matte "
                "pronto, ou --matte TAKE=pasta)")
    return None
