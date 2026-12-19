"""Render engines chosen by the profile (bpy): Workbench (N1, N2), EEVEE (N3, N6) and Cycles HIP
(N4, N5, N7), each with its block of settings (docs/index.html#cenario-3d-render; benchmarks.md).

Settings that decide the pixels are all set here, every run: `--factory-startup` ignores the
machine's preferences, so nothing is inherited from whoever used Blender last.

Cycles (F0, sections 1-5):
- only the HIP device whose name contains the RX's name is enabled. With factory settings Cycles
  ticks every device, including the Ryzen iGPU; splitting tiles with it is slower and breaks
  per-machine determinism. HIP_VISIBLE_DEVICES=0 (set by scene3d/render/blender.py) already hides
  the iGPU from HIP; the name check is the second lock. No silent CPU fallback: a missing RX or
  OIDN without a GPU device is an error, never a slower or noisier render.
- HIP-RT on (7% faster, same image), 64 fixed samples without adaptive sampling, the input's seed
  NOT animated (flicker is judged with a fixed seed), OIDN on the GPU with albedo + normal and the
  ACCURATE prefilter, persistent data inside the session (the BVH and textures stay between the
  frames of one take).
EEVEE: TAA samples of the profile, ray tracing and shadows on (F0 calibration settings).
Workbench: clay (single colour) with the studio light, cavity and shadow, so the sketch reads
shapes and scale; `samples` is the anti-aliasing level.

Common: output PNG RGB 8 bits, no metadata stamp (the stamp would change the bytes of identical
renders), fixed `threads` from the profile, no compositor or sequencer.
"""
from __future__ import annotations

try:
    import bpy
except ImportError:          # imported by the pure-Python tests (implementation tables) only
    bpy = None


class EngineError(RuntimeError):
    pass


def _common(scene, profile: dict) -> None:
    r = scene.render
    r.resolution_x, r.resolution_y = profile["width"], profile["height"]
    r.resolution_percentage = 100
    r.fps = 30
    r.fps_base = 1.0
    r.film_transparent = False
    r.use_compositing = False
    r.use_sequencer = False
    r.threads_mode = "FIXED"
    r.threads = profile["threads"]
    s = r.image_settings
    s.file_format = "PNG"
    s.color_mode = "RGB"
    s.color_depth = "8"
    s.compression = 15
    for prop in r.bl_rna.properties:
        if prop.identifier.startswith("use_stamp") and not prop.is_readonly:
            setattr(r, prop.identifier, False)


def workbench(scene, profile: dict, seed: int, gpu_name: str) -> dict:
    _common(scene, profile)
    scene.render.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    sh.light = "STUDIO"
    sh.color_type = "SINGLE"
    sh.single_color = (0.8, 0.8, 0.8)
    sh.show_cavity = True
    sh.cavity_type = "WORLD"
    sh.show_shadows = True
    scene.display.render_aa = str(profile["samples"])
    return {"engine": "BLENDER_WORKBENCH", "renderAa": scene.display.render_aa}


def eevee(scene, profile: dict, seed: int, gpu_name: str) -> dict:
    _common(scene, profile)
    scene.render.engine = "BLENDER_EEVEE"
    e = scene.eevee
    e.taa_render_samples = profile["samples"]
    e.use_raytracing = True
    e.use_shadows = True
    return {"engine": "BLENDER_EEVEE", "samples": e.taa_render_samples}


def cycles(scene, profile: dict, seed: int, gpu_name: str) -> dict:
    _common(scene, profile)
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "HIP"
    prefs.refresh_devices()
    prefs.use_hiprt = True
    devices = []
    for d in prefs.get_devices_for_type("HIP"):
        d.use = d.type == "HIP" and gpu_name in d.name
        devices.append({"name": d.name, "type": d.type, "use": d.use})
    if not any(d["use"] for d in devices):
        raise EngineError(f"nenhum dispositivo HIP com {gpu_name!r} no nome: {devices}. O Cycles não cai para a "
                          "CPU em silêncio; confira o driver e HIP_VISIBLE_DEVICES")
    if not prefs.has_oidn_gpu_devices():
        raise EngineError("o OIDN não tem dispositivo de GPU: a entrega exige o filtro de ruído na GPU (F0)")
    c = scene.cycles
    c.device = "GPU"
    c.samples = profile["samples"]
    c.use_adaptive_sampling = False
    c.seed = seed
    c.use_animated_seed = False
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.denoising_prefilter = "ACCURATE"
    c.denoising_use_gpu = True
    scene.render.use_persistent_data = True
    return {"engine": "CYCLES", "samples": c.samples, "seed": c.seed, "hiprt": prefs.use_hiprt,
            "denoiseGpu": c.denoising_use_gpu, "devices": devices}


# registry.PROFILES engines -> builder (test_builder keeps the keys equal to registry.ENGINES)
ENGINES = {"workbench": workbench, "eevee": eevee, "cycles": cycles}


def gpu_platform() -> dict:
    """Backend and renderer of this session (Vulkan on the RX, F0 section 1)."""
    try:
        import gpu
        try:
            gpu.platform.backend_type_get()
        except SystemError:
            gpu.init()
        return {"backend": gpu.platform.backend_type_get(), "renderer": gpu.platform.renderer_get(),
                "vendor": gpu.platform.vendor_get(), "version": gpu.platform.version_get()}
    except Exception as error:     # GPU module unavailable before the first GPU render in -b
        return {"error": repr(error)}
