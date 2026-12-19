from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "compare_transcript.py"
SPEC = importlib.util.spec_from_file_location("compare_transcript", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class TranscriptComparisonTests(unittest.TestCase):
    def test_edit_operations_are_classified(self) -> None:
        self.assertEqual({"distance": 1, "deletions": 1, "insertions": 0, "substitutions": 0}, MODULE.edit_counts(["one", "two"], ["one"]))
        self.assertEqual({"distance": 1, "deletions": 0, "insertions": 1, "substitutions": 0}, MODULE.edit_counts(["one"], ["one", "two"]))
        self.assertEqual({"distance": 1, "deletions": 0, "insertions": 0, "substitutions": 1}, MODULE.edit_counts(["one"], ["two"]))

    def test_normalization_preserves_contractions(self) -> None:
        self.assertEqual(["don't", "open", "door", "7"], MODULE.words("Don't open door #7."))


if __name__ == "__main__":
    unittest.main()
