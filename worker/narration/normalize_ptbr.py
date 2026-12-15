"""Brazilian Portuguese text normalization applied before GPU (Qwen3-TTS, VoxCPM2) synthesis.

Ported from the F0 voice benchmark
(skills/clipforge-animation-benchmarks/scripts/voice/ptbr_normalizer.py).
docs/motor-animacao.md section 9 requires numbers, dates, R$, acronyms,
ordinals and times to be expanded *before* synthesis: the model must never
guess how to read "1.299,90" or "14h30". The module is pure Python so the
worker tests run in the project venv without num2words; the tests cross-check
the cardinals against num2words when it is installed.

`normalize(text, for_tts=True)` produces the text sent to the TTS model.
`normalize(text, for_tts=False)` produces the scoring form used for WER:
identical, except that acronyms stay as written (Whisper writes "GPU", not
"gê pê u").

Changing a rule changes the audio of new renders. Bump the GPU pipeline
version in NarrationWorker.Gpu.cs (GpuModelSpec.PipelineVersion) so existing profiles stop
matching instead of silently mixing old and new pronunciations.
"""

from __future__ import annotations

import re

UNITS = ["zero", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "onze", "doze",
         "treze", "catorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove"]
TENS = ["", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa"]
HUNDREDS = ["", "cento", "duzentos", "trezentos", "quatrocentos", "quinhentos", "seiscentos", "setecentos",
            "oitocentos", "novecentos"]
ORDINAL_UNITS = ["", "primeiro", "segundo", "terceiro", "quarto", "quinto", "sexto", "sétimo", "oitavo", "nono"]
ORDINAL_TENS = ["", "décimo", "vigésimo", "trigésimo", "quadragésimo", "quinquagésimo", "sexagésimo",
                "septuagésimo", "octogésimo", "nonagésimo"]
ORDINAL_HUNDREDS = ["", "centésimo", "ducentésimo", "trecentésimo", "quadringentésimo", "quingentésimo",
                    "sexcentésimo", "septingentésimo", "octingentésimo", "nongentésimo"]
MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
          "novembro", "dezembro"]

# Nouns that make the preceding cardinal feminine ("duas horas", "duzentas
# pessoas"). A short closed list is enough for narration scripts; an unknown
# noun falls back to the masculine form, which is also the citation form.
FEMININE_NOUNS = {
    "hora", "horas", "pessoa", "pessoas", "vez", "vezes", "semana", "semanas", "criança", "crianças",
    "operação", "operações", "página", "páginas", "tonelada", "toneladas", "célula", "células", "letra", "letras",
    "palavra", "palavras", "geração", "gerações", "espécie", "espécies", "mulher", "mulheres", "cidade", "cidades",
    "empresa", "empresas", "estrela", "estrelas", "galáxia", "galáxias", "mensagem", "mensagens", "linha", "linhas",
    "camada", "camadas", "tentativa", "tentativas", "casa", "casas", "noite", "noites", "volta", "voltas",
}

UNIT_WORDS = {
    "km": ("quilômetro", "quilômetros"), "m": ("metro", "metros"), "cm": ("centímetro", "centímetros"),
    "kg": ("quilo", "quilos"), "g": ("grama", "gramas"), "W": ("watt", "watts"), "kW": ("quilowatt", "quilowatts"),
    "GB": ("gigabyte", "gigabytes"), "MB": ("megabyte", "megabytes"), "TB": ("terabyte", "terabytes"),
    "°C": ("grau Celsius", "graus Celsius"), "km/h": ("quilômetro por hora", "quilômetros por hora"),
}

LETTER_NAMES = {
    "A": "a", "B": "bê", "C": "cê", "D": "dê", "E": "é", "F": "efe", "G": "gê", "H": "agá", "I": "i", "J": "jota",
    "K": "cá", "L": "ele", "M": "eme", "N": "ene", "O": "ó", "P": "pê", "Q": "quê", "R": "erre", "S": "esse",
    "T": "tê", "U": "u", "V": "vê", "W": "dáblio", "X": "xis", "Y": "ípsilon", "Z": "zê",
}

