"""Starting points the author commands write into a new scene document (F5, Skill clipforge-scene3d).

A starter is data reviewed in Git, never something a document can add (docs/index.html#cenario-3d-regras,
«Documento é dado»). It only saves typing: every value is a plain field of `clipforge.scene3d-document` v1
and goes through the validator like a hand-written one; the author then adjusts room by room.

- KIT_STARTERS: per kit, a room already calibrated on the RX 9060 XT. `sala-servidor` is the pilot's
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
        "surfaces": {"floor": "concrete_floor_painted", "walls": "paintedplaster017",
                     "ceiling": "officeceiling001"},
        # the rack room of the pilot since the procedural props (18/12): the open rack is the hero of
        # the frame, right of and behind the person, its empty run under the cables where the caption
        # band falls; the equipment is drawn by code (scene3d/builder/equipment.py), never a model.
        # Painted concrete, ambientCG plaster and ceiling and the duct, clock, crate and trash bag came
        # with the catalog of 18/12 (pilot N6 of 19/12, which the user liked); the fire extinguisher
        # stayed out because its brand would be legible (prop.brand_legible).
        "props": [
            {"id": "estante", "asset": "steel_frame_shelves_01", "at": [-1.25, 0.0, -2.95]},
            {"id": "quadro", "asset": "power_box_01", "at": [-0.55, 1.25, -3.3]},
            {"id": "rack", "procedural": "rack-19-aberto", "at": [0.75, 0.0, -2.5], "rotation": 10},
            {"id": "nb1", "procedural": "nobreak-2u", "parent": "rack", "slot": 1},
            {"id": "srv1", "procedural": "servidor-2u", "parent": "rack", "slot": 3},
            {"id": "srv2", "procedural": "servidor-2u", "parent": "rack", "slot": 5},
            {"id": "srv3", "procedural": "servidor-1u", "parent": "rack", "slot": 8},
            {"id": "srv4", "procedural": "servidor-1u", "parent": "rack", "slot": 9},
            {"id": "srv5", "procedural": "servidor-1u", "parent": "rack", "slot": 10},
            {"id": "srv6", "procedural": "servidor-2u", "parent": "rack", "slot": 12},
            {"id": "org1", "procedural": "organizador-cabos", "parent": "rack", "slot": 22},
            {"id": "pp1", "procedural": "patch-panel-24", "parent": "rack", "slot": 23},
            {"id": "sw1", "procedural": "switch-48", "parent": "rack", "slot": 24},
            {"id": "org2", "procedural": "organizador-cabos", "parent": "rack", "slot": 25},
            {"id": "pp2", "procedural": "patch-panel-24", "parent": "rack", "slot": 26},
            {"id": "sw2", "procedural": "switch-48", "parent": "rack", "slot": 27},
            {"id": "pp3", "procedural": "patch-panel-24", "parent": "rack", "slot": 28},
            {"id": "sw3", "procedural": "switch-24", "parent": "rack", "slot": 29},
            {"id": "srv7", "procedural": "servidor-2u", "parent": "rack", "slot": 31},
            {"id": "srv8", "procedural": "servidor-1u", "parent": "rack", "slot": 34},
            {"id": "pp4", "procedural": "patch-panel-24", "parent": "rack", "slot": 36},
            {"id": "sw4", "procedural": "switch-24", "parent": "rack", "slot": 37},
            {"id": "srv9", "procedural": "servidor-1u", "parent": "rack", "slot": 39},
            {"id": "cabos", "procedural": "cabos-rack", "parent": "rack"},
            {"id": "cabos-chao", "procedural": "cabos-chao", "at": [0.25, 0.0, -1.95], "rotation": -12},
            {"id": "carrinho", "procedural": "carrinho-monitor", "at": [-1.0, 0.0, -2.25], "rotation": 25},
            {"id": "caixa", "procedural": "caixa-aberta", "at": [-0.95, 0.0, -1.45], "rotation": 18},
            {"id": "nobreak-chao", "procedural": "nobreak-torre", "at": [0.22, 0.0, -2.7], "rotation": -20},
            {"id": "duto", "asset": "modular_airduct_rectangular_01", "at": [0.0, 2.25, -3.0], "rotation": 90},
            {"id": "relogio", "asset": "wall_clock", "at": [-1.2, 2.3, -3.37]},
            {"id": "caixas-plasticas", "asset": "plastic_crate_02", "at": [0.7, 0.0, -1.35], "rotation": -15},
            {"id": "saco-lixo", "asset": "trashbag", "at": [-0.55, 0.0, -3.1], "rotation": 30},
        ],
        "lights": [{"preset": "teto-fluorescente", "at": [0.0, 2.74, -1.7]},
                   {"id": "teto-rack", "preset": "teto-fluorescente", "at": [0.7, 2.74, -2.9]}],
        "mark": [-0.2, 0.0, -1.45],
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
