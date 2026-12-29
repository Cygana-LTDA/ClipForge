"""Shared, content-addressed cache of words, take audio and plates (media_cache.py), the reuse
report, the review recognition cache and the cache-only words path of preview.py.

Synthetic media only (ffmpeg lavfi), Whisper always mocked, and the shared cache is the empty
per-test folder of conftest.py (never the machine's cache)."""
import json
import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

import ad_files
import adlib
import audio
import base_stage
import build
import overlay_folder
import preview
import review
import scheduler
import speech
import take_speech
import words_stage
from media import media_cache, media_tools
from media.keys import file_stamp, input_key, tool_stamp

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="needs FFmpeg")

TAKES = [{"id": "R1", "source": "A", "start": 0.2, "end": 0.8, "text": "Oi tudo"},
         {"id": "R2", "source": "A", "start": 1.0, "end": 1.6, "text": "bem com"},
         {"id": "R3", "source": "A", "start": 2.0, "end": 2.6, "text": "você"}]


def make_raw(path: Path, freq: int = 330, size: str = "64x64", seconds: float = 3.0) -> Path:
    media_tools.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=gray:s={size}:r=30:d={seconds}",
                     "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000:duration={seconds}",
                     "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)])
    return path


def write_edit(folder: Path, raw: str = "raw.mp4", takes=None, **extra) -> Path:
    doc = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "Teste", "brand": "pixel",
           "sources": {"A": {"file": raw, "tonemap": "off"}}, "fps": 30,
           "frame": {"scale": 1, "cropX": 0, "cropY": 0}, "grade": "neutral",
           "intro": {"seconds": 0.1}, "endCard": {"seconds": 0.1},
           "takes": takes or TAKES, "overlay": {"timeline": "timeline.js"}, "output": "unused.mp4", **extra}
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "timeline.js").write_text("// timeline", encoding="utf-8")
    path = folder / "edit.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


class FakeWhisper:
    """speech.transcribe stand-in: one word per call, counted."""

    def __init__(self, monkeypatch, words=None):
        self.calls = 0
        self.words = words or [{"text": "x", "start": 0.05, "end": 0.3, "p": 1.0}]
        monkeypatch.setattr(speech, "transcribe", self)

    def __call__(self, audio, hot="", lang="pt"):
        self.calls += 1
        return [dict(w) for w in self.words]


def run_words(edit: Path, work: Path, **kw):
    ed = adlib.load_edit(edit)
    work.mkdir(parents=True, exist_ok=True)
    words_stage.stage_words(ed, work, work / "cache", **kw)
    return ed


def reuse(work: Path, section: str = "words") -> dict:
    doc = json.loads((work / ".build-cache" / "reuse.json").read_text(encoding="utf-8"))
    return {(it["take"], it["kind"]): (it["status"], it["reason"]) for it in doc["sections"][section]["items"]}


# ------------------------------------------------------------------ words and take audio

CAPTION_CHANGES = {
    "caixa": ({"R1": "OI TUDO"}, {}, "OI TUDO"),
    "pontuação": ({"R1": "Oi, tudo?"}, {}, "Oi, tudo?"),
    "acento e grafia": ({"R1": "Oí tudu"}, {}, "Oí tudu"),
    "quebra e destaque": ({"R1": "*Oi|tudo"}, {}, "Oi"),
    "caixa da legenda": ({}, {"captions": {"style": {"box": {"opacity": 0.6}}, "maxWords": 2}}, "Oi tudo"),
}


@needs_ffmpeg
@pytest.mark.parametrize("change", CAPTION_CHANGES)
def test_caption_changes_never_ask_for_whisper(change, tmp_path, monkeypatch):
    """Caption text and style are not in the words key: only the raw, the interval, the hotwords and
    the language are. A change of case or punctuation once looked like a Whisper request."""
    texts, extra, first_group = CAPTION_CHANGES[change]
    make_raw(tmp_path / "raw.mp4")
    whisper = FakeWhisper(monkeypatch, [{"text": "oi", "start": 0.05, "end": 0.2, "p": 1.0}, {"text": "tudo", "start": 0.25, "end": 0.5, "p": 1.0}])
    run_words(write_edit(tmp_path), tmp_path / "work")
    assert whisper.calls == 3
    edit = write_edit(tmp_path, takes=[{**t, "text": texts.get(t["id"], t["text"])} for t in TAKES], **extra)
    assert take_speech.missing_words(adlib.load_edit(edit), tmp_path / "work" / "cache") == []      # what build.py --plan prints
    run_words(edit, tmp_path / "work", cache_only=True)
    assert whisper.calls == 3
    caps = json.loads((tmp_path / "work" / "captions.js").read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))
    assert " ".join(w[0] for w in caps[0]["w"]) == first_group


