"""The words stage: words.json, timing.js and captions of the ad, from the words of each take (take_speech.py)."""
import contextlib
import copy
import difflib
import io
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_files
import ad_timing
import adlib
import audio
import capgroups
import module_home
import overlay_folder
import reuse_report
import speech
import take_speech
from media import media_tools
from media.safe_write import write_json


def stage_words(ed: adlib.Edit, work: Path, cache: Path | None = None, cache_only: bool = False):
    """Words stage with the reuse summary. cache_only: never load Whisper; fail with WordsNotCached
    (listing every voice take without cached words) before writing anything."""
    if cache_only:
        if cache is None:
            raise ValueError("cache_only needs the cache")
        missing = take_speech.missing_words(ed, cache)
        if missing:
            raise take_speech.WordsNotCached(missing)
    forbidden, take_speech.whisper_forbidden = take_speech.whisper_forbidden, cache_only
    try:
        with reuse_report.reuse_scope(work, "words", media_tools.log):
            write_words(ed, work, cache)
    finally:
        take_speech.whisper_forbidden = forbidden


def write_words(ed: adlib.Edit, work: Path, cache: Path | None = None, *, take_wav=None, take_words=None):
    """`take_wav(k)` / `take_words(k, audio)`: the 16 kHz take audio and its Whisper words (default:
    extracted and transcribed through the caches); build.py --plan passes cache-only readers."""
    d = ed.data
    hot = d.get("hotwords", "")
    cap = d.get("captions", {})
    max_words = int(cap.get("maxWords", 3))
    drop_bg = cap.get("dropBackground") is True
    all_words = {}
    synthetic = False
    for k in ed.takes:
        if k.audio != "voice":
            # B-roll (audio "ambient"/"mute"): nobody speaks, so no Whisper and no caption. Anchors
            # can still use the take start ("R5", "R5+0.4"), never its words.
            k.words = []
            all_words[k.id] = []
            media_tools.log(f"take {k.id} out {k.out:.3f}-{k.out_end:.3f}  sem fala ({k.audio})")
            continue
        wav = take_wav(k) if take_wav else take_speech.extract_take_wav(k, work / f"take_{k.id}16k.wav", audio.SR_FALA, cache)
        fake = cache is not None and take_speech.synthetic_words(k, hot, d.get("language", "pt"))
        synthetic = synthetic or fake
        take_speech.has_sound(k, wav, fake)                # before Whisper: a silent take ends as «no speech recognized»
        a, sr = audio.read_wav(wav)
        ww = take_words(k, a) if take_words else take_speech.cached_transcription(k, a, hot, d.get("language", "pt"), cache)
        if not ww:
            raise RuntimeError(f"take {k.id}: o Whisper não ouviu fala entre {k.start:.2f} e {k.end:.2f} s de "
                               f"{Path(ad_files.take_source(k)).name}. Confira start e end; se ninguém fala no trecho, use "
                               '"audio": "mute" ou "ambient"')
        tokens = speech.parse_marked_text(k.text) if k.text else [{"text": w["text"], "kw": False, "group": None} for w in ww]
        extra_kw = {speech.norm(x) for x in next(t for t in d["takes"] if t["id"] == k.id).get("keywords", [])}
        for t in tokens:
            t["kw"] = t["kw"] or speech.norm(t["text"]) in extra_kw
        al = speech.align_text(ww, tokens)
        background = background_tokens(k, al, ww, a, sr) if drop_bg else set()
        on, off = audio.speech_edges(a, sr, thr=-38.0)
        if on is not None and abs(on - al[0]["start"]) < 0.6:
            al[0]["start"] = on            # Whisper starts the first word early
        if off is not None and abs(off - al[-1]["end"]) < 1.0:
            al[-1]["end"] = off            # ... and stretches the last one
        prev = -1.0
        for w in al:                       # keep onsets strictly increasing after alignment
            w["start"] = max(w["start"], prev + 0.02); prev = w["start"]
            w["end"] = max(w["end"], w["start"] + 0.05)
            w["start"] += k.out; w["end"] += k.out
        if al[-1]["end"] > k.out_end + 0.01:
            media_tools.log(f"! take {k.id}: speech runs to {al[-1]['end']:.2f}, past the take end {k.out_end:.2f}")
        k.words = al
        all_words[k.id] = al
        for j in sorted(background):
            al[j]["background"] = True     # out of the caption groups only: timing.js keeps every word
        heard = " ".join(w["text"] for w in ww)
        media_tools.log(f"take {k.id} out {k.out:.3f}-{k.out_end:.3f}  whisper: {heard}")
        if k.text and not fake and words_disagree(ww, tokens):
            media_tools.log(f"! take {k.id}: menos da metade das palavras ouvidas está no text («{k.text}»), e os tempos da legenda "
                            f"saem errados. Confira start, end e text; se estiverem certos, refaça a transcrição guardada:\n  "
                            + take_speech.redo_command(ed, work, [k.id]))

    # caption groups: '|' breaks in the take text win; otherwise greedy <= maxWords, breaking at
    # punctuation. Groups never cross a sentence end or a take boundary.
    problem_until = adlib.resolve(ed, cap["problemUntil"]) if cap.get("problemUntil") else -1
    join_short = cap.get("joinShort") is True
    groups = []
    for k in ed.takes:
        shown = caption_words(k.words) if drop_bg else k.words
        place = [i for i, w in enumerate(k.words) if not (drop_bg and w.get("background"))]     # index in the take
        groups += [{"take": k.id, "words": [shown[i] for i in g], "index": [place[i] for i in g]}
                   for g in capgroups.group_words(shown, max_words, join_short, d.get("language", "pt"))]
    caps = []
    for i, g in enumerate(groups):
        k = ed.take(g["take"])
        start = g["words"][0]["start"]
        nxt = groups[i + 1] if i + 1 < len(groups) else None
        end = nxt["words"][0]["start"] if nxt and nxt["take"] == g["take"] else k.out_end
        caps.append({"w": [[w["text"], round(w["start"], 3)] for w in g["words"]],
                     "k": [j for j, w in enumerate(g["words"]) if w["kw"]],
                     "c": "g" if start < problem_until else "p", "end": round(min(end, ed.end_card), 3)})
    timing = {
        "fps": ed.fps, "frames": ed.total_frames, "intro": ed.intro, "endCard": round(ed.end_card, 4), "total": round(ed.total, 4),
        "takes": [{"id": k.id, "out": round(k.out, 4), "end": round(k.out_end, 4), "src": [k.start, round(k.end, 4)], "zoom": k.zoom} for k in ed.takes],
        "words": {kid: [[w["text"], round(w["start"], 3), round(w["end"], 3)] for w in ws] for kid, ws in all_words.items()},
        "glitch": [[round(adlib.resolve(ed, g["at"]) - g.get("before", 0.0), 3), round(adlib.resolve(ed, g["at"]) + g.get("after", 0.3), 3)] for g in d.get("glitch", [])],
    }
    if ed.variant != "ad" or ed.end_card_mode != "card" or ed.hook:
        # additive keys, only when they differ from the approved ad (timing.js of ads is unchanged)
        timing.update({"variant": ed.variant, "endCardMode": ed.end_card_mode, "hook": (ed.hook or {}).get("id")})
    timing.update(ad_timing.layout_keys(ed))
    ad_timing.add_picture_timing(ed, timing)
    # `synthetic` is additive and only there when true: every reader looks takes up by id
    words_doc = {**timing["words"], "synthetic": True} if synthetic else timing["words"]
    if synthetic:
        media_tools.log("! palavras sintéticas (espaçadas pelo texto, sem fala): só para rascunho, a entrega e a sala em N7 recusam")
    (work / "words.json").write_text(json.dumps(words_doc, ensure_ascii=False, indent=1), encoding="utf-8")
    module_home.write_js(work / "timing.js", "TIMING", timing)
    module_home.write_js(work / "captions.js", "CAPS", caps)
    hidden = {k.id for k in ed.takes if k.caption_hidden}
    write_json(work / "captions.json", capgroups.document(ed.fps, ed.total_frames, max_words, join_short, [
        {"take": g["take"], "start": round(g["words"][0]["start"], 3), "end": c["end"],
         "words": [{"index": i, "text": w["text"], "start": round(w["start"], 3), "keyword": bool(w["kw"])} for i, w in zip(g["index"], g["words"])],
         **({"hidden": True} if g["take"] in hidden else {})} for g, c in zip(groups, caps)], synthetic))
    media_tools.log("captions: " + " | ".join(" ".join(w[0] for w in c["w"]) for c in caps))


