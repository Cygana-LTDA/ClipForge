"""Em que ponto de uma gravação a outra entra, pelo som: a tomada com pausa, a que fala sobre duas gravações, a que não está lá."""
import numpy as np

from audio.analisar import sincronia

SR = 16000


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


def test_ncc_matches_the_direct_formula():
    rng = np.random.default_rng(1)
    ref, piece = rng.normal(size=300), rng.normal(size=40)
    got = sincronia.ncc(piece, ref)
    want = [np.corrcoef(piece, ref[i:i + 40])[0, 1] for i in range(261)]
    assert np.allclose(got, want, atol=1e-9)
    assert sincronia.ncc(piece, np.zeros(300)).max() == 0                     # flat reference: no match
    lag, corr = sincronia.best_lag(ref[100:140] * 3 + 5, ref)
    assert abs(lag - 100) < 0.05 and corr > 0.999
    lag, _ = sincronia.best_lag(ref, ref[100:140])                             # piece longer than the ref
    assert abs(lag + 100) < 0.05


def test_a_take_with_a_pause_gets_one_offset_per_piece_without_picture_cuts():
    ref = _speechlike(40)
    take = _take(ref, [(5, 12), (20, 31)])                                # pause: ref 12-20 not recorded
    pieces = sincronia.find_pieces(sincronia.envelope_db(take), sincronia.envelope_db(ref), [])
    assert [round(p["offset"], 1) for p in pieces] == [5.0, 13.0]
    assert pieces[0]["split"] == "início" and pieces[1]["split"] == "correlação"
    # the joint, found by the audio: within a quarter second (a gap of silence at the joint matches both
    # sides); a picture cut, when there is one, gives the exact frame
    assert abs(pieces[1]["start"] - 7.0) <= 0.25
    assert all(abs(p["offset"] - round(p["offset"])) < 0.012 for p in pieces)   # sub-10 ms
    assert all(p["corr"] > 0.9 and not p["check"] for p in pieces)
    # the whole file against the reference: what made the IMG_0252 look out of sync
    _, whole = sincronia.best_lag(sincronia.envelope_db(take), sincronia.envelope_db(ref))
    assert whole < min(p["corr"] for p in pieces)


def test_a_take_without_pause_is_one_piece():
    ref = _speechlike(30)
    pieces = sincronia.find_pieces(sincronia.envelope_db(_take(ref, [(8.25, 22)])), sincronia.envelope_db(ref), [])
    assert len(pieces) == 1 and abs(pieces[0]["offset"] - 8.25) < 0.012


def test_speech_missing_from_the_reference_is_marked_for_review():
    ref = _speechlike(30)
    other = _speechlike(6, seed=99)
    take = np.concatenate([_take(ref, [(4, 14)]), other * 0.3]).astype(np.float32)
    pieces = sincronia.find_pieces(sincronia.envelope_db(take), sincronia.envelope_db(ref), [])
    assert len(pieces) == 2
    assert abs(pieces[0]["offset"] - 4) < 0.012 and not pieces[0]["check"]
    assert abs(pieces[1]["start"] - 10) < 0.3                            # the joint of the extra speech
    assert pieces[1]["offset"] is None and pieces[1]["check"]


def test_each_piece_goes_to_the_reference_it_matches():
    # Cygana: the IMG_0252 talks over Tela 2 (the bakery) and then over Tela 3 (LE METHOD)
    tela2, tela3 = _speechlike(40, seed=21), _speechlike(50, seed=22)
    take = np.concatenate([_take(tela2, [(10, 18)]), _take(tela3, [(30, 39)], seed=4)]).astype(np.float32)
    envs = [sincronia.envelope_db(tela2), sincronia.envelope_db(tela3)]
    joined, starts = sincronia.joined_refs(envs)
    pieces = sincronia.localize(sincronia.find_pieces(sincronia.envelope_db(take), joined, []), starts, [len(e) for e in envs])
    assert [p["ref"] for p in pieces] == [0, 1]
    assert abs(pieces[0]["offset"] - 10) < 0.012 and abs(pieces[1]["offset"] - 22) < 0.012
    assert abs(pieces[1]["refStart"] - 30) < 0.3 and not any(p["check"] for p in pieces)


def test_short_pieces_are_marked_with_the_reason():
    ref = _speechlike(40, seed=5)
    take = _take(ref, [(3, 13), (20, 22.5)])                              # the second piece is 2.5 s long
    pieces = sincronia.find_pieces(sincronia.envelope_db(take), sincronia.envelope_db(ref), [10.0])   # a picture cut at the joint
    assert [p["split"] for p in pieces] == ["início", "imagem"]
    assert pieces[0]["check"] is None and pieces[1]["check"] == "curto"
    assert abs(pieces[1]["offset"] - 10) < 0.012                          # placed all the same
    assert sincronia.why_check(None, 0.9, 9, 0.6) == "sem par" and sincronia.why_check(1.0, 0.5, 9, 0.6) == "correlação baixa"