@needs_ffmpeg
def test_hotwords_and_bounds_do_ask_for_whisper(tmp_path, monkeypatch):
    make_raw(tmp_path / "raw.mp4")
    FakeWhisper(monkeypatch)
    run_words(write_edit(tmp_path), tmp_path / "work")
    cache = tmp_path / "work" / "cache"
    assert take_speech.missing_words(adlib.load_edit(write_edit(tmp_path, hotwords="Pixel")), cache) == ["R1", "R2", "R3"]
    moved = [{**TAKES[0], "end": 0.9}, *TAKES[1:]]
    assert take_speech.missing_words(adlib.load_edit(write_edit(tmp_path, takes=moved)), cache) == ["R1"]

@needs_ffmpeg
def test_second_work_folder_reuses_words_and_audio_and_logs_it(tmp_path, monkeypatch, capsys):
    make_raw(tmp_path / "raw.mp4")
    whisper = FakeWhisper(monkeypatch)
    edit = write_edit(tmp_path)
    run_words(edit, tmp_path / "parte1")
    assert whisper.calls == 3
    first = capsys.readouterr().out
    assert "reaproveitamento (words): palavras transcritas: R1, R2, R3 (fonte nova)" in first
    assert reuse(tmp_path / "parte1")[("R2", "words")] == ("processed", "fonte nova")

    run_words(edit, tmp_path / "curto")                     # a sibling edit in another work folder
    assert whisper.calls == 3
    out = capsys.readouterr().out
    assert "palavras reaproveitadas: R1, R2, R3 (cache compartilhado)" in out
    assert "áudio 16 kHz reaproveitado: R1, R2, R3 (cache compartilhado)" in out
    got = reuse(tmp_path / "curto")
    assert got[("R1", "words")] == ("shared", None) and got[("R3", "pcm16000")] == ("shared", None)
    doc = json.loads((tmp_path / "curto" / ".build-cache" / "reuse.json").read_text(encoding="utf-8"))
    assert doc["version"] == 1 and Path(doc["cacheDir"]) == media_cache.root()
    # nothing was written to the per-folder caches
    assert not (tmp_path / "parte1" / "cache").exists() and not (tmp_path / "curto" / "cache").exists()
    assert (tmp_path / "curto" / "timing.js").read_text(encoding="utf-8") == (tmp_path / "parte1" / "timing.js").read_text(encoding="utf-8")


@needs_ffmpeg
def test_only_the_take_with_a_new_start_is_transcribed(tmp_path, monkeypatch, capsys):
    make_raw(tmp_path / "raw.mp4")
    whisper = FakeWhisper(monkeypatch)
    run_words(write_edit(tmp_path), tmp_path / "v1")
    moved = [dict(t) for t in TAKES]
    moved[1]["start"] = 0.9                                   # R2 starts earlier, same end
    capsys.readouterr()
    run_words(write_edit(tmp_path / "v2", raw=str(tmp_path / "raw.mp4"), takes=moved), tmp_path / "v2w")
    assert whisper.calls == 4
    out = capsys.readouterr().out
    assert "palavras reaproveitadas: R1, R3 (cache compartilhado) · transcritas: R2 (início novo)" in out
    assert reuse(tmp_path / "v2w")[("R2", "pcm16000")] == ("processed", None)


@needs_ffmpeg
def test_copied_and_renamed_raw_hits_and_a_modified_raw_misses(tmp_path, monkeypatch):
    make_raw(tmp_path / "raw.mp4")
    whisper = FakeWhisper(monkeypatch)
    run_words(write_edit(tmp_path), tmp_path / "w1")
    copy = tmp_path / "outro" / "copia renomeada.mp4"
    copy.parent.mkdir()
    shutil.copyfile(tmp_path / "raw.mp4", copy)
    run_words(write_edit(tmp_path / "outro", raw="copia renomeada.mp4"), tmp_path / "w2")
    assert whisper.calls == 3

    # same size and mtime, different bytes: a different content id, every take is transcribed
    st = copy.stat()
    data = bytearray(copy.read_bytes())
    data[-1] ^= 0xFF
    copy.write_bytes(bytes(data))
    os.utime(copy, ns=(st.st_atime_ns, st.st_mtime_ns))
    run_words(write_edit(tmp_path / "outro", raw="copia renomeada.mp4"), tmp_path / "w3")
    assert whisper.calls == 6
    assert reuse(tmp_path / "w3")[("R1", "words")] == ("processed", "fonte nova")


