"""The render command of the Cenário 3D: `python -m scene3d.render` (see __main__.py).

- pipeline.py  validate -> render input -> queue -> Blender -> PNG or MP4 with hashes, cache.
- blender.py   the Blender command (Vulkan on the RX, HIP_VISIBLE_DEVICES=0), timeout, cancel.
- encode.py    PNG sequence -> H.264 (h264_amf, libx264 fallback), ffprobe before promotion.
- images.py    pixel hash and the determinism comparison (exact or registry.FRAME_TOLERANCE).
- queue.py     the machine's render queue through render_lock.py's public interface.
- tools.py     where Blender, FFmpeg and the cache are.

Pure Python outside Blender; the Blender side is scene3d/builder.
"""