# Acronyms read as a word in Brazilian speech. Anything else in capitals is
# spelled with Portuguese letter names, which is how narrators read "GPU".
ACRONYMS_AS_WORDS = {
    "NASA": "Nasa", "ONU": "Onu", "PIX": "Pix", "PIB": "Pib", "FIFA": "Fifa", "UNESCO": "Unesco", "OTAN": "Otan",
    "EUA": "Estados Unidos",
}
SCALE_WORDS = {"mil", "milhão", "milhões", "bilhão", "bilhões", "trilhão", "trilhões"}


def _feminine(word: str) -> str:
    if word == "um":
        return "uma"
    if word == "dois":
        return "duas"
    if word.endswith("entos"):
        return word[:-2] + "as"
    return word


def _below_thousand(number: int, feminine: bool) -> str:
    if number == 100:
        return "cem"
    hundreds, rest = divmod(number, 100)
    parts = []
    if hundreds:
        parts.append(HUNDREDS[hundreds])
    if rest:
        if rest < 20:
            parts.append(UNITS[rest])
        else:
            tens, units = divmod(rest, 10)
            parts.append(TENS[tens] + (f" e {UNITS[units]}" if units else ""))
    words = " e ".join(parts)
    if feminine:
        words = " ".join(_feminine(word) for word in words.split())
    return words


def cardinal(number: int, feminine: bool = False) -> str:
    """Spell a non-negative integer below one quadrillion."""
    if number < 0:
        return "menos " + cardinal(-number, feminine)
    if number == 0:
        return "zero"
    if number >= 10**15:
        raise ValueError("Number too large to normalize")
    scales = [(10**12, "trilhão", "trilhões"), (10**9, "bilhão", "bilhões"), (10**6, "milhão", "milhões"),
              (10**3, "mil", "mil"), (1, "", "")]
    groups: list[tuple[int, str]] = []
    remainder = number
    for size, singular, plural in scales:
        value, remainder = divmod(remainder, size)
        if not value:
            continue
        # Feminine agreement reaches "mil" and the units, never "milhão".
        gender = feminine and size <= 10**3
        if size == 10**3:
            words = "mil" if value == 1 else f"{_below_thousand(value, gender)} mil"
        elif size == 1:
            words = _below_thousand(value, gender)
        else:
            words = f"{_below_thousand(value, False)} {singular if value == 1 else plural}"
        groups.append((value, words))
    if len(groups) == 1:
        return groups[0][1]
    # Portuguese joins the last group with "e" only when it is below one
    # hundred or a round hundred: "mil e vinte", "mil e trezentos",
    # but "mil duzentos e noventa e nove".
    last_value, last_words = groups[-1]
    head = " ".join(words for _, words in groups[:-1])
    joiner = " e " if last_value < 100 or last_value % 100 == 0 else " "
    return head + joiner + last_words


def ordinal(number: int, feminine: bool = False) -> str:
    if not 0 < number < 1000:
        raise ValueError("Ordinals are supported from 1 to 999")
    hundreds, rest = divmod(number, 100)
    tens, units = divmod(rest, 10)
    words = [part for part in (ORDINAL_HUNDREDS[hundreds], ORDINAL_TENS[tens], ORDINAL_UNITS[units]) if part]
    if feminine:
        words = [word[:-1] + "a" for word in words]
    return " ".join(words)


def _parse_integer(digits: str) -> int:
    return int(digits.replace(".", ""))


def _decimal(text: str, feminine: bool = False) -> str:
    whole, _, fraction = text.partition(",")
    words = cardinal(_parse_integer(whole), feminine)
    if fraction:
        # Read decimals digit group as a number ("três vírgula cinco",
        # "um vírgula zero cinco"): leading zeros are spoken one by one.
        zeros = len(fraction) - len(fraction.lstrip("0"))
        spoken = ["zero"] * zeros + ([cardinal(int(fraction))] if fraction.strip("0") else [])
        words += " vírgula " + " ".join(spoken)
    return words


def _money(match: re.Match) -> str:
    whole_text, cents_text, scale = match.group(1), match.group(2), match.group(3)
    whole = _parse_integer(whole_text)
    if scale:
        quantity = cardinal(whole, False)
        connector = " de reais" if scale != "mil" else " reais"
        return f"{quantity} {scale}{connector}"
    cents = int((cents_text or "0").ljust(2, "0"))
    parts = []
    if whole:
        exact_millions = whole >= 10**6 and whole % 10**6 == 0
        unit = "real" if whole == 1 else ("de reais" if exact_millions else "reais")
        parts.append(f"{cardinal(whole)} {unit}")
    if cents:
        parts.append(f"{cardinal(cents)} {'centavo' if cents == 1 else 'centavos'}")
    return " e ".join(parts) if parts else "zero real"


