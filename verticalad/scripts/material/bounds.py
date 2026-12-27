"""Suggested take bounds, pause splits and cut points from the energy of the voice around the words.

Usage (from the repository root):
    python verticalad/scripts/material/bounds.py EDIT --work DIR [--takes R1,R2]
        [--cut R2:imagens] [--pad 1.0] [--pause 0.8] [--json PATH]

Why: Whisper word edges are not cut points. The first word starts 0.25-0.34 s early and the last one
stretches up to 0.8 s (references/pitfalls.md, item 3). In the Cygana «site feito por IA» of 07/12,
frente B set the start and end of every take by hand from the energy of the voice, with numpy,
and split a take at a 1.1 s pause. Frente A spent ~15 min on a cut where the speech ran on without a
pause: the deepest valley after «imagens» was still -18 dB, and the point came from the spectrum,
at the start of the «s» of «mostra». This script does the same for every voice take of an edit.

For each voice take it reads the words (the words stage's <work>/words.json when timing.js still
has the take's current `src`, else the shared Whisper cache of media_cache; never Whisper itself) and
the take's source audio with --pad seconds on each side, and reports:

- `suggest`: `src [start, end]` from the energy: the voice onset before the first word minus LEAD,
  and the offset after the last word plus TAIL, each held at half the silence to the neighbouring
  voice. The window goes past the current bounds, so a take that cuts a syllable gets a wider
  suggestion. Without words in any cache, the first and last voiced runs inside the take are used.
- `pauses`: silences of --pause seconds or more (0.8 by default) between two words: the take can
  be split there, and both pieces are given.
- edges where the voice runs on past the first or last word without a pause (another sentence,
  JOIN_S or more of voice), and every --cut TAKE:word (after that word): a cut point between two
  words, at the energy valley when it reaches the silence threshold, else at the start (or, when
  the word itself ends in s/z/x, the end) of a fricative, the 3-8 kHz band dominating.

It never changes the edit: copy the numbers into edit.json after listening. Text on stdout, the
same data as JSON in --json (default <work>/review/bounds.json). Runs outside the Whisper queue.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib  # noqa: E402
import media_tools  # noqa: E402
import speech  # noqa: E402

SR = 32000              # analysis rate: the fricative band goes up to 8 kHz
HOP = 0.01              # energy frame step (s)
WIN = 0.025             # energy frame length (s)
LEAD = 0.06             # kept before the voice onset (the attack of a plosive)
TAIL = 0.12             # kept after the voice offset (the decay of the last syllable)
PAUSE_S = 0.8           # a silence this long between two words splits the take (Cygana frente B: 1.1 s)
JOIN_S = 0.6            # voice running this far past the edge word: the speech goes on without a pause
DIP_S = 0.08            # unvoiced gaps shorter than this are inside a word (stop consonants)
EARLY_S = 0.4           # how far a Whisper start may be early (or an end late, x2) before the voice
HF_BAND = (3000.0, 8000.0)
HF_RATIO = 0.5          # share of the frame power in HF_BAND for a fricative frame
FRIC_MIN_S = 0.03
SIBILANT_END = re.compile(r"[szx]\W*$", re.IGNORECASE)


# ---------------------------------------------------------------- energy (pure)

@dataclass
class Energy:
    t0: float               # source time of frame 0's centre
    db: np.ndarray          # frame energy, dB (smoothed over 3 frames)
    hf: np.ndarray          # share of the frame power in HF_BAND
    floor: float            # noise floor (10th percentile)
    thr: float              # voice threshold

    def t(self, i: int) -> float:
        return self.t0 + i * HOP

    def i(self, t: float) -> int:
        return int(np.clip(round((t - self.t0) / HOP), 0, len(self.db) - 1))

    def voiced(self) -> np.ndarray:
        v = self.db >= self.thr
        # close short dips (stops inside a word)
        gap = int(round(DIP_S / HOP))
        idx = np.nonzero(v)[0]
        for a, b in zip(idx[:-1], idx[1:]):
            if 1 < b - a <= gap:
                v[a:b] = True
        return v


def analyse(a: np.ndarray, sr: int, t0: float = 0.0) -> Energy:
    """10 ms frames of a mono signal starting at source time t0."""
    n, hop = int(round(WIN * sr)), int(round(HOP * sr))
    if len(a) < n:
        a = np.pad(a, (0, n - len(a)))
    count = 1 + (len(a) - n) // hop
    idx = np.arange(n)[None, :] + hop * np.arange(count)[:, None]
    frames = a[idx] * np.hanning(n)[None, :]
    spec = np.abs(np.fft.rfft(frames, axis=1)) ** 2
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    band = (freqs >= HF_BAND[0]) & (freqs <= min(HF_BAND[1], sr / 2))
    total = spec.sum(axis=1) + 1e-20
    hf = spec[:, band].sum(axis=1) / total
    db = 10 * np.log10(np.mean(frames ** 2, axis=1) / np.mean(np.hanning(n) ** 2) + 1e-12)
    db = np.convolve(np.pad(db, 1, mode="edge"), np.ones(3) / 3, mode="valid")
    floor, peak = float(np.percentile(db, 10)), float(np.percentile(db, 98))
    thr = max(floor + 8.0, peak - 40.0)
    return Energy(t0 + WIN / 2, db, hf, floor, thr)


def runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """[(i0, i1)) of the True runs."""
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))


def voice_run_at(en: Energy, voiced: np.ndarray, t: float, search: float, after: bool) -> tuple[int, int] | None:
    """The voiced run that holds t, else the nearest one within `search` s on the preferred side
    (after t for a first word, whose Whisper start is early; before t for a last word, whose end is
    stretched), else the nearest on the other side, else None."""
    i = en.i(t)
    rs = runs(voiced)
    for a, b in rs:
        if a <= i < b:
            return a, b
    fwd = [(a - i, (a, b)) for a, b in rs if a > i and (a - i) * HOP <= search]
    back = [(i - b + 1, (a, b)) for a, b in rs if b <= i and (i - b + 1) * HOP <= search]
    for side in ((fwd, back) if after else (back, fwd)):
        if side:
            return min(side)[1]
    return None


def cut_point(en: Energy, t0: float, t1: float, before: str | None = None) -> dict:
    """Where to cut between two words in [t0, t1] (source seconds). `before` is the text of the word
    that ends there (a word ending in s/z/x keeps its own fricative)."""
    a, b = en.i(t0), en.i(t1) + 1
    seg = en.db[a:b]
    iv = a + int(np.argmin(seg))
    valley = {"t": round(en.t(iv), 3), "db": round(float(en.db[iv]), 1), "aboveThr": round(float(en.db[iv] - en.thr), 1)}
    fr = (en.hf[a:b] >= HF_RATIO) & (en.db[a:b] >= en.floor + 6.0)
    fric = next(((a + x, a + y) for x, y in runs(fr) if (y - x) * HOP >= FRIC_MIN_S), None)
    out = {"window": [round(t0, 3), round(t1, 3)], "valley": valley,
           "fricative": [round(en.t(fric[0]) - HOP / 2, 3), round(en.t(fric[1]) - HOP / 2, 3)] if fric else None}
    if en.db[iv] < en.thr:
        out.update(t=valley["t"], why="vale abaixo do limiar de voz (pausa curta)")
    elif fric and before and SIBILANT_END.search(before):
        out.update(t=round(out["fricative"][1] + 0.01, 3), why=f"fim da fricativa de «{before}» (3–8 kHz)")
    elif fric:
        out.update(t=round(out["fricative"][0] - 0.01, 3), why="antes do início da fricativa (3–8 kHz)")
    else:
        out.update(t=valley["t"], why=f"vale de energia ({valley['aboveThr']:+.1f} dB sobre o limiar)")
    return out


# ---------------------------------------------------------------- one take (pure)

def take_bounds(en: Energy, words: list[dict], cur: tuple[float, float], pause: float = PAUSE_S) -> dict:
    """Suggested bounds of one take. `words`: [{text, start, end}] in SOURCE seconds, in order (may
    be empty); `cur`: the take's current src [start, end]."""
    voiced = en.voiced()
    vruns = runs(voiced)
    res = {"src": [round(cur[0], 3), round(cur[1], 3)], "suggest": None, "start": {}, "end": {}, "pauses": [], "notes": []}
    if words:
        first = voice_run_at(en, voiced, words[0]["start"], EARLY_S, after=True)
        last = voice_run_at(en, voiced, words[-1]["end"], 2 * EARLY_S, after=False)
    else:
        inside = [(a, b) for a, b in vruns if en.t(b) > cur[0] and en.t(a) < cur[1]]
        first, last = (inside[0], inside[-1]) if inside else (None, None)
        res["notes"].append("sem palavras em cache: limites só pela energia dentro do trecho")
    if first is None or last is None:
        res["notes"].append("nenhuma voz acima do limiar perto das palavras")
        return res

    # start: the onset of the run; a run that starts JOIN_S or more before the first word is speech
    # running on from the previous sentence, so cut between the words instead
    w0 = words[0] if words else None
    on = en.t(first[0]) - HOP / 2
    if w0 and w0["start"] - on >= JOIN_S:
        cp = cut_point(en, w0["start"] - EARLY_S, w0["start"] + 0.1)
        start = cp["t"]
        res["start"] = {"joined": True, "cut": cp}
    else:
        prev = [b for a, b in vruns if b <= first[0]]
        lo = (en.t(prev[-1]) + on) / 2 if prev else en.t0
        start = max(on - LEAD, lo)
        res["start"] = {"joined": False, "onset": round(on, 3)}

    wl = words[-1] if words else None
    off = en.t(last[1]) - HOP / 2
    if wl and off - wl["end"] >= JOIN_S:
        cp = cut_point(en, wl["end"] - 0.15, wl["end"] + EARLY_S, before=wl["text"])
        end = cp["t"]
        res["end"] = {"joined": True, "cut": cp}
    else:
        nxt = [a for a, b in vruns if a >= last[1]]
        hi = (off + en.t(nxt[0])) / 2 if nxt else en.t(len(en.db) - 1)
        end = min(off + TAIL, hi)
        res["end"] = {"joined": False, "offset": round(off, 3)}
    res["suggest"] = [round(max(0.0, start), 3), round(end, 3)]

    # pauses: unvoiced runs of `pause` s or more between the first and the last voice of the take,
    # named by the words around them (by word centre: Whisper edges are early or stretched)
    for s0, s1 in runs(~voiced[first[1]:last[0]]):
        s0, s1 = s0 + first[1], s1 + first[1]
        length = (s1 - s0) * HOP
        if length < pause:
            continue
        t_off, t_on = en.t(s0) - HOP / 2, en.t(s1) - HOP / 2
        mid = (t_off + t_on) / 2
        before = [w for w in words if (w["start"] + w["end"]) / 2 < mid]
        after = [w for w in words if (w["start"] + w["end"]) / 2 >= mid]
        res["pauses"].append({"after": before[-1]["text"] if before else None, "before": after[0]["text"] if after else None,
                              "silence": [round(t_off, 3), round(t_on, 3)], "seconds": round(length, 2),
                              "pieces": [[res["suggest"][0], round(min(t_off + TAIL, mid), 3)],
                                         [round(max(t_on - LEAD, mid), 3), res["suggest"][1]]]})
    return res


