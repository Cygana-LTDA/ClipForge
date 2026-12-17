"""Real render of the F3 (camera and several rooms) with Blender 5.2.6 on the desktop's RX 9060 XT:
CLIPFORGE_SCENE3D_E2E=1. Scene: fixtures/e2e/deslize-tres-salas.json (three rooms with the real CC0
catalog, smooth lateral dolly, a pillar on each cut, a flicker on word 3 of R1, the ceiling light
off on word 2 of R2 and on again on word 5).

- N2 with the takes' sound (a copy of the fixture edit whose camera file is an FFmpeg tone);
- N6 in pieces per take, then re-renders after changing a room: only it and the rooms it shifts;
- the pillar measured in the rendered frames (EEVEE N6 MP4 and Cycles N5 at 1080x1920) against
  the N0 projection: the frames the lint calls covered are pillar from edge to edge, and the last
  frame before the cut and the first after it are the same picture;
- the light events land on the frames of their words (N3).

CLIPFORGE_SCENE3D_F3_OUT=<folder> keeps the outputs (the F3 examples went to
%USERPROFILE%\\.cache\\clipforge\\scene3d-f3); otherwise pytest's temporary folder. Times, sessions
and measurements are printed (pytest -s).
"""
import copy
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from scene3d.lint import dolly
from scene3d.library.catalog import load_library
from scene3d.render import encode, pipeline
from scene3d.validate import registry as R
from scene3d.validate.document import validate_document
from scene3d.validate.edit import load_edit, load_words

from .conftest import FIXTURES, load_json

pytestmark = pytest.mark.skipif(os.environ.get("CLIPFORGE_SCENE3D_E2E") != "1",
                                reason="render real com o Blender: CLIPFORGE_SCENE3D_E2E=1, no desktop")

SCENE = FIXTURES / "e2e" / "deslize-tres-salas.json"
EDIT = FIXTURES / "edit" / "edit.json"
WORDS = FIXTURES / "edit" / "words.json"


def _out(tmp_path, name) -> Path:
    base = os.environ.get("CLIPFORGE_SCENE3D_F3_OUT")
    out = (Path(base) if base else tmp_path) / name
    out.mkdir(parents=True, exist_ok=True)
    return out


def _write_doc(folder: Path, change=None) -> Path:
    doc = load_json(SCENE)
    # timing.edit is relative to the document (validator rule); Request.edit replaces it anyway
    doc["timing"]["edit"] = os.path.relpath(EDIT, folder).replace(os.sep, "/")
    if change:
        change(doc)
    p = folder / "deslize-tres-salas.json"
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    return p


def _render(doc, out, profile, log_name, **kw):
    kw.setdefault("edit", EDIT)
    t0 = time.monotonic()
    req = pipeline.Request(document=doc, profile=profile, out_dir=out, words=WORDS,
                           log=lambda m: print("   ", m), **kw)
    m = pipeline.render(req)
    print(f"{log_name}: {time.monotonic() - t0:.1f} s; sessões {m.get('blenderSessions')}; "
          f"refeitos {[c['take'] or c['room'] for c in m.get('chunks', []) if not c['cached']]}")
    return m


def _decode(mp4: Path, width: int, height: int, first: int, count: int):
    """RGB frames [first, first + count) of an MP4 as numpy arrays."""
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-vf",
                        f"trim=start_frame={first}:end_frame={first + count},setpts=PTS-STARTPTS",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    size = width * height * 3
    assert len(r.stdout) == size * count
    return [np.frombuffer(r.stdout[i * size:(i + 1) * size], np.uint8).reshape(height, width, 3)
            for i in range(count)]


def _scene():
    edit = load_edit(EDIT)
    res = validate_document(load_json(SCENE), edit=edit, library=load_library())
    assert res.valid, [i.line() for i in res.issues]
    return res.resolved, load_words(WORDS, edit)


