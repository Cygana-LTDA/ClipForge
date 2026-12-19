from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "generate_voice_corpus.py"
SPEC = importlib.util.spec_from_file_location("generate_voice_corpus", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class VoiceCorpusTests(unittest.TestCase):
    def test_corpus_is_deterministic_and_long_enough(self) -> None:
        first, first_text = MODULE.serialize(4_800, 150)
        second, second_text = MODULE.serialize(4_800, 150)
        self.assertEqual(first["sha256"], second["sha256"])
        self.assertEqual(first_text, second_text)
        self.assertGreaterEqual(first["estimatedDurationSeconds"], 1_800)
        self.assertEqual({"news", "story", "numbers", "science", "business", "dialogue", "dates", "names"}, {item["category"] for item in first["segments"]})
        self.assertEqual({"neutral", "dramatic"}, {item["tone"] for item in first["segments"]})

    def test_conflicting_existing_artifact_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "corpus.txt"
            MODULE.write_stable(path, "first", False)
            MODULE.write_stable(path, "first", False)
            with self.assertRaises(RuntimeError):
                MODULE.write_stable(path, "second", False)


if __name__ == "__main__":
    unittest.main()
