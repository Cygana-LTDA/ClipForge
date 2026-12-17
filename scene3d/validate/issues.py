"""Issues of the scene3d validators and the strict JSON reader they share.

An issue is the trio (severity, code, path) plus a human message, like the animation engine's
validators (animation/fixtures/README.md): fixtures compare the trios as a set, so the message
can be improved without touching them. `path` is a JSON Pointer into the validated document.

Invalid data is reported, never repaired: no clamping, no defaulting of a wrong value, no
dropping of an unknown field (AGENTS.md, "Validate external input before persistence").
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

ERROR = "error"
WARNING = "warning"


@dataclass(frozen=True)
class Issue:
    severity: str
    code: str
    path: str
    message: str

    def trio(self) -> tuple[str, str, str]:
        return (self.severity, self.code, self.path)

    def line(self) -> str:
        sev = "erro" if self.severity == ERROR else "aviso"
        return f"{sev} {self.code} em {self.path or '/'}: {self.message}"


@dataclass
class Issues:
    items: list[Issue] = field(default_factory=list)

    def error(self, code: str, path: str, message: str) -> None:
        self.items.append(Issue(ERROR, code, path, message))

    def warning(self, code: str, path: str, message: str) -> None:
        self.items.append(Issue(WARNING, code, path, message))

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.items if i.severity == ERROR]

    @property
    def ok(self) -> bool:
        return not self.errors


class ValidationFailed(Exception):
    """Raised by the helpers that need a valid input (render-input builder, lint, cache key)."""

    def __init__(self, what: str, issues: list[Issue]):
        self.issues = issues
        lines = "\n".join("  " + i.line() for i in issues if i.severity == ERROR)
        super().__init__(f"{what} inválido:\n{lines}")


def pointer(*parts) -> str:
    """JSON Pointer from path parts ('rooms', 0, 'take') -> '/rooms/0/take' (RFC 6901 escapes)."""
    out = ""
    for p in parts:
        out += "/" + str(p).replace("~", "~0").replace("/", "~1")
    return out


class StrictJsonError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def _no_duplicates(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise StrictJsonError("json.duplicate_key", f"chave repetida {k!r}")
        obj[k] = v
    return obj


def _no_constant(name):
    # NaN, Infinity and -Infinity are not JSON; Python's json accepts them by default.
    raise StrictJsonError("number.not_finite", f"{name} não é número JSON")


def _finite_float(text):
    v = float(text)
    if not math.isfinite(v):          # 1e400 parses as inf in Python
        raise StrictJsonError("number.not_finite", f"número fora do intervalo finito: {text}")
    return v


def loads_strict(text: str):
    """json.loads that refuses duplicate keys and non-finite numbers (raises StrictJsonError)."""
    try:
        return json.loads(text, object_pairs_hook=_no_duplicates, parse_constant=_no_constant,
                          parse_float=_finite_float)
    except StrictJsonError:
        raise
    except json.JSONDecodeError as e:
        raise StrictJsonError("json.invalid", f"JSON inválido: {e}") from None


def read_text(path: Path) -> str:
    """UTF-8 (a BOM is accepted: Windows editors write one)."""
    return path.read_bytes().decode("utf-8-sig")


def canonical_json(obj) -> bytes:
    """Bytes hashed by the cache keys and the take hash: sorted keys, no whitespace, UTF-8.
    Changing this function invalidates every cache entry; do it only with a builder version bump."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")
