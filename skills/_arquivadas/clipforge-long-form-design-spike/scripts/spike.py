"""Prepare or serve the local, disposable long-form editor prototype."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from time import perf_counter


SKILL = Path(__file__).resolve().parents[1]
REPO = SKILL.parents[1]
OUTPUT = REPO / "artifacts" / "milestone-0b"
SITE = OUTPUT / "site"
MEDIA = SITE / "public" / "media"
FRONTEND_MODULES = REPO / "frontend" / "node_modules"
DIMENSIONS = (640, 360)
ASSETS = ("studio", "process", "archive")


def run(executable, args, *, capture=False, cwd=None):
    return subprocess.run(
        [executable, *map(str, args)], check=True, capture_output=capture, cwd=cwd
    ).stdout


def ffmpeg(args, *, capture=False):
    return run("ffmpeg", ["-hide_banner", "-loglevel", "error", "-y", *args], capture=capture)


def timed(name, metrics, operation):
    start = perf_counter()
    result = operation()
    metrics[name] = round((perf_counter() - start) * 1000, 2)
    return result


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def extract_peaks(proxy):
    audio = ffmpeg(["-i", proxy, "-vn", "-ac", 1, "-ar", 8000, "-f", "s16le", "-"], capture=True)
    samples = memoryview(audio).cast("h")
    # A 125 ms bucket is simple enough to calculate in the media job and cache separately.
    peaks = [max(map(abs, samples[i:i + 1000])) for i in range(0, len(samples), 1000)]
    ceiling = max(peaks)
    if len(peaks) < 120 or not ceiling:
        raise ValueError("Fixture audio is truncated or silent")
    return {"bucketMs": 125, "peaks": [round(value / ceiling, 4) for value in peaks[:120]]}


def build_media():
    MEDIA.mkdir(parents=True, exist_ok=True)
    source = OUTPUT / "source.mp4"
    proxy = MEDIA / "proxy.mp4"
    waveform = MEDIA / "waveform.json"
    files = [source, proxy, waveform, *(MEDIA / f"{asset}.jpg" for asset in ASSETS)]
    manifest = OUTPUT / "media-metrics.json"
    ffmpeg_version = run("ffmpeg", ["-version"], capture=True).decode().splitlines()[0]
    key = {"scriptSha256": digest(Path(__file__)), "ffmpeg": ffmpeg_version}
    if manifest.exists():
        previous = json.loads(manifest.read_text(encoding="utf-8"))
        if previous.get("input") == key and all(
            file.exists() and previous["files"].get(file.name, {}).get("sha256") == digest(file) for file in files
        ):
            print(f"Mídia validada pelo manifesto {manifest}", flush=True)
            return

    metrics = {}
    encode = ["-c:v", "libx264", "-preset", "veryfast", "-threads", 2, "-pix_fmt", "yuv420p"]
    strip = ",".join(
        f"drawbox=x=0:y=0:w=iw:h=30:color={color}:t=fill:enable='gte(t,{start})'"
        for start, color in [(0, "steelblue"), (5, "goldenrod"), (10, "mediumpurple")]
    )
    timed("syntheticSourceMs", metrics, lambda: ffmpeg([
        "-f", "lavfi", "-i", "testsrc2=size=960x540:rate=24",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
        "-t", 15, "-vf", strip, "-af", "volume='0.15+0.8*abs(sin(t))':eval=frame",
        *encode, "-crf", 20, "-c:a", "aac", source,
    ]))
    timed("proxyMs", metrics, lambda: ffmpeg([
        "-i", source, "-vf", f"scale={DIMENSIONS[0]}:{DIMENSIONS[1]}", *encode,
        "-crf", 26, "-g", 24, "-sc_threshold", 0, "-c:a", "aac", "-b:a", "64k",
        "-movflags", "+faststart", proxy,
    ]))
    for index, asset in enumerate(ASSETS):
        timed(f"thumbnail-{asset}Ms", metrics, lambda: ffmpeg([
            "-ss", index * 5 + 1, "-i", proxy,
            "-frames:v", 1, "-vf", "scale=160:90", "-update", 1, MEDIA / f"{asset}.jpg",
        ]))
    waveform.write_text(json.dumps(timed("waveformMs", metrics, lambda: extract_peaks(proxy))), encoding="utf-8")
    streams = json.loads(run("ffprobe", ["-v", "error", "-show_streams", "-of", "json", proxy], capture=True))["streams"]
    video = next(stream for stream in streams if stream["codec_type"] == "video")
    if (video["width"], video["height"]) != DIMENSIONS or float(video["duration"]) != 15 or video["avg_frame_rate"] != "24/1":
        raise ValueError("Unexpected media fixture dimensions, duration or sample clock")
    metadata = {
        "input": key,
        "proxy": {"width": video["width"], "height": video["height"], "duration": 15, "fps": 24},
        "files": {file.name: {"bytes": file.stat().st_size, "sha256": digest(file)} for file in files},
        "timings": metrics,
    }
    pending_manifest = manifest.with_suffix(".tmp")
    pending_manifest.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    pending_manifest.replace(manifest)
    print(f"Medições de mídia gravadas em {manifest}", flush=True)


def prepare_site():
    if not (FRONTEND_MODULES / "vite" / "bin" / "vite.js").is_file():
        raise SystemExit("Instale as dependências existentes com npm ci em frontend.")
    shutil.copytree(SKILL / "prototype", SITE, dirs_exist_ok=True)
    node_modules = SITE / "node_modules"
    if node_modules.exists():
        if node_modules.resolve() != FRONTEND_MODULES.resolve():
            raise SystemExit(f"O diretório {node_modules} precisa apontar para {FRONTEND_MODULES}.")
    elif os.name == "nt":
        # Creating a directory junction needs no Windows symlink privilege.
        environment = dict(os.environ, CLIPFORGE_SPIKE_MODULES=str(node_modules), CLIPFORGE_FRONTEND_MODULES=str(FRONTEND_MODULES))
        subprocess.run([
            "powershell.exe", "-NoProfile", "-Command",
            "New-Item -ItemType Junction -Path $env:CLIPFORGE_SPIKE_MODULES -Target $env:CLIPFORGE_FRONTEND_MODULES -ErrorAction Stop | Out-Null",
        ], env=environment, check=True)
    else:
        node_modules.symlink_to(FRONTEND_MODULES, target_is_directory=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["media", "serve", "build"])
    parser.add_argument("--port", type=int, default=5181)
    args = parser.parse_args()
    if args.command == "media":
        build_media()
    else:
        prepare_site()
        vite = FRONTEND_MODULES / "vite" / "bin" / "vite.js"
        if args.command == "build":
            run("node", [vite, "build"], cwd=SITE)
        else:
            run("node", [vite, "--host", "127.0.0.1", "--port", args.port, "--strictPort"], cwd=SITE)


if __name__ == "__main__":
    main()
