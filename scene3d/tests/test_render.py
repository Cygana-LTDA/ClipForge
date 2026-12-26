"""The render command (scene3d.render) with a fake builder: frames and per-take chunks, the cache,
ffprobe before promotion, cleanup of partial files, timeout, the queue and the comparison."""
import copy
import hashlib
import json
import os
import shutil
import sys
from contextlib import nullcontext
from pathlib import Path

import pytest

from scene3d.library.catalog import load_library
from scene3d.render import encode, images, pipeline, queue
from scene3d.render.__main__ import compare_manifests
from scene3d.render.blender import Blender
from scene3d.validate import registry as R

from .conftest import FIXTURES, QUEUE_ENV, load_json, use_real_queue

FAKE = Path(__file__).with_name("fake_builder.py")
PILOT = FIXTURES / "documents" / "valid" / "pilot-layer.json"
THREE = FIXTURES / "documents" / "valid" / "three-rooms.json"
EDIT = FIXTURES / "edit" / "edit.json"
WORDS = FIXTURES / "edit" / "words.json"

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                  reason="FFmpeg e ffprobe no PATH")


@pytest.fixture()
def assets(tmp_path, context):
    """The test catalog with real (fake-content) files on disk, so the input re-hash passes."""
    raw = load_json(context["library_path"])
    root = tmp_path / "assets"
    for a in raw["assets"]:
        for f in a["files"]:
            data = f"bytes de {f['path']}".encode()
            p = root / f["path"]
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            f["sha256"] = hashlib.sha256(data).hexdigest()
            f["bytes"] = len(data)
    lib_path = tmp_path / "library.json"
    lib_path.write_text(json.dumps(raw), encoding="utf-8")
    return {"root": root, "library": load_library(lib_path)}


def _fake(monkeypatch, mode="ok", count=None):
    monkeypatch.setenv("FAKE_BUILDER_MODE", mode)
    if count:
        monkeypatch.setenv("FAKE_BUILDER_COUNT", str(count))
    return Blender(prefix=[sys.executable, str(FAKE)], gpu="fake")


def _req(assets, tmp_path, profile, **kw):
    kw.setdefault("document", PILOT)
    return pipeline.Request(profile=profile, out_dir=tmp_path / "out", words=WORDS, library=assets["library"],
                            assets_root=assets["root"], log=lambda *_: None, **kw)


def _sessions(count: Path) -> int:
    return len(count.read_text(encoding="utf-8").splitlines()) if count.exists() else 0


@needs_ffmpeg
def test_frames_profile_png_hash_and_cache(tmp_path, assets, monkeypatch):
    count = tmp_path / "count.txt"
    blender = _fake(monkeypatch, count=count)
    m = pipeline.render(_req(assets, tmp_path, "sketch", frames=[0, 39]), blender)
    assert m["schema"] == "clipforge.scene3d-render-result" and m["profile"]["id"] == "N1"
    assert [f["frame"] for f in m["frames"]] == [0, 39]
    for f in m["frames"]:
        assert Path(f["file"]).is_file() and not f["cached"]
        assert f["pixelSha256"] == images.pixel_hash(Path(f["file"]))
    assert (tmp_path / "out" / "pilot-layer-N1.json").is_file()
    assert not (tmp_path / "out" / ".partial").exists(), "parciais apagados"
    # second run: every frame from the cache, Blender not started
    m2 = pipeline.render(_req(assets, tmp_path, "N1", frames=[0, 39, 40]), blender)
    assert [f["cached"] for f in m2["frames"]] == [True, True, False]
    assert _sessions(count) == 2
    assert json.loads(count.read_text(encoding="utf-8").splitlines()[1])["frames"] == [40]
    # a cache file that no longer matches its SHA-256 is rendered again, never trusted
    key = m2["frames"][0]["key"]
    (Path(pipeline.cache_root()) / "frames" / f"{key}.png").write_bytes(b"estragado")
    m3 = pipeline.render(_req(assets, tmp_path, "N1", frames=[0]), blender)
    assert m3["frames"][0]["cached"] is False and _sessions(count) == 3