@needs_ffmpeg
def test_legacy_per_folder_entries_still_hit_and_are_promoted(tmp_path, monkeypatch, capsys):
    make_raw(tmp_path / "raw.mp4")
    edit = write_edit(tmp_path)
    ed = adlib.load_edit(edit)
    work = tmp_path / "antigo"
    legacy = work / "cache"
    legacy.mkdir(parents=True)
    old_words = [{"text": "antigo", "start": 0.05, "end": 0.3, "p": 1.0}]
    for k in ed.takes:      # entries exactly as the build before the shared cache wrote them
        key = input_key("words-medium-novad-v2", take_speech.take_audio_key(k), tool_stamp("ffmpeg"), "", "pt")
        (legacy / f"words-{key}.json").write_text(json.dumps(old_words), encoding="utf-8")
        pcm = legacy / f"pcm-{input_key('take-pcm-v1', take_speech.take_audio_key(k), 16000, tool_stamp('ffmpeg'))}.wav"
        audio.extract_wav(ad_files.take_source(k), pcm, k.start, k.end - k.start)
    whisper = FakeWhisper(monkeypatch)
    run_words(edit, work)
    assert whisper.calls == 0
    out = capsys.readouterr().out
    assert "palavras reaproveitadas: R1, R2, R3 (cache antigo da pasta)" in out
    assert reuse(work)[("R2", "pcm16000")] == ("legacy", None)
    assert json.loads((work / "words.json").read_text(encoding="utf-8"))["R1"][0][0] == "Oi"
    # promoted: a new work folder now hits the shared cache with the same words
    run_words(edit, tmp_path / "novo")
    assert whisper.calls == 0 and reuse(tmp_path / "novo")[("R3", "words")] == ("shared", None)
    assert len(list((media_cache.root() / "words").rglob("*.json"))) == 3


@needs_ffmpeg
def test_cache_only_words_report_legacy_entries_as_legacy(tmp_path, monkeypatch, capsys):
    # Real Pixel cache, 09/12: with --no-whisper the pre-check (missing_words) promoted the folder
    # entries, so the stage itself reported them as "cache compartilhado". It must only look.
    make_raw(tmp_path / "raw.mp4")
    edit = write_edit(tmp_path)
    ed = adlib.load_edit(edit)
    legacy = tmp_path / "antigo" / "cache"
    legacy.mkdir(parents=True)
    for k in ed.takes:
        key = input_key("words-medium-novad-v2", take_speech.take_audio_key(k), tool_stamp("ffmpeg"), "", "pt")
        (legacy / f"words-{key}.json").write_text(json.dumps([{"text": "a", "start": 0.05, "end": 0.3, "p": 1.0}]), encoding="utf-8")
    whisper = FakeWhisper(monkeypatch)
    assert take_speech.missing_words(ed, legacy) == []
    assert not list(media_cache.root().rglob("words/**/*.json"))      # the check promoted nothing
    run_words(edit, tmp_path / "antigo", cache_only=True)
    assert whisper.calls == 0
    assert reuse(tmp_path / "antigo")[("R1", "words")] == ("legacy", None)
    assert "palavras reaproveitadas: R1, R2, R3 (cache antigo da pasta)" in capsys.readouterr().out


