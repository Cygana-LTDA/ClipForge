"""One benchmark job inside Blender: build the test room, configure a render profile, render frames.

    blender -b --factory-startup --gpu-backend <opengl|vulkan> [--gpu-device <id> --gpu-device-no-fallback]
            -t <threads> -P scene3d/bench/blender/job.py -- <job.json>

The job file is written by `scene3d/bench/bench.py` (the orchestrator); this script never reads
user documents or downloads anything. It writes `<out>/result.json` with wall-clock marks
(time.time(), comparable with the orchestrator's spawn time), per-frame render seconds, the
devices Cycles actually enabled and the GPU backend/renderer the session got.

Why preferences are set here and not saved: `--factory-startup` ignores the user's
preferences and add-ons, so the Cycles device choice must be made in every run. That is
also what makes the run reproducible on a machine where someone ticked the iGPU in the UI.
"""

from __future__ import annotations

import json
import os
import sys
import time
import traceback

T_SCRIPT = time.time()

import bpy  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import room  # noqa: E402


def _engine_id(kind: str) -> str:
    available = {item.identifier for item in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    if kind == "EEVEE":
        # 4.2-4.4 named the new EEVEE BLENDER_EEVEE_NEXT; 5.x is back to BLENDER_EEVEE.
        return "BLENDER_EEVEE" if "BLENDER_EEVEE" in available else "BLENDER_EEVEE_NEXT"
    return {"CYCLES": "CYCLES", "WORKBENCH": "BLENDER_WORKBENCH"}[kind]


def _configure_cycles_devices(job: dict) -> list[dict]:
    """Enables only the GPU whose name contains job['gpuName'] (the RX), never the Ryzen iGPU or the CPU.

    Cycles lists the iGPU as a second HIP device and, with factory settings, ticks every device.
    Rendering on both splits tiles between an 8 GB card and an iGPU that borrows system RAM:
    slower, and the iGPU's driver differs, which breaks per-machine determinism.
    """
    prefs = bpy.context.preferences.addons["cycles"].preferences
    scene = bpy.context.scene
    if job["device"] == "CPU":
        scene.cycles.device = "CPU"
        prefs.compute_device_type = "NONE"
        return [{"name": "CPU", "type": "CPU", "use": True}]
    prefs.compute_device_type = "HIP"
    prefs.refresh_devices()
    prefs.use_hiprt = bool(job.get("hiprt", False))
    chosen = []
    for device in prefs.get_devices_for_type("HIP"):
        device.use = device.type == "HIP" and job["gpuName"] in device.name
        chosen.append({"name": device.name, "type": device.type, "id": device.id, "use": device.use})
    if not any(d["use"] for d in chosen):
        raise RuntimeError(f"no HIP device matching {job['gpuName']!r}: {chosen}")
    scene.cycles.device = "GPU"
    return chosen


def _configure(job: dict) -> dict:
    scene = bpy.context.scene
    render = scene.render
    render.engine = _engine_id(job["engine"])
    render.resolution_x, render.resolution_y = job["width"], job["height"]
    render.resolution_percentage = 100
    render.fps = 30
    render.film_transparent = False
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGB"
    render.image_settings.color_depth = "8"
    render.use_compositing = False
    render.use_sequencer = False
    # Metadata (date, render time, hostname...) goes into the PNG text chunks by default and
    # would make byte hashes differ between identical renders.
    for prop in render.bl_rna.properties:
        if prop.identifier.startswith("use_stamp") and not prop.is_readonly:
            setattr(render, prop.identifier, False)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "None"
    facts: dict = {"engine": render.engine}

    if job["engine"] == "CYCLES":
        cycles = scene.cycles
        facts["devices"] = _configure_cycles_devices(job)
        cycles.samples = job["samples"]
        cycles.use_adaptive_sampling = bool(job.get("adaptive", False))
        cycles.seed = job.get("seed", 7)
        cycles.use_animated_seed = False  # fixed seed: docs/index.html#cenario-3d-determinismo
        cycles.use_denoising = bool(job.get("denoise", True))
        if cycles.use_denoising:
            cycles.denoiser = "OPENIMAGEDENOISE"
            cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
            cycles.denoising_prefilter = "ACCURATE"
            cycles.denoising_use_gpu = bool(job.get("denoiseGpu", True))
        if job.get("lightPaths") == "fast":
            # Tested delivery preset (fewer bounces, no caustics, indirect clamp). F0 result: only 7 %
            # faster and 0.8 % darker in the test room, so delivery keeps the default light paths
            # (benchmarks.md §3). Kept so the comparison can be repeated on other rooms.
            cycles.max_bounces = 4
            cycles.diffuse_bounces = 3
            cycles.glossy_bounces = 2
            cycles.transmission_bounces = 4
            cycles.volume_bounces = 0
            cycles.transparent_max_bounces = 8
            cycles.caustics_reflective = False
            cycles.caustics_refractive = False
            cycles.sample_clamp_indirect = 10.0
        facts["lightPaths"] = job.get("lightPaths", "default")
        # Persistent data keeps the BVH and textures between the frames of one session, as a
        # take rendered in one Blender process would.
        render.use_persistent_data = bool(job.get("persistent", True))
        facts.update({"samples": cycles.samples, "adaptive": cycles.use_adaptive_sampling, "seed": cycles.seed,
                      "denoise": cycles.use_denoising, "denoiseGpu": getattr(cycles, "denoising_use_gpu", None),
                      "hiprt": bpy.context.preferences.addons["cycles"].preferences.use_hiprt if job["device"] == "GPU" else False,
                      "oidnGpuAvailable": bpy.context.preferences.addons["cycles"].preferences.has_oidn_gpu_devices()})
    elif job["engine"] == "EEVEE":
        eevee = scene.eevee
        eevee.taa_render_samples = job.get("samples", 64)
        if hasattr(eevee, "use_raytracing"):
            eevee.use_raytracing = bool(job.get("raytracing", True))
        if hasattr(eevee, "use_shadows"):
            eevee.use_shadows = True
        if job.get("eeveeGi") == "fast":
            # Calibration attempt: surfaces lit only by bounce light (the ceiling of a room with
            # down-facing lamps) come out ~60 % darker in EEVEE than in Cycles. F0 result: screen-space
            # fast GI changed nothing with ray tracing on (benchmarks.md §9).
            eevee.use_fast_gi = True
            eevee.fast_gi_method = "GLOBAL_ILLUMINATION"
            eevee.ray_tracing_method = "SCREEN"
        facts["eeveeGi"] = job.get("eeveeGi", "default")
        facts.update({"samples": eevee.taa_render_samples, "raytracing": getattr(eevee, "use_raytracing", None)})
    else:
        shading = scene.display.shading
        shading.light = "STUDIO"
        shading.color_type = job.get("workbenchColor", "SINGLE")  # SINGLE = clay (N1/N2)
        scene.display.render_aa = "8"
        facts.update({"workbenchColor": shading.color_type})
    return facts


def _triangles(scene) -> int:
    """Triangles after triangulation (an n-gon counts n - 2), the unit of the VRAM budget."""
    import numpy as np

    total = 0
    for obj in scene.objects:
        if obj.type == "MESH" and len(obj.data.polygons):
            sizes = np.empty(len(obj.data.polygons), np.int64)
            obj.data.polygons.foreach_get("loop_total", sizes)
            total += int((sizes - 2).sum())
    return total


def _gpu_platform() -> dict:
    """GPU backend and renderer of this session. In -b the Python gpu module is only usable after
    gpu.init(); it attaches to the same backend/device Blender picked (--gpu-backend, --gpu-device)."""
    try:
        import gpu

        try:
            gpu.platform.backend_type_get()
        except SystemError:
            gpu.init()
        return {"backend": gpu.platform.backend_type_get(), "vendor": gpu.platform.vendor_get(),
                "renderer": gpu.platform.renderer_get(), "version": gpu.platform.version_get(),
                "deviceType": gpu.platform.device_type_get()}
    except Exception as error:  # GPU module unavailable before the first GPU render in -b
        return {"error": repr(error)}


def _render_frame(scene, frame: int, path: str) -> float:
    scene.frame_set(frame)
    scene.render.filepath = path
    start = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    return time.perf_counter() - start


def _isolate_person_pass(job: dict) -> None:
    """Second render of the `layer` case: only the person card, camera-visible, on a transparent film.
    Stands in for the filmed plate as the camera sees it, so the 2D composite lands in the same place."""
    scene = bpy.context.scene
    for obj in scene.objects:
        if obj.type in {"MESH", "EMPTY"} and obj.name != "person":
            obj.hide_render = True
    person = scene.objects["person"]
    person.visible_camera = True
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"


def main() -> None:
    job_path = sys.argv[sys.argv.index("--") + 1]
    with open(job_path, encoding="utf-8") as stream:
        job = json.load(stream)
    out = job["out"]
    os.makedirs(out, exist_ok=True)
    result: dict = {"tScript": T_SCRIPT, "blender": bpy.app.version_string, "job": job, "frames": []}
    try:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if job.get("room", True):
            result["room"] = room.build_room(job["assets"])
        else:
            # Engine base for the VRAM budget: kernels, film and denoiser buffers with almost no scene.
            room.add_floor_only()
        frames = job["frames"]
        # The dolly spans `dollyFrames` (default: up to the last rendered frame). A run that renders
        # only part of a longer move must pass the full length, or its camera would move faster.
        room.add_camera(job.get("camera", "static"), job.get("dollyFrames", max(frames)))
        if job.get("person"):
            result["person"] = room.add_person(job["person"])
        if job.get("stress"):
            result["stress"] = room.add_stress(job["stress"].get("textures", 0), job["stress"].get("triangles", 0))
        result["config"] = _configure(job)
        scene = bpy.context.scene
        result["polygons"] = sum(len(o.data.polygons) for o in scene.objects if o.type == "MESH")
        result["triangles"] = _triangles(scene)
        result["images"] = [{"name": i.name, "size": list(i.size), "float": i.is_float, "channels": i.channels}
                            for i in bpy.data.images if i.users and i.size[0]]
        result["tBuilt"] = time.time()
        if job.get("ladder"):
            # Sample ladder: one frame at increasing sample counts in the same session, so the
            # kernel load and BVH build are paid once and every rung sees identical data.
            result["ladder"] = []
            for samples in job["ladder"]:
                scene.cycles.samples = samples
                path = os.path.join(out, f"s{samples:05d}.png")
                seconds = _render_frame(scene, frames[0], path)
                result["ladder"].append({"samples": samples, "seconds": seconds, "file": path})
                print(f"SCENE3D_BENCH ladder {samples} {seconds:.3f}s", flush=True)
            frames = []
        for frame in frames:
            path = os.path.join(out, f"f{frame:04d}.png")
            seconds = _render_frame(scene, frame, path)
            result["frames"].append({"frame": frame, "seconds": seconds, "file": path, "t": time.time()})
            print(f"SCENE3D_BENCH frame {frame} {seconds:.3f}s", flush=True)
        if job.get("person") == "layer" and job.get("personPass", True):
            _isolate_person_pass(job)
            for frame in frames[:1]:
                path = os.path.join(out, f"person_f{frame:04d}.png")
                result["personPass"] = {"frame": frame, "seconds": _render_frame(scene, frame, path), "file": path}
        result["gpu"] = _gpu_platform()
        result["ok"] = True
    except Exception:
        result["ok"] = False
        result["error"] = traceback.format_exc()
        print(result["error"], file=sys.stderr, flush=True)
    result["tEnd"] = time.time()
    with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as stream:
        json.dump(result, stream, indent=1)
    if not result["ok"]:
        sys.exit(3)


main()
