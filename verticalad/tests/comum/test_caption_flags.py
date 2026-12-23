"""On/off fields of `captions` in edit.json. The cases are shared with the Core
(backend/tests/ClipForge.Core.Tests/VerticalAdEditCaptionFlagsTests.cs), so the two readers cannot drift apart."""
import json
import re
from pathlib import Path

import pytest

import adlib

FLAGS = json.loads((Path(__file__).parents[1] / "fixtures" / "captions" / "edit-flags.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("field", FLAGS["fields"])
@pytest.mark.parametrize("case", FLAGS["cases"], ids=lambda c: c["name"])
def test_flag_is_strictly_true_or_false(field, case):
    doc = {"captions": {field: case["value"]} if "value" in case else {}}
    if case["valid"]:
        adlib.validate_optional_fields(doc)
    else:
        with pytest.raises(ValueError, match=re.escape(f"captions.{field} must be true or false")):
            adlib.validate_optional_fields(doc)
