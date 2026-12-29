"""scripts/retrato_modulos.py: the portrait of the modules flags what changed, and never leaves a case out in silence. Leaves with it."""
import argparse
import datetime
import hashlib
import json
import os
import sys
import types
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
import retrato_modulos as portrait  # noqa: E402
from retrato import caderno, chaves, enderecos, tarefas  # noqa: E402


@pytest.fixture
def imports(monkeypatch):
    """The code of these tests goes into sys.path and sys.modules, and out of them at the end."""
    before = set(sys.modules)
    monkeypatch.setattr(sys, "path", list(sys.path))
    yield
    for name in set(sys.modules) - before:
        del sys.modules[name]


def code_at(root: Path, table: dict, files: dict, renamed: dict | None = None) -> caderno.Code:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return caderno.Code(root, types.SimpleNamespace(PIECES=table, FILES={"molde": ("novo/molde.js", "velho/molde.js")}, RENAMED=renamed or {}))


def notebook(tmp_path: Path, name: str, reference: caderno.Notebook | None = None) -> caderno.Notebook:
    code = types.SimpleNamespace(root=REPO)
    work, folder = tmp_path / name / "trabalho", tmp_path / name / "retrato"
    work.mkdir(parents=True)
    return caderno.Notebook(code, "grupo/tarefa", folder, work, tmp_path / "entradas", reference and reference.cases, reference and reference.folder)


# ------------------------------------------------------------------ the addresses

def test_a_function_is_found_in_the_new_address_and_in_the_old_one(tmp_path, imports):
    code = code_at(tmp_path, {"peça": ("retrato_novo.onda", "retrato_velho:solta")},
                   {"retrato_novo/onda.py": "def nova(): return 1", "retrato_velho/solta.py": "def antiga(): return 2\ndef de_antes(): return 3"},
                   {"peça.antes": "de_antes"})
    new, old, renamed = code("peça", "nova", "antiga", "antes")
    assert (new(), old(), renamed()) == (1, 2, 3)
    assert code("peça").nova is new
    assert code.used["peça.nova"] == "retrato_novo.onda" and code.used["peça.antiga"] == "retrato_velho:solta"


def test_a_piece_in_no_address_is_an_error_and_not_a_case_left_out(tmp_path, imports):
    code = code_at(tmp_path, {"peça": ("nada.aqui", "retrato_velho:solta2")}, {"retrato_velho/solta2.py": "x = 1"})
    for ask in (lambda: code("peça", "sumiu"), lambda: code("peça").sumiu, lambda: code("outra", "x"), lambda: code.file("molde"), lambda: code.file("outro")):
        with pytest.raises(caderno.Missing):
            ask()


def test_an_address_that_exists_and_does_not_import_is_an_error(tmp_path, imports):
    code = code_at(tmp_path, {"peça": ("retrato_quebrado.a", "retrato_velho:solta3")}, {"retrato_quebrado/a.py": "import nao_existe_mesmo", "retrato_velho/solta3.py": "x = 1"})
    with pytest.raises(ImportError):
        code("peça", "x")


def test_a_module_of_another_folder_is_refused(tmp_path, imports, monkeypatch):
    """With --codigo, a module that came from this checkout would prove nothing about the other."""
    away = tmp_path / "outra"
    code_at(away, {}, {"retrato_igual.py": "x = 1"})
    monkeypatch.syspath_prepend(str(away))
    code = code_at(tmp_path / "raiz", {"peça": ("retrato_igual",)}, {"retrato_igual.py": "x = 2"})
    with pytest.raises(caderno.Missing, match="devia vir de"):
        code("peça", "x")


def test_every_piece_and_file_of_the_table_is_in_this_checkout():
    def there(address: str) -> bool:
        folder, _, module = address.rpartition(":")
        base = REPO / folder / module.replace(".", "/")
        return base.with_suffix(".py").is_file() or (base / "__init__.py").is_file()
    assert [p for p, addresses in enderecos.PIECES.items() if not any(map(there, addresses))] == []
    assert [f for f, paths in enderecos.FILES.items() if not any((REPO / p).exists() for p in paths)] == []