@needs_ffmpeg
def test_plates_are_shared_by_content_and_legacy_plates_hit(tmp_path, monkeypatch, capsys):
    make_raw(tmp_path / "raw.mp4", size="1080x1920", seconds=2.0)
    takes = [{"id": "R1", "source": "A", "start": 0.2, "end": 0.5, "text": "Oi"},
             {"id": "R2", "source": "A", "start": 1.0, "end": 1.3, "text": "bem"}]
    ed = adlib.load_edit(write_edit(tmp_path, takes=takes))
    encodes = []
    real = media_tools.run

    def run(cmd, **kw):
        if "-frames:v" in cmd and "-vf" in cmd:
            encodes.append(cmd)
        return real(cmd, **kw)
    monkeypatch.setattr(media_tools, "run", run)
    ready = []
    monkeypatch.setattr(scheduler, "note_reused", lambda: ready.append(1))
    (tmp_path / "w1").mkdir()
    base_stage.stage_base(ed, tmp_path / "w1", tmp_path / "w1" / "cache")
    assert len(encodes) == 2 and not ready
    assert reuse(tmp_path / "w1", "plates")[("R1", "plate")] == ("processed", "fonte nova")

    copy = tmp_path / "copia"
    copy.mkdir()
    shutil.copyfile(tmp_path / "raw.mp4", copy / "bruto.mp4")
    ed2 = adlib.load_edit(write_edit(copy, raw="bruto.mp4", takes=takes))
    (tmp_path / "w2").mkdir()
    capsys.readouterr()
    base_stage.stage_base(ed2, tmp_path / "w2", tmp_path / "w2" / "cache")
    assert len(encodes) == 2 and ready              # what this one takes must not lower what the next base reserves
    assert "placas reaproveitadas: R1, R2 (cache compartilhado)" in capsys.readouterr().out

    # a pre-upgrade workspace: its plates are only in <work>/cache, under the old path-based key
    shutil.rmtree(media_cache.root() / "plates")
    legacy = tmp_path / "w3" / "cache"
    legacy.mkdir(parents=True)
    for k, cmd in zip(ed.takes, encodes):
        # old key: the exact FFmpeg arguments (ffmpeg -v error -y <args> <dst>) + the path stamp
        key = input_key("plate-v2", tool_stamp("ffmpeg"), file_stamp(Path(ad_files.take_picture(k))), cmd[4:-1])
        shutil.copyfile(tmp_path / "w1" / f"v_{k.id}.mp4", legacy / f"plate-{key}.mp4")
    base_stage.stage_base(ed, tmp_path / "w3", legacy)
    assert len(encodes) == 2
    assert reuse(tmp_path / "w3", "plates")[("R2", "plate")] == ("legacy", None)
    assert len(list((media_cache.root() / "plates").rglob("*.mp4"))) == 2


@needs_ffmpeg
def test_cache_only_words_refuse_whisper(tmp_path, monkeypatch, capsys):
    make_raw(tmp_path / "raw.mp4")
    whisper = FakeWhisper(monkeypatch)
    edit = write_edit(tmp_path)
    with pytest.raises(take_speech.WordsNotCached) as e:
        run_words(edit, tmp_path / "w", cache_only=True)
    assert e.value.takes == ["R1", "R2", "R3"] and whisper.calls == 0
    assert not (tmp_path / "w" / "timing.js").exists()
    monkeypatch.setattr("sys.argv", ["build.py", str(edit), "--work", str(tmp_path / "w"), "--stages", "words", "--no-whisper"])
    with pytest.raises(SystemExit) as exit_:
        build.main()
    assert "R1, R2, R3" in str(exit_.value) and "whisper_lock.py" in str(exit_.value)
    run_words(edit, tmp_path / "w")
    assert take_speech.missing_words(adlib.load_edit(edit), tmp_path / "w" / "cache") == []
    run_words(edit, tmp_path / "w2", cache_only=True)
    assert whisper.calls == 3


BAD_ENTRIES = {
    "ilegível": lambda doc: "{",
    "sem palavras": lambda doc: json.dumps({**doc, "words": []}),
    "de outro trecho": lambda doc: json.dumps({**doc, "start": "9.0000"}),
}


@needs_ffmpeg
@pytest.mark.parametrize("bad", BAD_ENTRIES)
def test_a_wrong_words_entry_is_transcribed_once_and_replaced(bad, tmp_path, monkeypatch, capsys):
    """publish() never replaces a file, so an unreadable entry was transcribed in every build and an empty one stopped
    every build at the same take."""
    make_raw(tmp_path / "raw.mp4")
    whisper = FakeWhisper(monkeypatch)
    edit = write_edit(tmp_path)
    ed = run_words(edit, tmp_path / "w")
    entry, meta = take_speech.shared_words(ed.takes[1], "", "pt")
    entry.write_text(BAD_ENTRIES[bad](json.loads(entry.read_text(encoding="utf-8"))), encoding="utf-8")
    assert take_speech.missing_words(ed, tmp_path / "w" / "cache") == ["R2"]                     # what --no-whisper and --plan say
    capsys.readouterr()
    run_words(edit, tmp_path / "w")
    assert whisper.calls == 4 and f"transcritas: R2 (entrada do cache {bad})" in capsys.readouterr().out
    assert json.loads(entry.read_text(encoding="utf-8")) == {**meta, "words": whisper.words}
    run_words(edit, tmp_path / "w", cache_only=True)
    assert whisper.calls == 4


