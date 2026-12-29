"""The one place that decides what draws the colour of an ad (docs/index.html#cor-anuncio).

`grade` of the edit.json is either a look of the ad (a preset, or the ad's own fields: ad_grade.grade_filter) or a
`clipforge.grade`, the adjustment of the Edição. Whoever draws colour asks here for two filter texts: `under`, in the place
where the recording becomes ordinary colour, and `look`, in the place of the grade. For a look of the ad they are the texts
of always, byte for byte: every approved video and every cache key depend on it.

A `clipforge.grade` becomes tables made by the Core, through the command-line program backend/tools/ClipForge.Color: there is
no colour formula in Python, and there must never be one. The texts name a table as `<cor-...>`, by its content, never by a
path, so the cache keys of the plates are the same in any folder; `ready` writes what is missing and puts the paths in right
before FFmpeg runs. It signs up in media/media_tools.py when this file is imported, and media_tools.run refuses a name while nobody did.
"""
from __future__ import annotations

import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder, scheduler/ and the repository on sys.path)
import ad_grade
import adlib
from media import media_cache, media_tools
from media.keys import file_stamp, input_key

REPO = Path(__file__).resolve().parents[3]
PROGRAM_ENV = "CLIPFORGE_COLOR_PROGRAM"
PROGRAM_DIR = Path.home() / ".cache" / "clipforge" / "color"
PROGRAM_NAME = "ClipForge.Color.dll"
PROGRAM_SOURCES = ("backend/tools/ClipForge.Color", "backend/src/ClipForge.Core")
PROGRAM_VERSION = 1              # ColorCommands.Version
BUILD_TIMEOUT, RUN_TIMEOUT = 600, 900
LUTS_FOLDER = "luts"             # beside the edit.json: the .cube files a `lut` layer names by SHA-256
NO_LOOK = object()               # `grade` of `plate`: only what turns the recording into ordinary colour
TOKEN = re.compile(r"<(cor-[0-9a-f]{32}-\d+\.(?:cube|f32))>")
UNUSED_DAYS = {".f32": 1, ".cube": 30}      # a moving table takes gigabytes; the plate it drew is what stays
# What FFmpeg calls a matrix in ffprobe -> in `scale`.
MATRICES = {"bt709": "bt709", "smpte170m": "smpte170m", "bt470bg": "bt470bg", "smpte240m": "smpte240m", "fcc": "fcc",
            "bt2020nc": "bt2020nc", "bt2020c": "bt2020"}
TRANSFERS = {"arib-std-b67": "hlg", "smpte2084": "pq"}
AS_BT709 = "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"
TYPE_NAMES = {"hdr": "de HDR", "log": "de Log", "lut": "por LUT técnica"}
WRONG_ORDER = ("converted-twice", "conversion-late")

is_document = ad_grade.is_color_document


# ------------------------------------------------------------------ the program