def _predicted_fraction(camera, path, k, side, width, height, step=4):
    """Share of the frame whose ray hits the pillar face (the N0 projection), on a grid."""
    from scene3d.lint.dolly import _on_face, camera_of, pillar_span, pillar_z, ray_hit
    cam = camera_of(camera, path, k)
    span, z, top = pillar_span(camera, path, side), pillar_z(camera), R.DOLLY["pillarHeight"]
    hits = total = 0
    for v in range(step // 2, height, step):
        for u in range(step // 2, width, step):
            total += 1
            hits += _on_face(ray_hit(cam, u, v, width, height, z), span, top)
    return hits / total


def _predicted_columns(camera, path, k, side, width, height):
    """Columns of the middle row whose ray hits the pillar face (the N0 projection)."""
    from scene3d.lint.dolly import _on_face, camera_of, pillar_span, pillar_z, ray_hit
    cam = camera_of(camera, path, k)
    span, z, top = pillar_span(camera, path, side), pillar_z(camera), R.DOLLY["pillarHeight"]
    return sum(_on_face(ray_hit(cam, u + 0.5, height / 2, width, height, z), span, top) for u in range(width))


def _measure_cut(frames, first_scene_frame, scene, cut_frame, width, height, label):
    """Rendered pillar share per frame vs the projection, around one cut. The pillar colour is the
    median of a frame the projection calls fully covered (the pillar is pure emission: flat)."""
    import numpy as np
    camera = scene.data["camera"]
    paths = dolly.scene_paths(scene)
    rooms = scene.rooms
    rows = []
    for i, img in enumerate(frames):
        f = first_scene_frame + i
        room = next(r for r in rooms if r.start_frame <= f < r.end_frame)
        k = f - room.start_frame
        side = "right" if f < cut_frame else "left"
        pred = _predicted_fraction(camera, paths[room.id], k, side, width, height)
        cov = dolly.covered(camera, paths[room.id], k, side, width, height)
        cols = _predicted_columns(camera, paths[room.id], k, side, width, height)
        rows.append({"frame": f, "room": room.id, "k": k, "pred": pred, "covered": cov, "img": img,
                     "predCols": cols})
    ref = next(r for r in rows if r["covered"])["img"]
    colour = np.median(ref.reshape(-1, 3), axis=0)
    print(f"   {label}: cor da pilastra no render {colour.tolist()}")
    for r in rows:
        diff = np.abs(r["img"].astype(np.int16) - colour.astype(np.int16)).max(axis=2)
        r["got"] = float((diff <= 6).mean())
        # the pillar's edge: columns that are pillar on 98% of the middle band of rows (a dark
        # ceiling or shadow of the room can match the colour, never a whole column of the band)
        band = diff[int(height * 0.35):int(height * 0.65)] <= 6
        r["gotCols"] = int((band.mean(axis=0) >= 0.98).sum())
        r["edgeErr"] = r["gotCols"] - r["predCols"]
        print(f"   {label} quadro {r['frame']} ({r['room']} k={r['k']}): projeção {r['pred']:.3f}, "
              f"render {r['got']:.3f}; colunas de pilastra projeção {r['predCols']}, render {r['gotCols']} "
              f"(erro {r['edgeErr']:+d} px); coberto pela regra {r['covered']}")
    return rows


def test_n2_animatic_with_take_audio_and_word_events(tmp_path):
    out = _out(tmp_path, "n2-audio")
    work = out / "edit"
    shutil.rmtree(work, ignore_errors=True)
    (work / "brutos").mkdir(parents=True)
    edit = work / "edit.json"
    shutil.copyfile(EDIT, edit)
    # fictitious sound: an FFmpeg tone in place of the camera file (no user data)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=330:duration=14",
                    "-ac", "2", "-c:a", "pcm_s16le", str(work / "brutos" / "camera-ficticia.mov")], check=True)
    doc = _write_doc(out)
    m = _render(doc, out, "N2", "N2 com áudio", edit=edit)
    info = encode.probe(Path(m["mp4"]))
    assert encode.probe_mismatches(info, 540, 960, 261, audio=True) == []
    assert [s["take"] for s in m["audio"]["segments"]] == ["R1", None, "R2"]
    assert m["audio"]["segments"][1]["file"] is None
    assert m["blenderSessions"] == [["R1", "corredor", "R2"]]          # Workbench: one session
    print(f"   flash: {m['flash']}")
    assert m["flash"]["ok"]
    # the light event of R2 lands on its word: Workbench exposure drops on the frame of word 2
    scene, words = _scene()
    office = next(r for r in scene.rooms if r.id == "escritorio")
    from scene3d.validate.resolve import event_frames
    off, on = event_frames(scene, office, words)
    f_off = office.start_frame + off["frame"]
    f_on = office.start_frame + on["frame"]
    frames = _decode(Path(m["mp4"]), 540, 960, f_off - 2, 4)
    means = [float(f.mean()) for f in frames]
    print(f"   luz apagando na palavra 2 de R2 (quadro {f_off}): média {means}")
    assert means[1] - means[2] > 10 and abs(means[0] - means[1]) < 3
    back = _decode(Path(m["mp4"]), 540, 960, f_on - 1, 2)
    assert float(back[1].mean()) - float(back[0].mean()) > 10, f_on


