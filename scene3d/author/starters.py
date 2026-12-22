"""Starting points the author commands write into a new scene document (F5, Skill clipforge-scene3d).

A starter is data reviewed in Git, never something a document can add (docs/index.html#cenario-3d-regras,
«Documento é dado»). It only saves typing: every value is a plain field of `clipforge.scene3d-document` v1
and goes through the validator like a hand-written one; the author then adjusts room by room. The rooms
are files of their own, with variants: scene3d/rooms (docs/index.html#cenario-3d-salas-base).

- CAMERA_STARTERS: the static camera of the pilot and the lateral dolly of the F3 test.
- LOOK_ENVIRONMENT: the HDRI of each look (the catalog has one CC0 HDRI for now).
A test keeps every starter valid against the registry and the catalog (scene3d/tests/test_author.py).
"""
from __future__ import annotations

import copy

SEED = 7

CAMERA_STARTERS = {
    "static": {"rig": "static", "height": 1.35, "focal": 26, "distance": 1.1},
    "dolly-lateral": {"rig": "dolly-lateral", "height": 1.35, "focal": 26, "distance": 1.6, "speed": "smooth",
                      "hiddenCut": "pillar", "pillarWidth": 0.6},
}

LOOK_ENVIRONMENT = {"escritorio-dia": "storeroom", "escritorio-noite": "storeroom", "sala-servidor-fria": "storeroom"}


def camera(rig: str) -> dict:
    if rig not in CAMERA_STARTERS:
        raise ValueError(f"o rig {rig!r} não tem câmera inicial; rigs: {', '.join(CAMERA_STARTERS)}")
    return copy.deepcopy(CAMERA_STARTERS[rig])