# Widest average glyph of a line, in ems: shorter lines cannot reach the frame's edges, so no browser is opened.
WIDE_GLYPH, SCENE_CSS_SIZE = 0.75, 120           # scene.css may change the size: count its largest valid one


def cut_caption_lines(ed: adlib.Edit, work: Path) -> list[str]:
    """Warnings of the words stage: caption groups that leave the 1080 px frame, with the break to write.

    Until 12/2026 only the preview measured captions, and a piece went on with a sentence of the take's `text`
    cut on both sides. Measured like captions.fitSafe, in the overlay page itself, assembled in a scratch folder:
    <work>/overlay stays as it is. The timeline often does not exist yet, or asks for words that are not there: the
    page is then measured without the video's scene. Only warns, and never fails the stage."""
    import capstyle
    import safearea
    captions = ed.data.get("captions") or {}
    if captions.get("fitSafe") is True or not (work / "captions.js").is_file():
        return []                                  # fitSafe: the overlay stage breaks them
    sizes = [float((s or {}).get("size", 64)) for s in (captions.get("style"), *(k.caption for k in ed.takes))]
    size = SCENE_CSS_SIZE if ed.data["overlay"].get("css") else max(sizes)
    caps = safearea.read_caps(work / "captions.js")
    if all(len(safearea.caption_text(g)) * size * WIDE_GLYPH < 1080 for g in capstyle.drop_hidden(ed, caps)):
        return []
    scratch = work / ".build-cache"
    scratch.mkdir(exist_ok=True)
    why = None
    for scene in (True, False):
        with tempfile.TemporaryDirectory(prefix="captions-", dir=scratch) as tmp:
            dry, page = Path(tmp), copy.copy(ed)
            for name in ("timing.js", "captions.js"):
                shutil.copy2(work / name, dry / name)
            if not scene:
                (dry / "blank.js").write_text("setup({}, () => {});\n", encoding="utf-8")
                page.data = {**ed.data, "overlay": {"timeline": str(dry / "blank.js")}}
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    overlay_folder.stage_overlay(page, dry, fit_captions=False)
                shown = safearea.read_caps(dry / "overlay" / "captions.js")
                return safearea.cut_captions(ed, shown, dry / "overlay" / "overlay.html", dry)
            except (OSError, RuntimeError, ValueError) as e:
                why = e
    return [f"! largura da legenda não medida: {why}"]


