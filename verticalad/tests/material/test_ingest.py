"""ingest.py (2026-12-07): first look at a shoot made of many short takes."""
import zipfile

import numpy as np
import pytest

import ingest


def test_clean_parts_strips_trailing_spaces_and_refuses_parent_paths():
    assert ingest.clean_parts("O mesmo problema, 2 chamados /Áudio Elen/IMG_0213.MOV") == \
        ["O mesmo problema, 2 chamados", "Áudio Elen", "IMG_0213.MOV"]
    assert ingest.clean_parts("pasta. /a.mov") == ["pasta", "a.mov"]
    with pytest.raises(ValueError):
        ingest.clean_parts("x/../../evil.mov")


def test_unpack_drops_the_single_top_folder_and_never_overwrites(tmp_path):
    z = tmp_path / "drive.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("Gravacao /IMG_1.MOV", b"a" * 10)
        f.writestr("Gravacao /Audio Elen/IMG_2.MOV", b"b" * 5)
    dest = tmp_path / "brutos"
    out = ingest.unpack(z, dest)
    assert sorted(p.relative_to(dest).as_posix() for p in out) == ["Audio Elen/IMG_2.MOV", "IMG_1.MOV"]
    assert ingest.unpack(z, dest)            # same sizes: a re-run is a no-op, not an error
    (dest / "IMG_1.MOV").write_bytes(b"other")
    with pytest.raises(FileExistsError):
        ingest.unpack(z, dest)


def _tone(f0, sr=16000, dur=0.4):
    t = np.arange(int(sr * dur)) / sr
    # a few harmonics, like a voice
    return (0.3 * np.sin(2 * np.pi * f0 * t) + 0.15 * np.sin(4 * np.pi * f0 * t) + 0.05 * np.sin(6 * np.pi * f0 * t)).astype(np.float32)


@pytest.mark.parametrize("f0", [110, 150, 230, 290])
def test_median_f0_finds_the_pitch_of_a_voiced_segment(f0):
    got = ingest.median_f0(_tone(f0), 16000)
    assert got == pytest.approx(f0, rel=0.04)


def test_median_f0_is_none_on_silence():
    assert ingest.median_f0(np.zeros(8000, np.float32), 16000) is None


def test_pitch_groups_split_two_voices_and_keep_one_voice_whole():
    two = ingest.pitch_groups([120, 135, 150, 128, 260, 280, 300, 245])
    assert two["split"] and 150 < two["threshold"] < 245
    one = ingest.pitch_groups([120, 135, 150, 128, 160, 142])   # one man's intonation
    assert not one["split"]
    assert not ingest.pitch_groups([120, None, 130])["split"]


