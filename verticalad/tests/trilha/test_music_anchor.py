"""Drop anchor of a track (2026-12-10, IRISAC «O desconto das duas» item 9).

generate_track.py writes the anchor its drop was fitted to («Âncora da virada: R5:30») in the licence note
and the catalog (dropOn); --from-track inherits it; music.py apply uses --drop-on > the edit's
music.dropOn > the track's anchor > the last take. Before, a track made with --drop-on R5:30 fell
back to the last take in apply and stopped with «music.dropAt is earlier than the anchor».
Synthetic workspace (lavfi video/voice/sfx) under tmp_path; needs ffmpeg/ffprobe."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import audio
import music

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "trilha"
FPS, TOTAL = 30, 8.0

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                reason="ffmpeg/ffprobe not on PATH")


def ff(*args):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def py(script, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def clima(*args):
    return subprocess.run([sys.executable, "-m", "audio", "clima", *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=SCRIPTS.parents[2])


def workspace(root: Path, takes=("T1", "T2")) -> dict:
    """edit.json (no music), build folder with timing.js/voice/sfx and a delivered MP4; take ids
    `takes` with the words ola mundo / compre agora."""
    root.mkdir(parents=True, exist_ok=True)
    work = root / "work"; work.mkdir()
    ff("-f", "lavfi", "-i", f"sine=f=220:r=48000:d={TOTAL}", "-af", "volume='0.3*gt(sin(2*PI*1.5*t),0)':eval=frame",
       "-ac", "1", "-c:a", "pcm_s16le", work / "voice.wav")
    ff("-f", "lavfi", "-i", f"sine=f=1200:r=48000:d={TOTAL}", "-af", "volume='0.2*lt(mod(t,2),0.08)':eval=frame",
       "-ac", "2", "-c:a", "pcm_s16le", work / "sfx.wav")
    a, b = takes
    timing = {"fps": FPS, "frames": int(TOTAL * FPS), "total": TOTAL,
              "words": {a: [["ola", 1.2, 1.5], ["mundo", 1.6, 2.0]], b: [["compre", 4.2, 4.6], ["agora", 4.7, 5.0]]}}
    (work / "timing.js").write_text(f"window.TIMING = {json.dumps(timing)};\n", encoding="utf-8")
    delivered = root / "001 - Teste.mp4"
    ff("-f", "lavfi", "-i", f"testsrc2=s=180x320:r={FPS}:d={TOTAL}", "-f", "lavfi", "-i", f"sine=f=440:d={TOTAL}",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", delivered)
    edit = {"schema": "clipforge.vertical-ad-edit", "version": 1, "title": "teste", "brand": "atomx",
            "source": "nao-usado.mov", "fps": FPS, "frame": {}, "intro": {"seconds": 1.0},
            "takes": [{"id": a, "start": 0, "end": 3, "text": "ola mundo"}, {"id": b, "start": 3, "end": 6, "text": "compre agora"}],
            "endCard": {"seconds": 1.0},
            "mix": {"lufs": -14, "truePeak": -1.5, "musicDb": -5, "sfxDb": -3, "duckThreshold": 0.022, "duckRatio": 4.5},
            "overlay": {"timeline": "timeline.js"}, "output": str(delivered)}
    (root / "edit.json").write_text(json.dumps(edit), encoding="utf-8")
    return {"root": root, "work": work, "edit": root / "edit.json", "delivered": delivered}


@pytest.fixture(scope="module")
def fitted(tmp_path_factory):
    """A tech-pulse track fitted to the workspace with --drop-on T1:mundo (1.6 s, before the last take)."""
    root = tmp_path_factory.mktemp("anchor")
    ws = workspace(root / "ws")
    tracks = root / "trilhas"; tracks.mkdir()
    r = py("generate_track.py", "--mood", "tech-pulse", "--edit", ws["edit"], "--work", ws["work"], "--drop-on", "T1:mundo",
           "--register", "--dir", tracks, "--id", "ancorada", "--json")
    assert r.returncode == 0, r.stderr
    info = json.loads(r.stdout.strip().splitlines()[-1])
    return {**ws, "tracks": tracks, "info": info}


def entry(tracks: Path, tid: str) -> dict:
    return {t["id"]: t for t in json.loads((tracks / "catalogo.json").read_text(encoding="utf-8"))["tracks"]}[tid]


def test_musicgen_writes_the_anchor_in_the_note_and_the_catalog(fitted):
    assert fitted["info"]["dropOn"] == "T1:mundo" and fitted["info"]["dropAt"] == pytest.approx(1.6, abs=1e-6)
    note = (fitted["tracks"] / "ancorada - licença.txt").read_text(encoding="utf-8")
    assert "\nÂncora da virada: T1:mundo (" in note
    assert audio.parse_note(note)["dropOn"] == "T1:mundo"
    assert entry(fitted["tracks"], "ancorada")["dropOn"] == "T1:mundo"


def test_note_without_anchor_has_no_drop_on():
    meta = audio.parse_note("Origem: gerada por código\nBPM: 120\nVirada: 5.000 s\n")
    assert "dropOn" not in meta
    assert audio.parse_note("Ancora da virada: R9:máquina (sem acento no rótulo)\n")["dropOn"] == "R9:máquina"


def test_apply_lands_the_drop_on_the_track_anchor(fitted):
    """No --drop-on and no music block in the edit: the track's anchor (1.6 s), not the last take (4.0 s)."""
    out = fitted["root"] / "saida" / "002 - ancora da faixa.mp4"
    r = py("music.py", "apply", fitted["edit"], "--work", fitted["work"], "--dir", fitted["tracks"],
           "--track", "ancorada", "--output", out, "--json")
    assert r.returncode == 0, r.stderr
    res = json.loads(r.stdout.strip().splitlines()[-1])
    assert res["dropOn"] == pytest.approx(1.6) and res["dropAt"] == pytest.approx(1.6, abs=1e-3)
    manifest = json.loads((fitted["work"] / "music" / "ancorada" / "apply.json").read_text(encoding="utf-8"))
    assert manifest["dropOnAnchor"] == "T1:mundo" and manifest["dropOnFrom"] == "âncora da faixa"
    assert "âncora: âncora da faixa" in r.stdout + r.stderr