def source_id(repo: Path = REPO) -> str:
    """Of the C# the program is made of: another worktree with the same colour shares the program, one that changes it has its own."""
    found = hashlib.sha256()
    for folder in PROGRAM_SOURCES:
        root = repo / folder
        files = [p for p in root.rglob("*") if p.suffix in (".cs", ".csproj") and not {"bin", "obj"} & set(p.relative_to(root).parts)]
        if not files:
            raise RuntimeError(f"A cor nova do anúncio precisa de {root}, que não está nesta cópia do repositório.")
        for path in sorted(files, key=lambda p: p.relative_to(root).as_posix()):
            # Git may write either end of line, and both make the same program.
            found.update(f"{folder}/{path.relative_to(root).as_posix()}\0".encode() + path.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return found.hexdigest()[:32]


def _dotnet() -> str:
    found = shutil.which("dotnet")
    if not found:
        raise RuntimeError("A cor nova do anúncio (clipforge.grade) usa um programa em .NET, e o comando dotnet não foi achado. Instale o "
                           "SDK do .NET 10, o mesmo que o ClipForge já pede no README, ou volte o grade para um ponto de partida do anúncio.")
    return found


def _made() -> tuple[Path, str]:
    ident = source_id()
    return PROGRAM_DIR / ident / PROGRAM_NAME, ident


def is_made() -> bool:
    """False when the next question would make the program first, which takes a minute and the SDK. For who can go on without the answer: a review
    of an old ad does not prepare a machine."""
    if os.environ.get(PROGRAM_ENV):
        return True                              # nothing is made with it, and program() says when it points to nothing
    try:
        return _made()[0].is_file()
    except (OSError, RuntimeError):
        return False


@functools.lru_cache(maxsize=1)
def program() -> tuple[Path, str]:
    """(the program, its identity). Made from the C# of this checkout the first time, with nothing downloaded, and kept for the machine."""
    if asked := os.environ.get(PROGRAM_ENV):
        path = Path(asked)
        if not path.is_file():
            raise RuntimeError(f"{PROGRAM_ENV} aponta para {path}, que não existe.")
        # The formulas are in the Core, next to it.
        parts = [path, *([core] if (core := path.with_name("ClipForge.Core.dll")).is_file() and core != path else [])]
        return path, hashlib.sha256(b"".join(p.read_bytes() for p in parts)).hexdigest()[:32]
    path, ident = _made()
    if not path.is_file():
        _make_program(ident)
    return path, ident


def _make_program(ident: str) -> None:
    dotnet = _dotnet()
    PROGRAM_DIR.mkdir(parents=True, exist_ok=True)
    media_tools.log("cor: preparando o programa de cor (só na primeira vez, sem baixar nada)")
    with tempfile.TemporaryDirectory(prefix=".fazendo-", dir=PROGRAM_DIR, ignore_cleanup_errors=True) as making:
        empty = Path(making) / "sem-pacotes"
        empty.mkdir()
        # Out of the repository, so that another build of the solution never meets these files; with an empty folder as the only
        # source of packages, nothing is looked for on the network. No compiler or MSBuild stays behind holding files open.
        run = subprocess.run(
            [dotnet, "publish", str(REPO / PROGRAM_SOURCES[0] / "ClipForge.Color.csproj"), "-c", "Release", "--nologo", "-v:q", "-m:2",
             "--artifacts-path", str(Path(making) / "obra"), "-p:UseAppHost=false", "-p:NuGetAudit=false", f"-p:RestoreSources={empty}",
             "-p:UseSharedCompilation=false", "-p:PublishDir=" + str(Path(making) / "pronto") + os.sep],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=BUILD_TIMEOUT, stdin=subprocess.DEVNULL,
            env={**os.environ, "DOTNET_CLI_USE_MSBUILD_SERVER": "0", "MSBUILDDISABLENODEREUSE": "1", "DOTNET_NOLOGO": "1",
                 "DOTNET_CLI_TELEMETRY_OPTOUT": "1"})
        ready_dir = Path(making) / "pronto"
        if run.returncode != 0 or not (ready_dir / PROGRAM_NAME).is_file():
            said = [line.strip() for line in (run.stdout + run.stderr).splitlines() if line.strip()]
            raise RuntimeError("Não consegui preparar o programa de cor do anúncio com o .NET desta máquina (é preciso o SDK 10):\n  "
                               + "\n  ".join(said[-6:]))
        try:
            os.replace(ready_dir, PROGRAM_DIR / ident)
        except OSError:
            if not (PROGRAM_DIR / ident / PROGRAM_NAME).is_file():      # somebody else finished the same program first
                raise


def ask(args: list[str], request) -> dict:
    """What the program answers to `request`, sent as JSON. ValueError with its own words when the request or the grade is wrong."""
    path, _ = program()
    command = [str(path)] if path.suffix.lower() == ".exe" else [_dotnet(), str(path)]
    run = subprocess.run([*command, *args], input=json.dumps(request, ensure_ascii=False), capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=RUN_TIMEOUT, env={**os.environ, "DOTNET_TieredPGO": "0"})
    if run.returncode != 0:
        said = run.stderr.strip()[-2000:] or f"código {run.returncode}"
        raise (ValueError if run.returncode == 2 else RuntimeError)(f"cor do anúncio: {said}")
    try:
        answer = json.loads(run.stdout)
    except ValueError:
        answer = None
    if not isinstance(answer, dict):
        raise RuntimeError(f"O programa de cor não respondeu como esperado: {run.stdout[:200]!r}")
    return answer


# ------------------------------------------------------------------ the tables

def split_document(grade: dict) -> tuple[dict, float]:
    """(the clipforge.grade alone, the vignette of the ad beside it)."""
    return {k: v for k, v in grade.items() if k != "vignette"}, float(grade.get("vignette", 0))


def tables_folder() -> Path:
    return media_cache.root() / "color" / "tables"


_requests: dict[str, tuple[list[str], dict]] = {}        # table -> how to make it again


def tables(doc: dict, luts: Path | None, part: str, clock: int = 0, count: int = 1) -> dict:
    """The answer of `tables` for the layers of `part`. The files of a moving colour are only described: `ready` makes them."""
    if not last_key(doc):
        clock, count = 0, 1                            # one colour for the whole ad: every take shares its table
    args = ["tables", "-", "--part", part, "--frames", f"{clock}:{count}", *(["--luts", str(luts)] if luts else [])]
    folder = tables_folder()
    kept = media_cache.root() / "color" / "answers" / (input_key("color-tables-v1", program()[1], args, doc) + ".json")
    answer = _kept(kept)
    if answer is None or any(s["tables"] == 0 and not (folder / s["file"]).is_file() for s in answer["stages"]):
        answer = ask([*args, "--out", str(folder), "--later"], doc)
        _check_answer(answer)
        _keep(kept, answer)
    for stage in answer["stages"]:
        _requests[stage["file"]] = ([*args, "--out", str(folder)], doc)
    return answer


def last_key(doc: dict) -> int:
    """The frame of the last key of a grade, 0 when nothing moves. The Core checks the keys; here they may still be anything."""
    points = [p.get("frame") for ly in doc["layers"] if isinstance(ly.get("keys"), dict) for ps in ly["keys"].values() if isinstance(ps, list)
              for p in ps if isinstance(p, dict)]
    return max((f for f in points if isinstance(f, int)), default=0)


def described(doc: dict) -> dict:
    """`validate` of a grade: {signature, animated, acts, conversion (absent without one), notices}."""
    kept = media_cache.root() / "color" / "answers" / (input_key("color-validate-v1", program()[1], doc) + ".json")
    answer = _kept(kept)
    if answer is None:
        answer = ask(["validate", "-"], doc)
        _keep(kept, answer)
    return answer


def _kept(path: Path) -> dict | None:
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else None
    except (OSError, ValueError):
        return None


def _keep(path: Path, answer: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    making = path.with_name(f".{path.stem}.{os.getpid()}-{time.monotonic_ns()}")
    making.write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")
    try:
        os.replace(making, path)
    except OSError:                                    # another build is reading the same answer
        making.unlink(missing_ok=True)


def _check_answer(answer: dict) -> None:
    """The names and numbers go into a filter of FFmpeg: nothing the program says is taken without looking."""
    def whole(v, least):
        return isinstance(v, int) and not isinstance(v, bool) and v >= least
    stages = answer.get("stages")
    good = isinstance(stages, list) and all(
        isinstance(s, dict) and TOKEN.fullmatch(f"<{s.get('file')}>") and whole(s.get("size"), 2) and whole(s.get("tables"), 0)
        and (s["tables"] == 0 or whole(s.get("side"), 8) and re.fullmatch(r"[N0-9+iflt(),]+", str(s.get("times")))) for s in stages)
    if not good:
        raise RuntimeError("O programa de cor devolveu tabelas que não entendi. Apague a pasta "
                           f"{PROGRAM_DIR} para prepará-lo de novo.")


def ready(command):
    """The command (a list) or the filter (a text) with the tables on the disk and their paths in the place of their names."""
    if isinstance(command, (list, tuple)):
        return [ready(a) if isinstance(a, str) else a for a in command]
    names = set(TOKEN.findall(command))
    for name in names:
        path = tables_folder() / name
        if not path.is_file():
            if name not in _requests:
                raise RuntimeError(f"A tabela de cor {name} não está no cache e ninguém pediu por ela nesta execução.")
            args, doc = _requests[name]
            ask(args, doc)
            if not path.is_file():
                raise RuntimeError(f"O programa de cor não gravou a tabela {name}.")
        try:
            os.utime(path)                             # in use: `_sweep` of another build leaves it
        except OSError:
            pass
    if names:
        _sweep()
    return TOKEN.sub(lambda m: media_tools.ff_value(str(tables_folder() / m.group(1))), command)


media_tools.fill_colours_with(ready)


@functools.lru_cache(maxsize=1)
def _sweep() -> None:
    """Once a run, takes away tables nobody has used for days. They are only a cache of the grade: the next need makes them again."""
    now = time.time()
    for path in tables_folder().glob("cor-*"):
        try:
            if now - path.stat().st_mtime > 86400 * UNUSED_DAYS.get(path.suffix, 1):       # an unfinished .partial too
                path.unlink()
        except OSError:
            continue                                   # open in another build


# ------------------------------------------------------------------ what the recording is

@dataclass(frozen=True)
class Marks:
    """What the file says of its colour; "" when it says nothing."""
    matrix: str = ""
    transfer: str = ""
    full: bool = False
    rgb: bool = False
    silent: bool = False         # no matrix at all, which is not the same as one `scale` does not know


@functools.lru_cache(maxsize=256)
def _marks(path: str, stamp) -> Marks:
    stream = next((s for s in media_tools.ffprobe_json(path).get("streams", []) if s.get("codec_type") == "video"), {})
    said = {k: str(stream.get(k) or "") for k in ("color_space", "color_transfer", "color_range", "pix_fmt")}
    rgb = said["color_space"] == "gbr" or said["pix_fmt"].startswith(("gbr", "rgb", "bgr", "argb", "abgr", "pal8", "0rgb", "0bgr"))
    return Marks("" if said["color_space"] not in MATRICES else said["color_space"], TRANSFERS.get(said["color_transfer"], ""),
                 said["color_range"] == "pc" or said["pix_fmt"].startswith("yuvj"), rgb, not rgb and said["color_space"] in ("", "unknown"))


def marks_of(path) -> Marks:
    return _marks(str(path), json.dumps(file_stamp(Path(path))))


# What needs no question: the file names an ordinary curve, or has the eight bits in which nobody is told of Log (the Core says so, and a test asks it).
# It only saves the program from being made for the recordings of every day.
NO_DOUBT = ("bt709", *TRANSFERS)
EIGHT_BITS = ("yuv420p", "yuvj420p", "yuv422p", "yuvj422p", "yuv444p", "yuvj444p", "nv12")


def in_doubt(stream: dict) -> bool:
    return stream.get("color_transfer") not in NO_DOUBT and (stream.get("color_transfer") == "vlog" or stream.get("pix_fmt") not in EIGHT_BITS)


@functools.lru_cache(maxsize=256)
def _hint(path: str, stamp) -> str:
    """What the Edição says of this recording, as JSON: GradeSources of the Core over the answer of ffprobe."""
    probe = media_tools.ffprobe_json(path)
    film = [s for s in probe.get("streams", []) if s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")][:1]
    return json.dumps(ask(["hint", "-"], {"streams": film, "format": probe.get("format") or {}}) if film and in_doubt(film[0]) else {})


def _way_out(document: bool, converts_hdr: bool, named: str) -> str:
    """What to do with a recording in Log, which depends on the grade: a look of the ad takes no layer beside it, and an ad converts one kind only."""
    layer = f"uma camada log com o perfil que estava ligado na câmera{', como ' + named if named else ''}, ou a tabela (LUT) do fabricante"
    if converts_hdr:
        return "o grade já converte HDR, e só cabe uma conversão por anúncio. Converta a gravação antes, em outro programa, e use o arquivo convertido."
    if document:
        return f"ponha no grade, antes das outras camadas, {layer}."
    return (f"o visual deste anúncio não aceita a conversão ao lado dele. Troque o grade inteiro por um ajuste de cor da área Edição que comece por {layer}. "
            "O visual muda: compare os dois antes.")


def log_warnings(ed) -> list[str]:
    """A recording of the ad that seems to be Log and that nothing converts, one line for each. Only a warning: no file tells Log for sure, so the
    ad comes out as it was asked, and a question that fails stops nothing."""
    grade, used = ed.data.get("grade"), {k.video_source for k in ed.takes} | {ly["source"] for k in ed.takes for ly in k.layers or []}
    out = []
    for source in (s for sid, s in ed.sources.items() if sid in used and s.kind == "camera" and s.tonemap != "on" and s.path.is_file()):
        try:
            hint = json.loads(_hint(str(source.path), json.dumps(file_stamp(source.path))))
            if hint.get("type") != "log":
                continue
            # Under a grade that converts Log, it is converted, or "tonemap": "off" says that this one is not. One that converts HDR leaves it as it is.
            conversion = described(split_document(grade)[0]).get("conversion") if is_document(grade) else None
            if conversion and conversion.get("expects") not in TRANSFERS.values():
                continue
            named = " ou ".join(f"{p['label']} ({p['name']})" for p in hint["profiles"])
            out.append(f"a gravação {source.id} ({source.path.name}) parece ser Log. {hint['reason']} Log guarda mais luz e aparece cinzento até ser convertido, e nada "
                       f"neste anúncio o converte. Se ela for Log: {_way_out(is_document(grade), bool(conversion), named)} Se não for, não mude nada. É só um "
                       "aviso: ele volta a aparecer, e o anúncio sai como foi pedido.")
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
            out.append(f"não deu para conferir se a gravação {source.id} ({source.path.name}) é Log: {str(e).splitlines()[0][:200] if str(e) else type(e).__name__}")
    return out


def back(matrix: str) -> str:
    """From the RGB of the tables to a plate marked with `matrix`. An unmarked recording was read as FFmpeg reads one, with BT.601, and
    leaves the same way, so that a grade that changes nothing changes nothing."""
    end = AS_BT709 if matrix == "bt709" else f"setparams=range=tv:colorspace={matrix or 'unknown'}"
    return f"scale=flags=bicubic:out_color_matrix={MATRICES.get(matrix, 'bt601')}:out_range=tv,format=yuv420p,{end}"


def through(answer: dict, fps: int, label: str, matrix: str, read_as: str = "") -> str:
    """The filter that passes a picture through the tables, as the render of the Edição does (docs/index.html#cor-render). It may go in the
    middle of a -vf or of a chain of -filter_complex. `label` is unique in the graph."""
    stages = answer["stages"]
    if not stages:
        return ""
    moving = any(s["tables"] for s in stages)
    # One table a frame: the picture and the tables are paired by the number of the frame, whatever times the recording had.
    parts = [f"fps={fps}", f"settb=1/{fps}", "setpts=N"] if moving else []
    # haldclut reads floats well and integers badly.
    parts += [f"scale=flags=bicubic{f':in_color_matrix={read_as}' if read_as else ''}", f"format={'gbrpf32le' if moving else 'gbrp16le'}"]
    text = ",".join(parts)
    for i, s in enumerate(stages):
        if not s["tables"]:
            text += f",lut3d=file=<{s['file']}>:interp=tetrahedral"
            continue
        a, b = f"{label}{i}q", f"{label}{i}t"
        text += (f"[{a}];movie=filename=<{s['file']}>:f=rawvideo:format_opts='pixel_format=gbrpf32le\\:video_size={s['side']}x{s['side']}"
                 f"\\:framerate={fps}',settb=1/{fps},setpts='{s['times']}'[{b}];[{a}][{b}]haldclut=interp=tetrahedral")
    return f"{text},{back(matrix)}"


# ------------------------------------------------------------------ the choice

@dataclass(frozen=True)
class Colour:
    """`under` turns the recording into ordinary colour ("" = it already is) and `look` is the grade. `convert` is `under` when it is the
    grade that converts: a cut-out made with another conversion does not match it. `moving`: `look` has one table a frame."""
    under: str
    look: str
    convert: str = ""
    moving: bool = False


def _plate_clock(ed, k, clock, count) -> tuple[int, int]:
    return (int(round(k.out * ed.fps)) if clock is None else clock), (k.frames if count is None else count)


def luts_folder(edit_path) -> Path | None:
    folder = Path(edit_path).parent / LUTS_FOLDER
    return folder if folder.is_dir() else None


def converts(doc: dict, source, tonemap: bool) -> bool:
    """Whether the grade converts this source. Every way of converting it twice, or not at all, is refused here."""
    conversion, marks = described(doc).get("conversion"), marks_of(source.path)
    hdr = bool(marks.transfer)
    name = f"fonte {source.id}"
    if hdr and not tonemap:
        raise ValueError(f"{name}: a gravação é HDR e está com \"tonemap\": \"off\", então ninguém a converteria antes da cor. Tire o "
                         "tonemap da fonte" + ("." if conversion else ", ou ponha uma camada hdr no grade."))
    if conversion is None:
        return False                                   # the HDR of always, or an ordinary recording
    expects = conversion.get("expects")
    if hdr:
        if conversion["type"] == "log" or expects not in (None, marks.transfer):
            raise ValueError(f"{name}: a gravação é {marks.transfer.upper()} e o grade converte de {str(expects).upper()}. "
                             "Um grade converte um tipo de gravação só: use a camada hdr com a transfer da fonte.")
        return True
    if expects in ("hlg", "pq"):
        return tonemap                                 # tonemap "on": the file does not say, the person does
    return source.kind == "camera" and source.tonemap != "off"      # nothing in a file tells Log: a filmed source is it, a screen is not


def _read_as(conversion: dict, marks: Marks, tonemap: bool) -> str:
    """The matrix a converted recording is read in, "" for its own. A file may name none: Sony writes S-Log3 so, and in BT.709, as the Edição
    reads it; HDR that only the person declares (tonemap "on") is BT.2020."""
    if conversion.get("fromLog"):
        return "bt709" if marks.silent else ""
    return "bt2020" if tonemap and not marks.matrix and not marks.rgb else ""


def under_of(doc: dict, luts: Path | None, source, tonemap: bool, fps: int, label: str, whole: bool = False) -> tuple[str, str]:
    """(what turns `source` into ordinary colour, the same when the grade does it). `whole`: the plate mixes this source with others, so it
    must leave in BT.709, as a cut-out does."""
    if not converts(doc, source, tonemap):
        if tonemap:
            return media_tools.TONEMAP_HDR, ""
        marks = marks_of(source.path)
        if not whole or marks.matrix == "bt709" and not marks.full and not marks.rgb:
            return "", ""
        return f"{back('bt709')}", ""
    answer = tables(doc, luts, "conversion")
    if answer["animated"]:
        raise ValueError("O grade anima a conversão da gravação. Num trecho com pessoa recortada ou camadas ela precisa ficar parada: "
                         "tire as keys da camada de conversão e anime outra camada.")
    marks = marks_of(source.path)
    text = through(answer, fps, label, "bt709", _read_as(described(doc)["conversion"], marks, tonemap))
    return text, text


def look_of(doc: dict, luts: Path | None, part: str, clock: int, count: int, fps: int, label: str, matrix: str, read_as: str = "",
            own: list[dict] = ()) -> tuple[str, bool]:
    """`own`: the tables of the take, after the conversion and before the look, with no picture of whole numbers between them."""
    plain, vignette = split_document(doc)
    if own and part == "all":
        answer = {"stages": [*tables(plain, luts, "conversion", clock, count)["stages"], *own, *tables(plain, luts, "look", clock, count)["stages"]]}
    else:
        answer = tables(plain, luts, part, clock, count)
        answer = {"stages": [*own, *answer["stages"]]} if own else answer
    parts = [through(answer, fps, label, matrix, read_as)]
    if vignette:
        parts.append(ad_grade.vignette_filter(vignette))
    return ",".join(p for p in parts if p) or "null", any(s["tables"] for s in answer["stages"])


def of_take(ed, k) -> list[dict]:
    """The tables of takes[].grade, which stand still, and nothing for a take without one."""
    return tables(k.grade, luts_folder(ed.path), "all")["stages"] if k.grade else []


def plate(ed, k, tonemap: bool, *, grade=None, clock: int | None = None, count: int | None = None, split: bool = False) -> Colour:
    """The colour of a take. `clock` and `count` are the frames of the ad the plate shows, which is what the keys of a grade count. `split`: other
    pictures enter between the conversion and the look (takes[].layers), or the frames are picked there (a moving colour over a ramp)."""
    asked = ed.data.get("grade") if grade is None else grade
    document = ed.data.get("grade") if grade is NO_LOOK else asked
    own = [] if grade is NO_LOOK else of_take(ed, k)
    if not is_document(document):
        look = ad_grade.grade_filter("neutral" if grade is NO_LOOK else asked)
        if own:
            marks = marks_of(ed.sources[k.video_source].path)
            look = f"{through({'stages': own}, ed.fps, 'tomada', 'bt709' if tonemap or marks.rgb else marks.matrix)},{look}"
        return Colour(media_tools.TONEMAP_HDR if tonemap else "", look)
    plain, _ = split_document(document)
    luts, source = luts_folder(ed.path), ed.sources[k.video_source]
    clock, count = _plate_clock(ed, k, clock, count)
    if not split and grade is not NO_LOOK and converts(plain, source, tonemap):
        # In one table the conversion and the look are one calculation, with nothing cut or rounded between them.
        marks = marks_of(source.path)
        look, moving = look_of(document, luts, "all", clock, count, ed.fps, "cor", "bt709",
                               _read_as(described(plain)["conversion"], marks, tonemap), own)
        return Colour("", look, "", moving)
    under, convert = under_of(plain, luts, source, tonemap, ed.fps, "cru", whole=split)
    if grade is NO_LOOK:
        return Colour(under, "null", convert)
    marks = marks_of(source.path)
    matrix = "bt709" if under or marks.rgb else marks.matrix
    look, moving = look_of(document, luts, "look", clock, count, ed.fps, "cor", matrix, own=own)
    return Colour(under, look, convert, moving)


def layer(ed, source, tonemap: bool, label: str) -> Colour:
    """What a picture of takes[].layers needs before it meets the others. The look goes over all of them."""
    grade = ed.data.get("grade")
    if not is_document(grade):
        return Colour(media_tools.TONEMAP_HDR if tonemap else "", "")
    under, convert = under_of(split_document(grade)[0], luts_folder(ed.path), source, tonemap, ed.fps, label, whole=True)
    return Colour(under, "", convert)


@dataclass(frozen=True)
class _Loose:
    """The only things `plate` asks a take for when the caller says the clock."""
    video_source: str
    grade: dict | None = None


def picture(ed, source, tonemap: bool, clock: int, own: dict | None = None) -> str:
    """The whole colour of a loose frame of a recording at its own size (cover_frames.py): the one its take, with `own` as its takes[].grade, has at frame `clock` of the ad. Without the
    vignette, which belongs to the 1080x1920 frame of the video and not to the recording."""
    plain, _ = split_document(ed.data["grade"])
    colour = plate(ed, _Loose(source.id, own), tonemap, grade=plain, clock=clock, count=1)
    return ",".join(p for p in (colour.under, colour.look) if p)


def raw(edit_path, path, tonemap: bool, fps: int = 30) -> str:
    """The conversion of the grade of an edit for a recording by itself (matte.py and sheet.py), or "" when the grade does not convert it."""
    ed = adlib.load_edit(edit_path)
    grade = ed.data.get("grade")
    if not is_document(grade):
        return ""
    known = next((s for s in ed.sources.values() if s.path.resolve() == Path(path).resolve()), None)
    source = known or adlib.Source(id=Path(path).name, file=str(path), path=Path(path), tonemap="auto")
    return under_of(split_document(grade)[0], luts_folder(ed.path), source, tonemap, fps, "cru")[1]


def finished(grade, edit_path) -> str:
    """The look over pictures already in ordinary colour, in a BT.709 plate, ready for FFmpeg: the boards of a room. They are loose frames, so a
    grade that moves shows where its keys arrive."""
    if not is_document(grade):
        return ad_grade.grade_filter(grade)
    return ready(look_of(grade, luts_folder(edit_path), "look", last_key(grade), 1, 30, "cor", "bt709")[0])


def match(reference, shot) -> dict:
    """What would bring `shot` closer to `reference` (docs/index.html#cor-automatico). Both are frames (N, H, W, 3) of 8-bit RGB. Only numbers
    come back: {proposal: {controls, notes}, before, after, comparable}."""
    with tempfile.TemporaryDirectory(prefix="cor-") as folder:
        request = {}
        for name, frames in (("reference", reference), ("shot", shot)):
            path = Path(folder) / f"{name}.rgb"
            path.write_bytes(frames.tobytes())
            request[name] = {"frames": str(path), "width": frames.shape[2], "height": frames.shape[1]}
        return ask(["match", "-"], request)


def identity(ed):
    """What the edit says of the colour of the whole ad, for a cache key. With a clipforge.grade it is not everything: the formulas are in the program, and
    who keeps a picture adds the filters that drew it (base_stage.colour_key), which name each table by its content. The version of the program
    does not enter: most changes of the Core leave the tables as they were."""
    grade = ed.data.get("grade")
    if not is_document(grade):
        return ad_grade.grade_filter(grade)
    # What `converts` reads of a source: a recording that becomes a screen loses the conversion with nothing else changed in the edit.
    return ["clipforge.grade", grade, sorted([s.id, s.kind, s.tonemap] for s in ed.sources.values())]


def check(ed) -> None:
    """A wrong grade stops the build before anything is transcribed or rendered. Nothing to do for a look of the ad without takes[].grade, which the load checked."""
    grade = ed.data.get("grade")
    for k in (k for k in ed.takes if k.grade):
        said = described(k.grade)
        for note in said["notices"]:
            media_tools.log(f"! cor do trecho {k.id}: {note['message']}")
        of_take(ed, k)                                         # an imported table that is missing says so here
    if not is_document(grade):
        return
    plain, _ = split_document(grade)
    said = described(plain)
    if wrong := [n["message"] for n in said["notices"] if n["code"] in WRONG_ORDER]:
        raise ValueError("edit.json grade: " + " ".join(wrong))
    for note in said["notices"]:
        media_tools.log(f"! cor: {note['message']}")
    tables(plain, luts_folder(ed.path), "all")                 # an imported table that is missing says so here, the one that converts too
    used = {k.video_source for k in ed.takes} | {ly["source"] for k in ed.takes for ly in k.layers or []}
    # A page and a room are drawn by the build, in ordinary colour. A file that is not there has its own message, in the stage that reads it.
    recorded = [s for sid, s in ed.sources.items() if sid in used and s.kind in ("camera", "screen")]
    here = [s for s in recorded if s.path.is_file()]
    done = [converts(plain, s, s.tonemap == "on" or s.tonemap == "auto" and bool(marks_of(s.path).transfer)) for s in here]
    if said.get("conversion") and here == recorded and not any(done):
        kind = said["conversion"]
        raise ValueError(f"edit.json grade: a camada {kind['layerId']} converte a gravação {TYPE_NAMES[kind['type']]}, e nenhuma fonte do vídeo é "
                         "desse tipo. Tire a camada, ou marque a fonte com \"tonemap\": \"on\" se o arquivo não diz o que é.")


if __name__ == "__main__":             # the way to have the program ready without a new colour in any ad: the review asks for it (qc.match_takes)
    try:
        print(f"programa de cor pronto: {program()[0]}")
    except (OSError, RuntimeError, subprocess.SubprocessError) as problem:
        raise SystemExit(str(problem))
