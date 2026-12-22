"""clipforge.scene3d-approval v1: the validator against its fixtures, what still holds when a hash
changes, the record command (append only, literal phrase) and the delivery gate of the N7."""
import copy
import json
from pathlib import Path

import pytest

from scene3d.approval import __main__ as cli
from scene3d.approval import contract, gate, hashes

from .conftest import FIXTURES, load_json

VALID = sorted((FIXTURES / "approval" / "valid").glob("*.expected.json"))
INVALID = sorted((FIXTURES / "approval" / "invalid").glob("*.expected.json"))
PILOT = FIXTURES / "documents" / "valid" / "pilot-layer.json"
WORDS = FIXTURES / "edit" / "words.json"


def _doc(exp: Path) -> Path:
    return exp.with_name(exp.name.replace(".expected.json", ".json"))


@pytest.mark.parametrize("exp", VALID + INVALID, ids=lambda p: p.parent.name + "/" + p.name.split(".")[0])
def test_fixtures(exp):
    issues = contract.validate_approval(_doc(exp).read_bytes())
    assert {i.trio() for i in issues} == {tuple(x) for x in load_json(exp)["issues"]}, [i.line() for i in issues]


def test_duplicate_key_is_an_error():
    text = _doc(VALID[0]).read_text(encoding="utf-8").replace('"version": 1,', '"version": 1, "version": 1,', 1)
    assert any(i.severity == "error" for i in contract.validate_approval(text))


def _cur(take_hash="a" * 64, edit="c" * 64, corredor="b" * 64):
    return {"rack": {"room": "rack", "take": "R1", "takeHash": take_hash, "editTake": edit},
            "corredor": {"room": "corredor", "take": None, "takeHash": corredor, "editTake": edit}}


def test_status_holds_and_drops():
    data = load_json(FIXTURES / "approval" / "valid" / "take-and-piece.json")
    st = gate.status(data, _cur())
    assert st["deliverable"] and st["takes"]["rack"][0]["holds"]
    # the room changed (new asset, new recording...): the take approval and the piece drop by themselves
    st = gate.status(data, _cur(take_hash="d" * 64))
    assert not st["deliverable"] and not st["takes"]["rack"][0]["holds"]
    assert st["pieces"][0]["stale"] == ["rack"]
    # the take of the edit changed (times, line, caption)
    st = gate.status(data, _cur(edit="e" * 64))
    assert not st["deliverable"] and set(st["pieces"][0]["stale"]) == {"rack", "corredor"}
    # a room the piece never saw
    cur = _cur()
    cur["nova"] = {"room": "nova", "take": "R9", "takeHash": "f" * 64, "editTake": "c" * 64}
    assert not gate.status(data, cur)["deliverable"]


def test_edit_take_hash_follows_the_take_object(tmp_path):
    src = load_json(FIXTURES / "edit" / "edit.json")
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(src), encoding="utf-8")
    h1 = hashes.edit_take_hash(p, "R1")
    assert hashes.edit_take_hash(p, "R1") == h1 and hashes.edit_take_hash(p, "R2") != h1
    other = copy.deepcopy(src)
    other["takes"][0]["end"] = 4.3
    p.write_text(json.dumps(other), encoding="utf-8")
    assert hashes.edit_take_hash(p, "R1") != h1
    # another take changing does not touch R1
    other = copy.deepcopy(src)
    other["takes"][2]["text"] = "outra fala"
    p.write_text(json.dumps(other), encoding="utf-8")
    assert hashes.edit_take_hash(p, "R1") == h1
    with pytest.raises(ValueError):
        hashes.edit_take_hash(p, "R7")


def _pilot_copy(tmp_path) -> Path:
    data = load_json(PILOT)
    (tmp_path / "edit.json").write_bytes((FIXTURES / "edit" / "edit.json").read_bytes())
    data["timing"]["edit"] = "edit.json"
    doc = tmp_path / "scene.json"
    doc.write_text(json.dumps(data), encoding="utf-8")
    return doc


def test_record_appends_and_never_invents(tmp_path, context, monkeypatch):
    monkeypatch.setenv("CLIPFORGE_VA_CACHE_DIR", str(tmp_path / "va-cache"))
    monkeypatch.setattr(hashes, "validate_file", _with_library(context))
    doc = _pilot_copy(tmp_path)
    with pytest.raises(ValueError):
        cli.record(doc, "N4", "   ", take="R1", words=WORDS)
    with pytest.raises(ValueError):
        cli.record(doc, "N4", "ok", take="R9", words=WORDS)
    assert not contract.default_path(doc).exists()
    e1 = cli.record(doc, "N4", "frase de teste 1", take="R1", words=WORDS, at="2026-12-16T18:00:00-03:00")
    e2 = cli.record(doc, "N6", "frase de teste 2", piece=True, words=WORDS, at="2026-12-16T18:10:00-03:00")
    data = contract.load_approval(contract.default_path(doc))
    assert data["approvals"] == [e1, e2] and data["authorizesPublication"] is False
    assert e1["phrase"] == "frase de teste 1"            # stored literally
    # a level the piece does not take is refused before writing
    with pytest.raises(contract.ApprovalError):
        cli.record(doc, "N4", "frase", piece=True, words=WORDS, at="2026-12-16T18:20:00-03:00")
    assert len(contract.load_approval(contract.default_path(doc))["approvals"]) == 2


