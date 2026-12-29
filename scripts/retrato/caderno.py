"""Finds the pieces of the code under proof, takes out of a value what changes from one run to the next, and keeps or compares the cases."""
from __future__ import annotations

import contextlib
import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import zlib
from pathlib import Path

import numpy as np

from . import enderecos

INDEX = "retrato.json"
HOME = "<casa>"
_sha256 = hashlib.sha256            # the one of Python: Digests puts another in its place


def digest(data: bytes) -> str:
    return _sha256(data).hexdigest()


class Missing(LookupError):
    """A piece that is in no address of enderecos.py."""


# ------------------------------------------------------------------ the code under proof

class Piece:
    """A piece whose functions are looked for one at a time (`cache.set_root`): they may end up in two files."""

    def __init__(self, code: "Code", name: str):
        self._code, self._name = code, name

    def __getattr__(self, name: str):
        return self._code.get(self._name, name)


class Code:
    """The code under proof, a checkout that may not be the one this program is in. `used` says the address each piece was found in."""

    def __init__(self, root: str | os.PathLike, table=enderecos):
        self.root, self.table, self.used = Path(root).resolve(), table, {}
        if str(self.root) not in sys.path:
            sys.path.append(str(self.root))             # at the end: the root has folders with common names

    def _modules(self, piece: str):
        try:
            addresses = self.table.PIECES[piece]
        except KeyError:
            raise Missing(f"a peça «{piece}» não está em enderecos.py") from None
        for address in addresses:
            folder, _, module = address.rpartition(":")
            base = self.root / folder / module.replace(".", "/")
            if not (base.with_suffix(".py").is_file() or (base / "__init__.py").is_file()):
                continue
            if folder.startswith("verticalad/scripts"):
                self._ad_folders()
            elif folder and str(self.root / folder) not in sys.path:
                sys.path.insert(0, str(self.root / folder))
            found = importlib.import_module(module)
            here = Path(found.__file__).resolve()
            if not here.is_relative_to(self.root):
                raise Missing(f"«{piece}» devia vir de {self.root} e veio de {here}")
            yield address, found

    def _ad_folders(self) -> None:
        scripts = str(self.root / "verticalad" / "scripts")
        if scripts not in sys.path:
            sys.path.insert(0, scripts)
        importlib.import_module("adpaths")              # every subject folder of the ad, as its own programs do

    def get(self, piece: str, name: str | None = None):
        """The module, or `name` in it, from the first address that has it."""
        for address, module in self._modules(piece):
            wanted = [self.table.RENAMED.get(f"{piece}.{name}", name), name] if name else []
            found = next((getattr(module, n) for n in wanted if hasattr(module, n)), None) if name else module
            if found is not None:
                self.used[f"{piece}.{name}" if name else piece] = address
                return found
        raise Missing(f"nenhum endereço de «{piece}{'.' + name if name else ''}» existe em {self.root}: acerte scripts/retrato/enderecos.py")

    def __call__(self, piece: str, *names: str):
        """Several functions of a piece at once, each from the address it is in; without names, the piece itself."""
        if not names:
            return Piece(self, piece)
        found = [self.get(piece, n) for n in names]
        return found[0] if len(found) == 1 else found

    def file(self, name: str) -> Path:
        for path in self.table.FILES.get(name, ()):
            if (self.root / path).exists():
                self.used[f"arquivo {name}"] = path
                return self.root / path
        raise Missing(f"nenhum endereço do arquivo «{name}» existe em {self.root}: acerte scripts/retrato/enderecos.py")


# ------------------------------------------------------------------ what is not the same in two runs

# (what varies, what goes in its place, why). The folders of the run are replaced before, in Cleaner.
VARIES = [
    (r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)", "<hora>", "the hour of a report"),
    (r'(\\?"secondsPerFrame\\?": )[\d.]+', r"\1<quanto demorou>", "how long the network took, in matte.json"),
    (r"[\d.,]+ s/quadro", "<quanto demorou>/quadro", "the same, in the log"),
]
_STAMP = re.compile(r'\[\s*"((?:[^"\\]|\\.)*)",\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)(?:,\s*(\d+|null))?\s*\]')


