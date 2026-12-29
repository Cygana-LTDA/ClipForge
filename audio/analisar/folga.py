"""Quanto a música fica embaixo da voz enquanto alguém fala, medido na mistura separada nas duas (audio/editar/mistura_ffmpeg.py)."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import numpy as np

GAP_MIN = 18.0             # dB the music must sit under the voice while the voice is active
VOICE_ACTIVE = -10.0       # voice momentary loudness within this of its p90 counts as "speaking"
_PTS = re.compile(r"pts_time:([0-9.]+)")
_M = re.compile(r"lavfi\.r128\.M=(-?[0-9.]+|-?inf|nan)")


def momentary(path: Path) -> np.ndarray:
    """Momentary loudness (LUFS, 400 ms window, BS.1770) every 100 ms: array of (t, M)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af",
                        "asetnsamples=n=4800,ebur128=metadata=1,ametadata=mode=print:key=lavfi.r128.M", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"loudness scan failed for {path}: {r.stderr[-600:]}")
    out, t = [], None
    for line in r.stderr.splitlines():
        m = _PTS.search(line)
        if m:
            t = float(m.group(1)); continue
        m = _M.search(line)
        if m and t is not None:
            try:
                v = float(m.group(1))
            except ValueError:
                v = -120.0
            out.append((t, v if np.isfinite(v) else -120.0)); t = None
    return np.array(out, dtype=np.float64).reshape(-1, 2)


def voice_music_gap(voice_m: np.ndarray, music_m: np.ndarray, target: float = GAP_MIN) -> dict:
    """Gap (dB) between the voice bus and the ducked music bus in the 100 ms steps where the voice
    is active (within VOICE_ACTIVE dB of its 90th percentile and above -45 LUFS). Median and 10th
    percentile (the closest moments)."""
    n = min(len(voice_m), len(music_m))
    v, m = voice_m[:n, 1], music_m[:n, 1]
    if not n or m.max() < -70:
        return {"music": False}
    p90 = float(np.percentile(v[v > -70], 90)) if (v > -70).any() else -120.0
    active = (v >= p90 + VOICE_ACTIVE) & (v > -45)
    if not active.any():
        return {"music": True, "activeSteps": 0}
    g = v[active] - np.maximum(m[active], -90.0)
    return {"music": True, "activeSteps": int(active.sum()), "medianDb": round(float(np.median(g)), 1),
            "p10Db": round(float(np.percentile(g, 10)), 1), "minDb": round(float(g.min()), 1),
            "shareUnder": round(float((g < target).mean()), 3), **({} if target == GAP_MIN else {"targetDb": target})}


def render_buses(voice: Path, music: Path, filter_graph: str, out_dir: Path) -> tuple[Path, Path]:
    """voice.wav + music.wav -> the voice bus and the ducked music bus of the mix (before loudnorm).
    `filter_graph` is bus_filter of audio/editar/mistura_ffmpeg.py."""
    out_dir.mkdir(parents=True, exist_ok=True)
    vb, mb = out_dir / "bus_voice.wav", out_dir / "bus_music.wav"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(voice), "-i", str(music), "-filter_complex", filter_graph,
                        "-map", "[voiceBus]", "-c:a", "pcm_s16le", str(vb), "-map", "[musicBus]", "-c:a", "pcm_s16le", str(mb)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"bus render failed: {r.stderr[-600:]}")
    return vb, mb