# ------------------------------------------------------------------ what the cleaning may not hide
# Each thing the portrait puts a name in the place of (Cleaner, Digests and the times of chaves.py) has here the changes it could hide.

def stamped(path: Path) -> list:
    info = path.stat()
    return [str(path.resolve()), info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]


def key_of(book: caderno.Notebook, *values, **how) -> str:
    with book.digests:
        return hashlib.sha256(json.dumps(values, **how).encode()).hexdigest()


@pytest.fixture
def plate(tmp_path):
    """(notebook, a file of the run)."""
    book = notebook(tmp_path, "um")
    file = book.work / "Placa.mp4"
    file.write_bytes(b"placa")
    return book, file


def test_a_key_is_the_same_in_any_folder_and_hour(tmp_path):
    keys = []
    for name, when in (("um", 1_000_000_000), ("dois", 2_000_000_000)):
        book = notebook(tmp_path, name)
        file = book.work / "placa.mp4"
        file.write_bytes(b"placa")
        os.utime(file, (when, when))
        keys.append(key_of(book, "base-v1", stamped(file), [*stamped(file), caderno.change_time(file)], str(book.work / "sala")))
    assert keys[0] == keys[1]


def test_the_change_time_is_the_one_the_cache_reads(tmp_path, imports):
    file = tmp_path / "a.txt"
    file.write_text("a", encoding="utf-8")
    cache = caderno.Code(REPO)("media_cache")
    assert caderno.change_time(file) == cache._change_time(file) is not None


