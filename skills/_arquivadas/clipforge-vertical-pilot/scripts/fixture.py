"""Generate the authorized, offline Marco 0C fixture on Windows."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import wave


REPO = Path(__file__).resolve().parents[3]
ROOT = REPO / "artifacts" / "milestone-0c"
SKILL = "skills/clipforge-vertical-pilot/scripts/fixture.py"
FPS = 30
RATE = 48_000
SAMPLES = RATE // FPS
WIDTH, HEIGHT = 360, 640
SOURCE_FRAMES = 240
PILOT_TONE = 6_600
SCRIPT = [(15, "Golden"), (63, "lantern."), (108, "Outtake."), (150, "Harbor"), (198, "light.")]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def ffmpeg(*args, cwd=None):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-filter_threads", "1",
                    "-filter_complex_threads", "1", *map(str, args)], cwd=cwd, check=True, timeout=90)


def ppm(path, background, layers):
    """Write generated flat shapes directly to avoid fetching any image assets."""
    rows = [bytearray(bytes(background) * WIDTH) for _ in range(HEIGHT)]
    for kind, x, y, w, h, color in layers:
        for row in range(y, y + h):
            inset = 0
            if kind == "ellipse":
                normalized = (2 * (row - y) + 1) / h - 1
                inset = int(w * (1 - math.sqrt(1 - normalized**2)) / 2)
            rows[row][3 * (x + inset):3 * (x + w - inset)] = bytes(color) * (w - 2 * inset)
    path.write_bytes(f"P6\n{WIDTH} {HEIGHT}\n255\n".encode() + b"".join(rows))


def draw_fixtures(directory):
    presenter = [
        ("ellipse", 59, 307, 245, 250, (32, 39, 65)),
        ("ellipse", 116, 165, 127, 171, (246, 192, 158)),
        ("ellipse", 101, 135, 145, 61, (43, 37, 49)),
        ("ellipse", 139, 218, 14, 13, (28, 29, 44)),
        ("ellipse", 192, 218, 14, 13, (28, 29, 44)),
        ("ellipse", 158, 283, 33, 9, (149, 72, 92)),
        ("ellipse", 166, 244, 18, 18, (255, 26, 176)),
    ]
    ppm(directory / "first.ppm", (121, 49, 45), [("box", 12, 13, 12, 614, (223, 113, 77)), *presenter])
    ppm(directory / "outtake.ppm", (111, 112, 41), [])
    ppm(directory / "second.ppm", (36, 58, 107), [("box", 12, 13, 12, 614, (92, 150, 221)), *presenter])
    ppm(directory / "broll.ppm", (19, 143, 149), [
        ("ellipse", 123, 122, 114, 114, (255, 211, 102)),
        ("box", 143, 208, 74, 177, (255, 248, 222)),
        ("box", 131, 234, 98, 26, (162, 52, 67)),
        ("box", 0, 484, 360, 156, (21, 87, 123)),
        ("box", 22, 526, 316, 8, (100, 207, 217)),
    ])


def write_wave(path, pcm):
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        output.writeframes(struct.pack(f"<{len(pcm)}h", *pcm))


def synthesize_speech(directory):
    # SAPI is offline. Each generated word is placed on a known sample boundary to create a timing oracle.
    words = "','".join(word for _, word in SCRIPT)
    command = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$synth = [System.Speech.Synthesis.SpeechSynthesizer]::new()
$voice = $synth.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'en-*' } | Select-Object -First 1
if (!$voice) { throw 'Uma voz inglesa local SAPI e necessaria para a fixture.' }
$synth.SelectVoice($voice.VoiceInfo.Name)
$synth.Rate = 2
$format = [System.Speech.AudioFormat.SpeechAudioFormatInfo]::new(48000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$words = @('WORDS')
for ($i = 0; $i -lt $words.Length; $i++) {
    $synth.SetOutputToWaveFile((Join-Path (Get-Location) "voice-$i.wav"), $format)
    $synth.Speak($words[$i]); $synth.SetOutputToNull()
}
$synth.Dispose()
""".replace("WORDS", words)
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command], cwd=directory, check=True)
    voice = [0] * (SOURCE_FRAMES * SAMPLES)
    marks = []
    for index, (start, word) in enumerate(SCRIPT):
        with wave.open(str(directory / f"voice-{index}.wav"), "rb") as audio:
            assert (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) == (1, 2, RATE)
            samples = struct.unpack(f"<{audio.getnframes()}h", audio.readframes(audio.getnframes()))
        peak = max(map(abs, samples))
        active = [offset for offset, sample in enumerate(samples) if abs(sample) >= peak * 0.022]
        first, last = max(0, active[0] - 96), min(len(samples), active[-1] + 97)
        spoken = samples[first:last]
        assert 0 < len(spoken) < 30 * SAMPLES, f"Palavra excede a faixa da fixture: {word}"
        for offset, sample in enumerate(spoken):
            fade = min(1, offset / 96, (len(spoken) - offset - 1) / 96)
            voice[start * SAMPLES + offset] = round(sample * 24_000 / peak * fade)
        marks.append({"text": word, "start": start / FPS, "end": (start * SAMPLES + len(spoken)) / RATE,
                      "probability": 1})
    write_wave(directory / "voice.wav", voice)
    return marks


