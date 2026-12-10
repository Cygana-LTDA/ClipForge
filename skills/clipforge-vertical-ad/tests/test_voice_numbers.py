"""Numbers in the voice review (IRISAC 09/12, item 8): the caption writes "30", "R$ 1.500" and
"30%", Whisper writes "trinta" or digits. Both sides are spelled out in pt-BR before the
similarity, so a number in digits is never an automatic PROBLEM by itself."""
import pytest

import review

T = review.norm_tokens


@pytest.mark.parametrize("n, words", [
    (0, "zero"), (1, "um"), (14, "catorze"), (20, "vinte"), (21, "vinte e um"), (30, "trinta"), (99, "noventa e nove"),
    (100, "cem"), (101, "cento e um"), (110, "cento e dez"), (250, "duzentos e cinquenta"), (999, "novecentos e noventa e nove"),
    (1000, "mil"), (1001, "mil e um"), (1100, "mil e cem"), (1500, "mil e quinhentos"), (1550, "mil quinhentos e cinquenta"),
    (2023, "dois mil e vinte e três"), (10000, "dez mil"), (21000, "vinte e um mil"), (100000, "cem mil"),
    (101000, "cento e um mil"), (1000000, "um milhão"), (1000100, "um milhão e cem"), (2500000, "dois milhões quinhentos mil"),
    (3000000000, "três bilhões"),
])
def test_spell_number(n, words):
    assert " ".join(review.spell_number(n)) == words


@pytest.mark.parametrize("caption, spoken", [
    ("Dá 30.", "dá trinta"),
    ("vai dar 30?", "vai dar trinta"),
    ("R$ 30", "trinta reais"),
    ("R$30,00", "trinta reais"),
    ("R$ 1", "um real"),
    ("R$ 1,50", "um real e cinquenta centavos"),
    ("R$ 0,99", "noventa e nove centavos"),
    ("R$ 1.500 por mês", "mil e quinhentos reais por mês"),
    ("R$ 2 mil", "dois mil reais"),
    ("R$ 3 milhões", "três milhões de reais"),
    ("30% de desconto", "trinta por cento de desconto"),
    ("30 % de desconto", "trinta por cento de desconto"),
    ("2,5% ao mês", "dois vírgula cinco por cento ao mês"),
    ("às 19h", "às dezenove horas"),
    ("1.500 clientes", "mil e quinhentos clientes"),
])
def test_digits_and_spoken_numbers_normalise_to_the_same_tokens(caption, spoken):
    assert T(caption) == T(spoken)


def test_feminine_and_variant_number_words():
    assert T("2 pessoas") == T("duas pessoas")
    assert T("200 mensagens") == T("duzentas mensagens")
    assert T("14 dias") == T("quatorze dias")


def test_words_without_numbers_are_unchanged():
    assert T("Fora do *horário,|o *IRISAC responde") == ["fora", "do", "horário", "o", "irisac", "responde"]
    assert T("e-mail R$ x") == ["email", "r", "x"]


def test_irisac_r5_is_not_a_problem_anymore():
    # build heard "da 30", review "dá… trinta"; the approved caption is "Dá 30." (09/12)
    cmp = review.compare_take(T("Dá 30."), T("dá… trinta"))
    assert cmp["diffs"] == [] and cmp["similarityElided"] == 1.0
    cmp = review.compare_take(T("Peraí... 30? Vai dar 30."), T("Peraí, trinta? Vai dar trinta."))
    assert cmp["diffs"] == []
    # a different number is still a divergence
    cmp = review.compare_take(T("Dá 30."), T("dá quarenta"))
    assert [d["kind"] for d in cmp["diffs"]] == ["caption"]


def test_spoken_tokens_keep_the_index_of_their_raw_word():
    toks = review.spoken_tokens(["Custa", "R$", "1.500,", "viu?"])
    assert toks == [(0, "custa"), (2, "mil"), (2, "e"), (2, "quinhentos"), (2, "reais"), (3, "viu")]
    # Whisper may split "R$" and "30" in two words: the sequence is read as a whole
    assert [t for _, t in review.spoken_tokens([" R$", " 30"])] == ["trinta", "reais"]


def test_unique_text_shows_each_caption_word_once():
    words = [{"text": "R$", "i": 1}, {"text": "1.500", "i": 2}, {"text": "1.500", "i": 2}, {"text": "1.500", "i": 2}]
    assert review._unique_text(words) == ["R$", "1.500"]
