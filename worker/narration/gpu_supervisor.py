"""Supervise GPU narration engines: text preparation, hang limits, retry and cleanup.

`narrate.py render-batch` calls `render_batch` with the command the API wrote.
One batch is one narration job's paragraphs that need new audio, so the model
loads once per job instead of once per paragraph (VoxCPM2 took ~60 s to load in F0).

Robustness rules (docs/motor-animacao.md section 9 and AGENTS.md):
- the model runs in a child process (gpu_engine.py); a generation that
  produces no event for `generationTimeoutSeconds` (120 s) is a hang: the
  child's process tree is killed and that paragraph is retried once in a
  fresh child. A paragraph that fails or hangs twice fails the batch;
- the child's stdout is untrusted process output: only JSON objects with a
  known event and the expected fields are accepted, anything else is logged
  to stderr and ignored;
- every file this batch writes lives in the job workspace; on failure the
  raw and finished WAVs of the batch are deleted before the error propagates
  (the API also deletes the whole workspace), so no partial audio survives;
- the API cancels by killing this process tree, which includes the child.

Only the final `result` line and `progress` lines are printed on stdout.
"""

from __future__ import annotations

import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Callable

import audio_post
import textprep

ENGINE_SCRIPT = Path(__file__).with_name("gpu_engine.py")
# Engines gpu_engine.py implements and the voice modes each one accepts.
ENGINES = {"voxcpm2": {"design", "clone"}, "qwen": {"custom", "design", "clone"}}
ATTENTION = {"sdpa", "eager"}
MAX_ITEMS = 400
MAX_STYLE_CHARS = 300
MAX_ATTEMPTS = 2
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class NarrationError(RuntimeError):
    pass


