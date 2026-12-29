"""What makes a finished cut-out be found again: the version, the key, the folder of the cache and the place of the network. A cut-out takes
minutes, and an approved video keeps the one it has (docs/index.html#cenario-3d-pessoa). How the network runs, with a fake one, is in
verticalad/tests/recorte/test_matte.py."""
import json
from pathlib import Path

import pytest

from media import matte, media_cache

# Made with the code of before the move to media/, in 12/2026. A change here means that no finished cut-out is found by its request.
KEYS = [({}, "e8542d8dcc2fe414ae562d9fc65e6bb4b0a7623c8e21b4f7ca3b46e9835983ae"),
        ({"tonemap": True, "cuts": [2.0], "convert": "negate"}, "f40b215f116f19d3faf0dc637f8eefc670a4e8193a925b3b871531e5126edc79")]


@pytest.fixture
def request_of(monkeypatch):
    """A request for the same recording, network and FFmpeg on any machine."""
    monkeypatch.setattr(matte, "find_model", lambda model=None: Path("rede.onnx"))
    monkeypatch.setattr(matte, "known_model", lambda path: "sha256:rede")
    monkeypatch.setattr(matte, "tool_stamp", lambda name: "ffmpeg de teste")
    monkeypatch.setattr(media_cache, "source_id", lambda src: "sha256:gravacao")
    return lambda **asked: matte.matte_key("a.mov", 1.5, 90, **asked)[:2]


def finished(cid: str, key: str) -> dict:
    folder = Path(media_cache.root()) / "mattes" / cid.split(":")[1]
    folder.mkdir(parents=True, exist_ok=True)
    for end in ("fgr.mp4", "pha.mp4"):
        (folder / f"{key}.{end}").write_bytes(b"pronto")
    (folder / f"{key}.json").write_text(json.dumps({"frames": 90}), encoding="utf-8")
    return {"fgr": folder / f"{key}.fgr.mp4", "pha": folder / f"{key}.pha.mp4"}


@pytest.mark.parametrize("asked, key", KEYS)
def test_a_finished_cut_out_is_found_by_the_key_it_always_had(request_of, asked, key):
    assert request_of(**asked) == ("sha256:gravacao", key)
    made = finished("sha256:gravacao", key)
    hit = matte.cached_matte(*request_of(**asked))
    assert hit["cached"] and (hit["fgr"], hit["pha"]) == (made["fgr"], made["pha"])


def test_the_network_stays_where_the_machines_already_have_it():
    assert matte.MODEL_DIR == Path.home() / ".cache" / "clipforge" / "rvm"
    assert matte.LEGACY_MODEL_SUBDIR == Path("artifacts/vertical-ad/_models/rvm") and matte.model_dirs()[0] == matte.MODEL_DIR
    assert (matte.MODEL_ENV, matte.MODEL_NAME) == ("CLIPFORGE_RVM_MODEL", "rvm_mobilenetv3_fp32.onnx")
    assert matte.MODELS["mobilenetv3"] == (matte.MODEL_NAME, matte.MODEL_SHA256)