@pytest.mark.render
@needs_ffmpeg
def test_range_profile_one_chunk_per_take_and_resume(tmp_path, assets, monkeypatch, context):
    """Three rooms (the card of the fixture switched to layer): one MP4 per take, joined by stream
    copy; a failure keeps the finished chunks, a rerun resumes. The N2 here is silent (audio=False:
    the fixture edit's camera files do not exist; test_n2_mixes_the_takes_audio has the sound). In
    Workbench the three takes are cheap enough to share one Blender session (render/sessions.py),
    so the failure after 50 frames leaves no finished chunk."""
    doc = copy.deepcopy(load_json(THREE))
    for room in doc["rooms"]:
        for person in room.get("cast", []):
            person["mode"] = "layer"
    p = tmp_path / "three.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    count = tmp_path / "count.txt"
    _fake(monkeypatch, mode="fail-after:50", count=count)
    with pytest.raises(pipeline.RenderError) as e:
        pipeline.render(_req(assets, tmp_path, "N2", document=p, edit=EDIT, encoder="libx264", audio=False),
                        Blender(prefix=[sys.executable, str(FAKE)]))
    assert e.value.code == "builder.failed"
    assert not (tmp_path / "out" / ".partial").exists()
    assert not (tmp_path / "out" / "three-N2.mp4").exists()
    chunks = sorted((Path(pipeline.cache_root()) / "chunks").glob("*.mp4"))
    assert len(chunks) == 0 and not list((Path(pipeline.cache_root()) / "chunks").glob("*.partial*"))
    monkeypatch.setenv("FAKE_BUILDER_MODE", "ok")
    m = pipeline.render(_req(assets, tmp_path, "N2", document=p, edit=EDIT, encoder="libx264", audio=False),
                        Blender(prefix=[sys.executable, str(FAKE)]))
    total = load_json(FIXTURES / "documents" / "valid" / "three-rooms.expected.json")["resolved"]["totalFrames"]
    assert m["frames"] == total and len(m["chunks"]) == 3
    assert [c["range"] for c in m["chunks"]] == [[0, 96], [96, 141], [141, 261]]
    info = encode.probe(Path(m["mp4"]))
    assert encode.probe_mismatches(info, 540, 960, total) == []
    assert m["sha256"] == images.file_hash(Path(m["mp4"]))
    # rerun: all chunks from the cache, no Blender
    before = _sessions(count)
    m2 = pipeline.render(_req(assets, tmp_path, "N2", document=p, edit=EDIT, encoder="libx264", audio=False),
                         Blender(prefix=[sys.executable, str(FAKE)]))
    assert _sessions(count) == before and all(c["cached"] for c in m2["chunks"])
    assert [c["sha256"] for c in m2["chunks"]] == [c["sha256"] for c in m["chunks"]]


@pytest.mark.render
@needs_ffmpeg
def test_failed_chunk_keeps_the_finished_ones(tmp_path, assets, monkeypatch):
    doc = copy.deepcopy(load_json(THREE))
    for room in doc["rooms"]:
        for person in room.get("cast", []):
            person["mode"] = "layer"
    p = tmp_path / "three.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    blender = Blender(prefix=[sys.executable, str(FAKE)])
    monkeypatch.setenv("FAKE_BUILDER_MODE", "ok")
    pipeline.render(_req(assets, tmp_path, "N2", document=p, edit=EDIT, encoder="libx264", audio=False, range_=[0, 96]), blender)
    count = tmp_path / "count.txt"
    monkeypatch.setenv("FAKE_BUILDER_COUNT", str(count))
    m = pipeline.render(_req(assets, tmp_path, "N2", document=p, edit=EDIT, encoder="libx264", audio=False), blender)
    assert [c["cached"] for c in m["chunks"]] == [True, False, False]
    # the two missing takes are consecutive and cheap in Workbench: one Blender session
    assert _sessions(count) == 1 and m["blenderSessions"] == [["corredor", "R2"]]


def test_timeout_kills_the_builder(tmp_path, assets, monkeypatch):
    blender = _fake(monkeypatch, mode="hang")
    with pytest.raises(pipeline.RenderError) as e:
        pipeline.render(_req(assets, tmp_path, "N1", frames=[0], timeout=2.0), blender)
    assert e.value.code == "render.timeout"
    assert not (tmp_path / "out" / ".partial").exists()


