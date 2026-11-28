"""Shared input validation and measurement for the isolated voice benchmarks."""

from __future__ import annotations

import hashlib
import json
import math
import re
import threading
from pathlib import Path

import numpy as np
import psutil


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_corpus(path: Path, max_segments: int | None) -> tuple[str, list[dict]]:
    corpus = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(corpus, dict) or corpus.get("schema") != "clipforge.milestone-zero.voice-corpus" or corpus.get("version") != 1:
        raise ValueError("Unsupported corpus contract")

    segments = corpus.get("segments")
    if not isinstance(segments, list) or not segments:
        raise ValueError("Corpus must contain segments")
    identifiers = set()
    for segment in segments:
        if not isinstance(segment, dict):
            raise ValueError("Invalid corpus segment")
        identifier = segment.get("id")
        if not isinstance(identifier, str) or not re.fullmatch(r"segment-[0-9]+", identifier):
            raise ValueError("Invalid corpus segment identifier")
        if identifier in identifiers:
            raise ValueError("Duplicate corpus segment identifier")
        identifiers.add(identifier)
        if not isinstance(segment.get("text"), str) or not segment["text"].strip():
            raise ValueError("Corpus segment text must be nonempty")

    content = "\n\n".join(segment["text"] for segment in segments) + "\n"
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    if corpus.get("sha256") != digest:
        raise ValueError("Corpus text does not match its SHA-256")
    if max_segments is not None and max_segments < 1:
        raise ValueError("At least one segment is required")
    return digest, segments[:max_segments]


class RssSampler:
    def __init__(self) -> None:
        self._process = psutil.Process()
        self._stop = threading.Event()
        self.peak = 0
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self._stop.wait(0.05):
            self.peak = max(self.peak, self._process.memory_info().rss)

    def __enter__(self) -> RssSampler:
        self.peak = self._process.memory_info().rss
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._stop.set()
        self._thread.join()
        self.peak = max(self.peak, self._process.memory_info().rss)


def dbfs(samples: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(np.square(samples.astype(np.float64)))))
    return -120.0 if rms <= 0 else 20 * math.log10(rms)
