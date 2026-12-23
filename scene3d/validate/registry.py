"""What a scene document may name: brands, room kits, camera rigs, light and look presets, event
actions and the render profiles of the preview ladder (docs/index.html#cenario-3d-escada).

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
# 0.2.0 (F3): the WCAG-safe flicker pattern (builder/plan.flicker_pattern) and the Workbench
# exposure that shows the light events in N1/N2 change the pixels of rooms with light events.
# 0.3.0: procedural props (equipment modelled by code, PROCEDURAL_PROPS) and their LEDs.
# 0.4.0: the shadow-only person plane stays out of the Workbench (it drew as a grey panel),
# and the parts of a glTF (`nodes`, `exclude`) are found by the node's exact name; the moving rigs
# (push-in, orbit), the live screen (`props[].screen`) and the parametric props (balcao, bancada, caixa).
# 0.4.1: with cast[].contactShadow, the shadow plane follows the soles (people[].material.follow); without
# it the pixels are those of 0.4.0.
# 0.5.0: the occlusion mask of props[].front (builder/mask.py); the rooms keep the pixels of 0.4.1.
# 0.6.0: the props and the light of the technical bench (builder/bench_props.py); no older room changes.
# 0.6.1: `exclude` also drops the children of an excluded node; only models with `exclude` can change.
BUILDER_VERSION = "0.6.1"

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

# ---------------------------------------------------------------- procedural props

# Equipment modelled by code (scene3d/builder/equipment.py), named by a prop's `procedural` field
# instead of a catalog `asset`: there is no modern electronics in CC0 and the CC BY models carry
# third-party brands (docs/index.html#cenario-3d-procedurais). No brand, no logo; labels and
# screens carry fictitious data only. They use shader materials only (no texture memory).
#
# - size: [width (x), depth (z), height (y)] in metres, the box whose bottom centre is the prop's
#   `at` (like a catalog model); the footprint the kit's clutter avoids;
# - triangles: upper bound of the prop's own geometry, counted per instance in the room budget.
#   test_equipment.py builds every kind (many seeds, the fullest rack for the cabling) and checks
#   the real count stays under it and within ~15% of it (honest, not padded); the E2E checks the
#   counts Blender measures;
# - mount: "floor" stands on its own; "rack" fits a rack slot (`parent` a rack, `slot` its lowest
#   U, `units` tall) or stands alone; "rack-cabling" needs a rack `parent` and no slot;
# - slots (racks): rack units, U1 at the bottom; a rack-mount child's ears sit on the front rails;
# - leds: the prop has LEDs, so an event may target its id (off / on / flicker, which also act on
#   the LEDs of the units mounted in it);
# - screen: the prop has a screen that may show a video (`props[].screen`, validate/screen.py): the
#   visible [width, height] and the centre of its face in the prop's own document axes, facing +z;
# - dims: the prop takes its size from the document (`props[].dims`, inside this range) and its main
#   material from the catalog (`props[].surface`). The geometry is drawn at that size, never stretched;
# - flatTop: the top of its box is a surface things stand on (the `on_surface` rule of a base room,
#   scene3d/rooms/positions.py);
# - solids: [([centre x, base y, centre z], [w, d, h])] in document axes, the parts that are not air, for
#   the same rules. Only for a kind whose box is mostly empty; the N0 still warns by the whole box.
PROCEDURAL_PROPS = {
    "rack-19": {"size": [0.6, 0.8, 2.0], "triangles": 1_900, "mount": "floor", "slots": 42, "leds": True,
                "label": "rack 19\" de 42U, porta perfurada fechada"},
    "rack-19-aberto": {"size": [0.6, 0.8, 2.0], "triangles": 1_900, "mount": "floor", "slots": 42, "leds": True,
                       "label": "rack 19\" de 42U, porta aberta"},
    "servidor-1u": {"size": [0.4826, 0.70, 0.04445], "triangles": 110, "mount": "rack", "units": 1, "leds": True,
                    "label": "servidor 1U, 4 baias"},
    "servidor-2u": {"size": [0.4826, 0.72, 0.0889], "triangles": 230, "mount": "rack", "units": 2, "leds": True,
                    "label": "servidor 2U, 8 baias"},
    "patch-panel-24": {"size": [0.4826, 0.12, 0.04445], "triangles": 800, "mount": "rack", "units": 1, "leds": False,
                       "label": "patch panel de 24 portas numeradas"},
    "switch-24": {"size": [0.4826, 0.30, 0.04445], "triangles": 150, "mount": "rack", "units": 1, "leds": True,
                  "label": "switch de 24 portas"},
    "switch-48": {"size": [0.4826, 0.30, 0.04445], "triangles": 250, "mount": "rack", "units": 1, "leds": True,
                  "label": "switch de 48 portas"},
    "organizador-cabos": {"size": [0.4826, 0.09, 0.04445], "triangles": 140, "mount": "rack", "units": 1,
                          "leds": False, "label": "organizador de cabos 1U"},
    "nobreak-2u": {"size": [0.4826, 0.55, 0.0889], "triangles": 110, "mount": "rack", "units": 2, "leds": True,
                   "label": "nobreak de rack 2U"},
    "nobreak-torre": {"size": [0.19, 0.42, 0.33], "triangles": 180, "mount": "floor", "leds": True,
                      "label": "nobreak torre"},
    "cabos-rack": {"size": [0.6, 0.8, 2.0], "triangles": 19_000, "mount": "rack-cabling", "leds": False,
                   "label": "patch cords do rack (bagunçados, alguns soltos, etiquetas à mão)"},
    "cabos-chao": {"size": [1.8, 0.4, 0.05], "triangles": 3_500, "mount": "floor", "leds": False,
                   "label": "feixe de cabos soltos no chão"},
    "carrinho-monitor": {"size": [0.6, 0.45, 1.25], "triangles": 1_300, "mount": "floor", "leds": True,
                         "screen": {"size": [0.536, 0.30], "center": [0.0, 1.208, -0.0515]},
                         "label": "carrinho com monitor (terminal fictício) e teclado"},
    "caixa-aberta": {"size": [0.45, 0.35, 0.3], "triangles": 950, "mount": "floor", "leds": False,
                     "label": "caixa de papelão aberta"},
    # Parametric: `size` is the default of the prop's `dims`, `triangles` holds at any size of the range
    # (validate/parametric.py).
    "balcao": {"size": [2.0, 0.6, 0.97], "dims": {"min": [0.6, 0.35, 0.7], "max": [4.0, 1.2, 1.3]}, "triangles": 440,
               "mount": "floor", "leds": False, "flatTop": True, "label": "balcão de atendimento fechado, com rodapé"},
    "bancada": {"size": [1.5, 0.7, 0.9], "dims": {"min": [0.6, 0.4, 0.5], "max": [3.5, 1.2, 1.2]}, "triangles": 720,
                "mount": "floor", "leds": False, "flatTop": True, "label": "bancada de trabalho com pés de aço e prateleira"},
    "caixa": {"size": [0.4, 0.3, 0.3], "dims": {"min": [0.08, 0.08, 0.04], "max": [1.5, 1.5, 1.5]}, "triangles": 60,
              "mount": "floor", "leds": False, "flatTop": True, "label": "caixa de papelão fechada, ou bloco do material de `surface`"},
    # The technical bench (builder/bench_props.py).
    "painel-ferramentas": {"size": [1.2, 0.12, 0.7], "triangles": 5_600, "mount": "floor", "leds": False,
                           "label": "painel perfurado de parede com ferramentas, potes de parafuso e solda"},
    "lupa-anel-luz": {"size": [0.6, 0.29, 0.54], "triangles": 3_300, "mount": "floor", "leds": True,
                      "solids": [([-0.2, 0.0, -0.05], [0.21, 0.22, 0.11]), ([-0.225, 0.1, -0.045], [0.11, 0.07, 0.42]),
                                 ([0.0, 0.33, 0.02], [0.57, 0.27, 0.21]), ([-0.06, 0.0, -0.125], [0.18, 0.04, 0.05])],
                      "label": "lupa de bancada com braço articulado e anel de luz"},
    "gabinete-aberto": {"size": [0.44, 0.22, 0.46], "triangles": 3_000, "mount": "floor", "leds": False,
                        "label": "gabinete de computador sem a tampa lateral, com as peças à vista"},
    "manta-trabalho": {"size": [0.62, 0.4, 0.05], "triangles": 3_050, "mount": "floor", "leds": False,
                       "label": "manta antiestática com cooler, memórias, multímetro, pinça e parafusos"},
}
PROCEDURAL_MOUNTS = ("floor", "rack", "rack-cabling")

# ---------------------------------------------------------------- camera rigs

# Fields each rig accepts (besides "rig"); "required" ones must be present. `available` False
# means the rig is registered but its builder and lint do not exist yet: the validator
# refuses it with camera.rig_not_available instead of letting a render start. Every
# registered rig is available. The push-in depends on the ad enlarging the filmed person (layer) with the
# camera (scene_move.py of the vertical ad): left at her size, the floor slides 107 px of 1920 under her
# feet with the default `travel`. In the orbit she stays still, so its axis goes on her mark (feet_slide_px
# in validate/moves.py: 6 px).
RIGS = {
    "static": {"available": True, "required": ("height", "focal", "distance"),
               "optional": ("x", "tilt")},
    # F3. `inset` and `pillarWidth` are optional with the defaults of DOLLY, so a document written
    # before them keeps its meaning. `x` is not a dolly field: the path decides x per frame.
    "dolly-lateral": {"available": True, "phase": "F3",
                      "required": ("height", "focal", "distance", "speed", "hiddenCut"),
                      "optional": ("tilt", "inset", "pillarWidth")},
    # Slow straight push-in and short orbit around a point (validate/moves.py). No pillar: each room
    # plays its own move from start to end and the change of room is a dry cut.
    "push-in": {"available": True,
                "required": ("height", "focal", "distance"), "optional": ("x", "tilt", "travel")},
    "orbit": {"available": True,
              "required": ("height", "focal", "distance", "pivot"), "optional": ("x", "tilt", "angle")},
}
# Moving rigs. `travel`: metres the camera advances along its own view axis in each room. `pivot`: z of
# the vertical axis the orbit turns around (the subject), always in the centre of the frame; `angle`:
# degrees of the whole arc, positive from the left to the right. Above 20 degrees the open fourth wall
# and the kit's undressed sides come into view, and the filmed person, who stays flat, gives it away.
# `wallMargin`: how far the lens stays from the walls.
MOVES = {"travel": 0.35, "travelRange": (0.05, 1.5), "angle": 12.0, "angleRange": (-20.0, 20.0), "minAngle": 1.0,
         "pivotRange": (-12.0, 2.0), "minRadius": 0.8, "wallMargin": 0.15}

# Live screen (`props[].screen`, validate/screen.py; docs/index.html#cenario-3d-tela). Frames are
# extracted `width` px wide whatever the screen takes of the picture: at 26 mm the cart's screen fills
# 236 px of the frame at 3 m and 710 px at 1 m, so the texture always has more pixels than the picture
# shows (the renderer reduces it; it never enlarges a small one). `brightness` multiplies
# builder/screen.STRENGTH.
SCREEN = {"width": 960, "brightness": 1.0, "brightnessRange": (0.2, 3.0), "maxStart": 3600.0}
# "constant": the camera crosses each room at a constant speed (the speed may differ from room to
# room; the jump happens while the pillar covers the frame). "smooth": the same, but the move
# eases in on the first room and out on the last one (one room alone: ease in and out).
CAMERA_SPEEDS = ("constant", "smooth")
HIDDEN_CUTS = ("pillar", "none")

# Lateral dolly (F3, docs/index.html#cenario-3d-pilastra). The rooms stand side by
# side along x, in scene order, each in its own frame; between two rooms the partition wall comes
# forward to `clearance` metres in front of the camera track and ends in the pillar, a flat dark
# face `pillarWidth` wide that passes in front of the lens and hides the change of room (and of
# take: each take renders in its own Blender session, scene3d.lint.dolly explains why the pillar
# keeps a take's pixels free of its neighbours). The camera runs from pillar to pillar; on the
# first and last room it starts and stops `inset` metres inside the outer side walls.
# - pillarWidth default 0.6 m, range 0.3 to 1.5 m (the author widens it when a fast take fails
#   the pillar rule below);
# - clearance 0.35 m: close enough to fill the 26 mm frame with a 0.6 m face (the face covers the
#   frame while the camera is within width/2 - clearance x tan(half field of view) of its centre),
#   far enough from the 0.02 m near clip;
# - minDistance: the dolly camera stands outside the rooms (distance >= 0.6 m), so the partition
#   has room to come forward before the pillar face;
# - pillarHeight 4.0 m: above the tallest kit (3.6 m), whatever the neighbour's height, so a room
#   never depends on its neighbour's size (scene3d.lint.dolly);
# - inset 0.5 m default, 0 to 2 m;
# - pillarColor: linear RGB of the pillar's emission. Lighting-independent on purpose: a lit face
#   would take the light of each room and jump at the cut, which is exactly what it hides.
DOLLY = {"pillarWidth": 0.6, "pillarWidthRange": (0.3, 1.5), "clearance": 0.35, "minDistance": 0.6,
         "pillarHeight": 4.0, "inset": 0.5, "insetRange": (0.0, 2.0), "pillarColor": (0.030, 0.020, 0.013)}
# Hard rule of the pillar (docs/index.html#cenario-3d-pilastra): the frames fully covered by the pillar around each cut,
# counted from the projection of every frame (N0) with PILLAR_MARGIN_PX of margin on every edge of
# the 1080x1920 frame. A cut needs at least PILLAR_MIN_COVER_FRAMES covered frames in a row that
# contain it, with at least PILLAR_MIN_SIDE_FRAMES on each side.
# Measured on 16/12/2026 on the RX 9060 XT (scene3d/tests/test_e2e_dolly.py, scene
# fixtures/e2e/deslize-tres-salas.json): Cycles at 1080x1920 (N5) and EEVEE at 540x960 (N6 MP4)
# render the pillar where the N0 projection puts it (covered share within 0.2% of the frame in
# Cycles; the edge within 1 px of 540 in EEVEE); every frame the rule calls covered is pillar from edge to
# edge; the last frame before the cut and the first after it differ by at most 4-6 levels (the
# H.264 of two chunks). So one covered frame on each side already hides the cut in the render.
# The rule asks two per side, four in all, because the cut of the finished ad may land one frame
# off the scene's (the validator accepts a one-frame difference between the rooms and the edit,
# docs/index.html#cenario-3d-documento): with two per side, the frame on either side of the actual cut is still pillar.
# Margin: 8 px of the 1080 px frame (4 px at 540), four times the measured edge error, against
# anti-aliasing and the denoiser at the pillar's edge.
PILLAR_MIN_COVER_FRAMES = 4
PILLAR_MIN_SIDE_FRAMES = 2
PILLAR_MARGIN_PX = 8
# Lint warning (docs/index.html#cenario-3d-lint, the camera speed behind the caption): image speed of the
# back wall, the background behind the caption band, in px per frame of the 1080 px wide frame.
# 12 px/frame crosses the frame width in 3 s. A planning number for the user to judge, not a
# measurement.
DOLLY_SPEED_WARN_PX = 12.0
# Lint warning (cast.feet_slide): how far the floor may run under a person in layer mode during an orbit
# (moves.feet_slide_px). In the proof with the cut-out dummy the feet looked planted at 5.5 px (mark 0.1 m
# off the axis); 0.2 m off already slides 23 px.
FEET_SLIDE_WARN_PX = 12.0
# Lint warning (person.enlarged): how much larger than recorded a person in layer mode may appear, the layer's
# scale times the push-in's growth. The ad works on the recording resized to 1080 px wide, so above 1 there are
# fewer recorded pixels than shown ones; a recording narrower than that (cast[].recordedWidth) starts already
# enlarged, and a wider one has no more to give. Planning number: 10% more is not seen on a phone; a person at full size
# passes it with the default `travel` (1.14 in the pilot's framing).
PERSON_ENLARGE_WARN = 1.10
RECORDED_WIDTH_RANGE_PX = (16, 16384)
# Visible text of catalog models (scene3d.lint.text, docs/index.html#cenario-3d-catalogo): the
# largest glyph of a model's text (catalog `text.glyph`) projected at the nearest corner of its box,
# in px of the 1080x1920 frame. Above this a third-party brand is an error of the validator and
# other text a warning of the N0 lint. 6 px of cap height on a phone-sized vertical video is at the
# edge of reading a word, and the glyph is an upper bound (nearest corner, rounded-up glyph). A
# planning number, not a measurement: the boards and the user's approval still judge the frame.
TEXT_MAX_GLYPH_PX = 6.0
FOCAL_RANGE_MM = (12.0, 200.0)       # 35 mm-equivalent (diagonal), see scene3d.lint.projection
CAMERA_HEIGHT_RANGE_M = (0.2, 3.5)
CAMERA_DISTANCE_RANGE_M = (-8.0, 12.0)   # z of the camera; negative = inside the room
CAMERA_TILT_RANGE_DEG = (-45.0, 45.0)

# ---------------------------------------------------------------- looks, lights, events

LOOKS = ("escritorio-dia", "escritorio-noite", "sala-servidor-fria")

LIGHT_PRESETS = ("teto-fluorescente", "luz-pratica-teto", "luz-de-tela", "janela-dia", "luz-de-lupa")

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

# Video memory budget of one room (docs/index.html#cenario-3d-memoria: EEVEE can crash the driver without
# warning when it runs out of video memory). Counted in the units F0 measured
# (benchmarks.md, section 10): textures in "2k equivalents" (pixels / 2048^2, x4 when float) of the
# distinct assets the room shows plus the look's HDRI, and triangles of every prop instance plus
# the kit's own geometry. Above `error` the validator refuses the scene; above `warning` it warns.
#
# Decided by the user on 16/12/2026 (F0 proposal c; docs/index.html#cenario-3d-memoria):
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


# What a preview's Blender job declares to the machine scheduler (docs/index.html#agendador-regras), from the
# budget of the room it renders instead of the table row's ceiling (job-resources.json `blender-preview`, sized
# for a room AT the budget limit): a small room's preview then fits beside a build of the vertical ad, and a room
# near the limit still asks for about the whole ceiling. Peaks of the whole process tree (the render command and
# Blender), base + per 2k equivalent + per million triangles, plus a measured margin.
# - EEVEE: the slopes of benchmarks.md section 10 (VRAM_MODEL; RAM 34 MiB per 2k equivalent and up to 240 MiB per
#   million triangles), RAM base 546 MiB of the empty scene.
# - Workbench (clay, no image textures on the card): VRAM 350 MiB + EEVEE's per-triangle slope; RAM 20 MiB per 2k
#   equivalent (the slope measured between the small room and the pilot's).
# Measured 19/12/2026 on the desktop with scheduler.py --measure, measurement lock held, 12 frames, no cache, the
# pilot's person layer on, three rooms of the sala-servidor kit (T = 2k equivalents, M = million triangles):
#   room              T      M      N1 RAM / VRAM    N3 RAM / VRAM
#   small           3.1   0.06        509 / 285        902 / 1440
#   pilot (rack)   31.0   0.12      1 043 / 348      1 697 / 1905
#   large          60.3   3.37      1 669 / 247      2 845 / 2538
# The model before the margin fell short only on RAM, by at most 236 MiB (EEVEE, small room: the Python process of
# the command and the person's sequence are not in section 10); the margin covers that with room for the run to run
# variation (the pilot's EEVEE VRAM was 2.3 GiB in an earlier run). VRAM never exceeded the model; its margin is the
# noise of the card's counter, which also counts the other programs. Cycles keeps the row's ceiling (not measured
# here: returns None). The protective limits of machine.json (85%) are not touched by any of this.
SCHEDULER_MODEL = {
    "workbench": {"ramBaseMiB": 546, "ramPerTexture2kMiB": 20, "ramPerMillionTrianglesMiB": 240,
                  "vramBaseMiB": 350, "vramPerTexture2kMiB": 0, "vramPerMillionTrianglesMiB": 113},
    "eevee": {"ramBaseMiB": 546, "ramPerTexture2kMiB": 34, "ramPerMillionTrianglesMiB": 240,
              "vramBaseMiB": VRAM_MODEL["eevee"]["baseMiB"], "vramPerTexture2kMiB": VRAM_MODEL["eevee"]["perTexture2kMiB"],
              "vramPerMillionTrianglesMiB": VRAM_MODEL["eevee"]["perMillionTrianglesMiB"]},
}
SCHEDULER_MARGIN_MIB = {"ram": 384, "vram": 128}


def scheduler_declaration(engine: str, budgets: list[dict]) -> dict | None:
    """{"ramMiB", "vramMiB"} for the scheduler (SCHEDULER_MODEL), or None (keep the table row: Cycles, or no budget
    known). `budgets` are the {"texture2k", "triangles"} of the rooms one Blender session renders; the builder
    builds one room at a time (read_factory_settings), so the peak is the largest room's."""
    m = SCHEDULER_MODEL.get(engine)
    if m is None or not budgets:
        return None
    ram = vram = 0.0
    for b in budgets:
        t, mt = float(b["texture2k"]), float(b["triangles"]) / 1e6
        ram = max(ram, m["ramBaseMiB"] + m["ramPerTexture2kMiB"] * t + m["ramPerMillionTrianglesMiB"] * mt)
        vram = max(vram, m["vramBaseMiB"] + m["vramPerTexture2kMiB"] * t + m["vramPerMillionTrianglesMiB"] * mt)
    return {"ramMiB": int(round(ram + SCHEDULER_MARGIN_MIB["ram"])),
            "vramMiB": int(round(vram + SCHEDULER_MARGIN_MIB["vram"]))}


