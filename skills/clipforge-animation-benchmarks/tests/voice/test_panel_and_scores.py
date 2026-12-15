import csv
import json
from collections import Counter
from pathlib import Path

import pytest

import aggregate_scores
import build_panel
import corpus

SOURCE = json.loads((Path(corpus.__file__).parent / "corpus_sentences.json").read_text(encoding="utf-8"))
SENTENCES = corpus.build(SOURCE)["sentences"]
SEEDS = (1, 2, 3)


def full_availability(voices, sentence_ids):
    return {(voice, sentence, seed): {"key": f"{voice}|{sentence}|s{seed}", "rawFile": f"{voice}-{sentence}-{seed}.wav"}
            for voice in voices for sentence in sentence_ids for seed in SEEDS}


def test_selection_is_balanced_and_deterministic():
    chosen = build_panel.select_sentences(SENTENCES, "pt-BR", 7)
    assert chosen == build_panel.select_sentences(SENTENCES, "pt-BR", 7)
    categories = Counter(next(item["category"] for item in SENTENCES if item["id"] == sentence) for sentence in chosen)
    assert dict(categories) == build_panel.PANEL_COMPOSITION
    assert all(sentence.startswith("pt-") for sentence in chosen)


def test_each_voice_appears_once_per_sentence_with_rotating_seeds():
    voices = ["a", "b", "c", "d"]
    sentences = build_panel.select_sentences(SENTENCES, "en", 3)
    clips, missing = build_panel.assign_clips(sentences, voices, full_availability(voices, sentences), SEEDS, 3)
    assert not missing and len(clips) == len(voices) * len(sentences)
    assert Counter((clip["voice"], clip["sentence"]) for clip in clips) == Counter({(v, s): 1 for v in voices for s in sentences})
    for voice in voices:
        seeds = Counter(clip["seed"] for clip in clips if clip["voice"] == voice)
        assert max(seeds.values()) - min(seeds.values()) <= 1
    assert len({clip["clipId"] for clip in clips}) == len(clips)
    # Shuffled: the key is not grouped by voice.
    assert [clip["voice"] for clip in clips] != sorted(clip["voice"] for clip in clips)


def test_missing_clips_fall_back_to_other_seeds_or_are_reported():
    sentences = ["en-n01", "en-n02"]
    available = {("a", "en-n01", 3): {"key": "k", "rawFile": "f"}}
    clips, missing = build_panel.assign_clips(sentences, ["a"], available, SEEDS, 1)
    assert [(clip["sentence"], clip["seed"]) for clip in clips] == [("en-n01", 3)]
    assert missing == [{"voice": "a", "sentence": "en-n02"}]


def test_page_payload_reveals_no_voice_identity():
    voices = ["qwen-ryan", "kokoro-af_heart"]
    sentences = build_panel.select_sentences(SENTENCES, "en", 5)
    clips, _ = build_panel.assign_clips(sentences, voices, full_availability(voices, sentences), SEEDS, 5)
    identifier = build_panel.panel_id(clips)
    payload = json.dumps(build_panel.page_payload("en", identifier, sentences, {s["id"]: s["text"] for s in SENTENCES}, clips))
    for secret in ("qwen", "kokoro", "ryan", "heart", "s1", ".wav", "en-n"):
        assert secret not in payload.lower()
    template = (Path(build_panel.__file__).parent / "panel_template.html").read_text(encoding="utf-8")
    assert "http://" not in template and "https://" not in template and "panel-key" in template


def key_and_cards():
    key = {"panelId": "p1", "language": "pt-BR", "clips": [
        {"clipId": "c1", "voice": "kokoro-pm_alex", "system": "kokoro-82m", "kind": "anchor"},
        {"clipId": "c2", "voice": "kokoro-pf_dora", "system": "kokoro-82m", "kind": "anchor"},
        {"clipId": "c3", "voice": "qwen-design-pt", "system": "qwen3-tts-1.7b", "kind": "design"},
        {"clipId": "c4", "voice": "piper-faber", "system": "piper-pt_BR-faber-medium", "kind": "anchor"},
    ]}

    def card(name, native, scores):
        return {"panelId": "p1", "language": "pt-BR", "listener": name, "nativeSpeaker": native,
                "scores": [{"clipId": clip, "naturalness": n, "expressiveness": e, "pronunciation": p} for clip, (n, e, p) in scores.items()]}

    cards = [card("Ana", True, {"c1": (2, 2, 3), "c2": (3, 3, 3), "c3": (4, 4, 4), "c4": (1, 1, 2)}),
             card("Bia", True, {"c1": (2, 2, 2), "c2": (3, 2, 4), "c3": (4, 3, 5), "c4": (1, 2, 1)}),
             card("Caio", True, {"c1": (3, 3, 3), "c2": (3, 3, 3), "c3": (5, 4, 4), "c4": (2, 1, 1)}),
             card("Visitante", False, {"c1": (5, 5, 5), "c2": (5, 5, 5), "c3": (1, 1, 1), "c4": (5, 5, 5)})]
    return key, cards


