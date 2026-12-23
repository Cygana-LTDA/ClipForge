"""sync.py: where each piece of each take falls in the reference, by the audio (2026-12-10).

Cygana react «site feito por IA» (07/12): the iPhone takes were placed on the OBS screen recording by a
one-off NCC script; the IMG_0252 was recorded with pauses (the iPhone joins the pieces in one file) and
the whole-file correlation of 0.22 looked like an out-of-sync narration. Here a synthetic reference of
noise bursts is cut into a take with a pause, at another gain and with its own noise."""
import json
import shutil
import subprocess
import wave

import numpy as np
import pytest

import sync

SR = 16000
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")


def _speechlike(seconds: float, seed: int = 7) -> np.ndarray:
    """Noise in bursts of 80-400 ms with random levels and gaps: an envelope with shape, like speech."""
    rng = np.random.default_rng(seed)
    out = np.zeros(int(seconds * SR), np.float32)
    t = 0
    while t < len(out):
        n = int(rng.uniform(0.08, 0.4) * SR)
        out[t:t + n] = rng.normal(0, 1, len(out[t:t + n])) * 10 ** (rng.uniform(-35, -8) / 20)
        t += n + int(rng.uniform(0.03, 0.25) * SR)
    return out


def _take(ref: np.ndarray, spans, gain=0.3, noise_db=-55, seed=3) -> np.ndarray:
    rng = np.random.default_rng(seed)
    a = np.concatenate([ref[int(s * SR):int(e * SR)] for s, e in spans]) * gain
    return (a + rng.normal(0, 10 ** (noise_db / 20), len(a))).astype(np.float32)


def _wav(path, a):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
    return path


def test_ncc_matches_the_direct_formula():
    rng = np.random.default_rng(1)
    ref, piece = rng.normal(size=300), rng.normal(size=40)
    got = sync.ncc(piece, ref)
    want = [np.corrcoef(piece, ref[i:i + 40])[0, 1] for i in range(261)]
    assert np.allclose(got, want, atol=1e-9)
    assert sync.ncc(piece, np.zeros(300)).max() == 0                     # flat reference: no match
    lag, corr = sync.best_lag(ref[100:140] * 3 + 5, ref)
    assert abs(lag - 100) < 0.05 and corr > 0.999
    lag, _ = sync.best_lag(ref, ref[100:140])                             # piece longer than the ref
    assert abs(lag + 100) < 0.05


def test_a_take_with_a_pause_gets_one_offset_per_piece_without_picture_cuts():
    ref = _speechlike(40)
    take = _take(ref, [(5, 12), (20, 31)])                                # pause: ref 12-20 not recorded
    pieces = sync.find_pieces(sync.envelope_db(take), sync.envelope_db(ref), [])
    assert [round(p["offset"], 1) for p in pieces] == [5.0, 13.0]
    assert pieces[0]["split"] == "início" and pieces[1]["split"] == "correlação"
    # the joint, found by the audio: within a quarter second (a gap of silence at the joint matches both
    # sides); a picture cut, when there is one, gives the exact frame
    assert abs(pieces[1]["start"] - 7.0) <= 0.25
    assert all(abs(p["offset"] - round(p["offset"])) < 0.012 for p in pieces)   # sub-10 ms
    assert all(p["corr"] > 0.9 and not p["check"] for p in pieces)
    # the whole file against the reference: what made the IMG_0252 look out of sync
    _, whole = sync.best_lag(sync.envelope_db(take), sync.envelope_db(ref))
    assert whole < min(p["corr"] for p in pieces)


def test_a_take_without_pause_is_one_piece():
    ref = _speechlike(30)
    pieces = sync.find_pieces(sync.envelope_db(_take(ref, [(8.25, 22)])), sync.envelope_db(ref), [])
    assert len(pieces) == 1 and abs(pieces[0]["offset"] - 8.25) < 0.012


def test_speech_missing_from_the_reference_is_marked_for_review():
    ref = _speechlike(30)
    other = _speechlike(6, seed=99)
    take = np.concatenate([_take(ref, [(4, 14)]), other * 0.3]).astype(np.float32)
    pieces = sync.find_pieces(sync.envelope_db(take), sync.envelope_db(ref), [])
    assert len(pieces) == 2
    assert abs(pieces[0]["offset"] - 4) < 0.012 and not pieces[0]["check"]
    assert abs(pieces[1]["start"] - 10) < 0.3                            # the joint of the extra speech
    assert pieces[1]["offset"] is None and pieces[1]["check"]
    assert "não está na referência" in sync.markdown({"refs": ["r.mp4"], "takes": [{"file": "t.mov", "pieces": pieces}]})


