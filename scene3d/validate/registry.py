"""What a scene document may name: brands, room kits, camera rigs, light and look presets, event
actions and the render profiles of the preview ladder (docs/modulo-cenario-3d.md, 7.6 and 7.9).

This module is the contract between the pure-Python validator and the `bpy` builder (second half
of F1): every kit, rig, preset and action listed here must be implemented by the builder, and the
builder must refuse anything that is not listed. Adding an entry is a code change reviewed in Git,
never something a scene document can do (section 4: the document is data, never code).

The numbers come from the F0 measurements on the RX 9060 XT
(skills/clipforge-scene3d/references/benchmarks.md). ROOM_BUDGET and FRAME_TOLERANCE were F0
proposals, decided by the user on 16/12/2026: each is one constant, so a later change is one edit.
"""
from __future__ import annotations

# ---------------------------------------------------------------- pinned versions

# Blender is pinned (section 6): a render input written for another version is refused, and the
# version enters every cache key. Changing it means a new F0 check on the desktop.
BLENDER_VERSION = "5.2.6"
# Version of the builder (scene3d/builder, second half of F1). It enters every cache key: bump it
# whenever the builder can produce other pixels for the same input, or old cache entries lie.
BUILDER_VERSION = "0.1.0"

# ---------------------------------------------------------------- frame

# 1080x1920 at 30 fps, like the vertical ad, nothing above 30 fps (decision of 16/12/2026).
FRAME = {"width": 1080, "height": 1920, "fps": 30}

# ---------------------------------------------------------------- brands

# Same names as skills/clipforge-vertical-ad/brands/ (a test keeps both in step).
BRANDS = ("pixel", "shiva-labs", "irisac", "cygana", "atomx")

# ---------------------------------------------------------------- room kits

# size = [width (x), depth (z), height (y)] in metres; ranges are inclusive. The builder builds
# the floor, three walls and the ceiling; the fourth wall (camera side, z = 0) stays open.
# `triangles` is the most the kit's own geometry (shell, baseboards, wear and use details built by
# scene3d/builder/kits.py, plus the fixtures of its light presets) adds to a room; it enters the
# room budget. The E2E test checks the builder stays under it.
KITS = {
    "sala-servidor": {"size": {"min": [2.0, 2.0, 2.4], "max": [8.0, 8.0, 3.6]}, "triangles": 60_000,
                      "label": "sala de servidor (piloto Pixel, F2)"},
    "escritorio-pequeno": {"size": {"min": [2.4, 2.4, 2.4], "max": [8.0, 8.0, 3.6]}, "triangles": 60_000,
                           "label": "escritório pequeno"},
}

# Room surfaces that take a material asset.
SURFACES = ("floor", "walls", "ceiling")

# ---------------------------------------------------------------- camera rigs

# Fields each rig accepts (besides "rig"); "required" ones must be present. `available` False
# means the rig is part of the plan but its builder and lint do not exist yet: the validator
# refuses it with camera.rig_not_available instead of letting a render start (F3 adds the
# lateral dolly with the pillar; the lint already projects per frame through camera_at()).
RIGS = {
    "static": {"available": True, "required": ("height", "focal", "distance"),
               "optional": ("x", "tilt")},
    "dolly-lateral": {"available": False, "phase": "F3",
                      "required": ("height", "focal", "distance", "speed", "hiddenCut"),
                      "optional": ("x", "tilt")},
}
CAMERA_SPEEDS = ("constant",)
HIDDEN_CUTS = ("pillar", "none")
FOCAL_RANGE_MM = (12.0, 200.0)       # 35 mm-equivalent (diagonal), see scene3d.lint.projection
CAMERA_HEIGHT_RANGE_M = (0.2, 3.5)
CAMERA_DISTANCE_RANGE_M = (-8.0, 12.0)   # z of the camera; negative = inside the room
CAMERA_TILT_RANGE_DEG = (-45.0, 45.0)

# ---------------------------------------------------------------- looks, lights, events

LOOKS = ("escritorio-dia", "escritorio-noite", "sala-servidor-fria")

LIGHT_PRESETS = ("teto-fluorescente", "luz-pratica-teto", "luz-de-tela", "janela-dia")

