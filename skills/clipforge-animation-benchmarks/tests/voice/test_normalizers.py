import pytest

import en_normalizer as en
import ptbr_normalizer as pt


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
