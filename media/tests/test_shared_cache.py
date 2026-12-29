"""media_cache.py: where the cache is, the old folders it still reads, the content id of a source, and entries that are never written over."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from media import media_cache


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
    here = Path(__file__).resolve().parents[2]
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
