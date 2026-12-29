"""sources.<id>.kind "scene3d" (F5 of the Cenário 3D, docs/index.html#cenario-3d-anuncio): a room the build
renders with `python -m scene3d.render` before the stages that read the picture, named in the media cache
by document, edit and profile, timed by THIS edit and its words.json.

Validation and the scene check run everywhere (the scene3d validator is pure Python); the render itself is
replaced by a stand-in that writes what the real command writes (an MP4 and its manifest), so no Blender is
needed. The real render is covered by scene3d/tests/test_e2e_skill.py (CLIPFORGE_SCENE3D_E2E=1)."""
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import ad_files
import ad_sound
import adlib
import base_stage
import build
import build_stages
import compose_stage
import module_home
import overlay_folder
import review
import scene3d_source
import ui_frames
import words_stage
from media import media_cache, media_tools

REPO = module_home.MODULE_DIR.parent
PILOT = REPO / "scene3d" / "pilots" / "pixel-escritorio"
needs_ffmpeg = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg not on PATH")

SCENE = {"kind": "scene3d", "document": "cena/scene.json", "profile": "N6"}


def _edit(tmp_path, scene=None, takes=None, **top):
    d = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "pixel", "overlay": {"timeline": "t.js"}, "fps": 30,
         "intro": {"seconds": 0.5}, "endCard": {"seconds": 1.5},
         "sources": {"CAM": {"file": "cam.mov"}, "SALA": scene if scene is not None else dict(SCENE)},
         "takes": takes or [{"id": "R1", "source": "CAM", "start": 1.0, "end": 3.0, "text": "olha a sala",
                             "frame": {"scale": 1.0, "cropX": 0, "cropY": 0}, "picture": {"source": "SALA", "start": 0.0}},
                            {"id": "R2", "source": "CAM", "start": 3.0, "end": 4.0, "text": "viu"}],
         "output": "out/001.mp4", **top}
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


def test_scene3d_source_is_read_with_its_document_and_a_cached_video(tmp_path):
    ed = adlib.load_edit(_edit(tmp_path))
    s = ed.sources["SALA"]
    assert (s.kind, s.tonemap, s.file, s.site) == ("scene3d", "off", "cena/scene.json", None)
    assert s.scene3d == {"document": (tmp_path / "cena" / "scene.json").resolve(), "profile": "N6"}
    assert s.path.parent == media_cache.root() / "scene3d" and s.path.suffix == ".mp4"
    assert ed.take("R1").video_path == s.path and ed.take("R1").video_tonemap == "off"
    # a room is a look, not a filmed shot: out of the colour median like the F2 pilot's "screen" room
    assert ed.is_screen(ed.take("R1")) and not ed.is_screen(ed.take("R2"))
    assert (ed.sources["CAM"].kind, ed.sources["CAM"].scene3d) == ("camera", None)
    # the cache name: same document, edit and profile -> same file; another profile -> another file
    assert adlib.load_edit(_edit(tmp_path)).sources["SALA"].path == s.path
    assert adlib.load_edit(_edit(tmp_path, scene={**SCENE, "profile": "N7"})).sources["SALA"].path != s.path
    assert adlib.load_edit(_edit(tmp_path, scene={**SCENE, "document": "outra.json"})).sources["SALA"].path != s.path


@pytest.mark.parametrize("scene,msg", [
    ({**SCENE, "kind": "cena"}, "kind must be one of camera, screen, site, scene3d"),
    ({**SCENE, "file": "sala.mp4"}, "unknown field(s) file"),
    ({**SCENE, "tonemap": "off"}, "unknown field(s) tonemap"),
    ({**SCENE, "range": [0, 9]}, "unknown field(s) range"),
    ({k: v for k, v in SCENE.items() if k != "document"}, ".document must be the path"),
    ({**SCENE, "document": ""}, ".document must be the path"),
    ({**SCENE, "document": 7}, ".document must be the path"),
    ({**SCENE, "document": "cena/scene.yaml"}, "path to a .json file"),
    ({**SCENE, "document": "https://x/scene.json"}, "path to a .json file"),
    ({k: v for k, v in SCENE.items() if k != "profile"}, "profile must be one of N2, N6, N7"),
    ({**SCENE, "profile": "N5"}, "profile must be one of N2, N6, N7"),
    ({**SCENE, "profile": "draft"}, "profile must be one of N2, N6, N7"),
    ({**SCENE, "profile": None}, "profile must be one of N2, N6, N7"),
])
def test_invalid_scene3d_sources_are_rejected(tmp_path, scene, msg):
    with pytest.raises(ValueError) as e:
        adlib.load_edit(_edit(tmp_path, scene=scene))
    assert msg in str(e.value), str(e.value)


