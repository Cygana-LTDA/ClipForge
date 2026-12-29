"""One picture per item, drawn by the item's own module and kept outside Git (docs/index.html#biblioteca).

Each drawer file says what an item's picture depends on (`stamp`) and asks the module's command to draw it. A picture is
stored under its stamp, so it is made again only when the item, or the code that draws it, changed; two checkouts share
the ones that are equal. The state is written after every batch: an interrupted run goes on from where it stopped.

Voices, tracks and sounds have no picture, and no drawer: nothing here invents one."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

VERSION = 1
SIDE, SMALL = 640, 150_000              # a picture is seen on a phone; a small file is kept as the module made it
UNUSED_DAYS = 14                        # a picture no checkout names is kept this long, then goes


@dataclass(frozen=True)
class Want:
    """The picture an item should have. `why` says that it cannot have one here, and `stamp` is then ignored."""
    stamp: str = ""
    why: str = ""


@dataclass
class Done:
    kept: int = 0
    drawn: list[str] = field(default_factory=list)
    without: dict[str, str] = field(default_factory=dict)       # has no picture, for a known reason
    failed: dict[str, str] = field(default_factory=dict)        # should have one: tried again in the next run
    left: int = 0                                               # not reached because of --limit


def state_path(root: Path) -> Path:
    from ..index import index_path
    index = index_path(root)
    return index.with_name(index.name.replace("index-", "previews-") if index.name.startswith("index-") else f"previews-{index.name}")


def store(root: Path) -> Path:
    return state_path(root).parent / "previews"


def read_state(root: Path) -> dict[str, dict]:
    """{card id: {"stamp", "file"} or {"why"}}; the file is relative to the store."""
    try:
        data = json.loads(state_path(root).read_text(encoding="utf-8"))
        return data["items"] if data["version"] == VERSION else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _write_state(root: Path, prefix: str, state: dict[str, dict]) -> None:
    """Writes the items of one module and keeps the others as they are on disk now: another run may be drawing them."""
    path = state_path(root)
    items = {i: e for source, mine in ((read_state(root), False), (state, True)) for i, e in source.items() if i.startswith(prefix) == mine}
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    part.write_text(json.dumps({"version": VERSION, "items": items}, ensure_ascii=False), encoding="utf-8")
    os.replace(part, path)


def known(root: Path) -> tuple[dict[str, Path], dict[str, str]]:
    """({card id: picture on disk}, {card id: why there is none})."""
    folder, items = store(root), read_state(root)
    pictures = {i: folder / e["file"] for i, e in items.items() if "file" in e and (folder / e["file"]).is_file()}
    return pictures, {i: e["why"] for i, e in items.items() if i not in pictures and e.get("why")}


def _keep(made: Path, target: Path) -> Path:
    """The picture in the store, made lighter when it is a big one."""
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(f"{target.name}.{os.getpid()}.part{made.suffix}")
    if made.stat().st_size > SMALL:
        part = part.with_suffix(".jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(made), "-vf",
                        f"scale='min({SIDE},iw)':'min({SIDE},ih)':force_original_aspect_ratio=decrease", "-frames:v", "1", "-update", "1",
                        "-q:v", "3", str(part)], check=True, capture_output=True, timeout=60)
    else:
        shutil.copyfile(made, part)
    final = target.with_name(target.name + part.suffix)
    os.replace(part, final)
    return final


def _stored(folder: Path, module: str, stamp: str) -> Path | None:
    return next(iter(sorted((folder / module).glob(f"{stamp}.*g"))), None)      # .jpg, .png and .svg, never a .part


def _clean(root: Path) -> None:
    """Pictures that no checkout of this machine names any more."""
    folder, used = store(root), set()
    for path in folder.parent.glob("previews-*.json"):
        try:
            used |= {e.get("file") for e in json.loads(path.read_text(encoding="utf-8"))["items"].values()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return                                          # one unreadable list, and nothing can be called unused
    old = time.time() - UNUSED_DAYS * 86400
    for path in folder.glob("*/*"):
        if path.is_file() and path.relative_to(folder).as_posix() not in used and path.stat().st_mtime < old:
            path.unlink(missing_ok=True)


def run(root: Path, drawers, *, ids: list[str] | None = None, limit: int = 0, redo: bool = False, dry: bool = False, ready_only: bool = False,
        log: Callable[[str], None] = lambda _: None) -> Done:
    """Brings the pictures up to date. `limit` counts the ones drawn now; `redo` draws even what is up to date,
    and `ready_only` draws nothing: it points at the pictures that another checkout already made."""
    folder, state, done = store(root), read_state(root), Done()
    for drawer in drawers:
        wants = drawer.wants(root)
        prefix = f"{drawer.MODULE}/"
        for gone in [i for i in state if i.startswith(prefix) and i not in wants]:
            del state[gone]
        todo = []
        for card, want in wants.items():
            if ids and card not in ids:
                continue
            if want.why:
                state[card] = {"why": want.why}
                done.without[card] = want.why
                continue
            ready = None if redo else _stored(folder, drawer.MODULE, want.stamp)
            if ready:
                state[card] = {"stamp": want.stamp, "file": ready.relative_to(folder).as_posix()}
                done.kept += 1
            else:
                todo.append(card)
        if dry:
            done.left += len(todo)
            continue
        _write_state(root, prefix, state)
        if ready_only:
            done.left += len(todo)
            continue
        if limit:
            room = max(0, limit - len(done.drawn) - len(done.failed))
            done.left += len(todo[room:])
            todo = todo[:room]
        for start in range(0, len(todo), drawer.BATCH):
            batch = todo[start:start + drawer.BATCH]
            work = folder / f".parcial-{os.getpid()}"
            shutil.rmtree(work, ignore_errors=True)
            work.mkdir(parents=True)
            missing = dict.fromkeys(batch, "o comando do módulo terminou sem dizer nada deste item")
            try:
                for card, made in drawer.draw(root, batch, work):
                    if card not in missing:
                        continue
                    if isinstance(made, Path):
                        kept = _keep(made, folder / drawer.MODULE / wants[card].stamp)
                        state[card] = {"stamp": wants[card].stamp, "file": kept.relative_to(folder).as_posix()}
                        done.drawn.append(card)
                        del missing[card]
                    else:
                        missing[card] = made
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                missing = {c: f"{type(error).__name__}: {error}"[-300:] for c in missing}
            finally:
                shutil.rmtree(work, ignore_errors=True)
            for card, why in missing.items():
                done.failed[card] = why
                # An older picture still says more than none; it stays until the new one is made.
                if "file" not in state.get(card, {}):
                    state[card] = {"why": why}
            _write_state(root, prefix, state)
            log(f"{drawer.MODULE}: {min(start + len(batch), len(todo))} de {len(todo)}")
    if not dry:
        _clean(root)
    return done


def lines(command: list[str], root: Path, seconds: float, **options) -> Iterator[dict]:
    """The JSON lines of a module's command, below normal priority: pictures never dispute the machine with the user."""
    low = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    done = subprocess.run(command, cwd=options.pop("cwd", root), stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=seconds, creationflags=low, env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    found = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    if done.returncode and not found:
        raise RuntimeError((done.stderr or done.stdout).strip()[-300:] or f"o comando saiu com {done.returncode}")
    yield from found


def outcome(line: dict) -> Path | str:
    return Path(line["file"]) if line.get("file") else str(line.get("why") or "sem motivo dito")


from . import animation, brands, pixelstudio, scene3d, verticalad  # noqa: E402  (they use the above)

ALL = (pixelstudio, verticalad, scene3d, animation, brands)
