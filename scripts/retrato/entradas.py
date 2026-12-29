"""The inputs of the portrait, all made by code: no recording of anybody is in it. They are made once, by the first `grava`, and are read-only after."""
from __future__ import annotations

import math
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np

from .tarefas import PREPARE, task

# In the place of a folder in the files that must say an absolute path; `opened` writes the real one.
HERE = "@PASTA@"


def ffmpeg(*command: str, feed: bytes | None = None) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, command)], input=feed, check=True)


def person(width: int, height: int, t: float, x: float = 0.5, y: float = 0.36, shift: int = 0, face: bool = True) -> np.ndarray:
    """A figure with a face of the colour of skin that moves and speaks, before a wall with things on it. `shift` moves the whole picture."""
    unit = min(width, height)
    rows, columns = np.mgrid[0:height, 0:width].astype(np.float32)
    columns = columns + shift
    picture = np.empty((height, width, 3), np.float32)
    # The wall is blue: far from the box of the skin in Cb/Cr.
    for c, (base, side) in enumerate(((70, 30), (95, 35), (140, 40))):
        picture[..., c] = base + side * columns / width + 12 * np.sin(rows / 37) * np.sin(columns / 53)
    stripe = ((columns // (unit * 0.11)) % 2 == 0) & (rows > height * 0.82)
    picture[stripe] = (40, 60, 90)
    if not face:
        return np.clip(picture, 0, 255).astype(np.uint8)
    cx, cy = width * x + unit * 0.02 * math.sin(2 * math.pi * 0.6 * t) + shift, height * y + unit * 0.008 * math.sin(2 * math.pi * 1.1 * t)

    def put(ox, oy, rx, ry, colour):
        inside = np.clip((1 - np.hypot((columns - cx - ox * unit) / (rx * unit), (rows - cy - oy * unit) / (ry * unit))) * min(rx, ry) * unit, 0, 1)[..., None]
        picture[:] = picture * (1 - inside) + np.array(colour, np.float32) * inside
    put(0, 0.62, 0.3, 0.46, (45, 80, 60))
    put(0.26 + 0.05 * math.sin(2 * math.pi * 0.9 * t), 0.5, 0.05, 0.2, (45, 80, 60))
    put(0, 0.17, 0.055, 0.09, (196, 140, 112))
    put(0, -0.03, 0.125, 0.155, (30, 26, 28))
    put(0, 0, 0.11, 0.145, (206, 150, 122))
    for side in (-1, 1):
        put(side * 0.042, -0.025, 0.016, 0.009, (28, 28, 34))
    put(0, 0.075, 0.034, 0.006 + 0.018 * abs(math.sin(2 * math.pi * 2.3 * t)), (110, 40, 44))
    return np.clip(picture + 0.5, 0, 255).astype(np.uint8)


def speech(path: Path, seconds: float) -> Path:
    """Something with syllables, 48 kHz, mono."""
    n = int(round(seconds * 48000))
    t = np.arange(n) / 48000
    voice = sum(np.sin(2 * np.pi * 125 * h * t + h) / h for h in range(1, 12)) * np.maximum(0, np.sin(2 * np.pi * 2.3 * t)) ** 0.5 * 0.14
    noise = np.random.default_rng(11).normal(0, 0.002, n)
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        w.writeframes((np.clip(voice + noise, -1, 1) * 32767).astype("<i2").tobytes())
    return path


def film(path: Path, size: tuple[int, int], fps: int, seconds: float, picture, *output: str, sound: Path | None = None) -> Path:
    """`picture(t)` is each frame."""
    width, height = size
    encoder = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
                                *(["-i", str(sound), "-c:a", "aac", "-shortest"] if sound else []), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                                "-pix_fmt", "yuv420p", *output, str(path)], stdin=subprocess.PIPE)
    for n in range(round(fps * seconds)):
        encoder.stdin.write(picture(n / fps).tobytes())
    encoder.stdin.close()
    if encoder.wait():
        raise RuntimeError(f"o FFmpeg não gravou {path.name}")
    return path


BT709 = ("-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709")


def opened(inputs: Path, name: str, target: Path) -> Path:
    """A copy of a folder of the inputs that the code may write in, with its own path in the place of HERE."""
    shutil.copytree(inputs / name, target)
    for path in target.rglob("*.json"):
        text = path.read_text(encoding="utf-8")
        if HERE in text:
            path.write_text(text.replace(HERE, target.resolve().as_posix()), encoding="utf-8")
    return target


