"""Render the shared v1 painter and a v2 visual transition with frame-aligned audio."""
import json
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np
import pytest

from test_probe import _browser

MODULE = Path(__file__).resolve().parents[2]
ROOT = MODULE.parent
RENDERER = MODULE / "renderer" / "motion.cjs"
COMPOSITOR = ROOT / "frontend" / "src" / "motion" / "canvas.mjs"
pytestmark = [
    pytest.mark.skipif(not shutil.which("node"), reason="Node não disponível"),
    pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg/FFprobe não disponíveis"),
    pytest.mark.skipif(_browser() is None, reason="Chrome/Edge não encontrado"),
    pytest.mark.skipif(not (RENDERER.parent / "node_modules" / "puppeteer-core").exists(),
                       reason="puppeteer-core não instalado"),
]


def render(work, document, assets):
    input_path = work / "motion.json"
    output = work / "motion.mp4"
    input_path.write_text(json.dumps({"document": document, "assets": assets}), encoding="utf-8")
    subprocess.run(
        ["node", str(RENDERER), str(COMPOSITOR), str(input_path), str(output)],
        capture_output=True, check=True, timeout=60,
    )
    streams = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(output)], timeout=15,
    ))["streams"]
    return output, {item["codec_type"]: item for item in streams}


def document(version, frames):
    return {"contract": "clipforge.motion-document", "version": version, "durationFrames": frames,
            "background": "#111111", "layers": []}


def pixel(output, frame):
    return subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", str(output), "-vf", f"select=eq(n\\,{frame}),scale=2:2",
        "-frames:v", "1", "-pix_fmt", "rgb24", "-threads", "1", "-f", "rawvideo", "pipe:1",
    ], timeout=15)[:3]


def test_v1_output_remains_silent(tmp_path):
    _, streams = render(tmp_path, document(1, 10), [])
    assert set(streams) == {"video"}
    video = streams["video"]
    assert (video["width"], video["height"], video["r_frame_rate"], video["codec_name"]) == (1080, 1920, "30/1", "h264")
    assert int(video["nb_frames"]) == 10


def test_v2_frames_transition_and_audio_cut_share_the_timeline(tmp_path):
    audio_path = tmp_path / "test.wav"
    samples = np.arange(48000 * 2)
    signal = 15000 * np.sin(samples * 2 * np.pi * 440 / 48000)
    with wave.open(str(audio_path), "wb") as audio:
        audio.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        audio.writeframes(signal.astype("<i2").tobytes())

    def scene(index, color, transition, frames):
        return {"id": f"a774c055-614f-4c61-ab40-939ef6eb294{index}", "name": f"Cena {index}",
                "durationFrames": 18, "background": color, "layers": [],
                "transition": transition, "transitionFrames": frames}

    track_id = "9b5190f0-3a19-49d9-bfb0-f28e395f8c01"
    v2 = document(2, 36) | {
        "scenes": [scene(1, "#ff0000", "cut", 0), scene(2, "#0000ff", "fade", 5)],
        "audio": {"assetId": track_id, "startFrame": 6, "endFrame": 27, "sourceStartFrame": 3,
                  "volume": 0.5, "fadeInFrames": 6, "fadeOutFrames": 6},
    }
    output, streams = render(tmp_path, v2, [{"id": track_id, "kind": "audio", "path": str(audio_path)}])
    assert int(streams["video"]["nb_frames"]) == 36
    assert streams["audio"]["codec_name"] == "aac"
    assert abs(float(streams["audio"]["duration"]) - 1.2) < 0.05
    first, blend, second = (pixel(output, frame) for frame in (18, 20, 22))
    assert first[0] > 235 and first[2] < 20
    assert 100 < blend[0] < 155 and 100 < blend[2] < 155
    assert second[0] < 20 and second[2] > 235

    decoded = np.frombuffer(subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(output), "-map", "0:a", "-f", "s16le", "-ac", "1", "pipe:1"],
        timeout=15,
    ), dtype="<i2")

    def rms(begin, end):
        selected = decoded[round(begin * 48000):round(end * 48000)].astype(float)
        return np.sqrt(np.mean(selected ** 2))

    assert rms(0.03, 0.15) < 10
    assert 3500 < rms(0.46, 0.59) < 6800
    assert rms(0.23, 0.27) < rms(0.46, 0.59) / 2
    assert rms(0.83, 0.87) < rms(0.46, 0.59) / 2
    assert rms(0.96, 1.14) < 10


