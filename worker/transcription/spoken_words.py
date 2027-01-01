"""What a recording needs before its words are kept: whole numbers, and a word that starts when the voice does.

Only arithmetic over words and voice probabilities, so the rules are tested without a model. A narration never comes here: its
voice has no room around it, and its transcript must stay as it was (docs/index.html#transcricao).
"""
from __future__ import annotations

import math
import re
from difflib import SequenceMatcher

FRAME_SECONDS = 0.032            # a frame of the voice detector: 512 samples at 16 kHz
VOICE = 0.5
# A pause has a frame that is surely silent: between the two values the detector is only in doubt, as under loud music.
SILENCE = 0.2
# A consonant closes the mouth for up to about 0.15 s in the middle of a word; a pause is longer.
PAUSE_FRAMES = 6
# The detector itself is late or early by a few hundredths: less than this is not worth a change.
LEAST_MOVE = 0.1
# What a word that was all in the silence keeps of its length, right before the voice.
SHORT_WORD = 0.2
SAME_BREATH = 0.1
# How much of its letters a word must share with the name that takes its place.
ALIKE = 0.3
VERY_ALIKE = 0.6
NAME_PIECES = 8                  # the most words of a name


def ends_a_number(before: str, piece: str) -> bool:
    """`,000` after `$250`. Whisper starts every new word with a space, so a piece without one belongs to the word before it."""
    return bool(re.match(r"[.,]\d", piece) and re.search(r"\d$", before))


def with_names(words: list[dict], hinted: list[dict], names: list[str]) -> list[dict]:
    """The words of the plain pass with the names as the pass that was told them wrote them.

    Told even four names, Whisper sometimes skips half a minute of speech, or hears a name where none was said. So the plain pass is
    the one that counts, and from the other comes only a whole name, in place of what the plain pass heard there. No word is lost, and
    a common word that is also in a name, like the article of «The Rock», changes nothing on its own."""
    def letters(text: str) -> str:
        return re.sub(r"[^\w]", "", text.lower())

    def likeness(one: str, other: str) -> float:
        return SequenceMatcher(None, one, other, autojunk=False).ratio()

    def nearest(first: int, last: int, text: str) -> int | None:
        """The word of a stretch that sounds like `text`, unless it says only a part of it and its neighbour the rest."""
        place = max(range(first, last), key=lambda index: likeness(plain[index], text))
        alike = likeness(plain[place], text)
        pairs = [plain[at] + plain[at + 1] for at in (place - 1, place) if first <= at and at + 1 < last]
        return place if alike >= VERY_ALIKE and all(likeness(pair, text) <= alike for pair in pairs) else None

    expected = {letters(name) for name in names} - {""}
    plain, told = [letters(word["text"]) for word in words], [letters(word["text"]) for word in hinted]
    same: dict[int, int] = {}                            # a word of the other pass -> the word of this one in its place
    lost: dict[int, tuple[int, int]] = {}                # or the stretch where it is, when the other pass has more or fewer words there
    for change, first, last, start, end in SequenceMatcher(None, plain, told, autojunk=False).get_opcodes():
        for at in range(start, end):
            if change == "equal" or change == "replace" and last - first == end - start:
                same[at] = first + at - start
            elif change == "replace":
                lost[at] = (first, last)

    result = [dict(word) for word in words]
    at = 0
    while at < len(told):
        # Whisper cuts a name where it has a space, a hyphen or an apostrophe, so it is known by its letters.
        end = next((end for end in range(min(len(told), at + NAME_PIECES), at, -1) if "".join(told[at:end]) in expected), None)
        if end is None:
            at += 1
            continue
        run = range(at, end)
        at = end
        if all(index in same for index in run):
            if not all(likeness(plain[same[index]], told[index]) >= ALIKE for index in run):
                continue
            places = {index: same[index] for index in run}
        else:
            stretches = {lost[index] for index in run if index in lost}
            whole = nearest(*next(iter(stretches)), "".join(told[index] for index in run)) if len(stretches) == 1 and all(index in lost for index in run) else None
            places = {index: whole if whole is not None else same[index] if index in same else nearest(*lost[index], told[index]) if index in lost else None
                      for index in run}
            if None in places.values() or whole is None and len(set(places.values())) != len(run):
                continue
        for place in sorted(set(places.values())):
            name = "".join((" " if text[0].isalnum() else "") + text for text in (hinted[index]["text"] for index in run if places[index] == place))
            name = re.search(r"\w(?:.*\w)?", name).group()
            result[place]["text"] = re.sub(r"\w(?:.*\w)?", lambda _: name, words[place]["text"], count=1)
    return result


def voice_returns(voice: list[float], start: float, end: float) -> float | None:
    """When the voice comes back, for the last time between two moments, after a pause that may have begun before them."""
    for at in range(min(math.ceil(end / FRAME_SECONDS), len(voice)) - 1, max(math.ceil(start / FRAME_SECONDS), PAUSE_FRAMES) - 1, -1):
        pause = voice[at - PAUSE_FRAMES:at]
        if voice[at] >= VOICE > max(pause) and min(pause) < SILENCE:
            return at * FRAME_SECONDS
    return None


def starts_at_the_voice(words: list[dict], voice: list[float], offset: float = 0.0) -> list[dict]:
    """Whisper gives the pause before a word to the word, and its caption comes before the voice. The word starts where the voice
    comes back inside it, never after its own end; one that is all in that pause goes to right before it. Nothing else changes.

    `offset`: the time of the words where the sound of `voice` begins."""
    fixed = [dict(word) for word in words]
    for at, word in enumerate(fixed):
        back = voice_returns(voice, word["start"] - offset, word["end"] - offset)
        if back is None:
            continue
        back = round(back + offset, 3)
        before = fixed[at - 1] if at else None
        if before and word["start"] - before["end"] < SAME_BREATH and before["end"] <= back:
            first, last = (int((time - offset) / FRAME_SECONDS) for time in (before["start"], back))
            start = round(back - min(before["end"] - before["start"], SHORT_WORD), 3)
            if max(voice[first:last], default=1.0) < VOICE and start - before["start"] >= LEAST_MOVE:
                before.update(start=start, end=back)
                word["start"] = back
        if back - word["start"] >= LEAST_MOVE:
            word["start"] = back
    return fixed


def span(words: list[dict], start: float, end: float, duration: float) -> tuple[int, int, float, float]:
    """The words a piece replaces, as `words[first:last]`, and the sound to hear: every word it touches, up to its neighbours."""
    first = next((at for at, word in enumerate(words) if word["end"] > start), len(words))
    last = next((at for at, word in enumerate(words) if at >= first and word["start"] >= end), len(words))
    inside = words[first:last]
    begin = min([start, *(word["start"] for word in inside)])
    finish = max([end, *(word["end"] for word in inside)])
    return (first, last, max(begin, max((word["end"] for word in words[:first]), default=0.0)),
            min(finish, words[last]["start"] if last < len(words) else duration, duration))


def within(words: list[dict], start: float, end: float) -> list[dict]:
    """The words of a piece kept inside it, so they never cross the ones around it."""
    return [{**word, "start": round(min(max(word["start"], start), end), 3), "end": round(min(max(word["end"], start), end), 3)} for word in words]
