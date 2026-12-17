"""Validators of the scene3d contracts, in pure Python (no Blender, no network).

- document.py      `clipforge.scene3d-document` v1
- render_input.py  `clipforge.scene3d-render-input` v1
- edit.py          the part of the ad's edit.json a scene depends on
- resolve.py       event frames, take hash and frame cache key
- registry.py      kits, rigs, presets, actions, profiles and pinned versions

Kept free of imports on purpose: scene3d.library imports validate.issues, and an eager import
here would make the two packages import each other.
"""