FONTS = [{"family": "Exo 2", "path": str(ROOT / "skills" / "clipforge-vertical-ad" / "brands" / "shiva-labs" / "fonts" / "Exo2-VF.ttf")},
         {"family": "Urbanist", "path": str(ROOT / "skills" / "clipforge-vertical-ad" / "brands" / "irisac" / "fonts" / "Urbanist-VF.ttf")}]


def layer(name, kind, end, width, height, keys, **extra):
    return {"id": f"5b1d7a52-0000-4000-8000-{abs(hash(name)) % 10**12:012d}", "name": name, "kind": kind,
            "startFrame": 0, "endFrame": end, "width": width, "height": height, "fill": "#ffffff", "radius": 0,
            "fontSize": 80, "sourceStartFrame": 0, "keys": keys, **extra}


def run(work, document, assets=(), fonts=(), *extra):
    input_path = work / "motion.json"
    input_path.write_text(json.dumps({"document": document, "assets": list(assets), "fonts": list(fonts)}), encoding="utf-8")
    return subprocess.run(["node", str(RENDERER), str(COMPOSITOR), str(input_path), *extra],
                          capture_output=True, text=True, timeout=90)


def size(path):
    stream = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", str(path)], timeout=15))["streams"]
    return {item["codec_type"]: item for item in stream}


def png_pixel(path, x, y):
    return subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"format=rgb24,crop=1:1:{x}:{y}",
                                    "-f", "rawvideo", "pipe:1"], timeout=15)[:3]


def test_feed_frame_renders_natively_with_one_silent_card_per_scene(tmp_path):
    def scene(index, color, transition, frames):
        return {"id": f"a774c055-614f-4c61-ab40-939ef6eb295{index}", "name": f"Card {index}", "durationFrames": 12,
                "background": color, "layers": [], "transition": transition, "transitionFrames": frames}

    feed = document(2, 24) | {"width": 1080, "height": 1350,
                              "scenes": [scene(1, "#ff0000", "cut", 0), scene(2, "#0000ff", "slide", 6)]}
    cards = tmp_path / "cards"
    result = run(tmp_path, feed, [], [], str(tmp_path / "feed.mp4"), "--cards", str(cards))
    assert result.returncode == 0, result.stderr
    video = size(tmp_path / "feed.mp4")["video"]
    assert (video["width"], video["height"], int(video["nb_read_frames"])) == (1080, 1350, 24)
    assert sorted(path.name for path in cards.iterdir()) == ["card-01.mp4", "card-01.png", "card-02.mp4", "card-02.png"]
    for name in ("card-01.mp4", "card-02.mp4"):
        streams = size(cards / name)
        assert set(streams) == {"video"}
        assert (streams["video"]["width"], streams["video"]["height"], int(streams["video"]["nb_read_frames"])) == (1080, 1350, 12)
    # The full video slides card 2 in over card 1; the card itself opens on its own background.
    assert pixel(tmp_path / "feed.mp4", 12)[0] > 200
    assert pixel(cards / "card-02.mp4", 0)[2] > 200
    assert png_pixel(cards / "card-02.png", 540, 675)[2] > 200