@needs_ffmpeg
def test_no_speech_is_never_remembered_and_says_what_to_do(tmp_path, monkeypatch):
    make_raw(tmp_path / "raw.mp4")
    monkeypatch.setattr(speech, "transcribe", lambda *a, **k: [])
    edit = write_edit(tmp_path)
    with pytest.raises(RuntimeError, match=r"take R1: o Whisper não ouviu fala entre 0\.20 e 0\.80 s de raw\.mp4.*\"mute\""):
        run_words(edit, tmp_path / "w")
    assert not list((media_cache.root() / "words").rglob("*.json"))


@needs_ffmpeg
def test_redo_words_replaces_only_the_takes_asked_and_the_log_gives_the_command(tmp_path, monkeypatch, capsys):
    make_raw(tmp_path / "raw.mp4")
    whisper = FakeWhisper(monkeypatch, [{"text": "outra", "start": 0.05, "end": 0.2, "p": 1.0}, {"text": "coisa", "start": 0.25, "end": 0.5, "p": 1.0}])
    monkeypatch.setattr(take_speech, "_redo_takes", frozenset())
    edit = write_edit(tmp_path, takes=TAKES[:2])
    run = lambda *more: (monkeypatch.setattr("sys.argv", ["build.py", str(edit), "--work", str(tmp_path / "w"), "--stages", "words", *more]),
                         build.main())
    monkeypatch.setattr(words_stage, "words_and_width", lambda ed, work, cache, only: words_stage.stage_words(ed, work, cache, only))
    run()
    log = capsys.readouterr().out
    assert "take R1: menos da metade das palavras ouvidas" in log and "whisper_lock.py" in log and "--redo-words R1" in log
    whisper.words = [{"text": "Oi", "start": 0.05, "end": 0.2, "p": 1.0}, {"text": "tudo", "start": 0.25, "end": 0.5, "p": 1.0}]
    run("--redo-words", "R1")
    log = capsys.readouterr().out
    assert whisper.calls == 3 and "transcritas: R1 (pedido em --redo-words)" in log and "take R1: menos" not in log
    monkeypatch.setattr(take_speech, "_redo_takes", frozenset())
    run("--no-whisper")
    assert whisper.calls == 3 and "take R1: menos" not in capsys.readouterr().out          # the new words are the cached ones
    for more, why in ((["--redo-words", "R9"], "R9 não é trecho com fala"), (["--redo-words", "R1", "--no-whisper"], "sem --no-whisper")):
        with pytest.raises(SystemExit, match=why):
            run(*more)


def test_cache_dir_option_and_environment(tmp_path, monkeypatch):
    monkeypatch.delenv(media_cache.ENV)
    assert media_cache.root() == media_cache.DEFAULT_DIR
    assert media_cache.DEFAULT_DIR.relative_to(Path.home()).as_posix() == ".cache/clipforge/vertical-ad"
    monkeypatch.setenv(media_cache.ENV, str(tmp_path / "env"))
    assert media_cache.root() == (tmp_path / "env").resolve()
    media_cache.set_root(tmp_path / "cli")
    assert media_cache.root() == (tmp_path / "cli").resolve()
    media_cache.set_root(None)
    assert media_cache.root() == (tmp_path / "env").resolve()


def test_the_old_folders_are_the_ones_of_this_checkout_and_of_the_main_one(tmp_path, monkeypatch):
    """In a worktree, without the main checkout the old entries and the model are not found, and nothing says so."""
    main, tree = tmp_path / "principal", tmp_path / "arvore"
    ours = main / ".git" / "worktrees" / "arvore"
    ours.mkdir(parents=True)
    (ours / "commondir").write_text("../..\n", encoding="utf-8")
    tree.mkdir()
    (tree / ".git").write_text(f"gitdir: {ours.as_posix()}\n", encoding="utf-8")
    here = Path(__file__).resolve().parents[3]
    assert media_cache.REPO == here and media_cache.legacy_checkouts()[0] == here
    monkeypatch.setattr(media_cache, "REPO", tree)
    assert media_cache.legacy_checkouts() == [tree, main]
    monkeypatch.setattr(media_cache, "REPO", main)
    assert media_cache.legacy_checkouts() == [main]


