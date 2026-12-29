"""The pictures of the items: made once per stamp, in batches that can stop anywhere, and never invented."""
import hashlib
import json
import os
import time

import pytest

from library import __main__ as cli
from library import index, previews
from library.contract import item
from library.exporters import ALL as EXPORTERS
from library.exporters import Export
from library.paths import ROOT
from library.previews import Want


@pytest.fixture(autouse=True)
def own_index(tmp_path, monkeypatch):
    monkeypatch.setenv(index.ENV, str(tmp_path / "cache/index-teste.json"))


class Drawer:
    """A module whose command draws a small file per item and may stop in the middle."""
    MODULE, BATCH = "a", 2

    def __init__(self, **wants):
        self.asked, self.breaks, self.items = [], set(), {f"a/object/{k}": v for k, v in wants.items()}

    def wants(self, root):
        return dict(self.items)

    def draw(self, root, cards, out):
        self.asked.append(cards)
        for card in cards:
            if card in self.breaks:
                raise RuntimeError("parou no meio")
            path = out / "x.png"
            path.write_bytes(card.encode())
            yield card, path


def run(drawer, tmp_path, **options):
    return previews.run(tmp_path, [drawer], **options)


def test_only_what_changed_is_drawn_again(tmp_path):
    drawer = Drawer(um=Want("s1"), dois=Want("s2"), tres=Want("s3"))
    assert run(drawer, tmp_path).drawn == ["a/object/um", "a/object/dois", "a/object/tres"]
    assert drawer.asked == [["a/object/um", "a/object/dois"], ["a/object/tres"]]            # in batches
    drawer.asked.clear()
    assert run(drawer, tmp_path).kept == 3 and not drawer.asked
    drawer.items["a/object/dois"] = Want("s9")
    done = run(drawer, tmp_path)
    assert (done.drawn, done.kept) == (["a/object/dois"], 2)
    assert run(drawer, tmp_path, redo=True, ids=["a/object/um"]).drawn == ["a/object/um"]


def test_an_interrupted_run_goes_on_from_where_it_stopped(tmp_path):
    drawer = Drawer(um=Want("s1"), dois=Want("s2"), tres=Want("s3"))
    done = run(drawer, tmp_path, limit=1)
    assert (done.drawn, done.left) == (["a/object/um"], 2)
    drawer.breaks = {"a/object/tres"}
    done = run(drawer, tmp_path)
    assert done.drawn == ["a/object/dois"] and "parou no meio" in done.failed["a/object/tres"]
    assert previews.known(tmp_path)[1] == {"a/object/tres": done.failed["a/object/tres"]}
    drawer.breaks = set()
    assert run(drawer, tmp_path).drawn == ["a/object/tres"] and not previews.known(tmp_path)[1]


def test_a_failure_keeps_the_older_picture(tmp_path):
    drawer = Drawer(um=Want("s1"))
    run(drawer, tmp_path)
    drawer.items["a/object/um"], drawer.breaks = Want("s2"), {"a/object/um"}
    assert run(drawer, tmp_path).failed
    assert previews.known(tmp_path)[0]["a/object/um"].name == "s1.png"


def test_what_cannot_have_a_picture_says_why_and_is_not_asked(tmp_path):
    drawer = Drawer(um=Want(why="arquivo não instalado"))
    assert run(drawer, tmp_path).without == {"a/object/um": "arquivo não instalado"} and not drawer.asked
    del drawer.items["a/object/um"]
    run(drawer, tmp_path)
    assert previews.known(tmp_path) == ({}, {})                                              # an item that left takes its line with it


def test_an_equal_picture_of_another_checkout_is_used_and_an_old_one_nobody_names_goes(tmp_path):
    folder = previews.store(tmp_path) / "a"
    folder.mkdir(parents=True)
    for name in ("s1.png", "velha.png", "nova.png"):
        (folder / name).write_bytes(b"x")
    past = time.time() - 30 * 86400
    os.utime(folder / "velha.png", (past, past))
    os.utime(folder / "s1.png", (past, past))
    drawer = Drawer(um=Want("s1"))
    assert run(drawer, tmp_path).kept == 1 and not drawer.asked
    assert sorted(p.name for p in folder.iterdir()) == ["nova.png", "s1.png"]