def cut_after(en: Energy, words: list[dict], index: int) -> dict:
    """Cut point after words[index] (the next word of the take, or EARLY_S of voice after it)."""
    w = words[index]
    t1 = words[index + 1]["start"] + 0.1 if index + 1 < len(words) else w["end"] + EARLY_S
    return {"after": w["text"], **cut_point(en, w["end"] - 0.15, max(t1, w["end"] + 0.1), before=w["text"])}


# ---------------------------------------------------------------- words and audio of the edit

def read_js(path: Path):
    return json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))


def take_words(ed, k, work: Path) -> tuple[list[dict], str | None]:
    """(words in source seconds, where they came from). words.json is used only when timing.js
    still has the take at its current src (else its times belong to other bounds)."""
    tj, wj = work / "timing.js", work / "words.json"
    if tj.exists() and wj.exists():
        timing = read_js(tj)
        tk = next((t for t in timing.get("takes", []) if t.get("id") == k.id), None)
        words = json.loads(wj.read_text(encoding="utf-8")).get(k.id)
        if tk and words and tk.get("src") and abs(tk["src"][0] - k.start) < 1e-3 and abs(tk["src"][1] - k.end) < 1e-3:
            return [{"text": w[0], "start": k.start + w[1] - tk["out"], "end": k.start + w[2] - tk["out"]} for w in words], "words.json"
    try:
        import take_speech
        d = ed.data
        words, status = take_speech.lookup_words(k, d.get("hotwords", ""), d.get("language", "pt"), work / "cache", promote=False)
    except Exception:            # an unreadable source: energy only
        words, status = None, None
    if words:
        return [{"text": w["text"], "start": k.start + w["start"], "end": k.start + w["end"]} for w in words], f"cache ({status})"
    return [], None


