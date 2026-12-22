"""Looks of registry.LOOKS (bpy): world light, colour management and the colour temperature of
each light preset.

The look is global to the scene (docs/index.html#cenario-3d-documento: `look.preset`), and the
recording sheet (F2) copies the key light's direction and colour from it so the filmed person and
the room match. The world is the look's HDRI (`look.environment`, a catalog asset) when the
document names one, otherwise a flat colour. It only enters the room through the open fourth wall
behind the camera, as in the F0 room. AgX is the view transform of every look (the F0 renders and
the calibration used it); only the AgX "look" and the exposure change. Each look also sets the
colour temperature and a power multiplier of every light preset (a "window" at night is street
light, not daylight).
"""
from __future__ import annotations

try:
    import bpy
except ImportError:          # imported by the pure-Python tests (implementation tables) only
    bpy = None

LOOKS = {
    "escritorio-dia": {
        "world": (0.62, 0.68, 0.78), "worldStrength": 0.8, "hdriStrength": 0.8,
        "agx": "None", "exposure": 0.0,
        "kelvin": {"teto-fluorescente": 4800, "luz-pratica-teto": 3000, "luz-de-tela": 6500, "janela-dia": 6000,
                   "luz-de-lupa": 5600},
        "power": {"teto-fluorescente": 1.0, "luz-pratica-teto": 1.0, "luz-de-tela": 1.0, "janela-dia": 1.0,
                  "luz-de-lupa": 1.0},
    },
    "escritorio-noite": {
        "world": (0.012, 0.016, 0.03), "worldStrength": 1.0, "hdriStrength": 0.08,
        "agx": "AgX - Medium High Contrast", "exposure": -0.7,
        "kelvin": {"teto-fluorescente": 4200, "luz-pratica-teto": 2500, "luz-de-tela": 7000, "janela-dia": 9000,
                   "luz-de-lupa": 5600},
        # at night the "window" is street and moon light, the screen glow reads stronger
        "power": {"teto-fluorescente": 1.0, "luz-pratica-teto": 1.0, "luz-de-tela": 1.6, "janela-dia": 0.06,
                  "luz-de-lupa": 1.4},
    },
    "sala-servidor-fria": {
        "world": (0.05, 0.065, 0.085), "worldStrength": 1.0, "hdriStrength": 0.35,
        "agx": "AgX - Medium High Contrast", "exposure": -0.2,
        "kelvin": {"teto-fluorescente": 6200, "luz-pratica-teto": 3000, "luz-de-tela": 7500, "janela-dia": 6500,
                   "luz-de-lupa": 6000},
        "power": {"teto-fluorescente": 1.0, "luz-pratica-teto": 1.0, "luz-de-tela": 1.0, "janela-dia": 0.5,
                  "luz-de-lupa": 1.0},
    },
}


def apply(scene, name: str, hdri_image=None) -> dict:
    spec = LOOKS[name]
    world = bpy.data.worlds.new(f"look-{name}")
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if hdri_image is not None:
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = hdri_image
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = spec["hdriStrength"]
    else:
        bg.inputs["Color"].default_value = (*spec["world"], 1.0)
        bg.inputs["Strength"].default_value = spec["worldStrength"]
    scene.world = world
    vs = scene.view_settings
    vs.view_transform = "AgX"
    vs.look = spec["agx"]
    vs.exposure = spec["exposure"]
    vs.gamma = 1.0
    return {"look": name, "hdri": hdri_image is not None}


def kelvin(name: str, preset: str) -> float:
    return LOOKS[name]["kelvin"][preset]


def power(name: str, preset: str) -> float:
    """Multiplier of the preset's power under this look (the preset's watts are the daytime ones)."""
    return LOOKS[name]["power"][preset]