def test_a_take_cannot_cut_its_sound_from_a_scene(tmp_path):
    takes = [{"id": "R1", "source": "SALA", "start": 0.0, "end": 1.0, "audio": "mute"}]
    with pytest.raises(ValueError, match="is a scene3d room"):
        adlib.load_edit(_edit(tmp_path, takes=takes))


def test_edits_without_the_kind_keep_their_sources(tmp_path):
    # edits written before F5 read exactly as before: no scene3d field anywhere, same paths
    ed = adlib.load_edit(_edit(tmp_path, scene={"file": "sala.mp4", "tonemap": "off", "kind": "screen"}))
    s = ed.sources["SALA"]
    assert (s.kind, s.scene3d, s.path) == ("screen", None, tmp_path / "sala.mp4")
    assert not scene3d_source.scene3d_status(ed)


def _scene(total=90, covered=("R1",), start=15, edit_takes=None, rooms=(), library=None):
    """A stand-in of scene3d's ResolvedScene: what scene3d_frames and scene3d_credits read."""
    takes = edit_takes or [SimpleNamespace(id="R1", start_frame=15), SimpleNamespace(id="R2", start_frame=75)]
    return SimpleNamespace(total_frames=total, covered_takes=list(covered), scene_start_frame=start,
                           edit=SimpleNamespace(takes=takes), rooms=list(rooms), library=library)


def test_the_scene_range_runs_from_frame_zero_to_the_last_frame_shown(tmp_path):
    ed = adlib.load_edit(_edit(tmp_path))
    assert scene3d_source.scene3d_frames(ed, "SALA", _scene()) == 60                       # R1: 2 s from frame 0
    # a covered take must show its own place in the scene (its words drive the room's events)
    late = adlib.load_edit(_edit(tmp_path, takes=[
        {"id": "R1", "source": "CAM", "start": 1.0, "end": 3.0, "text": "a", "picture": {"source": "SALA", "start": 0.5}}]))
    with pytest.raises(ValueError, match="starts at 0.000 s of scene SALA"):
        scene3d_source.scene3d_frames(late, "SALA", _scene())
    frozen = adlib.load_edit(_edit(tmp_path, takes=[
        {"id": "R1", "source": "CAM", "start": 1.0, "end": 3.0, "text": "a", "picture": {"source": "SALA", "start": 0.0, "freeze": True}}]))
    with pytest.raises(ValueError, match="real time"):
        scene3d_source.scene3d_frames(frozen, "SALA", _scene())
    # a take outside the scene may show any part of it (a hook reusing the room)
    other = adlib.load_edit(_edit(tmp_path, takes=[
        {"id": "H", "source": "CAM", "start": 0.0, "end": 1.0, "text": "a", "picture": {"source": "SALA", "start": 1.5}}]))
    assert scene3d_source.scene3d_frames(other, "SALA", _scene()) == 75
    with pytest.raises(ValueError, match="up to frame 75, but it has 60"):
        scene3d_source.scene3d_frames(other, "SALA", _scene(total=60))


def test_the_pilot_scene_resolves_against_the_edit_that_shows_it(tmp_path):
    """The real scene3d validator, without Blender: the versioned pilot's scene, timed by an edit that
    shows it through a scene3d source."""
    cena = tmp_path / "cena"
    cena.mkdir()
    scene = json.loads((PILOT / "scene.json").read_text(encoding="utf-8"))
    scene["timing"]["edit"] = "../edit.json"
    (cena / "scene.json").write_text(json.dumps(scene), encoding="utf-8")
    edit = json.loads((PILOT / "edit.json").read_text(encoding="utf-8"))
    edit["sources"]["SALA"] = dict(SCENE)
    (tmp_path / "edit.json").write_text(json.dumps(edit), encoding="utf-8")
    ed = adlib.load_edit(tmp_path / "edit.json")
    sc = scene3d_source.resolve_scene3d(ed, "SALA")
    assert sc.covered_takes == ["R1"] and sc.total_frames == ed.take("R1").frames
    assert scene3d_source.scene3d_frames(ed, "SALA", sc) == sc.total_frames
    cmd = scene3d_source.scene3d_command(ed, "SALA", sc.total_frames, tmp_path / "words.json")
    assert cmd[1:3] == ["-m", "scene3d.render"]
    assert cmd[cmd.index("--edit") + 1] == str(ed.path) and cmd[cmd.index("--profile") + 1] == "N6"
    assert cmd[cmd.index("--range") + 1] == f"0:{sc.total_frames}" and cmd[-2:] == ["--words", str(tmp_path / "words.json")]
    # a scene that does not match the edit is refused with the validator's own codes
    edit["takes"][0]["id"] = "R9"
    (tmp_path / "edit.json").write_text(json.dumps(edit), encoding="utf-8")
    with pytest.raises(ValueError, match="inválido contra este edit.*ref.take_unknown"):
        scene3d_source.resolve_scene3d(adlib.load_edit(tmp_path / "edit.json"), "SALA")


