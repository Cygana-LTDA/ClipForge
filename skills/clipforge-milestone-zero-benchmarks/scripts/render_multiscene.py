"""Create and validate a disposable ten-scene narrated render with FFmpeg."""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

import psutil


COLORS = ["0x183153", "0x5f0f40", "0x0f4c5c", "0x6a4c93", "0x386641", "0x9a031e", "0x3d405b", "0x264653", "0x7f5539", "0x1d3557"]


def run_measured(command: list[str]) -> tuple[str, float]:
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    peak = 0
    tracked = psutil.Process(process.pid)
    while process.poll() is None:
        try:
            peak = max(peak, tracked.memory_info().rss)
        except psutil.Error:
            pass
        time.sleep(0.05)
    stdout, stderr = process.communicate()
    if process.returncode:
        raise RuntimeError(f"Command failed ({process.returncode}): {' '.join(command)}\n{stderr[-4000:]}")
    return stdout, peak / 1024 / 1024


def stamp(value: float) -> str:
    millis = round(value * 1000)
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    seconds, millis = divmod(millis, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--narration", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--font-file", type=Path, default=Path("C:/Windows/Fonts/arial.ttf"))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    probe, probe_peak = run_measured([args.ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(args.narration)])
    narration_seconds = float(probe.strip())
    scene_seconds = max(2.0, narration_seconds / 10)
    scene_paths = []
    peaks = [probe_peak]
    if not args.font_file.is_file():
        raise FileNotFoundError(f"Render font not found: {args.font_file}")
    # The static Windows FFmpeg build has no usable Fontconfig default, so the
    # benchmark pins a local system font instead of relying on host discovery.
    font_filter = args.font_file.resolve().as_posix().replace(":", "\\:").replace("'", "\\'")
    for index, color in enumerate(COLORS, 1):
        scene = args.output_dir / f"scene-{index:02d}.mp4"
        if not scene.exists():
            _, peak = run_measured([args.ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={color}:s=1280x720:r=30:d={scene_seconds:.3f}", "-vf", f"drawtext=fontfile='{font_filter}':text='Scene {index:02d}':fontcolor=white:fontsize=72:x=(w-text_w)/2:y=(h-text_h)/2", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(scene)])
            peaks.append(peak)
        scene_paths.append(scene)

    concat_file = args.output_dir / "scenes.ffconcat"
    concat_file.write_text("ffconcat version 1.0\n" + "".join(f"file '{path.resolve().as_posix()}'\n" for path in scene_paths), encoding="utf-8")
    subtitles = args.output_dir / "captions.srt"
    cues = []
    for index in range(10):
        cues.extend([str(index + 1), f"{stamp(index * scene_seconds)} --> {stamp((index + 1) * scene_seconds)}", f"ClipForge Marco 0 — scene {index + 1}", ""])
    subtitles.write_text("\n".join(cues), encoding="utf-8")

    final = args.output_dir / "ten-scene-poc.mp4"
    subtitle_filter = subtitles.resolve().as_posix().replace(":", "\\:").replace("'", "\\'")
    _, final_peak = run_measured([args.ffmpeg, "-y", "-v", "error", "-safe", "0", "-f", "concat", "-i", str(concat_file), "-i", str(args.narration), "-f", "lavfi", "-i", "sine=frequency=196:sample_rate=48000", "-filter_complex", f"[0:v]subtitles='{subtitle_filter}'[v];[1:a]volume=1.0[n];[2:a]volume=0.035[m];[n][m]amix=inputs=2:duration=first[a]", "-map", "[v]", "-map", "[a]", "-t", f"{narration_seconds:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "160k", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(final)])
    peaks.append(final_peak)
    metadata, validation_peak = run_measured([args.ffprobe, "-v", "error", "-show_entries", "format=duration:stream=index,codec_type,codec_name,width,height", "-of", "json", str(final)])
    peaks.append(validation_peak)
    _, decode_peak = run_measured([args.ffmpeg, "-v", "error", "-i", str(final), "-f", "null", "-"])
    peaks.append(decode_peak)
    report = {"output": str(final.resolve()), "narrationSeconds": narration_seconds, "sceneCount": 10, "peakFfmpegRssMiB": round(max(peaks), 2), "ffprobe": json.loads(metadata), "decodeValid": True, "subtitlesBurnedIn": True}
    (args.output_dir / "render-results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