@needs_ffmpeg
def test_cli_uses_the_picture_cut_and_writes_the_tables(tmp_path):
    ref = _speechlike(40)
    take = _take(ref, [(5, 12), (13, 18)])                                # a 1 s pause: too short for the audio alone
    _wav(tmp_path / "ref.wav", ref)
    _wav(tmp_path / "take.wav", take)
    # the iPhone joint shows as a jump of the picture at 7 s
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=160x284:r=30:d=7",
                    "-f", "lavfi", "-i", "color=c=blue:s=160x284:r=30:d=5", "-i", str(tmp_path / "take.wav"),
                    "-filter_complex", "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]", "-map", "2:a",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(tmp_path / "IMG_0252.mov")],
                   check=True)
    out, md = tmp_path / "sync.json", tmp_path / "sync.md"
    assert sync.main([str(tmp_path / "ref.wav"), str(tmp_path / "IMG_0252.mov"), "--out", str(out), "--md", str(md)]) == 0
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["schema"] == "clipforge.vertical-ad-sync" and doc["version"] == 1 and len(doc["refs"]) == 1
    t = doc["takes"][0]
    assert t["cuts"] and abs(t["cuts"][0] - 7.0) < 0.05
    # AAC priming shifts the take by a few ms; the offsets stay within 30 ms
    assert [p["split"] for p in t["pieces"]] == ["início", "imagem"]
    assert abs(t["pieces"][0]["offset"] - 5) < 0.03 and abs(t["pieces"][1]["offset"] - 6) < 0.03
    text = md.read_text(encoding="utf-8")
    assert "### IMG_0252.mov" in text and "+6,0" in text and "imagem" in text
    # never overwrites
    assert sync.main([str(tmp_path / "ref.wav"), str(tmp_path / "IMG_0252.mov"), "--out", str(out)]) == 2


def test_each_piece_goes_to_the_reference_it_matches():
    # Cygana: the IMG_0252 talks over Tela 2 (the bakery) and then over Tela 3 (LE METHOD)
    tela2, tela3 = _speechlike(40, seed=21), _speechlike(50, seed=22)
    take = np.concatenate([_take(tela2, [(10, 18)]), _take(tela3, [(30, 39)], seed=4)]).astype(np.float32)
    envs = [sync.envelope_db(tela2), sync.envelope_db(tela3)]
    joined, starts = sync.joined_refs(envs)
    pieces = sync.localize(sync.find_pieces(sync.envelope_db(take), joined, []), starts, [len(e) for e in envs])
    assert [p["ref"] for p in pieces] == [0, 1]
    assert abs(pieces[0]["offset"] - 10) < 0.012 and abs(pieces[1]["offset"] - 22) < 0.012
    assert abs(pieces[1]["refStart"] - 30) < 0.3 and not any(p["check"] for p in pieces)
    md = sync.markdown({"refs": ["Tela 2.mp4", "Tela 3.mp4"], "takes": [{"file": "IMG_0252.MOV", "pieces": pieces}]})
    assert "1 = `Tela 2.mp4`, 2 = `Tela 3.mp4`" in md and "| 2 |" in md and "+22,00" in md


def test_short_pieces_are_marked_with_the_reason():
    ref = _speechlike(40, seed=5)
    take = _take(ref, [(3, 13), (20, 22.5)])                              # the second piece is 2.5 s long
    pieces = sync.find_pieces(sync.envelope_db(take), sync.envelope_db(ref), [10.0])   # a picture cut at the joint
    assert [p["split"] for p in pieces] == ["início", "imagem"]
    assert pieces[0]["check"] is None and pieces[1]["check"] == "curto"
    assert abs(pieces[1]["offset"] - 10) < 0.012                          # placed all the same
    assert sync.why_check(None, 0.9, 9, 0.6) == "sem par" and sync.why_check(1.0, 0.5, 9, 0.6) == "correlação baixa"
