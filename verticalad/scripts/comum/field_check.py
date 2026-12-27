"""What every part of the edit.json is asked before anything else (adlib.py, ad_grade.py, capstyle.py)."""
from __future__ import annotations


def is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def refuse_unknown(value: dict, known, where: str, after: str | None = None, said: str = ": unknown field(s)") -> None:
    """Unknown fields are errors: a typo would otherwise be ignored and the ad made without what was asked. The message is
    where + said + the fields + after; absent, `after` lists what is allowed, in the order of `known`."""
    unknown = sorted(set(value) - set(known))
    if unknown:
        raise ValueError(f"{where}{said} {', '.join(unknown)}" + (f"; allowed: {', '.join(known)}" if after is None else after))
