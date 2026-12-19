"""Registry invariants and image headers (the real Blender render is in test_e2e_render.py)."""
import struct
import zlib

import pytest

from scene3d.library.imagesize import image_info, texture_2k
from scene3d.validate import registry as R

from .conftest import ROOT


def test_brands_match_the_vertical_ad():
    brands = ROOT / "skills" / "clipforge-vertical-ad" / "brands"
    if not brands.is_dir():
        pytest.skip("pasta de marcas do anúncio vertical ausente")
    assert set(R.BRANDS) == {p.name for p in brands.iterdir() if p.is_dir()}


def test_profiles_ladder():
    assert list(R.PROFILES) == [f"N{i}" for i in range(8)]
    assert R.PROFILES["N0"]["engine"] is None
    for pid, spec in R.PROFILES.items():
        if spec["engine"] is None:
            continue
        assert spec["engine"] in ("workbench", "eevee", "cycles")
        assert spec["select"] in ("frames", "range")
        assert isinstance(spec["threads"], int) and spec["threads"] > 0
    # delivery and the proof frames share the delivery engine and resolution (docs/index.html#cenario-3d-escada: N4 in
    # the engine and samples of the delivery)
    for k in ("engine", "samples", "width", "height"):
        assert R.PROFILES["N4"][k] == R.PROFILES["N5"][k] == R.PROFILES["N7"][k]
    assert R.PROFILES["N5"]["maxFrames"] == 60
    assert all(R.canonical_profile(a) in R.PROFILES for a in R.PROFILE_ALIASES)
    assert R.canonical_profile("draft") == "N6" and R.canonical_profile("delivery") == "N7"


def test_pinned_versions_and_f0_numbers():
    assert R.BLENDER_VERSION == "5.2.6"
    # F0 (benchmarks.md): 64 Cycles samples with OIDN on the GPU for N4, N5 and N7; EEVEE 64 TAA;
    # Workbench anti-aliasing 8; 6 threads = 12 logical threads over the desktop's 2 CPU slots.
    assert {pid: R.PROFILES[pid]["samples"] for pid in ("N1", "N3", "N4", "N5", "N7")} == \
        {"N1": 8, "N3": 64, "N4": 64, "N5": 64, "N7": 64}
    assert {spec["threads"] for spec in R.PROFILES.values() if spec["engine"]} == {6}
    # F0 proposals decided by the user on 16/12/2026: one constant each
    assert R.ROOM_BUDGET == {"texture2k": {"warning": 48, "error": 64},
                             "triangles": {"warning": 3_000_000, "error": 4_000_000}}
    assert R.FRAME_TOLERANCE == {"maxLevel": 2, "maxPixelShare": 0.08, "minPsnrDb": 60.0}


def test_engines_queue_and_determinism_per_profile():
    for pid, spec in R.PROFILES.items():
        if spec["engine"] is None:
            continue
        assert spec["queue"] in ("short", "long")
        assert spec["determinism"] == ("exact" if spec["engine"] == "workbench" else "tolerance"), pid
        assert ("encode" in spec) == (spec["select"] == "range"), pid
    assert {pid for pid, s in R.PROFILES.items() if s["engine"] == "workbench"} == {"N1", "N2"}
    assert {pid for pid, s in R.PROFILES.items() if s["engine"] == "eevee"} == {"N3", "N6"}
    assert {pid for pid, s in R.PROFILES.items() if s["engine"] == "cycles"} == {"N4", "N5", "N7"}
    # previews are short jobs; the full draft and the delivery go one turn per take
    assert [pid for pid, s in R.PROFILES.items() if s.get("queue") == "long"] == ["N6", "N7"]


def test_vram_forecast_matches_f0():
    # benchmarks.md, section 10: the test room (38 equivalents, 0.13 M triangles) forecasts
    # 3,253 MiB in Cycles against 3,189 measured.
    assert abs(R.vram_forecast_mib("cycles", 38, 130_000) - 3253) <= 1


def test_rigs_and_actions():
    assert R.RIGS["static"]["available"] and R.RIGS["dolly-lateral"]["available"]      # F3
    assert set(R.CAST_MODES) == {"layer", "card"}
    assert not R.EVENT_ACTIONS["blackout"]["target"]


def _png(w, h, depth):
    ihdr = struct.pack(">IIBBBBB", w, h, depth, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr))


def _jpeg(w, h):
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 17, 8, h, w, 3) + b"\x01\x11\x00\x02\x11\x01\x03\x11\x01"
    return b"\xff\xd8" + app0 + sof


def _exr(w, h, ptype):
    def attr(name, typ, value):
        return name.encode() + b"\0" + typ.encode() + b"\0" + struct.pack("<i", len(value)) + value
    chl = b"".join(c.encode() + b"\0" + struct.pack("<iB3xii", ptype, 0, 1, 1) for c in "BGR") + b"\0"
    return (b"\x76\x2f\x31\x01" + struct.pack("<i", 2) + attr("channels", "chlist", chl)
            + attr("dataWindow", "box2i", struct.pack("<iiii", 0, 0, w - 1, h - 1)) + b"\0")


@pytest.mark.parametrize("name, data, want", [
    ("a.png", _png(2048, 1024, 8), (2048, 1024, 4)),
    ("b.png", _png(2048, 2048, 16), (2048, 2048, 8)),
    ("c.jpg", _jpeg(2048, 2048), (2048, 2048, 4)),
    ("d.exr", _exr(2048, 1024, 1), (2048, 1024, 8)),
    ("e.exr", _exr(2048, 1024, 2), (2048, 1024, 16)),
])
def test_image_headers(tmp_path, name, data, want):
    p = tmp_path / name
    p.write_bytes(data)
    assert image_info(p) == want
    assert texture_2k(p) == want[0] * want[1] / 2048**2 * (4 if want[2] >= 8 else 1)
