"""Local receipts for completed stages of a vertical-ad build."""
import hashlib
import json
import shutil
import stat
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import safe_write
from whisper_lock import _try_lock, _unlock


def file_stamp(path: Path) -> list | None:
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or not info.st_size:
        return None
    # Adding a hard link updates ctime on some filesystems without changing the artifact.
    return [str(path.resolve()), info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]


def tool_stamp(name: str) -> list | None:
    executable = shutil.which(name)
    return file_stamp(Path(executable)) if executable else None


def input_key(*values) -> str:
    data = json.dumps(values, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def code_digest(drawn: list) -> str:
    """Of what the code draws and no document asks for: filters and commands, made for an invented ad."""
    return hashlib.sha256(json.dumps(drawn, ensure_ascii=False).encode("utf-8")).hexdigest()


def other_code(now: str, always: str) -> list:
    """The piece of a key that says the code draws another way. Nothing while it is the way of always, so the keys already made stand."""
    return [] if now == always else [{"code": now}]


def content_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_content(root: Path) -> list:
    return [[p.relative_to(root).as_posix(), content_hash(p)] for p in sorted(root.rglob("*")) if p.is_file()]


class StageReceipt:
    def __init__(self, work: Path, stage: str, key: str, outputs: list[Path]):
        self.path = work / ".build-cache" / f"{stage}.json"
        self.key = key
        self.outputs = outputs

    def matches(self) -> bool:
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            current = self._snapshot()
        except (OSError, UnicodeError, ValueError):
            return False
        return current is not None and saved == current

    def invalidate(self) -> None:
        self.path.unlink(missing_ok=True)

    def save(self) -> None:
        snapshot = self._snapshot()
        if snapshot is None:
            raise RuntimeError(f"{self.path.stem}: cannot cache incomplete outputs")
        safe_write.write_json(self.path, snapshot)

    def _snapshot(self) -> dict | None:
        outputs = [file_stamp(path) for path in self.outputs]
        return {"key": self.key, "outputs": outputs} if all(x is not None for x in outputs) else None


@contextmanager
def workspace_lock(root: Path):
    # Two CLI builds can use different work folders at once. A single folder cannot describe
    # two edits at once: timing, frames and receipts must all belong to the same build.
    with (root / ".build.lock").open("a+b") as active:
        if not _try_lock(active):
            raise RuntimeError(f"{root}: build em andamento; use outro --work ou aguarde")
        try:
            yield
        finally:
            _unlock(active)
