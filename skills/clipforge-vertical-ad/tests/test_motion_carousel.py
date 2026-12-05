"""Render the shared v1 painter and a v2 visual transition with frame-aligned audio."""
import json
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np
import pytest

from test_probe import _browser

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[1]
RENDERER = SKILL / "renderer" / "motion.cjs"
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
