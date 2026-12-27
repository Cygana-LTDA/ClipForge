"""First look at a raw shoot made of many short takes: unpack, probe, contact sheets, transcript.

Usage (from the repository root):
    python verticalad/scripts/material/ingest.py "<zip or folder>" --work artifacts/vertical-ad/<slug>
        [--hotwords "..."] [--language pt] [--no-transcribe] [--no-sheets] [--lock-dir DIR]
        [--pitch-min-sep 1.35] [--pitch-max-flips 0.04]
    python verticalad/scripts/material/ingest.py --work artifacts/vertical-ad/<slug> --relocate "<new folder>"
    python verticalad/scripts/material/ingest.py ["<zip or folder>"] --work artifacts/vertical-ad/<slug> --script roteiro.md

Why: the Pixel shoot «Mesmo problema, dois chamados» (07/12/2026) came as a Drive zip with 14 MOV
takes of 2-9 s (4K HLG, two at 60 fps) and a sub-folder with a separate voice track. The Skill's
tools start from one long raw (speakers.py per file); here every take needed the same first look,
done by hand: unzip (the zip's top folder ended in a space, which Expand-Archive cannot create on
Windows), ffprobe, a strip of frames per take, one Whisper pass per take with the level and pitch of
every word (two voices at the same level, a woman on the phone and the presenter, only separated by
pitch), and a guard against Whisper inventing words in silent takes.

Writes into --work:
- brutos/: the unpacked takes (each path part stripped of surrounding spaces; a single top folder
  is dropped). A folder input is read in place, nothing is copied.
- sheets/<take>.jpg: 6 frames per take, decoded with the display rotation applied; sheets/all.jpg
  stacks them in the order of ingest.json (no text: FFmpeg's drawtext crashes without fontconfig).
- ingest.json (`clipforge.vertical-ad-ingest` v1): per take its probe (size after rotation, fps,
  HDR, duration, audio), file size and content id (SHA-256), loudness envelope peak, words with level (dB) and median pitch (Hz),
  `speech` (false when no word reaches SPEECH_MIN_DB: the words are dropped as hallucinations) and
  the voice group of each word when the shoot has two voices apart in pitch (`low`/`high`) AND
  coherent in time (one voice per phrase: labels that alternate word by word are one voice's
  intonation; see pitch_groups).

Stable paths (Cygana 07/12: the folder could not be reorganised after the ingest without leaving
ingest.json pointing at old paths): every take also gets its `size` and `contentId`
(media_cache.source_id, the SHA-256 the build computes anyway, memoized per file version). When the
raws move, `ingest.py --work <work> --relocate <new folder>` points each take whose path no longer
exists at the file with the same content (old ingest.json without contentId: the unique file with
the same name), without probing or transcribing again; paperedit.py finds a moved take by content
too.

The script (2026-12-09, IRISAC «O desconto das duas»: the script asked for the panel's screen
recording, the folder had none and nothing said so): `--script <tab exported as .md or .txt>`
adds a `script` block to ingest.json and lines to the summary (roteiro.py): the screen recordings,
prints, closes and B-roll the script asks for against what the folder has, the scripted lines not
found in any take and the takes spoken outside the script. Without an input it checks the
existing <work>/ingest.json again, with no probe and no Whisper.

Whisper runs once per machine at a time: the transcription holds the FIFO queue of
scheduler/whisper_lock.py itself (same queue, same --lock-dir / CLIPFORGE_WHISPER_LOCK_DIR). No
initial_prompt is passed: in silent takes it came back as the transcript.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import media_cache  # noqa: E402
import media_tools  # noqa: E402
import roteiro  # noqa: E402
import speech  # noqa: E402

SCHEMA = "clipforge.vertical-ad-ingest"
VIDEO_EXT = {".mov", ".mp4", ".m4v", ".mkv"}
SPEECH_MIN_DB = -40.0     # loudest word below this: no speech (Pixel IMG_0215/0219 sat at -43..-52 dB)
F0_MIN, F0_MAX = 70.0, 400.0
F0_FRAME = 0.04           # 40 ms analysis frames, 20 ms hop
PITCH_MIN_SEP = 1.35      # two voices only when the group medians differ by >= 35 % (~5 semitones)
# ...and only when the labels are coherent in time: one voice per phrase. IRISAC «O desconto das
# duas» (09/12): one man (the João reading the client and answering) split 1.68x apart (~127 and
# ~213 Hz) because the labels flipped inside the same sentence ("me manda[h] uma[l] só[l]"): 7.2 % of
# his voiced words were a lone label between two words of the other side in the same phrase; in
# «5 tipos de cliente», the same man playing the clients, 4.5 %. A real dialogue changes voice at
# turns, never for one word in the middle of a phrase. No real two-voice shoot was kept to calibrate
# the other side (the Pixel «Mesmo problema» ingest.json is gone): the limit sits just under 4.5 %.
PITCH_MAX_FLIPS = 0.04    # share of voiced words that flip alone inside a phrase above which: one voice
PITCH_MIN_FLIPS = 2       # one lone flip in a short window is not evidence enough
PITCH_PHRASE_GAP = 0.6    # a pause this long (s) ends a phrase: a one-word reply after it is a turn
SHEET_FRAMES = 6


# ------------------------------------------------------------------ unpack

def clean_parts(name: str) -> list[str]:
    """Zip member path -> safe relative parts: '/' or '\\' separated, each part stripped of
    surrounding spaces and dots (Windows cannot create 'folder ' or 'folder.'), no '..' or empty."""
    raw = [p.strip() for p in name.replace("\\", "/").split("/")]
    if any(p == ".." for p in raw) or name.startswith(("/", "\\")) or ":" in name:
        raise ValueError(f"unsafe path in archive: {name!r}")
    parts = [p.rstrip(".").strip() for p in raw]
    return [p for p in parts if p]


def unpack(zip_path: Path, dest: Path) -> list[Path]:
    """Extract every file of the zip under dest. A single top folder shared by all members is
    dropped. Refuses to overwrite an existing different file."""
    with zipfile.ZipFile(zip_path) as z:
        members = [(i, clean_parts(i.filename)) for i in z.infolist() if not i.is_dir()]
        members = [(i, p) for i, p in members if p]
        tops = {p[0] for _, p in members if len(p) > 1}
        if len(tops) == 1 and all(len(p) > 1 for _, p in members):
            members = [(i, p[1:]) for i, p in members]
        out = []
        for info, parts in members:
            target = dest.joinpath(*parts)
            if target.exists():
                if target.stat().st_size == info.file_size:
                    out.append(target)
                    continue
                raise FileExistsError(f"{target} exists with another size; not overwriting")
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".partial")
            with z.open(info) as src, open(tmp, "wb") as dst:
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
            os.replace(tmp, target)
            out.append(target)
    return out


def list_videos(root: Path) -> list[Path]:
    return sorted((p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in VIDEO_EXT),
                  key=lambda p: (p.name.lower(), str(p).lower()))


# ------------------------------------------------------------------ audio analysis

def f0_frame(x: np.ndarray, sr: int) -> float | None:
    """Autocorrelation pitch of one frame, None when unvoiced or too quiet."""
    x = x - x.mean()
    if len(x) < sr * 0.02 or np.sqrt((x ** 2).mean()) < 1e-3:
        return None
    ac = np.correlate(x, x, "full")[len(x) - 1:]
    lo, hi = int(sr / F0_MAX), min(int(sr / F0_MIN), len(ac) - 1)
    if hi <= lo or ac[0] <= 0:
        return None
    k = lo + int(np.argmax(ac[lo:hi]))
    return sr / k if ac[k] > 0.3 * ac[0] else None


def median_f0(seg: np.ndarray, sr: int) -> float | None:
    n, hop = int(sr * F0_FRAME), int(sr * F0_FRAME / 2)
    vals = [f0_frame(seg[i:i + n], sr) for i in range(0, max(0, len(seg) - n) + 1, hop)]
    vals = [v for v in vals if v]
    return float(np.median(vals)) if vals else None


def measure_words(words: list[dict], a: np.ndarray, sr: int) -> None:
    for w in words:
        seg = a[int(w["start"] * sr):int(max(w["end"], w["start"] + 0.08) * sr)]
        w["db"] = round(speech.db(seg), 1) if len(seg) else -99.0
        f = median_f0(seg, sr) if len(seg) else None
        w["f0"] = round(f) if f else None


def voiced_phrases(words: list[dict], gap: float = PITCH_PHRASE_GAP) -> list[list[dict]]:
    """The voiced words (with `f0`) of ONE take or window in time order, cut into phrases where the
    pause between two words reaches `gap` seconds. Whisper glues most words (gap 0), so a phrase is
    often the whole take: that is what "one voice per phrase" is checked on."""
    out: list[list[dict]] = []
    last_end = None
    for w in sorted((w for w in words if w.get("f0")), key=lambda w: w["start"]):
        if not out or w["start"] - last_end >= gap:
            out.append([])
        out[-1].append(w)
        last_end = w["end"]
    return out


def flip_words(phrases: list[list[dict]], threshold: float) -> list[dict]:
    """Words whose pitch side (>= threshold) differs from BOTH voiced neighbours of the same phrase:
    the labels alternate word by word there. A turn of two or more words is never a flip."""
    flips = []
    for ph in phrases:
        side = [w["f0"] >= threshold for w in ph]
        flips += [ph[i] for i in range(1, len(ph) - 1) if side[i - 1] == side[i + 1] != side[i]]
    return flips


def pitch_groups(values: list[float], min_sep: float = PITCH_MIN_SEP, phrases: list[list[dict]] | None = None,
                 max_flips: float = PITCH_MAX_FLIPS) -> dict:
    """Two voices by pitch: 1-D two-means on log-F0. Split only when the group medians are at
    least `min_sep` apart (ratio), so one voice's intonation is not cut in two. With `phrases`
    (voiced_phrases of every take or window) the split must also be coherent in time: when more
    than `max_flips` of the voiced words flip alone inside a phrase (flip_words), the labels
    alternate word by word and it is one voice. Additive keys: `flips` (words), `flipShare`,
    `alternating` (flips seen, even under the limit: warn) and `maxFlips`."""
    v = np.log(np.array([x for x in values if x], dtype=float))
    if len(v) < 4:
        return {"split": False, "threshold": None, "low": None, "high": None, "reason": "too few voiced words"}
    lo, hi = float(np.percentile(v, 20)), float(np.percentile(v, 80))
    for _ in range(50):
        m = (lo + hi) / 2
        a, b = v[v < m], v[v >= m]
        if not len(a) or not len(b):
            break
        nlo, nhi = float(np.median(a)), float(np.median(b))
        if (nlo, nhi) == (lo, hi):
            break
        lo, hi = nlo, nhi
    ratio = float(np.exp(hi - lo))
    base = {"low": round(float(np.exp(lo))), "high": round(float(np.exp(hi))), "ratio": round(ratio, 2)}
    if ratio < min_sep:
        return {"split": False, "threshold": None, **base, "reason": f"pitch groups only {ratio:.2f}x apart: one voice"}
    threshold = round(float(np.exp((lo + hi) / 2)))
    if phrases is not None:
        voiced = sum(len(p) for p in phrases)
        flips = len(flip_words(phrases, threshold))
        share = flips / voiced if voiced else 0.0
        base.update(flips=flips, flipShare=round(share, 3), alternating=flips > 0, maxFlips=max_flips)
        if flips >= PITCH_MIN_FLIPS and share > max_flips:
            return {"split": False, "threshold": None, **base,
                    "reason": f"pitch groups {ratio:.2f}x apart, but the labels alternate word by word "
                              f"({flips} of {voiced} voiced words flip alone inside a phrase, {share:.0%} > {max_flips:.0%}): "
                              "one voice's intonation"}
    return {"split": True, "threshold": threshold, **base,
            "reason": f"two voices: ~{base['low']} Hz and ~{base['high']} Hz"}


# ------------------------------------------------------------------ sheets

def sheet(video: Path, out: Path, duration: float, frames: int = SHEET_FRAMES) -> None:
    rate = frames / max(duration, 0.1)
    media_tools.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf",
                     f"fps={rate:.5f},scale=320:-2,tile={frames}x1", "-frames:v", "1", str(out)])


def stack(sheets: list[Path], out: Path) -> None:
    if not sheets:
        return
    ins = [x for p in sheets for x in ("-i", str(p))]
    flt = f"vstack=inputs={len(sheets)}" if len(sheets) > 1 else "null"
    # sheets of different widths (landscape and portrait takes) are padded to the widest
    media_tools.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex",
                     "".join(f"[{i}]pad=1920:ih:0:0:black[p{i}];" for i in range(len(sheets))) +
                     "".join(f"[p{i}]" for i in range(len(sheets))) + (flt if len(sheets) > 1 else "copy"), str(out)])


# ------------------------------------------------------------------ main

def take_name(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def analyse(videos: list[Path], root: Path, work: Path, args) -> dict:
    takes = []
    for v in videos:
        info = media_tools.probe_source(str(v))
        meta = media_tools.ffprobe_json(str(v))
        dur = float(meta.get("format", {}).get("duration") or 0.0)
        has_audio = info["audioStart"] is not None
        takes.append({"name": take_name(v, root), "file": str(v), "duration": round(dur, 3),
                      "width": info["width"], "height": info["height"], "fps": round(info["fps"], 3),
                      "hdr": info["hdr"], "audio": has_audio, "size": v.stat().st_size,
                      "contentId": media_cache.source_id(v)})
    if not args.no_sheets:
        sd = work / "sheets"
        sd.mkdir(parents=True, exist_ok=True)
        made = []
        for t in takes:
            out = sd / (Path(t["name"]).stem + ".jpg")
            sheet(Path(t["file"]), out, t["duration"])
            t["sheet"] = out.relative_to(work).as_posix()
            made.append(out)
        stack(made, sd / "all.jpg")
    doc = {"schema": SCHEMA, "version": 1, "root": str(root), "takes": takes}
    if not args.no_transcribe:
        doc["pitch"] = transcribe_all(takes, work, args)
    return doc


def transcribe_all(takes: list[dict], work: Path, args) -> dict:
    import whisper_lock
    queue = whisper_lock.lock_dir(args.lock_dir) / "queue"
    queue.mkdir(parents=True, exist_ok=True)
    tmp = work / "_ingest16k.wav"
    heard = [t for t in takes if t["audio"]]
    estimate = whisper_lock.batch_seconds(len(heard), sum(t.get("duration") or 0.0 for t in heard))
    with whisper_lock.fifo_turn(queue, "ingest.py " + str(work), label="ingest", estimate_s=estimate):
        for t in takes:
            if not t["audio"]:
                t.update(speech=False, peakDb=None, words=[])
                continue
            a, sr = speech.read_wav(speech.extract_wav(t["file"], tmp))
            env = speech.envelope(a, sr, 0.1)
            words = speech.transcribe(a, args.hotwords, args.language)
            measure_words(words, a, sr)
            peak = max((w["db"] for w in words), default=-99.0)
            t["peakDb"] = round(float(env.max()) if len(env) else -99.0, 1)
            t["speech"] = bool(words) and peak >= SPEECH_MIN_DB
            if words and not t["speech"]:
                t["droppedWords"] = " ".join(w["text"] for w in words)
                words = []
            t["words"] = [{"text": w["text"], "start": round(w["start"], 2), "end": round(w["end"], 2),
                           "p": round(w["p"], 2), "db": w["db"], "f0": w["f0"]} for w in words]
        speech.words_came_ready()            # no take with sound: Whisper never opened
    tmp.unlink(missing_ok=True)
    phrases = [p for t in takes for p in voiced_phrases(t.get("words", []))]
    groups = pitch_groups([w["f0"] for t in takes for w in t.get("words", [])],
                          getattr(args, "pitch_min_sep", PITCH_MIN_SEP), phrases,
                          getattr(args, "pitch_max_flips", PITCH_MAX_FLIPS))
    # one voice per phrase: a word that flips alone (under the limit) takes its neighbours' voice
    flipped = {id(w) for w in flip_words(phrases, groups["threshold"])} if groups["split"] else set()
    for t in takes:
        for w in t.get("words", []):
            hi = bool(w["f0"]) and groups["split"] and (w["f0"] >= groups["threshold"]) != (id(w) in flipped)
            w["voice"] = None if not groups["split"] or not w["f0"] else ("high" if hi else "low")
    if flipped:
        groups["smoothed"] = len(flipped)
    return groups


# ------------------------------------------------------------------ stable paths

def content_id(path: Path) -> str | None:
    try:
        return media_cache.source_id(path)
    except (OSError, RuntimeError):
        return None


def relocate(doc: dict, roots: list[Path]) -> list[dict]:
    """Point every take of an ingest.json whose `file` no longer exists at the video under `roots`
    with the same content: same `size` first (no hashing of the other files), then the same
    `contentId`. A take without contentId (ingest.json of before 10/12) is matched by its file name
    when exactly one video under the roots has it, and gets its size and contentId then. Takes whose
    file still exists are left alone. Returns one entry per missing take: {take, from, to, by}
    (`to`/`by` None when nothing matched). Changes `doc` in place; `name` (the take's label, the
    sheet names) is kept."""
    pool = [p for r in roots for p in list_videos(r)]
    by_size: dict[int, list[Path]] = {}
    for p in pool:
        by_size.setdefault(p.stat().st_size, []).append(p)
    taken: set[Path] = set()
    report = []
    for t in doc["takes"]:
        old = Path(t["file"])
        if old.is_file():
            continue
        hit, how, cid = None, None, t.get("contentId")
        if cid:
            cands = by_size.get(t["size"], []) if isinstance(t.get("size"), int) else pool
            hit = next((p for p in cands if p not in taken and content_id(p) == cid), None)
            how = "hash"
        else:
            same = [p for p in pool if p.name.lower() == old.name.lower() and p not in taken]
            if len(same) == 1:
                hit, how = same[0], "nome"
        if hit is not None:
            taken.add(hit)
            t["file"] = str(hit)
            if not cid:
                t["size"], t["contentId"] = hit.stat().st_size, content_id(hit)
        report.append({"take": t["name"], "from": str(old), "to": str(hit) if hit else None, "by": how if hit else None})
    return report


def write_doc(out: Path, doc: dict) -> None:
    tmp = out.with_suffix(".json.partial")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, out)


def relocate_main(work: Path, roots: list[Path]) -> int:
    out = work / "ingest.json"
    try:
        doc = json.loads(out.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"ingest: cannot read {out} ({e})", file=sys.stderr)
        return 2
    if doc.get("schema") != SCHEMA:
        print(f"ingest: {out} is not a {SCHEMA} file", file=sys.stderr)
        return 2
    missing = [r for r in roots if not r.is_dir()]
    if missing:
        print(f"ingest: --relocate {missing[0]} is not a folder", file=sys.stderr)
        return 2
    report = relocate(doc, roots)
    moved = [r for r in report if r["to"]]
    for r in report:
        print(f"{r['take']}: {r['from']} -> {r['to']} (pelo {r['by']})" if r["to"] else
              f"! {r['take']}: {r['from']} não existe e nenhum vídeo de {', '.join(map(str, roots))} tem o mesmo conteúdo")
    if moved:
        if len(roots) == 1:
            doc["root"] = str(roots[0])
        write_doc(out, doc)
    kept = len(doc["takes"]) - len(report)
    print(f"{len(moved)} tomada(s) reencontrada(s), {len(report) - len(moved)} sem arquivo, {kept} no lugar -> {out}")
    return 0 if len(moved) == len(report) else 1


def script_main(work: Path, script: Path) -> int:
    """--script without an input: the script check on the existing ingest.json."""
    out = work / "ingest.json"
    try:
        doc = json.loads(out.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"ingest: cannot read {out} ({e}); run the ingest with the input first", file=sys.stderr)
        return 2
    if doc.get("schema") != SCHEMA:
        print(f"ingest: {out} is not a {SCHEMA} file", file=sys.stderr)
        return 2
    doc["script"] = roteiro.check(doc, script, Path(doc["root"]) if doc.get("root") else None, work)
    write_doc(out, doc)
    print("\n".join(roteiro.report_lines(doc["script"])))
    print(f"-> {out}")
    return 0


def summary(doc: dict) -> str:
    rows = []
    for t in doc["takes"]:
        hdr = "HDR" if t["hdr"] else "SDR"
        head = f"{t['name']:<28} {t['duration']:5.1f}s {t['width']}x{t['height']} {t['fps']:g}fps {hdr}"
        if "speech" not in t:
            rows.append(head)
        elif not t["speech"]:
            extra = f" (descartado: {t['droppedWords']})" if t.get("droppedWords") else ""
            rows.append(f"{head}  sem fala{extra}")
        else:
            txt = " ".join(w["text"] + (f"[{w['voice'][0]}]" if w.get("voice") else "") for w in t["words"])
            rows.append(f"{head}  {txt}")
    p = doc.get("pitch")
    if p:
        rows.append(f"vozes por altura: {p['reason']}")
        if p.get("alternating"):
            if p.get("split"):
                rows.append(f"! vozes por altura: {p['flips']} palavra(s) com o rótulo trocado sozinho no meio da frase "
                            f"(passaram para a voz das vizinhas); confira nas pranchas se são duas vozes mesmo")
            else:
                rows.append(f"! vozes por altura: os rótulos alternavam palavra a palavra ({p['flips']} palavras, "
                            f"{p['flipShare']:.0%}): uma voz só, com entonação; nenhuma palavra recebeu voz")
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("input", nargs="?", help="zip from Drive or a folder of takes")
    ap.add_argument("--work", required=True, help="work folder: ingest.json, sheets/ and the unpacked raws go there")
    ap.add_argument("--hotwords", default="", help="brand and product terms that help Whisper, separated by spaces")
    ap.add_argument("--language", default="pt", help="spoken language of the takes (default: %(default)s)")
    ap.add_argument("--no-transcribe", action="store_true", help="only probe the takes and draw the sheets, without Whisper")
    ap.add_argument("--no-sheets", action="store_true", help="skip the 6-frame sheet of each take")
    ap.add_argument("--lock-dir", default=None,
                    help="folder of the Whisper queue (default: the one whisper_lock.py uses)")
    ap.add_argument("--pitch-min-sep", type=float, default=PITCH_MIN_SEP,
                    help="minimum ratio between the pitch group medians for two voices (default 1.35)")
    ap.add_argument("--pitch-max-flips", type=float, default=PITCH_MAX_FLIPS,
                    help="largest share of voiced words that may flip alone inside a phrase for two voices (default 0.04)")
    ap.add_argument("--relocate", action="append", metavar="FOLDER",
                    help="the raws moved: point the takes of <work>/ingest.json whose file is gone at the "
                         "same content under FOLDER (repeatable); nothing is probed or transcribed again")
    ap.add_argument("--script", metavar="FILE",
                    help="the script tab exported as .md or .txt: list what it asks for and the folder lacks, "
                         "and the takes spoken outside it (without an input: on the existing ingest.json)")
    args = ap.parse_args(argv)
    script = Path(args.script) if args.script else None
    if script is not None:
        try:
            roteiro.parse(script.read_text(encoding="utf-8-sig"))     # fail before any probe or Whisper
        except (OSError, UnicodeError) as e:
            ap.error(f"--script: cannot read {script} ({e}); export the tab as .md or .txt (UTF-8)")
    if args.relocate:
        if args.input:
            ap.error("--relocate updates <work>/ingest.json: give no input")
        return relocate_main(Path(args.work), [Path(r) for r in args.relocate])
    if not args.input:
        if script is None:
            ap.error("the input (zip or folder) is required")
        return script_main(Path(args.work), script)
    src, work = Path(args.input), Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    if src.is_file() and zipfile.is_zipfile(src):
        root = work / "brutos"
        root.mkdir(exist_ok=True)
        unpack(src, root)
    elif src.is_dir():
        root = src
    else:
        print(f"ingest: {src} is neither a zip nor a folder", file=sys.stderr)
        return 2
    videos = list_videos(root)
    if not videos:
        print(f"ingest: no video in {root}", file=sys.stderr)
        return 2
    doc = analyse(videos, root, work, args)
    if script is not None:
        doc["script"] = roteiro.check(doc, script, root, work)
    out = work / "ingest.json"
    write_doc(out, doc)
    print(summary(doc))
    if script is not None:
        print("\n".join(roteiro.report_lines(doc["script"])))
    print(f"-> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
