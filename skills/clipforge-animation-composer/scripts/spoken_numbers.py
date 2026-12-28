"""Number words and digits as one thing, so «dois mil e vinte e seis» finds the «2026» that Whisper wrote.

Only for comparing the script with the transcript: nothing here changes a text that is read or shown.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from narrative_file import norm_token, tokens

_PT = {"zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9,
       "dez": 10, "onze": 11, "doze": 12, "treze": 13, "quatorze": 14, "catorze": 14, "quinze": 15, "dezesseis": 16, "dezessete": 17,
       "dezoito": 18, "dezenove": 19, "vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60, "setenta": 70,
       "oitenta": 80, "noventa": 90, "cem": 100, "cento": 100, "duzentos": 200, "duzentas": 200, "trezentos": 300, "trezentas": 300,
       "quatrocentos": 400, "quatrocentas": 400, "quinhentos": 500, "quinhentas": 500, "seiscentos": 600, "seiscentas": 600,
       "setecentos": 700, "setecentas": 700, "oitocentos": 800, "oitocentas": 800, "novecentos": 900, "novecentas": 900}
_EN = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
       "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
       "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
_PT_SCALES = {"mil": 10**3, "milhao": 10**6, "milhoes": 10**6, "bilhao": 10**9, "bilhoes": 10**9, "trilhao": 10**12, "trilhoes": 10**12}
_EN_SCALES = {"thousand": 10**3, "million": 10**6, "billion": 10**9, "trillion": 10**12}
_PT_ORDINALS = {"primeir": 1, "segund": 2, "terceir": 3, "quart": 4, "quint": 5, "sext": 6, "setim": 7, "oitav": 8, "non": 9, "decim": 10}
_EN_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}


@dataclass(frozen=True)
class Item:
    """One comparable token and the units (words of the script or of the transcript) it came from."""
    text: str
    first: int
    last: int


@dataclass(frozen=True)
class _Piece:
    text: str
    unit: int
    number: int | None = None
    ends: bool = False                                   # punctuation after it: no number goes on across a pause


def _symbols(text: str, english: bool) -> str:
    """Signs read aloud, and digits in one spelling: 1.500 is 1500, 3,5 is 3 vírgula 5, 8h30 is 8 horas 30."""
    thousand, decimal, spoken = (",", ".", " point ") if english else (".", ",", " virgula ")
    text = re.sub(rf"(?<!\d)\d{{1,3}}(?:{re.escape(thousand)}\d{{3}})+(?!\d)", lambda m: m.group().replace(thousand, ""), text)
    for sign, name in ((r"R\$", "reais"), (r"US\$|\$", "dollars" if english else "dolares"), ("€", "euros")):
        text = re.sub(rf"(?:{sign})\s*(\d+(?:[.,]\d+)?)", rf"\1 {name}", text)
    text = re.sub(rf"(\d){re.escape(decimal)}00(?!\d)", r"\1", text)
    text = re.sub(r"(\d)[.,](\d)", rf"\1{spoken}\2", text)
    text = re.sub(r"(\d)\s*%", r"\1 percent" if english else r"\1 por cento", text)
    text = re.sub(r"\b(\d{1,2})h(\d{2})?\b", lambda m: f"{m[1]} horas {m[2] or ''}", text)
    text = re.sub(r"\b(\d{1,2}):(\d{2})\b", r"\1 \2", text)
    return re.sub(r"(\d+)(?:[ºªo°]|st|nd|rd|th)(?!\w)", r"\1ordinal", text)


def _ordinal(word: str, english: bool) -> int | None:
    if found := re.fullmatch(r"(\d+)ordinal", word):
        return int(found[1])
    if english:
        return _EN_ORDINALS.get(word)
    return _PT_ORDINALS.get(word.rstrip("s")[:-1]) if word.rstrip("s")[-1:] in ("o", "a") else None


def _pieces(units: list[str], english: bool) -> list[_Piece]:
    values = _EN if english else _PT
    pieces = []
    for index, unit in enumerate(units):
        words = [w for w in tokens(_symbols(unit, english))]
        split = []
        for word in words:
            parts = word.split("-")
            # «twenty-six» is a number in two words; «guarda-chuva» stays whole, as the transcript writes it.
            split += parts if len(parts) > 1 and all(norm_token(p) in values or p.isdigit() for p in parts) else [word]
        ends = bool(re.search(r"[.,;:!?…][\"”’')\]]*$", unit.strip()))
        for i, word in enumerate(split):
            text = norm_token(word)
            if not text:
                continue
            number = int(text) if text.isascii() and text.isdigit() else values.get(text)
            pieces.append(_Piece(text, index, number, ends and i == len(split) - 1))
    return pieces


def _room(value: int) -> int:
    """What may still be added after `value`: 20 takes 1 to 9, 300 takes 1 to 99, 7 and 15 take nothing."""
    if value and value % 100 == 0 and value < 1000:
        return 100
    return 10 if value % 10 == 0 and 20 <= value % 100 <= 90 else 1


def _read_number(pieces: list[_Piece], at: int, english: bool) -> tuple[int, int]:
    """(value, next piece) of the longest number that starts at `at`."""
    scales = _EN_SCALES if english else _PT_SCALES
    joiner = "and" if english else "e"
    total, group, scale_room = 0, None, 10**15
    end = at
    i = at
    while i < len(pieces):
        here = pieces[i]
        if here.text == joiner and i > at and not pieces[i - 1].ends:
            i += 1                                       # counted only if a number that fits comes after it
            continue
        if here.text in scales and scales[here.text] < scale_room and (group is not None or here.text == "mil"):
            scale_room = scales[here.text]
            total += (group or 1) * scale_room
            group = None
        elif english and here.text == "hundred" and group is not None and 0 < group < 10:
            group *= 100
        elif here.number is not None and here.number < scale_room and (group is None or 0 < here.number < _room(group)):
            group = (group or 0) + here.number
        else:
            break
        end = i = i + 1
        if here.ends:
            break
    return total + (group or 0), end


def comparable(units: list[str], language: str) -> list[Item]:
    """The units as comparable tokens. A text without numbers gives exactly one token per word."""
    english = language == "en"
    pieces = _pieces(units, english)
    items: list[Item] = []
    i = 0
    while i < len(pieces):
        piece = pieces[i]
        if (ordinal := _ordinal(piece.text, english)) is not None:
            items.append(Item(f"{ordinal}o", piece.unit, piece.unit))
            i += 1
            continue
        if piece.number is None and piece.text != "mil":
            items.append(Item(piece.text, piece.unit, piece.unit))
            i += 1
            continue
        value, end = _read_number(pieces, i, english)
        # «twenty twenty-six» and «nineteen eighty-four» are years said in two halves.
        if english and 10 <= value <= 99 and not pieces[end - 1].ends and end < len(pieces) and not piece.text.isdigit() \
                and (pieces[end].number or 0) >= 10 and not pieces[end].text.isdigit():
            half, after = _read_number(pieces, end, english)
            if 10 <= half <= 99:
                value, end = value * 100 + half, after
        items.append(Item(str(value), piece.unit, pieces[end - 1].unit))
        i = end
    return items
