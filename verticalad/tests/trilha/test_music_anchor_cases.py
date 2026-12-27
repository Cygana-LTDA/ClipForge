"""The anchor that receives the drop, on the cases shared with the app (VerticalAdDropAnchorTests.cs).

The app validates the anchor before queueing the job and music.py applies one: if they chose differently, the app would
approve a place and the drop would land in another. Runs through resolve_track, so the catalog and the note are real files."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import music
import track_catalog

FIXTURE = json.loads((Path(__file__).parents[1] / "fixtures" / "music-anchor" / "cases.json").read_text(encoding="utf-8"))
SOURCES = {"--drop-on": "request", "music.dropOn do edit": "edit", "âncora da faixa": "track", "último trecho": "last-take"}


@pytest.mark.parametrize("case", FIXTURE["cases"], ids=lambda case: case["name"])
def test_music_py_chooses_the_shared_anchor(case, tmp_path):
    (tmp_path / "faixa.mp3").write_bytes(b"x")
    (tmp_path / "faixa - licença.txt").write_text(case["note"] or "Licença de teste\n", encoding="utf-8")
    entry = {"id": "faixa", "file": "faixa.mp3", "licenseNote": "faixa - licença.txt", "bpm": 120.0, "dropAt": 9.0}
    if case["catalog"] is not None:
        entry["dropOn"] = case["catalog"]
    (tmp_path / track_catalog.CATALOG_NAME).write_text(
        json.dumps({"schema": "clipforge.track-catalog", "version": 1, "tracks": [entry]}), encoding="utf-8")
    edit = SimpleNamespace(data={"music": {} if case["edit"] is None else {"dropOn": case["edit"]}},
                           takes=[SimpleNamespace(id=take) for take in FIXTURE["takes"]])
    anchor, source = music.drop_anchor(edit, case["requested"], music.resolve_track("faixa", tmp_path, None))
    assert (anchor, SOURCES[source]) == (case["anchor"], case["source"])
