"""Search in Portuguese, tolerant to accent, plural and word ending. No model and no network: words, a short glossary
for the English titles of the catalogues, and a weight for how rare each word is."""
from __future__ import annotations

import json
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from .contract import KINDS, name_of

IGNORED = set("a o as os um uma uns umas de da do das dos em no na nos nas com sem para por e ou que se ao the of".split())
PLURALS = (("oes", "ao"), ("aes", "ao"), ("ais", "al"), ("eis", "el"), ("ns", "m"), ("res", "r"), ("zes", "z"), ("s", ""))
ENDINGS = ("ando", "endo", "indo", "ar", "er", "ir", "a", "e", "o")
KIND_WORDS = {"musica": "track", "sonoro": "sound", "barulho": "sound", "ruido": "sound", "pessoa": "character", "movel": "object", "textura": "material", "cenario": "place",
              "ambiente": "place", "narrador": "voice", "logotipo": "brand", "logo": "brand"}


def words(text: str) -> list[str]:
    plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))
    # one word, or its «fi» would answer for every Wi-Fi
    return re.findall(r"[a-z0-9]+", re.sub(r"\blo[- ]fi\b", "lofi", plain))


@lru_cache(maxsize=None)
def stem(word: str) -> str:
    """The part two forms of a word share: balcão/balcões, acena/acenar, calma/calmo. Rough, and applied to both sides."""
    if len(word) > 3:
        word = next((word[:-len(end)] + new for end, new in PLURALS if word.endswith(end)), word)
    return next((word[:-len(end)] for end in ENDINGS if word.endswith(end) and len(word) - len(end) >= 4), word)


@lru_cache(maxsize=None)
def _glossary() -> dict[str, set[str]]:
    data = json.loads((Path(__file__).with_name("glossary.json")).read_text(encoding="utf-8"))["words"]
    return {stem(k): {stem(w) for v in values for w in words(v)} for k, values in data.items()}


@lru_cache(maxsize=None)
def _kinds() -> dict[str, str]:
    single = {label: kind for kind, label in KINDS.items() if " " not in label}
    return {stem(words(w)[0]): kind for w, kind in {**single, **KIND_WORDS}.items()}


def _fields(card: dict) -> list[tuple[float, bool, list[str]]]:
    """(weight, whether the glossary applies, words). A name is an English code (`data.counter-metric` is a number that
    counts, not a balcão), so only what is written for people is translated."""
    return [(3.0, True, words(card["title"])), (3.0, False, words(name_of(card))), (2.0, True, words(" ".join(card["tags"]))),
            (1.0, True, words(card["summary"])), (1.0, False, words(f"{card['module']} {card['style']} {card['owner']}"))]


def _match(word: str, card: dict, fields) -> float:
    """How well one word of the search fits the card, 0 for not at all."""
    # The kind says more than a translated tag (2.0 * 0.8): «pessoa» is a character before the icon of a person.
    root, alike = stem(word), _glossary().get(stem(word), set())
    best = 1.7 if _kinds().get(root) == card["kind"] else 0.0
    for weight, translated, found in fields:
        for w in found:
            fit = 1.0 if stem(w) == root else 0.8 if translated and stem(w) in alike else 0.6 if len(word) >= 4 and w.startswith(word) else 0.0
            best = max(best, weight * fit)
    return best


def _version(card: dict) -> tuple:
    return tuple((0, int(p)) if p.isdigit() else (1, p) for p in re.split(r"[.-]", card["version"]))


def newest(cards: list[dict]) -> list[dict]:
    """One card per item, the last version: the older ones exist for the documents that already use them."""
    best: dict[str, dict] = {}
    for c in cards:
        key = c["id"].split("@")[0]
        if key not in best or _version(best[key]) < _version(c):
            best[key] = c
    return list(best.values())


def search(cards: list[dict], text: str) -> tuple[list[dict], str]:
    """(cards from the best to the worst, ""). When none has every word: the ones with the rarest word that exists, and
    that word. A word that only names a kind («trilha», «personagem») is the last choice: it says little."""
    asked = [w for w in dict.fromkeys(words(text)) if w not in IGNORED]
    if not asked:
        raise ValueError("escreva pelo menos uma palavra para procurar")
    fits = []
    for card in cards:
        fields = _fields(card)
        fits.append((card, [_match(w, card, fields) for w in asked]))
    count = [sum(1 for _, f in fits if f[i]) for i in range(len(asked))]
    rare = [math.log(1 + len(cards) / n) if n else 0.0 for n in count]
    whole = [(c, f) for c, f in fits if all(f)]
    found, kept = whole, ""
    if not whole and any(count):
        key = max((i for i in range(len(asked)) if count[i]), key=lambda i: (stem(asked[i]) not in _kinds(), rare[i]))
        found = [(c, f) for c, f in fits if f[key]]
        kept = asked[key]
    # At the same score the piece comes before the scene that has it inside.
    ranked = sorted(found, key=lambda cf: (-sum(a * b for a, b in zip(cf[1], rare)), cf[0]["kind"] == "template", cf[0]["title"].lower(), cf[0]["id"]))
    return [c for c, _ in ranked], kept
