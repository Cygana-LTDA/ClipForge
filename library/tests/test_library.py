"""The index, the check, the sheet and the command."""
import json
from types import SimpleNamespace

import pytest

from library import __main__ as cli
from library import index
from library.contract import item
from library.exporters import Export
from library.sheet import page

PNG = b"\x89PNG\r\n\x1a\nfake"


@pytest.fixture(autouse=True)
def own_index(tmp_path, monkeypatch):
    monkeypatch.setenv(index.ENV, str(tmp_path / "cache/index.json"))


def module(name, file, cards, notices=()):
    """A module whose catalogue is `file`; `made` counts the exports."""
    m = SimpleNamespace(MODULE=name, made=0, inputs=lambda root: [file])

    def export(root):
        m.made += 1
        return Export(list(cards), list(notices))
    m.export = export
    return m


def good(name="x", **fields):
    return item("a", "object", name, name, **{"license": "CC0-1.0", **fields})


def test_a_module_is_exported_again_only_when_its_catalogue_changes(tmp_path):
    file = tmp_path / "catalogo.json"
    m = module("a", file, [good()], ["falta x"])
    for _ in range(2):
        out = index.load(tmp_path, [m])
        assert (len(out.items), out.notices, m.made) == (1, ["falta x"], 1)
    file.write_text("apareceu")
    index.load(tmp_path, [m])
    assert m.made == 2
    index.index_path(tmp_path).write_text("{meio arqu")
    assert len(index.load(tmp_path, [m]).items) == 1 and m.made == 3
    assert [p.name for p in (tmp_path / "cache").iterdir()] == ["index.json"]


def test_a_broken_catalogue_does_not_hide_the_others_and_is_not_kept(tmp_path):
    def broken(root):
        raise ValueError("versão 2")
    bad = SimpleNamespace(MODULE="ruim", inputs=lambda root: [], export=broken)
    out = index.load(tmp_path, [bad, module("a", tmp_path / "c", [good()])])
    assert (out.failures, len(out.items)) == (["ruim: ValueError: versão 2"], 1)
    assert "ruim" not in json.loads(index.index_path(tmp_path).read_text(encoding="utf-8"))["modules"]


def test_the_check_names_each_problem(tmp_path):
    (tmp_path / "existe.txt").write_text("x")
    library = index.Library([good("bom", source="existe.txt"), good("site", source="https://example.com/x"), good("sem", license=""), good("dois"), good("dois"),
                             good("sumiu", source="nao/existe.py", preview="nao/existe.png"), {**good("errado"), "kind": "?"}], failures=["m: erro"])
    found = index.check(library, tmp_path)
    assert found == {
        "módulo que não pôde ser lido": ["m: erro"], "ficha fora do contrato": found["ficha fora do contrato"],
        "id repetido": ["a/object/dois (2 vezes)"], "sem licença": ["a/object/sem"],
        "caminho que não existe": ["a/object/sumiu: source nao/existe.py", "a/object/sumiu: preview nao/existe.png"]}
    assert len(found["ficha fora do contrato"]) == 1 and found["ficha fora do contrato"][0].startswith("a/object/errado: kind")
    assert [c["id"] for c in library.items].count("a/object/dois") == 1 and len(library.items) == 5
    assert index.check(index.Library([good()]), tmp_path) == {}


def test_the_sheet_carries_the_pictures_and_lists_what_has_none(tmp_path):
    (tmp_path / "a.png").write_bytes(PNG)
    html, bare = page([good("com", preview="a.png"), good("sem", summary="<b>x</b>"), good("sumiu", preview="b.png")], "Busca <1>", "", ["um aviso"], tmp_path)
    assert bare == ["a/object/sem", "a/object/sumiu"]
    assert html.count("<img ") == 1 and "data:image/png;base64," in html and str(tmp_path) not in html
    assert "3 itens: 1 com imagem, 2 ainda sem." in html and "um aviso" in html
    assert "&lt;b&gt;x" in html and "Busca &lt;1&gt;" in html and "width=device-width" in html


@pytest.fixture
def tiny(monkeypatch):
    library = index.Library([good("balcao", owner="livre", license="CC-BY-4.0"), item("a", "track", "noite", "Noite", version="1", owner="lotus"),
                             item("a", "track", "noite", "Noite", version="2", owner="lotus")], ["catálogo de trilhas não encontrado: Clips/x"])
    monkeypatch.setattr(cli, "load", lambda: library)
    return library


def test_the_command_filters_and_says_what_is_missing(tiny, capsys):
    assert cli.main(["search", "balcões"]) == 0
    out = capsys.readouterr()
    assert "a/object/balcao" in out.out and "Clips/x" in out.err and "1 de 1 itens" in out.err
    cli.main(["list", "--owner", "lotus", "--json"])
    assert [c["id"] for c in json.loads(capsys.readouterr().out)] == ["a/track/noite@2"]
    cli.main(["list", "--kind", "track", "--all-versions"])
    assert len(capsys.readouterr().out.splitlines()) == 2
    cli.main(["list", "--license", "cc-by"])
    assert capsys.readouterr().out.split() == ["a/object/balcao", "balcao"]
    assert cli.main(["search", "helicóptero"]) == 0 and "nada encontrado" in capsys.readouterr().out


def test_what_the_app_reads_is_ascii_and_keeps_paths_apart_from_the_cards(tiny, capsys):
    tiny.cards[0]["preview"], tiny.without = "library/__init__.py", {"a/track/noite@2": "não há"}
    assert cli.main(["app"]) == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert out.isascii() and [c["id"] for c in data["items"]] == ["a/object/balcao", "a/track/noite@2"] and data["kinds"]["track"]
    assert all(c["preview"] == "" for c in data["items"]) and data["pictures"]["a/object/balcao"].endswith("__init__.py")
    assert data["without"] == tiny.without and data["notices"] == tiny.notices
    for text, ids, notice in (("balcões", ["a/object/balcao"], False), ("de", [], True)):
        assert cli.main(["app", "--search", text]) == 0
        found = json.loads(capsys.readouterr().out)
        assert found["ids"] == ids and bool(found["notice"]) == notice


def test_the_check_ends_in_one_only_with_a_problem_and_a_missing_catalogue_is_none(tiny, capsys):
    assert cli.main(["check"]) == 1 and "sem licença (2)" in capsys.readouterr().out
    tiny.cards = tiny.cards[:1]
    assert cli.main(["check"]) == 0
    out = capsys.readouterr()
    assert "nada errado" in out.out and "aviso: catálogo de trilhas" in out.err


def test_the_sheet_command_never_overwrites(tiny, tmp_path, capsys):
    out = tmp_path / "nova/folha.html"
    assert cli.main(["sheet", str(out), "balcão"]) == 0
    assert "sem imagem: a/object/balcao" in capsys.readouterr().out and "Clips/x" in out.read_text(encoding="utf-8")
    for wrong in (["sheet", str(out)], ["sheet", str(tmp_path / "folha.png")], ["search", "de"]):
        with pytest.raises(SystemExit) as stop:
            cli.main(wrong)
        assert stop.value.code == 2
