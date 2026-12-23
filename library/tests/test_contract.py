import json
from pathlib import Path

import pytest

from library import contract

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
REASONS = {
    "falta-campo": "falta license", "campo-desconhecido": "campo desconhecido: rating", "outra-versao": "só clipforge.library-item v1",
    "titulo-vazio": "title não pode ficar vazio", "tipo-fora-da-lista": "fora da lista", "id-de-outro-modulo": "não é exemplo/object/<nome>",
    "id-sem-a-versao": "<nome>@2", "dono-com-espaco": "não é um canal", "tag-repetida": "sem repetição", "licenca-nula": "license precisa ser texto",
    "aprovacao-sem-palavras": "approval.words precisa de texto", "aprovacao-so-com-sim": "approval é null ou", "aprovacao-data": "não é AAAA-MM-DD",
    "voz-com-caminho": "a ficha da voz não leva caminho", "arquivo-de-voices": "a ficha da voz não leva caminho",
}


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("path", sorted((FIXTURES / "valid").glob("*.json")), ids=lambda p: p.stem)
def test_a_valid_card_has_no_problem(path):
    assert contract.problems(read(path)) == []


@pytest.mark.parametrize("name", REASONS)
def test_an_invalid_card_says_why_and_only_that(name):
    found = contract.problems(read(FIXTURES / "invalid" / f"{name}.json"))
    assert len(found) == 1 and REASONS[name] in found[0]


def test_every_invalid_fixture_has_its_reason():
    assert {p.stem for p in (FIXTURES / "invalid").glob("*.json")} == set(REASONS)


def test_what_is_not_an_object_is_refused():
    assert contract.problems(["x"]) and contract.problems(None)


def test_a_new_card_is_valid_with_the_unknown_fields_empty():
    card = contract.item("exemplo", "element", "text.caption", "Legenda", version="4")
    assert contract.problems(card) == [] and tuple(card) == contract.FIELDS
    assert card["id"] == "exemplo/element/text.caption@4" and contract.name_of(card) == "text.caption"
    assert (card["owner"], card["license"], card["approval"]) == ("", "", None)
    with pytest.raises(TypeError, match="licence"):
        contract.item("exemplo", "element", "x", "X", licence="MIT")
