"""Real render with Blender 5.2.6 on the desktop's RX 9060 XT: CLIPFORGE_SCENE3D_E2E=1.

Renders the F1 scene (fixtures/e2e/sala-servidor.json: the server-room kit with the 6 real CC0
assets, a closed rack with units and cords modelled by code (procedural props), one ceiling tube
flickering on word 3 of R1) through `scene3d.render`, with private queue folders and a private
cache (conftest):

- N1 (Workbench) twice: the same pixel hash (exact profile);
- N3 (EEVEE) twice: within registry.FRAME_TOLERANCE;
- N4 (Cycles HIP, OIDN on the GPU) one 1080x1920 frame, only the RX enabled; rendered twice and
  compared with registry.FRAME_TOLERANCE (see test_n4_tolerance_determinism);
- N2 (Workbench range): one MP4 for the take, through ffprobe;
- the builder's measured triangles and textures stay within the validator's room budget, every
  procedural prop within its registry bound, and every imported model has its catalog size.

Times and hashes are printed (pytest -s) for the F1 report.
"""
import json
import os
from pathlib import Path

import pytest

from scene3d.library.catalog import load_library
from scene3d.render import encode, images, pipeline
from scene3d.render.__main__ import compare_manifests
from scene3d.validate import registry as R
from scene3d.validate.document import validate_file

from .conftest import FIXTURES

pytestmark = pytest.mark.skipif(os.environ.get("CLIPFORGE_SCENE3D_E2E") != "1",
                                reason="render real com o Blender: CLIPFORGE_SCENE3D_E2E=1, no desktop")

SCENE = FIXTURES / "e2e" / "sala-servidor.json"
WORDS = FIXTURES / "edit" / "words.json"


def _render(tmp_path, name, profile, **kw):
    req = pipeline.Request(document=SCENE, profile=profile, out_dir=tmp_path / name, words=WORDS, cache=False,
                           log=lambda m: print("   ", m), **kw)
    m = pipeline.render(req)
    print(f"{name}: {m['seconds']:.1f} s")
    for f in m.get("frames", []) if isinstance(m.get("frames"), list) else []:
        print(f"   quadro {f['frame']}: pixels {f['pixelSha256']} arquivo {f['sha256']}")
    return m


def _check_session(m):
    lib = load_library()
    res = validate_file(SCENE, library=lib)
    room = res.resolved.rooms[0]
    facts = m["session"]["rooms"][0] if "session" in m else m["sessions"][0]["rooms"][0]
    print(f"   triângulos {facts['triangles']} (estimativa do validador {room.budget['triangles']}), "
          f"equivalentes 2k {facts['texture2k']} (catálogo {room.budget['texture2k']})")
    assert facts["triangles"] <= room.budget["triangles"]
    assert facts["texture2k"] <= room.budget["texture2k"] + 1e-6
    procedural = facts.get("procedural", [])
    assert procedural, "a cena do E2E tem equipamentos por código"
    for p in procedural:
        print(f"   {p['id']} ({p['procedural']}): {p['triangles']} triângulos no Blender, orçamento {p['trianglesBudget']}")
        assert 0 < p["triangles"] <= R.PROCEDURAL_PROPS[p["procedural"]]["triangles"], p
    for aid, size in facts["importedSizes"].items():
        want = lib.get(aid).size
        assert all(abs(a - b) <= max(0.02 * b, 0.005) for a, b in zip(size, want)), aid
    return facts


def test_n1_exact_determinism(tmp_path):
    a = _render(tmp_path, "n1-a", "N1", frames=[0, 40])
    b = _render(tmp_path, "n1-b", "N1", frames=[0, 40])
    _check_session(a)
    for fa, fb in zip(a["frames"], b["frames"]):
        assert fa["pixelSha256"] == fb["pixelSha256"], fa["frame"]
    ma, mb = (tmp_path / n / "sala-servidor-N1.json" for n in ("n1-a", "n1-b"))
    assert compare_manifests(ma, mb)["ok"]


def test_n3_tolerance_determinism(tmp_path):
    a = _render(tmp_path, "n3-a", "N3", frames=[0, 40])
    b = _render(tmp_path, "n3-b", "N3", frames=[0, 40])
    _check_session(a)
    res = compare_manifests(tmp_path / "n3-a" / "sala-servidor-N3.json", tmp_path / "n3-b" / "sala-servidor-N3.json")
    for row in res["frames"]:
        print(f"   N3 quadro {row['frame']}: máx {row['maxLevel']} níveis, {row['pixelShare']:.4%} dos pixels, "
              f"PSNR {row['psnrDb']:.1f} dB")
    assert res["mode"] == "tolerance" and res["ok"], res


def test_n4_cycles_proof_frame(tmp_path):
    m = _render(tmp_path, "n4", "N4", frames=[40])
    facts = _check_session(m)
    engine = facts["engine"]
    assert engine["engine"] == "CYCLES" and engine["samples"] == 64 and engine["denoiseGpu"] and engine["hiprt"]
    used = [d for d in engine["devices"] if d["use"]]
    assert len(used) == 1 and "RX 9060 XT" in used[0]["name"], engine["devices"]
    assert m["session"]["gpu"].get("backend") == "VULKAN"
    path = Path(m["frames"][0]["file"])
    assert images.decode_rgb(path)[:2] == (1080, 1920)
    print(f"   N4 1080x1920 arquivo {path}")


# Measured on 16/12/2026 in this scene: two Cycles renders of the same input differ by 1 level on
# 6.34-6.37% of the pixels (PSNR 64.7 dB); the user raised FRAME_TOLERANCE's share to 8% for it.
def test_n4_tolerance_determinism(tmp_path):
    _render(tmp_path, "n4-a", "N4", frames=[40])
    _render(tmp_path, "n4-b", "N4", frames=[40])
    res = compare_manifests(tmp_path / "n4-a" / "sala-servidor-N4.json", tmp_path / "n4-b" / "sala-servidor-N4.json")
    row = res["frames"][0]
    print(f"   N4 quadro 40: máx {row['maxLevel']} níveis, {row['pixelShare']:.4%} dos pixels, PSNR {row['psnrDb']:.1f} dB")
    assert row["maxLevel"] <= R.FRAME_TOLERANCE["maxLevel"] and row["psnrDb"] >= R.FRAME_TOLERANCE["minPsnrDb"]
    assert res["ok"], res


def test_n2_animatic_mp4(tmp_path):
    # silent: the fixture edit's camera files do not exist (F3's E2E has the N2 with the takes' sound)
    m = _render(tmp_path, "n2", "N2", audio=False)
    info = encode.probe(Path(m["mp4"]))
    assert encode.probe_mismatches(info, 540, 960, 96) == []
    assert len(m["chunks"]) == 1 and len(m["chunks"][0]["frames"]) == 96
    print(f"   N2 MP4 {m['mp4']} sha256 {m['sha256']} encoder {m['encoder']}")
    # the same range again (no cache): the Workbench frames repeat bit for bit
    m2 = _render(tmp_path, "n2-b", "N2", audio=False)
    assert [f["pixelSha256"] for f in m2["chunks"][0]["frames"]] == [f["pixelSha256"] for f in m["chunks"][0]["frames"]]
    print(json.dumps({"encoder": m["encoder"], "mp4Sha256": [m["sha256"], m2["sha256"]]}))
    assert R.PROFILES["N2"]["determinism"] == "exact"
