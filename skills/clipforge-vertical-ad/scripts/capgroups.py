"""Caption groups of the words stage: how the words of a take become groups on screen, and
<work>/captions.json, the versioned description of those groups for readers outside the page.

captions.js (window.CAPS) is what the overlay draws and may still be split by captions.fitSafe.
captions.json (`clipforge.vertical-ad-captions` v1, docs/index.html#contratos) says which words of
which take each group holds, so a board or a check can pick the group changes and the highlighted
words without repeating the grouping rule. It is written by build.py and never read back by it.

Pure functions: no file, FFmpeg or browser here except read().
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SCHEMA, VERSION = "clipforge.vertical-ad-captions", 1

# captions.joinShort: articles, prepositions and conjunctions of one or two letters, which read badly
# alone on screen or as the last word of a group. Verbs of the same length («é», «há», «is») are not here.
SHORT = {
    "pt": frozenset("a o e as os um de do da no na em ou se ao à às".split()),
    "en": frozenset("a an of to in on or at by as if".split()),
}


def _norm(text: str) -> str:
    return re.sub(r"[^\w]", "", text.lower())


def _ends(text: str, marks: str) -> bool:
    return text[-1:] in marks if text else False


def group_words(words: list[dict], max_words: int, join_short: bool = False, lang: str = "pt") -> list[list[int]]:
    """Indexes of `words` ({text, group, close}) per caption group.

    `|` marks in the take text win (`group` set: never divided except at a sentence end); words
    without a mark are grouped greedily up to max_words, breaking at punctuation. `join_short`
    touches only the unmarked words: a short connective does not close a group at the limit (it goes
    with the word after it) nor stays alone (it joins its neighbour), and a group it makes longer has
    at most max_words + 1 words. Off, the groups are exactly the historical ones."""
    short = SHORT.get(lang.split("-")[0].lower(), frozenset()) if join_short else frozenset()

    def is_short(i: int) -> bool:
        return words[i].get("group") is None and _norm(words[i]["text"]) in short

    groups: list[list[int]] = []
    cur: list[int] = []
    limit = max_words

    def flush(keep: int = 0) -> None:
        nonlocal cur, limit
        cut = len(cur) - keep
        if cut > 0:
            groups.append(cur[:cut])
        cur, limit = cur[cut:], max_words + (1 if keep else 0)

    for i, w in enumerate(words):
        if cur and w.get("group") is not None and w["group"] != words[cur[-1]].get("group"):
            flush()
        cur.append(i)
        more = i + 1 < len(words)
        if w.get("group") is None and _ends(w["text"], ".!?,;:"):
            flush()
        elif w.get("group") is None and len(cur) >= limit:
            carry = is_short(i) and more and not w.get("close")
            if carry and all(is_short(j) for j in cur) and len(cur) <= max_words:
                limit = max_words + 1              # only connectives so far: wait for their word
            else:
                flush(keep=1 if carry and len(cur) > 1 else 0)
        elif w.get("close"):
            flush()            # captions.dropBackground: the removed word after it ended a sentence
        elif w.get("group") is not None and _ends(w["text"], ".!?") and more and words[i + 1].get("group") == w["group"]:
            flush()            # a sentence end inside a marked group still closes it
    flush()
    return _join_alone(words, groups, max_words + 1, is_short) if short else groups


def _join_alone(words: list[dict], groups: list[list[int]], cap: int, is_short) -> list[list[int]]:
    """A group left with connectives only (cut by punctuation or by the end of the take) joins the
    group before it, or else the one after, when no sentence ends between them and `cap` allows."""
    out: list[list[int]] = []
    todo = [list(g) for g in groups]
    while todo:
        g = todo.pop(0)
        if all(is_short(i) for i in g):
            prev, nxt = out[-1] if out else None, todo[0] if todo else None

            def fits(first: list[int], second: list[int]) -> bool:
                return (len(first) + len(second) <= cap and not _ends(words[first[-1]]["text"], ".!?")
                        and not words[first[-1]].get("close") and all(words[i].get("group") is None for i in first + second))

            if prev and not _ends(words[prev[-1]]["text"], ",;:") and fits(prev, g):
                prev.extend(g)
                continue
            if nxt and fits(g, nxt):
                todo[0] = g + nxt
                continue
        out.append(g)
    return out


def document(fps: int, frames: int, max_words: int, join_short: bool, groups: list[dict], synthetic: bool = False) -> dict:
    """captions.json. `groups`: {take, start, end, words: [{index, text, start, keyword}], hidden}
    in output seconds; `index` is the word's place in the take (timing.js words, words.json)."""
    doc = {"schema": SCHEMA, "version": VERSION, "fps": fps, "frames": frames, "maxWords": max_words, "joinShort": join_short,
           "groups": groups}
    if synthetic:
        doc["synthetic"] = True
    return doc


def problems(doc) -> list[str]:
    """Why `doc` is not a valid captions.json v1 (empty: valid). Unknown keys are accepted, as the
    contract is additive."""
    def num(x) -> bool:
        return isinstance(x, (int, float)) and not isinstance(x, bool)

    def whole(x, low: int) -> bool:
        return isinstance(x, int) and not isinstance(x, bool) and x >= low

    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        return [f"schema deve ser {SCHEMA}"]
    if doc.get("version") != VERSION or isinstance(doc.get("version"), bool):
        return [f"version {doc.get('version')!r} desconhecida (esperada {VERSION})"]
    out = [f"{k} deve ser inteiro >= 1" for k in ("fps", "frames", "maxWords") if not whole(doc.get(k), 1)]
    out += [] if isinstance(doc.get("joinShort"), bool) else ["joinShort deve ser true ou false"]
    out += [] if isinstance(doc.get("synthetic", False), bool) else ["synthetic deve ser true ou false"]
    if not isinstance(doc.get("groups"), list):
        return out + ["groups deve ser uma lista"]
    last_start, last_index = -1.0, {}
    for i, g in enumerate(doc["groups"]):
        at = f"groups[{i}]"
        if not isinstance(g, dict) or not isinstance(g.get("take"), str) or not g["take"]:
            out.append(f"{at}.take deve ser o id do trecho")
            continue
        if not (num(g.get("start")) and num(g.get("end")) and 0 <= g["start"] < g["end"]):
            out.append(f"{at}: start e end devem ser segundos, com start < end")
        elif g["start"] < last_start:
            out.append(f"{at}: começa antes do grupo anterior")
        else:
            last_start = g["start"]
        if not isinstance(g.get("hidden", False), bool):
            out.append(f"{at}.hidden deve ser true ou false")
        if not isinstance(g.get("words"), list) or not g["words"]:
            out.append(f"{at}.words deve ter pelo menos uma palavra")
            continue
        for j, w in enumerate(g["words"]):
            if not (isinstance(w, dict) and isinstance(w.get("text"), str) and w["text"] and num(w.get("start"))
                    and whole(w.get("index"), 0) and isinstance(w.get("keyword"), bool)):
                out.append(f"{at}.words[{j}] deve ter index, text, start e keyword")
            elif w["index"] <= last_index.get(g["take"], -1):
                out.append(f"{at}.words[{j}].index fora de ordem no trecho {g['take']}")
            else:
                last_index[g["take"]] = w["index"]
    return out


def read(path: Path) -> dict:
    """A valid captions.json, or ValueError with every problem."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError(f"captions.json ilegível ({path}): {e}") from None
    bad = problems(doc)
    if bad:
        raise ValueError(f"captions.json inválido ({path}): " + "; ".join(bad))
    return doc