STAMPS = {
    "barra normal": lambda f, s: [f.resolve().as_posix(), *s[1:]],
    "sem resolver": lambda f, s: [str(f.parent / ".." / f.parent.name / f.name), *s[1:]],
    "minúsculas": lambda f, s: [s[0].lower(), *s[1:]],
    "sem a pasta": lambda f, s: [f.name, *s[1:]],
    "um campo a mais": lambda f, s: [*s, 1, 2],
    "mudança que não é a do arquivo": lambda f, s: [*s, 1],
    "mudança sem valor": lambda f, s: [*s, None],
    "um campo a menos": lambda f, s: s[:-1],
    "ordem trocada": lambda f, s: [s[0], s[3], s[2], s[1], s[4]],
    "hora em segundos": lambda f, s: [*s[:4], s[4] // 10**9],
    "hora quebrada": lambda f, s: [*s[:4], s[4] / 10**9],
    "outro tamanho": lambda f, s: [*s[:3], s[3] + 1, s[4]],
    "números em texto": lambda f, s: [s[0], *map(str, s[1:])],
}


@pytest.mark.parametrize("change", STAMPS)
def test_a_stamp_written_another_way_is_another_key(plate, change):
    book, file = plate
    assert key_of(book, STAMPS[change](file, stamped(file))) != key_of(book, stamped(file))


@pytest.mark.parametrize("change", [c for c in STAMPS if c != "outro tamanho"])
def test_the_stamp_of_a_program_written_another_way_is_another_key(tmp_path, monkeypatch, change):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    program = tmp_path / "Programas" / "FFmpeg.exe"
    program.parent.mkdir()
    program.write_bytes(b"x")
    book = notebook(tmp_path, "um")
    assert key_of(book, STAMPS[change](program, stamped(program))) != key_of(book, stamped(program))


def test_the_bytes_and_the_name_of_a_file_are_in_its_stamp(plate):
    book, file = plate
    right = key_of(book, stamped(file))
    other = key_of(book, stamped(file.replace(file.with_name("outra.mp4"))))
    file.write_bytes(b"placa maior")
    assert len({right, other, key_of(book, stamped(file))}) == 3


def test_a_program_of_the_machine_is_its_name_wherever_it_is(tmp_path, monkeypatch):
    """What this does not see, on purpose: another version of the program, or another place of it. `confere` says when the version is another."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    keys = []
    for home, name in (("a", "ffmpeg.exe"), ("b", "ffmpeg.exe"), ("a", "ffprobe.exe")):
        program = tmp_path / home / name
        program.parent.mkdir(exist_ok=True)
        program.write_bytes(home.encode() * 9)
        keys.append(key_of(notebook(tmp_path, f"caso-{home}-{name}"), "base", stamped(program)))
    assert keys[0] == keys[1] != keys[2]


def ways(folder: Path) -> dict[str, str]:
    """The same folder, written in the ways a program could write it."""
    return {"como é": str(folder), "barra normal": folder.as_posix(), "barra dobrada": str(folder).replace("\\", "\\\\"), "minúsculas": str(folder).lower(),
            "prefixo longo": "\\\\?\\" + str(folder), "desde a pasta do usuário": "~/" + folder.relative_to(Path.home()).as_posix(), "barra no fim": str(folder) + "\\"}


@pytest.mark.skipif(os.name != "nt", reason="as barras são as do Windows")
@pytest.mark.parametrize("rest", ["", "obra/a.wav"])
def test_a_folder_written_another_way_is_another_key_and_another_text(tmp_path, monkeypatch, rest):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    book = notebook(tmp_path, "Um")
    keys, texts = {}, {}
    for name, way in ways(book.work / rest if rest else book.work).items():
        keys[name] = key_of(book, way)
        book.text(name, way)
        texts[name] = book.cases[f"grupo/tarefa/{name}"]["text"]
    assert len(set(keys.values())) == len(keys) == len(set(texts.values()))
    assert not any(tmp_path.name in text for name, text in texts.items() if name != "minúsculas")


def test_the_folder_of_the_run_is_in_no_text(tmp_path, monkeypatch):
    """As a path, from the home folder, inside a JSON that is inside another, and in a stamp written in several lines."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    book = notebook(tmp_path, "um")
    file = book.work / "placa.mp4"
    file.write_bytes(b"placa")
    inside = json.dumps({"file": str(file)})            # text() puts it in a JSON again
    book.text("lugares", [str(file), "~/" + file.relative_to(tmp_path).as_posix(), inside, stamped(file)])
    text = book.cases["grupo/tarefa/lugares"]["text"]
    assert text.count("<pasta") == 4 and tmp_path.name not in text and str(file.stat().st_ino) not in text


def said(book: caderno.Notebook, value) -> str:
    book.text(f"caso {len(book.cases)}", value)
    return [*book.cases.values()][-1]["text"]


def test_only_an_hour_of_this_run_is_replaced(tmp_path):
    book, now = notebook(tmp_path, "um"), datetime.datetime.now(datetime.UTC).replace(microsecond=250000)
    zulu = now.isoformat().replace("+00:00", "Z")
    away = now.astimezone(datetime.timezone(datetime.timedelta(hours=9, minutes=30)))
    whole = now.replace(microsecond=0)
    assert said(book, zulu) == said(book, zulu) == "<hora com fração Z>"
    kinds = {zulu, whole.isoformat().replace("+00:00", "Z"), now.astimezone().isoformat(), away.isoformat()}
    assert len({said(book, kind) for kind in kinds}) == 4
    for kept in ("2026-12-01T10:00:00Z", (now - datetime.timedelta(hours=1)).isoformat(), (now + datetime.timedelta(minutes=5)).isoformat(), zulu[:-1]):
        assert said(book, kept) == kept


def test_an_hour_inside_a_key_shows(tmp_path):
    book, now = notebook(tmp_path, "um"), datetime.datetime.now(datetime.UTC)
    assert key_of(book, now.isoformat()) != key_of(book, (now + datetime.timedelta(milliseconds=5)).isoformat())


def test_only_the_number_of_a_time_that_was_measured_is_replaced(tmp_path):
    """What this does not see, on purpose: how much it took."""
    book = notebook(tmp_path, "um")
    right = said(book, {"secondsPerFrame": 0.31, "frames": 5})
    assert right == said(book, {"secondsPerFrame": 0.4, "frames": 5})
    for other in ({"secondsPerFrame": "0.31", "frames": 5}, {"secondsPerFrame": None, "frames": 5}, {"secondsPerframe": 0.31, "frames": 5}, {"secondsPerFrame": -0.31, "frames": 5}, {"frames": 5}):
        assert said(book, other) != right
    assert said(book, "0.31 s/quadro") == said(book, "0,4 s/quadro") != said(book, "0.31 s / quadro")
    assert chaves.measured(1.5) == chaves.measured(2) == chaves.MEASURED
    assert [chaves.measured(v) for v in (None, "1.5", -1, True, 10**9)] == [None, "1.5", -1, True, 10**9]


HOW = {"acento escrito de outro jeito": {"ensure_ascii": False}, "separadores": {"separators": (",", ":")}, "ordem das chaves": {"sort_keys": True}, "em linhas": {"indent": 1}}


@pytest.mark.parametrize("change", HOW)
@pytest.mark.parametrize("swap", [None, {"conteúdo": "<caso próprio>"}], ids=["inteira", "com parte noutro caso"])
def test_a_key_made_of_the_same_values_in_another_text_is_flagged(tmp_path, change, swap):
    """The text of a key is shown in lines, to be read: what is compared is the sum of what the code wrote."""
    values, plain = {"nome": "ação", "a": 1}, {"ensure_ascii": True}
    if swap:
        values["b"] = "conteúdo"
        plain = {} if change == "acento escrito de outro jeito" else {"ensure_ascii": False}
        swap = {json.dumps("conteúdo", **plain).strip('"'): "<caso próprio>"} | ({"conteúdo": "<caso próprio>"} if change != "acento escrito de outro jeito" else {})
    old = notebook(tmp_path, "um")
    old.key("base", key_of(old, values, **plain), swap)
    same = notebook(tmp_path, "igual", old)
    same.key("base", key_of(same, values, **plain), swap)
    assert same.changed == {}
    new = notebook(tmp_path, "dois", old)
    new.key("base", key_of(new, values, **plain | HOW[change]), {"conteúdo": "<caso próprio>"} if swap else None)
    assert "grupo/tarefa/base" in new.changed


def test_a_swap_that_swaps_nothing_is_an_error(tmp_path):
    book = notebook(tmp_path, "um")
    with pytest.raises(RuntimeError, match="não tem o que devia ser trocado"):
        book.key("base", key_of(book, "x"), {"conteúdo": "<caso próprio>"})


def test_a_key_of_another_sum_or_of_bytes_that_are_no_text_is_refused(tmp_path):
    book = notebook(tmp_path, "um")
    with book.digests:
        parts = hashlib.sha256()
        parts.update(b"base")
        made = [hashlib.sha1(b"base").hexdigest(), parts.hexdigest(), hashlib.sha256("ação".encode("latin-1")).hexdigest(), hashlib.sha256("base".encode("utf-16")).hexdigest()]
    for value in made:
        with pytest.raises(RuntimeError, match="não vi de que texto"):
            book.key("base", value)


def test_the_end_of_line_of_a_file_shows(tmp_path):
    book, file = notebook(tmp_path, "um"), tmp_path / "a.txt"
    answers = []
    for end in (b"\n", b"\r\n"):
        file.write_bytes(b"um" + end)
        answers.append(said(book, caderno.written(file)))
    assert answers[0] != answers[1]


# ------------------------------------------------------------------ the browser

def png_of(path: Path, pixels: np.ndarray) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    return caderno.write_png(path, pixels)


def test_a_picture_of_the_browser_may_differ_up_to_the_tolerance_and_leaves_with_the_recorded_bytes(tmp_path):
    pixels = np.full((40, 30, 4), 200, np.uint8)
    old = notebook(tmp_path, "um")
    first = png_of(old.work / "o_0001.png", pixels)
    old.screen("o_0001", first)
    near, far = pixels.copy(), pixels.copy()
    near[0, 0, :3] = 190                                 # one pixel, 10 levels: 61 dB
    far[:4, :8, :3] = 90                                 # a letter: 24 dB
    new = notebook(tmp_path, "dois", old)
    drawn = png_of(new.work / "o_0001.png", near)
    assert drawn.read_bytes() != first.read_bytes()
    new.screen("o_0001", drawn)
    assert new.changed == {} and drawn.read_bytes() == first.read_bytes() and 45 < new.screens["grupo/tarefa/o_0001"] < 70
    new.screen("o_0001", png_of(new.work / "o_0001.png", far))              # drawn again, by the build in blocks
    assert "o mínimo é 45" in new.changed["grupo/tarefa/o_0001"]["says"]


def test_a_small_icon_that_is_lost_in_a_whole_frame_is_flagged(tmp_path):
    pixels = np.zeros((1920, 1080, 4), np.uint8)
    lost = pixels.copy()
    pixels[900:920, 500:520] = (228, 228, 228, 255)     # 20 px, 100 levels over the grey: 45.3 dB in the frame, and it would pass
    old = notebook(tmp_path, "um")
    old.screen("a", png_of(old.work / "a.png", pixels))
    new = notebook(tmp_path, "dois", old)
    new.screen("a", png_of(new.work / "a.png", lost))
    assert "o mínimo é 45" in new.changed["grupo/tarefa/a"]["says"]


@pytest.mark.parametrize("level", [0, 128, 255])
def test_a_card_that_disappears_is_flagged_in_any_colour(tmp_path, level):
    empty = np.zeros((256, 256, 4), np.uint8)
    card = empty.copy()
    card[64:192, 64:192] = (level, level, level, 255)
    old = notebook(tmp_path, "um")
    old.screen("a", png_of(old.work / "a.png", card))
    new = notebook(tmp_path, "dois", old)
    new.screen("a", png_of(new.work / "a.png", empty))
    assert "o mínimo é 45" in new.changed["grupo/tarefa/a"]["says"]


def test_a_picture_of_the_browser_of_another_size_or_kind_is_flagged(tmp_path):
    pixels = np.full((40, 30, 4), 255, np.uint8)
    old = notebook(tmp_path, "um")
    old.screen("a", png_of(old.work / "a.png", pixels))
    for name, other in (("sem alfa", pixels[..., :3]), ("menor", pixels[:20])):
        new = notebook(tmp_path, name, old)
        new.screen("a", png_of(new.work / "a.png", other))
        assert "grupo/tarefa/a" in new.changed


# ------------------------------------------------------------------ the sums

def test_a_key_that_was_not_seen_being_made_is_refused(tmp_path):
    with pytest.raises(RuntimeError, match="não vi de que texto"):
        notebook(tmp_path, "um").key("base", "0" * 64)


def test_the_digest_of_python_comes_back(tmp_path):
    before = hashlib.sha256
    key_of(notebook(tmp_path, "um"), 1)
    assert hashlib.sha256 is before


# ------------------------------------------------------------------ the cases

def test_one_field_more_in_a_key_is_flagged_by_name(tmp_path):
    old, new = notebook(tmp_path, "um"), None
    old.key("base", key_of(old, {"fps": 30}))
    new = notebook(tmp_path, "dois", old)
    new.key("base", key_of(new, {"fps": 30, "novo": 1}))
    assert "grupo/tarefa/base" in new.changed
    assert '"novo": 1' in (new.folder / "grupo/tarefa/base.agora.txt").read_text(encoding="utf-8")


def test_one_byte_of_one_pixel_is_flagged(tmp_path):
    picture = np.zeros((4, 5, 3), np.uint8)
    old = notebook(tmp_path, "um")
    old.image("quadro", picture)
    equal = notebook(tmp_path, "igual", old)
    equal.image("quadro", picture.copy())
    assert equal.changed == {} and equal.cases["grupo/tarefa/quadro"]["sha256"] == old.cases["grupo/tarefa/quadro"]["sha256"]
    picture[2, 3, 1] = 1
    new = notebook(tmp_path, "dois", old)
    new.image("quadro", picture)
    assert new.changed["grupo/tarefa/quadro"]["says"] == "1 de 60 valores; o primeiro em (2, 3, 1); a maior diferença é 1"


def test_two_cases_do_not_share_a_name_nor_a_file(tmp_path):
    book = notebook(tmp_path, "um")
    book.text("a", "x")
    with pytest.raises(RuntimeError, match="dois casos"):
        book.text("a", "x")
    book.image("um lado", np.zeros((1, 1)))
    with pytest.raises(RuntimeError, match="mesmo arquivo"):
        book.image("um_lado", np.zeros((1, 1)))


@pytest.mark.parametrize("cases, changed, errors, ok", [
    ({"a": 1, "b": 1}, {}, {}, True),
    ({"a": 1}, {}, {}, False),
    ({"a": 1, "b": 1, "c": 1}, {}, {}, False),
    ({"a": 1, "b": 2}, {"b": {"says": "x"}}, {}, False),
    ({"a": 1, "b": 1}, {}, {"grupo/tarefa": "caiu"}, False),
])
def test_a_case_missing_left_over_or_changed_fails(cases, changed, errors, ok):
    result = caderno.compare({"a": 1, "b": 1}, cases, changed, errors)
    assert result["ok"] is ok


def test_an_empty_portrait_proves_nothing():
    assert caderno.compare({}, {}, {}, {})["ok"] is False


# ------------------------------------------------------------------ the commands

def test_the_tasks_are_of_the_five_groups():
    groups = {name.split("/")[0] for name in tarefas.TASKS}
    assert groups - {"entradas"} == set(tarefas.GROUPS) == {"chaves", "pessoa", "cenario", "biblioteca", "carrossel"}
    assert all(any(name.startswith(task + "/") for task in tarefas.TASKS) for name in portrait.EXPECTED)


def test_a_portrait_is_never_recorded_again(tmp_path, monkeypatch):
    monkeypatch.setattr(portrait, "in_the_queue", lambda *_: pytest.fail("não devia rodar"))
    (tmp_path / caderno.INDEX).write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="não se regrava"):
        portrait.main(["grava", str(tmp_path)])


