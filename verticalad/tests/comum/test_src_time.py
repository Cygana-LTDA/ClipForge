"""Raw time under the image in the overlay (2026-12-09, Shiva Switch part 2, improvement 3).

The boot stopwatch of that video rebuilt the output -> raw mapping by hand (a SEG table in
timeline.js) and interpolated straight over a curved ramp. ad_timing.add_picture_timing now writes the
image curve of every take into TIMING (TIMING.lead, TIMING.takes[i].picture) and engine.js
srcTime(t) maps an output time to {take, source, time}. These tests pin srcTime to the frames the
plates use (build_plates / ramp_plate: adlib.ramp_times over the take plus the intro lead, the
freeze, the lead sought earlier at real speed), running the real engine.js in Node."""
import json
import shutil
import subprocess

import pytest

import ad_timing
import adlib
import module_home

ENGINE = module_home.MODULE_DIR / "template" / "engine.js"
FPS = 30

# Runs engine.js as the page does (globals, window === globalThis) and prints srcTime of every frame.
NODE_SCRIPT = r"""
const fs = require('fs'), vm = require('vm');
const [engine, timingFile] = process.argv.slice(2);
const ctx = { console, TIMING: JSON.parse(fs.readFileSync(timingFile, 'utf8')) };
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(engine, 'utf8') +
  '\n;globalThis.__out = Array.from({length: TIMING.frames}, (_, f) => srcTime(f / TIMING.fps));', ctx);
process.stdout.write(JSON.stringify(ctx.__out));
"""

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="node not on PATH")


def _edit(tmp_path, takes, intro=0.5, lead=0.2333):
    d = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "shiva-labs", "fps": FPS,
         "intro": {"seconds": intro, "videoLead": lead}, "variant": "organic", "endCard": {"seconds": 1.5},
         "sources": {"A": {"file": "a.mov"}, "B": {"file": "b.mov"}}, "takes": takes,
         "overlay": {"timeline": "timeline.js"}, "cover": {"at": 0.0, "output": "out/capa.png"}, "output": "out/001 - T.mp4"}
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return adlib.load_edit(p)


def _timing(ed):
    """The keys stage_words writes that srcTime reads (fps, frames, intro, takes out/end) + the picture curve."""
    t = {"fps": ed.fps, "frames": ed.total_frames, "intro": ed.intro,
         "takes": [{"id": k.id, "out": round(k.out, 4), "end": round(k.out_end, 4), "src": [k.start, round(k.end, 4)],
                    "zoom": k.zoom} for k in ed.takes]}
    return ad_timing.add_picture_timing(ed, t)


def _expected(ed):
    """Source time the plates use for every output frame, from build_plates' own rules."""
    out = [None] * ed.total_frames
    lead = int(round(ed.lead * ed.fps))
    for i, k in enumerate(ed.takes):
        lf = lead if i == 0 else 0
        first = int(round(k.out * ed.fps)) - lf
        ramp = k.video_ramp
        times = adlib.ramp_times(k.frames + lf, ed.fps, ramp["end"] - k.video_start, ramp["from"], ramp["to"]) if ramp else None
        for j in range(k.frames + lf):
            if k.video_freeze:
                time = k.video_start
            elif ramp:
                time = k.video_start + times[j]
            else:
                time = k.video_start - lf / ed.fps + j / ed.fps
            out[first + j] = {"take": k.id, "source": k.video_source, "time": time, "frame": j - lf}
    return out


