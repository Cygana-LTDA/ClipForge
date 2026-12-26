"""The synthetic recording (scene3d/person/synthetic.py): its videos come from the cache by content and only
drawing them takes a turn in the machine's queue. Also the message of an E2E whose builder changed under it."""
import json
import shutil
from contextlib import nullcontext
from types import SimpleNamespace

import numpy as np
import pytest

from scene3d.person import media, placement, synthetic

from .conftest import builder_stamp, same_builder

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg no PATH")
CAMERA = {"rig": "static", "height": 1.35, "focal": 26, "distance": 1.1}


@pytest.fixture
def small(tmp_path, monkeypatch):
    """A recording of a few frames and a list of the turns it took."""
    monkeypatch.setenv("CLIPFORGE_VA_CACHE_DIR", str(tmp_path / "va"))
    monkeypatch.setattr(synthetic, "PRE_ROLL", 0.1)
    monkeypatch.setattr(synthetic, "POST_ROLL", 0.1)
    turns = []
    monkeypatch.setattr(synthetic.queue, "short_turn", lambda what, kind, **kw: turns.append(kind) or nullcontext())

    def make(name, seconds=0.2, mark=(0.1, 0.0, -1.5)):
        return synthetic.make_recording(tmp_path / name, CAMERA, list(mark), 1.75, seconds, "duas palavras")
    return make, turns, tmp_path


@needs_ffmpeg
def test_the_same_recording_is_drawn_once(small, monkeypatch):
    make, turns, folder = small
    make("a")
    assert turns == [synthetic.QUEUE_KIND]
    make("b")
    assert len(turns) == 1, "o cache não pede vez"
    for name in synthetic.VIDEOS:
        assert (folder / "a" / name).read_bytes() == (folder / "b" / name).read_bytes()
    # the matte names the raw file of its own folder
    info = json.loads((folder / "b" / "matte" / "matte.json").read_text(encoding="utf-8"))
    assert info["source"] == str((folder / "b" / "raw.mp4").resolve()) and info["frames"] == 12
    assert media.probe_size(folder / "b" / "matte" / "pha.mp4") == (synthetic.W, synthetic.H)
    make("c", seconds=0.3)
    make("d", mark=(0.3, 0.0, -1.5))
    assert len(turns) == 3, "outra duração ou outra marca é outra gravação"
    # a damaged entry is drawn again, and what it held never reaches a workspace
    root = synthetic.cache_root() / "synthetic"
    for entry in root.iterdir():
        (entry / "raw.mp4").write_bytes(b"x")
    make("e")
    assert len(turns) == 4 and (folder / "e" / "raw.mp4").read_bytes() == (folder / "a" / "raw.mp4").read_bytes()
    make("f")
    assert len(turns) == 4 and not list(root.glob(".*"))


@needs_ffmpeg
def test_a_recording_another_run_made_meanwhile_does_not_lower_the_reservation(small, monkeypatch):
    make, _, _ = small
    turn, answers = SimpleNamespace(reused=False), []
    monkeypatch.setattr(synthetic.queue, "short_turn", lambda what, kind, **kw: nullcontext(turn))
    make("a")
    assert not turn.reused
    real = synthetic._from_cache
    monkeypatch.setattr(synthetic, "_from_cache", lambda *a: answers.append(1) or (len(answers) > 1 and real(*a)))
    make("b")
    assert turn.reused and len(answers) == 2


@needs_ffmpeg
def test_a_failed_drawing_leaves_no_entry(small, monkeypatch):
    make, _, folder = small
    monkeypatch.setattr(synthetic, "figure_frame", lambda *a: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        make("a")
    assert list((synthetic.cache_root() / "synthetic").iterdir()) == []


def test_the_key_follows_the_voice(tmp_path):
    for name, data in (("a", b"1"), ("b", b"2"), ("c", b"1")):
        (tmp_path / name).write_bytes(data)
    keys = [synthetic._cache_key({"x": 1}, 2.0, [(0.1, 0.2)], tmp_path / n) for n in "abc"]
    assert keys[0] == keys[2] != keys[1] and synthetic._cache_key({"x": 1}, 2.0, [(0.1, 0.2)], None) not in keys


def test_each_part_of_the_figure_is_whole():
    """The parts are computed only inside their own box: no box cuts a part, so the silhouette has no straight
    edge and its alpha matches the figure's height."""
    fig = placement.figure(CAMERA, [0.1, 0.0, -1.5], 1.75)
    rgb, alpha = synthetic.figure_frame(0.0, fig)
    rows, cols = np.nonzero(alpha >= 128)
    assert abs(rows.min() - fig["topV"]) < 6 and abs(rows.max() - fig["feetV"]) < 12
    soft = (alpha > 0) & (alpha < 255)
    assert soft.any(axis=1)[rows.min() + 5:rows.max() - 5].all(), "toda linha da silhueta tem borda suave"
    assert (rgb[alpha == 0] == (synthetic.WALL + 0.5).astype(np.uint8)).all()


def test_a_failure_says_when_the_builder_changed(tmp_path):
    (tmp_path / "scene3d" / "validate").mkdir(parents=True)
    (tmp_path / "scene3d" / "builder").mkdir()
    registry, room = tmp_path / "scene3d" / "validate" / "registry.py", tmp_path / "scene3d" / "builder" / "run.py"
    registry.write_text('BUILDER_VERSION = "1.0"\n', encoding="utf-8")
    room.write_text("a = 1\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="tudo do cache"):
        with same_builder(tmp_path):
            raise AssertionError("tudo do cache")
    with pytest.raises(AssertionError, match=r"o construtor mudou durante o teste \(arquivos de scene3d/builder, versão 1.0\)"):
        with same_builder(tmp_path):
            room.write_text("a = 2\n", encoding="utf-8")
            raise AssertionError("tudo do cache")
    with pytest.raises(AssertionError, match=r"\(versão 1.0 → 1.1\)"):
        with same_builder(tmp_path):
            registry.write_text('BUILDER_VERSION = "1.1"\n', encoding="utf-8")
            raise AssertionError("tudo do cache")
    from scene3d.validate import registry as R
    assert builder_stamp()[0] == R.BUILDER_VERSION
