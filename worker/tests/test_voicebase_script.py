"""Roteiro de gravação da voz: cobertura de sons, numeração, teste reservado e geração."""
import csv
import json

import pytest

from voicebase_fixtures import FOREIGN, RICH, coverage, script, script_gen


def test_valid_synthetic_script_has_no_problems():
    assert coverage.validate(script()) == []


def test_a_missing_sound_is_reported_by_name():
    without_lh = RICH.replace("milho", "mimo")
    problems = coverage.missing_sounds(coverage.sound_counts([without_lh] * 6))
    assert any("(lh)" in problem for problem in problems)
    assert not any("(nh)" in problem for problem in problems)


def test_foreign_words_do_not_count_as_portuguese_sounds():
    # «switch» tem «ch» escrito, mas não prova o som de «ch» em português.
    assert coverage.sound_counts(["switch switch"], ["switch"])["ch"] == 0
    assert coverage.sound_counts(["chuva"], ["switch"])["ch"] == 1


def test_test_sentences_do_not_cover_sounds():
    document = script()
    for reference in document["references"]:
        reference["text"] = reference["text"].replace("milho", "mimo")
    next(item for item in document["sentences"] if item.get("test"))["text"] = "Uma frase de teste com milho."
    assert any("(lh)" in problem for problem in coverage.validate(document))


@pytest.mark.parametrize("term, text, expected", [
    ("rack", "O rack fica ali.", "inicio"),
    ("rack", "A luz do rack apagou de novo ontem.", "meio"),
    ("rack", "Nada em cima do rack.", "fim"),
    ("data center", "Olhe o nosso data center.", "fim"),
    ("rack", "Sem a palavra.", None),
])
def test_foreign_position(term, text, expected):
    assert coverage.position_of(text, term) == expected


def _problems(change) -> str:
    document = script()
    change(document)
    return "\n".join(coverage.validate_structure(document))


def test_numbering_counts_and_text_rules_are_enforced():
    assert "numeração" in _problems(lambda d: d["sentences"][3].update(id="neutro-40"))
    assert "id repetido" in _problems(lambda d: d["sentences"][3].update(id="neutro-01"))
    assert "frases de teste, esperado 20" in _problems(lambda d: d["sentences"][5].pop("test"))
    assert "por extenso" in _problems(lambda d: d["sentences"][20].update(text="São 3 cabos."))
    assert "reticências" in _problems(lambda d: d["sentences"][20].update(text="Espere um pouco..."))
    assert "texto repetido" in _problems(lambda d: d["sentences"][20].update(text=d["sentences"][21]["text"]))
    assert "leitura forte" in _problems(lambda d: d["sentences"][5].update(strong=True))
    assert "estrangeirismos" in _problems(lambda d: d["foreignWords"].pop())


def test_emphasis_and_question_styles_are_checked():
    def enfase(document):
        next(i for i in document["sentences"] if i["id"] == "enfase-20")["text"] = "Sem marca nenhuma."

    def pergunta(document):
        next(i for i in document["sentences"] if i["id"] == "pergunta-20")["text"] = "Não pergunta nada."

    assert "asteriscos" in _problems(enfase)
    assert "precisa de pergunta" in _problems(pergunta)


def test_generator_writes_script_texts_and_evaluation_document(tmp_path):
    source = tmp_path / "frases.json"
    source.write_text(json.dumps(script(), ensure_ascii=False), encoding="utf-8")
    result = script_gen.generate(source, tmp_path / "out")
    out = tmp_path / "out"

    assert result["test"] == 20 and result["sentences"] == 150
    markdown = (out / "roteiro.md").read_text(encoding="utf-8")
    # Toda gravação com texto aparece pelo nome no roteiro que o usuário lê.
    for path, _ in script_gen.recordings(script()):
        assert path in markdown or path.startswith("ancoras/") or path.startswith("referencias/")
        assert (out / "textos" / path).with_suffix(".txt").is_file()
    assert markdown.index("Sessão 1") < markdown.index("amostras/anuncio/01.wav") < markdown.index("Sessão 2")
    assert "teste/neutro-08-2.wav" in markdown

    document = json.loads((out / "avaliacao-documento.json").read_text(encoding="utf-8"))
    assert [section["kind"] for section in document["sections"]] == ["hook", "development", "payoff", "conclusion"]
    paragraphs = [p for section in document["sections"] for p in section["paragraphs"]]
    assert len(paragraphs) == 20 and all("*" not in p["text"] for p in paragraphs)
    with (out / "pronuncia.csv").open(encoding="utf-8-sig", newline="") as handle:
        assert [row[0] for row in csv.reader(handle, delimiter=";")][1:] == FOREIGN


def test_generator_never_overwrites_a_script_the_user_may_have_marked(tmp_path):
    source = tmp_path / "frases.json"
    source.write_text(json.dumps(script(), ensure_ascii=False), encoding="utf-8")
    script_gen.generate(source, tmp_path)
    (tmp_path / "pronuncia.csv").write_text("anotado", encoding="utf-8")
    with pytest.raises(FileExistsError):
        script_gen.generate(source, tmp_path)
    assert (tmp_path / "pronuncia.csv").read_text(encoding="utf-8") == "anotado"
