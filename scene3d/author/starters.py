"""Starting points the author commands write into a new scene document (F5, Skill clipforge-scene3d).

A starter is data reviewed in Git, never something a document can add (docs/modulo-cenario-3d.md,
section 4). It only saves typing: every value is a plain field of `clipforge.scene3d-document` v1
and goes through the validator like a hand-written one; the author then adjusts room by room.

- KIT_STARTERS: per kit, a room already calibrated on the RX 9060 XT. `sala-servidor` is the F2 pilot's
  rack room (scene3d/pilots/pixel-escritorio/scene.json) and `escritorio-pequeno` the office of the F3
  dolly test (fixtures/e2e/deslize-tres-salas.json): sizes, CC0 surfaces and props of the catalog, the
  ceiling light and the floor mark of the person (in the room's own frame, metres, Y up).
- CAMERA_STARTERS: the static camera of the pilot and the lateral dolly of the F3 test.
- LOOK_ENVIRONMENT: the HDRI of each look (the catalog has one CC0 HDRI for now).
A test keeps every starter valid against the registry and the catalog (scene3d/tests/test_author.py).
"""
from __future__ import annotations

import copy

SEED = 7

KIT_STARTERS = {
    "sala-servidor": {
        "size": [3.6, 3.4, 2.8],
        "surfaces": {"floor": "concrete_floor_worn_001", "walls": "painted_plaster_wall"},
        "props": [
            {"id": "estante", "asset": "steel_frame_shelves_01", "at": [-1.2, 0.0, -2.92]},
            {"id": "mesa", "asset": "metal_office_desk", "at": [0.62, 0.0, -2.88]},
            {"id": "quadro", "asset": "power_box_01", "at": [0.35, 1.25, -3.2]},
        ],
        "lights": [{"preset": "teto-fluorescente", "at": [0.0, 2.74, -1.7]}],
        "mark": [0.1, 0.0, -1.5],
    },
    "escritorio-pequeno": {
        "size": [4.0, 3.5, 2.7],
        "surfaces": {"floor": "concrete_floor_worn_001", "walls": "painted_plaster_wall",
                     "ceiling": "painted_plaster_wall"},
        "props": [
            {"id": "mesa", "asset": "metal_office_desk", "at": [0.4, 0.0, -2.9]},
            {"id": "quadro", "asset": "power_box_01", "at": [-1.0, 1.3, -3.45]},
        ],
        "lights": [{"preset": "teto-fluorescente", "at": [0.0, 2.65, -1.8]},
                   {"id": "monitor", "preset": "luz-de-tela", "at": [0.4, 1.0, -2.7]}],
        "mark": [0.0, 0.0, -1.6],
    },
}

CAMERA_STARTERS = {
    "static": {"rig": "static", "height": 1.35, "focal": 26, "distance": 1.1},
    "dolly-lateral": {"rig": "dolly-lateral", "height": 1.35, "focal": 26, "distance": 1.6, "speed": "smooth",
                      "hiddenCut": "pillar", "pillarWidth": 0.6},
}

LOOK_ENVIRONMENT = {"escritorio-dia": "storeroom", "escritorio-noite": "storeroom", "sala-servidor-fria": "storeroom"}


def room(kit: str) -> dict:
    """A deep copy of the kit's starter room without the person's mark (a cast entry carries it)."""
    if kit not in KIT_STARTERS:
        raise ValueError(f"o kit {kit!r} não tem sala inicial; kits: {', '.join(KIT_STARTERS)}")
    r = copy.deepcopy(KIT_STARTERS[kit])
    r.pop("mark")
    return r


def mark(kit: str) -> list:
    return list(KIT_STARTERS[kit]["mark"])


def camera(rig: str) -> dict:
    if rig not in CAMERA_STARTERS:
        raise ValueError(f"o rig {rig!r} não tem câmera inicial; rigs: {', '.join(CAMERA_STARTERS)}")
    return copy.deepcopy(CAMERA_STARTERS[rig])
