"""Pure arithmetic of the Cenário 3D F0: frame-time summaries, preview-ladder costs, sample choice
and the VRAM budget proposal. No Blender, no processes, no files: covered by scene3d/bench/tests.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass

FPS = 30
TYPICAL_TAKE_SECONDS = 8.0
# A foreign CPU share above this during a run means another agent was busy: repeat the run (task
# rule). The idle desktop (browser, Discord, the agents' own shells) sits at 4-7 %; our GPU sampler
# is counted as ours, not foreign.
EXTERNAL_LOAD_LIMIT = 0.10
# Long GPU-bound runs are flagged instead of repeated: one core of foreign load barely moves a GPU
# frame time, and repeating a 10-minute ladder for it costs more than it fixes.
REPEAT_MAX_SECONDS = 180.0


def should_repeat(external_share: float, wall_seconds: float, cpu_bound: bool) -> bool:
    return external_share > EXTERNAL_LOAD_LIMIT and (cpu_bound or wall_seconds <= REPEAT_MAX_SECONDS)


def frame_summary(seconds: list[float]) -> dict:
    """First frame (pays shader compilation, kernel load and BVH build) apart from the steady state."""
    if not seconds:
        raise ValueError("no frames")
    rest = seconds[1:] or seconds
    steady = statistics.median(rest)
    return {"first": round(seconds[0], 3), "steady": round(steady, 3),
            "firstOverhead": round(max(0.0, seconds[0] - steady), 3), "count": len(seconds)}


def launch_costs(spawn: float, script: float, built: float, end: float, exited: float) -> dict:
    """Fixed costs of one Blender session from wall-clock marks (seconds since the epoch)."""
    for name, a, b in (("script", spawn, script), ("built", script, built), ("end", built, end), ("exited", end, exited)):
        if b < a:
            raise ValueError(f"marks out of order at {name}: {a} > {b}")
    return {"boot": round(script - spawn, 3), "build": round(built - script, 3), "render": round(end - built, 3),
            "quit": round(exited - end, 3), "total": round(exited - spawn, 3)}


@dataclass(frozen=True)
class PreviewLevel:
    """One rung of the preview ladder (docs/index.html#cenario-3d-escada) as F0 measures it, 8 s take."""

    level: str
    profile: str  # key of the measured profile whose per-frame time applies
    frames: int  # frames rendered for one take
    note: str


def preview_ladder(take_seconds: float = TYPICAL_TAKE_SECONDS) -> list[PreviewLevel]:
    take_frames = int(round(take_seconds * FPS))
    return [
        PreviewLevel("N1", "workbench-540", 6, "esboço: 6 quadros-chave em clay"),
        PreviewLevel("N2", "workbench-540", take_frames, "animatic: o take inteiro a 30 fps"),
        PreviewLevel("N3", "eevee-540", 6, "aparência: 6 quadros-chave"),
        PreviewLevel("N4", "cycles-gpu-1080", 3, "quadro de prova: 3 quadros na qualidade da entrega"),
        PreviewLevel("N5", "cycles-gpu-1080", 2 * FPS, "trecho final: 2 s na qualidade da entrega"),
        PreviewLevel("N6", "eevee-540", take_frames, "rascunho completo: o take inteiro em 540x960"),
        PreviewLevel("N7", "cycles-gpu-1080", take_frames, "entrega: o take inteiro em 1080x1920"),
    ]


def estimate_level(level: PreviewLevel, profiles: dict[str, dict]) -> dict:
    """Seconds for one take: one Blender session (fixed cost: boot + build + first-frame overhead)
    plus the steady per-frame time for every frame. `profiles[name]` holds `fixed` and `steady`."""
    profile = profiles[level.profile]
    total = profile["fixed"] + profile["steady"] * level.frames
    return {"level": level.level, "profile": level.profile, "frames": level.frames, "fixed": round(profile["fixed"], 1),
            "perFrame": round(profile["steady"], 3), "total": round(total, 1), "note": level.note}


def pick_samples(ladder: list[dict], min_ssim: float, max_noise_ratio: float) -> int | None:
    """Smallest sample count whose denoised frame is within `min_ssim` of the reference and whose
    residual grain is at most `max_noise_ratio` x the reference's. Rows: {samples, ssim, noise};
    the reference row has `reference: True`. None when no rung qualifies."""
    reference = [row for row in ladder if row.get("reference")]
    if len(reference) != 1:
        raise ValueError("exactly one reference rung is required")
    ref_noise = reference[0]["noise"]
    for row in sorted((r for r in ladder if not r.get("reference")), key=lambda r: r["samples"]):
        if row["ssim"] >= min_ssim and row["noise"] <= ref_noise * max_noise_ratio:
            return row["samples"]
    return None


def fit_line(xs: list[float], ys: list[float]) -> tuple[float, float]:
    """Least-squares (intercept, slope)."""
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("need at least two points")
    mean_x, mean_y = statistics.fmean(xs), statistics.fmean(ys)
    sxx = sum((x - mean_x) ** 2 for x in xs)
    if sxx == 0:
        raise ValueError("xs are all equal")
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / sxx
    return mean_y - slope * mean_x, slope


def propose_vram_budget(card_mib: float, desktop_mib: float, limit_share: float, render_base_mib: float,
                        mib_per_texture_2k: float, mib_per_million_triangles: float) -> dict:
    """Scene limits for the validator, derived from the measured slopes.

    usable = card x limit_share - desktop (what Windows, the browser and the compositor keep resident).
    The scene may use what is left after the engine's own base (kernels, film buffers at 1080x1920,
    the test room). Half goes to textures and half to geometry, so neither alone can exhaust it; the
    result is rounded down to keep a margin, never up.
    """
    usable = card_mib * limit_share - desktop_mib
    headroom = usable - render_base_mib
    if headroom <= 0:
        raise ValueError(f"no headroom: usable {usable:.0f} MiB, engine base {render_base_mib:.0f} MiB")
    textures = math.floor(headroom / 2 / mib_per_texture_2k) if mib_per_texture_2k > 0 else None
    triangles = math.floor(headroom / 2 / mib_per_million_triangles * 10) / 10 if mib_per_million_triangles > 0 else None
    return {"usableMiB": round(usable), "headroomMiB": round(headroom), "max2kTextures": textures,
            "maxMillionTriangles": triangles}
