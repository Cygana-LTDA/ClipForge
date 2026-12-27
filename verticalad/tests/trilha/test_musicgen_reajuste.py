"""musicgen.py --from-track (reajuste, 2026-12-07, Pixel «O chamado que todo T.I. recebe»): an
approved generated track regenerated with the same mood, BPM, key and seed at a new length and
drop. The new note and the catalog say where it came from (derivedFrom); the approval is inherited
only from an approved original whose tempo, refitted, moved at most 3%; a colliding id gets a
suffix; the original's files and every other catalog entry stay as they were."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import music
import track_catalog
import musicgen as mg

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "trilha" / "musicgen.py"
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                  reason="ffmpeg/ffprobe not on PATH")


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def approve(note: Path) -> None:
    """What the user does after listening: replace the pending line by who approved and when."""
    text = note.read_text(encoding="utf-8")
    note.write_text(re.sub(r"^Aprovação:.*$", "Aprovação: Leon, 07/12/2026, ouvida inteira", text, flags=re.M),
                    encoding="utf-8")


def last_json(r) -> dict:
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_note_params_read_back_what_the_generator_wrote():
    _, info = mg.render("calm-tech", duration=8.0, drop_at=3.0, seed=4, key="C#", scale="dorian")
    p = mg.note_params(mg.licence_note(info, "x", "musicgen.py ..."))
    assert p == {"mood": "calm-tech", "bpm": info["bpm"], "key": "C#", "scale": "dorian", "seed": 4,
                 "duration": pytest.approx(8.0, abs=1e-3)}
    with pytest.raises(ValueError, match="Parâmetros"):
        mg.note_params('Faixa: "x", de Alguém\nOrigem: gerada por código\n')


def test_approval_is_inherited_only_from_an_approved_original_at_almost_the_same_tempo():
    src = {"id": "musicgen-a", "bpm": 120.0, "approved": True, "duration": 11.0, "dropAt": 3.0}
    same = {"bpm": 121.5, "duration": 9.0, "dropAt": 2.0}                       # +1.25%
    assert mg.approval_text(src, same) == "herdada de musicgen-a, mesmos parâmetros, só a duração mudou"
    assert track_catalog.parse_note(f"Origem: gerada por código\nAprovação: {mg.approval_text(src, same)}\n")["approved"] is True
    moved = mg.approval_text(src, {**same, "bpm": 126.0})                       # +5%
    assert moved.startswith("pendente") and "+5.0%" in moved
    pending = mg.approval_text({**src, "approved": False}, same)
    assert pending.startswith("pendente") and "musicgen-a" in pending
    assert mg.approval_text(None, same).startswith("pendente (ouça")             # a new track: as before


@needs_ffmpeg
def test_reajuste_registers_a_new_track_with_lineage_and_inherited_approval(tmp_path):
    other = tmp_path / "outra.mp3"
    other.write_bytes(b"not audio, must stay untouched")
    (tmp_path / "catalogo.json").write_text(json.dumps({"schema": "clipforge.track-catalog", "version": 1, "tracks": [
        {"id": "outra", "file": "outra.mp3", "title": "Outra", "licenseNote": None, "bpm": 100, "dropAt": 9}]}), encoding="utf-8")
    orig = last_json(run("--mood", "tech-pulse", "--duration", 11, "--drop-at", 3, "--seed", 2,
                         "--register", "--dir", tmp_path, "--json"))
    oid = orig["id"]
    onote = tmp_path / f"{oid} - licença.txt"
    approve(onote)
    music.register(tmp_path, [tmp_path / f"{oid}.wav"])                        # the scan sees the approval
    before = {p.name: md5(p) for p in tmp_path.iterdir() if p.name != "catalogo.json"}

    r = run("--from-track", oid, "--duration", 9, "--drop-at", 2, "--register", "--dir", tmp_path, "--json")
    new = last_json(r)
    assert "reajuste de " + oid in r.stderr
    assert new["derivedFrom"] == oid and new["id"] != oid
    assert (new["mood"], new["key"], new["seed"]) == ("tech-pulse", "A minor", 2)
    assert new["duration"] == pytest.approx(9.0, abs=1e-4) and new["dropAt"] == 2.0
    assert abs(new["bpm"] / orig["bpm"] - 1) <= mg.INHERIT_TEMPO
    # the same samples as a direct render with the original's parameters
    a, _ = mg.read_wav(Path(new["file"]))
    x, _ = mg.render("tech-pulse", bpm=orig["bpm"], key="A", scale="minor", seed=2, duration=9.0, drop_at=2.0)
    assert np.abs(a - x).max() < 3 / 2 ** 23
    text = Path(new["licenseNote"]).read_text(encoding="utf-8")
    assert f"Derivada de: {oid} (reajuste" in text
    assert f"Aprovação: herdada de {oid}, mesmos parâmetros, só a duração mudou" in text
    by = {t["id"]: t for t in json.loads((tmp_path / "catalogo.json").read_text(encoding="utf-8"))["tracks"]}
    t = by[new["id"]]
    assert t["derivedFrom"] == oid and t["approved"] is True and t["origin"] == "generated"
    assert t["dropAt"] == 2.0 and "derivedFrom" not in by[oid] and by["outra"]["file"] == "outra.mp3"
    # nothing that existed was touched: the folder only received new files
    assert {p.name: md5(p) for p in tmp_path.iterdir() if p.name in before} == before

    # the same reajuste again: the id is taken, so it gets a suffix instead of an error
    again = last_json(run("--from-track", oid, "--duration", 9, "--drop-at", 2, "--register", "--dir", tmp_path, "--json"))
    assert again["id"] == new["id"] + "-2"
    assert md5(Path(new["file"])) == md5(Path(again["file"]))                    # same params, same samples
    assert not list(tmp_path.glob(".*tmp*"))


def test_reajuste_of_a_pending_track_stays_pending_and_keeps_the_old_drop(tmp_path):
    src = tmp_path / "orig.wav"
    last_json(run("--mood", "calm-tech", "--duration", 10, "--drop-at", 4, "--seed", 3, "--out", src, "--json"))
    new = last_json(run("--from-track", src, "--duration", 8, "--out", tmp_path / "curta.wav", "--json"))
    assert new["dropAt"] == 4.0 and new["derivedFrom"] == "orig"             # no --drop-at: the original's drop
    text = (tmp_path / "curta - licença.txt").read_text(encoding="utf-8")
    assert "Aprovação: pendente (orig também não foi aprovada" in text
    assert track_catalog.parse_note(text)["approved"] is False and track_catalog.parse_note(text)["derivedFrom"] == "orig"


def test_reajuste_refuses_what_it_cannot_inherit(tmp_path):
    lic = tmp_path / "licenciada.wav"
    lic.write_bytes(b"RIFF")
    (tmp_path / "licenciada - licença.txt").write_text('Faixa: "X", de Alguém\nPágina: https://example.com\n', encoding="utf-8")
    r = run("--from-track", lic, "--duration", 8, "--out", tmp_path / "x.wav")
    assert r.returncode == 2 and "only generated tracks" in r.stderr
    r = run("--from-track", "nao-existe", "--duration", 8, "--register", "--dir", tmp_path)
    assert r.returncode == 2 and "not in" in r.stderr
    r = run("--from-track", lic, "--mood", "punchy", "--duration", 8, "--out", tmp_path / "x.wav")
    assert r.returncode == 2 and "--mood" in r.stderr
    r = run("--from-track", lic, "--out", tmp_path / "x.wav")
    assert r.returncode == 2 and "new length" in r.stderr
    r = run("--duration", 8, "--out", tmp_path / "x.wav")
    assert r.returncode == 2 and "--mood is required" in r.stderr
    assert sorted(p.name for p in tmp_path.iterdir()) == ["licenciada - licença.txt", "licenciada.wav"]


def test_tempo_keeping_drops_leave_whole_bars_at_the_original_tempo():
    # the Pixel track (127.208 BPM, 24.267 s, drop 14.833) cut to 20 s: 5 or 4 bars after the drop
    drops = mg.tempo_keeping_drops(127.208, 20.0, 11.0)
    assert drops == pytest.approx([10.5665, 12.4532], abs=1e-3)
    for d in drops:
        assert mg.fit_plan(127.208, duration=20.0, bars=None, drop_at=d)["bpm"] == pytest.approx(127.208, rel=1e-3)