class Cleaner:
    """Puts names in the place of the folders of this run and of what the disk gives a file: its volume, its number and its hours.

    A stamp (keys.file_stamp, media_cache._stat_identity) is only recognised when each number is the one of that file and in its place: with
    a field more, less or in another order the numbers stay in the text, and the case differs."""

    def __init__(self, folders: list[tuple[Path, str]]):
        pairs = {}
        for path, name in folders:
            forms = {str(path), str(Path(path).resolve()), Path(path).as_posix(), Path(path).resolve().as_posix()}
            with contextlib.suppress(ValueError):                 # the library writes the home folder as ~
                forms.add("~/" + Path(path).resolve().relative_to(Path.home()).as_posix())
            # Also as it is inside a JSON, and inside a JSON that is inside another.
            for form in forms:
                pairs.setdefault(form.replace("\\", "\\" * 4), name)
                pairs.setdefault(form.replace("\\", "\\\\"), name)
                pairs.setdefault(form, name)
        # The longest first: a worktree is inside the main checkout.
        self.names = {k.lower(): v for k, v in pairs.items()}
        self.pattern = re.compile("(" + "|".join(re.escape(k) for k in sorted(pairs, key=len, reverse=True)) + r")(?![\w-])", re.I) if pairs else None
        self.after = re.compile("(" + "|".join(sorted({re.escape(n) for _, n in folders})) + r")([^\s\"',;|<>]*)") if folders else None

    def _stamp(self, m: re.Match) -> str:
        path = Path(json.loads(f'"{m[1]}"'))
        try:
            info = path.stat()
        except OSError:
            return m[0]
        if (int(m[2]), int(m[3]), int(m[4]), int(m[5])) != (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns):
            return m[0]
        folder = self.pattern and self.pattern.match(str(path))
        inside = folder and self.names[folder[1].lower()] != HOME         # what is only in the home folder is a program installed there
        changed = ', "<mudança>"' if m[6] else ""
        if inside:
            return f'["{m[1]}", "<volume>", "<número>", {info.st_size}, "<data>"{changed}]'
        # A program of the machine: which one counts, not where it is installed nor its version (that is said by `versions`).
        return f'["<ferramenta {path.name.lower()}>"{changed}]'

    def text(self, text: str, hours: bool = True) -> str:
        text = _STAMP.sub(self._stamp, text)
        if self.pattern:
            text = self.pattern.sub(lambda m: self.names[m[1].lower()], text)
            text = self.after.sub(lambda m: m[1] + re.sub(r"\\+", "/", m[2]), text)
        for before, after, _ in VARIES if hours else ():
            text = re.sub(before, after, text)
        return text


class Digests:
    """While it is on, a SHA-256 of a text is the one of the clean text, and the text is remembered.

    So a key that names a folder or a file of the disk has the same value in any folder, machine and hour, and the case can show what went
    into it. What is not text, and what is given in parts (the content of a file), passes as it is."""
    LARGEST = 4 << 20

    def __init__(self, cleaner: Cleaner):
        self.cleaner, self.texts = cleaner, {}
        self.lock = threading.Lock()

    def __enter__(self):
        outer = self

        def sha256(data=b"", **options):
            if data and len(data) <= outer.LARGEST:
                try:
                    text = bytes(data).decode("utf-8")
                except UnicodeDecodeError:
                    return _sha256(data, **options)
                if "\0" not in text:
                    clean = outer.cleaner.text(text, hours=False)      # an hour inside a key is a defect, and must show
                    made = _sha256(clean.encode("utf-8"), **options)
                    with outer.lock:
                        outer.texts[made.hexdigest()] = clean
                    return made
            return _sha256(data, **options)
        hashlib.sha256 = sha256
        return self

    def __exit__(self, *_):
        hashlib.sha256 = _sha256


# ------------------------------------------------------------------ images

