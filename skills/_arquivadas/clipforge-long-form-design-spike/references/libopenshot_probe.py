"""Compare a synthetic trim and overlay in libopenshot and FFmpeg on Windows."""

import argparse
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter


WIDTH = 320
HEIGHT = 180
FPS = 24
SAMPLES = ((0.5, "red", "red"), (1.5, "red", "blue"),
           (2.5, "green", "blue"), (3.5, "green", "green"))
ROOT = Path(__file__).resolve().parents[3] / "artifacts" / "milestone-0b"


def ffmpeg(*args, capture=False):
    return subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *map(str, args)],
        check=True, capture_output=capture, timeout=45,
    ).stdout


def render_openshot(output):
    import openshot
    from PyQt5.QtWidgets import QApplication

    application = QApplication([])
    fps = openshot.Fraction(FPS, 1)
    timeline = openshot.Timeline(WIDTH, HEIGHT, fps, 48000, 2, openshot.LAYOUT_STEREO)
    clips = []
    for name, layer, position, start, end in (
        ("red", 1, 0, 0.5, 2.5), ("green", 1, 2, 0, 2), ("blue", 2, 1, 0, 2),
    ):
        clip = openshot.Clip(str(output / (name + ".mp4")))
        clip.Id(name)
        clip.Layer(layer)
        clip.Position(position)
        clip.Start(start)
        clip.End(end)
        if layer == 2:
            clip.scale_x = openshot.Keyframe(0.5)
            clip.scale_y = openshot.Keyframe(0.5)
            clip.gravity = openshot.GRAVITY_BOTTOM_RIGHT
        timeline.AddClip(clip)
        # The C++ timeline retains pointers to these Python-owned clips.
        clips.append(clip)

    timeline.Open()
    try:
        seek_ms = []
        for seconds, _, _ in reversed(SAMPLES):
            started = perf_counter()
            frame = timeline.GetFrame(round(seconds * FPS) + 1)
            seek_ms.append(round((perf_counter() - started) * 1000, 2))
            frame.Save(str(output / f"preview-{seconds}.png"), 1.0)

        writer = openshot.FFmpegWriter(str(output / "openshot.mp4"))
        writer.SetVideoOptions("libx264", WIDTH, HEIGHT, fps, 500_000)
        writer.Open()
        try:
            started = perf_counter()
            for frame_number in range(1, 4 * FPS + 1):
                writer.WriteFrame(timeline.GetFrame(frame_number))
            render_ms = round((perf_counter() - started) * 1000, 2)
        finally:
            writer.Close()
    finally:
        timeline.Close()
    (output / "openshot.json").write_text(json.dumps({
        "version": openshot.OPENSHOT_VERSION_FULL,
        "previewTimesSeconds": [sample[0] for sample in reversed(SAMPLES)],
        "seekMs": seek_ms,
        "renderMs": render_ms,
    }), encoding="utf-8")
    application.quit()


def run_bundled_python(portable_root, output):
    # The portable build embeds CPython 3.8 and its SWIG binding is tied to that ABI.
    lib = portable_root / "lib"
    os.environ["PATH"] = os.pathsep.join(map(str, (lib, portable_root, os.environ["PATH"])))
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_PLUGIN_PATH"] = str(portable_root)
    os.environ["OMP_NUM_THREADS"] = "2"
    with os.add_dll_directory(str(portable_root)), os.add_dll_directory(str(lib)):
        runtime = ctypes.PyDLL(str(lib / "libpython3.8.dll"))
        runtime.Py_SetPath.argtypes = (ctypes.c_wchar_p,)
        runtime.Py_SetPath.restype = None
        runtime.Py_SetPath(os.pathsep.join(map(str, (lib / "library.zip", lib, portable_root))))
        args = [str(portable_root / "openshot-qt-cmd.exe"), "-E", "-S", __file__, "--engine", str(output)]
        argv = (ctypes.c_wchar_p * len(args))(*args)
        runtime.Py_Main.argtypes = (ctypes.c_int, ctypes.POINTER(ctypes.c_wchar_p))
        runtime.Py_Main.restype = ctypes.c_int
        return runtime.Py_Main(len(args), argv)


def channel_at(path, x, y, seconds=None):
    seek = [] if seconds is None else ["-ss", seconds]
    pixels = ffmpeg(*seek, "-i", path, "-vf", f"crop=2:2:{x}:{y},scale=1:1,format=rgb24",
                    "-frames:v", 1, "-f", "rawvideo", "pipe:1", capture=True)
    if len(pixels) != 3 or max(pixels) < 100:
        raise RuntimeError(f"Expected a clear color in {path.name} at ({x}, {y}) and {seconds}s")
    return ("red", "green", "blue")[pixels.index(max(pixels))]


def compare(portable_root, output):
    output.mkdir(parents=True, exist_ok=True)
    for name, color in (("red", "red"), ("green", "lime"), ("blue", "blue")):
        ffmpeg("-f", "lavfi", "-i", f"color={color}:size={WIDTH}x{HEIGHT}:rate={FPS}:duration=3",
               "-c:v", "libx264", "-threads", 2, output / (name + ".mp4"))

    subprocess.run([sys.executable, __file__, "--embedded", portable_root, output],
                   check=True, timeout=60)
    started = perf_counter()
    ffmpeg("-i", output / "red.mp4", "-i", output / "green.mp4", "-i", output / "blue.mp4",
           "-filter_complex_threads", 2, "-filter_complex",
           "[0:v]trim=start=0.5:duration=2,setpts=PTS-STARTPTS[a];"
           "[1:v]trim=duration=2,setpts=PTS-STARTPTS[b];[a][b]concat=n=2[base];"
           "[2:v]trim=duration=2,scale=160:90,setpts=PTS-STARTPTS+1/TB[overlay];"
           "[base][overlay]overlay=x=160:y=90:eof_action=pass",
           "-c:v", "libx264", "-threads", 2, output / "ffmpeg.mp4")
    ffmpeg_ms = round((perf_counter() - started) * 1000, 2)

    for seconds, base, corner in SAMPLES:
        for path, seek in ((output / "ffmpeg.mp4", seconds), (output / "openshot.mp4", seconds),
                           (output / f"preview-{seconds}.png", None)):
            actual = (channel_at(path, 20, 20, seek), channel_at(path, 280, 160, seek))
            if actual != (base, corner):
                raise RuntimeError(f"{path.name} at {seconds}s: got {actual}, expected {(base, corner)}")

    report = json.loads((output / "openshot.json").read_text(encoding="utf-8"))
    report.update({"ffmpegMsIncludingStartup": ffmpeg_ms, "validatedColorSamples": 6 * len(SAMPLES)})
    (output / "comparison.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


def artifact_path(value):
    path = Path(value).resolve()
    if ROOT not in path.parents:
        raise argparse.ArgumentTypeError(f"Expected a child directory of {ROOT}")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--compare", nargs=2, type=artifact_path, metavar=("PORTABLE_ROOT", "OUTPUT"))
    action.add_argument("--embedded", nargs=2, type=artifact_path, help=argparse.SUPPRESS)
    action.add_argument("--engine", type=artifact_path, help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.compare:
        compare(*options.compare)
    elif options.embedded:
        raise SystemExit(run_bundled_python(*options.embedded))
    else:
        render_openshot(options.engine)