def _fake_render(frames_written=None, mangle=None):
    """Stand-in of `python -m scene3d.render`: writes <out>/<stem>.mp4 and its manifest as the real
    command does (scene3d/render/pipeline.py)."""
    calls = []

    def run(cmd, env):
        calls.append(list(cmd))
        out = Path(cmd[cmd.index("--out") + 1])
        out.mkdir(parents=True, exist_ok=True)
        a, b = map(int, cmd[cmd.index("--range") + 1].split(":"))
        n = frames_written if frames_written is not None else b - a
        doc = Path(cmd[cmd.index("--document") + 1])
        stem = f"{doc.stem}-{cmd[cmd.index('--profile') + 1]}"
        mp4 = out / f"{stem}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=gray:s=540x960:r=30:d={n / 30 + 1}",
                        "-frames:v", str(n), "-pix_fmt", "yuv420p", str(mp4)], check=True)
        man = {"schema": "clipforge.scene3d-render-result", "version": 1, "profile": {"id": "N6", "range": [a, b]},
               "mp4": str(mp4), "sha256": hashlib.sha256(mp4.read_bytes()).hexdigest(),
               "chunks": [{"take": "R1", "cached": len(calls) > 1}]}
        if mangle:
            mangle(man)
        mp4.with_suffix(".json").write_text(json.dumps(man), encoding="utf-8")
    return run, calls


@needs_ffmpeg
def test_build_renders_the_scene_once_and_keeps_an_unchanged_video(tmp_path, monkeypatch):
    ed = adlib.load_edit(_edit(tmp_path))
    monkeypatch.setattr(scene3d_source, "resolve_scene3d", lambda ed, sid: _scene(total=60))
    run, calls = _fake_render()
    monkeypatch.setattr(scene3d_source, "_run_scene3d", run)
    words = tmp_path / "words.json"
    words.write_text("{}", encoding="utf-8")
    done = scene3d_source.ensure_scene3d(ed, words)
    s = ed.sources["SALA"]
    assert [d["frames"] for d in done] == [60] and done[0]["rendered"] == ["R1"]
    assert calls[0][calls[0].index("--words") + 1] == str(words)
    assert ad_files.count_frames(s.path) == 60
    side = json.loads(s.path.with_suffix(".render.json").read_text(encoding="utf-8"))
    assert side["source"] == "SALA" and side["sha256"] == done[0]["sha256"]
    stamp = s.path.stat().st_mtime_ns
    assert scene3d_source.scene3d_status(ed)[0]["status"] == "check"
    scene3d_source.ensure_scene3d(adlib.load_edit(_edit(tmp_path)), None)            # same pixels: file untouched
    assert s.path.stat().st_mtime_ns == stamp and "--words" not in calls[1]


@needs_ffmpeg
@pytest.mark.parametrize("mangle,frames,msg", [
    (lambda m: m.update(sha256="0" * 64), None, "does not match the SHA-256"),
    (lambda m: m["profile"].update(range=[0, 30]), None, "does not describe"),
    (lambda m: m.update(schema="x"), None, "does not describe"),
    (lambda m: m.update(cleanPlate=True), None, "prancha limpa"),
    (None, 45, "has 45 frames, expected 60"),
])
def test_the_render_output_is_checked_before_it_is_used(tmp_path, monkeypatch, mangle, frames, msg):
    ed = adlib.load_edit(_edit(tmp_path))
    monkeypatch.setattr(scene3d_source, "resolve_scene3d", lambda ed, sid: _scene(total=60))
    run, _ = _fake_render(frames_written=frames, mangle=mangle)
    monkeypatch.setattr(scene3d_source, "_run_scene3d", run)
    with pytest.raises(RuntimeError, match=msg.replace("(", r"\(").replace(")", r"\)")):
        scene3d_source.ensure_scene3d(ed, None)
    assert not ed.sources["SALA"].path.exists()