# Event actions. `target` names a light of the room (its id); "blackout" cuts the frame to black
# and has no target. `duration` in seconds; the default is the action's.
EVENT_ACTIONS = {
    "flicker": {"target": True, "duration": 0.6},
    "off": {"target": True, "duration": None},       # stays off until the room ends or "on"
    "on": {"target": True, "duration": None},
    "blackout": {"target": False, "duration": 0.5},
}

# ---------------------------------------------------------------- cast

CAST_MODES = ("layer", "card")
# Typical standing height used by the N0 lint when cast[].height is absent. It is a planning
# figure for the projection, not a measurement of a person.
TYPICAL_PERSON_HEIGHT_M = 1.75
PERSON_HEIGHT_RANGE_M = (1.0, 2.2)

# ---------------------------------------------------------------- limits

MAX_ROOMS = 12
MAX_PROPS = 64
MAX_LIGHTS = 8
MAX_EVENTS = 32
MAX_CAST = 4
ID_PATTERN = r"^[a-z0-9][a-z0-9-]{0,31}$"
SLOT_PATTERN = r"^[a-z0-9][a-z0-9_-]{0,31}$"
ASSET_ID_PATTERN = r"^[a-z0-9][a-z0-9_-]{0,63}$"
SEED_MAX = 2**31 - 1
DURATION_RANGE_S = (0.1, 120.0)

# Video memory budget of one room (section 7.10, safeguard 2: EEVEE can crash the driver without
# warning when it runs out of video memory). Counted in the units F0 measured
# (benchmarks.md, section 10): textures in "2k equivalents" (pixels / 2048^2, x4 when float) of the
# distinct assets the room shows plus the look's HDRI, and triangles of every prop instance plus
# the kit's own geometry. Above `error` the validator refuses the scene; above `warning` it warns.
#
# Decided by the user on 16/12/2026 (F0 proposal c, decision log of docs/modulo-cenario-3d.md):
# 64 equivalents and 4 M triangles for the error, 48 and 3 M for the warning, sized for 85% of
# the 8 GB card minus 1.25 GiB for the rest of the machine. Change only this constant.
ROOM_BUDGET = {"texture2k": {"warning": 48, "error": 64},
               "triangles": {"warning": 3_000_000, "error": 4_000_000}}
# Forecast of the Blender process's VRAM peak in MiB (benchmarks.md, section 10): base + per 2k
# equivalent + per million triangles. Cycles was within 2% of the measurement in the test room;
# EEVEE overestimates (it counts the shader of each material). Shown in the budget messages and
# usable by the scheduler declaration (F1.5).
VRAM_MODEL = {"cycles": {"baseMiB": 2622, "perTexture2kMiB": 16, "perMillionTrianglesMiB": 179},
              "eevee": {"baseMiB": 1381, "perTexture2kMiB": 48, "perMillionTrianglesMiB": 113}}


def vram_forecast_mib(engine: str, texture2k: float, triangles: int) -> int:
    m = VRAM_MODEL["eevee" if engine == "workbench" else engine]
    return int(round(m["baseMiB"] + m["perTexture2kMiB"] * texture2k + m["perMillionTrianglesMiB"] * triangles / 1e6))


# ---------------------------------------------------------------- render profiles

