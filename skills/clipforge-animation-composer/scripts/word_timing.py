"""The transcript in frames: which words each scene has, and where the voice really stops.

The word indexes of the transcript stay the only temporal authority (docs/index.html#contratos); the audio only shows the
pause that Whisper hides, because the end it gives to a word usually touches the start of the next one.
"""
from __future__ import annotations

import array
import json
import math
import re
import sys
import wave
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from narrative_file import ComposerError, is_silent, paragraphs_of, spoken_scenes, tokens
from spoken_numbers import comparable

FPS = 30
SENTENCE_END = re.compile(r"[.?!…]+[\"”’')\]]*$")
# Windows of 10 ms; speech is what stays within 35 dB of the loud parts of the same narration, never below -55 dBFS.
WINDOW_SECONDS = 0.01
SPEECH_BELOW_LOUD_DB = 35.0
SPEECH_FLOOR_DB = -55.0
# A click of one window is not a word.
MIN_SPEECH_WINDOWS = 3
# From here on, a stretch said wrong is worth hearing again.
WELL_SPOKEN = 0.8


def frame_floor(seconds: float) -> int:
    micro = int(seconds * 1_000_000 + 0.5)  # round half up, as the contract does
    return micro * FPS // 1_000_000


def frame_ceil(seconds: float) -> int:
    micro = int(seconds * 1_000_000 + 0.5)
    return -(-micro * FPS // 1_000_000)


def word_end_frame(start: float, end: float) -> int:
    """End frame of a word in the document timeline: max(ceil(end), floor(start) + 1)."""
    return max(frame_ceil(end), frame_floor(start) + 1)


def transcript_words(data: Any) -> list[dict[str, Any]]:
    words = data["words"] if isinstance(data, dict) else data
    return [{"index": w["index"], "text": w["text"], "start": w["startSeconds"], "end": w["endSeconds"]} for w in words]


def load_transcript(path: Path) -> list[dict[str, Any]]:
    return transcript_words(json.loads(path.read_text(encoding="utf-8-sig")))


def _match(texts: list[str], words: list[dict[str, Any]], language: str) -> list[dict[str, Any]]:
    """For each text, in order: how many of its words were heard, and the last word of the transcript that is its own."""
    script = []
    for owner, text in enumerate(texts):
        # Splitting at spaces keeps «R$ 5,50» and «1.500» whole for the reading of the numbers.
        script += [(owner, item) for item in comparable(_joined_signs(text), language)]
    heard = comparable([w["text"] for w in words], language)
    matcher = SequenceMatcher(a=[item.text for _, item in script], b=[item.text for item in heard], autojunk=False)
    found: list[dict[str, Any]] = [{"heardLast": None, "missed": 0} for _ in texts]
    matched = set()
    own: set[int] = set()
    for block in matcher.get_matching_blocks():
        for k in range(block.size):
            matched.add(block.a + k)
            owner = found[script[block.a + k][0]]
            last = heard[block.b + k].last
            own.update(range(heard[block.b + k].first, last + 1))
            owner["heardLast"] = last if owner["heardLast"] is None else max(owner["heardLast"], last)
    missed_units: list[set[int]] = [set() for _ in texts]
    for k, (owner, item) in enumerate(script):
        if k not in matched:
            missed_units[owner].update(range(item.first, item.last + 1))
    for owner, text in enumerate(texts):
        found[owner]["own"] = own
        found[owner]["expected"] = len(tokens(text))
        found[owner]["matched"] = max(0, found[owner]["expected"] - len(missed_units[owner])) if found[owner]["heardLast"] is not None else 0
    return found


def _joined_signs(text: str) -> list[str]:
    return re.sub(r"(R\$|US\$|\$|€)\s+(?=\d)", r"\1", text).split()


def align_scenes(narrative: dict[str, Any], words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Maps each spoken scene onto transcript word indexes.

    Whisper may split, merge or respell words, so this is a proposal: sequence-match the
    normalised tokens, take the last matched token of each scene as `wordEnd` and the first
    word after the previous scene as `wordStart`. The agent must read the result against
    `words` before writing timing. A silent scene has no words: its duration is its own.
    """
    scenes = spoken_scenes(narrative)
    found = _match([scene["narration"] for scene in scenes], words, narrative.get("language", "pt-BR"))
    results: list[dict[str, Any]] = []
    previous_end = -1
    for si, (scene, item) in enumerate(zip(scenes, found)):
        count, matched = item["expected"], item["matched"]
        if item["heardLast"] is None:
            results.append({"name": scene["name"], "wordStart": None, "wordEnd": None, "matched": 0,
                            "expected": count, "note": "nenhuma palavra casou"})
            continue
        last_scene = si == len(scenes) - 1
        # The last scene keeps everything that is left of the narration.
        end = len(words) - 1 if last_scene else item["heardLast"]
        start = previous_end + 1
        note = ""
        if not SENTENCE_END.search(words[end]["text"]) and not last_scene:
            note = "wordEnd não termina em fim de frase; confira"
        if matched < WELL_SPOKEN * count:
            note = (note + "; " if note else "") + f"só {matched} de {count} palavras casaram"
        results.append({"name": scene["name"], "wordStart": start, "wordEnd": end, "matched": matched,
                        "expected": count, "note": note,
                        "text": " ".join(w["text"] for w in words[start:end + 1])})
        previous_end = end
    by_name = {r["name"]: r for r in results}
    return [{"name": scene["name"], "durationFrames": max(1, round(scene["durationSeconds"] * FPS))} if is_silent(scene)
            else by_name[scene["name"]] for scene in narrative["scenes"]]


# ------------------------------------------------------------------------- the audio

def loudness_windows(path: Path) -> list[float]:
    """dBFS of each 10 ms of a 16-bit PCM WAV, as the narration of the API is."""
    with wave.open(str(path), "rb") as wav:
        if wav.getsampwidth() != 2:
            raise ComposerError(f"{path}: esperado WAV PCM de 16 bits")
        channels, rate = wav.getnchannels(), wav.getframerate()
        samples = array.array("h")
        samples.frombytes(wav.readframes(wav.getnframes()))
    if sys.byteorder == "big":
        samples.byteswap()
    size = max(1, round(rate * WINDOW_SECONDS)) * channels
    levels = []
    for at in range(0, len(samples), size):
        window = samples[at:at + size]
        mean = sum(s * s for s in window) / len(window)
        levels.append(10 * math.log10(mean / 32768**2) if mean else -120.0)
    return levels


def speech_windows(levels: list[float]) -> list[bool]:
    """Which windows have voice, relative to the loud parts of the same narration."""
    if not levels:
        return []
    loud = sorted(levels)[int(len(levels) * 0.95)] if len(levels) > 1 else levels[0]
    floor = max(SPEECH_FLOOR_DB, loud - SPEECH_BELOW_LOUD_DB)
    voiced = [level > floor for level in levels]
    start = None
    for i in range(len(voiced) + 1):
        if i < len(voiced) and voiced[i]:
            start = i if start is None else start
        elif start is not None:
            if i - start < MIN_SPEECH_WINDOWS:
                voiced[start:i] = [False] * (i - start)
            start = None
    return voiced


def real_end(voiced: list[bool], start: float, limit: float) -> float | None:
    """When the voice stops before `limit`, looking back from it but never before `start`."""
    first, at = int(start / WINDOW_SECONDS), min(len(voiced), int(limit / WINDOW_SECONDS + 1e-6))
    while at > first and not voiced[at - 1]:
        at -= 1
    return at * WINDOW_SECONDS if at > first else None


def add_pauses(results: list[dict[str, Any]], words: list[dict[str, Any]], voiced: list[bool]) -> None:
    """In each spoken scene: when the voice really stops, the pause until the next word, and the `tailFrames` that holds
    the picture through that pause without covering the first word of the next scene. Silent scenes in the way take
    their own frames of the pause first."""
    audio_end = len(voiced) * WINDOW_SECONDS
    for i, r in enumerate(results):
        if r.get("wordEnd") is None:
            continue
        last = words[r["wordEnd"]]
        following = words[r["wordEnd"] + 1]["start"] if r["wordEnd"] + 1 < len(words) else None
        until = audio_end if following is None else following
        stop = real_end(voiced, last["start"], until)
        if stop is None:
            continue                                     # no voice where Whisper put the word: nothing honest to say
        r["speechEndSeconds"] = round(stop, 2)
        r["speechEndFrame"] = frame_ceil(stop)
        r["pauseSeconds"] = round(max(0.0, until - stop), 2)
        if following is None:
            continue
        silent = 0
        for later in results[i + 1:]:
            if "durationFrames" not in later:
                break
            silent += later["durationFrames"]
        room = frame_floor(following) - word_end_frame(last["start"], last["end"]) - silent
        r["tailFrames"] = max(0, room)
        if silent and room < 0:
            r["note"] = "; ".join(filter(None, [r["note"], f"a cena sem fala depois dela não cabe na pausa: faltam {-room} quadros"]))


# ----------------------------------------------------------- what was said, right after it

def check_speech(narrative: dict[str, Any], words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per paragraph of the script: how much of it Whisper heard, what it heard there and how many words were too many."""
    rows = [{"scene": scene["name"], "text": p["text"]} for scene in spoken_scenes(narrative) for p in paragraphs_of(scene)]
    found = _match([row["text"] for row in rows], words, narrative.get("language", "pt-BR"))
    at = 0
    lost = False
    for i, (row, item) in enumerate(zip(rows, found)):
        row.update(matched=item["matched"], expected=item["expected"], ok=item["matched"] >= WELL_SPOKEN * item["expected"])
        if item["heardLast"] is None:
            row["heard"] = ""
            lost = True
            continue
        end = len(words) - 1 if i == len(rows) - 1 else max(at - 1, item["heardLast"])
        row["heard"] = " ".join(w["text"] for w in words[at:end + 1])
        # After a paragraph nobody recognised, the words before the first one of this may be of that one.
        start = next((k for k in range(at, end + 1) if k in item["own"]), at) if lost else at
        # A word misheard is one missing and one too many: only what is left over was said and is not in the script.
        extra = max(0, sum(k not in item["own"] for k in range(start, end + 1)) - (item["expected"] - item["matched"]))
        lost = False
        if extra:
            row["extra"] = extra
            row["ok"] = row["ok"] and extra <= (1 - WELL_SPOKEN) * item["expected"]
        at = end + 1
    return rows


def unchecked_speech(narrative: dict[str, Any]) -> list[dict[str, Any]]:
    """The rows of a narration nobody heard without the script in hand: `ok` null is neither right nor wrong."""
    return [{"scene": scene["name"], "text": p["text"], "ok": None} for scene in spoken_scenes(narrative) for p in paragraphs_of(scene)]


def speech_lines(rows: list[dict[str, Any]], doubts: int = 0) -> list[str]:
    """`doubts`: the smaller differences the API pointed out, word by word (`left` of the spelling)."""
    if any(row["ok"] is None for row in rows):
        return [f"ATENÇÃO: fala NÃO conferida nos {len(rows)} trechos; ouça todos antes de montar"]
    bad = [row for row in rows if not row["ok"]]
    if not bad and doubts:
        return [f"fala conferida: nenhum dos {len(rows)} trechos saiu muito diferente do roteiro; ouça os {doubts} pontos listados acima"]
    if not bad:
        return [f"fala conferida: os {len(rows)} trechos saíram como no roteiro"]
    return [f"ATENÇÃO: {len(bad)} de {len(rows)} trechos podem ter saído errados; ouça antes de montar:"] + [
        f"  {row['scene']}: roteiro «{row['text']}» · ouvido «{row['heard'] or '(nada parecido)'}» ({row['matched']} de {row['expected']} palavras{f", {row['extra']} a mais" if row.get("extra") else ""})"
        for row in bad]