def test_render_lines_the_build_stdout_cannot_encode_do_not_stop_the_build(monkeypatch):
    # Found by the E2E: the build's stdout is cp1252 when it is a pipe on Windows, and a line of the render
    # with a character outside it (here an arrow and U+FFFD) used to abort the build in the middle.
    import io
    import sys
    out = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
    monkeypatch.setattr(sys, "stdout", out)
    child = ("import os, sys; assert os.environ['PYTHONIOENCODING'] == 'utf-8'; "
             "sys.stdout.write('sala R1 \u2192 pronto \ufffd Cen\u00e1rio\\n')")
    scene3d_source._run_scene3d([sys.executable, "-c", child], dict(__import__("os").environ))
    out.flush()
    assert "scene3d: sala R1 ? pronto ? Cenário" in out.buffer.getvalue().decode("cp1252")


def test_a_cancelled_build_lets_the_render_clean_up_before_stopping_it(tmp_path, monkeypatch):
    """Ctrl+C in the console reaches the build and the render alike: the build waits for the render's own
    cleanup (Blender killed, partial folder removed, queue turn given back, exit 130) instead of terminating
    it at once, which would leave Blender rendering outside the queue. Only a render that outlives the grace
    period is terminated."""
    import sys
    marker = tmp_path / "limpo.txt"
    child = ("import sys, time; print('quadro 1', flush=True); time.sleep(1.0); "
             f"open(r'{marker}', 'w').write('ok'); sys.exit(130)")

    def interrupted(msg):
        raise KeyboardInterrupt

    monkeypatch.setattr(media_tools, "log", interrupted)
    with pytest.raises(KeyboardInterrupt):
        scene3d_source._run_scene3d([sys.executable, "-c", child], dict(__import__("os").environ))
    assert marker.read_text() == "ok"
    # a render that does not stop within the grace period is terminated, never waited for forever
    monkeypatch.setattr(scene3d_source, "SCENE3D_CANCEL_GRACE_S", 0.5)
    marker.unlink()
    slow = child.replace("time.sleep(1.0)", "time.sleep(30)")
    with pytest.raises(KeyboardInterrupt):
        scene3d_source._run_scene3d([sys.executable, "-c", slow], dict(__import__("os").environ))
    assert not marker.exists()


def test_plan_says_a_room_is_still_to_render(tmp_path):
    ed = adlib.load_edit(_edit(tmp_path))
    assert scene3d_source.scene3d_status(ed) == [{"source": "SALA", "status": "render", "file": str(ed.sources["SALA"].path),
                                                  "why": "sala ainda não renderizada"}]
    plain = [{"id": "R1", "source": "CAM", "start": 0.0, "end": 1.0, "text": "a"}]
    assert scene3d_source.scene3d_status(adlib.load_edit(_edit(tmp_path, takes=plain))) == []

# the file each stage lives in: replacing the function there is what run_build sees
STAGE_FILES = [(words_stage, "stage_words"), (overlay_folder, "stage_overlay"), (base_stage, "stage_base"), (ui_frames, "stage_frames"), (compose_stage, "stage_compose")]


def test_run_build_renders_the_scene_after_words_and_before_the_first_render_stage(tmp_path, monkeypatch):
    ed = adlib.load_edit(_edit(tmp_path))
    order = []
    monkeypatch.setattr(scene3d_source, "ensure_scene3d", lambda e, words: order.append(("scene3d", e is ed, words.name)))
    for owner, name in STAGE_FILES:
        monkeypatch.setattr(owner, name, lambda *a, _n=name, **k: order.append(_n))
    monkeypatch.setattr(ad_sound, "audio_with_reuse", lambda *a, **k: order.append("audio"))
    args = SimpleNamespace(edit=str(ed.path), workers=1, overwrite=True, output=None, cover_output=None, range=None,
                           no_whisper=False, blocks=False)
    build.run_build(ed, tmp_path / "work", ["main"], build_stages.STAGES, args)
    assert order == ["stage_words", "stage_overlay", ("scene3d", True, "words.json"), "stage_base", "audio",
                     "stage_frames", "stage_compose"]
    order.clear()
    build.run_build(ed, tmp_path / "work", ["main"], ["words", "overlay"], args)     # nothing reads the room
    assert order == ["stage_words", "stage_overlay"]


