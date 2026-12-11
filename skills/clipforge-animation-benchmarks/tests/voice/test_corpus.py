import copy
import json
from pathlib import Path

import pytest

import bench_common
import corpus

SOURCE = json.loads((Path(corpus.__file__).parent / "corpus_sentences.json").read_text(encoding="utf-8"))


def test_source_builds_a_valid_corpus_with_stable_hash():
    first, second = corpus.build(SOURCE), corpus.build(copy.deepcopy(SOURCE))
    assert first["sha256"] == second["sha256"]
    assert len(first["sentences"]) == 60
    for language in corpus.LANGUAGES:
        assert sum(1 for item in first["sentences"] if item["lang"] == language) == 30


def test_numbers_sentences_keep_raw_and_normalized_text():
    built = {item["id"]: item for item in corpus.build(SOURCE)["sentences"]}
    assert "R$ 1.299,90" in built["pt-x02"]["raw"]
    assert built["pt-x02"]["text"].startswith("O primeiro modelo custava mil duzentos e noventa e nove reais")
    assert "gê pê u" in built["pt-x04"]["text"] and "GPU" in built["pt-x04"]["reference"]


def test_hash_changes_when_a_sentence_changes(tmp_path):
    changed = copy.deepcopy(SOURCE)
    changed["sentences"][0]["raw"] += " Sim."
    assert corpus.build(changed)["sha256"] != corpus.build(SOURCE)["sha256"]


def test_load_rejects_tampered_corpus(tmp_path):
    built = corpus.build(SOURCE)
    path = tmp_path / "corpus.json"
    built["sentences"][0]["text"] = "Outro texto."
    path.write_text(json.dumps(built), encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        corpus.load(path)


@pytest.mark.parametrize("mutate, message", [
    (lambda s: s["sentences"].pop(0), "composition"),
    (lambda s: s["sentences"][25].update(raw="Curto demais"), "3-8 words"),
    (lambda s: s["sentences"][25].update(raw="Um gancho com muitas palavras demais para caber aqui."), "3-8 words"),
    (lambda s: s["sentences"][1].update(id=s["sentences"][0]["id"]), "Duplicate"),
    (lambda s: s["sentences"][20].update(raw="Frase longa curta."), "Long sentence"),
])
def test_validation_rejects_bad_compositions(mutate, message):
    source = copy.deepcopy(SOURCE)
    mutate(source)
    with pytest.raises(ValueError, match=message):
        corpus.build(source)


def test_validation_rejects_unnormalized_tts_text():
    built = corpus.build(SOURCE)
    built["sentences"][0]["text"] = "Custou 5 reais."
    with pytest.raises(ValueError, match="Unnormalized"):
        corpus.validate_sentences(built["sentences"])


def test_determinism_probe_covers_three_categories_per_language():
    sentences = corpus.build(SOURCE)["sentences"]
    assert bench_common.determinism_sentences(sentences, "pt-BR") == ["pt-n01", "pt-x01", "pt-h01"]
    assert bench_common.determinism_sentences(sentences, "en") == ["en-n01", "en-x01", "en-h01"]
