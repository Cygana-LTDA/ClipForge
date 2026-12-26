"""Build, validate and hash the F0 voice corpus.

The corpus is the fixed input of every measurement. Its SHA-256 is stored in
each generation manifest, and a run refuses to mix clips produced from a
different corpus revision (resumability must never combine two inputs).

Run as a script to materialize `corpus.json` from `corpus_sentences.json`:

    python corpus.py --output <voice-root>/corpus.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Os normalizadores são os da narração de produção (só biblioteca padrão, servem também no venv do benchmark).
NARRATION = str(HERE.parents[3] / "worker" / "narration")
if NARRATION not in sys.path:
    sys.path.append(NARRATION)        # no fim: nada de lá fica na frente dos módulos do benchmark

import normalize_en
import normalize_ptbr

SCHEMA = "clipforge.animation-f0.voice-corpus"
LANGUAGES = ("pt-BR", "en")
# docs/index.html#animacao-voz fixes the per-language composition.
CATEGORY_COUNTS = {"narrative": 10, "emotion": 5, "numbers": 5, "long": 5, "hook": 5}
HOOK_WORDS = (3, 8)
LONG_MIN_WORDS = 30


def normalizer(language: str):
    return {"pt-BR": normalize_ptbr, "en": normalize_en}[language]


def content_hash(sentences: list[dict]) -> str:
    """Hash only the fields that change what is synthesized or scored."""
    canonical = [{key: item[key] for key in ("id", "lang", "category", "raw", "text", "reference")} for item in sentences]
    payload = json.dumps(canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build(source: dict) -> dict:
    sentences = []
    for item in source["sentences"]:
        module = normalizer(item["lang"])
        sentences.append({
            **item,
            "text": module.normalize(item["raw"], for_tts=True),
            "reference": module.normalize(item["raw"], for_tts=False),
        })
    corpus = {"schema": SCHEMA, "version": 1, "sentences": sentences}
    validate_sentences(sentences)
    corpus["sha256"] = content_hash(sentences)
    return corpus


def word_count(text: str) -> int:
    return len(re.findall(r"[\wÀ-ÿ'-]+", text))


def validate_sentences(sentences: list[dict], complete: bool = True) -> None:
    identifiers = set()
    for item in sentences:
        identifier = item.get("id")
        if not isinstance(identifier, str) or not re.fullmatch(r"(pt|en)-[nexlh]\d{2}", identifier):
            raise ValueError(f"Invalid sentence id: {identifier!r}")
        if identifier in identifiers:
            raise ValueError(f"Duplicate sentence id: {identifier}")
        identifiers.add(identifier)
        if item.get("lang") not in LANGUAGES or item.get("category") not in CATEGORY_COUNTS:
            raise ValueError(f"Invalid language or category in {identifier}")
        for field in ("raw", "text", "reference"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise ValueError(f"Empty {field} in {identifier}")
        # The TTS text must be fully normalized: a digit, currency sign or
        # percent sign would leave the reading to the model.
        if re.search(r"[0-9$%ºª]|R\$", item["text"]):
            raise ValueError(f"Unnormalized TTS text in {identifier}: {item['text']}")
        words = word_count(item["text"])
        if item["category"] == "hook" and not HOOK_WORDS[0] <= words <= HOOK_WORDS[1]:
            raise ValueError(f"Hook {identifier} must have 3-8 words, has {words}")
        if item["category"] == "long" and words < LONG_MIN_WORDS:
            raise ValueError(f"Long sentence {identifier} has only {words} words")
    # A `subset` corpus (clone_audition.py) is not a benchmark: it has no per-language composition to meet.
    for language in LANGUAGES if complete else ():
        counts = {category: 0 for category in CATEGORY_COUNTS}
        for item in sentences:
            if item["lang"] == language:
                counts[item["category"]] += 1
        if counts != CATEGORY_COUNTS:
            raise ValueError(f"{language} composition {counts} differs from {CATEGORY_COUNTS}")


def load(path: Path) -> dict:
    corpus = json.loads(path.read_text(encoding="utf-8"))
    if corpus.get("schema") != SCHEMA or corpus.get("version") != 1:
        raise ValueError("Unsupported voice corpus contract")
    validate_sentences(corpus["sentences"], complete=not corpus.get("subset"))
    if content_hash(corpus["sentences"]) != corpus.get("sha256"):
        raise ValueError("Voice corpus content does not match its SHA-256")
    return corpus


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=HERE / "corpus_sentences.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    corpus = build(json.loads(args.source.read_text(encoding="utf-8")))
    if args.output.exists():
        existing = json.loads(args.output.read_text(encoding="utf-8"))
        if existing.get("sha256") != corpus["sha256"]:
            raise SystemExit("A different corpus already exists at the output path; choose a new voice root.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(".tmp")
    temporary.write_text(json.dumps(corpus, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, args.output)
    print(json.dumps({"output": str(args.output), "sha256": corpus["sha256"], "sentences": len(corpus["sentences"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