class _Turns:
    """Stand-in of render_lock.BuildTurns that records when each turn begins."""

    def __init__(self, events):
        self.events = events

    def begin(self, desc, render=False):
        self.events.append(("begin", desc, render))

    def end(self, exc=None):
        self.events.append(("end",))


def test_the_room_is_asked_before_the_first_render_stage_even_without_base(tmp_path, monkeypatch):
    """--stages without base (frames, compose): the room is still asked, once, before the build takes its
    first render turn. Asked later it would wait behind the build's own seat between stages (BuildTurns),
    and skipped it would leave the source's room video missing or stale for the tools after the build."""
    ed = adlib.load_edit(_edit(tmp_path))
    events = []

    def scene(e, words):
        assert not any(ev[0] == "begin" and ev[2] for ev in events), "a sala foi pedida com uma vez de render tomada"
        events.append("scene3d")

    monkeypatch.setattr(scene3d_source, "ensure_scene3d", scene)
    for owner, name in STAGE_FILES:
        monkeypatch.setattr(owner, name, lambda *a, _n=name, **k: events.append(_n))
    monkeypatch.setattr(ad_sound, "audio_with_reuse", lambda *a, **k: events.append("audio"))
    args = SimpleNamespace(edit=str(ed.path), workers=1, overwrite=True, output=None, cover_output=None, range=None,
                           no_whisper=False, blocks=False)
    build.run_build(ed, tmp_path / "work", ["main"], ["frames", "compose"], args, _Turns(events))
    assert [e for e in events if e != ("end",)] == ["scene3d", ("begin", "frames", True), "stage_frames",
                                                     ("begin", "compose", True), "stage_compose"]
    # the order --stages gives: compose before base still asks the room before compose
    events.clear()
    build.run_build(ed, tmp_path / "work", ["main"], ["audio", "compose", "base"], args, _Turns(events))
    assert [e for e in events if e != ("end",)] == [("begin", "audio", False), "audio", "scene3d",
                                                     ("begin", "compose", True), "stage_compose",
                                                     ("begin", "base", True), "stage_base"]


HOOK_TAKES = [{"id": "R1", "source": "CAM", "start": 1.0, "end": 3.0, "text": "olha a sala",
               "picture": {"source": "SALA", "start": 0.0}},
              {"id": "R2", "source": "CAM", "start": 3.0, "end": 4.0, "text": "viu"},
              {"id": "R3", "source": "CAM", "start": 4.0, "end": 5.0, "text": "fim"}]


@needs_ffmpeg
def test_the_room_reaches_the_last_frame_any_hook_shows(tmp_path, monkeypatch):
    """F5 pending item: hooks (adlib.hook_data) that show the scene beyond the main edit's part. The room
    video is one file for every version, so it is rendered up to the last frame any hook shows, whichever
    --hook the build selects."""
    hooks = [{"id": "sala", "title": [["Olha", "*isso"]],
              "takes": [HOOK_TAKES[0], {"id": "R2", "source": "CAM", "start": 3.0, "end": 4.0, "text": "viu",
                                        "picture": {"source": "SALA", "start": 1.5}}]}]
    ed = adlib.load_edit(_edit(tmp_path, takes=HOOK_TAKES, hooks=hooks))
    assert scene3d_source.scene3d_frames(ed, "SALA", _scene(total=75)) == 60                # the main edit alone
    monkeypatch.setattr(scene3d_source, "resolve_scene3d", lambda ed, sid: _scene(total=75))
    run, calls = _fake_render()
    monkeypatch.setattr(scene3d_source, "_run_scene3d", run)
    done = scene3d_source.ensure_scene3d(ed, None)
    assert [d["frames"] for d in done] == [75] and calls[0][calls[0].index("--range") + 1] == "0:75"
    assert calls[0][calls[0].index("--edit") + 1] == str(ed.path)                 # timed by the main edit
    hook = adlib.load_edit(ed.path, hook="sala")
    assert hook.sources["SALA"].path == ed.sources["SALA"].path                    # one video for every version
    assert ad_files.count_frames(ed.sources["SALA"].path) == 75
    # a room only a hook shows is still rendered
    only_hook = [dict(HOOK_TAKES[0], picture=None), *HOOK_TAKES[1:]]
    only_hook[0].pop("picture")
    ed2 = adlib.load_edit(_edit(tmp_path, takes=only_hook, hooks=hooks))
    assert not scene3d_source.scene3d_uses(ed2, "SALA")
    assert [d["frames"] for d in scene3d_source.ensure_scene3d(ed2, None)] == [75]
    # a hook that shows the scene past its end is refused like the main edit
    monkeypatch.setattr(scene3d_source, "resolve_scene3d", lambda ed, sid: _scene(total=60))
    with pytest.raises(ValueError, match="up to frame 75, but it has 60"):
        scene3d_source.ensure_scene3d(ed, None)


