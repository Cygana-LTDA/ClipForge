"""scripts/retrato_modulos.py: the portrait of the modules flags what changed, and never leaves a case out in silence. Leaves with it."""
import argparse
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
from retrato import caderno, enderecos, tarefas  # noqa: E402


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


# ------------------------------------------------------------------ the keys

def stamped(path: Path) -> list:
    info = path.stat()
    return [str(path), info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]


def key_of(book: caderno.Notebook, *values) -> str:
    with book.digests:
        return hashlib.sha256(json.dumps(values).encode()).hexdigest()


def test_a_key_is_the_same_in_any_folder_and_hour(tmp_path):
    keys = []
    for name, when in (("um", 1_000_000_000), ("dois", 2_000_000_000)):
        book = notebook(tmp_path, name)
        file = book.work / "placa.mp4"
        file.write_bytes(b"placa")
        os.utime(file, (when, when))
        keys.append(key_of(book, "base-v1", stamped(file), str(book.work / "sala")))
    assert keys[0] == keys[1]


@pytest.mark.parametrize("change", ["um campo a mais", "ordem trocada", "outro tamanho", "outro nome"])
def test_a_stamp_that_is_not_the_one_of_today_gives_another_key(tmp_path, change):
    book = notebook(tmp_path, "um")
    file = book.work / "placa.mp4"
    file.write_bytes(b"placa")
    stamp = stamped(file)
    right = key_of(book, stamp)
    if change == "um campo a mais":
        stamp += [1, 2]
    elif change == "ordem trocada":
        stamp[1], stamp[3] = stamp[3], stamp[1]
    elif change == "outro tamanho":
        file.write_bytes(b"placa maior")
        stamp = stamped(file)
    else:
        stamp = stamped(file.replace(file.with_name("outra.mp4")))
    assert key_of(book, stamp) != right


def test_the_folder_of_the_run_is_in_no_text(tmp_path, monkeypatch):
    """As a path, from the home folder, inside a JSON that is inside another, and in a stamp written in several lines."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    book = notebook(tmp_path, "um")
    file = book.work / "placa.mp4"
    file.write_bytes(b"placa")
    inside = json.dumps({"file": str(file)})            # text() puts it in a JSON again
    book.text("lugares", [str(file), "~/" + file.relative_to(tmp_path).as_posix(), inside, stamped(file)])
    text = book.cases["grupo/tarefa/lugares"]["text"]
    assert text.count("<pasta>/placa.mp4") == 4 and tmp_path.name not in text and str(file.stat().st_ino) not in text


def test_a_program_of_the_machine_is_its_name_wherever_it_is(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    keys = []
    for home in ("a", "b"):
        program = tmp_path / home / "ffmpeg.exe"
        program.parent.mkdir()
        program.write_bytes(home.encode())
        keys.append(key_of(notebook(tmp_path, f"caso-{home}"), "base", stamped(program)))
    assert keys[0] == keys[1]


def test_an_hour_inside_a_key_shows(tmp_path):
    book = notebook(tmp_path, "um")
    assert key_of(book, "2026-12-29T10:00:00Z") != key_of(book, "2026-12-29T11:00:00Z")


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
