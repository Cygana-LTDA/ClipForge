"""One file says what edit.json accepts (cases-edit.json, with the examples of the Core), and adlib and the Core both read
it: a field or a refusal known by one side only fails here or in VerticalAdEditSharedCasesTests.cs."""
import ast
import copy
import json
import re
from pathlib import Path

import pytest

import ad_grade
import adlib
import capstyle
import edit_reads
import module_home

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
def load(monkeypatch):
    """load_edit of a document in memory. Thousands of them are read here, and the disk is what would take the time."""
    text = [""]
    monkeypatch.setattr(adlib.Path, "read_text", lambda self, **_: text[0])
    monkeypatch.setattr(adlib.Path, "resolve", lambda self, **_: self)

    def read(doc: dict) -> adlib.Edit:
        text[0] = json.dumps(doc)
        return adlib.load_edit(EXAMPLES / "edit.json")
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
    assert (said == "") == (case["valid"] or "laterAt" in case), said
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


# Whatever the rules look up in a document is written as a text in their source.
NAMES = sorted({n.value for module in (ad_grade, adlib, capstyle) for n in ast.walk(ast.parse(Path(module.__file__).read_text(encoding="utf-8")))
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and re.fullmatch(r"[A-Za-z]\w*", n.value)})


@pytest.mark.parametrize("place", SHARED["objects"], ids=lambda p: p["at"] or "document")
def test_each_object_takes_the_fields_of_the_file(load, place):
    """A field is known when the answer about it is not the one about a name nobody uses."""
    doc = changed(place)
    target = at(doc, place["at"])
    assert answer(load, doc) == ""

    def said(names, value):
        before = dict(target)
        target.update(dict.fromkeys(names, value))
        try:
            return answer(load, doc)
        finally:
            target.clear()
            target.update(before)

    def strangers(names, value):
        text = said(names, value)
        return text.startswith(stranger.replace(NOBODY, ", ".join(names))) if stranger else not text

    known = set()
    for value in ([{"?": 0}], 1):
        stranger = said([NOBODY], value)
        # Most names are strangers, and are asked together first. One that is there already is asked alone, because the group would change it,
        # and so is every name where the refusal does not say which it refuses: a stranger would hide the known one beside it.
        size = 16 if not stranger or NOBODY in stranger else 1
        new = [name for name in NAMES if name not in known and name not in target]
        groups = [some for i in range(0, len(new), size) if not strangers(some := new[i:i + size], value)]
        known.update(name for name in [*sum(groups, []), *(set(NAMES) & set(target) - known)] if not strangers([name], value))
    assert sorted(known) == place["fields"]


@pytest.mark.parametrize("place", [p for p in SHARED["objects"] if "limits" in p], ids=lambda p: p["at"] or "document")
def test_each_field_goes_as_far_as_the_file_says(load, place):
    doc = changed(place)
    target = at(doc, place["at"])

    def said(name, value):
        before = dict(target)
        target[name] = value
        try:
            return re.sub(r"x{2,}|\d+(\.\d+)?", "#", answer(load, doc))        # the refusal without the value it repeats
        finally:
            target.clear()
            target.update(before)

    for name, limit in place["limits"].items():
        least, most = limit if isinstance(limit, list) else (None, limit)
        made = (lambda n: n) if isinstance(limit, list) else (lambda n: "x" * n)
        usual = most // 2 if least is None else (least + most) // 2 or (least + most) / 2
        # Alone, a value may be refused for another reason (an end before the start), and so is an ordinary one.
        assert said(name, made(most)) == said(name, made(usual)), f"{name}: {most} é aceito pelo aplicativo"
        assert said(name, made(most + 1)), f"{name}: passou de {most}"
        if least is not None:
            assert said(name, least - 1), f"{name}: menor que {least}"


# ---- a field only the program reads
FREE = {place["at"].replace(".0", "#"): set() for place in SHARED["objects"]}
for one in SHARED["objects"]:
    FREE[one["at"].replace(".0", "#")] |= {*one["fields"], *one.get("later", [])}


def strangers(reads) -> list[str]:
    return sorted({f"{place or 'document'}.{name} ({module}.py)" for place, name, module in reads if name not in FREE[place]})


def test_what_the_program_reads_is_in_the_file():
    """A group that takes free names refuses none, so asking adlib about a new field says nothing: the source that reads it does."""
    # `mix` goes to the sound module as it is, and the numbers are read there
    mixes = module_home.MODULE_DIR.parent / "audio" / "editar" / "mistura_ffmpeg.py"
    reads = edit_reads.fields_read(module_home.MODULE_DIR / "scripts", {"mistura_ffmpeg": mixes.read_text(encoding="utf-8")})
    assert strangers(reads) == [], "o programa lê campo que os exemplos não têm: ponha em `later` de cases-edit.json e no VerticalAdEditContract.cs"
    read, later = {name for _, name, _ in reads}, {name for place in SHARED["objects"] for name in place.get("later", [])}
    # `license` of the music is a rule of the application, and whoever delivers the ad reads it in the catalogue
    assert sorted(later - read - {"license"}) == [], "ninguém lê este campo: tire de `later`"


@pytest.mark.parametrize(("text", "found"), [
    ('def f(ed):\n    mix = ed.data.get("mix") or {}\n    return mix.get("novo", 1)', "mix.novo"),
    ('import adlib\ndef f(path):\n    ed = adlib.load_edit(path)\n    return g(dict(ed.data["music"]))\ndef g(m):\n    return m["novo"]', "music.novo"),
    ('def f(ed):\n    return [ev["novo"] for ev in ed.data.get("sfx", [])]', "sfx#.novo"),
    ('def f(ed):\n    for i, g in enumerate(ed.data["glitch"]):\n        if "novo" in g:\n            return i', "glitch#.novo"),
    ('def f(ed):\n    if (c := ed.data.get("cover")) and c.get("novo"):\n        return 1', "cover.novo"),
    ('def f(ed):\n    m = {**{}, **(ed.data.get("mix") or {})}\n    for k in ("lufs", "novo"):\n        m[k]', "mix.novo"),
    ('def f(ed):\n    d = ed.data\n    return d.get("novo")', "document.novo")])
def test_a_field_only_the_program_reads_is_seen(tmp_path, text, found):
    assert strangers(edit_reads.fields_read(tmp_path, {"novo": text})) == [f"{found} (novo.py)"]