def take_audio(k, pad: float, tmp: Path) -> tuple[np.ndarray, int, float]:
    t0 = max(0.0, k.start - pad)
    out = tmp / f"{k.id}.wav"
    speech.extract_wav(str(k.source_path), out, t0, (k.end + pad) - t0, sr=SR)
    a, sr = speech.read_wav(out)
    return a, sr, t0


def parse_cuts(specs: list[str]) -> list[tuple[str, str, int]]:
    """'R2:imagens' / 'R2:o#2' -> (take, word, nth)."""
    out = []
    for s in specs:
        m = re.fullmatch(r"([^:]+):(.+?)(?:#(\d+))?", s.strip())
        if not m:
            raise SystemExit(f"--cut {s!r}: use TRECHO:palavra ou TRECHO:palavra#n")
        out.append((m.group(1), m.group(2), int(m.group(3) or 1)))
    return out


def find_word(words: list[dict], word: str, nth: int) -> int | None:
    hits = [i for i, w in enumerate(words) if speech.norm(w["text"]) == speech.norm(word)]
    return hits[nth - 1] if len(hits) >= nth else None


# ---------------------------------------------------------------- report

def fmt(t: float) -> str:
    return f"{t:.3f}"


def lines_for(r: dict) -> list[str]:
    out = []
    cur, sug = r["src"], r["suggest"]
    head = f"{r['take']}  src {fmt(cur[0])}–{fmt(cur[1])}"
    if sug:
        head += f" -> sugerido {fmt(sug[0])}–{fmt(sug[1])} (início {sug[0] - cur[0]:+.2f} s, fim {sug[1] - cur[1]:+.2f} s)"
    out.append(head + (f"  [palavras: {r['words']}]" if r.get("words") else ""))
    for side, label in (("start", "início"), ("end", "fim")):
        e = r.get(side) or {}
        if e.get("joined"):
            c = e["cut"]
            extra = []
            if c["t"] != c["valley"]["t"]:
                extra.append(f"vale em {fmt(c['valley']['t'])}, {c['valley']['aboveThr']:+.1f} dB sobre o limiar")
            if c["fricative"]:
                extra.append(f"fricativa {fmt(c['fricative'][0])}–{fmt(c['fricative'][1])}")
            out.append(f"    {label}: a fala emenda sem pausa; corte em {fmt(c['t'])}, {c['why']}"
                       + (f" ({'; '.join(extra)})" if extra else ""))
    for p in r["pauses"]:
        a, b = p["pieces"]
        between = f" entre «{p['after']}» e «{p['before']}»" if p["after"] and p["before"] else ""
        out.append(f"    pausa de {p['seconds']:.2f} s{between} "
                   f"({fmt(p['silence'][0])}–{fmt(p['silence'][1])}): dá para dividir em {fmt(a[0])}–{fmt(a[1])} e {fmt(b[0])}–{fmt(b[1])}")
    for c in r.get("cuts", []):
        if "error" in c:
            out.append(f"    corte depois de «{c['word']}»: {c['error']}")
        else:
            out.append(f"    corte depois de «{c['after']}»: {fmt(c['t'])}, {c['why']}")
    out += [f"    {n}" for n in r["notes"]]
    return out