def recorded(folder: Path) -> Path:
    (folder / portrait.INPUTS).mkdir(parents=True)
    (folder / portrait.INPUTS / "voz.wav").write_bytes(b"voz")
    cases = {"chaves/pecas/a": {"kind": "text", "sha256": "1", "text": "a"}, "chaves/pecas/b": {"kind": "text", "sha256": "1", "text": "a"}}
    (folder / caderno.INDEX).write_text(json.dumps({"schema": portrait.SCHEMA, "versions": {}, "inputs": portrait.inputs_digest(folder / portrait.INPUTS),
                                                    "tasks": {"chaves/pecas": {"addresses": {}}}, "cases": cases}), encoding="utf-8")
    return folder


def check(folder: Path, monkeypatch, answer: dict, **more) -> int:
    monkeypatch.setattr(portrait, "versions", lambda _: dict.fromkeys(portrait.SAME_MACHINE))
    monkeypatch.setattr(portrait, "in_the_queue", lambda names, together, work: {n: {"cases": {}, "changed": {}, "error": None, "addresses": {}, **answer.get(n, {})} for n in names})
    return portrait.check(argparse.Namespace(pasta=str(folder), codigo=str(REPO), grupo="chaves", tarefa="pecas", juntas=1, diferencas=None, **more))


