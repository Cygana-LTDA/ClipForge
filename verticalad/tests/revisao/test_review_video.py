"""review.py reviews the last delivery the build wrote (the compose receipt stems/stems.json),
not edit.json `output`: Shiva Switch parte 2 (09/12) built `--output 002 ...` and the summary
header still said «QC 001 - ...»."""
import json
from pathlib import Path
from types import SimpleNamespace

import qc
import review


def _edit(output: str):
    return SimpleNamespace(data={"output": output})


def _stems(work: Path, output: Path, **extra):
    (work / "stems").mkdir(parents=True, exist_ok=True)
    doc = {"schema": "clipforge.vertical-ad-stems", "version": 1, "video": "stems/video.mp4",
           "voice": "voice.wav", "sfx": "sfx.wav", "fps": 30, "frames": 30, "total": 1.0,
           "mix": {}, "output": str(output), **extra}
    (work / "stems" / "stems.json").write_text(json.dumps(doc), encoding="utf-8")


def test_the_compose_receipt_wins_over_the_edit_output(tmp_path):
    work = tmp_path / "work"
    first, second = tmp_path / "001 - Video.mp4", tmp_path / "002 - Video.mp4"
    first.write_bytes(b"x")
    second.write_bytes(b"x")
    _stems(work, second)
    video, origin = review.delivered_video(_edit(str(first)), work)
    assert video == second.resolve() and origin == "stems/stems.json"
    # the summary header names the reviewed file
    assert qc.format_summary({"video": str(video)}).startswith("QC 002 - Video.mp4:")


def test_falls_back_to_the_edit_output_without_a_usable_receipt(tmp_path):
    work = tmp_path / "work"
    first = tmp_path / "001 - Video.mp4"
    first.write_bytes(b"x")
    ed = _edit(str(first))
    # no receipt (workspace built before stems existed)
    assert review.delivered_video(ed, work) == (first.resolve(), "edit.json output")
    # a receipt whose delivery was moved or deleted
    _stems(work, tmp_path / "gone.mp4")
    assert review.delivered_video(ed, work)[1] == "edit.json output"
    # not a stems manifest, or a corrupt one
    _stems(work, first, schema="other")
    assert review.delivered_video(ed, work)[1] == "edit.json output"
    (work / "stems" / "stems.json").write_text("{", encoding="utf-8")
    assert review.delivered_video(ed, work)[1] == "edit.json output"


def test_run_review_reports_where_the_video_came_from(tmp_path, monkeypatch):
    """The receipt's file is the one probed and named in review.json (--video still wins)."""
    work = tmp_path / "work"
    first, second = tmp_path / "001.mp4", tmp_path / "002.mp4"
    first.write_bytes(b"x")
    second.write_bytes(b"x")
    _stems(work, second)
    seen = []

    class Stop(Exception):
        pass

    def fake_probe(path):
        seen.append(path)
        raise Stop

    monkeypatch.setattr(review.media_tools, "ffprobe_json", fake_probe)
    monkeypatch.setattr(review, "load_timing", lambda ed, w: {})
    ed = SimpleNamespace(data={"output": str(first)}, hook=None)
    monkeypatch.setattr(review.zones, "destinations_of", lambda e: ["reels"])
    args = SimpleNamespace(destinations=None, video=None)
    rv = work / "review"
    rv.mkdir(parents=True)
    try:
        review.run_review(ed, work, rv, args)
    except Stop:
        pass
    assert seen == [str(second.resolve())]
    args.video = str(first)
    try:
        review.run_review(ed, work, rv, args)
    except Stop:
        pass
    assert seen[-1] == str(first.resolve())
