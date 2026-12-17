"""The `bpy` builder of the Cenário 3D (docs/modulo-cenario-3d.md, 7.2 and 7.6).

Runs inside Blender only through main.py:

    blender -b --factory-startup --gpu-backend vulkan --gpu-device <RX> --gpu-device-no-fallback
            -t <profile threads> -P scene3d/builder/main.py -- --input <render-input.json>

with HIP_VISIBLE_DEVICES=0 in the environment (scene3d/render/blender.py starts it). It reads a
`clipforge.scene3d-render-input` v1, re-validates it, re-hashes the document, the edit, the
catalog and every asset file, and renders the profile's frames as PNG into the input's output
folder. It never downloads anything and never reads a file the input did not hash.

Modules:
- plan.py      pure Python: coordinates, frames of the work, light levels per frame, wear and
               use layout; tested without Blender.
- impl.py      the table of what the builder implements for each registry entry (test_builder
               keeps it equal to validate/registry.py).
- run.py       the session: validation, one scene per room, frame loop, result.json.
- engines.py, looks.py, kits.py, materials.py, assets.py, lights.py, camera.py: bpy code.

The bpy modules import bpy lazily (a guard at the top) so the pure-Python tests can import the
implementation tables; their functions only run inside Blender.
"""
