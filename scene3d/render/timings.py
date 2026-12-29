"""Render times measured on this machine (docs/index.html#cenario-3d-render, «Tempos»).

F0 timed one room. A heavier room takes longer, so every Blender session leaves its measured times in
`<cache>/timings.json`, one row per room, and the next forecast uses the median of the rows of the same
(profile settings, triangle band, texture band). A combination never rendered here falls back to F0's
table (registry.REGIME_SECONDS_PER_FRAME, SESSION_OPEN_SECONDS).

A forecast only orders the queue, groups takes into sessions and sets the process timeout. It never
changes a pixel nor a cache key, so losing or corrupting this file costs nothing but precision: it is
read as empty. The timeout never goes below F0's (pipeline.timeout_for): a few fast rows must not kill
a slow render.
"""
from __future__ import annotations

import hashlib
import json
import os
import statistics
import uuid
from pathlib import Path

from scene3d.validate import registry as R
from scene3d.validate.issues import canonical_json
from scene3d.validate.resolve import profile_for_key

SCHEMA = "clipforge.scene3d-timings/1"
FILE = "timings.json"
KEEP = 20                       # rows per key: enough for a median, and an old driver's times fade out
# Upper edges of the bands; the last ones are registry.ROOM_BUDGET's warning, where a room gets slow.
TRIANGLE_BANDS = (250_000, 1_000_000, R.ROOM_BUDGET["triangles"]["warning"])
TEXTURE_BANDS = (8, 24, R.ROOM_BUDGET["texture2k"]["warning"])


def _band(value: float, edges: tuple) -> int:
    return sum(value > e for e in edges)


def key(profile: dict, budget: dict) -> str:
    """The profile's settings are in the key by hash: other samples or another size are other times."""
    settings = hashlib.sha256(canonical_json({**profile_for_key(profile), "blender": R.BLENDER_VERSION})).hexdigest()
    return (f"{profile['id']}-{settings[:12]}/tri{_band(budget['triangles'], TRIANGLE_BANDS)}"
            f"/tex{_band(budget['texture2k'], TEXTURE_BANDS)}")


def _load(cache: Path) -> dict:
    try:
        data = json.loads((cache / FILE).read_text(encoding="utf-8"))
        if data.get("schema") != SCHEMA:
            return {}
        return {k: rows for k, rows in data["rows"].items()
                if all(isinstance(r["frame"], (int, float)) and isinstance(r["open"], (int, float)) for r in rows) and rows}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


class Timings:
    """Forecasts of one run. `cache` None (--no-cache) neither reads nor writes: only F0's table."""

    def __init__(self, cache: Path | None, profile: dict, budgets: dict):
        self.cache, self.profile, self.budgets = cache, profile, budgets
        self.engine = profile["engine"]
        self.rows = _load(cache) if cache is not None else {}

    def _measured(self, room: str) -> list[dict]:
        return self.rows.get(key(self.profile, self.budgets[room]), []) if room in self.budgets else []

    def frame_seconds(self, room: str) -> float:
        rows = self._measured(room)
        return statistics.median(r["frame"] for r in rows) if rows else R.REGIME_SECONDS_PER_FRAME[self.engine]

    def session_seconds(self, frames: dict[str, int]) -> float:
        """{room: frames} of one session -> forecast in seconds. A measured fixed cost is per room (its
        share of the session that rendered it); F0's is per session, so it enters once."""
        opened = [statistics.median(r["open"] for r in rows) for rows in map(self._measured, frames) if rows]
        return ((sum(opened) if opened else R.SESSION_OPEN_SECONDS[self.engine])
                + sum(n * self.frame_seconds(room) for room, n in frames.items()))

    def source(self, rooms) -> str:
        n = sum(bool(self._measured(r)) for r in rooms)
        return "medida nesta máquina" if n == len(rooms) else "tabela de medição" if n == 0 else "medida e tabela de medição"

    def record(self, frames: list[dict], session_seconds: float) -> None:
        """One finished session: `frames` [{"room", "seconds", "blackout"}] and its whole duration,
        with the encode. The median ignores the first frame's shader compilation, which lands in
        `open` with everything else that is not a regular frame. A blackout frame is not rendered."""
        by_room: dict[str, list[float]] = {}
        for f in frames:
            if f["room"] in self.budgets and not f.get("blackout") and isinstance(f.get("seconds"), (int, float)):
                by_room.setdefault(f["room"], []).append(float(f["seconds"]))
        if self.cache is None or not by_room:
            return
        medians = {room: statistics.median(s) for room, s in by_room.items()}
        regular = sum(medians[room] * len(s) for room, s in by_room.items())
        opened = max(0.0, session_seconds - regular) / len(by_room)     # Blender builds one room at a time
        # read again: another render may have written since this run started. Two writers in the same
        # instant lose one row at worst, never half a file.
        self.rows = _load(self.cache)
        for room, m in medians.items():
            rows = self.rows.setdefault(key(self.profile, self.budgets[room]), [])
            rows.append({"frame": round(m, 4), "open": round(opened, 3), "frames": len(by_room[room])})
            del rows[:-KEEP]
        tmp = self.cache / f"{FILE}.{uuid.uuid4().hex[:8]}.tmp"
        try:
            self.cache.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps({"schema": SCHEMA, "rows": self.rows}, indent=1) + "\n", encoding="utf-8")
            os.replace(tmp, self.cache / FILE)
        except OSError:
            tmp.unlink(missing_ok=True)      # a forecast is never worth failing a finished render
