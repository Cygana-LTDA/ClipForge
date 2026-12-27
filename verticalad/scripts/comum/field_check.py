"""What every part of the edit.json is asked before anything else (adlib.py, ad_grade.py, capstyle.py)."""
from __future__ import annotations


def is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)
