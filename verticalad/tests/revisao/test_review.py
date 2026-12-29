"""review.py: caption comparison with elisions, listening-queue ids and decisions, cut-edge and
cover heuristics, and the black-frame / late-overlay detection on small synthetic media.
No Whisper here: the voice check is split into pure functions that are tested directly."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import review  # noqa: E402

T = review.norm_tokens


# ---------------------------------------------------------------- elisions / comparison

@pytest.mark.parametrize("expected,heard", [
    ("vai para|a pessoa", "vai pra pessoa"),            # Cygana R5
    ("É essa *decisão|que a gente", "É essa a decisão que a gente"),   # Cygana R6
    ("quando você|usa *assim?", "quando você usa sim?"),  # Shiva R1
    ("a Pixel|vai dar|pra você", "a Pixel vai dar para você"),         # Pixel R4
    ("isso está certo", "isso tá certo"),
])
def test_known_elisions_are_not_caption_problems(expected, heard):
    cmp = review.compare_take(T(expected), T(heard))
    assert cmp["diffs"], "the texts differ, so the listening queue must get an item"
    assert {d["kind"] for d in cmp["diffs"]} == {"elision"}
    assert cmp["similarityElided"] == 1.0


@pytest.mark.parametrize("expected,heard", [
    ("Agenda uma visita técnica", "Agenda uma visita grátis"),
    ("pelo WhatsApp da bio", "pelo WhatsApp da Vue"),
    ("é essa decisão", "é essa sim decisão"),           # "sim" alone is not the "usa sim" elision
])
def test_real_word_changes_stay_caption_divergences(expected, heard):
    cmp = review.compare_take(T(expected), T(heard))
    assert [d["kind"] for d in cmp["diffs"]] == ["caption"]


def test_elision_limit_on_function_words():
    # three short words missing is a dropped phrase, not an elision
    assert not review.is_elision(T("vai para a pessoa de um"), T("vai pessoa"))
    assert review.is_elision(T("vai para a pessoa"), T("vai pessoa"))


def test_diff_spans_carry_one_word_of_context():
    cmp = review.compare_take(T("É essa decisão que"), T("É essa a decisão que"))
    (d,) = cmp["diffs"]
    exp, heard = T("É essa decisão que"), T("É essa a decisão que")
    assert exp[d["e"][0]:d["e"][1]] == ["essa", "decisão"]
    assert heard[d["h"][0]:d["h"][1]] == ["essa", "a", "decisão"]


def test_wrong_take_fails_the_similarity_criterion():
    cmp = review.compare_take(T("Seu fluxo de pedidos funciona bem?"), T("o que acontece quando ele vem fora da regra"))
    assert cmp["similarityElided"] < review.TAKE_SIMILARITY_MIN


def test_identical_texts_have_no_diffs():
    cmp = review.compare_take(T("Conta pra *Cygana|no *WhatsApp|da bio."), T("Conta pra Cygana no WhatsApp da bio"))
    assert cmp["diffs"] == [] and cmp["similarity"] == 1.0


def test_words_in_take_keeps_an_early_first_word_and_drops_neighbour_syllables():
    ws = [{"text": "padrão", "start": 9.95, "end": 10.03},     # previous take, inside the pad
          {"text": "Se", "start": 10.35, "end": 10.76},        # Whisper starts it 0.3 s early
          {"text": "tem", "start": 10.76, "end": 10.95},
          {"text": "vai", "start": 12.47, "end": 12.60}]       # next take
    assert [w["text"] for w in review.words_in_take(ws, 10.67, 12.50)] == ["Se", "tem"]


# ---------------------------------------------------------------- ids and decisions

def _item(kind, take, start, expected="a", heard="b"):
    return {"kind": kind, "take": take, "start": start, "end": start + 1, "expected": expected, "heard": heard, "note": ""}


def test_ids_are_ordered_per_take_and_kind_and_stable():
    items = [_item("caption", "R2", 9.0), _item("elision", "R6", 21.3), _item("caption", "R2", 8.0),
             _item("cut-edge", "R4", 12.0), _item("cover", None, 2.0)]
    ids = {(it["take"], it["start"]): it["id"] for it in review.assign_ids([dict(i) for i in items])}
    assert ids[("R2", 8.0)] == "R2:caption:0" and ids[("R2", 9.0)] == "R2:caption:1"
    assert ids[("R6", 21.3)] == "R6:elision:0"
    assert ids[("R4", 12.0)] == "R4:cut-edge:0"
    assert ids[(None, 2.0)] == "_:cover:0"
    again = {(it["take"], it["start"]): it["id"] for it in review.assign_ids([dict(i) for i in reversed(items)])}
    assert again == ids


def _decisions(*decs):
    return {"schema": "clipforge.listening-decisions", "version": 1, "decisions": list(decs)}


def test_confirmed_resolves_only_with_the_same_texts():
    items = review.assign_ids([_item("elision", "R6", 21.3, "É essa decisão", "É essa a decisão")])
    decs = review.validate_decisions(_decisions({"itemId": "R6:elision:0", "decision": "confirmed", "caption": None,
                                                 "expected": "É essa decisão", "heard": "É essa a decisão"}))
    assert review.apply_decisions(items, decs, {})[0]["resolved"] is True
    items[0]["heard"] = "É essa sim decisão"          # the audio changed after the decision
    assert review.apply_decisions(items, decs, {})[0]["resolved"] is False


def test_last_decision_per_item_wins():
    items = review.assign_ids([_item("caption", "R5", 10.0, "vai para", "vai pro")])
    decs = review.validate_decisions(_decisions(
        {"itemId": "R5:caption:0", "decision": "confirmed", "expected": "vai para", "heard": "vai pro"},
        {"itemId": "R5:caption:0", "decision": "replace-caption", "caption": "vai pro",
         "expected": "vai para", "heard": "vai pro"}))
    assert review.apply_decisions(items, decs, {"R5": "vai para|a pessoa"})[0]["resolved"] is False
    assert review.apply_decisions(items, decs, {"R5": "vai *pro|a pessoa"})[0]["resolved"] is True


def test_replace_caption_does_not_leak_to_a_renumbered_item():
    # Revision 1: two divergences in R5; the human replaces the caption of the first one.
    first = _item("caption", "R5", 10.0, "vai para", "vai pro")
    second = _item("caption", "R5", 14.0, "a gente faz", "a gente fez")
    items = review.assign_ids([dict(first), dict(second)])
    assert [it["id"] for it in items] == ["R5:caption:0", "R5:caption:1"]
    decs = review.validate_decisions(_decisions(
        {"itemId": "R5:caption:0", "decision": "replace-caption", "caption": "vai pro",
         "expected": "vai para", "heard": "vai pro"}))
    take_texts = {"R5": "vai *pro|a pessoa|a gente faz"}
    # Revision 2: the fixed divergence is gone, so the never-heard second item is renumbered to
    # R5:caption:0. The new caption is in edit.json, but this item is not the one the human heard.
    items = review.assign_ids([dict(second)])
    assert items[0]["id"] == "R5:caption:0"
    assert review.apply_decisions(items, decs, take_texts)[0]["resolved"] is False
    # The decided item itself (same expected/heard) is resolved once the caption is in the take.
    items = review.assign_ids([dict(first), dict(second)])
    out = review.apply_decisions(items, decs, take_texts)
    assert [it["resolved"] for it in out] == [True, False]
    # ...and not before the re-render put the new caption there.
    assert review.apply_decisions(items, decs, {"R5": "vai para|a pessoa|a gente faz"})[0]["resolved"] is False


def test_cover_items_without_take_use_any_take_text():
    items = review.assign_ids([_item("cover", None, 2.4)])
    decs = review.validate_decisions(_decisions({"itemId": "_:cover:0", "decision": "replace-caption", "caption": "usa assim",
                                                 "expected": "a", "heard": "b"}))
    assert review.apply_decisions(items, decs, {"R1": "Seu notebook|usa *assim?"})[0]["resolved"] is True


@pytest.mark.parametrize("doc", [
    {"schema": "clipforge.listening-decisions", "version": 2, "decisions": []},
    {"schema": "other", "version": 1, "decisions": []},
    {"schema": "clipforge.listening-decisions", "version": 1, "decisions": {}},
    {"schema": "clipforge.listening-decisions", "version": 1, "decisions": [{"itemId": "", "decision": "confirmed"}]},
    {"schema": "clipforge.listening-decisions", "version": 1, "decisions": [{"itemId": "R1:caption:0", "decision": "maybe"}]},
    {"schema": "clipforge.listening-decisions", "version": 1, "decisions": [{"itemId": "R1:caption:0", "decision": "replace-caption", "caption": " "}]},
    {"schema": "clipforge.listening-decisions", "version": 1, "decisions": [{"itemId": "R1:caption:0", "decision": "replace-caption", "caption": "x" * 121}]},
])
def test_invalid_decisions_are_rejected(doc):
    with pytest.raises(ValueError):
        review.validate_decisions(doc)


# ---------------------------------------------------------------- cut edges and cover

def test_edge_offscreen_finds_dictation_and_ignores_presenter_breath_and_noise():
    #               ... before the take ...    | take (5..7) |  after the take ...
    env = np.array([-60, -38, -37, -60, -60, -20, -20, -20, -60, -36, -35, -34, -60], float)
    # cuts at 5 (start) and 8 (end); floor -45, presenter threshold -29
    assert review.edge_offscreen(env, 5, "start", -45, -29) == (0.1, -37.0)
    assert review.edge_offscreen(env, 8, "end", -45, -29) == (0.05, -36.0)
    breath = np.array([-60, -60, -60, -40, -20, -20, -20, -42, -60, -60, -60], float)   # one quiet step
    assert review.edge_offscreen(breath, 4, "start", -45, -29) is None
    assert review.edge_offscreen(breath, 7, "end", -45, -29) is None
    late = np.array([-20, -20, -60, -60, -60, -60, -38, -38], float)   # run starts 0.20 s after the cut
    assert review.edge_offscreen(late, 2, "end", -45, -29) == (0.2, -38.0)
    loud_next = np.array([-60, -20, -20, -20, -22, -21, -60], float)        # presenter keeps talking
    assert review.edge_offscreen(loud_next, 4, "end", -45, -29) is None
    quiet = np.full(12, -50.0)                                               # room noise only
    assert review.edge_offscreen(quiet, 6, "end", -45, -29) is None


def _off(text, start, end, speaker="offscreen", db=-37.0):
    return {"text": text, "start": start, "end": end, "db": db, "speaker": speaker}


def test_edge_offscreen_words_looks_only_outside_the_cut():
    words = [_off("dita", 4.0, 4.9), _off("fala", 5.1, 7.9, "presenter", -20.0), _off("repete", 8.2, 8.8)]
    gap, w = review.edge_offscreen_words(words, 5.0, "start")
    assert (gap, w["text"]) == (0.1, "dita")
    gap, w = review.edge_offscreen_words(words, 8.0, "end")
    assert (gap, w["text"]) == (0.2, "repete")
    assert review.edge_offscreen_words(words, 7.9, "end") is None                # 0.30 s away
    assert review.edge_offscreen_words(words, 8.5, "end")[0] == 0.0              # the cut runs through it
    assert review.edge_voice(words, 5.0, "end") == "fala" and review.edge_voice(words, 8.0, "end") is None


def _edge_case(tmp_path, monkeypatch, env, words, **smap):
    """check_cut_edges of ONE take 3.0-6.0 s of a raw whose 50 ms envelope is `env` (from 0 s)."""
    raw = tmp_path / "raw.MOV"
    raw.write_bytes(b"raw")
    work = tmp_path / "build"
    (work / "review").mkdir(parents=True)
    if words is not None:
        doc = {"schema": "clipforge.speaker-map", "version": 1, "source": str(raw), "words": words, **smap}
        (tmp_path / "speakers.json").write_text(json.dumps(doc), encoding="utf-8")
    take = SimpleNamespace(id="R4", audio="voice", source_path=raw, start=3.0, end=6.0, out=0.0, out_end=3.0)
    ed = SimpleNamespace(takes=[take], path=tmp_path / "edit.json", data={})
    monkeypatch.setattr("audio.base.gravacao.extract_wav", lambda *a, **k: None)
    monkeypatch.setattr("audio.base.gravacao.read_wav", lambda p: (None, 16000))
    monkeypatch.setattr("audio.analisar.nivel.envelope", lambda a, sr, step: np.array(env, float))
    items, report = [], {}
    review.check_cut_edges(ed, work / "review", items, report)
    return items, report


def _env(after):
    """9 s in 50 ms steps: room at -60, the presenter at -20 in 3.0-5.9 s, `after` dB in 6.1-6.6 s."""
    env = np.full(180, -60.0)
    env[60:118] = -20.0
    env[122:132] = after
    return env


SAID = [{"text": "cama.", "start": 5.4, "end": 5.9, "db": -20.0, "speaker": "presenter"}]
DICTATED = [{"text": "Agora", "start": 6.1, "end": 6.6, "db": -37.0, "speaker": "offscreen"}]


def test_cut_edge_without_a_map_is_the_energy_alone(tmp_path, monkeypatch):
    items, report = _edge_case(tmp_path, monkeypatch, _env(-37.0), None)
    assert len(items) == 1 and "speakers.json" not in items[0]["note"]
    assert report["cutEdgeEvidence"] == {"energy": 1, "speakers": 0, "both": 0, "maps": []}


def test_cut_edge_agreement_and_disagreement_name_both_reasons(tmp_path, monkeypatch):
    (tmp_path / "a").mkdir()
    items, report = _edge_case(tmp_path / "a", monkeypatch, _env(-37.0), SAID + DICTATED)
    assert report["cutEdgeEvidence"]["both"] == 1 and "«Agora»" in items[0]["note"] and "discordam" not in items[0]["note"]
    # Shiva 001 R4 end: the energy alone cannot see a dictated word as loud as the presenter
    (tmp_path / "b").mkdir()
    items, report = _edge_case(tmp_path / "b", monkeypatch, _env(-20.0), SAID + DICTATED)
    assert report["cutEdgeEvidence"]["speakers"] == 1
    assert "discordam" in items[0]["note"] and "nenhuma voz abaixo" in items[0]["note"]
    # and a breath the map does not know: still listened to, with what the map says
    (tmp_path / "c").mkdir()
    items, report = _edge_case(tmp_path / "c", monkeypatch, _env(-37.0), SAID)
    assert report["cutEdgeEvidence"]["energy"] == 1 and "ninguém fala ali" in items[0]["note"]


def test_cut_edge_ignores_a_map_of_another_window(tmp_path, monkeypatch):
    items, report = _edge_case(tmp_path, monkeypatch, _env(-60.0), SAID + DICTATED, window={"start": 0.0, "end": 5.0})
    assert items == [] and len(report["cutEdgeEvidence"]["maps"]) == 1


def test_a_cut_that_goes_on_in_the_next_take_is_not_a_cut_edge(tmp_path, monkeypatch):
    """Two takes of the same recording, one ending where the other starts, are one speech (AtomX M1 -> M2): only the outer sides are heard."""
    raw, other = tmp_path / "raw.MOV", tmp_path / "other.MOV"
    for file in (raw, other):
        file.write_bytes(b"raw")
    monkeypatch.setattr("audio.base.gravacao.extract_wav", lambda *a, **k: None)
    monkeypatch.setattr("audio.base.gravacao.read_wav", lambda path: (None, 16000))
    monkeypatch.setattr("audio.analisar.nivel.envelope", lambda a, sr, step: np.full(180, -30.0))
    monkeypatch.setattr(review, "edge_offscreen", lambda env, cut, side, floor, threshold: (0.1, -37.0))      # a voice beside every cut

    def sides(second_start: float, second=raw) -> list[tuple[str, str]]:
        takes = [SimpleNamespace(id=name, audio="voice", source_path=source, start=start, end=start + 3.0, out=0.0, out_end=3.0)
                 for name, source, start in (("M1", raw, 3.0), ("M2", second, second_start))]
        items = []
        review.check_cut_edges(SimpleNamespace(takes=takes, path=tmp_path / "edit.json", data={}), tmp_path / "build" / "review", items, {})
        return [(item["take"], "start" if "antes do início" in item["heard"] else "end") for item in items]

    assert sides(6.0) == [("M1", "start"), ("M2", "end")]
    apart = [("M1", "start"), ("M1", "end"), ("M2", "start"), ("M2", "end")]
    assert sides(6.5) == apart                              # a piece was left out between them
    assert sides(6.0, other) == apart                       # the same second, in another recording


def test_cover_motion_needs_change_on_both_sides():
    still = np.zeros((5, 8, 8, 3), np.float32)
    fading = still.copy()
    for i in range(5):
        fading[i, :4] = 0.2 * i                       # half the picture fades in, frame by frame
    b, a = review.motion_at(fading, 2)
    assert review.cover_animating(b, a, 0.004)
    settled = fading.copy(); settled[2:] = settled[2]  # animation finished at frame 2
    assert not review.cover_animating(*review.motion_at(settled, 2), 0.004)
    assert not review.cover_animating(*review.motion_at(still, 2), 0.004)


# ---------------------------------------------------------------- composition, numpy

def _scene(n=30, h=24, w=12, seed=1):
    rng = np.random.default_rng(seed)
    base = rng.uniform(0.2, 0.8, (n, h, w, 3)).astype(np.float32)
    ov = np.zeros((n, h, w, 4), np.float32)
    for i in range(n):
        y = (i * 3) % (h - 6)
        ov[i, y:y + 6, 2:10] = (1.0, 1.0, 1.0, 1.0)  # an opaque card moving every frame
    return base, ov


def test_overlay_sync_on_time_late_and_repeat_skip():
    base, ovp = _scene()
    n = len(base)
    on_time = np.stack([review.composite(base[i], ovp[i]) for i in range(n)])
    assert review.overlay_sync(on_time, base, ovp)["desync"] == []
    late = np.stack([review.composite(base[i], ovp[max(i - 1, 0)]) for i in range(n)])
    r = review.overlay_sync(late, base, ovp)
    assert r["late"] == list(range(1, n)) and r["early"] == []
    # AtomX 001 at an rgb24->rgba switch: overlay frame 10 shown twice, then 13 shown at 12 (hold + skip)
    shown = list(range(n)); shown[11] = 10; shown[12] = 13
    stutter = np.stack([review.composite(base[i], ovp[shown[i]]) for i in range(n)])
    r = review.overlay_sync(stutter, base, ovp)
    assert r["desync"] == [{"frame": 11, "offset": -1}, {"frame": 12, "offset": 1}]
    assert review.overlay_sync(stutter, base, ovp, skip={11, 12})["desync"] == []


def test_overlay_sync_ignores_a_darkened_fade():
    # Shiva Labs intro: a full-screen card fading out over a dark plate; the encoder shifts the
    # level down a little, which must not make the next (more faded) overlay frame look right
    n, h, w = 12, 24, 12
    base = np.full((n, h, w, 3), 0.2, np.float32)
    ovp = np.zeros((n, h, w, 4), np.float32)
    for i in range(n):
        a = 1.0 - i / n
        ovp[i, ..., 3] = a
        ovp[i, 4:20, 2:10, :3] = 0.6 * a              # premultiplied card on the dark plate
        ovp[i, :4, :, :3] = 0.1 * a
    out = np.stack([review.composite(base[i], ovp[i]) - 0.03 for i in range(n)])
    assert review.overlay_sync(out, base, ovp)["desync"] == []


def test_black_frame_only_where_a_picture_was_expected():
    out_mean = [0.5, 0.0, 0.0, 0.5]
    expected_mean = [0.5, 0.5, 0.0, 0.5]   # frame 2 is a black plate with a transparent overlay
    assert review.black_frames(out_mean, expected_mean) == [1]


# ---------------------------------------------------------------- composition, real ffmpeg

pytestmark_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not on PATH")


def _ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def _write_overlay(folder: Path, n: int, w: int, h: int, shift: int = 0):
    folder.mkdir()
    frames = np.zeros((n, h, w, 4), np.uint8)
    for i in range(n):
        j = max(i - shift, 0)
        y = (j * 16) % (h - 64)
        frames[i, y:y + 64, 40:180] = (255, 255, 255, 255)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-r", "30",
                    "-i", "-", "-start_number", "0", str(folder / "o_%04d.png")], input=frames.tobytes(), check=True)


@pytestmark_ffmpeg
def test_detects_black_frame_and_late_overlay_in_composed_media(tmp_path):
    n, w, h = 24, 216, 384
    base = tmp_path / "base.mp4"
    _ff("-f", "lavfi", "-i", f"testsrc2=s={w}x{h}:r=30", "-frames:v", str(n), "-pix_fmt", "yuv420p", str(base))
    _write_overlay(tmp_path / "ov", n, w, h)
    _write_overlay(tmp_path / "ov_late", n, w, h, shift=1)

    def compose(ov: Path, out: Path, extra=""):
        _ff("-i", str(base), "-framerate", "30", "-start_number", "0", "-i", str(ov / "o_%04d.png"), "-filter_complex",
            f"[1]format=rgba[o];[0][o]overlay=format=auto{extra},format=yuv420p", "-frames:v", str(n),
            "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(out))

    good, late, black = tmp_path / "good.mp4", tmp_path / "late.mp4", tmp_path / "black.mp4"
    compose(tmp_path / "ov", good)
    compose(tmp_path / "ov_late", late)
    compose(tmp_path / "ov", black, ",drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:enable='eq(n,12)'")

    ovp = review.premultiplied(review.decode_overlay(tmp_path / "ov", 30, n))
    b = review.decode_small(["-i", str(base)], 3).astype(np.float32) / 255

    def analyse(path):
        out = review.decode_small(["-i", str(path)], 3).astype(np.float32) / 255
        exp = [float(review.composite(b[i], ovp[i]).mean()) for i in range(n)]
        blk = review.black_frames(out.reshape(n, -1).mean(1), exp)
        return blk, review.overlay_sync(out, b, ovp, set(blk))

    blk, sync = analyse(good)
    assert blk == [] and sync["desync"] == []
    blk, sync = analyse(late)
    assert blk == [] and sync["late"] == list(range(1, n))
    blk, sync = analyse(black)
    assert blk == [12] and sync["desync"] == []


@pytestmark_ffmpeg
def test_decode_overlay_rejects_a_short_sequence(tmp_path):
    _write_overlay(tmp_path / "ov", 5, 216, 384)
    with pytest.raises(RuntimeError):
        review.decode_overlay(tmp_path / "ov", 30, 6)


@pytestmark_ffmpeg
def test_png_format_switches(tmp_path):
    ov = tmp_path / "ov"; ov.mkdir()
    for i, fmt in enumerate(["rgb24", "rgb24", "rgba", "rgba", "rgb24"]):
        _ff("-f", "lavfi", "-i", "color=c=red:s=8x8", "-frames:v", "1", "-pix_fmt", fmt, str(ov / f"o_{i:04d}.png"))
    assert review.png_color_type(ov / "o_0000.png") == "rgb24"
    assert review.format_switches(ov, 5) == [2, 4]
    (tmp_path / "x.png").write_bytes(b"not a png at all, really not")
    with pytest.raises(ValueError):
        review.png_color_type(tmp_path / "x.png")
