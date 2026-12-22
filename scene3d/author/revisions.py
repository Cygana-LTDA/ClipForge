"""Revisions of the files the author commands write, and the difference between two of them.

«Comentário vira revisão» (docs/index.html#cenario-3d-escada): every change the agent makes to a scene
document or to the edit.json it attaches the scene to is a new revision. The current file is always
the newest revision; before it is replaced, the previous content is kept, unchanged, as
`<folder>/revisoes/<stem>.r<NNN>.json` (numbered in order, never overwritten). The difference is
shown with room ids instead of list positions, so «take 3, quadro 4» maps to what changed.

Writes are atomic (temporary file + os.replace): a reader never sees half a document.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path

from scene3d.validate.issues import loads_strict, read_text

from .ops import event_label, item_id

REVISION_DIR = "revisoes"
_REV = re.compile(r"\.r(\d{3,})\.json$")


def revision_dir(path: Path) -> Path:
    return Path(path).parent / REVISION_DIR


def revisions(path: Path) -> list[Path]:
    """Earlier revisions of `path`, oldest first."""
    folder = revision_dir(path)
    stem = Path(path).stem
    found = []
    for p in folder.glob(f"{stem}.r*.json"):
        m = _REV.search(p.name)
        if m and p.name == f"{stem}.r{m.group(1)}.json":
            found.append((int(m.group(1)), p))
    return [p for _, p in sorted(found)]


def dumps(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def write_revision(path: Path, data: dict) -> Path | None:
    """Writes `data` as the current `path`; the content it replaces (if any and different) is kept as
    the next numbered revision first. Returns that revision's path, or None when nothing was kept."""
    path = Path(path)
    text = dumps(data)
    kept = None
    if path.is_file():
        old = path.read_text(encoding="utf-8")
        if old == text:
            return None
        folder = revision_dir(path)
        folder.mkdir(parents=True, exist_ok=True)
        prior = revisions(path)
        n = (int(_REV.search(prior[-1].name).group(1)) + 1) if prior else 1
        kept = folder / f"{path.stem}.r{n:03d}.json"
        if kept.exists():                       # never overwrite history
            raise FileExistsError(f"a revisão {kept} já existe")
        tmp = kept.with_name(kept.name + f".{uuid.uuid4().hex[:8]}.tmp")
        shutil.copyfile(path, tmp)
        os.replace(tmp, kept)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{uuid.uuid4().hex[:8]}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return kept


# ---------------------------------------------------------------- where the rooms came from

def origin_path(path: Path) -> Path:
    return revision_dir(path) / f"{Path(path).stem}.origem.json"


def write_origin(path: Path, rooms: list[dict]) -> None:
    """Appends to `revisoes/<stem>.origem.json` which base rooms, by SHA-256, and which variants the
    document just written came from. It is a note beside the revisions and not a field of the scene: the
    document is closed, and once copied the room owes nothing to its base."""
    file = origin_path(path)
    entries = read_origin(path)
    entries.append({"at": datetime.now().astimezone().replace(microsecond=0).isoformat(),
                    "documentSha256": hashlib.sha256(dumps(loads_strict(read_text(Path(path)))).encode()).hexdigest(),
                    "rooms": rooms})
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_name(file.name + f".{uuid.uuid4().hex[:8]}.tmp")
    tmp.write_text(dumps(entries), encoding="utf-8")
    os.replace(tmp, file)


def read_origin(path: Path) -> list[dict]:
    """Oldest first; [] without the note (a document written by hand or before it existed)."""
    file = origin_path(path)
    return loads_strict(read_text(file)) if file.is_file() else []


def format_origin(room: dict) -> str:
    picked = [f"{k}={v}" for k, v in {**room["variants"], **room["places"]}.items()]
    return f"{room['room']}: sala-base {room['base']} ({room['sha256'][:12]})" + (f", {', '.join(picked)}" if picked else "")


# ---------------------------------------------------------------- difference

def _label(i: int, item: dict) -> str:
    """List items are named by their id (ops.item_id: a prop without `id` by its asset, cast by slot)
    and events by what they do, so removing one never shows the next ones as changed."""
    if "do" in item:
        return event_label(item)
    return item_id(item) or str(i)


def diff(a, b, path: str = "") -> list[tuple[str, str, object, object]]:
    """[(op, path, old, new)], op in "~" (changed), "+" (added), "-" (removed)."""
    out: list = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in list(a) + [k for k in b if k not in a]:
            p = f"{path}/{k}"
            if k not in b:
                out.append(("-", p, a[k], None))
            elif k not in a:
                out.append(("+", p, None, b[k]))
            else:
                out += diff(a[k], b[k], p)
        return out
    if isinstance(a, list) and isinstance(b, list) and a and b and all(isinstance(x, dict) for x in a + b):
        la = {_label(i, x): x for i, x in enumerate(a)}
        lb = {_label(i, x): x for i, x in enumerate(b)}
        if len(la) == len(a) and len(lb) == len(b):
            for k in list(la) + [k for k in lb if k not in la]:
                p = f"{path}/{k}"
                if k not in lb:
                    out.append(("-", p, la[k], None))
                elif k not in la:
                    out.append(("+", p, None, lb[k]))
                else:
                    out += diff(la[k], lb[k], p)
            if [*la] != [x for x in lb if x in la] and set(la) == set(lb):
                out.append(("~", path + " (ordem)", list(la), list(lb)))
            return out
    if a != b:
        out.append(("~", path, a, b))
    return out


def format_diff(changes: list) -> list[str]:
    def short(v) -> str:
        t = json.dumps(v, ensure_ascii=False)
        return t if len(t) <= 160 else t[:157] + "..."
    lines = []
    for op, p, old, new in changes:
        if op == "~":
            lines.append(f"~ {p}: {short(old)} -> {short(new)}")
        elif op == "+":
            lines.append(f"+ {p}: {short(new)}")
        else:
            lines.append(f"- {p}: {short(old)}")
    return lines or ["(sem diferença)"]
