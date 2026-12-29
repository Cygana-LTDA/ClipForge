"""Mattes a room needs before it renders, and videos left in the old cache folder of a checkout.

The matte (RVM) fills the CPU for minutes: made before the first render stage, it asks the machine
scheduler for its own turn (docs/index.html#fila-recursos), and never for one it would have to wait
for itself to give back."""
import json
import subprocess
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

import ad_files
import matte
import render_lock
import scene3d_source
import scheduler
import site_source
from media import media_cache


class Plan:
    matte = "auto"

    def __init__(self):
        self.held = []

    def matte_key(self):
        return "sha256:" + "ab" * 32, "k1", Path("model.pth")

    def resolve(self):
        self.held.append([(t.kind, list(t.slots)) for t in scheduler._held_stack()])


@pytest.fixture
def room(tmp_path, monkeypatch):
    plan = Plan()
    monkeypatch.setattr(scene3d_source, "layer_plans", lambda *a: [plan])
    take = SimpleNamespace(id="R1", video_source="SALA", layers=[{}], frames=30)
    ed = SimpleNamespace(lead=0.0, fps=30, takes=[take], path=tmp_path / "video" / "edit.json")
    return plan, lambda: scene3d_source._scene3d_auto_mattes(ed, "SALA", SimpleNamespace(covered_takes=["R1"]))


def in_time(work, seconds=20):
    """Runs `work` in a thread, so a job that waits for itself fails the test instead of hanging it."""
    out = []

    def run():
        try:
            work()
            out.append(None)
        except BaseException as e:            # noqa: BLE001 (handed to the test)
            out.append(e)

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(seconds)
    assert out, "o recorte ficou esperando a própria vez"
    if out[0] is not None:
        raise out[0]


def test_the_matte_before_the_room_holds_its_own_machine_turn(room):
    plan, make = room
    in_time(make)
    (kind, slots), = plan.held[0]
    assert kind == matte.JOB_KIND and slots
    assert not list((scheduler.scheduler_dir() / "queue").glob("*.ticket"))        # given back


def test_a_matte_inside_a_turn_of_this_build_does_not_wait_for_itself(room):
    plan, make = room

    def build_stage():
        with render_lock.BuildTurns("video", poll=0.05, render_turns=2) as turns:
            turns.begin("base", render=True)
            make()

    in_time(build_stage)
    assert [kind for kind, _ in plan.held[0]] == [render_lock.KIND]


def test_a_matte_under_a_turn_of_the_parent_process_does_not_queue(room, monkeypatch):
    plan, make = room

    def child():
        with render_lock.render_turn("pai", poll=0.05) as turn:
            monkeypatch.setenv(scheduler.HELD_ENV, turn.ticket)
            scheduler._local.stack, kept = [], scheduler._local.stack       # as a child process sees it
            try:
                make()
            finally:
                scheduler._local.stack = kept

    in_time(child)
    assert plan.held == [[]]


def test_a_cached_matte_asks_for_no_turn(room, monkeypatch):
    plan, make = room
    monkeypatch.setattr(matte.cutout, "cached_matte", lambda cid, key: {"cached": True})
    monkeypatch.setattr(scene3d_source, "render_turn", lambda *a, **k: pytest.fail("queued for a cached matte"))
    make()
    assert plan.held == [[]]


@pytest.fixture
def old_cache(tmp_path, monkeypatch):
    monkeypatch.delenv(media_cache.ENV)
    monkeypatch.setattr(media_cache, "DEFAULT_DIR", tmp_path / "home")
    monkeypatch.setattr(media_cache, "legacy_checkouts", lambda: [tmp_path / "principal"])
    monkeypatch.setattr(media_cache, "_legacy", None)
    folder = tmp_path / "principal" / media_cache.LEGACY_SUBDIR / "site"
    folder.mkdir(parents=True)
    (folder / "k.mp4").write_bytes(b"rolagem aprovada")
    (folder / "k.scroll.json").write_text("{}", encoding="utf-8")
    return folder


def test_a_video_of_the_old_cache_is_linked_and_never_written_back(tmp_path, old_cache):
    video = media_cache.root() / "site" / "k.mp4"
    assert video.is_relative_to(tmp_path / "home")
    ad_files.adopt_old_video(video, ".scroll.json")
    assert video.read_bytes() == b"rolagem aprovada" and site_source.site_scroll_json(video).is_file()
    new = video.with_name("new")
    new.write_bytes(b"outra")
    new.replace(video)                              # how site.cjs and ensure_scene3d publish
    ad_files.adopt_old_video(video, ".scroll.json")
    assert video.read_bytes() == b"outra" and (old_cache / "k.mp4").read_bytes() == b"rolagem aprovada"


def test_an_incomplete_old_entry_is_left_alone(old_cache):
    (old_cache / "k.scroll.json").unlink()
    video = media_cache.root() / "site" / "k.mp4"
    ad_files.adopt_old_video(video, ".scroll.json")
    assert not video.exists()


def test_the_plan_reads_the_old_recording_without_linking_it(old_cache, monkeypatch):
    video = media_cache.root() / "site" / "k.mp4"
    source = SimpleNamespace(kind="site", path=video)
    monkeypatch.setattr(site_source, "site_uses", lambda ed, sid: True)
    monkeypatch.setattr(site_source, "site_spec", lambda ed, sid: {"duration": 1.0, "fps": 30})
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout="h\n"))
    (old_cache / "k.scroll.json").write_text(json.dumps(
        {"specHash": "h", "frames": 30, "video": {"bytes": len(b"rolagem aprovada")}}), encoding="utf-8")
    item, = site_source.site_status(SimpleNamespace(sources={"W": source}))
    assert item["status"] == "reuse" and Path(item["file"]).parent == old_cache and not video.exists()
