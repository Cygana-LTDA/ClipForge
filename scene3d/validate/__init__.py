"""Validators of the scene3d contracts, in pure Python (no Blender, no network).

- document.py      `clipforge.scene3d-document` v1: the whole of it, and the rules that need the whole scene
- scene.py         the resolved scene, what a valid document becomes
- timing.py        the takes it covers, how long each room lasts and where it starts
- camera.py        the rig and its fields, the path of the lateral dolly; moves.py, the other moving rigs
- room.py          one room: id, kit, size, surfaces and lights, and the order of its parts
- props.py, events.py, cast.py    the lists of a room; screen.py, parametric.py and front.py, the
                   fields only some props have
- assets.py        the reference to a catalog asset and the video memory of a room
- render_input.py  `clipforge.scene3d-render-input` v1; input_media.py, its recorded people and live screens
- build_input.py   writes that input from a valid document
- edit.py          the part of the ad's edit.json a scene depends on
- resolve.py       event frames, take hash and frame cache key
- registry.py      kits, rigs, presets, actions, profiles and pinned versions
- fields.py        the shape checks all of them share; issues.py, what they report and the JSON reader

Kept free of imports on purpose: scene3d.library imports validate.issues, and an eager import
here would make the two packages import each other.
"""