def test_aggregate_ranks_against_best_kokoro_and_excludes_non_native():
    key, cards = key_and_cards()
    for card in cards:
        assert aggregate_scores.validate(card, key) == []
    result = aggregate_scores.aggregate(key, cards)
    rows = {row["voice"]: row for row in result["voices"]}
    assert result["listeners"] == ["Ana", "Bia", "Caio"] and result["excludedNonNative"] == ["Visitante"]
    assert result["enoughListeners"]
    assert result["bestKokoroOverall"] == pytest.approx(rows["kokoro-pf_dora"]["overall"])
    assert rows["qwen-design-pt"]["deltaVsBestKokoro"] == pytest.approx(rows["qwen-design-pt"]["overall"] - rows["kokoro-pf_dora"]["overall"])
    assert rows["qwen-design-pt"]["humanOk"] is True and rows["kokoro-pm_alex"]["humanOk"] is None
    assert result["voices"][0]["voice"] == "qwen-design-pt"
    with_visitor = aggregate_scores.aggregate(key, cards, include_non_native=True)
    assert len(with_visitor["listeners"]) == 4


def test_objective_metrics_complete_the_criterion():
    key, cards = key_and_cards()
    result = aggregate_scores.aggregate(key, cards)
    metrics = {"voices": [{"voice": "qwen-design-pt", "asr": {"wer": 0.02}, "rtfWarmAggregate": 1.4,
                           "objective": {"werOk": True, "rtfOk": False}}]}
    aggregate_scores.attach_objective(result, metrics)
    row = next(row for row in result["voices"] if row["voice"] == "qwen-design-pt")
    assert row["passesCriterion"] is False


def test_rejects_foreign_panels_unknown_clips_and_bad_scores():
    key, cards = key_and_cards()
    with pytest.raises(ValueError, match="belongs to panel"):
        aggregate_scores.validate({**cards[0], "panelId": "other"}, key)
    with pytest.raises(ValueError, match="Unknown clip"):
        aggregate_scores.validate({**cards[0], "scores": [{"clipId": "zz", "naturalness": 3}]}, key)
    with pytest.raises(ValueError, match="out of range"):
        aggregate_scores.validate({**cards[0], "scores": [{"clipId": "c1", "naturalness": 7}]}, key)
    duplicated = [cards[0], {**cards[1], "listener": "Ana"}]
    with pytest.raises(ValueError, match="share a listener"):
        aggregate_scores.aggregate(key, duplicated)


def test_incomplete_scorecard_is_a_warning():
    key, cards = key_and_cards()
    partial = {**cards[0], "scores": cards[0]["scores"][:2]}
    assert aggregate_scores.validate(partial, key) == ["Ana: 2/4 clips fully rated"]


def test_csv_scorecards_round_trip(tmp_path):
    path = tmp_path / "scorecard-pt-BR-Ana.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["panelId", "language", "listener", "nativeSpeaker", "clipId", "sentence", "naturalness", "expressiveness", "pronunciation", "note"])
        writer.writerow(["p1", "pt-BR", "Ana", "true", "c3", "F1", "4", "5", "3", "pulou uma palavra"])
        writer.writerow(["p1", "pt-BR", "Ana", "true", "c1", "F1", "2", "", "3", ""])
    card = aggregate_scores.read_scorecard(path)
    assert card["nativeSpeaker"] is True and card["listener"] == "Ana"
    assert card["scores"][0] == {"clipId": "c3", "naturalness": 4, "expressiveness": 5, "pronunciation": 3, "note": "pulou uma palavra"}
    assert card["scores"][1]["expressiveness"] is None