def test_the_check_ends_with_1_when_a_case_did_not_come(tmp_path, monkeypatch, capsys):
    folder = recorded(tmp_path / "r")
    both = {"chaves/pecas/a": {}, "chaves/pecas/b": {}}
    assert check(folder, monkeypatch, {"chaves/pecas": {"cases": both}}) == 0
    assert "TUDO IGUAL: 2 casos" in capsys.readouterr().out
    assert check(folder, monkeypatch, {"chaves/pecas": {"cases": {"chaves/pecas/a": {}}}}) == 1
    assert "FALTOU  chaves/pecas/b" in capsys.readouterr().out


def test_inputs_that_changed_stop_the_check(tmp_path, monkeypatch):
    folder = recorded(tmp_path / "r")
    (folder / portrait.INPUTS / "voz.wav").write_bytes(b"outra")
    with pytest.raises(SystemExit, match="entradas do retrato mudaram"):
        check(folder, monkeypatch, {})


def test_the_shell_does_not_change_what_is_recorded(tmp_path, monkeypatch):
    monkeypatch.setenv("CLIPFORGE_VA_X264", "outro")
    monkeypatch.setenv("CLIPFORGE_VA_CACHE_DIR", "o cache de verdade")
    env = portrait.child_env(tmp_path, "senha")
    assert "CLIPFORGE_VA_X264" not in env and env["CLIPFORGE_VA_CACHE_DIR"] == str(tmp_path / "cache")
    assert env["CLIPFORGE_SCHEDULER_HELD"] == "senha"