def test_centered_anchor_scales_in_place_and_the_pill_fits_its_brand_font(tmp_path):
    # A 200 x 200 square at (440, 575) scaled to 0.5 around its center covers 490..590 on a 1080 x 1350 frame.
    square = layer("Quadrado", "shape", 2, 200, 200, [{"frame": 0, "x": 440, "y": 575, "scale": 0.5, "opacity": 1, "easing": "linear"}],
                   fill="#00ff00", anchorX=0.5, anchorY=0.5)
    exo = layer("Exo", "pill", 2, 1000, 200, [{"frame": 0, "x": 40, "y": 100, "scale": 1, "opacity": 1, "easing": "linear"}],
                fill="#ff0000", radius=540, text="MMMMMM", fontFamily="Exo 2", align="center", color="#ffffff", padding=20)
    arial = exo | {"id": "5b1d7a52-0000-4000-8000-000000000999", "name": "Arial"}
    del arial["fontFamily"]
    arial["keys"] = [{"frame": 0, "x": 40, "y": 1000, "scale": 1, "opacity": 1, "easing": "linear"}]
    feed = document(1, 2) | {"width": 1080, "height": 1350, "layers": [square, exo, arial]}
    result = run(tmp_path, feed, [], FONTS, str(tmp_path / "frames"), "--frames", "0")
    assert result.returncode == 0, result.stderr
    frame = tmp_path / "frames" / "frame-0.png"
    assert png_pixel(frame, 495, 680)[1] > 200 and png_pixel(frame, 485, 680)[1] < 60
    assert png_pixel(frame, 585, 680)[1] > 200 and png_pixel(frame, 595, 680)[1] < 60

    def pill_width(y):
        row = np.frombuffer(subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(frame), "-vf",
                                                     f"format=rgb24,crop=1080:1:0:{y}", "-f", "rawvideo", "pipe:1"], timeout=15),
                            dtype=np.uint8).reshape(-1, 3)
        red = np.where((row[:, 0] > 200) & (row[:, 1] < 60))[0]
        return red.min(), red.max()

    # Both pills hug their own measured text and stay centered in the 1000 px box (center x = 540).
    exo_left, exo_right = pill_width(110 + 75)
    arial_left, arial_right = pill_width(1010 + 75)
    assert abs((exo_left + exo_right) / 2 - 540) < 3 and abs((arial_left + arial_right) / 2 - 540) < 3
    assert exo_right - exo_left < 900 and arial_right - arial_left < 900
    assert abs((exo_right - exo_left) - (arial_right - arial_left)) > 8, "Exo 2 must replace the Arial metrics"


def test_unknown_brand_font_fails_instead_of_falling_back(tmp_path):
    text = layer("Título", "text", 2, 600, 200, [{"frame": 0, "x": 0, "y": 0, "scale": 1, "opacity": 1, "easing": "linear"}],
                 text="Olá", fontFamily="Exo 2")
    result = run(tmp_path, document(1, 2) | {"layers": [text]}, [], [], str(tmp_path / "out"), "--frames", "0")
    assert result.returncode != 0 and "Exo 2" in result.stderr


def test_svg_logo_rasterizes_with_transparency(tmp_path):
    output = tmp_path / "logo.png"
    result = subprocess.run(["node", str(MODULE / "renderer" / "svg.cjs"),
                             str(ROOT / "skills" / "clipforge-vertical-ad" / "brands" / "shiva-labs" / "logo-vertical-red.svg"), str(output), "512"],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    stream = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(output)], timeout=15))["streams"][0]
    assert stream["width"] == 512 and stream["height"] < 512 and stream["pix_fmt"] == "rgba"
    corner = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(output), "-vf", "format=rgba,crop=1:1:0:0",
                                      "-f", "rawvideo", "pipe:1"], timeout=15)
    assert corner[3] == 0

    broken = tmp_path / "broken.svg"
    broken.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
    result = subprocess.run(["node", str(MODULE / "renderer" / "svg.cjs"), str(broken), str(tmp_path / "x.png")],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode != 0 and "viewBox" in result.stderr