def test_synthetic_words_approve_and_deliver_nothing(tmp_path, context, monkeypatch):
    monkeypatch.setattr(hashes, "validate_file", _with_library(context))
    doc = _pilot_copy(tmp_path)
    spaced = tmp_path / "words.json"
    spaced.write_text(json.dumps({"synthetic": True, **json.loads(Path(WORDS).read_text(encoding="utf-8"))}), encoding="utf-8")
    with pytest.raises(ValueError, match="sintéticas"):
        cli.record(doc, "N6", "frase de teste", piece=True, words=spaced)
    assert not contract.default_path(doc).exists()
    data = {**_input(doc, "a" * 64), "words": {"path": str(spaced)}}
    assert gate.delivery_refusal(doc, data)[0] == "words.synthetic"
    data["words"]["path"] = str(WORDS)
    assert gate.delivery_refusal(doc, data)[0] == "approval.missing"


def _with_library(context):
    from scene3d.validate import document

    def validate_file(path, edit=None, library=None):
        return document.validate_file(path, edit=edit, library=context["library"])
    return validate_file


def _input(doc: Path, take_hash: str) -> dict:
    doc.write_text(json.dumps({"rooms": [{"id": "rack", "cast": [{"slot": "leon"}]}]}), encoding="utf-8")
    return {"document": {"path": str(doc)}, "edit": {"path": str((FIXTURES / "edit" / "edit.json").resolve())},
            "rooms": [{"id": "rack", "take": "R1", "takeHash": take_hash}]}


def test_delivery_gate(tmp_path):
    doc = tmp_path / "scene.json"
    data = _input(doc, "a" * 64)
    code, _ = gate.delivery_refusal(doc, data)
    assert code == "approval.missing"
    edit_take = hashes.edit_take_hash(Path(data["edit"]["path"]), "R1")
    approval = contract.empty(doc)
    approval["approvals"].append({"scope": "take", "room": "rack", "take": "R1", "level": "N4", "takeHash": "a" * 64,
                                  "editTake": edit_take, "phrase": "x", "at": "2026-12-16T18:00:00-03:00"})
    contract.default_path(doc).write_text(json.dumps(approval), encoding="utf-8")
    assert gate.delivery_refusal(doc, data)[0] == "approval.missing"      # a take approval is not the piece
    approval["approvals"].append({"scope": "piece", "level": "N6", "phrase": "y", "at": "2026-12-16T18:30:00-03:00",
                                  "takes": [{"room": "rack", "take": "R1", "takeHash": "a" * 64, "editTake": edit_take}]})
    contract.default_path(doc).write_text(json.dumps(approval), encoding="utf-8")
    assert gate.delivery_refusal(doc, data) is None
    code, msg = gate.delivery_refusal(doc, _input(doc, "b" * 64))
    assert code == "approval.stale" and "rack" in msg
    contract.default_path(doc).write_text("{", encoding="utf-8")
    assert gate.delivery_refusal(doc, data)[0] == "approval.invalid"


def test_cli_validate(tmp_path, capsys):
    assert cli.main(["validate", str(_doc(VALID[0]))]) == 0
    assert cli.main(["validate", str(_doc(INVALID[0]))]) == 1


def test_record_checks_the_render_the_user_saw(tmp_path, monkeypatch, context):
    """--render: a clean plate, another level, a room that changed and a partial render are refused,
    and nothing is written."""
    monkeypatch.setattr(hashes, "validate_file", _with_library(context))
    doc = _pilot_copy(tmp_path)
    cur = list(hashes.current(doc, words=WORDS).values())
    good = {"schema": cli.RESULT_SCHEMA, "version": 1, "profile": {"id": "N6"},
            "rooms": [{"id": c["room"], "take": c["take"], "takeHash": c["takeHash"]} for c in cur],
            "chunks": [{"room": c["room"]} for c in cur]}
    p = tmp_path / "scene-N6.json"
    kw = dict(piece=True, words=WORDS, at="2026-12-16T18:10:00-03:00", render=p)
    for change, text in (({"cleanPlate": True}, "prancha limpa"), ({"profile": {"id": "N3"}}, "nível"),
                         ({"rooms": [{**r, "takeHash": "0" * 64} for r in good["rooms"]]}, "mudou"),
                         ({"chunks": []}, "não mostra"), ({"schema": "outro"}, "manifesto")):
        p.write_text(json.dumps({**good, **change}), encoding="utf-8")
        with pytest.raises(ValueError, match=text):
            cli.record(doc, "N6", "frase de teste", **kw)
    assert not contract.default_path(doc).exists()
    p.write_text(json.dumps(good), encoding="utf-8")
    cli.record(doc, "N6", "frase de teste", **kw)
    assert len(contract.load_approval(contract.default_path(doc))["approvals"]) == 1