def _date(match: re.Match) -> str:
    day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
    if not (1 <= day <= 31 and 1 <= month <= 12):
        return match.group(0)
    day_words = "primeiro" if day == 1 else cardinal(day)
    return f"{day_words} de {MONTHS[month - 1]} de {cardinal(year)}"


def _time(match: re.Match) -> str:
    hours, minutes = int(match.group(1)), int(match.group(2) or 0)
    if hours > 24 or minutes > 59:
        return match.group(0)
    words = f"{cardinal(hours, True)} {'hora' if hours == 1 else 'horas'}"
    if minutes:
        words += f" e {cardinal(minutes)} {'minuto' if minutes == 1 else 'minutos'}"
    return words


def _spell_acronym(acronym: str) -> str:
    if acronym in ACRONYMS_AS_WORDS:
        return ACRONYMS_AS_WORDS[acronym]
    return " ".join(LETTER_NAMES[letter] for letter in acronym)


# The scale alternation needs the word boundary: without it "mil" would match
# the start of "milhões".
MONEY = re.compile(r"R\$\s?(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?(?:\s+(mil|milhão|milhões|bilhão|bilhões)\b)?")
DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
TIME = re.compile(r"\b(\d{1,2})(?:h|:)(\d{2})(?:min)?\b|\b(\d{1,2})h\b")
ORDINAL = re.compile(r"\b(\d{1,3})\s?([ºª°])(?![CF])")
PERCENT = re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+)(,\d+)?\s?%")
UNIT = re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+)(,\d+)?\s?(km/h|°C|km|kg|kW|cm|GB|MB|TB|W|m|g)(?![\wÀ-ÿ])")
NUMBER = re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+)(,\d+)?(?:\s+(mil|milhão|milhões|bilhão|bilhões|trilhão|trilhões)\b)?"
                    r"(?=(\s+([\wÀ-ÿ]+))?)")
ACRONYM = re.compile(r"\b[A-Z]{2,5}\b")


def _number(match: re.Match) -> str:
    whole, fraction, scale, following = match.group(1), match.group(2), match.group(3), match.group(5)
    feminine = bool(following and following.lower() in FEMININE_NOUNS)
    if scale:
        value = _parse_integer(whole)
        if scale == "mil":
            return f"{_decimal(whole + (fraction or ''), feminine)} mil"
        # "2 milhões", "1,5 bilhão": the scale word stays, the number agrees with it.
        return f"{_decimal(whole + (fraction or ''), False) if fraction else cardinal(value)} {scale}"
    return _decimal(whole + (fraction or ""), feminine)


def normalize(text: str, for_tts: bool = True) -> str:
    """Expand numbers, money, dates, times, ordinals, units and acronyms."""
    text = MONEY.sub(_money, text)
    text = DATE.sub(_date, text)
    text = TIME.sub(lambda m: _time(m) if m.group(1) else _time_hours_only(m), text)
    text = ORDINAL.sub(lambda m: ordinal(int(m.group(1)), m.group(2) == "ª"), text)
    text = PERCENT.sub(lambda m: f"{_decimal(m.group(1) + (m.group(2) or ''))} por cento", text)
    text = UNIT.sub(_unit, text)
    text = NUMBER.sub(_number, text)
    if for_tts:
        text = ACRONYM.sub(lambda m: _spell_acronym(m.group(0)), text)
    return re.sub(r"\s+", " ", text).strip()


def _time_hours_only(match: re.Match) -> str:
    hours = int(match.group(3))
    if hours > 24:
        return match.group(0)
    return f"{cardinal(hours, True)} {'hora' if hours == 1 else 'horas'}"


def _unit(match: re.Match) -> str:
    whole, fraction, unit = match.group(1), match.group(2), match.group(3)
    singular, plural = UNIT_WORDS[unit]
    value = _parse_integer(whole)
    # Every unit in UNIT_WORDS is masculine ("dois gramas", "dois watts").
    words = _decimal(whole + (fraction or ""))
    return f"{words} {singular if value == 1 and not fraction else plural}"