def write_image(path: Path, pixels: np.ndarray) -> None:
    """The raw samples, compressed, after one line that says their shape. Every one comes back exactly."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json.dumps([str(pixels.dtype), list(pixels.shape)]).encode() + b"\n" + zlib.compress(np.ascontiguousarray(pixels).tobytes(), 6))


def read_image(path: Path) -> np.ndarray:
    head, _, body = Path(path).read_bytes().partition(b"\n")
    kind, shape = json.loads(head)
    return np.frombuffer(zlib.decompress(body), kind).reshape(shape)


def write_png(path: Path, pixels: np.ndarray) -> Path | None:
    """The image for the eyes, beside a difference. None for what is no picture of 8 bits."""
    if pixels.dtype != np.uint8 or pixels.ndim not in (2, 3) or (pixels.ndim == 3 and pixels.shape[2] not in (3, 4)):
        return None
    kind = "gray" if pixels.ndim == 2 else {3: "rgb24", 4: "rgba"}[pixels.shape[2]]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", kind, "-s", f"{pixels.shape[1]}x{pixels.shape[0]}", "-i", "-",
                    "-frames:v", "1", "-update", "1", str(path)], input=np.ascontiguousarray(pixels).tobytes(), check=True)
    return path


def decode(path: str | os.PathLike, kind: str = "rgb24", *, frames: list[int] | None = None) -> np.ndarray:
    """(frames, height, width[, channels]) of a video or picture, in 8 bits."""
    size = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", str(path)],
                          capture_output=True, check=True).stdout
    stream = json.loads(size)["streams"][0]
    pick = ["-vf", "select='" + "+".join(f"eq(n\\,{n})" for n in frames) + "'"] if frames is not None else []
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), *pick, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", kind, "-"],
                         capture_output=True, check=True).stdout
    channels = {"gray": 1, "rgb24": 3, "rgba": 4}[kind]
    out = np.frombuffer(raw, np.uint8).reshape(-1, stream["height"], stream["width"], channels)
    return out[..., 0] if channels == 1 else out


def _json(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (set, frozenset)):
        return sorted(value)
    raise TypeError(f"{type(value)} num caso de texto")


def as_text(value) -> str:
    """Numbers go with every digit: a last bit that is another shows."""
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=1, sort_keys=True, default=_json)


# ------------------------------------------------------------------ the notebook

class Notebook:
    """Takes the cases of one task. Recording, keeps them; checking, compares at once and keeps both sides of what differs."""

    def __init__(self, code: Code, task: str, folder: Path, work: Path, inputs: Path, reference: dict | None = None, reference_folder: Path | None = None):
        self.code, self.task, self.folder, self.work, self.inputs = code, task, Path(folder), Path(work), Path(inputs)
        self.reference, self.reference_folder = reference, reference_folder
        self.cases: dict[str, dict] = {}
        self.changed: dict[str, dict] = {}
        self.cleaner = Cleaner([(self.work, "<pasta>"), (self.work.parent, "<tarefa>"), (self.work.parent / "tmp", "<temp>"), (self.inputs, "<entradas>"), (code.root, "<codigo>"),
                                (Path(sys.executable), "<python>"), (Path.home(), HOME)])
        self.digests = Digests(self.cleaner)

    def __call__(self, piece: str, *names: str):
        return self.code(piece, *names)

    def folder_of(self, name: str) -> Path:
        path = self.work / name
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _note(self, name: str, data: dict) -> tuple[str, str]:
        name = f"{self.task}/{name}"
        if name in self.cases:
            raise RuntimeError(f"dois casos com o nome {name}")
        self.cases[name] = data
        if self.reference is None:
            return name, "gravado"
        old = self.reference.get(name)
        if old is None:
            return name, "sobrou"
        return name, "igual" if {k: v for k, v in old.items() if k != "file"} == data else "mudou"

    def _file(self, name: str, suffix: str) -> Path:
        path = self.folder / (re.sub(r"[^\w./-]+", "_", name) + suffix)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def text(self, name: str, value, swap: dict[str, str] | None = None) -> None:
        """Text or data. `swap`: {what is there: the name that goes in its place}, for a value that has its own case."""
        text = self.cleaner.text(as_text(value)).replace("\r\n", "\n")
        for before, after in (swap or {}).items():
            text = text.replace(before, after)
        full, how = self._note(name, {"kind": "text", "sha256": digest(text.encode()), "text": text})
        if how == "mudou":
            before = self.reference[full]["text"].split("\n")
            now = text.split("\n")
            at = next((i for i, (a, b) in enumerate(zip(before, now)) if a != b), min(len(before), len(now)))
            a, b = ((_around(lines[at], other[at] if at < len(other) else "") if at < len(lines) else "(acabou)")
                    for lines, other in ((before, now), (now, before)))
            self._file(full, ".antes.txt").write_text(self.reference[full]["text"], encoding="utf-8")
            self._file(full, ".agora.txt").write_text(text, encoding="utf-8")
            self.changed[full] = {"says": f"linha {at + 1}: era «{a}» e é «{b}»"}

    def key(self, name: str, value: str, swap: dict[str, str] | None = None) -> None:
        """A cache key, with the text it was made of: a difference then says which field changed, and not only that one did."""
        made_of = self.digests.texts.get(value)
        if made_of is None:
            raise RuntimeError(f"{self.task}/{name}: não vi de que texto esta chave foi feita; ela não veio de hashlib.sha256(texto)")
        with contextlib.suppress(ValueError):
            made_of = json.dumps(json.loads(made_of), ensure_ascii=False, indent=1)     # in the order written: another order is another key
        # With a swap the key itself is left out: it carries the value that was taken out of the text.
        self.text(name, f"{'(sem o resumo: parte do texto tem caso próprio)' if swap else value}\n{made_of}", swap)

    def image(self, name: str, pixels: np.ndarray) -> None:
        pixels = np.ascontiguousarray(pixels)
        data = {"kind": "image", "sha256": digest(pixels.tobytes()), "shape": list(pixels.shape), "numbers": str(pixels.dtype)}
        full, how = self._note(name, data)
        if self.reference is None:
            path = self._file(f"imagens/{full}", ".z")
            if path.exists():
                raise RuntimeError(f"{full}: outro caso já usa o mesmo arquivo")
            write_image(path, pixels)
            data["file"] = path.relative_to(self.folder).as_posix()
        elif how == "mudou":
            before = read_image(self.reference_folder / self.reference[full]["file"])
            self.changed[full] = {"says": _difference(before, pixels)}
            for side, picture in (("antes", before), ("agora", pixels)):
                write_png(self._file(full, f".{side}.png"), picture)

    def video(self, name: str, path: str | os.PathLike, keep: tuple[int, ...] = (0,), kind: str = "rgb24") -> None:
        """Every frame of a video by its sum, in the format it has inside the file, and the frames of `keep` as images."""
        info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,pix_fmt,r_frame_rate,"
                                          "color_range,color_space,color_transfer,color_primaries", "-of", "json", str(path)], capture_output=True, check=True).stdout)["streams"][0]
        sums = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-fps_mode", "passthrough", "-f", "framemd5", "-"],
                              capture_output=True, text=True, check=True).stdout
        frames = [line.split(",")[-1].strip() for line in sums.splitlines() if line and not line.startswith("#")]
        self.text(f"{name}/quadros", {"info": info, "frames": frames})
        for n, picture in zip(sorted(keep), decode(path, kind, frames=sorted(keep))):
            self.image(f"{name}/{n:04d}", picture)

    def png(self, name: str, path: str | os.PathLike, kind: str = "rgba") -> None:
        self.image(name, decode(path, kind)[0])


def _around(line: str, other: str, room: int = 110) -> str:
    """The part of a line that is another in `other`, and a little before and after."""
    at = next((i for i, (a, b) in enumerate(zip(line, other)) if a != b), min(len(line), len(other)))
    start = max(0, at - room)
    return ("…" if start else "") + line[start:at + room].strip() + ("…" if len(line) > at + room else "")


def _difference(before: np.ndarray, now: np.ndarray) -> str:
    if before.shape != now.shape or before.dtype != now.dtype:
        return f"era {before.dtype} {before.shape} e é {now.dtype} {now.shape}"
    apart = np.abs(before.astype(np.float64) - now.astype(np.float64))
    where = np.argwhere(apart > 0)
    if not len(where):
        return "os números são iguais e os bytes não (NaN ou zero negativo)"
    first = ", ".join(map(str, where[0]))
    return f"{len(where)} de {before.size} valores; o primeiro em ({first}); a maior diferença é {apart.max():.6g}"


def compare(reference: dict, cases: dict, changed: dict, errors: dict) -> dict:
    """What a check answers: a case that is missing or left over fails as much as one that changed."""
    missing = sorted(set(reference) - set(cases))
    extra = sorted(set(cases) - set(reference))
    return {"equal": sorted(set(reference) & set(cases) - set(changed)), "changed": changed, "missing": missing, "extra": extra, "errors": errors,
            "ok": bool(reference) and not (missing or extra or changed or errors)}


def copy_tree(source: Path, target: Path) -> Path:
    shutil.copytree(source, target, dirs_exist_ok=True)
    return target
