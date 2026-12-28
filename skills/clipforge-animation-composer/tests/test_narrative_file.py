"""The narrative.json: scenes that choose their paragraphs and pauses, scenes without speech, and sources that are not a web page."""
import json
import re

import pytest

import composer
import narrative_file
from narrative_file import ComposerError, load_narrative


def scene(name, **fields):
    return {"name": name, "beat": "b", "visual": "v", **fields}


def load(tmp_path, *scenes, **extra):
    path = tmp_path / "n.json"
    path.write_text(json.dumps({"title": "T", "language": "pt-BR", "scenes": list(scenes), **extra}, ensure_ascii=False), encoding="utf-8")
    return load_narrative(path)


def problems(tmp_path, *scenes, **extra):
    with pytest.raises(ComposerError) as error:
        load(tmp_path, *scenes, **extra)
    return str(error.value)


def script(narrative):
    return [[(p["text"], p["pauseAfterMilliseconds"]) for p in section["paragraphs"]]
            for section in composer.build_script_document(narrative, {})["sections"]]


def test_paragraphs_say_where_the_voice_breaks_and_how_long_it_waits(tmp_path):
    data = load(tmp_path, scene("A", paragraphs=["Parou tudo. Ninguém avisou.", {"text": " O disco morreu. ", "pauseAfterMilliseconds": 700}]),
                scene("B", narration="E agora? Tem cópia."))
    assert script(data) == [[("Parou tudo. Ninguém avisou.", 0), ("O disco morreu.", 700)], [("E agora?", 0), ("Tem cópia.", 0)]]
    assert data["scenes"][0]["narration"] == "Parou tudo. Ninguém avisou. O disco morreu."


@pytest.mark.parametrize("written, said", [
    ([], "ao menos um parágrafo"), ("Oi.", "ao menos um parágrafo"), ([""], "precisa ser um texto"), ([3], "precisa ser um texto"),
    ([{"text": "Oi.", "pauseAfterMilliseconds": -1}], "vai de 0 a 10000"), ([{"text": "Oi.", "pauseAfterMilliseconds": 10001}], "vai de 0 a 10000"),
    ([{"text": "Oi.", "pauseAfterMilliseconds": 1.5}], "número inteiro"), ([{"text": "Oi.", "pauseAfterMilliseconds": True}], "número inteiro"),
    ([{"text": "Oi.", "pause": 3}], "não conhece pause")])
def test_a_wrong_paragraph_is_refused_with_its_place(tmp_path, written, said):
    text = problems(tmp_path, scene("A", paragraphs=written))
    assert "scenes[0].paragraphs" in text and said in text


def test_a_scene_has_one_text_only(tmp_path):
    assert "use só um" in problems(tmp_path, scene("A", narration="Oi.", paragraphs=["Oi."]))
    assert "tem fala e durationSeconds" in problems(tmp_path, scene("A", narration="Oi.", durationSeconds=2))


@pytest.mark.parametrize("seconds", [0, -1, "2", True, 1201])
def test_the_duration_of_a_silent_scene_is_a_number_of_seconds(tmp_path, seconds):
    assert "scenes[0].durationSeconds" in problems(tmp_path, scene("A", durationSeconds=seconds))


def test_a_piece_without_speech_is_a_table_and_durations(tmp_path, capsys):
    load(tmp_path, scene("Abre", durationSeconds=2), scene("Fecha", durationSeconds=1.5), pace={"totalSeconds": None})
    path = str(tmp_path / "n.json")
    assert composer.main(["table", path]) == 0
    out = capsys.readouterr().out
    assert "(sem fala)" in out and "Total: 3.5 s, sem narração." in out and "Avisos" not in out
    assert composer.main(["align", path]) == 0
    assert capsys.readouterr().out == "Abre: sem fala, durationFrames 60\nFecha: sem fala, durationFrames 45\n"
    assert composer.main(["narrate", path, "--out", str(tmp_path / "o"), "--scratch-approve"]) == 2
    assert "--new-project" in capsys.readouterr().err


def test_a_silent_scene_stays_out_of_the_script_and_asks_the_voice_to_wait(tmp_path):
    before = scene("A", paragraphs=[{"text": "Um dois três.", "pauseAfterMilliseconds": 2000}])
    data = load(tmp_path, before, scene("Pausa", durationSeconds=2), scene("B", narration="Quatro cinco."), scene("Fim", durationSeconds=9))
    assert [len(section) for section in script(data)] == [1, 1]
    assert composer.total_seconds(data, 1) == 5 + 11
    assert not any("não espera" in w or "quadro 0" in w for w in composer.pace_rows(data)[1])
    short = load(tmp_path, scene("Antes", durationSeconds=1), before, scene("Pausa", durationSeconds=2.5), scene("B", narration="Quatro."))
    warnings = "\n".join(composer.pace_rows(short)[1])
    assert "'Antes': a narração começa no quadro 0" in warnings and "'Pausa': a voz não espera 2.5 s" in warnings


def test_the_table_shows_the_chosen_paragraphs(tmp_path, capsys):
    load(tmp_path, scene("A", paragraphs=["Um.", {"text": "Dois.", "pauseAfterMilliseconds": 500}]))
    composer.main(["table", str(tmp_path / "n.json")])
    assert "- A: «Um.» · «Dois.» espera 500 ms" in capsys.readouterr().out


def test_a_document_or_a_calculation_is_a_source_without_address(tmp_path, capsys):
    page = {"id": "p", "title": "Página", "url": "https://example.org", "accessedAt": "2026-12-28"}
    own = {"id": "d", "title": "Ata de fundação", "origin": "document", "note": "Pasta da empresa, ata 1", "accessedAt": "2026-12-28"}
    data = load(tmp_path, scene("A", narration="Oi."), sources=[page, own])
    sources = composer.build_research_document(data)[0]["sources"]
    assert list(sources[0]) == ["id", "title", "url", "accessedAt"]
    assert {k: v for k, v in sources[1].items() if k != "id"} == {k: v for k, v in own.items() if k != "id"}
    composer.main(["table", str(tmp_path / "n.json")])
    assert "Ata de fundação — documento: Pasta da empresa, ata 1" in capsys.readouterr().out


@pytest.mark.parametrize("change, said", [({"origin": "memory"}, "origin aceita"), ({"origin": ["document"]}, "origin aceita"), ({"note": " "}, "note ausente"), ({"url": "https://x.test"}, "origin e url")])
def test_a_source_without_address_says_what_it_is(tmp_path, change, said):
    source = {"id": "d", "title": "Conta", "origin": "calculation", "note": "3 × 4", "accessedAt": "2026-12-28", **change}
    assert said in problems(tmp_path, scene("A", narration="Oi."), sources=[source])


def test_the_pause_limit_is_the_one_of_the_script_contract():
    root = narrative_file.Path(__file__).resolve().parents[3]
    rules = (root / "backend/src/ClipForge.Api/Services/Scriptwriting/EnglishScriptValidation.cs").read_text(encoding="utf-8")
    assert "PauseAfterMilliseconds" in rules and str(narrative_file.MAX_PAUSE_MS) in rules.replace("_", "")


def test_the_origins_of_a_source_are_the_ones_of_the_engine():
    root = narrative_file.Path(__file__).resolve().parents[3]
    rules = (root / "backend/src/ClipForge.Core/Animation/AnimationComposition.cs").read_text(encoding="utf-8")
    assert set(re.findall(r'const string \w+Origin = "(\w+)"', rules)) == set(narrative_file.SOURCE_NAMES)
