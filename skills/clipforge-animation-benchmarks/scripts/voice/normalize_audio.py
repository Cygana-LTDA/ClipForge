"""Loudness-normalize generated clips to -16 LUFS for fair listening.

Standard library plus FFmpeg. For every raw clip with a valid manifest record
and no normalized copy yet, FFmpeg's loudnorm filter *measures* integrated
loudness and true peak, then one linear gain brings the clip to -16 LUFS (the
target of worker/narration/narrate.py). A plain gain keeps each model's own
dynamics; loudnorm's dynamic mode would compress them and blur expressiveness
differences between systems. When the gain would push peaks above the
ceiling (Kokoro's peaks sit ~18 dB above its loudness), a fast peak limiter
with auto make-up disabled catches only those peaks and the record says so
(`peakLimited`). Capping the gain instead would leave such clips 3-4 LU
quieter, which listeners hear as "worse".

Not a timed measurement: runs without the heavy-measurement lock.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
from pathlib import Path

import bench_common as common

TARGET_LUFS = -16.0
PEAK_CEILING = -1.0


def measure(ffmpeg: str, path: Path) -> dict:
    result = subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-i", str(path), "-af",
                             f"loudnorm=I={TARGET_LUFS}:TP={PEAK_CEILING}:LRA=11:print_format=json", "-f", "null", "-"],
                            capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)
    matches = re.findall(r"\{[^{}]+\}", result.stderr)
    if not matches:
        raise ValueError(f"No loudness statistics for {path.name}")
    stats = json.loads(matches[-1])
    return {"lufs": float(stats["input_i"]), "truePeakDb": float(stats["input_tp"])}


def gain_for(lufs: float, true_peak: float, target: float = TARGET_LUFS, ceiling: float = PEAK_CEILING) -> tuple[float, bool]:
    """Gain in dB to reach the target, and whether peaks then need the limiter."""
    if not math.isfinite(lufs):
        raise ValueError("Clip is silent or too short to measure")
    gain = target - lufs
    return gain, true_peak + gain > ceiling


def filter_chain(gain: float, limited: bool) -> str:
    chain = f"volume={gain:.3f}dB"
    if limited:
        # alimiter works on sample peaks: limit 0.5 dB under the true-peak
        # ceiling to leave room for inter-sample overs. level=0 disables the
        # automatic make-up gain, so loudness stays where the volume put it.
        chain += f",alimiter=limit={10 ** ((PEAK_CEILING - 0.5) / 20):.4f}:attack=5:release=50:level=0"
    return chain


def normalize_clip(ffmpeg: str, raw: Path, output: Path) -> dict:
    before = measure(ffmpeg, raw)
    gain, limited = gain_for(before["lufs"], before["truePeakDb"])
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".tmp.wav")

    def render(current_gain: float) -> dict:
        subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw), "-af",
                        filter_chain(current_gain, limited), "-c:a", "pcm_s16le", str(temporary)], check=True)
        return measure(ffmpeg, temporary)

    after = render(gain)
    # The limiter removes some loudness with the peaks; one corrective pass
    # (deterministic, measured) brings limited clips back to the target.
    if limited and abs(after["lufs"] - TARGET_LUFS) > 0.3:
        gain += TARGET_LUFS - after["lufs"]
        after = render(gain)
    temporary.replace(output)
    return {"inputLufs": round(before["lufs"], 2), "inputTruePeakDb": round(before["truePeakDb"], 2), "gainDb": round(gain, 3),
            "peakLimited": limited, "outputLufs": round(after["lufs"], 2), "outputTruePeakDb": round(after["truePeakDb"], 2)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice-root", type=Path, required=True)
    parser.add_argument("--voice", action="append", help="Default: every voice with a manifest")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    args = parser.parse_args()
    voices = args.voice or sorted(path.stem for path in (args.voice_root / "manifests").glob("*.jsonl"))
    for voice in voices:
        done = common.latest_by_key(common.read_jsonl(args.voice_root / "loudness" / f"{voice}.jsonl"), "rawFile")
        count = 0
        for record in common.latest_by_key(common.read_jsonl(args.voice_root / "manifests" / f"{voice}.jsonl")).values():
            if record.get("status") != "ok":
                continue
            raw = args.voice_root / "raw" / voice / record["rawFile"]
            clip = args.voice_root / "clips" / voice / record["rawFile"]
            if not raw.exists():
                continue
            raw_sha = common.sha256_file(raw)
            previous = done.get(record["rawFile"])
            if previous and previous.get("rawSha256") == raw_sha and clip.exists():
                continue
            try:
                entry = {"rawFile": record["rawFile"], "key": record["key"], "rawSha256": raw_sha, **normalize_clip(args.ffmpeg, raw, clip),
                         "clipSha256": None}
                entry["clipSha256"] = common.sha256_file(clip)
            except (ValueError, subprocess.CalledProcessError) as error:
                entry = {"rawFile": record["rawFile"], "key": record["key"], "rawSha256": raw_sha, "error": str(error)[:300]}
            common.append_jsonl(args.voice_root / "loudness" / f"{voice}.jsonl", entry)
            count += 1
        print(json.dumps({"voice": voice, "normalized": count}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