def test_n6_pieces_rerender_and_pillar_measured(tmp_path):
    out = _out(tmp_path, "n6-pedacos")
    doc = _write_doc(out)
    m = _render(doc, out, "N6", "N6 inteiro")
    assert [c["room"] for c in m["chunks"]] == ["rack", "corredor", "escritorio"]
    assert not any(c["cached"] for c in m["chunks"])
    print(f"   flash: {m['flash']}")
    first = {c["room"]: c["sha256"] for c in m["chunks"]}
    # the same document again: every piece from the cache, Blender not started
    m = _render(doc, out, "N6", "N6 de novo")
    assert all(c["cached"] for c in m["chunks"]) and m["blenderSessions"] == []
    # the pillar in the EEVEE MP4 around both cuts
    scene, _ = _scene()
    for cut, label in ((96, "corte 1 N6"), (141, "corte 2 N6")):
        frames = _decode(Path(m["mp4"]), 540, 960, cut - 8, 16)
        rows = _measure_cut(frames, cut - 8, scene, cut, 540, 960, label)
        for r in rows:
            if r["covered"]:
                assert r["got"] >= 0.999, r["frame"]
            assert abs(r["edgeErr"]) <= 2, r["frame"]
        before, after = next(r for r in rows if r["frame"] == cut - 1), next(r for r in rows if r["frame"] == cut)
        import numpy as np
        seam = float(np.abs(before["img"].astype(np.int16) - after["img"].astype(np.int16)).max())
        print(f"   {label}: diferença máxima entre o último quadro antes do corte e o primeiro depois: {seam}")
        assert seam <= 8
    # change the last room: only it renders again
    doc2 = _write_doc(out, lambda d: d["rooms"][2]["size"].__setitem__(0, 4.2))
    m2 = _render(doc2, out, "N6", "N6 depois de mudar o escritório")
    assert [c["cached"] for c in m2["chunks"]] == [True, True, False]
    # change the corridor: it and the room it shifts render again, the first stays
    doc3 = _write_doc(out, lambda d: (d["rooms"][2]["size"].__setitem__(0, 4.2),
                                      d["rooms"][1]["size"].__setitem__(0, 2.8)))
    m3 = _render(doc3, out, "N6", "N6 depois de mudar o corredor")
    assert [c["cached"] for c in m3["chunks"]] == [True, False, False]
    assert m3["chunks"][0]["sha256"] == first["rack"]
    # "salvar só o take alterado": --takes R2 after a light change in the office
    doc4 = _write_doc(out, lambda d: (d["rooms"][2]["size"].__setitem__(0, 4.2),
                                      d["rooms"][1]["size"].__setitem__(0, 2.8),
                                      d["rooms"][2]["lights"][1].__setitem__("at", [0.6, 1.0, -2.7])))
    m4 = _render(doc4, out, "N6", "N6 só do take R2", takes=["R2"])
    assert [c["room"] for c in m4["chunks"]] == ["escritorio"] and not m4["chunks"][0]["cached"]
    m5 = _render(doc4, out, "N6", "N6 inteiro depois do take R2")
    assert all(c["cached"] for c in m5["chunks"])


def test_pillar_cover_cycles_full_resolution(tmp_path):
    out = _out(tmp_path, "n5-pilastra")
    doc = _write_doc(out)
    m = _render(doc, out, "N5", "N5 em volta do corte 1", range_=[86, 106])
    scene, _ = _scene()
    frames = _decode(Path(m["mp4"]), 1080, 1920, 0, 20)
    rows = _measure_cut(frames, 86, scene, 96, 1080, 1920, "corte 1 N5")
    import numpy as np
    for r in rows:
        if r["covered"]:
            assert r["got"] >= 0.999, r["frame"]
        # the projection is the same geometry as the render: the pillar's edge within a few pixels
        assert abs(r["edgeErr"]) <= 4, r["frame"]
    before, after = rows[9], rows[10]
    seam = float(np.abs(before["img"].astype(np.int16) - after["img"].astype(np.int16)).max())
    print(f"   corte 1 N5: diferença máxima entre os quadros 95 e 96: {seam}")
    assert seam <= 8
