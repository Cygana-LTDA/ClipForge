"""The shape checks every contract of the module repeats: closed fields, numbers, vectors, lists.

An unknown field is an error in all of them, with one text (unknown_fields). Who does something else with
it keeps that part: a base room lists the unknown fields in its own order, and a position rule stops at
the first one, because the place is worked out from the rule right after.

Only issues.py is imported here: scene3d.library reads this module, and the builder runs it in Blender.
"""
from __future__ import annotations

from .issues import Issues, pointer


def is_number(v) -> bool:
    """A JSON number. For Python `true` is an int; for a contract it never is."""
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def is_integer(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def is_vec3(v) -> bool:
    return isinstance(v, list) and len(v) == 3 and all(is_number(x) for x in v)


def unknown_fields(obj, allowed) -> list[tuple[str, str]]:
    """[(field, message)] of what a closed object must not have, in the order it was written."""
    return [(k, f"campo desconhecido {k!r}") for k in obj if k not in allowed]


def refuse_unknown(iss: Issues, obj, allowed, path: str) -> None:
    for k, message in unknown_fields(obj, allowed):
        iss.error("field.unknown", path + pointer(k), message)


def check_fields(iss: Issues, obj, allowed, required, path: str) -> bool:
    """The closed shape of one object. False only when it is not an object: with a field missing or left
    over the caller goes on, so one run names every problem."""
    if not isinstance(obj, dict):
        iss.error("type.invalid", path, "precisa ser objeto")
        return False
    refuse_unknown(iss, obj, allowed, path)
    for k in sorted(required):
        if k not in obj:
            iss.error("field.required", path + pointer(k), f"campo obrigatório {k!r}")
    return True


class Checker:
    """The issues of one validation and the checks of a field by its key. A check of an absent field says
    nothing (`fields` already did, when it is required) and a value that failed comes back as None."""

    def __init__(self):
        self.iss = Issues()

    def fields(self, obj, allowed, required, path) -> bool:
        return check_fields(self.iss, obj, allowed, required, path)

    def number(self, obj, key, path, lo, hi, integer=False) -> float | None:
        if key not in obj:
            return None
        v = obj[key]
        p = path + pointer(key)
        if not (is_integer(v) if integer else is_number(v)):
            self.iss.error("type.invalid", p, "precisa ser inteiro" if integer else "precisa ser número")
            return None
        if v < lo or v > hi:
            self.iss.error("value.out_of_range", p, f"fora da faixa [{lo}, {hi}]: {v}")
            return None
        return float(v) if not integer else v

    def vec3(self, obj, key, path) -> list[float] | None:
        if key not in obj:
            return None
        v = obj[key]
        if not is_vec3(v):
            self.iss.error("type.invalid", path + pointer(key), "precisa ser [x, y, z] em metros")
            return None
        return [float(x) for x in v]

    def enum(self, obj, key, path, allowed, code="value.invalid") -> str | None:
        if key not in obj:
            return None
        v = obj[key]
        if v not in allowed or not isinstance(v, str):
            self.iss.error(code, path + pointer(key), f"{v!r} não é um de: {', '.join(allowed)}")
            return None
        return v

    def items(self, obj, key, path, most: int, what: str) -> list:
        """An optional list of up to `most` things; [] when it is not one, so nothing in it is judged."""
        found = obj.get(key, [])
        if not isinstance(found, list) or len(found) > most:
            self.iss.error("type.invalid", path + pointer(key), f"lista de até {most} {what}")
            return []
        return found
