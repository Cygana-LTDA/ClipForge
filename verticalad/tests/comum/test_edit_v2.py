"""clipforge.vertical-ad-edit v2 (item 6): parser, effective frame per take, byte-identical v1
filter graphs, source normalization with real FFmpeg, and the v1 -> v2 migration."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

import adlib
import base_stage
import layer_plan
import migrate_edit
import module_home
import plate_filters
import take_plates
from media import media_tools

REPO = module_home.MODULE_DIR.parent
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "edit-v2"
HAVE_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def _write(tmp_path, doc, name="edit.json"):
    p = tmp_path / name
    p.write_text(json.dumps(doc, ensure_ascii=False) if isinstance(doc, dict) else doc, encoding="utf-8")
    return p


def _v2(**over):
    d = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "pixel",
         "sources": {"A": {"file": "raw/a.mov", "tonemap": "on"}, "B": {"file": "raw/b.mov"}},
         "fps": 30, "frame": {"scale": 1.1, "cropX": 54, "cropY": 120, "face": [560, 700]}, "tonemap": "off",
         "intro": {"seconds": 1.0, "videoLead": 0.2}, "endCard": {"seconds": 1.0},
         "takes": [{"id": "R1", "source": "A", "start": 4.85, "end": 8.05, "zoom": 1.0, "text": "a",
                    "frame": {"cropX": 0, "face": [430, 650]}},
                   {"id": "R2", "source": "B", "start": 37.05, "end": 41.45, "zoom": 1.06, "text": "b"}],
         "overlay": {"timeline": "timeline.js"}, "output": "x.mp4"}
    d.update(over)
    return d


def _v1(**over):
    d = {"schema": "clipforge.vertical-ad-edit", "version": 1, "title": "t", "brand": "pixel", "source": "raw/a.mov",
         "fps": 30, "frame": {"scale": 1.3, "cropX": 0, "cropY": 540, "face": [630, 640]},
         "intro": {"seconds": 1.0}, "endCard": {"seconds": 1.0},
         "takes": [{"id": "R1", "start": 1.0, "end": 2.0, "zoom": 1.05}, {"id": "R2", "start": 3.0, "end": 4.5}],
         "overlay": {"timeline": "timeline.js"}, "output": "x.mp4"}
    d.update(over)
    return d


# ------------------------------------------------------------------ parser


def test_v2_sources_takes_and_effective_frame(tmp_path):
    ed = adlib.load_edit(_write(tmp_path, _v2()))
    assert ed.version == 2 and list(ed.sources) == ["A", "B"]
    r1, r2 = ed.takes
    assert (r1.source, r2.source) == ("A", "B")
    assert r1.source_path == tmp_path / "raw" / "a.mov" and r2.source_path == tmp_path / "raw" / "b.mov"
    # per-source tonemap wins, otherwise the top-level value
    assert (r1.tonemap, r2.tonemap) == ("on", "off")
    # takes[].frame replaces only the fields it names
    assert r1.frame == {"scale": 1.1, "cropX": 0, "cropY": 120, "face": [430, 650]}
    assert r1.frame_override == {"cropX": 0, "face": [430, 650]}
    assert r2.frame == {"scale": 1.1, "cropX": 54, "cropY": 120, "face": [560, 700]} and r2.frame_override is None
    assert ed.source_of(r2).file == "raw/b.mov"
    # take times are seconds of the take's own file; output layout is unchanged by v2
    assert (r1.frames, r2.frames) == (96, 132) and ed.total_frames == 30 + 96 + 132 + 30
    assert "source" not in ed.data and ed.data["sources"]["A"]["file"] == "raw/a.mov"


def test_v2_global_frame_defaults(tmp_path):
    ed = adlib.load_edit(_write(tmp_path, _v2(frame={"cropY": 300})))
    assert ed.takes[1].frame == {"scale": 1.2, "cropX": 0, "cropY": 300, "face": [648, 690]}


def test_v1_is_exposed_as_single_main_source(tmp_path):
    ed = adlib.load_edit(_write(tmp_path, _v1()))
    assert ed.version == 1 and list(ed.sources) == [adlib.MAIN_SOURCE_ID]
    assert ed.data["source"] == "raw/a.mov"                      # music.py / review.py still read it
    for k in ed.takes:
        assert k.source == "main" and k.source_path == tmp_path / "raw" / "a.mov" and k.tonemap == "auto"
        assert k.frame == {"scale": 1.3, "cropX": 0, "cropY": 540, "face": [630, 640]} and k.frame_override is None


def _without(d, *path):
    d = json.loads(json.dumps(d))
    cur = d
    for p in path[:-1]:
        cur = cur[p]
    del cur[path[-1]]
    return d


INVALID_V2 = [
    ("unknown version", _v2(version=3), "unsupported version"),
    ("version as bool", _v2(version=True), "unsupported version"),
    ("top-level source", _v2(source="raw/a.mov"), "top-level `source`"),
    ("no sources", _without(_v2(), "sources"), "needs `sources`"),
    ("empty sources", _v2(sources={}), "needs `sources`"),
    ("invalid source id", _v2(sources={"a b": {"file": "x.mov"}}), "invalid id"),
    ("source without file", _v2(sources={"A": {"tonemap": "on"}, "B": {"file": "b"}}), "file must be"),
    ("source unknown field", _v2(sources={"A": {"file": "a", "rotate": 90}, "B": {"file": "b"}}), "unknown field"),
    ("source bad tonemap", _v2(sources={"A": {"file": "a", "tonemap": "hdr"}, "B": {"file": "b"}}), "tonemap"),
    ("take without source", _without(_v2(), "takes", 1, "source"), "`source` is required"),
    ("take with unknown source", _v2(takes=[{"id": "R1", "source": "Z", "start": 0, "end": 1}]), "not declared"),
    ("duplicate take id", _v2(takes=[{"id": "R1", "source": "A", "start": 0, "end": 1},
                                     {"id": "R1", "source": "B", "start": 2, "end": 3}]), "duplicated"),
    ("invalid take id", _v2(takes=[{"id": "R1:x", "source": "A", "start": 0, "end": 1}]), "invalid"),
    ("end before start", _v2(takes=[{"id": "R1", "source": "A", "start": 2, "end": 2}]), "end must be after start"),
    ("take frame unknown key", _v2(takes=[{"id": "R1", "source": "A", "start": 0, "end": 1, "frame": {"cropx": 3}}]), "unknown field"),
    ("take frame fractional crop", _v2(takes=[{"id": "R1", "source": "A", "start": 0, "end": 1, "frame": {"cropX": 3.5}}]), "whole number"),
    ("take frame zero scale", _v2(takes=[{"id": "R1", "source": "A", "start": 0, "end": 1, "frame": {"scale": 0}}]), "scale"),
    ("take frame bad face", _v2(takes=[{"id": "R1", "source": "A", "start": 0, "end": 1, "frame": {"face": [1]}}]), "face"),
    ("take frame not object", _v2(takes=[{"id": "R1", "source": "A", "start": 0, "end": 1, "frame": [1, 2]}]), "object"),
    ("global frame unknown key", _v2(frame={"zoom": 2}), "unknown field"),
]


@pytest.mark.parametrize("doc,msg", [c[1:] for c in INVALID_V2], ids=[c[0] for c in INVALID_V2])
def test_v2_invalid_documents_are_rejected(tmp_path, doc, msg):
    with pytest.raises(ValueError, match=msg):
        adlib.load_edit(_write(tmp_path, doc))


def test_v2_duplicate_source_id_in_raw_json_is_rejected(tmp_path):
    text = json.dumps(_v2()).replace('"B": {"file": "raw/b.mov"}', '"A": {"file": "raw/b.mov"}')
    assert text.count('"A": {') == 2
    with pytest.raises(ValueError, match="duplicate id"):
        adlib.load_edit(_write(tmp_path, text))


@pytest.mark.parametrize("doc,msg", [
    (_v1(sources={"main": {"file": "a"}}), "requires version 2"),
    (_v1(takes=[{"id": "R1", "source": "main", "start": 0, "end": 1}]), "requires version 2"),
    (_v1(takes=[{"id": "R1", "start": 0, "end": 1, "frame": {"cropX": 0}}]), "requires version 2"),
    (_v1(takes=[{"id": "R1", "start": 0, "end": 1}, {"id": "R1", "start": 2, "end": 3}]), "duplicated"),
])
def test_v1_rejects_multi_source_fields(tmp_path, doc, msg):
    with pytest.raises(ValueError, match=msg):
        adlib.load_edit(_write(tmp_path, doc))


# ------------------------------------------------------------------ v1 filter graphs: byte-identical


def _capture_base(ed, monkeypatch, hdr, work):
    cmds = []

    class R:
        stdout = f"{ed.total_frames}\n"

    def fake_run(cmd, **kw):
        cmds.append(list(cmd))
        return R()
    monkeypatch.setattr(media_tools, "run", fake_run)
    monkeypatch.setattr(media_tools, "is_hdr", lambda p: hdr)
    base_stage.stage_base(ed, work)
    return cmds


GOLDEN = json.loads((FIXTURES / "v1-base-commands.json").read_text(encoding="utf-8"))["commands"]


@pytest.mark.parametrize("key", sorted(GOLDEN))
def test_v1_base_commands_are_unchanged(key, monkeypatch, tmp_path):
    rel, hdr = key.split("|")
    path = REPO / rel
    if not path.is_file():
        pytest.skip(f"{rel} not in this checkout (artifacts/ is local)")
    ed = adlib.load_edit(path)
    src = str(ed.rel(ed.data["source"]))
    work = tmp_path / "work"
    cmds = _capture_base(ed, monkeypatch, hdr == "hdr=True", work)
    norm = [[a.replace(src, "<SRC>").replace(str(work) + os.sep, "<WORK>/") for a in c] for c in cmds]
    assert norm == GOLDEN[key]


def test_v2_filter_normalizes_then_uses_take_frame_and_face(tmp_path):
    ed = adlib.load_edit(_write(tmp_path, _v2(takes=[
        {"id": "R1", "source": "A", "start": 0, "end": 1, "zoom": 1.1, "frame": {"cropX": 10, "face": [400, 600]}}])))
    vf = plate_filters.take_video_filter(ed, ed.takes[0], tonemap=True)
    parts = vf.split(",")
    assert parts[:2] == ["fps=30", "scale=1080:-2:flags=lanczos"]
    assert vf.index(media_tools.TONEMAP_HDR) < vf.index("scale=iw*1.1:ih*1.1:flags=lanczos")
    assert "crop=1080:1920:10:120" in parts
    # zoom 1.1 centred on the take's own face: (400*0.1, 600*0.1)
    assert parts[-3:] == ["scale=1188:2112:flags=lanczos", "crop=1080:1920:40:60", "setsar=1"]
    assert "fps=30" not in parts[2:]


def test_v1_and_migrated_v2_share_the_reframe_for_1080_wide_sources(tmp_path):
    v1 = adlib.load_edit(_write(tmp_path, _v1()))
    doc = migrate_edit.migrate(json.loads((tmp_path / "edit.json").read_text(encoding="utf-8")), tmp_path, tmp_path, 1080)
    v2 = adlib.load_edit(_write(tmp_path, doc, "edit-v2.json"))
    for a, b in zip(v1.takes, v2.takes):
        f1 = plate_filters.take_video_filter(v1, a, tonemap=False).split(",")
        f2 = plate_filters.take_video_filter(v2, b, tonemap=False).split(",")
        # v1 = reframe + fps + zoom; v2 = fps + normalize + reframe + zoom
        assert f2[:2] == layer_plan.normalize_filters(30)
        assert [x for x in f1 if x != "fps=30"] == f2[2:]


# ------------------------------------------------------------------ normalization with real FFmpeg


def _ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def _probe_stream(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                        "stream=width,height,r_frame_rate,nb_read_frames", "-of", "json", str(path)],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)["streams"][0]


@pytest.fixture(scope="module")
def synthetic_sources(tmp_path_factory):
    if not HAVE_FFMPEG:
        pytest.skip("ffmpeg/ffprobe not on PATH")
    d = tmp_path_factory.mktemp("sources")
    # a phone-like 4K60 take: coded landscape 3840x2160 with a 90 degree display matrix, so it
    # decodes as 2160x3840 portrait; plus a plain 1080x1920@30 take
    _ff("-f", "lavfi", "-i", "testsrc2=s=3840x2160:r=60:d=2", "-f", "lavfi", "-i", "sine=f=440:d=2",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "35", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
        str(d / "land4k.mp4"))
    _ff("-display_rotation:v:0", "90", "-i", str(d / "land4k.mp4"), "-c", "copy", str(d / "rot4k60.mp4"))
    _ff("-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=2", "-f", "lavfi", "-i", "sine=f=660:d=2",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "35", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
        str(d / "hd30.mp4"))
    return d


def test_probe_source_applies_rotation(synthetic_sources):
    p = media_tools.probe_source(str(synthetic_sources / "rot4k60.mp4"))
    assert (p["width"], p["height"]) == (2160, 3840) and abs(abs(p["rotation"]) - 90) == 0
    assert round(p["fps"]) == 60 and not p["hdr"]
    assert layer_plan.normalized_size(p["width"], p["height"]) == (1080, 1920)
    q = media_tools.probe_source(str(synthetic_sources / "hd30.mp4"))
    assert (q["width"], q["height"], round(q["fps"])) == (1080, 1920, 30)


def test_v2_base_normalizes_4k60_and_hd30_to_same_plate(synthetic_sources, tmp_path):
    doc = _v2(sources={"K": {"file": str(synthetic_sources / "rot4k60.mp4")}, "H": {"file": str(synthetic_sources / "hd30.mp4")}},
              frame={"scale": 1.0, "cropX": 0, "cropY": 0, "face": [540, 960]}, tonemap="auto",
              intro={"seconds": 0.2, "videoLead": 0.1}, endCard={"seconds": 0.2},
              takes=[{"id": "R1", "source": "K", "start": 0.3, "end": 0.8, "zoom": 1.0},
                     {"id": "R2", "source": "H", "start": 0.5, "end": 1.0, "zoom": 1.06},
                     {"id": "R3", "source": "K", "start": 1.0, "end": 1.4, "frame": {"scale": 1.2, "cropX": 100, "cropY": 200}}])
    ed = adlib.load_edit(_write(tmp_path, doc))
    work = tmp_path / "work"
    work.mkdir()
    base_stage.stage_base(ed, work)                      # raises if base.mp4 != total_frames
    lead = int(round(ed.lead * ed.fps))
    for i, k in enumerate(ed.takes):
        s = _probe_stream(work / f"v_{k.id}.mp4")
        assert (s["width"], s["height"], s["r_frame_rate"]) == (1080, 1920, "30/1")
        assert int(s["nb_read_frames"]) == k.frames + (lead if i == 0 else 0)
    s = _probe_stream(work / "base.mp4")
    assert (s["width"], s["height"], int(s["nb_read_frames"])) == (1080, 1920, ed.total_frames)


def test_v2_crop_outside_the_normalized_plate_is_an_error(synthetic_sources, tmp_path):
    doc = _v2(sources={"H": {"file": str(synthetic_sources / "hd30.mp4")}}, frame={"scale": 1.0, "cropX": 0, "cropY": 220},
              takes=[{"id": "R1", "source": "H", "start": 0.1, "end": 0.5}])
    ed = adlib.load_edit(_write(tmp_path, doc))
    with pytest.raises(ValueError, match="does not fit"):
        base_stage.stage_base(ed, tmp_path)


def test_v2_missing_source_file_is_an_error(tmp_path):
    ed = adlib.load_edit(_write(tmp_path, _v2()))
    with pytest.raises(FileNotFoundError, match="sources.A"):
        take_plates.check_v2_sources(ed)


# ------------------------------------------------------------------ migration


def test_migrate_rescales_rebases_and_never_overwrites(tmp_path):
    src_dir = tmp_path / "ws"
    src_dir.mkdir()
    v1 = _v1(music={"file": "../trilhas/x.mp3", "license": "ok", "dropAt": 1, "dropOn": "R1"},
             overlay={"timeline": "timeline.js", "css": "scene.css"},
             cover={"at": 1.0, "output": "Clips/p/capa.png"}, output="Clips/p/001.mp4",
             hooks=[{"id": "B", "title": [["a"]], "output": "p/b.mp4", "cover": {"at": 1.0, "output": "p/b.png"}}])
    inp = _write(src_dir, v1)
    before = inp.read_bytes()
    out = tmp_path / "out" / "edit-v2.json"
    assert migrate_edit.main([str(inp), str(out), "--source-width", "2160"]) == 0
    assert inp.read_bytes() == before
    d = json.loads(out.read_text(encoding="utf-8"))
    assert d["version"] == 2 and "source" not in d
    assert d["sources"] == {"main": {"file": "../ws/raw/a.mov"}}
    assert d["frame"] == {"scale": 2.6, "cropX": 0, "cropY": 540, "face": [630, 640]}     # 1.3 * 2160 / 1080
    assert d["music"]["file"] == "../trilhas/x.mp3"                                        # tmp/trilhas from tmp/out
    assert d["overlay"] == {"timeline": "../ws/timeline.js", "css": "../ws/scene.css"}
    # (the equality above also says that overlay.color is not added: an old piece keeps its colours)
    assert d["output"] == "../ws/Clips/p/001.mp4" and d["cover"]["output"] == "../ws/Clips/p/capa.png"
    assert d["hooks"][0]["output"] == "../ws/p/b.mp4" and d["hooks"][0]["cover"]["output"] == "../ws/p/b.png"
    assert [list(t)[:2] for t in d["takes"]] == [["id", "source"], ["id", "source"]]
    ed1, ed2 = adlib.load_edit(inp), adlib.load_edit(out)
    assert ed2.total_frames == ed1.total_frames
    assert [k.source_path.resolve() for k in ed2.takes] == [k.source_path.resolve() for k in ed1.takes]
    # never overwrites, and leaves no temporary file behind
    stamp = out.read_bytes()
    assert migrate_edit.main([str(inp), str(out), "--source-width", "1080"]) == 2
    assert out.read_bytes() == stamp
    assert sorted(p.name for p in out.parent.iterdir()) == ["edit-v2.json"]


def test_migrate_keeps_scale_for_1080_wide_and_refuses_v2(tmp_path):
    inp = _write(tmp_path, _v1(frame={"cropY": 220}))
    out = tmp_path / "v2.json"
    assert migrate_edit.main([str(inp), str(out), "--source-width", "1080"]) == 0
    d = json.loads(out.read_text(encoding="utf-8"))
    assert d["frame"] == {"cropY": 220} and d["sources"] == {"main": {"file": "raw/a.mov"}}
    assert migrate_edit.main([str(out), str(tmp_path / "v3.json"), "--source-width", "1080"]) == 2
    assert not (tmp_path / "v3.json").exists()


def test_migrate_default_scale_is_made_explicit_for_4k(tmp_path):
    d = migrate_edit.migrate(_v1(frame={"cropX": 4}), tmp_path, tmp_path, 2160)
    assert d["frame"] == {"cropX": 4, "scale": 2.4}


def test_migrate_needs_the_source_or_a_width(tmp_path):
    inp = _write(tmp_path, _v1())
    assert migrate_edit.main([str(inp), str(tmp_path / "v2.json")]) == 2
    assert not (tmp_path / "v2.json").exists()


def test_migrate_probes_the_source_width(synthetic_sources, tmp_path):
    inp = _write(tmp_path, _v1(source=str(synthetic_sources / "rot4k60.mp4"), frame={"scale": 0.65, "cropX": 0, "cropY": 0}))
    out = tmp_path / "v2.json"
    assert migrate_edit.main([str(inp), str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["frame"]["scale"] == 1.3                  # 0.65 * 2160 / 1080