@task(PREPARE, seconds=390, mib=1800)
def prepare(book) -> None:
    """as gravações, o piloto e os documentos, feitos por código"""
    out = book.folder
    raw = out / "brutos"
    raw.mkdir(parents=True)
    voice = speech(raw / "voz.wav", 4.0)
    tall, wide = (1080, 1920), (1920, 1080)
    film(raw / "retrato.mp4", tall, 30, 4.0, lambda t: person(*tall, t), *BT709, sound=voice)
    film(raw / "paisagem.mp4", wide, 24, 3.0, lambda t: person(*wide, t, x=0.4, y=0.4), *BT709, sound=voice)
    film(raw / "hlg.mp4", tall, 60, 1.2, lambda t: person(*tall, t, x=0.55), "-c:v", "libx265", "-preset", "ultrafast", "-x265-params", "log-level=error:colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc", "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1",
         "-colorspace", "bt2020nc", "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", sound=voice)
    # The same picture lying on its side, with the note that turns it: what a telephone records.
    film(raw / "deitado.mp4", wide, 30, 1.0, lambda t: np.rot90(person(*tall, t, x=0.45)).copy(), *BT709)
    ffmpeg("-display_rotation", "270", "-i", raw / "deitado.mp4", "-c", "copy", raw / "girado.mp4")
    (raw / "deitado.mp4").unlink()
    film(raw / "corte.mp4", tall, 30, 2.0, lambda t: person(*tall, t) if t < 0.99 else 255 - person(*tall, t, x=0.6), *BT709, sound=voice)
    film(raw / "sem-rosto.mp4", tall, 30, 1.5, lambda t: person(*tall, t, face=False), *BT709)
    film(raw / "camera-anda.mp4", tall, 30, 3.0, lambda t: person(*tall, t, shift=round(140 * t)), *BT709)
    ffmpeg("-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-i", "-", "-frames:v", "1", "-update", "1", raw / "foto.png", feed=person(*tall, 0.4).tobytes())
    # As long as the last take of the shared examples of the ad, and small: only its keys are asked.
    ffmpeg("-f", "lavfi", "-i", "testsrc2=s=108x192:r=10:d=160", "-f", "lavfi", "-i", "sine=f=220:r=48000:d=160", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "48k", raw / "longo.mp4")

    tracks = out / "trilhas"
    tracks.mkdir()
    ffmpeg("-f", "lavfi", "-i", "sine=f=330:r=48000:d=60", "-af", "tremolo=f=2:d=0.7", "-c:a", "libmp3lame", "-b:a", "96k", tracks / "trilha.mp3")
    models = out / "modelos"
    models.mkdir()
    (models / "rvm_mobilenetv3_fp32.onnx").write_bytes(b"not a network: only its name and its sum are asked\n")
    pilot(book, out / "piloto")
    carousel(out / "carrossel", raw)


def pilot(book, target: Path) -> None:
    """The pilot of the Cenário 3D, with the figure and the voice that the module itself draws."""
    prepare_pilot = book("s3_pilot", "prepare")
    made = book.folder_of("piloto")
    prepare_pilot(made, log=lambda *_: None)
    target.mkdir()
    for path in sorted(made.rglob("*")):
        inside = path.relative_to(made)
        if path.is_dir():
            (target / inside).mkdir()
        elif path.suffix in (".json", ".js"):
            text = path.read_text(encoding="utf-8")
            for form in (str(made.resolve()).replace("\\", "\\\\"), str(made.resolve()), made.resolve().as_posix()):
                text = text.replace(form, HERE)
            (target / inside).write_text(text, encoding="utf-8")
        else:
            shutil.copyfile(path, target / inside)


def carousel(folder: Path, raw: Path) -> None:
    folder.mkdir()
    ffmpeg("-i", raw / "foto.png", "-vf", "scale=540:-2", folder / "foto.png")
    ffmpeg("-i", raw / "paisagem.mp4", "-t", "2", "-an", "-vf", "scale=640:360,fps=30", "-c:v", "libx264", "-pix_fmt", "yuv420p", folder / "video.mp4")
    shutil.copyfile(raw / "voz.wav", folder / "voz.wav")
    (folder / "selo.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 120" width="200" height="120"><defs><linearGradient id="g" x1="0" x2="1">'
        '<stop offset="0" stop-color="#19c37d"/><stop offset="1" stop-color="#2563eb"/></linearGradient></defs>'
        '<rect x="8" y="8" width="184" height="104" rx="24" fill="url(#g)" fill-opacity=".85"/><circle cx="60" cy="60" r="28" fill="none" stroke="#fff" stroke-width="7"/>'
        '<path d="M104 84 L132 34 L164 84 Z" fill="#ffd166"/></svg>', encoding="utf-8")
    (folder / "sem-medida.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 96"><path d="M4 92 L24 4 L44 92 Z" fill="#e11d48"/></svg>', encoding="utf-8")