def test_a_hook_cannot_re_time_a_take_the_room_follows(tmp_path, monkeypatch):
    """A covered take follows the MAIN edit's words: a hook that shows the room in that take but cuts other
    raw seconds is refused; one that cuts other seconds without showing the room is accepted."""
    retimed = [{"id": "sala", "title": [["Olha"]],
                "takes": [dict(HOOK_TAKES[0], start=1.2, end=3.2)]}]
    ed = adlib.load_edit(_edit(tmp_path, takes=HOOK_TAKES, hooks=retimed))
    monkeypatch.setattr(scene3d_source, "resolve_scene3d", lambda ed, sid: _scene(total=60))
    monkeypatch.setattr(scene3d_source, "_run_scene3d", lambda cmd, env: pytest.fail("render pedido para um gancho inválido"))
    with pytest.raises(ValueError, match="hook sala: take R1 shows scene SALA, whose room follows the words"):
        scene3d_source.ensure_scene3d(ed, None)
    camera = [{"id": "cam", "title": [["Olha"]],
               "takes": [{"id": "R1", "source": "CAM", "start": 1.2, "end": 3.2, "text": "olha a sala"}]}]
    ed = adlib.load_edit(_edit(tmp_path, takes=HOOK_TAKES, hooks=camera))
    scene3d_source.scene3d_hook_check(ed, adlib.load_edit(ed.path, hook="cam"), "SALA", _scene(total=60))


def test_colour_review_treats_scene_takes_as_screens(tmp_path, monkeypatch):
    ed = adlib.load_edit(_edit(tmp_path))
    seen = {}

    def fake(src, takes, fps, source, kinds=None):
        seen["kinds"] = kinds
        return {"source": source, "takes": [], "median": None, "white": None, "cast": None}

    monkeypatch.setattr(review.qc, "color_report", fake)
    timing = {"takes": [{"id": "R1", "out": 0.5, "end": 2.5}, {"id": "R2", "out": 2.5, "end": 3.5}]}
    review.check_color(ed, tmp_path, tmp_path / "v.mp4", timing, {"warnings": []})
    assert seen["kinds"] == {"R1": "screen"}


def _fixture_library():
    scene3d_source._scene3d_lib()
    from scene3d.library.catalog import load_library
    return load_library(REPO / "scene3d" / "fixtures" / "library" / "library.json")


def test_cc_by_credits_go_next_to_the_delivery(tmp_path, monkeypatch):
    """CC BY in the room (decision of the user, 19/12/2026): the build gathers the credit from the scene
    it validated itself and writes <delivery>.creditos.txt for the post's description; N7 warns."""
    lib = _fixture_library()
    scene = _scene(rooms=[SimpleNamespace(assets=["test_desk", "test_monitor_ccby"]),
                          SimpleNamespace(assets=["test_monitor_ccby"])], library=lib)
    credits = scene3d_source.scene3d_credits(scene)
    assert [c["asset"] for c in credits] == ["test_monitor_ccby"]
    ed = adlib.load_edit(_edit(tmp_path))
    logs = []
    monkeypatch.setattr(media_tools, "log", logs.append)
    delivery = tmp_path / "out" / "001.mp4"
    path = scene3d_source.write_scene3d_credits(ed, delivery, [{"source": "SALA", "profile": "N7", "credits": credits}])
    assert path == tmp_path / "out" / "001.creditos.txt"
    assert "«Monitor de teste», de Autor Fictício" in path.read_text(encoding="utf-8")
    assert any("crédito pendente (entrega N7)" in line for line in logs)
    # a room of CC0 assets needs no credit: no file
    assert scene3d_source.scene3d_credits(_scene(rooms=[SimpleNamespace(assets=["test_desk"])], library=lib)) == []
    assert scene3d_source.write_scene3d_credits(ed, tmp_path / "out" / "002.mp4", [{"credits": []}]) is None
    assert not (tmp_path / "out" / "002.creditos.txt").exists()