def test_builder_output_is_checked(tmp_path, assets, monkeypatch):
    blender = _fake(monkeypatch, mode="wrong-frames")
    with pytest.raises(pipeline.RenderError) as e:
        pipeline.render(_req(assets, tmp_path, "N1", frames=[0, 39]), blender)
    assert e.value.code == "builder.frames_mismatch"


def test_card_mode_is_refused_before_the_queue(tmp_path, assets, monkeypatch):
    # since F2 the card renders with the static camera, but only with the take's recording: the
    # fixture edit has none, so the render stops before the queue (and before Blender)
    blender = _fake(monkeypatch)
    with pytest.raises(pipeline.RenderError) as e:
        pipeline.render(_req(assets, tmp_path, "N1", document=THREE, frames=[0]), blender)
    assert e.value.code == "cast.card_without_footage"


class _FakeLock:
    SHORT, LONG = "short", "long"

    def __init__(self):
        self.calls = []
        self.long_kwargs = []                 # weights, estimate and declaration of each BuildTurns (F3.5)
        self.declares = []                    # the declaration of each short turn

    def render_turn(self, description, priority, kind, declare=None):
        from contextlib import contextmanager
        calls = self.calls
        self.declares.append(declare)

        @contextmanager
        def cm():
            calls.append(("turn", priority, description, kind))
            yield None
        return cm()

    def BuildTurns(self, description, priority, render_turns, kind, weights=None, estimate_s=None, declare=None):
        calls = self.calls
        self.long_kwargs.append({"weights": weights, "estimate_s": estimate_s, "declare": declare})

        class T:
            stages = []

            def begin(self, stage, render):
                calls.append(("begin", priority, stage, render_turns, kind))

            def end(self, exc=(None, None, None)):
                if calls and calls[-1][0] == "begin":
                    T.stages.append({"queueS": 0.0})
                    calls.append(("end",))

            def close(self):
                calls.append(("close",))
        return T()


@pytest.mark.render
@needs_ffmpeg
def test_queue_short_for_previews_long_per_take(tmp_path, assets, monkeypatch):
    lock = _FakeLock()
    monkeypatch.setattr(queue, "render_lock", lambda: lock)
    doc = copy.deepcopy(load_json(THREE))
    for room in doc["rooms"]:
        for person in room.get("cast", []):
            person["mode"] = "layer"
    p = tmp_path / "three.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    blender = _fake(monkeypatch)
    pipeline.render(_req(assets, tmp_path, "N1", frames=[0]), blender)
    assert lock.calls == [("turn", "short", "scene3d N1 pilot-layer", "blender-preview")]
    # the preview declares its room's budget to the scheduler, not the row's ceiling
    budgets = _budgets(PILOT, assets)
    assert lock.declares == [R.scheduler_declaration("workbench", list(budgets.values()))]
    assert lock.declares[0]["ramMiB"] > 0 and lock.declares[0]["vramMiB"] > 0
    lock.calls.clear()
    pipeline.render(_req(assets, tmp_path, "N6", document=p, edit=EDIT, encoder="libx264"), blender)
    begins = [c for c in lock.calls if c[0] == "begin"]
    # one long turn per Blender session (render/sessions.py): in EEVEE the 96 frames of R1 are
    # worth a session of their own, the 45 of the corridor share one with R2; the room without
    # speech has no take, so it is named by the room
    assert [b[2] for b in begins] == ["take R1", "takes corredor, R2"]
    assert all(b[1] == "long" and b[3] == 2 and b[4] == "blender-preview" for b in begins)   # N6: EEVEE
    assert lock.calls[-1] == ("close",)
    # F3.5: the remaining time is weighed by the frames of each session, and the forecast before the
    # first session is F0's (0.30 s per EEVEE frame + 2.5 s to open Blender, per session)
    (kw,) = lock.long_kwargs
    assert kw["weights"] == [96.0, 165.0]
    # one declaration for the long render: the largest of its rooms (one room at a time in Blender)
    assert kw["declare"] == R.scheduler_declaration("eevee", list(_budgets(p, assets, EDIT).values()))
    assert kw["estimate_s"] == pytest.approx(261 * 0.30 + 2 * 2.5)
    # cached work never waits in the queue
    lock.calls.clear()
    pipeline.render(_req(assets, tmp_path, "N6", document=p, edit=EDIT, encoder="libx264"), blender)
    assert [c for c in lock.calls if c[0] in ("begin", "turn")] == []