# The preview ladder of section 7.9 as render profiles of the builder input. The engine, the
# samples, the resolution and the threads belong to the profile, never to the scene document,
# so a preview and the delivery read the same document (section 7.6). `select` says whether a
# profile renders chosen `frames` or a frame `range`.
#
# Numbers from F0 (benchmarks.md, sections 2, 3 and 6):
# - Workbench `samples` is the anti-aliasing level (scene.display.render_aa "8"); clay, 0.04 s/frame.
# - EEVEE 64 TAA samples at 540x960 (0.3 s/frame).
# - Cycles HIP 64 samples, OIDN on the GPU with albedo + normal, fixed seed: no visible noise or
#   flicker in the test room at ~6.1 s/frame in 1080x1920 (section 3 and 4).
# - threads: Blender `-t` and FFmpeg `-threads`, fixed per profile (section 7.11, rule 7): the
#   desktop's 12 logical threads over its 2 CPU slots (choice 3 of section 3). They enter the cache
#   key and never follow the load of the moment; libx264 bytes depend on them.
# Changing any value here changes the cache keys of that profile, which is intended.
#
# `queue`: "short" profiles are previews and enter the render queue as one short job; "long" ones
# enter as one turn per take (section 7.10), so a preview fits between two takes.
# `determinism`: "exact" profiles must repeat the same pixels bit for bit (Workbench, F0 section
# 5); "tolerance" ones (EEVEE, Cycles GPU + OIDN GPU) are compared with FRAME_TOLERANCE.
# `encode`: FFmpeg settings class of the range profiles (render/encode.py), like the animation
# engine's draft/delivery.
PROFILES = {
    "N0": {"engine": None, "select": None, "label": "lint geométrico (sem Blender)"},
    "N1": {"engine": "workbench", "samples": 8, "threads": 6, "width": 540, "height": 960,
           "select": "frames", "queue": "short", "determinism": "exact", "label": "esboço"},
    "N2": {"engine": "workbench", "samples": 8, "threads": 6, "width": 540, "height": 960,
           "select": "range", "queue": "short", "determinism": "exact", "encode": "draft", "label": "animatic"},
    "N3": {"engine": "eevee", "samples": 64, "threads": 6, "width": 540, "height": 960,
           "select": "frames", "queue": "short", "determinism": "tolerance", "label": "aparência"},
    "N4": {"engine": "cycles", "samples": 64, "threads": 6, "width": 1080, "height": 1920,
           "select": "frames", "maxFrames": 3, "perTake": True, "queue": "short", "determinism": "tolerance",
           "label": "quadro de prova"},
    "N5": {"engine": "cycles", "samples": 64, "threads": 6, "width": 1080, "height": 1920,
           "select": "range", "maxFrames": 60, "queue": "short", "determinism": "tolerance", "encode": "delivery",
           "label": "trecho final"},
    "N6": {"engine": "eevee", "samples": 64, "threads": 6, "width": 540, "height": 960,
           "select": "range", "queue": "long", "determinism": "tolerance", "encode": "draft",
           "label": "rascunho completo"},
    "N7": {"engine": "cycles", "samples": 64, "threads": 6, "width": 1080, "height": 1920,
           "select": "range", "queue": "long", "determinism": "tolerance", "encode": "delivery", "label": "entrega"},
}
ENGINES = ("workbench", "eevee", "cycles")
# Per-frame seconds of each engine measured in F0 (regime) and a fixed cost per Blender session;
# the render command's process timeout is TIMEOUT_FACTOR times their sum (section 7.10,
# safeguard 4: a hung Blender is an error, never a silent quality drop).
SECONDS_PER_FRAME = {"workbench": 0.05, "eevee": 0.7, "cycles": 6.2}
SESSION_SECONDS = 15.0
TIMEOUT_FACTOR = 6.0

# How two renders of the same input are compared (render/images.py, `compare`). Decided by the user
# on 16/12/2026: EEVEE, Cycles on the GPU and OIDN on the GPU do not repeat bit for bit, so those
# profiles accept at most 2 levels of 255 per channel, at most 8% of pixels different and PSNR
# >= 60 dB; Workbench (the profiles marked "exact") must repeat the same pixel hash. The share was
# 6% (F0 proposal a, from 5.4% measured in the F0 room) and went to 8% the same day, after the F1
# server room measured 6.34-6.37% with Cycles + OIDN GPU (1 level, PSNR 64.7 dB). Change only this
# constant.
FRAME_TOLERANCE = {"maxLevel": 2, "maxPixelShare": 0.08, "minPsnrDb": 60.0}

# Names accepted by the render-input builder (CLI); the render input itself always carries the
# canonical id, so `draft` and `N6` share one cache entry.
PROFILE_ALIASES = {"lint": "N0", "sketch": "N1", "animatic": "N2", "look": "N3", "proof": "N4",
                   "segment": "N5", "draft": "N6", "delivery": "N7"}


def canonical_profile(name: str) -> str | None:
    if name in PROFILES:
        return name
    return PROFILE_ALIASES.get(name)