def test_the_ready_ones_of_another_checkout_are_used_without_drawing_the_rest(tmp_path):
    folder = previews.store(tmp_path) / "a"
    folder.mkdir(parents=True)
    (folder / "s1.png").write_bytes(b"x")
    drawer = Drawer(um=Want("s1"), dois=Want("s2"))
    done = run(drawer, tmp_path, ready_only=True)
    assert (done.kept, done.drawn, done.left) == (1, [], 1) and not drawer.asked
    assert list(previews.known(tmp_path)[0]) == ["a/object/um"]


def test_the_picture_reaches_the_card_and_the_reason_reaches_the_sheet(tmp_path, monkeypatch):
    class Module:
        MODULE = "a"
        inputs = staticmethod(lambda root: [])
        export = staticmethod(lambda root: Export([item("a", "object", n, n, license="CC0-1.0") for n in ("um", "dois")]))

    drawer = Drawer(um=Want("s1"), dois=Want(why="não há arquivo"))
    run(drawer, tmp_path)
    library = index.load(tmp_path, [Module])
    cards = {c["title"]: c["preview"] for c in library.items}
    assert cards["um"].endswith("previews/a/s1.png") and cards["dois"] == "" and library.without == {"a/object/dois": "não há arquivo"}
    assert index.check(library, tmp_path) == {}
    monkeypatch.setattr(cli, "load", lambda: library)
    cli.main(["sheet", str(tmp_path / "folha.html")])
    assert "sem imagem: não há arquivo" in (tmp_path / "folha.html").read_text(encoding="utf-8")
    assert "s1.png" not in json.dumps(index._saved(index.index_path(tmp_path)))              # the saved index keeps what the module exported


def test_the_command_ends_in_one_only_when_a_picture_failed(tmp_path, monkeypatch, capsys):
    drawer = Drawer(um=Want("s1"), dois=Want(why="não há arquivo"))
    monkeypatch.setattr(previews, "ALL", (drawer,))
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    assert cli.main(["previews", "--dry-run"]) == 0 and "1 por fazer" in capsys.readouterr().out and not drawer.asked
    drawer.breaks = {"a/object/um"}
    assert cli.main(["previews"]) == 1 and "não desenhou: a/object/um: RuntimeError: parou no meio" in capsys.readouterr().out
    drawer.breaks = set()
    assert cli.main(["previews"]) == 0 and "sem imagem: a/object/dois: não há arquivo" in capsys.readouterr().out


def test_a_long_model_is_seen_from_its_long_side_and_what_lies_down_from_above():
    from types import SimpleNamespace as Asset

    from library.previews.scene3d import _view
    seen = {size: _view(Asset(kind="model", size=size)) for size in ((0.4, 1.1, 1.6), (0.5, 0.65, 0.9), (1.8, 0.7, 0.9), (0.2, 0.3, 0.01), None)}
    assert list(seen.values()) == ["lado", "frente", "frente", "cima", "frente"]
    assert _view(Asset(kind="material", size=None)) == "perto"


def test_the_page_that_moved_to_the_ad_keeps_the_stamp_of_its_pictures():
    """Its code, as the stamp reads it, is the one it had in library/previews/. Did you change what the page draws? Its pictures are made again
    anyway: delete MOVED and this test."""
    from library.previews import verticalad
    assert hashlib.sha256(verticalad._page(ROOT)).hexdigest() == "4f29765b9fb3c08973f0f1aed3dee4df63261c84789babed426959a30f5f15b2"


def test_every_drawer_knows_every_item_of_its_module_and_what_is_only_heard_has_none():
    """On the real repository, without drawing: an item no drawer answers for would stay without picture and without reason."""
    exporters = {e.MODULE: e for e in EXPORTERS}
    assert set(exporters) - {d.MODULE for d in previews.ALL} == {"voices", "tracks", "audio"}
    for drawer in previews.ALL:
        wants = drawer.wants(ROOT)
        cards = {c["id"] for c in exporters[drawer.MODULE].export(ROOT).items if drawer.MODULE != "brands" or not c["preview"]}
        assert set(wants) == cards, drawer.MODULE
        assert all(bool(w.stamp) != bool(w.why) for w in wants.values())