def say(line: str) -> None:
    """media_tools.log that survives a console without the character (cp1252 pipe on Windows; the
    Whisper text of a word can be anything)."""
    try:
        media_tools.log(line)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        media_tools.log(line.encode(enc, "replace").decode(enc))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("edit", help="edit.json of the video")
    ap.add_argument("--work", required=True,
                    help="work folder of the build (words.json, timing.js and the default report)")
    ap.add_argument("--takes", help="only these takes, e.g. R1,R3")
    ap.add_argument("--cut", action="append", default=[], help="cut point after a word: TAKE:word[#n] (repeatable)")
    ap.add_argument("--pad", type=float, default=1.0, help="seconds of source read on each side of the take")
    ap.add_argument("--pause", type=float, default=PAUSE_S, help="silence (s) between two words that splits a take")
    ap.add_argument("--json", help="report path (default <work>/review/bounds.json)")
    args = ap.parse_args(argv)
    ed = adlib.load_edit(args.edit)
    work = Path(args.work).resolve()
    only = set(args.takes.split(",")) if args.takes else None
    cuts = parse_cuts(args.cut)
    unknown = sorted({c[0] for c in cuts} - {k.id for k in ed.takes})
    if unknown:
        raise SystemExit(f"--cut: trechos desconhecidos: {', '.join(unknown)}")
    report = {"edit": str(ed.path), "work": str(work), "pause": args.pause, "lead": LEAD, "tail": TAIL, "takes": []}
    with tempfile.TemporaryDirectory(prefix="clipforge-bounds-") as tmp:
        for k in ed.takes:
            if k.audio != "voice" or (only and k.id not in only and not any(c[0] == k.id for c in cuts)):
                continue
            words, source = take_words(ed, k, work)
            a, sr, t0 = take_audio(k, args.pad, Path(tmp))
            en = analyse(a, sr, t0)
            r = {"take": k.id, "words": source, **take_bounds(en, words, (k.start, k.end), args.pause),
                 "thresholdDb": round(en.thr, 1), "floorDb": round(en.floor, 1)}
            r["cuts"] = []
            for tid, word, nth in cuts:
                if tid != k.id:
                    continue
                i = find_word(words, word, nth)
                r["cuts"].append(cut_after(en, words, i) if i is not None else
                                 {"word": word, "error": "palavra não encontrada nas palavras do trecho"})
            report["takes"].append(r)
            for line in lines_for(r):
                say(line)
    out = Path(args.json) if args.json else work / "review" / "bounds.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    say(f"wrote {out} (o edit.json não muda: ouça e copie os limites)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
