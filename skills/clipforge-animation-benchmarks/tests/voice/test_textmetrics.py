import pytest

import textmetrics


def test_identical_text_scores_zero():
    result = textmetrics.score("Pare tudo e olhe isso.", "Pare tudo, e olhe isso!", "pt-BR")
    assert result["wer"] == 0 and result["cer"] == 0 and result["referenceWords"] == 5


def test_counts_substitution_deletion_insertion():
    result = textmetrics.score("one two three four", "one too three four five", "en")
    assert (result["substitutions"], result["deletions"], result["insertions"]) == (1, 0, 1)
    assert result["wer"] == pytest.approx(2 / 4)
    deleted = textmetrics.score("one two three four", "one three four", "en")
    assert deleted["deletions"] == 1 and deleted["wer"] == pytest.approx(1 / 4)


def test_whisper_digits_are_not_errors():
    pt = textmetrics.score("O primeiro modelo custava mil duzentos e noventa e nove reais e noventa centavos.",
                           "O 1º modelo custava R$ 1.299,90.", "pt-BR")
    assert pt["wordErrors"] == 0
    en = textmetrics.score("NASA says the second test starts at two thirty p.m., with an eighty-five percent chance.",
                           "NASA says the 2nd test starts at 2:30 PM with an 85% chance.", "en")
    assert en["wordErrors"] == 0


def test_spelled_acronym_reference_matches_whisper_acronym():
    corpus_reference = "Uma GPU moderna"  # scoring form keeps the acronym
    assert textmetrics.score(corpus_reference, "uma GPU moderna", "pt-BR")["wordErrors"] == 0


def test_aliases_and_hyphens():
    assert textmetrics.tokens("Pra quem tá", "pt-BR") == ["para", "quem", "está"]
    assert textmetrics.tokens("Quatorze e-mail", "pt-BR") == ["catorze", "email"]
    assert textmetrics.tokens("nineteen sixty-nine", "en") == ["nineteen", "sixty", "nine"]
    assert textmetrics.tokens("Don't stop", "en") == ["don't", "stop"]


def test_cer_and_corpus_rates_are_micro_averaged():
    first = textmetrics.score("abc def", "abc deg", "en")
    assert first["charErrors"] == 1 and first["referenceChars"] == 7
    second = textmetrics.score("one two three four five six seven eight nine ten", "one two three four five six seven eight nine ten", "en")
    rates = textmetrics.corpus_rates([first, second])
    assert rates["wer"] == pytest.approx(1 / 12)
    assert rates["clips"] == 2


def test_unknown_language_is_rejected():
    with pytest.raises(ValueError):
        textmetrics.score("a", "a", "es")


def test_whisper_spelled_acronyms_and_compact_times_are_not_errors():
    reference = "and AI could read them at two thirty p.m."
    assert textmetrics.score(reference, "and A, I could read them at 230p, M", "en")["wordErrors"] == 0
    assert textmetrics.score(reference, "and A.I. could read them at 230 p.m.", "en")["wordErrors"] == 0
    assert textmetrics.score("Honeybees can", "Honey bees can", "en")["wordErrors"] == 0
    # A lone "I" for "AI" stays an error, and 230 without a meridiem stays a number.
    assert textmetrics.score(reference, "and I could read them at two thirty p.m.", "en")["wordErrors"] == 1
    assert textmetrics.tokens("230 people", "en") == ["two", "hundred", "thirty", "people"]


def test_portuguese_short_words_are_not_collapsed():
    assert textmetrics.tokens("e a casa", "pt-BR") == ["e", "a", "casa"]