def test_measure_words_adds_level_and_pitch():
    sr = 16000
    a = np.concatenate([_tone(130), np.zeros(sr // 5, np.float32), _tone(260)])
    words = [{"text": "oi", "start": 0.0, "end": 0.4}, {"text": "tá", "start": 0.6, "end": 1.0}]
    ingest.measure_words(words, a, sr)
    assert words[0]["f0"] == pytest.approx(130, rel=0.05) and words[1]["f0"] == pytest.approx(260, rel=0.05)
    assert words[0]["db"] > -20


# ------------------------------------------------------------------ voices: one voice per phrase (IRISAC 09/12)

def _fake_transcription(monkeypatch, takes_words):
    """takes_words: one list per take of (text, f0, start, end); every word at -22 dB."""
    seq = iter(takes_words)
    monkeypatch.setattr(ingest.speech, "extract_wav", lambda src, out, *a, **k: out)
    monkeypatch.setattr(ingest.speech, "read_wav", lambda p: (np.full(16000, 0.1, np.float32), 16000))
    monkeypatch.setattr(ingest.speech, "transcribe", lambda a, hw, lang: [
        {"text": t, "start": s, "end": e, "p": 0.9, "_f0": f} for t, f, s, e in next(seq)])

    def measure(words, a, sr):
        for w in words:
            w["db"], w["f0"] = -22.0, w.pop("_f0")
    monkeypatch.setattr(ingest, "measure_words", measure)


def _args(**kw):
    import argparse
    base = dict(hotwords="", language="pt", lock_dir=None, pitch_min_sep=ingest.PITCH_MIN_SEP,
                pitch_max_flips=ingest.PITCH_MAX_FLIPS)
    return argparse.Namespace(**{**base, **kw})


def _words(spec, t0=0.0, step=0.3):
    return [(t, f, round(t0 + i * step, 2), round(t0 + (i + 1) * step, 2)) for i, (t, f) in enumerate(spec)]


def test_ingest_one_man_whose_labels_alternate_is_one_voice(tmp_path, monkeypatch):
    # «O desconto das duas»: "Então me manda[h] uma só com[h] o desconto[h] das duas" and the answer
    _fake_transcription(monkeypatch, [
        _words([("Então", 132), ("me", 158), ("manda", 210), ("uma", 160), ("só", 145), ("com", 205), ("o", 143),
                ("desconto", 215), ("das", 143), ("duas", 112)]),
        _words([("Fica", 225), ("30", 161), ("reais", 124), ("para", 210), ("você", 115), ("meu", 220), ("querido", 104)]),
    ])
    takes = [{"name": f"IMG_{i}.MOV", "file": f"IMG_{i}.MOV", "audio": True} for i in (1, 2)]
    g = ingest.transcribe_all(takes, tmp_path, _args())
    assert g["split"] is False and g["alternating"] is True and g["ratio"] >= 1.35
    assert all(w["voice"] is None for t in takes for w in t["words"])
    text = ingest.summary({"takes": [{**t, "duration": 1, "width": 1080, "height": 1920, "fps": 30, "hdr": False} for t in takes],
                           "pitch": g})
    assert "alternavam palavra a palavra" in text


def test_ingest_two_voices_in_turns_keep_the_split_and_smooth_a_lone_flip(tmp_path, monkeypatch):
    client = [("Oi", 250), ("o", 262), ("computador", 240), ("não", 255), ("liga", 270), ("de", 248), ("novo", 258)]
    ti = [("Tá", 125), ("desde", 131), ("quando", 210), ("ele", 118), ("não", 128), ("liga", 122), ("hoje", 120)]
    _fake_transcription(monkeypatch, [_words(client), _words(ti), _words(client)])
    takes = [{"name": f"IMG_{i}.MOV", "file": f"IMG_{i}.MOV", "audio": True} for i in (1, 2, 3)]
    g = ingest.transcribe_all(takes, tmp_path, _args())
    assert g["split"] is True and g["flips"] == 1 and g["smoothed"] == 1
    assert {w["voice"] for w in takes[0]["words"]} == {"high"}
    assert {w["voice"] for w in takes[1]["words"]} == {"low"}            # "quando" (210 Hz) follows its phrase
    # with the old rule (no coherence limit) the same words still split
    assert ingest.pitch_groups([w["f0"] for t in takes for w in t["words"]])["split"] is True


@pytest.mark.parametrize("shoot", ["irisac-desconto-das-duas", "irisac-5-clientes"])
def test_recorded_one_voice_shoots_are_no_longer_split(shoot):
    import json
    from pathlib import Path
    data = json.loads((Path(__file__).parents[1] / "fixtures" / "pitch_one_voice.json").read_text(encoding="utf-8"))[shoot]
    takes = [[{"f0": f, "start": s, "end": e} for f, s, e in t] for t in data]
    values = [w["f0"] for t in takes for w in t]
    assert ingest.pitch_groups(values)["split"] is True                          # what ingest.json said then
    g = ingest.pitch_groups(values, phrases=[p for t in takes for p in ingest.voiced_phrases(t)])
    assert g["split"] is False and g["alternating"] is True


# ------------------------------------------------------------------ stable paths (Cygana 07/12, item 7)

def _shoot(root, files):
    out = {}
    for rel, data in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        out[rel] = p
    return out


def _doc(paths, with_id=True):
    takes = []
    for rel, p in paths.items():
        t = {"name": rel, "file": str(p), "duration": 1.0}
        if with_id:
            t.update(size=p.stat().st_size, contentId=ingest.media_cache.source_id(p))
        takes.append(t)
    return {"schema": ingest.SCHEMA, "version": 1, "root": "x", "takes": takes}


def test_analyse_records_size_and_content_id(tmp_path, monkeypatch):
    import argparse
    v = _shoot(tmp_path / "brutos", {"IMG_1.MOV": b"take one"})["IMG_1.MOV"]
    monkeypatch.setattr(ingest.media_tools, "probe_source", lambda f: {"audioStart": None, "width": 1080, "height": 1920, "fps": 30.0, "hdr": False})
    monkeypatch.setattr(ingest.media_tools, "ffprobe_json", lambda f: {"format": {"duration": "2.5"}})
    doc = ingest.analyse([v], tmp_path / "brutos", tmp_path, argparse.Namespace(no_sheets=True, no_transcribe=True))
    t = doc["takes"][0]
    assert t["size"] == 8 and t["contentId"] == ingest.media_cache.source_id(v) and t["contentId"].startswith("sha256:")


def test_relocate_finds_moved_raws_by_content_not_by_name(tmp_path):
    old = _shoot(tmp_path / "Originais", {"IMG_1.MOV": b"one" * 10, "IMG_2.MOV": b"two" * 10, "IMG_3.MOV": b"three"})
    doc = _doc(old)
    # reorganised: renamed into sub-folders, and a different file with IMG_2's size and name
    new = _shoot(tmp_path / "IRISAC", {"falas/R1 - conta.MOV": b"one" * 10, "IMG_2.MOV": b"TWO" * 10,
                                        "broll/IMG_2b.MOV": b"two" * 10})
    for p in old.values():
        p.unlink()
    report = ingest.relocate(doc, [tmp_path / "IRISAC"])
    by = {r["take"]: r for r in report}
    assert by["IMG_1.MOV"]["to"] == str(new["falas/R1 - conta.MOV"]) and by["IMG_1.MOV"]["by"] == "hash"
    assert by["IMG_2.MOV"]["to"] == str(new["broll/IMG_2b.MOV"])            # same name, other content: not it
    assert by["IMG_3.MOV"]["to"] is None
    assert [t["name"] for t in doc["takes"]] == ["IMG_1.MOV", "IMG_2.MOV", "IMG_3.MOV"]   # labels kept
    assert doc["takes"][0]["file"] == str(new["falas/R1 - conta.MOV"])


def test_relocate_leaves_existing_paths_and_matches_old_docs_by_unique_name(tmp_path):
    old = _shoot(tmp_path / "a", {"IMG_1.MOV": b"one", "IMG_2.MOV": b"two"})
    doc = _doc(old, with_id=False)
    old["IMG_2.MOV"].unlink()
    new = _shoot(tmp_path / "b", {"x/IMG_2.MOV": b"two", "IMG_1.MOV": b"one"})
    report = ingest.relocate(doc, [tmp_path / "b"])
    assert [(r["take"], r["by"]) for r in report] == [("IMG_2.MOV", "nome")]
    assert doc["takes"][0]["file"] == str(old["IMG_1.MOV"])                   # still there: untouched
    assert doc["takes"][1]["contentId"] == ingest.media_cache.source_id(new["x/IMG_2.MOV"])


def test_cli_relocate_rewrites_ingest_json(tmp_path, capsys):
    import json
    work = tmp_path / "work"
    work.mkdir()
    old = _shoot(tmp_path / "a", {"IMG_1.MOV": b"one", "IMG_2.MOV": b"two"})
    (work / "ingest.json").write_text(json.dumps(_doc(old)), encoding="utf-8")
    for p in old.values():
        p.unlink()
    new = _shoot(tmp_path / "b", {"IMG_1.MOV": b"one"})
    assert ingest.main(["--work", str(work), "--relocate", str(tmp_path / "b")]) == 1     # IMG_2 is gone
    d = json.loads((work / "ingest.json").read_text(encoding="utf-8"))
    assert d["takes"][0]["file"] == str(new["IMG_1.MOV"]) and d["root"] == str(tmp_path / "b")
    assert "pelo hash" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        ingest.main([str(tmp_path / "b"), "--work", str(work), "--relocate", str(tmp_path / "b")])


def test_paperedit_finds_an_ingest_take_by_content_after_the_move(tmp_path):
    import paperedit
    old = _shoot(tmp_path / "a", {"IMG_1.MOV": b"one"})["IMG_1.MOV"]
    cid = ingest.media_cache.source_id(old)
    old.unlink()
    moved = _shoot(tmp_path / "b", {"R1.MOV": b"one"})["R1.MOV"]
    data = {"speech": True, "words": [{"text": "oi"}]}
    ev = paperedit.Evidence(ingest={old.resolve(): data}, ingest_names={"img_1.mov": [old.resolve()]},
                            ingest_cids={cid: old.resolve()})
    assert ev.ingest_take(moved) is data
    assert ev.ingest_take(_shoot(tmp_path / "c", {"R2.MOV": b"two"})["R2.MOV"]) is None
