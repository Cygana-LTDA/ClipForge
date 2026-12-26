"""One file says what edit.json accepts (cases-edit.json, with the examples of the Core), and adlib and the Core both read
it: a field or a refusal known by one side only fails here or in VerticalAdEditSharedCasesTests.cs."""
import ast
import copy
import json
import re
from pathlib import Path

import pytest

import adlib
import capstyle

EXAMPLES = Path(__file__).resolve().parents[3] / "backend" / "tests" / "ClipForge.Core.Tests" / "Fixtures" / "vertical-ad"
SHARED = json.loads((EXAMPLES / "cases-edit.json").read_text(encoding="utf-8"))
NOBODY = "nobodyUses"


def at(node, path: str):
    for step in filter(None, path.split(".")):
        node = node[int(step) if isinstance(node, list) else step]
    return node


def changed(case: dict) -> dict:
    """The document of the file without the paths of `remove` and with `set` ({path: value}) put in it."""
    doc = copy.deepcopy(SHARED["edit"])
    for path in case.get("remove", []):
        parent, _, name = path.rpartition(".")
        del at(doc, parent)[name]
    for path, value in case["set"].items():
        parent, _, name = path.rpartition(".")
        at(doc, parent)[name] = copy.deepcopy(value)
    return doc


@pytest.fixture
def load(monkeypatch, tmp_path):
    """load_edit of a document in memory. Thousands of them are read here, and the disk is what would take the time."""
    text = [""]
    monkeypatch.setattr(adlib.Path, "read_text", lambda self, **_: text[0])
    monkeypatch.setattr(adlib.Path, "resolve", lambda self, **_: self)

    def read(doc: dict) -> adlib.Edit:
        text[0] = json.dumps(doc)
        return adlib.load_edit(tmp_path / "edit.json")
    return read


def answer(load, doc: dict) -> str:
    """"" when the document is accepted, else the refusal."""
    try:
        load(doc)
        return ""
    except Exception as e:                 # a wrong type may stop a conversion too: float([]) is a refusal like any other
        return f"{type(e).__name__}: {e}"


def expect(load, doc: dict, case: dict) -> None:
    said = answer(load, doc)
    assert (said == "") == (case["valid"] or "laterAt" in case or "programLoads" in case), said
    if "laterAt" in case:                  # accepted here, refused by whoever places the instant
        ed = load(doc)
        for k in ed.takes:
            k.words = [{"text": w, "start": k.out, "end": k.out} for w in re.split(r"[\s|]+", k.text)]
        with pytest.raises(KeyError, match="unknown take|word not found"):
            adlib.resolve(ed, at(doc, case["laterAt"]))


def test_every_example_is_in_the_file():
    assert sorted(SHARED["examples"]) == sorted(p.name for p in EXAMPLES.glob("edit-*.json"))


DOCUMENTS = {name: json.loads((EXAMPLES / name).read_text(encoding="utf-8")) for name in SHARED["examples"]}


@pytest.mark.parametrize("name", DOCUMENTS)
def test_the_examples_are_worth_the_same_here(load, name):
    expect(load, DOCUMENTS[name], SHARED["examples"][name])


@pytest.mark.parametrize("case", SHARED["cases"], ids=lambda c: c["name"])
def test_the_cases_are_worth_the_same_here(load, case):
    expect(load, changed(case), case)


# Whatever adlib looks up in a document is written as a text in its source.
NAMES = sorted({n.value for module in (adlib, capstyle) for n in ast.walk(ast.parse(Path(module.__file__).read_text(encoding="utf-8")))
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and re.fullmatch(r"[A-Za-z]\w*", n.value)})


@pytest.mark.parametrize("place", SHARED["objects"], ids=lambda p: p["at"] or "document")
def test_each_object_takes_the_fields_of_the_file(load, place):
    """A field is known when the answer about it is not the one about a name nobody uses."""
    doc = changed(place)
    target = at(doc, place["at"])
    assert answer(load, doc) == ""

    def said(name, value):
        before = dict(target)
        target[name] = value
        try:
            return answer(load, doc)
        finally:
            target.clear()
            target.update(before)

    known = set()
    for value in ([{"?": 0}], 1):
        stranger = said(NOBODY, value)
        for name in NAMES:
            text = said(name, value)
            if text if not stranger else not text.startswith(stranger.replace(NOBODY, name)):
                known.add(name)
    assert sorted(known) == place["fields"]


def test_what_is_only_read_later_is_read_somewhere():
    source = "\n".join(p.read_text(encoding="utf-8") for p in (adlib.MODULE_DIR / "scripts").rglob("*.py"))
    asked = {name for place in SHARED["objects"] for name in place.get("later", [])}
    assert [name for name in sorted(asked) if not re.search(rf"[\"']{name}[\"']", source)] == []
