from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np


SCRIPTS = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from benchmark_qwen import run_voice
from generate_voice_corpus import serialize
from voice_benchmark import load_corpus


class VoiceBenchmarkTests(unittest.TestCase):
    def test_qwen_resume_reuses_verified_fragments_and_keeps_measurements(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fake_torch = SimpleNamespace(cuda=SimpleNamespace(synchronize=Mock()), manual_seed=Mock())
            fake_model = SimpleNamespace(generate_custom_voice=Mock(return_value=([np.zeros(240, dtype=np.float32)], 24_000)))
            passages = [{"id": "segment-0001", "text": "First."}, {"id": "segment-0002", "text": "Second."}]
            first = run_voice(fake_torch, fake_model, "Ryan", 0, passages, root, 320)
            self.assertEqual(fake_model.generate_custom_voice.call_count, 2)
            second = run_voice(fake_torch, fake_model, "Ryan", 0, passages, root, 320)
            self.assertEqual(fake_model.generate_custom_voice.call_count, 2)
            self.assertEqual(second["reusedSegments"], 2)
            self.assertEqual(second["wavSha256"], first["wavSha256"])
            self.assertEqual(second["segments"], first["segments"])
            self.assertEqual(second["totalGenerationSeconds"], first["totalGenerationSeconds"])

            (root / "fragments" / "ryan" / "segment-0001.wav").write_bytes(b"invalid")
            with self.assertRaisesRegex(RuntimeError, "Fragment hash mismatch"):
                run_voice(fake_torch, fake_model, "Ryan", 0, passages, root, 320)

    def test_validation_rejects_changed_text_even_when_the_stored_hash_is_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "voice-corpus.json"
            corpus, _ = serialize(4_800, 150)
            path.write_text(json.dumps(corpus), encoding="utf-8")
            digest, prefix = load_corpus(path, 12)
            self.assertEqual(digest, corpus["sha256"])
            self.assertEqual(len(prefix), 12)

            # Validate all text before slicing. A changed segment outside the
            # sampled prefix would otherwise leave the identity misleading.
            corpus["segments"][-1]["text"] = "Different text"
            path.write_text(json.dumps(corpus), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not match its SHA-256"):
                load_corpus(path, 12)

    def test_blind_review_is_reusable_and_preserves_scores(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "voice-corpus.json"
            corpus, _ = serialize(4_800, 150)
            path.write_text(json.dumps(corpus), encoding="utf-8")
            (root / "identity.json").write_text(json.dumps({"corpusSha256": corpus["sha256"]}), encoding="utf-8")
            voices = ["Voice Iris", "Voice Sky"]
            arguments = []
            for index, voice in enumerate(voices):
                folder = root / "fragments" / str(index)
                folder.mkdir(parents=True)
                with wave.open(str(folder / "segment-0001.wav"), "wb") as stream:
                    stream.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
                    stream.writeframes(bytes([index, 0]) * 8)
                arguments.extend(("--voice", f"{voice}={folder}"))
            output = root / "review"
            command = [sys.executable, str(SCRIPTS / "build_listening_review.py"), "--corpus", str(path),
                       "--output-dir", str(output), "--segment", "segment-0001", "--seed", "11", *arguments]
            subprocess.run(command, check=True, capture_output=True)
            page = (output / "index.html").read_text(encoding="utf-8")
            key = (output / "answer-key.json").read_text(encoding="utf-8")
            for voice in voices:
                self.assertNotIn(voice, page)
                self.assertIn(voice, key)
            self.assertEqual(len(list((output / "audio").glob("*.wav"))), 2)
            scorecard = output / "scorecard.csv"
            scorecard.write_text("existing scores", encoding="utf-8")
            subprocess.run(command, check=True, capture_output=True)
            self.assertEqual(scorecard.read_text(encoding="utf-8"), "existing scores")