def _budgets(document: Path, assets, edit: Path | None = None) -> dict:
    from scene3d.validate.render_input import build_render_input
    out: dict = {}
    build_render_input(document, "N1", output_dir=Path(assets["root"]) / ".budgets", frames=[0], words_path=WORDS,
                       assets_root=assets["root"], library=assets["library"], check_files=False, edit_path=edit,
                       room_budgets=out)
    assert out
    return out


def test_scheduler_declaration_follows_the_room_budget():
    """Workbench and EEVEE declare their room's peaks (measured model + margin, registry.SCHEDULER_MODEL); a
    room at the budget limit still asks for about the blender-preview row's ceiling; Cycles keeps the row."""
    small = {"texture2k": 3.125, "triangles": 60_000}
    pilot = {"texture2k": 31.0, "triangles": 118_000}
    limit = {"texture2k": R.ROOM_BUDGET["texture2k"]["error"], "triangles": R.ROOM_BUDGET["triangles"]["error"]}
    eevee = [R.scheduler_declaration("eevee", [b]) for b in (small, pilot, limit)]
    # measured 19/12/2026 (process tree, scheduler.py --measure): small 902/1440, pilot 1697/1905 MiB of RAM/VRAM
    assert eevee[0]["ramMiB"] >= 902 and eevee[0]["vramMiB"] >= 1440
    assert eevee[1]["ramMiB"] >= 1697 and eevee[1]["vramMiB"] >= 1905
    # the big room still asks for (at least) the row's ceiling: 3.480 MiB of RAM and 4.915 MiB of VRAM
    assert eevee[2]["ramMiB"] >= 3480 and eevee[2]["vramMiB"] >= 4915
    assert eevee[0]["ramMiB"] < eevee[1]["ramMiB"] < eevee[2]["ramMiB"]
    wb = R.scheduler_declaration("workbench", [pilot])
    assert wb["ramMiB"] >= 1043 and wb["vramMiB"] >= 348
    # several rooms: the largest one (the builder resets Blender between rooms)
    assert R.scheduler_declaration("eevee", [small, pilot]) == eevee[1]
    assert R.scheduler_declaration("cycles", [pilot]) is None
    assert R.scheduler_declaration("eevee", []) is None


def test_an_e2e_goes_back_to_the_real_queue_with_the_turn_it_inherited(monkeypatch, tmp_path):
    # private folders first: a turn of the real queue means nothing there
    assert "CLIPFORGE_SCHEDULER_HELD" not in os.environ
    assert os.environ["CLIPFORGE_SCHEDULER_DIR"] != str(tmp_path)
    inherited = {**dict.fromkeys(QUEUE_ENV), "CLIPFORGE_SCHEDULER_DIR": str(tmp_path),
                 "CLIPFORGE_SCHEDULER_HELD": "0001-1-x.ticket"}
    use_real_queue(monkeypatch, inherited)
    assert {name: os.environ.get(name) for name in QUEUE_ENV} == inherited


def test_real_render_lock_interface_in_private_folders(tmp_path, assets, monkeypatch):
    """The public interface of render_lock.py, as it is today, admits a preview and a long render
    (private queue folders from conftest)."""
    rl = queue.render_lock()
    assert {"render_turn", "BuildTurns", "SHORT", "LONG"} <= set(dir(rl))
    with queue.short_turn("scene3d teste curto", "blender-preview") as turn:
        assert turn.kind == "blender-preview"
    with queue.short_turn("scene3d teste curto", "blender-preview", declare={"ramMiB": 900, "vramMiB": 1500}) as turn:
        assert (turn.need.ram_mib, turn.need.vram_mib, turn.need.gpu) == (900, 1500, True)
    with monkeypatch.context() as m:            # a mask or a light probe learns its memory apart from the renders
        m.setattr(rl, "render_turn", lambda *a, **options: nullcontext(options))
        with queue.short_turn("x", "blender-cycles", memory_label="mask") as asked:
            assert asked == {"kind": "blender-cycles", "memory_label": "mask"}
    turns = queue.LongTurns("scene3d teste longo", 2, "blender-cycles")
    for stage in ("take A", "take B"):
        with turns.chunk(stage):
            pass
    turns.close()
    assert len(turns.waits) == 2
    import scheduler
    rows = [json.loads(line) for line in (scheduler.scheduler_dir() / "history.jsonl").read_text(
        encoding="utf-8").splitlines() if line.strip()]
    assert [r["kind"] for r in rows if r["event"] == "end"] == ["blender-preview", "blender-preview", "blender-cycles",
                                                                 "blender-cycles"]


