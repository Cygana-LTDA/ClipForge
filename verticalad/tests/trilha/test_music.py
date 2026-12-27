"""music.py: track catalog (scan) and swapping the track without re-rendering the video (apply).

Synthetic media only (lavfi video/voice/sfx, a numpy track with a known tempo and drop), all under
pytest's tmp_path. Needs ffmpeg/ffprobe on PATH."""
import hashlib
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "trilha" / "music.py"
MUSICGEN = Path(__file__).resolve().parents[2] / "scripts" / "trilha" / "musicgen.py"

pytestmark = [pytest.mark.render,
              pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                 reason="ffmpeg/ffprobe not on PATH")]

BPM = 128.0
BEAT = 60 / BPM
DROP = 24 * BEAT            # 11.25 s, on a bar line
TRACK_LEN = 30.0
TRACK_ID = "synth-pop-128"
FPS = 30
TOTAL = 8.0                 # intro 1 + T1 3 + T2 3 + end card 1


def ff(*args):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *args], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r


def md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def video_md5(path: Path) -> str:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-c", "copy", "-f", "md5", "-"],
                       capture_output=True, text=True, check=True)
    return r.stdout.strip()


def synth_track(path_wav: Path) -> None:
    """Soft kick on every beat until DROP, then a loud kick + bass + offbeat hats (the drop)."""
    sr = 44100
    t = np.arange(int(TRACK_LEN * sr)) / sr
    ph = np.mod(t, BEAT)
    kick = np.sin(2 * np.pi * (50 + 80 * np.exp(-ph * 40)) * ph) * np.exp(-ph * 14)
    hat_ph = np.mod(t - BEAT / 2, BEAT)
    rng = np.random.default_rng(1)
    hat = rng.standard_normal(len(t)) * np.exp(-hat_ph * 60)
    bass = np.sin(2 * np.pi * 55 * t) * (0.6 + 0.4 * np.exp(-ph * 6))
    after = t >= DROP
    x = np.where(after, 0.55 * kick + 0.25 * bass + 0.06 * hat, 0.12 * kick)
    st = np.clip(np.stack([x, x], 1), -1, 1)
    with wave.open(str(path_wav), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((st * 32767).astype(np.int16).tobytes())


@pytest.fixture(scope="module")
def media(tmp_path_factory):
    root = tmp_path_factory.mktemp("music")
    tracks = root / "trilhas"; tracks.mkdir()
    wav = root / "track.wav"
    synth_track(wav)
    ff("-i", str(wav), "-c:a", "libmp3lame", "-b:a", "192k", str(tracks / f"{TRACK_ID}.mp3"))
    (tracks / f"{TRACK_ID} - licença.txt").write_text(
        'Faixa: "Synth Pop", de Teste\nPágina: https://example.invalid/synth-pop-128/\n'
        "Licença: licença de teste\nContent ID: a página não mostrava \"Content ID Registered\"\n", encoding="utf-8")
    ff("-i", str(wav), "-c:a", "libmp3lame", "-b:a", "192k", str(tracks / "sem-licenca.mp3"))

    work = root / "work"; work.mkdir()
    # voice: a 220 Hz tone that "speaks" in bursts; sfx: short stereo blips (same formats as the build)
    ff("-f", "lavfi", "-i", f"sine=f=220:r=48000:d={TOTAL}", "-af", "volume='0.3*gt(sin(2*PI*1.5*t),0)':eval=frame",
       "-ac", "1", "-c:a", "pcm_s16le", str(work / "voice.wav"))
    ff("-f", "lavfi", "-i", f"sine=f=1200:r=48000:d={TOTAL}", "-af", "volume='0.2*lt(mod(t,2),0.08)':eval=frame",
       "-ac", "2", "-c:a", "pcm_s16le", str(work / "sfx.wav"))
    timing = {"fps": FPS, "frames": int(TOTAL * FPS), "total": TOTAL,
              "words": {"T1": [["ola", 1.2, 1.5], ["mundo", 1.6, 2.0]], "T2": [["compre", 4.2, 4.6], ["agora", 4.7, 5.0]]}}
    (work / "timing.js").write_text(f"window.TIMING = {json.dumps(timing)};\n", encoding="utf-8")
    delivered = root / "entrega" / "001 - Teste.mp4"; delivered.parent.mkdir()
    ff("-f", "lavfi", "-i", f"testsrc2=s=180x320:r={FPS}:d={TOTAL}", "-f", "lavfi", "-i", f"sine=f=440:d={TOTAL}",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(delivered))
    edit = {"schema": "clipforge.vertical-ad-edit", "version": 1, "title": "teste", "brand": "atomx",
            "source": "nao-usado.mov", "fps": FPS, "frame": {}, "intro": {"seconds": 1.0},
            "takes": [{"id": "T1", "start": 0, "end": 3, "text": "ola mundo"},
                      {"id": "T2", "start": 3, "end": 6, "text": "compre agora"}],
            "endCard": {"seconds": 1.0},
            "mix": {"lufs": -14, "truePeak": -1.5, "musicDb": -5, "sfxDb": -3, "duckThreshold": 0.022, "duckRatio": 4.5},
            "overlay": {"timeline": "timeline.js"}, "output": str(delivered)}
    (root / "edit.json").write_text(json.dumps(edit), encoding="utf-8")
    return {"root": root, "tracks": tracks, "work": work, "edit": root / "edit.json", "delivered": delivered}


def music(*args, cwd=None):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=cwd)


