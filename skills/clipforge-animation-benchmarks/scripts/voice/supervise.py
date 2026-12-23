"""Run one voice group under the measurement lock with hang detection.

Runs in the CPU bench venv (needs psutil). For each requested voice group it
plans the pending jobs (resumable: a key with a current, valid manifest record
is skipped), takes the shared heavy-measurement lock, launches `tts_worker.py`
in the group's venv and watches its JSON events:

- no "ready" within --load-timeout seconds  -> load hang, group aborted;
- a "start" without "done" within --timeout -> generation hang (120 s by
  default, the section 9 limit). The process tree is killed, the key is
  recorded as "hang" and the worker restarts on the remaining jobs;
- a worker that dies mid-job                -> "crash" for that key, restart;
- --max-consecutive-failures in a row        -> the group is aborted and
  recorded as failed, instead of looping on a broken runtime.

Hung or crashed keys are not retried on the next run unless --retry-failed is
given, so the hang rate stays measurable. The lock is released on every exit
path, including Ctrl+C.
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import secrets
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil

import bench_common as common
import corpus as corpus_module

sys.path.append(str(Path(__file__).resolve().parents[4] / "scheduler"))      # last: nothing here is shadowed
import measure_lock  # noqa: E402

HERE = Path(__file__).resolve().parent
DEFAULT_MODELS = Path.home() / ".cache" / "clipforge" / "voice-bench" / "models"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def reader(stream, sink: queue.Queue) -> None:
    for line in iter(stream.readline, ""):
        sink.put(line)
    sink.put(None)


def kill_tree(process: subprocess.Popen) -> None:
    try:
        parent = psutil.Process(process.pid)
        for child in parent.children(recursive=True):
            child.kill()
        parent.kill()
    except psutil.Error:
        pass
    process.wait(timeout=30)


def run_worker(python: Path, plan_path: Path, env: dict, log_path: Path, timeout: float, load_timeout: float) -> dict:
    """Run one worker process until it finishes, hangs or crashes."""
    with log_path.open("a", encoding="utf-8") as log:
        log.write(f"\n=== {now_iso()} {plan_path.name}\n")
        log.flush()
        process = subprocess.Popen([str(python), "-u", str(HERE / "tts_worker.py"), "--jobs", str(plan_path)],
                                   stdout=subprocess.PIPE, stderr=log, text=True, encoding="utf-8", errors="replace",
                                   env=env, cwd=str(HERE))
        events: queue.Queue = queue.Queue()
        threading.Thread(target=reader, args=(process.stdout, events), daemon=True).start()
        launched = time.monotonic()
        state = {"ready": None, "inflight": None, "inflightSince": None, "done": 0, "peakRssMiB": 0.0, "outcome": None}
        root = psutil.Process(process.pid)
        while True:
            try:
                line = events.get(timeout=0.25)
            except queue.Empty:
                line = ""
            if line is None:
                process.wait()
                if state["outcome"] is None:
                    state["outcome"] = "finished" if process.returncode == 0 and state["inflight"] is None else "crash"
                break
            if line:
                log.write(line)
                try:
                    event = json.loads(line)
                except ValueError:
                    event = {}
                kind = event.get("event")
                if kind == "ready":
                    state["ready"] = event
                elif kind == "load-failed":
                    state["outcome"] = "load-failed"
                    state["error"] = event.get("error")
                elif kind == "start":
                    state["inflight"], state["inflightSince"] = event["key"], time.monotonic()
                elif kind == "done":
                    state["inflight"], state["done"] = None, state["done"] + 1
            try:
                rss = sum(item.memory_info().rss for item in [root, *root.children(recursive=True)])
                state["peakRssMiB"] = max(state["peakRssMiB"], rss / 2**20)
            except psutil.Error:
                pass
            if state["ready"] is None and state["outcome"] is None and time.monotonic() - launched > load_timeout:
                state["outcome"] = "load-hang"
                kill_tree(process)
                break
            if state["inflight"] and time.monotonic() - state["inflightSince"] > timeout:
                state["outcome"] = "hang"
                kill_tree(process)
                break
        state["wallSeconds"] = round(time.monotonic() - launched, 3)
        state["peakRssMiB"] = round(state["peakRssMiB"], 1)
        state["returnCode"] = process.returncode
        log.write(f"=== outcome {state['outcome']} done={state['done']} peakRssMiB={state['peakRssMiB']}\n")
    return state


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice-root", type=Path, required=True)
    parser.add_argument("--group", action="append", required=True, help="Voice group from voices.json; repeatable")
    parser.add_argument("--python", type=Path, required=True, help="Interpreter of the group's bench venv")
    parser.add_argument("--models-root", type=Path, default=DEFAULT_MODELS)
    parser.add_argument("--kokoro-dir", type=Path)
    parser.add_argument("--clone-ref", type=Path, help="reference.json written by prepare_clone_reference.py")
    parser.add_argument("--voice", action="append", help="Restrict to these voice ids inside the group")
    parser.add_argument("--sentence", action="append", help="Restrict to these sentence ids (smoke runs)")
    parser.add_argument("--seeds", type=int, default=len(common.SEEDS))
    parser.add_argument("--no-determinism", action="store_true")
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument("--load-timeout", type=float, default=900.0)
    parser.add_argument("--max-consecutive-failures", type=int, default=3)
    parser.add_argument("--hip-visible-devices", default="0")
    parser.add_argument("--device-name", default="RX 9060 XT")
    parser.add_argument("--attention", default="sdpa", choices=("sdpa", "eager"))
    parser.add_argument("--max-new-tokens", type=int, default=2048)
    parser.add_argument("--voxcpm-dtype", default="float16", choices=("float16", "bfloat16", "float32"))
    parser.add_argument("--lock-file", type=Path, default=measure_lock.DEFAULT_LOCK)
    parser.add_argument("--yield-seconds", type=float, default=45.0,
                        help="Pause between groups so the render agent (30 s polling) can take the lock")
    args = parser.parse_args()

    corpus = corpus_module.load(args.voice_root / "corpus.json")
    catalog = common.load_catalog()
    clone_reference = common.load_clone_reference(args.clone_ref)
    voices = [voice for voice in catalog["voices"] if voice["group"] in args.group and (not args.voice or voice["id"] in args.voice)]
    if not voices:
        parser.error("No voices match the requested groups")
    by_group: dict[str, list[dict]] = {}
    for voice in voices:
        by_group.setdefault(voice["group"], []).append(voice)

    context = {
        "models_root": str(args.models_root), "kokoro_dir": str(args.kokoro_dir) if args.kokoro_dir else None,
        "device_name": args.device_name, "attention": args.attention, "max_new_tokens": args.max_new_tokens,
        "voxcpm_dtype": args.voxcpm_dtype, "descriptions": catalog["designDescriptions"],
        "clone_reference": clone_reference,
    }
    hashes = {voice["id"]: common.config_hash(voice, catalog, context, clone_reference) for voice in voices}
    seeds = tuple(common.SEEDS[: args.seeds])
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(2)
    run_dir = args.voice_root / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "HIP_VISIBLE_DEVICES": args.hip_visible_devices, "PYTHONIOENCODING": "utf-8",
           "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HOME": str(args.models_root.parent / "hf-home"),
           "TOKENIZERS_PARALLELISM": "false"}
    lock_log = lambda event: print(json.dumps({"lock": event, "at": now_iso()}), flush=True)  # noqa: E731

    summaries = []
    for index, (group, group_voices) in enumerate(by_group.items()):
        if index:
            # Releasing and immediately re-taking the lock would starve the
            # render benchmarks, which poll every 30 s.
            time.sleep(args.yield_seconds)
        summary = {"runId": run_id, "group": group, "voices": [voice["id"] for voice in group_voices],
                   "configHashes": {voice["id"]: hashes[voice["id"]] for voice in group_voices},
                   "python": str(args.python), "context": {key: value for key, value in context.items()
                                                           if key not in ("descriptions", "clone_reference")},
                   "cloneReference": None if clone_reference is None else {key: clone_reference[key] for key in ("wavSha256", "text", "durationSeconds")},
                   "processes": [], "status": "pending"}
        wait_started = time.monotonic()
        with measure_lock.MeasurementLock(args.lock_file, log=lock_log):
            summary["lockWaitSeconds"] = round(time.monotonic() - wait_started, 1)
            summary["startedAt"] = now_iso()
            consecutive = 0
            while True:
                jobs = common.plan_jobs(group_voices, corpus, args.voice_root, hashes, seeds,
                                 set(args.sentence) if args.sentence else None, args.retry_failed, not args.no_determinism)
                if not jobs:
                    summary["status"] = "completed"
                    break
                plan_path = run_dir / f"{group}-jobs-{len(summary['processes']) + 1}.json"
                common.write_json(plan_path, {"runId": run_id, "corpusSha256": corpus["sha256"], "context": context,
                                              "voices": group_voices, "jobs": jobs})
                print(json.dumps({"group": group, "pendingJobs": len(jobs), "at": now_iso()}), flush=True)
                state = run_worker(args.python, plan_path, env, run_dir / f"{group}.log", args.timeout, args.load_timeout)
                summary["processes"].append({key: value for key, value in state.items() if key not in ("inflightSince",)})
                print(json.dumps({"group": group, "outcome": state["outcome"], "done": state["done"],
                                  "peakRssMiB": state["peakRssMiB"], "at": now_iso()}), flush=True)
                if state["outcome"] == "finished":
                    continue  # re-plan: anything still pending is retried once more below
                if state["outcome"] in ("load-failed", "load-hang"):
                    summary["status"] = state["outcome"]
                    summary["error"] = state.get("error")
                    break
                if state["inflight"]:
                    job = next(job for job in jobs if job["key"] == state["inflight"])
                    common.append_jsonl(Path(job["manifest"]), {
                        "key": job["key"], "voice": job["voice"], "sentence": job["sentence"], "seed": job["seed"],
                        "repeatOf": job["repeatOf"], "configHash": job["configHash"], "corpusSha256": corpus["sha256"],
                        "runId": run_id, "status": state["outcome"],
                        "generationSeconds": args.timeout if state["outcome"] == "hang" else None,
                        "error": f"{state['outcome']} after {args.timeout:.0f}s" if state["outcome"] == "hang" else "worker exited mid-job"})
                consecutive = consecutive + 1 if state["done"] == 0 else 1
                if consecutive >= args.max_consecutive_failures:
                    summary["status"] = "aborted-after-repeated-failures"
                    break
            summary["finishedAt"] = now_iso()
        common.write_json(run_dir / f"{group}-summary.json", summary)
        common.append_jsonl(args.voice_root / "runs" / "runs.jsonl", summary)
        summaries.append({"group": group, "status": summary["status"], "processes": len(summary["processes"])})
    print(json.dumps({"runId": run_id, "groups": summaries}), flush=True)
    return 0 if all(item["status"] == "completed" for item in summaries) else 2


if __name__ == "__main__":
    sys.exit(main())
