"""Aggregate manifests, loudness, ASR and run summaries into voice metrics.

Writes `results/voice-metrics.json` and a Markdown table per language. Only
records of each voice's latest configuration count (the configHash of the
newest run summary that included the voice), so clips made from an old clone
reference never mix into the numbers. Human scores are not computed here:
`aggregate_scores.py` adds them after the listening panel.

Objective part of the section 9 criterion: WER <= 3 % and RTF <= 1 on the GPU
(warm, aggregate generation time over generated audio).
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

import bench_common as common
import corpus as corpus_module
import textmetrics

WER_LIMIT = 0.03
RTF_LIMIT = 1.0


def latest_summaries(voice_root: Path) -> dict[str, dict]:
    latest: dict[str, dict] = {}
    for summary in common.read_jsonl(voice_root / "runs" / "runs.jsonl"):
        for voice in summary["voices"]:
            latest[voice] = summary
    return latest


def group_summaries(voice_root: Path, voice: str, config: str) -> list[dict]:
    return [summary for summary in common.read_jsonl(voice_root / "runs" / "runs.jsonl")
            if summary.get("configHashes", {}).get(voice) == config]


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(fraction * (len(ordered) - 1))))]


def cpu_context(voice_root: Path, windows: list[tuple[str, str]]) -> dict | None:
    """Machine CPU load during the voice's runs, from cpu_load_sampler.py.

    RTF is wall-clock based, so concurrent work by other agents (builds,
    renders) can inflate it. This records how busy the machine was and which
    other processes were busiest; python.exe is excluded because the TTS
    worker itself is a Python process.
    """
    samples = [sample for sample in common.read_jsonl(voice_root / "runs" / "cpu-load.jsonl")
               if any(start <= sample["at"] <= end for start, end in windows)]
    if not samples:
        return None
    others: dict[str, float] = {}
    for sample in samples:
        for process in sample["top"]:
            if process["name"].lower() not in ("python.exe", "system idle process"):
                others[process["name"]] = others.get(process["name"], 0.0) + process["cpuPercent"]
    loads = [sample["cpuPercent"] for sample in samples]
    return {"samples": len(samples), "meanCpuPercent": round(statistics.mean(loads), 1),
            "p90CpuPercent": round(percentile(loads, 0.9), 1),
            "busiestOtherProcesses": [name for name, _ in sorted(others.items(), key=lambda item: -item[1])[:3]]}


def voice_metrics(voice_root: Path, voice: dict, corpus: dict, summary: dict) -> dict:
    config = summary["configHashes"][voice["id"]]
    records = common.valid_records(voice_root, voice["id"], config, corpus["sha256"])
    originals = [record for record in records.values() if not record.get("repeatOf")]
    repeats = [record for record in records.values() if record.get("repeatOf")]
    ok = [record for record in originals if record["status"] == "ok"]
    attempts = originals + repeats
    failures = {status: sum(1 for record in attempts if record["status"] == status) for status in ("hang", "crash", "error")}
    cold = [record["rtf"] for record in attempts if record.get("status") == "ok" and record.get("coldAfterLoad")]
    warm_records = [record for record in attempts if record.get("status") == "ok" and not record.get("coldAfterLoad")]
    warm_audio = sum(record["audioSeconds"] for record in warm_records)
    warm_generation = sum(record["generationSeconds"] for record in warm_records)
    summaries = group_summaries(voice_root, voice["id"], config)
    processes = [process for item in summaries for process in item["processes"]]
    windows = [(item["startedAt"], item["finishedAt"]) for item in summaries if item.get("startedAt") and item.get("finishedAt")]
    loads = [process["ready"]["loadSeconds"] for process in processes if process.get("ready")]

    determinism = []
    for repeat in repeats:
        original = records.get(repeat["repeatOf"])
        if repeat["status"] == "ok" and original and original["status"] == "ok":
            determinism.append(repeat["pcmSha256"] == original["pcmSha256"])

    loudness = common.latest_by_key(common.read_jsonl(voice_root / "loudness" / f"{voice['id']}.jsonl"), "rawFile")
    asr = common.latest_by_key(common.read_jsonl(voice_root / "asr" / f"{voice['id']}.jsonl"), "rawFile")
    # Re-score from the stored transcripts so scoring-normalizer fixes apply
    # without re-running Whisper (the transcript is the measured evidence).
    references = {item["id"]: item["reference"] for item in corpus["sentences"]}
    scored = [{**asr[record["rawFile"]], **textmetrics.score(references[record["sentence"]], asr[record["rawFile"]]["transcript"], voice["lang"])}
              for record in ok if record["rawFile"] in asr]
    by_category: dict[str, list[dict]] = {}
    categories = {item["id"]: item["category"] for item in corpus["sentences"]}
    for item in scored:
        by_category.setdefault(categories[item["key"].split("|")[1]], []).append(item)
    rates = textmetrics.corpus_rates(scored) if scored else None
    vram = [record.get("peakVramReservedMiB") for record in attempts if record.get("peakVramReservedMiB") is not None]
    device_used = [record.get("deviceUsedMiB") for record in attempts if record.get("deviceUsedMiB") is not None]
    aggregate_rtf = warm_generation / warm_audio if warm_audio else None
    expected = sum(1 for item in corpus["sentences"] if item["lang"] == voice["lang"]) * len(common.SEEDS)
    return {
        "voice": voice["id"], "system": voice["system"], "lang": voice["lang"], "kind": voice["kind"], "configHash": config,
        "runStatus": summary["status"], "clipsOk": len(ok), "clipsExpected": expected, "attempts": len(attempts), **failures,
        "hangRate": round(failures["hang"] / len(attempts), 4) if attempts else None,
        "loadSecondsFirst": loads[0] if loads else None, "loadSecondsMin": min(loads) if loads else None,
        "rtfColdMedian": round(statistics.median(cold), 3) if cold else None, "rtfColdMax": round(max(cold), 3) if cold else None,
        "rtfWarmMedian": round(statistics.median(record["rtf"] for record in warm_records), 3) if warm_records else None,
        "rtfWarmP90": round(percentile([record["rtf"] for record in warm_records], 0.9), 3) if warm_records else None,
        "rtfWarmAggregate": round(aggregate_rtf, 3) if aggregate_rtf else None,
        "audioSecondsOk": round(sum(record["audioSeconds"] for record in ok), 1),
        "peakVramReservedMiB": max(vram) if vram else None, "peakDeviceUsedMiB": max(device_used) if device_used else None,
        "peakRssMiB": max((process["peakRssMiB"] for process in processes), default=None),
        "determinism": {"checked": len(determinism), "identical": sum(determinism)},
        "cpuLoad": cpu_context(voice_root, windows),
        "loudness": {"normalized": sum(1 for entry in loudness.values() if entry.get("clipSha256")),
                     "peakLimited": sum(1 for entry in loudness.values() if entry.get("peakLimited")),
                     "errors": sum(1 for entry in loudness.values() if entry.get("error"))},
        "asr": None if rates is None else {
            "clips": rates["clips"], "wer": round(rates["wer"], 4), "cer": round(rates["cer"], 4),
            "clipsWithZeroWer": sum(1 for item in scored if item["wordErrors"] == 0),
            "werByCategory": {category: round(textmetrics.corpus_rates(items)["wer"], 4) for category, items in sorted(by_category.items())},
        },
        "objective": {
            "werOk": None if rates is None else rates["wer"] <= WER_LIMIT,
            "rtfOk": None if aggregate_rtf is None else aggregate_rtf <= RTF_LIMIT,
        },
    }


def fmt(value, digits: int = 2, percent: bool = False) -> str:
    if value is None:
        return "—"
    if percent:
        return f"{value * 100:.{digits}f}%"
    return f"{value:.{digits}f}" if isinstance(value, float) else str(value)


def markdown(rows: list[dict]) -> str:
    lines = []
    for language in ("pt-BR", "en"):
        lines += [f"### {language}", "",
                  "| Voz | Sistema | Tipo | Clipes ok | Hang/crash/erro | WER | CER | RTF frio (med.) | RTF quente (agreg.) | Pico VRAM reservada (MiB) | Pico RAM (MiB) | Determinismo | Carga (s) | CPU da máquina (média %) |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for row in (row for row in rows if row["lang"] == language):
            asr = row["asr"] or {}
            det = row["determinism"]
            lines.append(
                f"| {row['voice']} | {row['system']} | {row['kind']} | {row['clipsOk']}/{row['clipsExpected']} | "
                f"{row['hang']}/{row['crash']}/{row['error']} | {fmt(asr.get('wer'), 2, True)} | {fmt(asr.get('cer'), 2, True)} | "
                f"{fmt(row['rtfColdMedian'])} | {fmt(row['rtfWarmAggregate'])} | {fmt(row['peakVramReservedMiB'], 0)} | "
                f"{fmt(row['peakRssMiB'], 0)} | {det['identical']}/{det['checked']} | {fmt(row['loadSecondsFirst'], 1)} | "
                f"{fmt((row['cpuLoad'] or {}).get('meanCpuPercent'), 0)} |")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice-root", type=Path, required=True)
    args = parser.parse_args()
    corpus = corpus_module.load(args.voice_root / "corpus.json")
    catalog = common.load_catalog()
    summaries = latest_summaries(args.voice_root)
    rows = [voice_metrics(args.voice_root, voice, corpus, summaries[voice["id"]])
            for voice in catalog["voices"] if voice["id"] in summaries]
    not_run = [voice["id"] for voice in catalog["voices"] if voice["id"] not in summaries]
    report = {"corpusSha256": corpus["sha256"], "criteria": {"werMax": WER_LIMIT, "rtfMax": RTF_LIMIT, "humanMinDeltaVsKokoro": 0.5},
              "voices": rows, "notRun": not_run}
    common.write_json(args.voice_root / "results" / "voice-metrics.json", report)
    table = markdown(rows)
    (args.voice_root / "results" / "voice-metrics.md").write_text(table + "\n", encoding="utf-8")
    print(table)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