def test_scheduler_kind_per_profile():
    """Workbench/EEVEE (N1, N2, N3, N6) as blender-preview, Cycles (N4, N5, N7) as blender-cycles;
    both rows exist in the scheduler's job-resources.json and reserve the GPU."""
    got = {pid: queue.kind_for(spec) for pid, spec in R.PROFILES.items() if spec["engine"]}
    assert got == {"N1": "blender-preview", "N2": "blender-preview", "N3": "blender-preview",
                   "N6": "blender-preview", "N4": "blender-cycles", "N5": "blender-cycles", "N7": "blender-cycles"}
    queue.render_lock()
    import scheduler
    table = scheduler.load_table()
    assert all(table[k]["gpu"] for k in set(got.values()))


def test_encode_arguments_follow_the_animation_engine():
    args = encode.sequence_args(Path("C:/f"), 96, 45, "delivery", "h264_amf", 6, Path("C:/o.mp4"))
    s = " ".join(args)
    assert "-start_number 96" in s and "-frames:v 45" in s and "-threads 6" in s
    assert "-c:v h264_amf -usage transcoding -quality quality -rc vbr_peak -b:v 14M -maxrate 16M -bufsize 32M" in s
    assert encode.COLOR_FILTER in args and "-an" in args
    assert encode.codec_args("draft", "libx264")[:2] == ["-c:v", "libx264"]
    with pytest.raises(ValueError):
        encode.concat_list(["a b.mp4"])


def test_probe_mismatches():
    good = {"videoStreams": 1, "audioStreams": 0, "codec": "h264", "width": 540, "height": 960, "pixFmt": "yuv420p",
            "rFrameRate": 30.0, "avgFrameRate": 30.0, "frames": 96, "colorSpace": "bt709", "colorPrimaries": "bt709",
            "colorTransfer": "bt709", "colorRange": "tv", "duration": 3.2}
    assert encode.probe_mismatches(good, 540, 960, 96) == []
    bad = {**good, "frames": 95, "audioStreams": 1, "colorRange": "pc"}
    assert len(encode.probe_mismatches(bad, 540, 960, 96)) == 3


def test_timeouts_follow_f0_numbers():
    assert pipeline.timeout_for("cycles", 240) == pytest.approx((R.SESSION_SECONDS + 240 * 6.2) * R.TIMEOUT_FACTOR)
    assert pipeline.timeout_for("workbench", 6) < 120
    # a measured forecast only raises the limit: a slow room is not a hung Blender, and a few fast
    # rows never shorten F0's
    assert pipeline.timeout_for("cycles", 240, 3000.0) == pytest.approx(3000.0 * R.TIMEOUT_FACTOR)
    assert pipeline.timeout_for("cycles", 240, 1.0) == pipeline.timeout_for("cycles", 240)


def test_chunk_key():
    prof = {"id": "N7", "engine": "cycles", "samples": 64, "threads": 6, "width": 1080, "height": 1920}
    k = pipeline.chunk_key("a" * 64, prof, 0, 96, "h264_amf", "delivery")
    assert k == pipeline.chunk_key("a" * 64, {**prof, "range": [0, 5]}, 0, 96, "h264_amf", "delivery")
    assert k != pipeline.chunk_key("a" * 64, prof, 0, 96, "libx264", "delivery")
    assert k != pipeline.chunk_key("a" * 64, {**prof, "threads": 12}, 0, 96, "h264_amf", "delivery")