def _text(value, name: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit or CONTROL.search(value):
        raise NarrationError(f"Invalid {name}")
    return value.strip()


def _number(value, name: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise NarrationError(f"Invalid {name}")
    return value


def validate(command: dict, workspace: Path) -> dict:
    """Check the API command before any process or file is touched."""
    engine = command.get("engine")
    if engine not in ENGINES:
        raise NarrationError("Unknown GPU engine")
    language = command.get("language")
    try:
        textprep.language_family(language if isinstance(language, str) else "")
    except ValueError as error:
        raise NarrationError(str(error)) from error
    model = Path(_text(command.get("modelPath"), "modelPath", 1000))
    if not (model / "config.json").is_file():
        raise NarrationError("The model folder has no config.json")
    voice = command.get("voice")
    if not isinstance(voice, dict) or voice.get("mode") not in ENGINES[engine]:
        raise NarrationError("Invalid voice")
    if voice["mode"] == "custom":
        voice = {"mode": "custom", "speaker": _text(voice.get("speaker"), "speaker", 40)}
    elif voice["mode"] == "design":
        voice = {"mode": "design", "description": _text(voice.get("description"), "voice description", 2000)}
    else:
        reference = voice.get("reference")
        if not isinstance(reference, dict):
            raise NarrationError("The cloned voice needs a reference")
        wav = Path(_text(reference.get("wav"), "reference wav", 1000))
        if not wav.is_file():
            raise NarrationError("The clone reference WAV does not exist")
        voice = {"mode": "clone", "reference": {"wav": str(wav), "text": _text(reference.get("text"), "reference text", 2000)}}
    style = command.get("style")
    if style is not None:
        style = _text(style, "style", MAX_STYLE_CHARS)
        if voice["mode"] == "clone":
            raise NarrationError("The cloned voice does not accept style instructions")
    runtime = command.get("runtime")
    if not isinstance(runtime, dict):
        raise NarrationError("Invalid runtime")
    hip = runtime.get("hipVisibleDevices")
    if not isinstance(hip, str) or not re.fullmatch(r"\d{1,2}", hip):
        raise NarrationError("Invalid HIP_VISIBLE_DEVICES")
    clean_runtime = {
        "deviceName": _text(runtime.get("deviceName"), "deviceName", 120), "hipVisibleDevices": hip,
        "generationTimeoutSeconds": _number(runtime.get("generationTimeoutSeconds"), "generation timeout", 0.5, 1800),
        "loadTimeoutSeconds": _number(runtime.get("loadTimeoutSeconds"), "load timeout", 0.5, 3600),

        "allocConf": runtime.get("allocConf", "expandable_segments:True"),
    }
    if not isinstance(clean_runtime["allocConf"], str) or CONTROL.search(clean_runtime["allocConf"]):
        raise NarrationError("Invalid allocator configuration")
    # Engine-specific settings, each validated only for the engine that uses it.
    if engine == "voxcpm2":
        clean_runtime["cfgValue"] = _number(runtime.get("cfgValue"), "cfgValue", 0.5, 10)
        clean_runtime["inferenceTimesteps"] = int(_number(runtime.get("inferenceTimesteps"), "inferenceTimesteps", 1, 100))
    else:
        if runtime.get("attention") not in ATTENTION:
            raise NarrationError("Invalid attention implementation")
        clean_runtime["attention"] = runtime["attention"]
        clean_runtime["maxNewTokens"] = int(_number(runtime.get("maxNewTokens"), "maxNewTokens", 64, 8192))
    root = workspace.resolve()
    items = command.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_ITEMS:
        raise NarrationError("Invalid items")
    clean_items = []
    outputs = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise NarrationError("Invalid item")
        output = Path(_text(item.get("output"), "output", 1000)).resolve()
        if output.parent != root or output.suffix.lower() != ".wav" or output.exists() or output in outputs:
            raise NarrationError("Each output must be a new WAV directly inside the job workspace")
        outputs.add(output)
        seed = item.get("seed")
        if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2**31:
            raise NarrationError("Invalid seed")
        text = _text(item.get("text"), "text", textprep.MAX_PARAGRAPH_CHARS)
        try:
            sentences = textprep.prepare(text, language)
        except ValueError as error:
            raise NarrationError(str(error)) from error
        clean_items.append({"index": index, "output": output, "seed": seed, "style": style,
                            "sentences": [{"text": sentence.text, "pauseAfterMs": sentence.pause_after_ms} for sentence in sentences]})
    ffmpeg = _text(command.get("ffmpeg", "ffmpeg"), "ffmpeg", 1000)
    return {"engine": engine, "language": language, "modelPath": str(model), "voice": voice,
            "runtime": clean_runtime, "items": clean_items, "ffmpeg": ffmpeg}


def kill_tree(process: subprocess.Popen) -> None:
    if process.poll() is None:
        if os.name == "nt":
            # taskkill /T takes the descendants too; Popen.kill would leave them.
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, check=False)
        else:
            process.kill()
    try:
        process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        pass


def parse_event(line: str) -> dict | None:
    """Accept only well-formed protocol events from the child."""
    line = line.strip()
    if not line.startswith("{") or len(line) > 20_000:
        return None
    try:
        event = json.loads(line)
    except ValueError:
        return None
    if not isinstance(event, dict) or event.get("event") not in {
            "ready", "load-failed", "gen-start", "gen-done", "item-done", "item-failed", "finished"}:
        return None
    if event["event"] in {"gen-start", "gen-done", "item-done", "item-failed"}:
        if isinstance(event.get("item"), bool) or not isinstance(event.get("item"), int):
            return None
    if event["event"] == "item-done":
        frames = event.get("frames")
        if isinstance(frames, bool) or not isinstance(frames, int) or not 0 < frames <= audio_post.SAMPLE_RATE * 3600:
            return None
    return event


def _pump(stream, sink: queue.Queue) -> None:
    for line in iter(stream.readline, ""):
        sink.put(line)
    sink.put(None)


def _log(message: dict) -> None:
    print(json.dumps(message, ensure_ascii=False), file=sys.stderr, flush=True)


class Attempt:
    """One child process and the events it produced."""

    def __init__(self, python: str, script: Path, plan_path: Path, env: dict) -> None:
        self.process = subprocess.Popen([python, str(script), str(plan_path)], stdout=subprocess.PIPE, stderr=None,
                                        stdin=subprocess.DEVNULL, env=env, text=True, encoding="utf-8", errors="replace")
        self.lines: queue.Queue = queue.Queue()
        threading.Thread(target=_pump, args=(self.process.stdout, self.lines), daemon=True).start()


def render_batch(command: dict, workspace: Path, *, python: str = sys.executable, engine_script: Path = ENGINE_SCRIPT,
                 emit: Callable[[dict], None] | None = None, clock: Callable[[], float] = time.monotonic) -> dict:
    emit = emit or (lambda message: print(json.dumps(message, allow_nan=False), flush=True))
    plan = validate(command, workspace)
    runtime = plan["runtime"]
    items = plan["items"]
    for item in items:
        item["rawPath"] = str(item["output"].with_suffix(".raw.wav"))
    env = {**os.environ, "HIP_VISIBLE_DEVICES": runtime["hipVisibleDevices"], "HF_HUB_OFFLINE": "1",
           "TRANSFORMERS_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false", "PYTHONIOENCODING": "utf-8",
           "PYTHONUNBUFFERED": "1"}
    if runtime["allocConf"]:
        env["PYTORCH_HIP_ALLOC_CONF"] = runtime["allocConf"]
    plan_path = workspace / f"gpu-plan-{uuid.uuid4().hex}.json"
    results: dict[int, dict] = {}
    attempts = {item["index"]: 0 for item in items}
    loads: list[dict] = []
    attempt: Attempt | None = None
    succeeded = False
    try:
        while len(results) < len(items):
            pending = [item for item in items if item["index"] not in results]
            child_plan = {key: plan[key] for key in ("engine", "language", "modelPath", "voice", "runtime")}
            child_plan["items"] = [{key: (str(value) if isinstance(value, Path) else value) for key, value in item.items()}
                                   for item in pending]
            plan_path.write_text(json.dumps(child_plan, ensure_ascii=False), encoding="utf-8")
            attempt = Attempt(python, engine_script, plan_path, env)
            outcome, current, detail = _watch(attempt, plan, pending, results, loads, emit, clock)
            kill_tree(attempt.process)
            attempt = None
            if outcome == "done":
                continue
            if outcome == "load-failed":
                raise NarrationError(f"The {plan['engine']} engine could not load: {detail}")
            attempts[current] += 1
            _log({"supervisor": outcome, "item": current, "attempt": attempts[current], "detail": detail})
            if attempts[current] >= MAX_ATTEMPTS:
                raise NarrationError(f"Paragraph {current + 1} failed twice ({outcome}): {detail}")
            Path(items[current]["rawPath"]).unlink(missing_ok=True)
        succeeded = True
        ordered = [results[item["index"]] for item in items]
        return {"type": "result", "items": [{"frames": row["frames"], "sampleRate": audio_post.SAMPLE_RATE,
                                             "loudnessLufs": None, "truePeakDb": None} for row in ordered],
                "engine": {"loads": loads, "items": ordered}}
    finally:
        if attempt is not None:
            kill_tree(attempt.process)
        plan_path.unlink(missing_ok=True)
        for item in items:
            Path(item["rawPath"]).unlink(missing_ok=True)
            Path(item["rawPath"]).with_suffix(".tmp.wav").unlink(missing_ok=True)
            item["output"].with_suffix(".post.wav").unlink(missing_ok=True)
            if not succeeded:
                item["output"].unlink(missing_ok=True)


def _watch(attempt: Attempt, plan: dict, pending: list[dict], results: dict, loads: list, emit, clock):
    """Follow one child until it finishes, fails or hangs.

    Returns (outcome, index of the paragraph in progress, detail).
    """
    runtime = plan["runtime"]
    total = len(plan["items"])
    by_index = {item["index"]: item for item in pending}
    current = pending[0]["index"]
    ready = False
    deadline = clock() + runtime["loadTimeoutSeconds"]
    while True:
        remaining = deadline - clock()
        if remaining <= 0:
            return ("load-timeout" if not ready else "hang"), current, f"no progress for {runtime['generationTimeoutSeconds']} s" if ready else "load timeout"
        try:
            line = attempt.lines.get(timeout=min(0.25, remaining))
        except queue.Empty:
            continue
        if line is None:
            code = attempt.process.wait()
            if len(results) == total:
                return "done", current, None
            return "crash", current, f"engine exited with code {code}"
        event = parse_event(line)
        if event is None:
            if line.strip():
                _log({"ignoredEngineOutput": line.strip()[:500]})
            continue
        kind = event["event"]
        if kind == "load-failed":
            return "load-failed", current, str(event.get("error", ""))[:800]
        if kind == "ready":
            ready = True
            loads.append({"loadSeconds": event.get("loadSeconds"), "info": event.get("info")})
        elif kind in {"gen-start", "gen-done", "item-done", "item-failed"}:
            if not ready or event["item"] not in by_index:
                return "crash", current, f"unexpected event {kind} for item {event['item']}"
            current = event["item"]
            if kind == "item-failed":
                return "item-failed", current, str(event.get("error", ""))[:800]
            if kind == "item-done":
                item = by_index[current]
                frames = _finish_item(plan["ffmpeg"], item, event["frames"])
                results[current] = {"frames": frames, "seed": item["seed"], "sentences": len(item["sentences"]),
                                    **{key: event.get(key) for key in (
                                        "sampleRate", "generationSeconds", "speechSeconds", "peakVramReservedMiB",
                                        "peakVramAllocatedMiB", "deviceUsedMiB", "deviceTotalMiB")}}
                emit({"type": "progress", "completed": len(results), "total": total})
                following = [row["index"] for row in pending if row["index"] not in results]
                if following:
                    current = following[0]
        elif kind == "finished":
            if len(results) != total:
                return "crash", current, "engine finished before every paragraph"
        if ready:
            deadline = clock() + runtime["generationTimeoutSeconds"]


def _finish_item(ffmpeg: str, item: dict, frames: int) -> int:
    raw = Path(item["rawPath"])
    if audio_post.read_any_wav(raw)[0].size != frames:
        raise NarrationError("The engine WAV does not match its reported length")
    post = item["output"].with_suffix(".post.wav")
    filtered = audio_post.filter_segment(ffmpeg, raw, post)
    os.replace(post, item["output"])
    raw.unlink(missing_ok=True)
    return filtered