def test_old_checkout_cache_is_only_read_and_only_behind_the_default_root(tmp_path, monkeypatch):
    # until 12/2026 the default cache was inside each checkout: its entries still answer, new ones never go there
    monkeypatch.delenv(media_cache.ENV)
    monkeypatch.setattr(media_cache, "DEFAULT_DIR", tmp_path / "home")
    checkouts = [tmp_path / "worktree", tmp_path / "principal"]
    monkeypatch.setattr(media_cache, "legacy_checkouts", lambda: checkouts)
    cid = "sha256:" + "ab" * 32
    old = checkouts[1] / media_cache.LEGACY_SUBDIR
    (old / "plates" / ("ab" * 8)).mkdir(parents=True)
    (old / "plates" / ("ab" * 8) / "k1.mp4").write_bytes(b"placa antiga")
    monkeypatch.setattr(media_cache, "_legacy", None)
    assert media_cache.legacy_roots() == [old]
    assert media_cache.entry("plates", cid, "k1", ".mp4").parent.parent.parent == old
    assert media_cache.has_entries("plates", cid)
    new = media_cache.entry("plates", cid, "k2", ".mp4")
    assert new == tmp_path / "home" / "plates" / ("ab" * 8) / "k2.mp4"
    tmp = media_cache.temp_for(new)
    tmp.write_bytes(b"placa nova")
    media_cache.publish(tmp, new)
    assert [p.name for p in old.rglob("*.mp4")] == ["k1.mp4"]
    # the entry of the current root wins, and an explicit root never looks at the old folders
    own = tmp_path / "home" / "plates" / ("ab" * 8) / "k1.mp4"
    own.write_bytes(b"refeita")
    assert media_cache.entry("plates", cid, "k1", ".mp4") == own
    monkeypatch.setenv(media_cache.ENV, str(tmp_path / "env"))
    assert media_cache.legacy_roots() == [] and not media_cache.has_entries("plates", cid)


def test_git_ignores_the_old_cache_folder():
    if not shutil.which("git"):
        pytest.skip("needs git")
    r = subprocess.run(["git", "check-ignore", "-q", str(media_cache.REPO / media_cache.LEGACY_SUBDIR / "words" / "x.json")],
                       cwd=media_cache.REPO, capture_output=True)
    if r.returncode == 128:
        pytest.skip("not a git checkout")
    assert r.returncode == 0


# ------------------------------------------------------------------ content id and atomic writes

def test_source_id_is_memoized_per_file_version(tmp_path, monkeypatch):
    raw = tmp_path / "raw.bin"
    raw.write_bytes(b"conteudo" * 1000)
    hashes = []
    real = media_cache._sha256
    monkeypatch.setattr(media_cache, "_sha256", lambda p: hashes.append(p) or real(p))
    cid = media_cache.source_id(raw)
    media_cache._ids.clear()                              # a new process: only the index remains
    assert media_cache.source_id(raw) == cid and len(hashes) == 1
    copy = tmp_path / "copia.bin"
    shutil.copyfile(raw, copy)
    assert media_cache.source_id(copy) == cid and len(hashes) == 2
    raw.write_bytes(b"outro" * 1000)
    assert media_cache.source_id(raw) != cid
    with pytest.raises(FileNotFoundError):
        media_cache.source_id(tmp_path / "nada.mp4")


def test_publish_never_replaces_an_existing_entry(tmp_path):
    dest = media_cache.entry("pcm", "sha256:" + "ab" * 32, "k", ".wav")
    first = media_cache.temp_for(dest)
    first.write_bytes(b"primeiro")
    media_cache.publish(first, dest)
    second = media_cache.temp_for(dest)
    second.write_bytes(b"segundo")
    media_cache.publish(second, dest)
    assert dest.read_bytes() == b"primeiro"
    assert sorted(p.name for p in dest.parent.iterdir()) == [dest.name]   # no temp left behind


CHILD = """
import json, sys
sys.path.insert(0, sys.argv[1])
from media import media_cache
media_cache.set_root(sys.argv[2])
cid = media_cache.source_id(sys.argv[3])
dest = media_cache.entry("words", cid, "same-key", ".json")
for i in range(30):
    media_cache.write_entry_json(dest, {"source": cid, "words": [{"text": "x", "start": 0.0, "end": 0.1}]})
    assert json.loads(dest.read_text(encoding="utf-8"))["words"] == [{"text": "x", "start": 0.0, "end": 0.1}]
print(cid)
"""


