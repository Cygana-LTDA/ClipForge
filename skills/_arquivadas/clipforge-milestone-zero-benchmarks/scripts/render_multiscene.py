"""Create and validate a disposable ten-scene narrated render with FFmpeg."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

import psutil

from voice_benchmark import sha256


COLORS = ["0x183153", "0x5f0f40", "0x0f4c5c", "0x6a4c93", "0x386641", "0x9a031e", "0x3d405b", "0x264653", "0x7f5539", "0x1d3557"]
# A pulsing C-major chord provides a repeatable music bed without stock media.
MUSIC_BED = "aevalsrc='0.12*(pow(sin(PI*t/4),2)*sin(2*PI*130.81*t)+pow(sin(PI*(t+1)/4),2)*sin(2*PI*164.81*t)+pow(sin(PI*(t+2)/4),2)*sin(2*PI*196*t))':s=48000"


def run_measured(command: list[str]) -> tuple[str, float]:
    # File-backed output allows FFmpeg to report failures without blocking
    # while the parent samples its working set.
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        process = subprocess.Popen(command, stdout=stdout, stderr=stderr)
        peak = 0
        try:
            tracked = psutil.Process(process.pid)
            while process.poll() is None:
                peak = max(peak, tracked.memory_info().rss)
                time.sleep(0.05)
        except psutil.NoSuchProcess:
            pass
        if process.wait():
            stderr.seek(max(0, stderr.tell() - 4_000))
            message = stderr.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Command failed ({process.returncode}): {' '.join(command)}\n{message}")
        stdout.seek(0)
        return stdout.read().decode("utf-8"), peak / (1024 * 1024)


def stamp(value: float) -> str:
    millis = round(value * 1000)
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    seconds, millis = divmod(millis, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--narration", type=Path, required=True)
    parser.add_argument("--subtitles", type=Path, help="SRT timed against this narration")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--font-file", type=Path, default=Path("C:/Windows/Fonts/arial.ttf"))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    probe, probe_peak = run_measured([args.ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(args.narration)])
    narration_seconds = float(probe.strip())
    # At 30 fps this provides enough frames for all ten scenes even when scene
    # cuts have to round to frame boundaries.
    if narration_seconds < 4:
        raise ValueError("Ten-scene proof of concept requires at least four seconds of narration")
    scene_seconds = narration_seconds / len(COLORS)
    scene_paths = []
    peaks = [probe_peak]
    if not args.font_file.is_file():
        raise FileNotFoundError(f"Render font not found: {args.font_file}")
    identity = {"narrationSha256": sha256(args.narration), "fontSha256": sha256(args.font_file),
                "sourceSubtitlesSha256": sha256(args.subtitles) if args.subtitles else None,
                "sceneSeconds": scene_seconds, "musicBed": MUSIC_BED}
    identity_path = args.output_dir / "inputs.json"
    if identity_path.exists():
        if json.loads(identity_path.read_text(encoding="utf-8")) != identity:
            raise RuntimeError("Existing render belongs to incompatible inputs")
    elif any(args.output_dir.glob("scene-*.mp4")):
        raise RuntimeError("Existing scenes have no input manifest. Use a new output directory.")
    else:
        identity_path.write_text(json.dumps(identity, indent=2) + "\n", encoding="utf-8")

    final = args.output_dir / "ten-scene-poc.mp4"
    report_path = args.output_dir / "render-results.json"
    if final.is_file() and report_path.is_file():
        previous = json.loads(report_path.read_text(encoding="utf-8"))
        if previous.get("outputSha256") == sha256(final):
            print(json.dumps(previous))
            return 0
    # The static Windows FFmpeg build has no usable Fontconfig default, so the
    # benchmark pins a local system font instead of relying on host discovery.
    font_filter = args.font_file.resolve().as_posix().replace(":", "\\:").replace("'", "\\'")
    for index, color in enumerate(COLORS, 1):
        scene = args.output_dir / f"scene-{index:02d}.mp4"
        if not scene.exists():
            temporary = scene.with_suffix(".tmp.mp4")
            _, peak = run_measured([args.ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={color}:s=1280x720:r=30:d={scene_seconds:.3f}", "-vf", f"drawtext=fontfile='{font_filter}':text='Scene {index:02d}':fontcolor=white:fontsize=72:x=(w-text_w)/2:y=(h-text_h)/2", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(temporary)])
            os.replace(temporary, scene)
            peaks.append(peak)
        scene_paths.append(scene)

    concat_file = args.output_dir / "scenes.ffconcat"
    concat_file.write_text("ffconcat version 1.0\n" + "".join(f"file '{path.resolve().as_posix()}'\n" for path in scene_paths), encoding="utf-8")
    subtitles = args.output_dir / "captions.srt"
    if args.subtitles:
        captions = args.subtitles.read_text(encoding="utf-8-sig")
        if " --> " not in captions:
            raise ValueError("SRT must include at least one timed cue")
    else:
        cues = []
        for index in range(10):
            cues.extend([str(index + 1), f"{stamp(index * scene_seconds)} --> {stamp((index + 1) * scene_seconds)}", f"ClipForge Marco 0 — scene {index + 1}", ""])
        captions = "\n".join(cues)
    subtitles.write_text(captions, encoding="utf-8")

    temporary = final.with_suffix(".tmp.mp4")
    subtitle_filter = subtitles.resolve().as_posix().replace(":", "\\:").replace("'", "\\'")
    _, final_peak = run_measured([args.ffmpeg, "-y", "-v", "error", "-safe", "0", "-f", "concat", "-i", str(concat_file), "-i", str(args.narration), "-f", "lavfi", "-i", MUSIC_BED, "-filter_complex", f"[0:v]subtitles='{subtitle_filter}'[v];[1:a]volume=1.0[n];[2:a]volume=0.035[m];[n][m]amix=inputs=2:duration=first[a]", "-map", "[v]", "-map", "[a]", "-t", f"{narration_seconds:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "160k", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(temporary)])
    peaks.append(final_peak)
    probe, validation_peak = run_measured([args.ffprobe, "-v", "error", "-show_entries", "format=duration:stream=index,codec_type,codec_name,width,height", "-of", "json", str(temporary)])
    peaks.append(validation_peak)
    metadata = json.loads(probe)
    codecs = {(stream["codec_type"], stream["codec_name"]) for stream in metadata["streams"]}
    duration = float(metadata["format"]["duration"])
    if codecs != {("video", "h264"), ("audio", "aac")} or abs(duration - narration_seconds) > 0.1:
        raise RuntimeError("Render does not match the expected streams and duration")
    _, decode_peak = run_measured([args.ffmpeg, "-xerror", "-v", "error", "-i", str(temporary), "-f", "null", "-"])
    peaks.append(decode_peak)
    os.replace(temporary, final)
    report = {**identity, "output": str(final.resolve()), "outputSha256": sha256(final),
              "narrationSeconds": narration_seconds, "sceneCount": 10,
              "peakFfmpegRssMiB": round(max(peaks), 2), "ffprobe": metadata,
              "decodeValid": True, "subtitlesBurnedIn": True, "subtitleCues": captions.count(" --> ")}
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
