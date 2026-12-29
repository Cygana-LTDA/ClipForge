"""Machine-local, content-addressed cache shared by every work folder of the vertical-ad Skill.

Why: the per-folder cache (<work>/cache) is keyed by the raw file's path and inode, so a sibling
edit of the same raws (Cygana Parte 1 and Curto, 07/12) re-transcribed everything (768 s per edit
plus the Whisper queue) and the user copied 259 MB of cache by hand (Cygana v002, 08/12). Here the
key is the source CONTENT, so any work folder, a copied or renamed raw and a hook all hit.

Layout under root() (default `~/.cache/clipforge/vertical-ad/`, outside the checkout, so
every git worktree of the machine shares it; `CLIPFORGE_VA_CACHE_DIR` or build.py `--cache-dir`
override it). Until 12/2026 the default was `artifacts/vertical-ad/_cache/` of each checkout: those
folders are still READ (legacy_roots, entry), never written:

  index/<sha256 of the file stat>.json   memoized content id of a source (see source_id)
  words/<cid16>/<key>.json               Whisper words of one take interval, with its metadata
  pcm/<cid16>/<key>.wav                  mono PCM of one take interval (16 kHz words, 48 kHz audio)
  plates/<cid16>/<key>.mp4               encoded take plate (key = exact FFmpeg arguments)
  mattes/<cid16>/<key>.{fgr.mp4,pha.mp4,json}  cut-out of a take interval (matte.py)
  shadows/<cid16>/<key>.mkv              contact shadow of a cut-out person over a 3D room (layer_plan.LayerPlan)
  review/<k2>/<key>.json                 review.py recognition of one verified take clip

<cid16> is the first 16 hex digits of the source content id: it only groups the entries of one
raw (miss reasons list that folder); the full id is always part of <key>. <k2> = first 2 hex
digits of the key (review clips have no source file to group by).

What must stay true:
- An entry is immutable once published. Writers build a temp file next to it and publish it with
  publish(), which never replaces an existing entry: two builds of different videos that need the
  same take at once both produce the same bytes, the first one wins, and a reader (or a hard link
  in a work folder) never sees a half-written or swapped file. On Windows replacing a file another
  process holds open fails, which is one more reason to never overwrite.
- Entries are hard-linked into work folders (take_*.wav, a_*.wav, v_*.mp4). Code must never write
  into those paths in place (FFmpeg -y truncates the shared inode); unlink first.
- The folder can be deleted at any time: everything is rebuilt on the next miss.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import time
from contextlib import contextmanager
from pathlib import Path

from media import checkout, safe_write

REPO = Path(__file__).resolve().parents[1]
DEFAULT_DIR = Path.home() / ".cache" / "clipforge" / "vertical-ad"
LEGACY_SUBDIR = Path("artifacts") / "vertical-ad" / "_cache"      # inside a checkout, before 12/2026
ENV = "CLIPFORGE_VA_CACHE_DIR"
HASH_CHUNK = 8 << 20
HASH_LOG_BYTES = 256 << 20          # say so when identifying a source takes more than a blink

_override: Path | None = None
_ids: dict[tuple, str] = {}         # in-process memo: stat tuple -> content id
_legacy: list[Path] | None = None   # legacy_roots() of the default root, looked up once per process
_read_only = False                  # build.py --plan: look entries up, never write the index


def set_root(path: str | os.PathLike | None) -> None:
    """build.py --cache-dir. None restores the environment/default lookup."""
    global _override
    _override = Path(path).resolve() if path else None


def root() -> Path:
    if _override is not None:
        return _override
    env = os.environ.get(ENV)
    return Path(env).resolve() if env else DEFAULT_DIR


def legacy_checkouts() -> list[Path]:
    """This checkout and, in a git worktree, the main one: where the old default folders may be."""
    main = checkout.main_checkout(REPO)
    return [REPO, *([main] if main is not None and main != REPO else [])]


def legacy_roots() -> list[Path]:
    """Old default cache folders that exist, read-only. Empty with an explicit root (--cache-dir or
    the environment): whoever picks a folder gets exactly that folder (an empty one is a build
    without cache, and the tests must not see the machine's entries)."""
    global _legacy
    if _override is not None or os.environ.get(ENV):
        return []
    if _legacy is None:
        _legacy = [d for c in legacy_checkouts() if (d := c / LEGACY_SUBDIR).is_dir()]
    return _legacy


def lookup(rel: str | os.PathLike) -> Path:
    """Path of the entry `rel` (relative to root()): the one under root(), unless only an old default
    folder has it. Callers read it with has_file() and publish to it only when it is missing, and a
    missing entry always resolves under root(), so nothing is ever created in an old folder."""
    path = root() / rel
    if not has_file(path):
        for old in legacy_roots():
            if has_file(old / rel):
                return old / rel
    return path


# ------------------------------------------------------------------ source content identity

if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    class _FileBasicInfo(ctypes.Structure):
        _fields_ = [("CreationTime", ctypes.c_int64), ("LastAccessTime", ctypes.c_int64),
                    ("LastWriteTime", ctypes.c_int64), ("ChangeTime", ctypes.c_int64),
                    ("FileAttributes", wintypes.DWORD)]

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.CreateFileW.restype = wintypes.HANDLE
    _k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                 wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    _k32.GetFileInformationByHandleEx.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    _INVALID_HANDLE = wintypes.HANDLE(-1).value

    def _change_time(path: Path) -> int | None:
        """NTFS ChangeTime: moves on every data or metadata change, including a SetFileTime that
        restores the mtime. os.stat does not expose it on Windows (st_ctime is the creation time)."""
        # FILE_READ_ATTRIBUTES, share read/write/delete, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS
        handle = _k32.CreateFileW(str(path), 0x80, 7, None, 3, 0x02000000, None)
        if handle in (None, _INVALID_HANDLE):
            return None
        try:
            info = _FileBasicInfo()
            if not _k32.GetFileInformationByHandleEx(handle, 0, ctypes.byref(info), ctypes.sizeof(info)):
                return None
            return info.ChangeTime
        finally:
            _k32.CloseHandle(handle)
else:
    def _change_time(path: Path) -> int | None:
        return path.stat().st_ctime_ns


def _stat_identity(path: Path) -> tuple:
    info = path.stat()
    if not stat.S_ISREG(info.st_mode):
        raise FileNotFoundError(f"{path}: not a regular file")
    # The change time (POSIX ctime, NTFS ChangeTime) also moves when a file is rewritten in place
    # with its size kept and its mtime restored, which path + inode + size + mtime cannot see. It
    # can move without a content change too (a new hard link): that only costs one more hash.
    return (str(path.resolve()), info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, _change_time(path))


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    buf = bytearray(HASH_CHUNK)
    view = memoryview(buf)
    with open(path, "rb", buffering=0) as f:
        while n := f.readinto(buf):
            h.update(view[:n])
    return h.hexdigest()


def source_id(path: str | os.PathLike) -> str:
    """Content id of a source file: "sha256:<hex>" of its full bytes.

    Never a false hit: the id is the full SHA-256, not a sample of the file. Cheap for multi-GB
    raws: it is computed once per file version and memoized in index/, keyed by the resolved path,
    device, inode, size, mtime and change time (the per-folder cache trusted all but the last). A
    file replaced or rewritten, even with its mtime restored, is hashed again; a copy or a
    rename is hashed once and then hits every entry of the original. If the file changes while it
    is being read, the hash is retried and never memoized for a stat it does not belong to."""
    path = Path(path)
    for _ in range(3):
        before = _stat_identity(path)
        if before in _ids:
            return _ids[before]
        index = lookup(Path("index") / (hashlib.sha256(json.dumps(before).encode("utf-8")).hexdigest() + ".json"))
        try:
            doc = json.loads(index.read_text(encoding="utf-8"))
            if doc.get("stat") == list(before) and isinstance(doc.get("sha256"), str):
                cid = "sha256:" + doc["sha256"]
                _ids[before] = cid
                return cid
        except (OSError, UnicodeError, ValueError, AttributeError):
            pass
        started = time.perf_counter()
        digest = _sha256(path)
        if _stat_identity(path) != before:
            continue
        if before[3] >= HASH_LOG_BYTES:
            print(f"fonte {path.name}: conteúdo identificado ({before[3] / 1e9:.1f} GB em "
                  f"{time.perf_counter() - started:.1f} s, uma vez por arquivo)", flush=True)
        if not _read_only:
            try:
                write_entry_json(index, {"stat": list(before), "sha256": digest})
            except OSError:
                pass    # the memo is an optimisation; an unwritable index only costs a re-hash later
        cid = "sha256:" + digest
        _ids[before] = cid
        return cid
    raise RuntimeError(f"{path}: o arquivo mudou durante a leitura; espere a cópia terminar")


@contextmanager
def read_only():
    """Source ids without writing their index memo (build.py --plan writes nothing in the cache)."""
    global _read_only
    before, _read_only = _read_only, True
    try:
        yield
    finally:
        _read_only = before


# ------------------------------------------------------------------ entries

def entry(kind: str, cid: str, key: str, suffix: str) -> Path:
    return lookup(Path(kind) / cid.split(":", 1)[-1][:16] / f"{key}{suffix}")


def source_folders(kind: str, cid: str) -> list[Path]:
    """Folders that may hold the `kind` entries of one source content (root first, then the old ones)."""
    return [r / kind / cid.split(":", 1)[-1][:16] for r in (root(), *legacy_roots())]


def temp_for(dest: Path) -> Path:
    """Unique temp path next to `dest` (same volume, so publishing is atomic), keeping the
    extension FFmpeg uses to pick the muxer."""
    return safe_write.new_temp(dest.parent, f".{dest.stem}.", f".partial{dest.suffix}")


def publish(tmp: Path, dest: Path) -> Path:
    """Make the complete file `tmp` visible as `dest` without ever replacing an existing entry.

    os.link is atomic and fails when `dest` exists, so of two concurrent writers of the same key
    the first one wins and the second discards its identical copy. Filesystems without hard links
    fall back to os.replace, which is atomic too; a replace refused because a reader holds the
    entry open (Windows) is fine as long as the entry is there."""
    try:
        try:
            os.link(tmp, dest)
        except FileExistsError:
            pass
        except OSError:
            try:
                os.replace(tmp, dest)
            except OSError:
                if not dest.exists():
                    raise
    finally:
        tmp.unlink(missing_ok=True)
    return dest


def write_entry_json(dest: Path, data) -> Path:
    tmp = temp_for(dest)
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return publish(tmp, dest)


def replace_entry_json(dest: Path, data) -> Path:
    """Write over an entry that was WRONG (unreadable, or not what its key says) or that the user asked to redo:
    the one exception to «immutable once published», and only for words, which no work folder hard-links.
    Always under root(): an entry of an old default folder stays there and the new one hides it."""
    dest = root() / Path(*dest.parts[-3:])                    # <kind>/<cid16>/<key>.json
    tmp = temp_for(dest)
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)
    return dest


def adopt(legacy: Path, dest: Path) -> Path:
    """Promote a per-folder entry into the shared cache: a hard link when both are on the same
    volume (no copy of hundreds of MB), else a copy through a temp file."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(legacy, dest)
        return dest
    except FileExistsError:
        return dest
    except OSError:
        pass
    tmp = temp_for(dest)
    try:
        shutil.copyfile(legacy, tmp)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return publish(tmp, dest)


def has_file(path: Path) -> bool:
    try:
        info = path.stat()
    except OSError:
        return False
    return stat.S_ISREG(info.st_mode) and info.st_size > 0


def has_entries(kind: str, cid: str) -> bool:
    return any(folder.is_dir() and any(folder.iterdir()) for folder in source_folders(kind, cid))
