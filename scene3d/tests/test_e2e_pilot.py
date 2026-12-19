"""E2E of the F2 pilot (CLIPFORGE_SCENE3D_E2E=1, with the real Blender, the real catalog and FFmpeg):
the versioned pilot with the synthetic person and voice, N1 -> N3 -> N4 boards, the N6 draft with
the guides video, and the ad built over the N6 room. Output in %USERPROFILE%\\.cache\\clipforge\\
scene3d-f2\\e2e (outside Git), kept for the visual gate (docs/index.html#cenario-3d-escada): the agent opens the boards.

The queue and the cache are the machine's real ones here (conftest gives private ones to the other
tests): a real render must wait for, and be waited by, the other heavy work of the machine."""
import json
import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("CLIPFORGE_SCENE3D_E2E") != "1",
                                reason="E2E do piloto: defina CLIPFORGE_SCENE3D_E2E=1")


@pytest.fixture()
def real_machine(monkeypatch):
    for name in ("CLIPFORGE_SCENE3D_CACHE", "CLIPFORGE_RENDER_LOCK_DIR", "CLIPFORGE_SCHEDULER_DIR",
                 "CLIPFORGE_SCHEDULER_USAGE", "CLIPFORGE_HEAVY_MEASURE_LOCK"):
        monkeypatch.delenv(name, raising=False)


def test_pilot_ladder(real_machine, monkeypatch):
    from scene3d.person import pilot
    out = Path(os.environ["USERPROFILE"]) / ".cache" / "clipforge" / "scene3d-f2" / "e2e"
    info = pilot.prepare(out)
    monkeypatch.setenv("CLIPFORGE_VA_CACHE_DIR", info["vaCache"])
    res = pilot.ladder(info, out, ["N1", "N3", "N4"])
    assert set(res["times"]) == {"N1", "N3", "N4", "N6", "anuncio"}
    for lv in ("N1", "N3", "N4", "N6"):
        rep = json.loads((out / "pranchas" / f"boards-{lv}.json").read_text(encoding="utf-8"))
        assert Path(rep["boards"]["R1"]).is_file() and Path(rep["piece"]).is_file()
        take = rep["takes"]["rack"]
        assert take["person"] is not None                  # the person entered (layer + shadow)
        assert take["captionFace"]["runs"] == []           # the caption never over head and neck
        assert take["matteEdge"]["flags"] == []
        if lv != "N1":
            assert rep["beforeAfter"]                      # second round on: before and after
    n6 = json.loads((out / "pranchas" / "boards-N6.json").read_text(encoding="utf-8"))
    assert Path(n6["video"]).is_file() and n6["motion"]["flash"]["ok"]
    assert (out / "anuncio" / "piloto.mp4").is_file()
