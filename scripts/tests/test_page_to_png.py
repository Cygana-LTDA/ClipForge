"""scripts/page_to_png.mjs: what it accepts, without opening the browser."""
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "page_to_png.mjs"


def node(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["node", *args], capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)


@pytest.mark.parametrize("args, message", [
    ([], "diga as páginas"),
    (["a.html"], "diga --out"),
    (["--out", "x", "https://example.com/a"], "só páginas deste computador"),
    (["--out", "x", "--size", "grande", "a.html"], "tamanho inválido"),
    (["--out", "x", "nao-existe.html"], "não existe"),
    (["--outra", "a.html"], "opção desconhecida"),
])
def test_refusals(args, message):
    done = node(str(SCRIPT), *args)
    assert done.returncode == 2 and message in done.stderr


def test_an_existing_file_is_never_overwritten(tmp_path):
    (tmp_path / "a.html").write_text("x", encoding="utf-8")
    (tmp_path / "a.png").write_bytes(b"minha")
    done = node(str(SCRIPT), "--out", str(tmp_path), str(tmp_path / "a.html"))
    assert done.returncode == 2 and "nada é sobrescrito" in done.stderr and (tmp_path / "a.png").read_bytes() == b"minha"


def test_the_sheet_names_each_picture_and_escapes_it():
    code = ("import(process.argv[1]).then(m => console.log(m.sheetHtml([{label: 'a<b', data: 'data:x'}, {label: 'c', data: 'data:y'}], 4, 200),"
            " JSON.stringify(m.source('http://localhost:5173/projeto/1'))))")
    done = node("-e", code, SCRIPT.as_uri())
    assert "repeat(2,200px)" in done.stdout and "a&#60;b" in done.stdout and '"label":"projeto-1"' in done.stdout, done.stderr