def test_drop_anchor_order():
    ed = SimpleNamespace(data={}, takes=[SimpleNamespace(id="R1"), SimpleNamespace(id="R5")])
    track = {"dropOn": "R2:30"}
    assert music.drop_anchor(ed, "R1:oi", track) == ("R1:oi", "--drop-on")
    ed.data["music"] = {"dropOn": "R3:ja"}
    assert music.drop_anchor(ed, None, track) == ("R3:ja", "music.dropOn do edit")
    ed.data["music"] = {}
    assert music.drop_anchor(ed, None, track) == ("R2:30", "âncora da faixa")
    assert music.drop_anchor(ed, None, {"dropOn": None}) == ("R5", "último trecho")


def test_from_track_inherits_the_anchor(fitted, tmp_path):
    tracks = tmp_path / "trilhas"
    shutil.copytree(fitted["tracks"], tracks)
    r = clima("--from-track", "ancorada", "--duration", "10", "--drop-at", "1.6",
           "--register", "--dir", tracks, "--json")
    assert r.returncode == 0, r.stderr
    info = json.loads(r.stdout.strip().splitlines()[-1])
    assert info["dropOn"] == "T1:mundo"
    new = entry(tracks, info["id"])
    assert new["derivedFrom"] == "ancorada" and new["dropOn"] == "T1:mundo"
    # --drop-on replaces the inherited anchor
    r = clima("--from-track", "ancorada", "--duration", "10", "--drop-at", "1.6", "--drop-on", "T2:compre",
           "--register", "--dir", tracks, "--json")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout.strip().splitlines()[-1])["dropOn"] == "T2:compre"


def test_from_track_with_an_edit_where_the_inherited_anchor_does_not_exist(fitted, tmp_path):
    other = workspace(tmp_path / "outro", takes=("A1", "A2"))
    tracks = tmp_path / "trilhas"
    shutil.copytree(fitted["tracks"], tracks)
    r = py("generate_track.py", "--from-track", "ancorada", "--edit", other["edit"], "--work", other["work"],
           "--register", "--dir", tracks)
    assert r.returncode == 2 and "T1:mundo" in r.stderr and "--drop-on" in r.stderr
    r = py("generate_track.py", "--from-track", "ancorada", "--edit", other["edit"], "--work", other["work"],
           "--drop-on", "A1:mundo", "--register", "--dir", tracks, "--json")
    assert r.returncode == 0, r.stderr
    info = json.loads(r.stdout.strip().splitlines()[-1])
    assert info["dropOn"] == "A1:mundo" and info["dropAt"] == pytest.approx(1.6, abs=1e-6)

    # apply in that edit: the track's anchor does not resolve -> clear error, nothing written
    out = tmp_path / "x.mp4"
    r = py("music.py", "apply", other["edit"], "--work", other["work"], "--dir", tracks, "--track", "ancorada",
           "--output", out)
    assert r.returncode != 0 and "--drop-on" in r.stderr and not out.exists()