def words_disagree(heard: list[dict], tokens: list[dict]) -> bool:
    """Under half of the heard words are in the take text: another interval, or a wrong cache entry."""
    a, b = [speech.norm(w["text"]) for w in heard], [speech.norm(t["text"]) for t in tokens]
    same = sum(m.size for m in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_matching_blocks())
    return 2 * same < min(len(a), len(b))


def words_and_width(ed: adlib.Edit, work: Path, cache: Path, cache_only: bool) -> None:
    """The words stage of a build, then the warnings of the captions that leave the frame."""
    stage_words(ed, work, cache, cache_only)
    speech.words_came_ready()
    for line in cut_caption_lines(ed, work):
        media_tools.log(line)


def background_tokens(k: adlib.Take, al: list[dict], ww: list[dict], a, sr: int) -> set[int]:
    """captions.dropBackground (opt-in, 2026-12-10): indices of the take's caption tokens that are
    background voice, by the review's measure (audio/analisar/voz_de_fundo.py: heard words 25 dB or more under the
    median word level of the take, on the raw take audio `a`). `al` and `ww` are take-relative."""
    import background_words
    if len(ww) < audio.BACKGROUND_MIN_WORDS:
        return set()
    levels = audio.word_levels(a, sr, ww)
    med, flags = audio.background_flags(levels)
    drops = background_words.caption_drops(al, ww, flags)
    for j in drops:
        media_tools.log(f"take {k.id}: «{al[j]['text']}» em {k.out + al[j]['start']:.2f} s é voz de fundo "
                        f"(captions.dropBackground): fora da legenda")
    return set(drops)


def caption_words(words: list[dict]) -> list[dict]:
    """The take's words the caption shows (captions.dropBackground): the background ones leave.
    A removed word that ended a sentence still closes the caption group before it (`close`)."""
    shown = []
    for w in words:
        if not w.get("background"):
            shown.append(w)
        elif shown and re.search(r"[.!?]$", w["text"]):
            shown[-1] = {**shown[-1], "close": True}
    return shown
