"""English text normalization applied before GPU (Qwen3-TTS, VoxCPM2) synthesis.

Ported from the F0 voice benchmark
(skills/clipforge-animation-benchmarks/scripts/voice/en_normalizer.py), the
mirror of `normalize_ptbr`. Numbers, years, money, percentages, ordinals,
clock times, month days and units are spelled out. `for_tts=False` keeps
acronyms as written so the scoring form matches Whisper, which writes "GPU"
rather than "G P U".

Kokoro keeps its own phonemizer and never goes through this module, so its
audio is unchanged. Changing a rule here requires a new GPU pipeline version
(see normalize_ptbr).
"""

from __future__ import annotations

import re

ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
        "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
SCALES = [(10**12, "trillion"), (10**9, "billion"), (10**6, "million"), (10**3, "thousand")]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
IRREGULAR_ORDINALS = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth",
                      "nine": "ninth", "twelve": "twelfth"}
UNIT_WORDS = {"km": ("kilometer", "kilometers"), "kg": ("kilogram", "kilograms"), "W": ("watt", "watts"),
              "GB": ("gigabyte", "gigabytes"), "MB": ("megabyte", "megabytes"), "mph": ("mile per hour", "miles per hour")}
# Acronyms a narrator spells letter by letter. Others ("NASA") are read as words
# by every English model, so they pass through.
SPELLED_ACRONYMS = {"GPU", "CPU", "AI", "USB", "DNA", "PC", "TV", "FBI", "CIA", "UN", "USA", "HD"}


def _below_thousand(number: int) -> str:
    hundreds, rest = divmod(number, 100)
    parts = []
    if hundreds:
        parts.append(f"{ONES[hundreds]} hundred")
    if rest:
        if rest < 20:
            parts.append(ONES[rest])
        else:
            tens, ones = divmod(rest, 10)
            parts.append(TENS[tens] + (f"-{ONES[ones]}" if ones else ""))
    return " ".join(parts)


def cardinal(number: int) -> str:
    if number < 0:
        return "minus " + cardinal(-number)
    if number == 0:
        return "zero"
    if number >= 10**15:
        raise ValueError("Number too large to normalize")
    parts = []
    for size, name in SCALES:
        value, number = divmod(number, size)
        if value:
            parts.append(f"{_below_thousand(value)} {name}")
    if number:
        parts.append(_below_thousand(number))
    return " ".join(parts)


def ordinal(number: int) -> str:
    words = cardinal(number)
    head, separator, last = words.rpartition(" ") if "-" not in words.rsplit(" ", 1)[-1] else words.rpartition("-")
    if last in IRREGULAR_ORDINALS:
        last = IRREGULAR_ORDINALS[last]
    elif last.endswith("y"):
        last = last[:-1] + "ieth"
    else:
        last += "th"
    return head + separator + last


def year(number: int) -> str:
    """Read a calendar year the way English narrators do."""
    if 2000 <= number <= 2009:
        return "two thousand" + (f" {ONES[number - 2000]}" if number > 2000 else "")
    century, rest = divmod(number, 100)
    if rest == 0:
        return f"{cardinal(century)} hundred"
    return f"{cardinal(century)} {('oh ' + ONES[rest]) if rest < 10 else cardinal(rest)}"


def _integer(text: str) -> int:
    return int(text.replace(",", ""))


def _decimal(text: str) -> str:
    whole, _, fraction = text.partition(".")
    words = cardinal(_integer(whole))
    if fraction:
        words += " point " + " ".join(ONES[int(digit)] for digit in fraction)
    return words


def _money(match: re.Match) -> str:
    whole, cents_text, scale = _integer(match.group(1)), match.group(2), match.group(3)
    if scale:
        return f"{cardinal(whole)} {scale} dollars"
    cents = int((cents_text or "0").ljust(2, "0"))
    parts = []
    if whole:
        parts.append(f"{cardinal(whole)} {'dollar' if whole == 1 else 'dollars'}")
    if cents:
        parts.append(f"{cardinal(cents)} {'cent' if cents == 1 else 'cents'}")
    return " and ".join(parts) if parts else "zero dollars"


def _time(match: re.Match) -> str:
    hours, meridiem = int(match.group(1)), match.group(4)
    minutes = int(match.group(2) or match.group(3))
    if hours > 24 or minutes > 59:
        return match.group(0)
    words = cardinal(hours)
    if minutes:
        words += " " + (f"oh {ONES[minutes]}" if minutes < 10 else cardinal(minutes))
    if meridiem:
        words += " " + meridiem.lower().replace(".", "").replace(" ", "")[0] + ".m."
    return words


def _unit(match: re.Match) -> str:
    number, unit = match.group(1), match.group(2)
    singular, plural = UNIT_WORDS[unit]
    return f"{_decimal(number)} {singular if number == '1' else plural}"


def _number(match: re.Match) -> str:
    text = match.group(0)
    if re.fullmatch(r"1[1-9]\d\d|20\d\d", text):
        return year(int(text))
    return _decimal(text)


MONEY = re.compile(r"\$(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?(?:\s+(million|billion|trillion|thousand)\b)?")
# "2:30 p.m." and Whisper's "2.30pm"; a dotted time needs the meridiem so that
# decimals such as "2.50" are not read as clock times.
TIME = re.compile(r"\b(\d{1,2})(?::(\d{2})|\.(\d{2})(?=\s*[ap]\.?\s?m))(?:\s*([ap]\.?\s?m\.?))?(?![\w])", re.IGNORECASE)
MONTH_DAY = re.compile(r"\b(" + "|".join(MONTHS) + r")\s+(\d{1,2})(?:st|nd|rd|th)?\b")
ORDINAL = re.compile(r"\b(\d+)(st|nd|rd|th)\b")
PERCENT = re.compile(r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s?%")
UNIT = re.compile(r"\b(\d+(?:\.\d+)?)\s?(km|kg|W|GB|MB|mph)\b")
NUMBER = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")
ACRONYM = re.compile(r"\b[A-Z]{2,5}\b")


# Whisper often drops the colon: "230 p.m.", "230p, M". Only with a meridiem,
# so plain numbers such as "230 people" stay numbers.
COMPACT_TIME = re.compile(r"\b(\d{1,2})(\d{2})\s*([ap])\.?\s*,?\s*m\b\.?", re.IGNORECASE)


def _compact_time(match: re.Match) -> str:
    hours, minutes = int(match.group(1)), int(match.group(2))
    if hours > 12 or minutes > 59:
        return match.group(0)
    words = cardinal(hours) + (" " + (f"oh {ONES[minutes]}" if minutes < 10 else cardinal(minutes)) if minutes else "")
    return f"{words} {match.group(3).lower()}.m."


def normalize(text: str, for_tts: bool = True) -> str:
    text = MONEY.sub(_money, text)
    text = TIME.sub(_time, text)
    text = COMPACT_TIME.sub(_compact_time, text)
    text = MONTH_DAY.sub(lambda m: f"{m.group(1)} {ordinal(int(m.group(2)))}", text)
    text = ORDINAL.sub(lambda m: ordinal(int(m.group(1))), text)
    text = PERCENT.sub(lambda m: f"{_decimal(m.group(1).replace(',', ''))} percent", text)
    text = UNIT.sub(_unit, text)
    text = NUMBER.sub(_number, text)
    if for_tts:
        text = ACRONYM.sub(lambda m: " ".join(m.group(0)) if m.group(0) in SPELLED_ACRONYMS else m.group(0), text)
    return re.sub(r"\s+", " ", text).strip()
