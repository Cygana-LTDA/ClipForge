"""Standard-library helpers shared by the voice benchmark scripts.

Layout of a voice root (default `artifacts/animation-f0/voice` in the main
checkout, which is gitignored):

    corpus.json                    fixed corpus with SHA-256
    clone-reference/reference.json current clone reference (WAV + transcript)
    manifests/<voice>.jsonl        one line per generation attempt (append-only)
    raw/<voice>/<token>.wav        model output, PCM16 at the native rate
    clips/<voice>/<token>.wav      the same clip normalized to -16 LUFS
    loudness/<voice>.jsonl         normalization measurements
    asr/<voice>.jsonl              Whisper transcript and WER/CER per clip
    runs/                          supervisor run reports and job plans
    panel/, panel-key/             blind listening panel and its answer key

Manifests are append-only: the latest line for a key wins. A record counts
only when its `configHash` matches the current voice configuration, so a new
clone reference or changed parameters regenerate clips instead of mixing
them with old ones.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEEDS = (1, 2, 3)
# Determinism probe: one narrative, one numbers and one hook sentence are
# generated a second time with seed 1 at the end of the voice run.
DETERMINISM_CATEGORIES = ("narrative", "numbers", "hook")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except ValueError:
            # A torn last line from a killed process is ignored; every complete
            # line before it stays valid.
            continue
    return records


def append_jsonl(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def latest_by_key(records: list[dict], field: str = "key") -> dict[str, dict]:
    latest: dict[str, dict] = {}
    for record in records:
        latest[record[field]] = record
    return latest


def write_json(path: Path, content: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def load_catalog() -> dict:
    catalog = json.loads((HERE / "voices.json").read_text(encoding="utf-8"))
    if catalog.get("schema") != "clipforge.animation-f0.voice-catalog" or catalog.get("version") != 1:
        raise ValueError("Unsupported voice catalog")
    identifiers = [voice["id"] for voice in catalog["voices"]]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("Duplicate voice id in catalog")
    return catalog


def load_clone_reference(path: Path | None) -> dict | None:
    if path is None:
        return None
    reference = json.loads(path.read_text(encoding="utf-8"))
    wav = Path(reference["wav"])
    if sha256_file(wav) != reference["wavSha256"]:
        raise ValueError("Clone reference WAV does not match its recorded SHA-256")
    if not reference.get("text", "").strip():
        raise ValueError("Clone reference needs a transcript")
    return reference


def config_hash(voice: dict, catalog: dict, context: dict, clone_reference: dict | None) -> str:
    """Hash everything that changes the audio a voice produces."""
    material = {"voice": voice, "context": {key: context.get(key) for key in ("attention", "max_new_tokens", "voxcpm_dtype")}}
    description = voice["params"].get("description")
    if description:
        material["description"] = catalog["designDescriptions"][description]
    if voice["kind"] == "clone":
        if clone_reference is None:
            raise ValueError(f"{voice['id']} needs --clone-ref")
        material["cloneReference"] = {"wavSha256": clone_reference["wavSha256"], "text": clone_reference["text"]}
    payload = json.dumps(material, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def job_key(voice_id: str, sentence_id: str, seed: int, repeat: bool = False) -> str:
    return f"{voice_id}|{sentence_id}|s{seed}" + ("|repeat" if repeat else "")


def determinism_sentences(sentences: list[dict], language: str) -> list[str]:
    chosen = []
    for category in DETERMINISM_CATEGORIES:
        match = next(item for item in sentences if item["lang"] == language and item["category"] == category)
        chosen.append(match["id"])
    return chosen


def valid_records(voice_root: Path, voice_id: str, current_hash: str, corpus_sha: str) -> dict[str, dict]:
    """Latest manifest record per key that belongs to the current configuration."""
    records = [record for record in read_jsonl(voice_root / "manifests" / f"{voice_id}.jsonl")
               if record.get("configHash") == current_hash and record.get("corpusSha256") == corpus_sha]
    return latest_by_key(records)


def plan_jobs(voices: list[dict], corpus: dict, voice_root: Path, hashes: dict[str, str], seeds: tuple[int, ...],
              sentence_filter: set[str] | None, retry_failed: bool, determinism: bool) -> list[dict]:
    jobs = []
    for voice in voices:
        language_sentences = [item for item in corpus["sentences"] if item["lang"] == voice["lang"]
                              and (not sentence_filter or item["id"] in sentence_filter)]
        records = valid_records(voice_root, voice["id"], hashes[voice["id"]], corpus["sha256"])
        manifest = voice_root / "manifests" / f"{voice['id']}.jsonl"
        wanted = [(item, seed, False) for item in language_sentences for seed in seeds]
        if determinism:
            probe = set(determinism_sentences(corpus["sentences"], voice["lang"]))
            wanted += [(item, 1, True) for item in language_sentences if item["id"] in probe]
        for item, seed, repeat in wanted:
            key = job_key(voice["id"], item["id"], seed, repeat)
            record = records.get(key)
            if record:
                if record["status"] == "ok" and (voice_root / "raw" / voice["id"] / record["rawFile"]).exists():
                    continue
                if record["status"] in ("hang", "crash", "error") and not retry_failed:
                    continue
            jobs.append({
                "key": key, "voice": voice["id"], "sentence": item["id"], "seed": seed, "seedValue": seed,
                "repeatOf": job_key(voice["id"], item["id"], seed) if repeat else None,
                "text": item["text"], "configHash": hashes[voice["id"]], "manifest": str(manifest),
                # Random names keep listeners and file browsers blind to the source.
                "rawPath": str(voice_root / "raw" / voice["id"] / f"{secrets.token_hex(6)}.wav"),
            })
    # Repeats run last so state left by earlier generations is part of the probe.
    return sorted(jobs, key=lambda job: job["repeatOf"] is not None)