def _src_times(tmp_path, timing):
    script, tfile = tmp_path / "src_time.js", tmp_path / "timing.json"
    script.write_text(NODE_SCRIPT, encoding="utf-8")
    tfile.write_text(json.dumps(timing), encoding="utf-8")
    r = subprocess.run(["node", str(script), str(ENGINE), str(tfile)], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


TAKES = [
    # first take: 2x easing down to 1x over the take and the intro lead (Cygana 08/12)
    {"id": "H", "source": "A", "start": 3.0, "end": 4.4, "audio": "mute",
     "picture": {"source": "B", "start": 1.0, "end": 3.6, "speed": {"from": 2}}},
    {"id": "R1", "source": "A", "start": 4.4, "end": 6.1, "text": "fala"},                      # real speed
    # the ~60 s boot at a constant 8x (Shiva 09/12)
    {"id": "A1", "source": "A", "start": 6.1, "end": 8.6, "audio": "mute",
     "picture": {"source": "A", "start": 10.0, "end": 10.0 + 8 * 2.5, "speed": 8}},
    # 12x easing down to 1x on the cut
    {"id": "A2", "source": "A", "start": 8.6, "end": 9.6, "audio": "mute",
     "picture": {"source": "A", "start": 31.0, "end": 31.0 + 9.0, "speed": {"from": 12}}},
    # slow motion easing in (Pixel 07/12), a cutaway at real speed and a freeze
    {"id": "R2", "source": "B", "start": 20.0, "end": 23.2, "text": "outra",
     "picture": {"source": "A", "start": 50.0, "end": 50.5, "speed": {"from": 0.08}}},
    {"id": "R3", "source": "B", "start": 23.2, "end": 24.0, "text": "corte", "picture": {"source": "A", "start": 60.25}},
    {"id": "R4", "source": "B", "start": 24.0, "end": 24.7, "text": "parado",
     "picture": {"source": "A", "start": 61.0, "freeze": True}},
]


@needs_node
@pytest.mark.parametrize("first", ["ramp", "plain", "freeze"])
def test_src_time_matches_the_plates_frame_by_frame(tmp_path, first):
    takes = [dict(t) for t in TAKES]
    if first == "plain":            # the lead of a real-speed first plate is sought earlier
        takes[0] = {"id": "H", "source": "A", "start": 3.0, "end": 4.4, "text": "abre"}
    elif first == "freeze":         # the lead shows the frozen frame too
        takes[0] = {**takes[0], "picture": {"source": "B", "start": 1.0, "freeze": True}}
    ed = _edit(tmp_path, takes)
    got, want = _src_times(tmp_path, _timing(ed)), _expected(ed)
    assert len(got) == len(want) == ed.total_frames
    lead = int(round(ed.lead * FPS))
    assert got[:ed.intro_frames - lead] == [None] * (ed.intro_frames - lead)      # intro black
    assert got[-ed.end_frames:] == [None] * ed.end_frames                         # end card
    for f, (g, w) in enumerate(zip(got, want)):
        if w is None:
            assert g is None, f
            continue
        assert (g["take"], g["source"], g["frame"]) == (w["take"], w["source"], w["frame"]), f
        assert g["time"] == pytest.approx(w["time"], abs=1e-9), f


@needs_node
def test_src_time_of_the_constant_speed_is_linear_and_lands_on_end(tmp_path):
    ed = _edit(tmp_path, TAKES)
    got = _src_times(tmp_path, _timing(ed))
    a1 = [g for g in got if g and g["take"] == "A1"]
    steps = {round((b["time"] - a["time"]) * FPS, 9) for a, b in zip(a1, a1[1:])}
    assert steps == {8.0}
    assert a1[-1]["time"] + 8 / FPS == pytest.approx(30.0)        # the next frame would be picture.end
    # the straight line of the hand-made SEG table drifts from the curved 12x -> 1x ramp
    a2 = [g for g in got if g and g["take"] == "A2"]
    k = ed.take("A2")
    linear = [31.0 + 9.0 * j / k.frames for j in range(k.frames)]
    assert max(abs(g["time"] - x) for g, x in zip(a2, linear)) > 1.0


@needs_node
def test_old_timing_without_the_picture_keys_gives_null(tmp_path):
    ed = _edit(tmp_path, TAKES)
    t = _timing(ed)
    del t["lead"]
    for k in t["takes"]:
        del k["picture"]
    assert set(map(json.dumps, _src_times(tmp_path, t))) == {"null"}


def test_picture_timing_keys(tmp_path):
    ed = _edit(tmp_path, TAKES)
    t = _timing(ed)
    assert t["lead"] == pytest.approx(7 / 30)
    pics = {k["id"]: k["picture"] for k in t["takes"]}
    assert pics["R1"] == {"source": "A", "start": 4.4}                         # its own image
    assert pics["A1"] == {"source": "A", "start": 10.0, "end": 30.0, "speed": {"from": 8.0, "to": 8.0}}
    assert pics["H"]["speed"] == {"from": 2.0, "to": 1.0}
    assert pics["R4"] == {"source": "A", "start": 61.0, "freeze": True}


def test_overlay_stage_refreshes_only_the_picture_curve(tmp_path):
    ed = _edit(tmp_path, TAKES)
    work = tmp_path / "work"
    ov = work / "overlay"
    ov.mkdir(parents=True)
    path = ov / "timing.js"
    timing = _timing(ed)
    module_home.write_js(path, "TIMING", timing)
    before = path.read_bytes()
    ad_timing.refresh_picture_timing(ed, path)
    assert path.read_bytes() == before                                         # unchanged: same bytes
    # picture.speed changed after the words stage (no word moves): --stages overlay hands the new curve
    doc = json.loads((tmp_path / "edit.json").read_text(encoding="utf-8"))
    doc["takes"][2]["picture"].update({"end": 10.0 + 6 * 2.5, "speed": 6})
    (tmp_path / "edit.json").write_text(json.dumps(doc), encoding="utf-8")
    ad_timing.refresh_picture_timing(adlib.load_edit(tmp_path / "edit.json"), path)
    new = json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))
    assert new["takes"][2]["picture"]["speed"] == {"from": 6.0, "to": 6.0}
    assert {k: v for k, v in new.items() if k != "takes"} == {k: v for k, v in timing.items() if k != "takes"}
    # a timing.js written before 2026-12-09 (no lead) is left alone
    module_home.write_js(path, "TIMING", {"fps": 30, "takes": [{"id": k.id} for k in ed.takes]})
    old = path.read_bytes()
    ad_timing.refresh_picture_timing(ed, path)
    assert path.read_bytes() == old