# ---------------------------------------------------------------- render profiles

# The preview ladder (docs/index.html#cenario-3d-escada) as render profiles of the builder input. The engine, the
# samples, the resolution and the threads belong to the profile, never to the scene document,
# so a preview and the delivery read the same document. `select` says whether a
# profile renders chosen `frames` or a frame `range`.
#
# Numbers from F0 (benchmarks.md, sections 2, 3 and 6):
# - Workbench `samples` is the anti-aliasing level (scene.display.render_aa "8"); clay, 0.04 s/frame.
# - EEVEE 64 TAA samples at 540x960 (0.3 s/frame).
# - Cycles HIP 64 samples, OIDN on the GPU with albedo + normal, fixed seed: no visible noise or
#   flicker in the test room at ~6.1 s/frame in 1080x1920 (section 3 and 4).
# - threads: Blender `-t` and FFmpeg `-threads`, fixed per profile (docs/index.html#agendador-regras, rule 7): the
#   desktop's 12 logical threads over its 2 CPU slots (the user's choice for the desktop). They enter the cache
#   key and never follow the load of the moment; libx264 bytes depend on them.
# Changing any value here changes the cache keys of that profile, which is intended.
#
# `queue`: "short" profiles are previews and enter the render queue as one short job; "long" ones
# enter as one turn per take (docs/index.html#cenario-3d-render), so a preview fits between two takes.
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
# the render command's process timeout is TIMEOUT_FACTOR times their sum (docs/index.html#cenario-3d-memoria,
# safeguard 4: a hung Blender is an error, never a silent quality drop). EEVEE's number is not F0's (0.7):
# the room at the budget limit (fixtures/e2e/sala-orcamento.json) took 2.34 s per N6 frame on 21/12/2026,
# with the machine busy, too close to 6 x 0.7 s. In Cycles the same room took 10.7 s, far from 6 x 6.2 s.
SECONDS_PER_FRAME = {"workbench": 0.05, "eevee": 2.4, "cycles": 6.2}
SESSION_SECONDS = 15.0
TIMEOUT_FACTOR = 6.0
# Long renders in pieces (F3, docs/index.html#fila-recursos). The cache stays one
# MP4 chunk per take (changing a room re-renders only its take and the takes it shifts), but one
# Blender session may render several consecutive takes when opening Blender again would cost too
# much next to the work: a session keeps taking the next take while its estimated render time is
# below SESSION_MIN_WORK_FACTOR x the fixed cost of a session. Both numbers per engine are F0's,
# measured with a warm cache (benchmarks.md, section 6 and "Números para o agendador": fixed cost
# 2.1 s Workbench, 2.5 s EEVEE, 3.5 s Cycles; regime 0.041, 0.30 and 6.1 s per frame at the
# profiles' resolutions). With a factor of 10 the fixed cost stays under ~10% of a session: Cycles
# and EEVEE takes of a few seconds go one per session, the cheap Workbench animatic joins up to
# ~17 s of takes. F3.5 hands the queue over between sessions and kept the factor after reviewing it
# against these numbers: Cycles (N7) never joins, so the delivery gives way after every take; in
# EEVEE (N6) a join only happens below 25 s of work (2.8 s of take) and adds at most one take to a
# preview's wait, while a lower factor would raise the fixed cost of short takes past 10% to save
# a few seconds. Workbench (N2) is a preview (one short turn), so its factor never meets the queue.
# These are the first guess only: the times measured on the machine (render/timings.py) replace the
# regime of a kind of room already rendered; the limit of a session stays on the fixed cost below.
SESSION_OPEN_SECONDS = {"workbench": 2.1, "eevee": 2.5, "cycles": 3.5}
REGIME_SECONDS_PER_FRAME = {"workbench": 0.041, "eevee": 0.30, "cycles": 6.12}
SESSION_MIN_WORK_FACTOR = 10.0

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