@pytest.fixture(scope="module")
def catalog(media):
    before = {p.name: md5(p) for p in media["tracks"].iterdir()}
    r = music("scan", "--dir", media["tracks"])
    assert r.returncode == 0, r.stderr + r.stdout
    after = {p.name: md5(p) for p in media["tracks"].iterdir() if p.name != "catalogo.json"}
    assert after == before, "scan must never touch tracks or licence notes"
    return json.loads((media["tracks"] / "catalogo.json").read_text(encoding="utf-8"))


def test_scan_measures_tempo_drop_and_licence(catalog):
    assert catalog["schema"] == "clipforge.track-catalog" and catalog["version"] == 1
    t = {x["id"]: x for x in catalog["tracks"]}[TRACK_ID]
    assert t["file"] == f"{TRACK_ID}.mp3"
    assert abs(t["bpm"] - BPM) / BPM < 0.01
    assert abs(t["dropAt"] - DROP) < 0.08
    assert abs(t["duration"] - TRACK_LEN) < 0.2
    assert t["licenseNote"] == f"{TRACK_ID} - licença.txt"
    assert (t["title"], t["author"], t["sourceUrl"]) == ("Synth Pop", "Teste", "https://example.invalid/synth-pop-128/")
    assert t["contentIdFree"] is True
    # additive v1 fields: a third-party note is "licensed"; no "Plataformas:" line -> unknown
    assert t["origin"] == "licensed" and t["platforms"] is None and t.get("approved") is None
    assert "outroAt" not in t
    nolic = {x["id"]: x for x in catalog["tracks"]}["sem-licenca"]
    assert nolic["licenseNote"] is None and nolic["origin"] is None and nolic["platforms"] is None


def test_rescan_keeps_entries_and_human_metadata(media, catalog):
    cpath = media["tracks"] / "catalogo.json"
    doc = json.loads(cpath.read_text(encoding="utf-8"))
    for x in doc["tracks"]:
        if x["id"] == TRACK_ID:
            x["title"] = "Título editado"
    doc["tracks"].append({"id": "sumiu", "file": "sumiu.mp3", "licenseNote": None})
    cpath.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    r = music("scan", "--dir", media["tracks"])
    assert r.returncode == 0, r.stderr
    new = {x["id"]: x for x in json.loads(cpath.read_text(encoding="utf-8"))["tracks"]}
    assert new[TRACK_ID]["title"] == "Título editado"
    assert "sumiu" in new and len(new) == 3


def test_scan_refuses_invalid_catalog(tmp_path):
    (tmp_path / "catalogo.json").write_text('{"schema":"outro","version":1,"tracks":[]}', encoding="utf-8")
    r = music("scan", "--dir", tmp_path)
    assert r.returncode != 0
    assert json.loads((tmp_path / "catalogo.json").read_text())["schema"] == "outro"


