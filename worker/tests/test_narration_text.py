"""Narration text preparation: normalizers (ported from F0 with their tests), sentences and pauses."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "narration"))
import normalize_en as en  # noqa: E402
import normalize_ptbr as pt  # noqa: E402
import textprep  # noqa: E402


@pytest.mark.parametrize("number, words", [
    (0, "zero"), (1, "um"), (16, "dezesseis"), (21, "vinte e um"), (100, "cem"), (101, "cento e um"),
    (200, "duzentos"), (999, "novecentos e noventa e nove"), (1000, "mil"), (1001, "mil e um"), (1020, "mil e vinte"),
    (1100, "mil e cem"), (1300, "mil e trezentos"), (1299, "mil duzentos e noventa e nove"),
    (1969, "mil novecentos e sessenta e nove"), (2007, "dois mil e sete"), (380000, "trezentos e oitenta mil"),
    (1_000_000, "um milhão"), (1_200_000, "um milhão e duzentos mil"),
    (2_250_000, "dois milhões duzentos e cinquenta mil"), (3_000_000_000, "três bilhões"),
])
def test_pt_cardinals(number, words):
    assert pt.cardinal(number) == words


def test_pt_feminine_agreement_reaches_thousands_not_millions():
    assert pt.cardinal(2, feminine=True) == "duas"
    assert pt.cardinal(201, feminine=True) == "duzentas e uma"
    assert pt.cardinal(2200, feminine=True) == "duas mil e duzentas"
    assert pt.cardinal(2_000_000, feminine=True) == "dois milhões"
    assert pt.normalize("Foram 2 horas e 200 pessoas.") == "Foram duas horas e duzentas pessoas."


@pytest.mark.parametrize("raw, expected", [
    ("Custa R$ 1.299,90.", "Custa mil duzentos e noventa e nove reais e noventa centavos."),
    ("R$ 1,00", "um real"), ("R$ 0,50", "cinquenta centavos"), ("R$ 5 mil", "cinco mil reais"),
    ("R$ 2 milhões", "dois milhões de reais"), ("R$ 1.000.000", "um milhão de reais"), ("R$ 3,5", "três reais e cinquenta centavos"),
])
def test_pt_money(raw, expected):
    assert pt.normalize(raw) == expected


def test_pt_dates_including_first_day_and_invalid_dates():
    assert pt.normalize("em 09/01/2007") == "em nove de janeiro de dois mil e sete"
    assert pt.normalize("em 01/05/2024") == "em primeiro de maio de dois mil e vinte e quatro"
    # An impossible date is not read as a calendar date (no month name).
    invalid = pt.normalize("em 32/13/2024")
    assert invalid.startswith("em trinta e dois") and " de " not in invalid


@pytest.mark.parametrize("raw, expected", [
    ("o 1º lugar", "o primeiro lugar"), ("a 2ª vez", "a segunda vez"), ("o 21º", "o vigésimo primeiro"),
    ("a 100ª", "a centésima"), ("o 347º", "o trecentésimo quadragésimo sétimo"),
])
def test_pt_ordinals(raw, expected):
    assert pt.normalize(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("às 14h30", "às catorze horas e trinta minutos"), ("às 14:30", "às catorze horas e trinta minutos"),
    ("à 1h", "à uma hora"), ("às 1h05", "às uma hora e cinco minutos"), ("às 12h", "às doze horas"),
])
def test_pt_times(raw, expected):
    assert pt.normalize(raw) == expected


def test_pt_percent_decimal_and_units():
    assert pt.normalize("85% de chance") == "oitenta e cinco por cento de chance"
    assert pt.normalize("3,5%") == "três vírgula cinco por cento"
    assert pt.normalize("até 300 W") == "até trezentos watts"
    assert pt.normalize("1 km e 380 mil quilômetros") == "um quilômetro e trezentos e oitenta mil quilômetros"
    assert pt.normalize("1,05 kg") == "um vírgula zero cinco quilos"


def test_pt_acronyms_spelled_for_tts_but_kept_for_scoring():
    assert pt.normalize("Uma GPU e a NASA usam IA.") == "Uma gê pê u e a Nasa usam i a."
    assert pt.normalize("Uma GPU e a NASA usam IA.", for_tts=False) == "Uma GPU e a NASA usam IA."


def test_pt_scoring_form_matches_whisper_digits():
    spoken = pt.normalize("Em 1969, 3 astronautas", for_tts=False)
    assert spoken == pt.normalize("Em mil novecentos e sessenta e nove, três astronautas", for_tts=False)


def test_pt_cardinals_agree_with_num2words_when_available():
    num2words = pytest.importorskip("num2words").num2words
    # num2words writes a comma between groups ("mil, novecentos..."); the
    # reading is the same, and a comma would add an unwanted pause in TTS.
    for number in (1, 15, 21, 100, 101, 999, 1000, 1001, 1100, 1999, 2007, 10_000, 380_000, 1_000_000):
        expected = num2words(number, lang="pt_BR").replace(",", "").replace("quatorze", "catorze")
        assert pt.cardinal(number) == expected, number


@pytest.mark.parametrize("number, words", [
    (0, "zero"), (21, "twenty-one"), (105, "one hundred five"), (1299, "one thousand two hundred ninety-nine"),
    (380000, "three hundred eighty thousand"), (40_000_000_000_000, "forty trillion"),
])
def test_en_cardinals(number, words):
    assert en.cardinal(number) == words


@pytest.mark.parametrize("number, words", [
    (1969, "nineteen sixty-nine"), (2007, "two thousand seven"), (2000, "two thousand"), (1905, "nineteen oh five"),
    (1900, "nineteen hundred"), (2026, "twenty twenty-six"),
])
def test_en_years(number, words):
    assert en.year(number) == words


def test_en_ordinals_money_time_and_month_days():
    assert [en.ordinal(n) for n in (1, 2, 3, 9, 12, 20, 21, 100)] == [
        "first", "second", "third", "ninth", "twelfth", "twentieth", "twenty-first", "one hundredth"]
    assert en.normalize("$1,299.99") == "one thousand two hundred ninety-nine dollars and ninety-nine cents"
    assert en.normalize("$1") == "one dollar"
    assert en.normalize("$5 million") == "five million dollars"
    assert en.normalize("at 2:30 p.m.") == "at two thirty p.m."
    assert en.normalize("at 2.30pm") == "at two thirty p.m."
    assert en.normalize("at 7:05") == "at seven oh five"
    assert en.normalize("on January 9, 2007") == "on January ninth, two thousand seven"
    assert en.normalize("an 85% chance") == "an eighty-five percent chance"
    assert en.normalize("up to 300 W") == "up to three hundred watts"
    assert en.normalize("costs 2.50 now") == "costs two point five zero now"


def test_en_acronyms():
    assert en.normalize("A GPU at NASA") == "A G P U at NASA"
    assert en.normalize("A GPU at NASA", for_tts=False) == "A GPU at NASA"


def test_language_families():
    assert textprep.language_family("pt-BR") == "pt"
    assert textprep.language_family("en-gb") == "en"
    with pytest.raises(ValueError):
        textprep.language_family("es-es")


def test_normalize_dispatches_by_language_and_rejects_control_characters():
    assert textprep.normalize("Custa R$ 5 mil...", "pt-br") == "Custa cinco mil reais…"
    assert textprep.normalize("It costs $5 million.", "en-us") == "It costs five million dollars."
    with pytest.raises(ValueError):
        textprep.normalize("bad\x07text", "en-us")


def test_sentences_get_pauses_by_punctuation_and_the_last_has_none():
    sentences = textprep.split_sentences("Primeira frase. Será mesmo? Sim! Fim; de verdade", "pt-br")
    assert [(s.text, s.pause_after_ms) for s in sentences] == [
        ("Primeira frase.", 250), ("Será mesmo?", 300), ("Sim!", 300), ("Fim;", 200), ("de verdade", 0)]
    assert all(textprep.MIN_SENTENCE_PAUSE_MS <= s.pause_after_ms <= textprep.MAX_SENTENCE_PAUSE_MS
               for s in sentences[:-1])


def test_abbreviations_do_not_end_sentences():
    pt_sentences = textprep.split_sentences("O Dr. Silva chegou. Depois saiu.", "pt-br")
    assert [s.text for s in pt_sentences] == ["O Dr. Silva chegou.", "Depois saiu."]
    en_sentences = textprep.split_sentences("Mr. Smith went to the U.S. office. Then he left.", "en-us")
    assert [s.text for s in en_sentences] == ["Mr. Smith went to the U.S. office.", "Then he left."]


def test_closing_quotes_stay_with_their_sentence():
    sentences = textprep.split_sentences('Ele disse "acabou." E saiu.', "pt-br")
    assert [s.text for s in sentences] == ['Ele disse "acabou."', "E saiu."]


def test_long_sentences_split_at_the_comma_nearest_the_middle_with_a_short_pause():
    long = ", ".join(["uma parte bem comprida da mesma frase"] * 10) + "."
    sentences = textprep.split_sentences(long, "pt-br")
    assert len(sentences) > 1
    assert all(len(s.text) <= textprep.MAX_SENTENCE_CHARS for s in sentences)
    assert [s.pause_after_ms for s in sentences[:-1]] == [textprep.CLAUSE_PAUSE_MS] * (len(sentences) - 1)
    assert " ".join(s.text for s in sentences) == long


def test_prepare_is_deterministic_and_rejects_empty_text():
    text = "Em 2024, a GPU custava R$ 1.299,90. Às 14h30 ela esgotou!"
    first = textprep.prepare(text, "pt-br")
    assert first == textprep.prepare(text, "pt-br")
    assert first[0].text == "Em dois mil e vinte e quatro, a gê pê u custava mil duzentos e noventa e nove reais e noventa centavos."
    assert first[1].text == "Às catorze horas e trinta minutos ela esgotou!"
    with pytest.raises(ValueError):
        textprep.prepare("  ...  ", "pt-br")
    with pytest.raises(ValueError):
        textprep.prepare("a" * (textprep.MAX_PARAGRAPH_CHARS + 1), "pt-br")