def test_concurrent_writers_of_the_same_entry(tmp_path):
    raw = tmp_path / "raw.bin"
    raw.write_bytes(os.urandom(1 << 20))
    procs = [subprocess.Popen([sys.executable, "-c", CHILD, str(media_cache.REPO), str(tmp_path / "c"), str(raw)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(4)]
    results = [p.communicate(timeout=60) for p in procs]
    assert all(p.returncode == 0 for p in procs), [r[1].decode(errors="replace") for r in results]
    assert len({r[0].strip() for r in results}) == 1
    leftovers = [p for p in (tmp_path / "c").rglob("*") if p.is_file() and ".partial" in p.name]
    assert leftovers == []


# ------------------------------------------------------------------ review recognition cache

def write_voice(path: Path, ed, changed: str | None = None) -> None:
    sr = 48000
    a = np.zeros(int(round(ed.total * sr)), np.float32)
    for n, k in enumerate(ed.takes):
        t = np.arange(int(round(k.out * sr)), int(round(k.out_end * sr)))
        a[t] = 0.3 * np.sin(2 * np.pi * (200 + 100 * n) * t / sr)
        if k.id == changed:
            # new audio inside the take, away from the TAKE_PAD margins the neighbours also hear
            mid = np.arange(int(round((k.out + 0.2) * sr)), int(round((k.out_end - 0.2) * sr)))
            a[mid] += 0.05 * np.sin(2 * np.pi * 1234 * mid / sr)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((a * 32767).astype("<i2").tobytes())


@needs_ffmpeg
def test_review_recognition_is_cached_by_the_verified_audio(tmp_path, monkeypatch, capsys):
    heard = {"R1": "Oi tudo", "R2": "bem com", "R3": "você"}
    calls = []

    def transcribe(audio, hot="", lang="pt"):
        # the take is recognised by its tone; the words sit inside the padded clip
        spec = np.abs(np.fft.rfft(audio))
        freq = int(round(np.argmax(spec) * 16000 / len(audio) / 100.0)) * 100
        tid = {200: "R1", 300: "R2", 400: "R3"}.get(freq, "R2")
        calls.append(tid)
        mid = len(audio) / 16000 / 2                       # the padding is symmetric: the take is centred
        return [{"text": w, "start": mid - 0.1 + 0.1 * i, "end": mid - 0.02 + 0.1 * i, "p": 1.0}
                for i, w in enumerate(heard[tid].split())]
    monkeypatch.setattr(speech, "transcribe", transcribe)

    def run(text_r1):
        takes = [dict(t) for t in TAKES]
        takes[0]["text"] = text_r1
        ed = adlib.load_edit(write_edit(tmp_path, takes=takes))
        report, problems, items = {}, [], []
        review.check_voice(ed, tmp_path, tmp_path, problems, items, report)
        return report, items

    (tmp_path / "raw.mp4").write_bytes(b"bruto")             # the take identity hashes the source
    ed = adlib.load_edit(write_edit(tmp_path))
    write_voice(tmp_path / "voice.wav", ed)
    report, items = run("Oi todo")                        # caption typo: R1 decoded twice
    assert sorted(calls) == ["R1", "R1", "R2", "R3"]
    assert report["voiceRecognition"] == {"reused": [], "transcribed": ["R1", "R2", "R3"], "equivalent": []}
    assert [it["take"] for it in items] == ["R1"]

    calls.clear()
    report, items = run("Oi tudo")                        # only the caption changed: no Whisper
    assert calls == [] and items == []
    assert report["voiceRecognition"] == {"reused": ["R1", "R2", "R3"], "transcribed": [], "equivalent": []}
    assert "reconhecimento de voz: reaproveitado: R1, R2, R3" in capsys.readouterr().out

    write_voice(tmp_path / "voice.wav", ed, changed="R2")  # new audio in R2 only
    capsys.readouterr()
    report, _ = run("Oi tudo")
    assert calls == ["R2"]
    assert report["voiceRecognition"] == {"reused": ["R1", "R3"], "transcribed": ["R2"], "equivalent": []}
    assert "reaproveitado: R1, R3 (cache do áudio verificado) · transcrito: R2 (áudio novo)" in capsys.readouterr().out

    # a new start of R2: R1 hears it in its TAKE_PAD margin, so R1 is re-transcribed too; that is
    # still exactly "the verified audio changed"; R3 is untouched
    calls.clear()
    write_voice(tmp_path / "voice.wav", ed)
    v = wave.open(str(tmp_path / "voice.wav"))
    pcm = np.frombuffer(v.readframes(v.getnframes()), "<i2").copy()
    v.close()
    cut = int(round(ed.takes[1].out * 48000))
    pcm[cut:cut + 2400] = 0                                # R2 starts 50 ms later
    with wave.open(str(tmp_path / "voice.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000)
        w.writeframes(pcm.tobytes())
    run("Oi tudo")
    assert sorted(calls) == ["R1", "R2"]

    # R1 changes length by 3 samples and the voice chain leaves +-1 LSB everywhere (what an
    # earlier take's change does to voice.wav): R2 and R3 are equivalent clips, only R1 is heard
    calls.clear()
    write_voice(tmp_path / "voice.wav", ed)
    v = wave.open(str(tmp_path / "voice.wav"))
    pcm = np.frombuffer(v.readframes(v.getnframes()), "<i2").astype(np.int32)
    v.close()
    mid = int(round((ed.takes[0].out + 0.3) * 48000))
    pcm = np.concatenate([pcm[:mid], np.zeros(3, np.int32), pcm[mid:-3]])
    pcm += np.random.default_rng(1).integers(-1, 2, len(pcm))
    with wave.open(str(tmp_path / "voice.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000)
        w.writeframes(np.clip(pcm, -32768, 32767).astype("<i2").tobytes())
    report, _ = run("Oi tudo")
    assert calls == ["R1"]
    assert report["voiceRecognition"] == {"reused": ["R2", "R3"], "transcribed": ["R1"], "equivalent": ["R2", "R3"]}
    assert "áudio equivalente" in capsys.readouterr().out


def test_equivalent_pcm_tolerates_a_small_shift_and_lsb_noise_only():
    rng = np.random.default_rng(3)
    a = (rng.standard_normal(20000) * 3000).astype("<i2")
    b = np.concatenate([np.zeros(5, "<i2"), a[:-5]]) + rng.integers(-1, 2, len(a)).astype("<i2")
    assert review.equivalent_pcm(a, b)
    assert not review.equivalent_pcm(a, np.concatenate([np.zeros(40, "<i2"), a[:-40]]))   # past NEAR_LAG
    louder = (a.astype(np.int32) * 103 // 100).astype("<i2")                              # +0.26 dB
    assert not review.equivalent_pcm(a, louder)


# ------------------------------------------------------------------ preview: timing.js regeneration

@needs_ffmpeg
def test_preview_regenerates_diverging_timing_from_cached_words(tmp_path, monkeypatch, capsys):
    make_raw(tmp_path / "raw.mp4")
    whisper = FakeWhisper(monkeypatch)
    edit = write_edit(tmp_path)
    work = tmp_path / "w"
    ed = run_words(edit, work)
    overlay_folder.stage_overlay(ed, work)
    assert whisper.calls == 3
    whisper.calls = 0

    doc = json.loads(edit.read_text(encoding="utf-8"))
    doc["intro"]["seconds"] = 0.5                         # 12 more frames, same take intervals
    edit.write_text(json.dumps(doc), encoding="utf-8")
    ed = adlib.load_edit(edit)
    why, blocking = preview.timing_divergence(ed, work)
    assert blocking and "quadros" in why
    capsys.readouterr()
    timing = preview.ensure_timing(ed, str(edit), work, work)
    assert timing["frames"] == ed.total_frames and whisper.calls == 0
    out = capsys.readouterr().out
    assert "regenerando palavras e overlay só do cache, sem Whisper" in out
    assert "palavras reaproveitadas: R1, R2, R3 (cache compartilhado)" in out
    assert preview.load_timing_js(work / "overlay" / "timing.js")["frames"] == ed.total_frames
    assert preview.timing_divergence(ed, work) == (None, False)

    doc["takes"][2]["start"] = 1.9                         # R3 needs Whisper: the preview stops
    edit.write_text(json.dumps(doc), encoding="utf-8")
    ed = adlib.load_edit(edit)
    with pytest.raises(SystemExit) as e:
        preview.ensure_timing(ed, str(edit), work, work)
    msg = str(e.value)
    assert "R3 não têm palavras em cache" in msg and "whisper_lock.py" in msg and "--stages words,overlay" in msg
    assert whisper.calls == 0
    assert preview.load_timing_js(work / "timing.js")["frames"] != ed.total_frames   # left untouched