def test_parse_note_origin_platforms_approval():
    sys.path.insert(0, str(SCRIPT.parent))
    import track_catalog
    lic = track_catalog.parse_note('Faixa: "X", de Y\nLicença: Pixabay Content License\n')
    assert (lic["origin"], lic["platforms"], lic["approved"]) == ("licensed", None, None)
    gen = track_catalog.parse_note('Faixa: "Tech Pulse 120 BPM (seed 1)", de ClipForge musicgen\n'
                        "Origem: gerada por código (ClipForge musicgen), uso livre em todas as plataformas e anúncios\n"
                        "Plataformas: instagram, facebook, tiktok, youtube, ads\nContent ID: sem registro\n"
                        "BPM: 120.0\nVirada: 5.000 s\nFinal: 26.000 s (cadência)\nAprovação: pendente (ouça)\n")
    assert gen["origin"] == "generated" and gen["platforms"] == ["instagram", "facebook", "tiktok", "youtube", "ads"]
    assert (gen["bpm"], gen["dropAt"], gen["outroAt"]) == (120.0, 5.0, 26.0)
    assert gen["approved"] is False and gen["contentIdFree"] is True and gen["sourceUrl"] is None
    ok = track_catalog.parse_note("Origem: gerada por código\nAprovação: aprovada pelo usuário em 02/12/2026\n")
    assert ok["approved"] is True


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    """A musicgen track (12 s, drop at 5 s) registered in its own track folder, then a full scan."""
    folder = tmp_path_factory.mktemp("geradas")
    r = subprocess.run([sys.executable, str(MUSICGEN), "--mood", "tech-pulse", "--duration", "12", "--drop-at", "5",
                        "--seed", "9", "--register", "--dir", str(folder), "--id", "gerada-teste", "--json"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stderr
    info = json.loads(r.stdout.strip().splitlines()[-1])
    r = music("scan", "--dir", folder)
    assert r.returncode == 0, r.stderr
    return {"dir": folder, "info": info, "catalog": json.loads((folder / "catalogo.json").read_text(encoding="utf-8"))}


def test_scan_reads_generated_track_from_its_note(generated):
    t = {x["id"]: x for x in generated["catalog"]["tracks"]}["gerada-teste"]
    info = generated["info"]
    assert t["file"] == "gerada-teste.wav" and t["licenseNote"] == "gerada-teste - licença.txt"
    assert t["origin"] == "generated" and t["platforms"] == ["instagram", "facebook", "tiktok", "youtube", "ads"]
    assert t["approved"] is False and t["contentIdFree"] is True
    # exact generator values, not the measurement
    assert (t["bpm"], t["dropAt"], t["outroAt"]) == (info["bpm"], info["dropAt"], info["outroAt"])
    assert t["duration"] == pytest.approx(12.0, abs=0.01)


def test_scan_takes_approval_from_the_note(generated, tmp_path):
    folder = tmp_path / "trilhas"
    shutil.copytree(generated["dir"], folder)
    note = folder / "gerada-teste - licença.txt"
    lines = [("Aprovação: aprovada pelo usuário em 02/12/2026" if ln.startswith("Aprovação:") else ln)
             for ln in note.read_text(encoding="utf-8").splitlines()]
    note.write_text("\n".join(lines) + "\n", encoding="utf-8")
    r = music("scan", "--dir", folder)
    assert r.returncode == 0, r.stderr
    t = json.loads((folder / "catalogo.json").read_text(encoding="utf-8"))["tracks"][0]
    assert t["approved"] is True


def apply(media, out, *extra):
    return music("apply", media["edit"], "--work", media["work"], "--dir", media["tracks"], "--output", out, *extra)


def test_apply_remixes_and_keeps_video_packets(media, catalog):
    out = media["root"] / "saida" / "001 - Teste (trilha).mp4"
    r = apply(media, out, "--track", TRACK_ID, "--json")
    assert r.returncode == 0, r.stderr + r.stdout
    lines = r.stdout.strip().splitlines()
    res = json.loads(lines[-1])
    assert "PROGRESS 100" in lines
    assert res["output"] == str(out.resolve()) and res["trackId"] == TRACK_ID
    assert res["dropOn"] == pytest.approx(4.0)            # default: start of the last take (CTA)
    assert res["dropAt"] == {x["id"]: x for x in catalog["tracks"]}[TRACK_ID]["dropAt"]   # default: from the catalog
    assert abs(res["lufs"] - (-14)) <= 1.0 and res["truePeak"] <= -1.0
    assert video_md5(out) == video_md5(media["delivered"])
    mdir = media["work"] / "music" / TRACK_ID
    manifest = json.loads((mdir / "apply.json").read_text(encoding="utf-8"))
    assert manifest["videoSource"] == "delivered" and manifest["videoPacketsIdentical"] is True
    assert (mdir / "music.wav").exists() and (mdir / "mix.wav").exists()
    assert not list(out.parent.glob(".*partial*"))


def test_apply_drop_lands_on_anchor(media, catalog):
    """The music.wav written for --drop-on T1:mundo has the drop (loud kick) at that word (1.6 s)."""
    out = media["root"] / "saida" / "002 - ancora.mp4"
    r = apply(media, out, "--track", TRACK_ID, "--drop-on", "T1:mundo", "--json")
    assert r.returncode == 0, r.stderr
    with wave.open(str(media["work"] / "music" / TRACK_ID / "music.wav")) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels())[:, 0] / 32768
        sr = w.getframerate()
    lvl = np.array([np.sqrt(np.mean(a[i:i + sr // 100] ** 2)) for i in range(0, len(a) - sr // 100, sr // 100)])
    rise = np.argmax(lvl > 0.5 * lvl.max()) / 100
    assert abs(rise - 1.6) < 0.06


def test_apply_refuses_to_overwrite(media, catalog):
    out = media["root"] / "saida" / "existe.mp4"
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(b"nao mexa")
    r = apply(media, out, "--track", TRACK_ID)
    assert r.returncode != 0 and "exists" in r.stderr
    assert out.read_bytes() == b"nao mexa"


def test_apply_generated_track(media, catalog, generated):
    """A generated track goes through apply like a licensed one; the manifest records its origin
    and the pending approval is logged as a warning (it does not block a listening copy)."""
    out = media["root"] / "saida" / "003 - gerada.mp4"
    r = music("apply", media["edit"], "--work", media["work"], "--dir", generated["dir"], "--track", "gerada-teste",
              "--output", out, "--json")
    assert r.returncode == 0, r.stderr
    res = json.loads(r.stdout.strip().splitlines()[-1])
    assert res["dropAt"] == 5.0 and res["dropOn"] == pytest.approx(4.0)
    assert "aprova" in (r.stdout + r.stderr).lower()
    manifest = json.loads((media["work"] / "music" / "gerada-teste" / "apply.json").read_text(encoding="utf-8"))
    assert manifest["origin"] == "generated" and manifest["approved"] is False
    assert video_md5(out) == video_md5(media["delivered"])


def test_apply_refuses_track_without_licence(media, catalog):
    out = media["root"] / "saida" / "sem-licenca.mp4"
    for spec in ("sem-licenca", media["tracks"] / "sem-licenca.mp3"):
        r = apply(media, out, "--track", spec)
        assert r.returncode != 0 and "licen" in (r.stderr + r.stdout).lower()
        assert not out.exists()


def test_apply_prefers_stems_video(media, catalog, tmp_path):
    """With stems/stems.json the video comes from stems/video.mp4 (even if the delivery is gone)."""
    work = tmp_path / "work"
    shutil.copytree(media["work"], work, ignore=shutil.ignore_patterns("music"))
    (work / "stems").mkdir()
    ff("-i", str(media["delivered"]), "-map", "0:v", "-c", "copy", str(work / "stems" / "video.mp4"))
    (work / "stems" / "stems.json").write_text(json.dumps(
        {"schema": "clipforge.vertical-ad-stems", "version": 1, "video": "stems/video.mp4", "voice": "voice.wav",
         "sfx": "sfx.wav", "fps": FPS, "frames": int(TOTAL * FPS), "total": TOTAL, "mix": {},
         "output": str(tmp_path / "nao-existe.mp4"), "createdAt": "2026-12-01T00:00:00Z"}), encoding="utf-8")
    edit = json.loads(media["edit"].read_text(encoding="utf-8"))
    edit["output"] = str(tmp_path / "nao-existe.mp4")
    ep = tmp_path / "edit.json"; ep.write_text(json.dumps(edit), encoding="utf-8")
    out = tmp_path / "out.mp4"
    r = music("apply", ep, "--work", work, "--dir", media["tracks"], "--track", TRACK_ID, "--output", out)
    assert r.returncode == 0, r.stderr
    assert video_md5(out) == video_md5(work / "stems" / "video.mp4")
    assert json.loads((work / "music" / TRACK_ID / "apply.json").read_text(encoding="utf-8"))["videoSource"] == "stems"