@needs_ffmpeg
def test_compare_exact_and_tolerance(tmp_path):
    sys.path.insert(0, str(FAKE.parent))
    from fake_builder import png
    a, b, c, d = (tmp_path / f"{n}.png" for n in "abcd")
    png(a, 64, 32, (100, 100, 100))
    png(b, 64, 32, (100, 100, 100))
    png(c, 64, 32, (101, 100, 100))     # every pixel 1 level off: share 100% > 8%
    png(d, 64, 32, (140, 100, 100))
    assert images.compare(a, b, "exact")["ok"]
    assert not images.compare(a, c, "exact")["ok"]
    res = images.compare(a, c, "tolerance")
    assert res["maxLevel"] == 1 and res["pixelShare"] == 1.0 and not res["ok"]
    assert images.compare(a, b, "tolerance")["ok"]
    assert not images.compare(a, d, "tolerance")["ok"]
    # the CLI compare reads two manifests of the same frames profile
    ma = {"profile": {"id": "N3"}, "frames": [{"frame": 0, "file": str(a)}]}
    mb = {"profile": {"id": "N3"}, "frames": [{"frame": 0, "file": str(b)}]}
    pa, pb = tmp_path / "a.json", tmp_path / "b.json"
    pa.write_text(json.dumps(ma), encoding="utf-8")
    pb.write_text(json.dumps(mb), encoding="utf-8")
    assert compare_manifests(pa, pb)["ok"]


@needs_ffmpeg
def test_render_of_a_cc_by_scene_writes_its_credits(tmp_path, assets, monkeypatch):
    """CC BY in the scene (decision of the user, 19/12/2026): the manifest lists the credit and the text
    for the post's description lands next to it (scene3d/library/credits.py)."""
    src = FIXTURES / "documents" / "invalid" / "license-not-accepted.json"
    docs = tmp_path / "fixtures" / "documents" / "invalid"
    docs.mkdir(parents=True)
    shutil.copytree(FIXTURES / "edit", tmp_path / "fixtures" / "edit")
    doc = docs / "cena-ccby.json"
    doc.write_text(src.read_text(encoding="utf-8").replace('"test_monitor_ccbysa"', '"test_monitor_ccby"'),
                   encoding="utf-8")
    m = pipeline.render(_req(assets, tmp_path, "N1", frames=[0], document=doc), _fake(monkeypatch))
    assert [c["asset"] for c in m["credits"]] == ["test_monitor_ccby"]
    text = (tmp_path / "out" / "cena-ccby-N1.creditos.txt").read_text(encoding="utf-8")
    assert "«Monitor de teste», de Autor Fictício" in text
    assert json.loads((tmp_path / "out" / "cena-ccby-N1.json").read_text(encoding="utf-8"))["credits"] == m["credits"]


@needs_ffmpeg
def test_clean_plate(tmp_path, assets, monkeypatch):
    """The room without the recorded person: her resolver is never asked, the hash is the one of a room
    without a recording, and the output has its own name and says what it is."""
    blender = _fake(monkeypatch)
    asked = []

    def people(req, log):
        asked.append(req.profile)
        return lambda scene: []
    monkeypatch.setattr(pipeline, "people_resolver", people)
    normal = pipeline.render(_req(assets, tmp_path, "N1", frames=[0]), blender)
    assert asked == ["N1"] and "cleanPlate" not in normal
    clean = pipeline.render(_req(assets, tmp_path, "N1", frames=[0], clean_plate=True), blender)
    assert asked == ["N1"] and clean["cleanPlate"] is True
    assert clean["rooms"] == normal["rooms"] and clean["frames"][0]["cached"], "same key as without a recording"
    out = tmp_path / "out"
    assert json.loads((out / "pilot-layer-N1.json").read_text(encoding="utf-8")).get("cleanPlate") is None
    assert json.loads((out / "pilot-layer-N1-clean-plate.json").read_text(encoding="utf-8"))["cleanPlate"] is True


def test_clean_plate_refusals(tmp_path, assets, monkeypatch):
    blender = _fake(monkeypatch)
    for kw in ({"profile": "N7"}, {"profile": "delivery"}, {"profile": "N1", "frames": [0], "matte": {"R1": tmp_path}},
               {"profile": "N1", "frames": [0], "document": THREE}):          # THREE has a card
        with pytest.raises(ValueError, match="clean-plate"):
            pipeline.render(_req(assets, tmp_path, kw.pop("profile"), clean_plate=True, **kw), blender)