def provenance(path, title):
    return {"file": path.name, "title": title, "author": "ClipForge Marco 0C",
            "origin": f"repo:{SKILL}", "license": "Fixture própria. Uso autorizado no teste local.",
            "recordedOn": "2026-11-28", "authorization": "Mídia sintetizada exclusivamente para este piloto",
            "sha256": digest(path)}


def generate():
    directory = ROOT / "input"
    if (directory / "fixture.json").exists():
        print(f"Fixtures já presentes em {directory}")
        return
    ROOT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fixture-stage-", dir=ROOT) as staging:
        work = Path(staging)
        output = work / "input"
        output.mkdir()
        draw_fixtures(work)
        marks = synthesize_speech(work)
        ffmpeg("-loop", "1", "-framerate", FPS, "-t", "3.4", "-i", "first.ppm",
               "-loop", "1", "-framerate", FPS, "-t", "1.4", "-i", "outtake.ppm",
               "-loop", "1", "-framerate", FPS, "-t", "3.2", "-i", "second.ppm", "-i", "voice.wav",
               "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0,format=yuv420p[v]", "-map", "[v]",
               "-map", "3:a", "-c:v", "libx264", "-crf", "14", "-threads", "2", "-c:a", "alac", "source.mp4", cwd=work)
        (work / "source.mp4").rename(output / "source.mp4")
        ffmpeg("-loop", "1", "-framerate", FPS, "-i", "broll.ppm", "-t", "3", "-c:v", "libx264",
               "-crf", "14", "-pix_fmt", "yuv420p", "-threads", "2", output / "broll.mp4", cwd=work)
        # An isolated, quiet spectral pilot makes gain reduction measurable in the final compressed mix.
        tones = [(110, 0.055), (165, 0.035), (220, 0.020), (PILOT_TONE, 0.035)]
        write_wave(output / "music.wav", [round(32_767 * sum(gain * math.sin(2 * math.pi * hz * i / RATE)
                  for hz, gain in tones)) for i in range(SOURCE_FRAMES * SAMPLES)])
        shutil.copyfile(Path(os.environ["WINDIR"]) / "Fonts" / "arial.ttf", output / "font.ttf")
        transcript = {"language": "en", "duration": SOURCE_FRAMES / FPS, "wordTimestamps": True, "segments": [
            {"text": mark["text"], "start": mark["start"], "end": mark["end"], "words": [mark]} for mark in marks]}
        save_json(output / "transcript.json", transcript)
        save_json(output / "fixture.json", {"transcriptRevisionId": digest(output / "transcript.json"),
                  "wordCount": len(marks), "sourceFrames": SOURCE_FRAMES,
                  "source": provenance(output / "source.mp4", "Apresentador e fala sintéticos"),
                  "broll": provenance(output / "broll.mp4", "Farol desenhado para o roteiro"),
                  "music": provenance(output / "music.wav", "Acorde sintético com tom de medição"),
                  "fontSha256": digest(output / "font.ttf")})
        output.rename(directory)
    print(f"Fixtures geradas em {directory}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    sys.exit(generate())
