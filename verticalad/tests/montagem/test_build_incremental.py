"""The normal build CLI skips the independently unchanged media stages."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import ad_files
import adlib
import build
import module_home
import scheduler
import speech
import take_speech
from build_cache import workspace_lock
from media import media_cache, media_tools
from test_build_compose import write_png


def write_edit(root: Path) -> Path:
    doc = {
        "schema": "clipforge.vertical-ad-edit", "version": 2, "title": "Teste", "brand": "pixel",
        "sources": {"A": {"file": "raw.mp4", "tonemap": "off"}}, "fps": 30,
        "frame": {"scale": 1, "cropX": 0, "cropY": 0}, "grade": "neutral",
        "intro": {"seconds": 0.1}, "endCard": {"seconds": 0.1},
        "takes": [{"id": "R1", "source": "A", "start": 0.1, "end": 0.5, "text": "Oi"}],
        "sfx": [{"type": "click", "at": 0.15}],
        "overlay": {"timeline": "timeline.js"}, "output": "unused.mp4",
    }
    path = root / "edit.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    (root / "timeline.js").write_text("// abertura A", encoding="utf-8")
    return path


def words():
    return [{"text": "Oi", "start": 0.05, "end": 0.28, "p": 1.0}]


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="needs FFmpeg")
def test_build_cli_reuses_words_audio_base_and_overlay_when_inputs_allow(tmp_path, monkeypatch, capsys):
    edit = write_edit(tmp_path)
    work = tmp_path / "build"
    media_tools.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=gray:s=1080x1920:r=30:d=0.7",
                     "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=48000:duration=0.7",
                     "-c:v", "libx264", "-threads:v", "2", "-pix_fmt", "yuv420p", "-c:a", "aac",
                     "-shortest", str(tmp_path / "raw.mp4")])
    transcription_calls = []
    monkeypatch.setattr(speech, "transcribe", lambda *a: transcription_calls.append(1) or words())
    # Isolate the handful of Chromium outputs. All warming, invalidation, audio extraction,
    # base encoding, final composition and remux still go through the real CLI and FFmpeg.
    original_skill = module_home.MODULE_DIR
    skill = tmp_path / "skill"
    shutil.copytree(original_skill / "template", skill / "template")
    shutil.copytree(module_home.BRANDS_DIR / "pixel", skill / "brands" / "pixel")
    renderer = skill / "renderer"
    (renderer / "node_modules" / "puppeteer-core").mkdir(parents=True)
    for name in ("frames.js", "probe.js", "package-lock.json"):
        shutil.copyfile(original_skill / "renderer" / name, renderer / name)
    monkeypatch.setattr(module_home, "MODULE_DIR", skill)
    monkeypatch.setattr(module_home, "BRANDS_DIR", skill / "brands")
    real_run = subprocess.run
    frame_calls = []

    def run(args, **kwargs):
        if args[0] != "node":
            return real_run(args, **kwargs)
        frame_calls.append(1)
        overlay = Path(args[2]).parent / "timeline.js"
        out = Path(args[3])
        out.mkdir()
        count = int(args[args.index("--frames") + 1])
        for i in range(count):
            pixels = np.zeros((1920, 1080, 4), np.uint8)
            if i == 0 and "abertura B" in overlay.read_text(encoding="utf-8"):
                pixels[:10, :10] = (255, 0, 0, 255)
            write_png(out / f"o_{i:04d}.png", pixels)
        for flag, data in (("--rects", {}), ("--sigs", {}), ("--cache-dependencies", {"allAssetsTracked": True})):
            Path(args[args.index(flag) + 1]).write_text(json.dumps(data), encoding="utf-8")
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(subprocess, "run", run)

    reused = []             # each stage that took its heavy part ready, and whether it said so inside its turn of the machine
    monkeypatch.setattr(speech, "words_came_ready", lambda: None)       # the words say it by themselves, outside these turns
    monkeypatch.setattr(scheduler, "note_reused", lambda: reused.append(bool(scheduler.holding_turn())))

    def build_revision(name, stages=None):
        reused.clear()
        dest = work / f"{name}.mp4"
        args = ["build.py", str(edit), "--work", str(work), "--output", str(dest)]
        if stages:
            args += ["--stages", stages]
        monkeypatch.setattr("audio.compor.efeitos_simples._rng", np.random.default_rng(7))  # separate CLI invocation
        monkeypatch.setattr("sys.argv", args)
        build.main()
        assert ad_files.count_frames(dest) == 18
        return capsys.readouterr().out

    first = build_revision("first")
    assert "frames: renderizando" in first and "compose: codificando" in first and reused == []
    initial = json.loads(edit.read_text(encoding="utf-8"))
    initial["grade"] = {"preset": "neutral", "exposure": 0.4}
    edit.write_text(json.dumps(initial), encoding="utf-8")
    after_grade = build_revision("grade")
    assert "Whisper do cache" in after_grade and "áudio 16000 Hz do cache" in after_grade
    assert "audio: voz, trilha, efeitos e mix reaproveitados" in after_grade
    assert "quadros de interface reaproveitados" in after_grade
    assert "base: reconstruindo" in after_grade and "compose: codificando" in after_grade and reused == [True]

    (tmp_path / "timeline.js").write_text("// abertura B", encoding="utf-8")
    after_title = build_revision("title")
    assert "base: montagem de imagem reaproveitada" in after_title
    assert "audio: voz, trilha, efeitos e mix reaproveitados" in after_title
    assert "frames: renderizando" in after_title and "compose: codificando" in after_title and reused == [True]

    same_video = build_revision("copy", "compose")
    assert "compose: imagem final reaproveitada, apenas remux" in same_video and reused == [True]
    assert (work / "title.mp4").read_bytes() == (work / "copy.mp4").read_bytes()
    assert len(transcription_calls) == 1 and len(frame_calls) == 2

    # A partial run, manually removed PNG or edited receipt cannot be accepted as complete.
    (work / "ov" / "o_0001.png").unlink()
    repaired = build_revision("repaired", "frames,compose")
    assert "frames: renderizando" in repaired and len(frame_calls) == 3


def test_whisper_invalidates_replaced_source_with_same_size_and_mtime(tmp_path, monkeypatch):
    edit = adlib.load_edit(write_edit(tmp_path))
    raw = tmp_path / "raw.mp4"
    raw.write_bytes(b"raw A")
    calls = []
    monkeypatch.setattr(speech, "transcribe", lambda *a: calls.append(1) or words())
    cache = tmp_path / "cache"
    take = edit.takes[0]
    assert take_speech.cached_transcription(take, None, "Oi", "pt", cache) == words()
    old = raw.stat()
    replacement = raw.with_suffix(".replacement")
    replacement.write_bytes(b"raw B")
    os.utime(replacement, ns=(old.st_atime_ns, old.st_mtime_ns))
    os.replace(replacement, raw)
    assert raw.stat().st_size == old.st_size and raw.stat().st_mtime_ns == old.st_mtime_ns
    assert take_speech.cached_transcription(take, None, "Oi", "pt", cache) == words()
    assert len(calls) == 2

    # Entries now live in the shared cache (media_cache.root()), one folder per source content.
    entries = list((media_cache.root() / "words").rglob("*.json"))
    assert len(entries) == 2 and not list(cache.glob("words-*.json"))
    for entry in entries:
        entry.write_text('{"not": "a transcript"}', encoding="utf-8")
    assert take_speech.cached_transcription(take, None, "Oi", "pt", cache) == words()
    assert len(calls) == 3


def test_second_build_cannot_write_to_same_work_folder(tmp_path):
    child = (
        "import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); "
        "from build_cache import workspace_lock\n"
        "with workspace_lock(Path(sys.argv[2])): print('acquired')\n"
    )
    args = [sys.executable, "-c", child, str(Path(adlib.__file__).parent), str(tmp_path)]
    with workspace_lock(tmp_path):
        concurrent = subprocess.run(args, capture_output=True, timeout=10)
        assert concurrent.returncode != 0
        assert b"build em andamento" in concurrent.stderr
    available = subprocess.run(args, capture_output=True, timeout=10, check=True)
    assert b"acquired" in available.stdout
