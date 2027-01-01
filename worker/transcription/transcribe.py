"""CPU-first local transcription worker for ClipForge."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from transcription import spoken_words  # noqa: E402


# WhisperSelection.ModelNotInstalled of the API, which then says how to install it.
MODEL_NOT_INSTALLED = 3


class ModelNotInstalled(Exception):
    pass


def installed_model(name: str) -> str:
    """The folder of a model that is on this machine. With a file missing, faster-whisper would fetch the tokenizer from the network."""
    from faster_whisper import download_model

    try:
        folder = Path(name) if Path(name).is_dir() else Path(download_model(name, local_files_only=True))
    except FileNotFoundError:                            # LocalEntryNotFoundError of huggingface_hub is one
        folder = None
    if folder is None or not all((folder / file).is_file() for file in ("model.bin", "config.json", "tokenizer.json")):
        raise ModelNotInstalled(f"O modelo Whisper «{name}» não está instalado; worker/transcription/install_model.py {name} instala.")
    return str(folder)


def srt_time(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Transcreve áudio local com faster-whisper.")
    parser.add_argument("--audio", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--model", default="small")
    parser.add_argument("--device", choices=("cpu", "cuda", "auto"), default="cpu")
    parser.add_argument("--compute-type", default="int8")
    parser.add_argument("--language", default="en")
    parser.add_argument("--cpu-threads", type=int, default=max(1, (os.cpu_count() or 4) - 2))
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--hotwords", default="")
    parser.add_argument("--sequential", action="store_true", help="uma janela depois da outra, sem lote: mais lento")
    parser.add_argument("--local-files-only", action="store_true", help="nunca procura o modelo na rede")
    parser.add_argument("--hint-stretches", type=Path, help="JSON [{text, start, end}]: o roteiro, que vem depois das hotwords, com o tempo de cada parte")
    parser.add_argument("--recording", action="store_true", help="gravação, não narração gerada: junta os números partidos e põe no lugar a palavra que entra antes da voz")
    parser.add_argument("--names", default="", help="com --recording: nomes do vídeo, separados por vírgula; o áudio é ouvido mais uma vez, só para a grafia deles")
    parser.add_argument("--retake", type=Path, help="JSON {transcript, pieces: [{start, end}]}: ouve só esses trechos e mantém o resto da transcrição")
    return parser.parse_args()


# Whisper hears 30 s at a time and keeps 223 tokens of a hint. With more than that it writes the beginning of a narration as
# something else altogether, so a longer script goes in stretches, each with its own text (docs/index.html#transcricao).
HINT_TOKENS = 220
STRETCH_SECONDS = 28.0
# A hint sometimes makes Whisper skip what it covers, or write it out of order. A stretch less like its text than this is
# heard again in smaller ones, and without the hint.
HINT_HEARD = 0.9


def hint_groups(stretches: list[dict]) -> list[list[dict]]:
    """The parts of the script joined while they fit in one window."""
    groups: list[list[dict]] = []
    for item in stretches:
        if groups and item["end"] - groups[-1][0]["start"] <= STRETCH_SECONDS:
            groups[-1].append(item)
        else:
            groups.append([item])
    return groups


def moved(segments, seconds: float) -> list:
    """The segments of a stretch in the time of the whole audio."""
    from types import SimpleNamespace

    return [SimpleNamespace(start=segment.start + seconds, end=segment.end + seconds, text=segment.text, words=[
        SimpleNamespace(word=word.word, start=word.start + seconds, end=word.end + seconds, probability=word.probability)
        for word in segment.words or []]) for segment in segments]


def likeness(text: str, segments: list) -> float:
    """0–1: how much of a text was heard, in its order."""
    from difflib import SequenceMatcher

    said = " ".join(word.word for segment in segments for word in segment.words or [])
    return SequenceMatcher(None, *(re.findall(r"\w+", side.lower()) for side in (text, said)), autojunk=False).ratio()


def in_stretches(model, audio: str, groups: list[list[dict]], hotwords: str, options: dict):
    """The same as `model.transcribe` of the whole audio, one stretch after the other, each with the words it is expected to have."""
    from faster_whisper.audio import decode_audio
    from types import SimpleNamespace

    rate = 16_000
    samples = decode_audio(audio, sampling_rate=rate)
    info = SimpleNamespace(language=options["language"], language_probability=1.0, duration=len(samples) / rate)

    def listen(group: list[dict], end: float) -> list:
        start, text = group[0]["start"], " ".join(item["text"] for item in group)

        def ask(hint: str) -> list:
            return moved(model.transcribe(samples[round(start * rate):round(end * rate)], **{**options, "hotwords": hint or None})[0], start)

        best = ask(", ".join(filter(None, [hotwords, text])))
        if likeness(text, best) >= HINT_HEARD:
            return best
        others = [ask(hotwords)]
        if len(group) > 1:
            half = len(group) // 2
            others.append(listen(group[:half], group[half]["start"]) + listen(group[half:], end))
        return max(best, *others, key=lambda segments: likeness(text, segments))

    def heard():
        for at, group in enumerate(groups):
            # The last one takes what the rounding left, and a pause belongs to the stretch before it.
            yield from listen(group, groups[at + 1][0]["start"] if at + 1 < len(groups) else info.duration)

    return heard(), info


SAMPLE_RATE = 16_000


def sound_of(audio: str):
    """The number of samples of a recording and a function that reads a piece of it.

    The API always sends a WAV as Whisper hears it, so a piece comes from the file: hours of sound do not fit in memory next to the
    model. Any other file, given by hand, is decoded whole."""
    import numpy as np

    try:
        with wave.open(audio) as file:
            if (file.getnchannels(), file.getsampwidth(), file.getframerate()) == (1, 2, SAMPLE_RATE):
                def read(first: int, last: int):
                    with wave.open(audio) as file:
                        file.setpos(first)
                        return np.frombuffer(file.readframes(last - first), np.int16).astype(np.float32) / 32768
                return file.getnframes(), read
    except (wave.Error, EOFError):
        pass
    from faster_whisper.audio import decode_audio
    samples = decode_audio(audio, sampling_rate=SAMPLE_RATE)
    return len(samples), lambda first, last: samples[first:last]


# The detector remembers what it just heard, so each block starts a minute before: in 43 minutes of speech one word of 6,548 moved,
# by one frame, from where the whole at once put it. With 10 s, four did, one of them by 0.2 s.
VOICE_BLOCK_FRAMES = 18_750      # 10 minutes
VOICE_WARM_UP_FRAMES = 1_875


def voice_in(read, first: int, last: int) -> list[float]:
    """The chance of a voice in each frame of `spoken_words.FRAME_SECONDS`, by the detector that comes with faster-whisper."""
    import numpy as np
    from faster_whisper.vad import get_vad_model

    size = round(SAMPLE_RATE * spoken_words.FRAME_SECONDS)
    chances: list[float] = []
    for at in range(first, last, VOICE_BLOCK_FRAMES * size):
        begin = max(first, at - VOICE_WARM_UP_FRAMES * size)
        part = read(begin, min(last, at + VOICE_BLOCK_FRAMES * size))
        heard = np.asarray(get_vad_model()(np.pad(part, (0, -len(part) % size)))).reshape(-1)
        chances.extend(heard[(at - begin) // size:].tolist())
    return chances


def words_of(segment, whole_numbers: bool) -> list[dict]:
    """The words of a segment as the transcript keeps them."""
    words: list[dict] = []
    for word in segment.words or []:
        word_text = word.word.strip()
        if not word_text:
            continue
        if whole_numbers and words and spoken_words.ends_a_number(words[-1]["text"], word.word):
            words[-1].update(end=round(word.end, 3), text=words[-1]["text"] + word_text,
                             probability=min(words[-1]["probability"], round(word.probability, 5)))
            continue
        words.append({"start": round(word.start, 3), "end": round(word.end, 3), "text": word_text, "probability": round(word.probability, 5)})
    return words


def named(pipeline, source, words: list[dict], names: str, options: dict, progress=lambda seconds: None) -> list[dict]:
    """The words with the names of the video written right, from a second pass that only serves for that."""
    if not names or not words:
        return words
    told = []
    for segment in pipeline.transcribe(source, **{**options, "hotwords": ", ".join(filter(None, [options["hotwords"], names]))})[0]:
        told.extend(words_of(segment, True))
        progress(segment.end)
    return spoken_words.with_names(words, sorted(told, key=lambda word: word["start"]), names.split(","))


def heard_again(pipeline, audio: str, retake: dict, model: str, options: dict, names: str = "") -> dict:
    """The transcript that exists with only the pieces asked for heard again, each alone."""
    document = json.loads(Path(retake["transcript"]).read_text(encoding="utf-8"))
    length, read = sound_of(audio)
    words = [word for segment in document["segments"] for word in segment.get("words") or []]
    done = []
    for at, piece in enumerate(retake["pieces"]):
        first, last, start, end = spoken_words.span(words, piece["start"], piece["end"], length / SAMPLE_RATE)
        begin, finish = round(start * SAMPLE_RATE), round(end * SAMPLE_RATE)
        part = read(begin, finish)
        heard = [word for segment in moved(pipeline.transcribe(part, **options)[0], start) for word in words_of(segment, True)]
        if last > first and not heard:
            raise ValueError(f"O modelo {model} não ouviu fala de {piece['start']:.2f} a {piece['end']:.2f} s, onde a transcrição tem palavras. Nada mudou.")
        heard = named(pipeline, part, sorted(heard, key=lambda word: word["start"]), names, options)
        heard = spoken_words.starts_at_the_voice(heard, voice_in(read, begin, finish), start)
        words[first:last] = spoken_words.within(heard, start, end)
        done.append({**piece, "model": model, "wordsBefore": last - first, "wordsAfter": len(heard), **({"names": names} if names else {})})
        report_progress("transcribing", (at + 1) * 99.5 / len(retake["pieces"]))
    document["segments"] = segments_from_words(words)
    document["processing"] = {**(document.get("processing") or {}), "retakes": [*((document.get("processing") or {}).get("retakes") or []), *done]}
    return document


def write_transcript(output_dir: Path, document: dict, words: list[dict]) -> None:
    (output_dir / "transcript.json").write_text(
        json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = []
    for index, segment in enumerate(captions_from_words(words) if words else document["segments"], 1):
        lines.extend(
            [str(index), f"{srt_time(segment['start'])} --> {srt_time(segment['end'])}", segment["text"], ""]
        )
    (output_dir / "transcript.srt").write_text("\n".join(lines), encoding="utf-8")


def join_words(words: list[dict]) -> str:
    text = " ".join(str(item["text"]).strip() for item in words)
    text = re.sub(r"\s+([,.;:!?%\)\]\}])", r"\1", text)
    text = re.sub(r"([\(\[\{\$£€])\s+", r"\1", text)
    return re.sub(r"\s*([-’'])\s*", r"\1", text)


def captions_from_words(
    words: list[dict],
    max_characters: int = 32,
    max_duration: float = 5.0,
    include_words: bool = False,
) -> list[dict]:
    """Groups word timestamps into short, readable subtitle cues."""
    captions: list[dict] = []
    current: list[dict] = []
    for word in words:
        text = str(word.get("text", "")).strip()
        if not text:
            continue
        normalized = {**word, "text": text}
        candidate = join_words([*current, normalized])
        gap = float(normalized["start"]) - float(current[-1]["end"]) if current else 0.0
        duration = float(normalized["end"]) - float(current[0]["start"]) if current else 0.0
        attaches_to_previous = bool(re.match(r"^[,.;:!?%\)\]\}’'\-]", text))
        if current and not attaches_to_previous and (len(candidate) > max_characters or duration > max_duration or gap > 1.0):
            caption = {
                "start": current[0]["start"],
                "end": max(float(item["end"]) for item in current),
                "text": join_words(current),
            }
            if include_words:
                caption["words"] = list(current)
            captions.append(caption)
            current = []
        current.append(normalized)
    if current:
        caption = {
            "start": current[0]["start"],
            "end": max(float(item["end"]) for item in current),
            "text": join_words(current),
        }
        if include_words:
            caption["words"] = list(current)
        captions.append(caption)
    return captions


def segments_from_words(words: list[dict]) -> list[dict]:
    """Builds transcript segments from measured words in chronological order.

    Batched Whisper windows can overlap, so a word from the next generated
    segment may start slightly before the final word of the preceding segment.
    Sorting the measured words before regrouping preserves every timestamp while
    producing the monotonic global word order required by ClipForge.
    """
    ordered = sorted(words, key=lambda item: float(item["start"]))
    return captions_from_words(ordered, include_words=True)


_progress_lock = threading.Lock()
_progress_state: dict = {"type": "progress", "stage": "starting", "percent": 0.0}


def report_progress(stage: str, percent: float, eta_seconds: int | None = None) -> None:
    event = {
        "type": "progress",
        "stage": stage,
        "percent": round(max(0.0, min(100.0, percent)), 2),
    }
    if eta_seconds is not None:
        event["etaSeconds"] = max(0, eta_seconds)
    with _progress_lock:
        _progress_state.clear()
        _progress_state.update(event)
        print(json.dumps(event, ensure_ascii=False), flush=True)


def heartbeat(stop: threading.Event) -> None:
    while not stop.wait(10):
        with _progress_lock:
            print(json.dumps(_progress_state, ensure_ascii=False), flush=True)


def main() -> int:
    args = parse_args()
    audio = args.audio.resolve()
    output_dir = args.output_dir.resolve()
    if not audio.is_file():
        raise FileNotFoundError(f"Áudio não encontrado: {audio}")
    output_dir.mkdir(parents=True, exist_ok=True)

    heartbeat_stop = threading.Event()
    heartbeat_thread = threading.Thread(target=heartbeat, args=(heartbeat_stop,), daemon=True)
    heartbeat_thread.start()
    report_progress("loading_model", 0)
    from faster_whisper import BatchedInferencePipeline, WhisperModel

    model = WhisperModel(
        installed_model(args.model) if args.local_files_only else args.model,
        device=args.device,
        compute_type=args.compute_type,
        cpu_threads=max(1, args.cpu_threads),
        num_workers=1,
        local_files_only=args.local_files_only,
    )
    # The batch pads the last window, and the alignment may put a word past the end of the audio, which the API refuses.
    # Window after window the alignment knows how much of the last one is audio.
    pipeline = model if args.sequential else BatchedInferencePipeline(model=model)
    batch = {} if args.sequential else {"batch_size": max(1, args.batch_size)}
    report_progress("transcribing", 0)
    transcription_started = time.monotonic()
    stretches = json.loads(args.hint_stretches.read_text(encoding="utf-8")) if args.hint_stretches else []
    hint = ", ".join(filter(None, [args.hotwords.strip(), " ".join(item["text"] for item in stretches)]))
    options = {
        "language": args.language or None, "beam_size": 5, "vad_filter": True, "word_timestamps": True,
        "condition_on_previous_text": False, "log_progress": False, "hotwords": hint or None, **batch,
    }
    if args.retake:
        document = heard_again(pipeline, str(audio), json.loads(args.retake.read_text(encoding="utf-8")), args.model, options, args.names.strip())
        report_progress("finalizing", 100, 0)
        words = [word for segment in document["segments"] for word in segment["words"]]
        write_transcript(output_dir, document, words)
        heartbeat_stop.set()
        print(json.dumps({"ok": True, "segments": len(document["segments"]), "words": len(words), "language": document.get("language")}))
        return 0
    source = str(audio)
    if stretches and args.sequential:
        whole = len(model.hf_tokenizer.encode(" " + hint).ids) <= HINT_TOKENS
        generated, info = in_stretches(model, str(audio), [stretches] if whole else hint_groups(stretches), args.hotwords.strip(), options)
    else:
        generated, info = pipeline.transcribe(source, **options)
    segments = []
    all_words = []
    furthest_end = 0.0
    share = 0.5 if args.recording and args.names.strip() else 1.0                 # the names take a second pass

    def heard_until(seconds: float, done: float = 0.0) -> None:
        percent = 100.0 if info.duration <= 0 else min(99.5, 100.0 * (done + share * seconds / info.duration))
        elapsed = time.monotonic() - transcription_started
        report_progress("transcribing", percent, round(elapsed * (100.0 - percent) / percent) if percent > 0 else None)

    for segment in generated:
        text = segment.text.strip()
        if text:
            words = words_of(segment, args.recording)
            all_words.extend(words)
            segments.append({"start": round(segment.start, 3), "end": round(segment.end, 3), "text": text, "words": words})
        furthest_end = max(furthest_end, float(segment.end))
        heard_until(furthest_end)

    if args.recording:
        all_words = named(pipeline, source, sorted(all_words, key=lambda word: word["start"]), args.names.strip(), options,
                          progress=lambda seconds: heard_until(seconds, share))
    report_progress("finalizing", 100, 0)
    if all_words:
        if args.recording:
            length, read = sound_of(source)
            all_words = spoken_words.starts_at_the_voice(all_words, voice_in(read, 0, length))
        segments = segments_from_words(all_words)
        all_words = [word for segment in segments for word in segment["words"]]
    else:
        segments.sort(key=lambda item: float(item["start"]))

    document = {
        "language": info.language,
        "languageProbability": round(info.language_probability, 5),
        "duration": round(info.duration, 3),
        "wordTimestamps": True,
        "processing": {
            "model": args.model,
            "device": args.device,
            "computeType": args.compute_type,
            "cpuThreads": max(1, args.cpu_threads),
            "batchSize": 1 if args.sequential else max(1, args.batch_size),
            **({"names": args.names.strip()} if args.recording and args.names.strip() else {}),
        },
        "segments": segments,
    }
    write_transcript(output_dir, document, all_words)
    heartbeat_stop.set()
    print(json.dumps({"ok": True, "segments": len(segments), "words": len(all_words), "language": info.language}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ModelNotInstalled as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(MODEL_NOT_INSTALLED)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)
