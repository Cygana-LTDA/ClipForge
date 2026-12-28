"""Background behind the caption (capcontrast.py, frente B item 7 of the Cygana react 07/12): each
caption group is measured on base.mp4 inside its rects.json box and listed when the background is
light or busy, with a suggestion (outline, another y, the box behind each word). Warnings only."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

import adlib
import capcontrast as cc
import qc
import review

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not on PATH")
FPS = 30


def _cap(text, y=1180, x0=300, x1=780, h=70):
    return ["cap", "caption", x0, y - h // 2, x1, y + h // 2, text, "h-" + text]


def _rects(schedule, n):
    return {"fps": FPS, "frames": n, "rects": {str(f): schedule(f) for f in range(n)}}


def _edit(tmp_path, takes=None, style=None):
    doc = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "pixel", "overlay": {"timeline": "t.js"},
           "sources": {"A": {"file": "raw/a.mov"}}, "fps": FPS, "intro": {"seconds": 1.0}, "endCard": {"seconds": 1.0},
           "takes": takes or [{"id": "R1", "source": "A", "start": 0, "end": 1, "text": "um dois"},
                              {"id": "R2", "source": "A", "start": 2, "end": 3, "text": "três quatro"}],
           "output": "x.mp4"}
    if style:
        doc["captions"] = {"style": style}
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    return adlib.load_edit(p)


# ------------------------------------------------------------------ pure

def test_caption_groups_follow_the_text_and_drop_short_flashes():
    def sched(f):
        if f < 10:
            return []
        if f < 40:
            return [_cap("um dois")]
        if f < 43:
            return [_cap("flash")]               # 3 frames: not measured
        return [_cap("três")] if f < 70 else []
    g = cc.caption_groups(_rects(sched, 80))
    assert [(x["text"], x["frames"][0], x["frames"][-1]) for x in g] == [("um dois", 10, 39), ("três", 43, 69)]
    assert g[0]["boxes"][10] == [300, 1145, 780, 1215]


def test_over_ui_skips_captions_on_cards():
    box = [300, 1145, 780, 1215]
    assert cc.over_ui([["panel", "ui", 100, 1000, 900, 1300, "", ""]], box)
    assert not cc.over_ui([["panel", "ui", 100, 200, 900, 600, "", ""]], box)
    assert not cc.over_ui([_cap("x")], box)


def _img(fill):
    a = np.full((640, 360, 3), fill, np.uint8)
    return a


def test_region_stats_light_busy_and_clean():
    box = [300, 1145, 780, 1215]
    dark = cc.region_stats(_img(30), box)
    assert cc.issue(dark) is None and dark["contrast"] > 15
    white = cc.region_stats(_img(235), box)
    assert cc.issue(white) == "claro" and white["contrast"] < cc.CONTRAST_MIN
    stripes = _img(20)
    stripes[:, ::2] = 200                       # text-like texture: high deviation and gradient
    assert cc.issue(cc.region_stats(stripes, box)) == "carregado"
    strokes = _img(15)
    strokes[385:388, 110:200] = 250             # thin white text of a dark site behind the line
    st = cc.region_stats(strokes, box)
    assert st["p50"] < 30 and st["p98"] >= cc.STROKE_P98 and cc.issue(st) == "carregado"


def test_contrast_of_white_text():
    assert cc.contrast_white(0) == 21.0 and cc.contrast_white(255) == 1.0


# ------------------------------------------------------------------ check (fake decode)

def _two_takes(tmp_path, style=None):
    ed = _edit(tmp_path, style=style)
    (tmp_path / "base.mp4").write_bytes(b"")     # decode is replaced: only its existence counts
    r1, r2 = ed.takes
    a1, a2 = int(r1.out * FPS), int(r2.out * FPS)

    def sched(f):
        if a1 + 3 <= f < a1 + 27:
            return [_cap("um dois")]
        if a2 + 3 <= f < a2 + 27:
            return [_cap("três quatro")]
        return []
    return ed, _rects(sched, int(ed.total * FPS)), a1, a2


def test_check_lists_the_light_group_and_suggests_the_outline(tmp_path):
    ed, rects, a1, a2 = _two_takes(tmp_path)
    seen = []

    def decode(video, groups, fps):
        seen.extend(groups)
        return {f: (_img(240) if f < a2 else _img(25)) for g in groups for f in g}
    r = cc.check(ed, tmp_path, rects, ["reels"], decode=decode)
    assert r["checked"] and [g["issue"] for g in r["groups"]] == ["claro", None]
    assert len(seen) == 2 and all(len(g) == cc.SAMPLES for g in seen)        # one group of samples per take
    assert len(r["lines"]) == 1 and r["lines"][0].startswith("legenda sobre fundo claro no trecho R1: 1 de 1 grupo(s)")
    assert "\"outline\"" in r["lines"][0]


def test_with_outline_the_suggestion_is_a_cleaner_row(tmp_path):
    ed, rects, a1, a2 = _two_takes(tmp_path, style={"outline": {"width": 1.5}, "shadow": "strong"})

    def decode(video, groups, fps):
        out = {}
        for g in groups:
            for f in g:
                im = _img(240)
                im[150:190] = 30                 # a dark band at output y 450-570
                out[f] = im
        return out
    r = cc.check(ed, tmp_path, rects, ["reels"], decode=decode)
    row = r["groups"][0]
    assert row["issue"] == "claro" and "\"y\": " in row["suggest"]
    y = int(row["suggest"].split("\"y\": ")[1].split()[0])
    assert 470 <= y <= 550                     # the whole caption box (+PAD) inside the dark band


def test_check_without_rects_or_base(tmp_path):
    ed = _edit(tmp_path)
    assert cc.check(ed, tmp_path, None, ["reels"])["reason"] == "sem rects.json"
    assert cc.check(ed, tmp_path, {"fps": 30, "rects": {}}, ["reels"])["reason"] == "sem base.mp4"


# ------------------------------------------------------------------ real media

@needs_ffmpeg
def test_check_on_a_real_base_and_the_review_wiring(tmp_path):
    ed, rects, a1, a2 = _two_takes(tmp_path)
    # intro grey, R1 white, R2 black, end card grey (1 s each)
    subprocess.run(["ffmpeg", "-v", "error", "-y",
                    "-f", "lavfi", "-i", "color=c=0x808080:s=1080x1920:r=30:d=1",
                    "-f", "lavfi", "-i", "color=c=0xF0F0F0:s=1080x1920:r=30:d=1",
                    "-f", "lavfi", "-i", "color=c=0x101010:s=1080x1920:r=30:d=1",
                    "-f", "lavfi", "-i", "color=c=0x808080:s=1080x1920:r=30:d=1",
                    "-filter_complex", "[0][1][2][3]concat=n=4:v=1", "-pix_fmt", "yuv420p", str(tmp_path / "base.mp4")], check=True)
    report = {"warnings": []}
    review.check_caption_contrast(ed, tmp_path, rects, ["reels"], report)
    c = report["captionContrast"]
    assert c["checked"] and [g["take"] for g in c["groups"] if g["issue"]] == ["R1"]
    assert len(report["warnings"]) == 1 and "R1" in report["warnings"][0]
    assert "lines" not in c
    summary = qc.format_summary({"video": "x.mp4", **report})
    assert "legenda × fundo: 1 de 2 grupo(s) sobre fundo claro ou carregado" in summary
