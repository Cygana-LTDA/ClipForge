"""What each take says: its 16 kHz audio and its Whisper words, from the caches or heard now, and the queued commands that
ask for them. words_stage.py makes the captions of them.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_files
import adlib
import audio
import reuse_report
import speech
from build_cache import code_digest, other_code
from media import media_cache, media_tools
from media.keys import file_stamp, input_key, tool_stamp


def valid_cached_words(words) -> bool:
    return isinstance(words, list) and all(
        isinstance(word, dict) and isinstance(word.get("text"), str) and all(
            type(word.get(f)) in (int, float) and math.isfinite(word[f]) for f in ("start", "end")
        ) and 0 <= word["start"] <= word["end"]
        for word in words
    )


# Tag of the Whisper model and decoding options of speech.transcribe. Bump it when either changes:
# it is the only part of the words keys that names them.
WHISPER_TAG = "words-medium-novad-v2"


class WordsNotCached(RuntimeError):
    """The words stage ran cache-only (build.py --no-whisper, preview.py) and these voice takes
    have no cached Whisper words."""

    def __init__(self, takes: list[str]):
        self.takes = list(takes)
        super().__init__(f"tomadas sem palavras em cache: {', '.join(self.takes)}")


whisper_forbidden = False
# build.py --redo-words: take ids whose cached words are ignored, and the entries already redone in this run (a hook
# shares the take of the main version: it is transcribed once).
_redo_takes: frozenset[str] = frozenset()
_redone: set[str] = set()


def take_interval(k: adlib.Take) -> tuple[str, str]:
    return f"{k.start:.4f}", f"{k.end - k.start:.4f}"


def legacy_words_path(k: adlib.Take, hot: str, lang: str, cache: Path) -> Path:
    """Per-folder entry of builds before the shared cache (key: source path/inode stamp). Only read:
    a hit is promoted to the shared cache so existing workspaces never transcribe again."""
    key = input_key(WHISPER_TAG, take_audio_key(k), tool_stamp("ffmpeg"), hot, lang)
    return cache / f"words-{key}.json"


def shared_words(k: adlib.Take, hot: str, lang: str) -> tuple[Path, dict]:
    """(entry path, metadata) of a take's words in the shared cache. The key is the source CONTENT,
    the take interval, the FFmpeg that extracts the 16 kHz audio and the Whisper settings."""
    cid = media_cache.source_id(ad_files.take_source(k))
    start, duration = take_interval(k)
    key = input_key(WHISPER_TAG, ad_files.SHARED_KEY, cid, start, duration, tool_stamp("ffmpeg"), hot, lang)
    meta = {"version": reuse_report.WORDS_VERSION, "source": cid, "start": start, "duration": duration,
            "hotwords": hot, "language": lang, "model": WHISPER_TAG}
    return media_cache.entry("words", cid, key, ".json"), meta


def entry_problem(path: Path, meta: dict) -> str | None:
    """Why an existing words entry cannot be used, or None (also when there is no file). An entry like this is
    transcribed again and replaced: publish() keeps the first file, so it used to be transcribed in every build
    (unreadable) or to stop every build at the same take (no words)."""
    if not path.exists():
        return None
    words = reuse_report.read_words_entry(path)
    if not valid_cached_words(words):
        return "entrada do cache ilegível"
    if not words:
        return "entrada do cache sem palavras"
    doc = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(doc, dict) and any(doc[field] != value for field, value in meta.items() if field in doc):
        return "entrada do cache de outro trecho"
    return None


def must_redo(k: adlib.Take, entry: Path) -> bool:
    return k.id in _redo_takes and entry.name not in _redone


def words_reason(k: adlib.Take, entry: Path, meta: dict) -> str:
    """Why the take goes to Whisper, for the reuse summary and --plan."""
    if must_redo(k, entry):
        return "pedido em --redo-words"
    return entry_problem(entry, meta) or reuse_report.words_miss_reason(meta["source"], meta["start"], meta["duration"])


def lookup_words(k: adlib.Take, hot: str, lang: str, cache: Path, promote: bool = True) -> tuple[list | None, str | None]:
    """(words, "shared" | "legacy") from the caches without transcribing, or (None, None).
    `promote=False` only looks: missing_words() runs before the stage, and promoting there made
    the stage itself report legacy folder entries as "shared" (seen on the real Pixel cache)."""
    shared, meta = shared_words(k, hot, lang)
    if must_redo(k, shared):
        return None, None
    problem = entry_problem(shared, meta)
    words = None if problem else reuse_report.read_words_entry(shared)
    if words:
        return words, "shared"
    words = reuse_report.read_words_entry(legacy_words_path(k, hot, lang, cache))
    if words and valid_cached_words(words):
        if promote:
            (media_cache.replace_entry_json if problem else media_cache.write_entry_json)(shared, {**meta, "words": words})
        return words, "legacy"
    return None, None


def synthetic_words(k: adlib.Take, hot: str, lang: str) -> bool:
    """The take's cached words were written evenly spaced from the text by the Cenário 3D pilot
    (`synthetic: true` in the shared entry), not heard by Whisper: good for a draft of a room before
    the recording exists, never a temporal authority (docs/index.html#contratos)."""
    entry, meta = shared_words(k, hot, lang)
    if must_redo(k, entry) or entry_problem(entry, meta):
        return False                       # about to be replaced by what Whisper hears
    try:
        doc = json.loads(entry.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(doc, dict) and doc.get("synthetic") is True


def words_file_synthetic(work: Path) -> bool:
    try:
        doc = json.loads((work / "words.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(doc, dict) and doc.get("synthetic") is True


def has_sound(k: adlib.Take, wav: Path, synthetic: bool = False) -> bool:
    """False for a silent voice take over synthetic words (a draft before the recording). Any other
    silent voice take stops here with its reason: further on it was «could not measure loudness» or
    a loudnorm error about measured_I=-inf that named no take."""
    peak = audio.peak_db(audio.read_wav(wav)[0])
    if peak >= audio.SILENT_PEAK_DB:
        return True
    if synthetic:
        return False
    raise RuntimeError(f"o take {k.id} não tem som: pico de {peak:.0f} dB entre {k.start:.2f} e {k.end:.2f} s de "
                       f"{Path(ad_files.take_source(k)).name} (o mínimo é {audio.SILENT_PEAK_DB:.0f} dB). Confira o áudio da gravação; "
                       'se ninguém fala no trecho, use "audio": "mute" ou "ambient"')


def missing_words(ed: adlib.Edit, cache: Path) -> list[str]:
    """Voice takes of the edit whose Whisper words are in no cache (shared or this folder's)."""
    d = ed.data
    hot, lang = d.get("hotwords", ""), d.get("language", "pt")
    return [k.id for k in ed.takes if k.audio == "voice" and lookup_words(k, hot, lang, cache, promote=False)[0] is None]


def cached_transcription(k: adlib.Take, a, hot: str, lang: str, cache: Path | None) -> list[dict]:
    """Whisper words of one take, cached in the shared cache (media_cache; key: source content,
    take times, hotwords, language, model). Re-running `words` after editing only the take text,
    building a hook or a sibling edit of the same raws in another work folder does not transcribe
    again. Entries of the old per-folder <cache>/words-*.json still hit and are promoted."""
    if cache is None:
        reuse_report.note(k.id, "words", "processed", "sem cache")
        return speech.transcribe(a, hot, lang)
    words, status = lookup_words(k, hot, lang, cache)
    if words is not None:
        media_tools.log(f"take {k.id}: Whisper do cache {'compartilhado' if status == 'shared' else 'da pasta (promovido ao compartilhado)'}")
        reuse_report.note(k.id, "words", status)
        return words
    if whisper_forbidden:
        raise WordsNotCached([k.id])
    shared, meta = shared_words(k, hot, lang)
    reason = words_reason(k, shared, meta)
    wrong = must_redo(k, shared) or entry_problem(shared, meta) is not None
    ww = speech.transcribe(a, hot, lang)
    if ww:                                 # «nobody speaks» is an error of the stage, never something to remember
        (media_cache.replace_entry_json if wrong else media_cache.write_entry_json)(shared, {**meta, "words": ww})
        _redone.add(shared.name)
    reuse_report.note(k.id, "words", "processed", reason)
    return ww


def take_audio_key(k: adlib.Take) -> list:
    # Path/inode identity: keys of the per-folder legacy entries and of the audio stage receipt.
    # Keep it unchanged, or existing receipts and legacy entries stop matching.
    return [file_stamp(Path(ad_files.take_source(k))), f"{k.start:.4f}", f"{k.end - k.start:.4f}"]


# The digest of code_wav() when every recording on disk was cut. Like base_stage.FILTERS_OF_ALWAYS: whoever changes the command leaves it as it is.
WAV_OF_ALWAYS = "fe56157e830d808f049f58aafc33a1fdc75263bc366ace42dd68c93d3a44ae2b"


def code_wav() -> str:
    """How the code takes the sound of a take out of its recording, which edit.json does not choose."""
    return code_digest(audio.wav_command("<recording>", Path("<wav>"), 1.0, 2.0, 48000))


def take_pcm_paths(k: adlib.Take, sr: int, cache: Path) -> tuple[Path, Path]:
    """(shared entry, legacy per-folder entry) of a take's audio at `sr` Hz."""
    other = other_code(code_wav(), WAV_OF_ALWAYS)
    cid = media_cache.source_id(ad_files.take_source(k))
    start, duration = take_interval(k)
    shared = media_cache.entry("pcm", cid, input_key("take-pcm-v1", ad_files.SHARED_KEY, cid, start, duration, sr, tool_stamp("ffmpeg"), *other), ".wav")
    return shared, cache / f"pcm-{input_key('take-pcm-v1', take_audio_key(k), sr, tool_stamp('ffmpeg'), *other)}.wav"


def cached_take_pcm(k: adlib.Take, sr: int, cache: Path) -> tuple[Path | None, str | None]:
    """(file, "shared" | "legacy") of a take's cached audio at `sr` Hz without extracting or
    promoting it, or (None, None)."""
    shared, legacy = take_pcm_paths(k, sr, cache)
    if media_cache.has_file(shared):
        return shared, "shared"
    if file_stamp(legacy) is not None:
        return legacy, "legacy"
    return None, None


def extract_take_wav(k: adlib.Take, out: Path, sr: int, cache: Path | None) -> Path:
    if cache is None:
        out.unlink(missing_ok=True)      # may still be a hard link to a cache entry: never write through it
        reuse_report.note(k.id, f"pcm{sr}", "processed", "sem cache")
        return audio.extract_wav(ad_files.take_source(k), out, k.start, k.end - k.start, sr=sr)
    shared, legacy = take_pcm_paths(k, sr, cache)
    if media_cache.has_file(shared):
        media_tools.log(f"take {k.id}: áudio {sr} Hz do cache compartilhado")
        reuse_report.note(k.id, f"pcm{sr}", "shared")
    elif file_stamp(legacy) is not None:
        media_cache.adopt(legacy, shared)
        media_tools.log(f"take {k.id}: áudio {sr} Hz do cache da pasta (promovido ao compartilhado)")
        reuse_report.note(k.id, f"pcm{sr}", "legacy")
    else:
        tmp = media_cache.temp_for(shared)
        try:
            audio.extract_wav(ad_files.take_source(k), tmp, k.start, k.end - k.start, sr=sr)
            media_cache.publish(tmp, shared)
        finally:
            tmp.unlink(missing_ok=True)
        reuse_report.note(k.id, f"pcm{sr}", "processed")
    ad_files.link_or_copy(shared, out)
    return out


def set_redo(ed: adlib.Edit, takes: list[str], stages: list[str], no_whisper: bool) -> None:
    """--redo-words: remember which takes to transcribe again, or stop saying what is wrong with the request."""
    global _redo_takes
    voices = {k.id for v in (ed, *(adlib.load_edit(ed.path, hook=h) for h in ed.hook_ids)) for k in v.takes if k.audio == "voice"}
    unknown = [t for t in takes if t not in voices]
    if unknown or not takes:
        raise SystemExit(f"--redo-words: {', '.join(unknown) or 'nenhum trecho'} não é trecho com fala deste edit ({', '.join(sorted(voices))})")
    if "words" not in stages or no_whisper:
        raise SystemExit("--redo-words transcreve de novo: rode com a etapa words e sem --no-whisper")
    _redo_takes = frozenset(takes)
    _redone.clear()


def redo_command(ed: adlib.Edit, work: Path, takes: list[str]) -> str:
    """The queued command that transcribes these takes again over the cached words."""
    root, hook = (work.parents[1], f" --hook {ed.hook['id']}") if ed.hook else (work, "")
    return f"{whisper_command(str(ed.path), str(root), len(takes))} --redo-words {','.join(takes)}{hook}"


def whisper_command(edit: str, work: str, audios: int) -> str:
    """The queued words command for a message (SKILL.md: everything that loads Whisper goes
    through whisper_lock.py). `audios`: the takes it will hear, which give its place in the queue."""
    python = r".venv\Scripts\python.exe"
    return (f'{python} "{adpaths.SCHEDULER / "whisper_lock.py"}" --audios {audios} -- {python} '
            f'"{Path(__file__).with_name("build.py").resolve()}" "{edit}" --work "{work}" --stages words,overlay')
