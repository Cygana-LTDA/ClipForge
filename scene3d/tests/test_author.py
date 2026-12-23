"""The authoring commands of the Skill clipforge-scene3d (scene3d/author, F5): starters, words found by
their text, one change per room, numbered revisions, the difference, and the scene attached to the
ad's edit as a `scene3d` source. Pure Python; nothing renders."""
import json
import shutil
from pathlib import Path

import pytest

from scene3d import author
from scene3d.author import __main__ as cli
from scene3d import rooms
from scene3d.author import revisions
from scene3d.validate.document import validate_document
from scene3d.validate.issues import ValidationFailed

ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / "scene3d" / "pilots" / "pixel-escritorio"
FIX = ROOT / "scene3d" / "fixtures"


def _load(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8"))


@pytest.fixture
def pilot_ws(tmp_path):
    shutil.copyfile(PILOT / "edit.json", tmp_path / "edit.json")
    return tmp_path


def _new_pilot(ws: Path) -> Path:
    out = ws / "cena" / "scene.json"
    assert cli.main(["new", "--edit", str(ws / "edit.json"), "--out", str(out), "--brand", "pixel",
                     "--look", "sala-servidor-fria", "--room", "rack:sala-servidor:R1", "--cast", "R1=leon"]) == 0
    return out


def test_every_starter_is_a_valid_room(tmp_path):
    """Each kit's base room, alone and in the dolly, validates against the fixture edit (registry + catalog)."""
    shutil.copyfile(FIX / "edit" / "edit.json", tmp_path / "edit.json")
    for kit in rooms.names():
        brand = rooms.load(kit).data.get("brand", "pixel")          # a room of one brand only serves it
        data = author.new_document(tmp_path / "edit.json", tmp_path / "scene.json", brand=brand,
                                   look="escritorio-dia", rooms=[f"sala:{kit}:R1"], cast={"R1": "leon"})
        res = validate_document(data, doc_path=tmp_path / "scene.json")
        assert res.valid, [i.line() for i in res.issues]
    data = author.new_document(tmp_path / "edit.json", tmp_path / "scene.json", brand="pixel", look="sala-servidor-fria",
                               rooms=["rack:sala-servidor:R1", "corredor:sala-servidor:1.5s", "escritorio:escritorio-pequeno:R2"],
                               rig="dolly-lateral")
    assert data["timing"]["takes"] == ["R1", "B1", "R2"] and data["rooms"][1]["duration"] == 1.5
    res = validate_document(data, doc_path=tmp_path / "scene.json")
    assert res.valid, [i.line() for i in res.issues if i.severity == "error"]


def test_new_and_three_events_rebuild_the_pilot_scene(pilot_ws):
    """The Skill's commands reproduce the F2 pilot's hand-written room: the starter IS that room, but for the
    two props that went off the shelf in new rooms only (23/12/2026): the approved pilot keeps them where it had."""
    out = _new_pilot(pilot_ws)
    # the pilot's order: the ceiling light and the rack's LEDs flicker; on «para» and «Pixel» both
    # ceiling lights and the LEDs go off and come back
    steps = [("esbarra", "flicker", "teto-fluorescente"), ("esbarra", "flicker", "rack")]
    for word, do in (("para", "off"), ("Pixel", "on")):
        steps += [(word, do, target) for target in ("teto-fluorescente", "teto-rack", "rack")]
    for word, do, target in steps:
        assert cli.main(["event", "--document", str(out), "--room", "rack", "--do", do,
                         "--target", target, "--word", word]) == 0
    got, want = _load(out), _load(PILOT / "scene.json")
    assert got["timing"]["edit"] == "../edit.json"
    got["timing"]["edit"], got["title"] = want["timing"]["edit"], want["title"]
    # the pilot is older than `relight`, which only a new document gets
    assert got["rooms"][0]["cast"][0].pop("relight") is True and "relight" not in want["rooms"][0]["cast"][0]
    moved = {"quadro": ([-0.45, 1.25, -3.3], [-0.55, 1.25, -3.3]), "saco-lixo": ([-0.33, 0.0, -3.05], [-0.55, 0.0, -3.1])}
    for p in got["rooms"][0]["props"]:
        if p.get("id") in moved:
            new, approved = moved.pop(p["id"])
            assert p["at"] == new
            p["at"] = approved
    assert not moved and got == want
    assert [p.name for p in revisions.revisions(out)] == [f"scene.r{n:03d}.json" for n in range(1, len(steps) + 1)]


def test_words_are_found_by_their_text_never_guessed():
    text = "Segunda-feira, nove da manhã.|Alguém *esbarra no rack…|e o *rack cai"
    assert author.word_index(text, "MANHA") == 3
    assert author.word_index(text, "segunda-feira") == 0
    assert author.word_index(text, "rack", nth=2) == 10
    with pytest.raises(author.AuthorError, match="aparece 2 vezes"):
        author.word_index(text, "rack")
    with pytest.raises(author.AuthorError, match="não está no texto"):
        author.word_index(text, "servidor")
    with pytest.raises(author.AuthorError, match="--nth 3"):
        author.word_index(text, "rack", nth=3)


def test_an_event_needs_a_word_of_the_take_or_seconds_in_a_silent_room(pilot_ws):
    out = _new_pilot(pilot_ws)
    data = _load(out)
    with pytest.raises(author.AuthorError, match="--word"):
        author.add_event(data, out, "rack", "flicker", target="teto-fluorescente")
    with pytest.raises(author.AuthorError, match="não tem a sala"):
        author.add_event(data, out, "corredor", "flicker", target="teto-fluorescente", word="rack")
    timed = author.add_event(data, out, "rack", "blackout", at=2.0)
    assert timed["rooms"][0]["events"] == [{"at": 2.0, "do": "blackout"}] and "events" not in data["rooms"][0]


def test_set_changes_one_room_and_refuses_what_would_break_history(pilot_ws):
    out = _new_pilot(pilot_ws)
    data = _load(out)
    moved = author.set_field(data, "props/quadro/at", [-0.5, 1.25, -3.3], room="rack")
    assert moved["rooms"][0]["props"][1]["at"] == [-0.5, 1.25, -3.3] and data["rooms"][0]["props"][1]["at"] != [-0.5, 1.25, -3.3]
    assert author.set_field(data, "/cast/leon/mark", [0.2, 0.0, -1.5], room="rack")["rooms"][0]["cast"][0]["mark"] == [0.2, 0.0, -1.5]
    assert "props" not in author.set_field(data, "/props", None, room="rack", remove=True)["rooms"][0]
    assert author.set_field(data, "/camera/focal", 30)["camera"]["focal"] == 30
    with pytest.raises(author.AuthorError, match="id da sala"):
        author.set_field(data, "/id", "outro", room="rack")
    with pytest.raises(author.AuthorError, match="--room"):
        author.set_field(data, "/rooms/0/size", [3, 3, 3])
    with pytest.raises(author.AuthorError, match="nenhum item"):
        author.set_field(data, "/props/cadeira/at", [0, 0, 0], room="rack")
    # an invalid change is refused by the validator and nothing is written
    before = out.read_text(encoding="utf-8")
    assert cli.main(["set", "--document", str(out), "--room", "rack", "--path", "size", "--value", "[30, 3.4, 2.8]"]) == 2
    assert out.read_text(encoding="utf-8") == before and not revisions.revisions(out)
    assert cli.main(["set", "--document", str(out), "--room", "rack", "--path", "size", "--value", "[3.8, 3.4, 2.8]"]) == 0
    assert _load(out)["rooms"][0]["size"] == [3.8, 3.4, 2.8] and len(revisions.revisions(out)) == 1


def test_revisions_are_numbered_kept_and_never_overwritten(tmp_path):
    p = tmp_path / "scene.json"
    assert revisions.write_revision(p, {"a": 1}) is None
    assert revisions.write_revision(p, {"a": 1}) is None                      # unchanged: no revision
    r1 = revisions.write_revision(p, {"a": 2})
    r2 = revisions.write_revision(p, {"a": 3})
    assert [r1.name, r2.name] == ["scene.r001.json", "scene.r002.json"]
    assert _load(r1) == {"a": 1} and _load(r2) == {"a": 2} and _load(p) == {"a": 3}
    assert not list(tmp_path.rglob("*.tmp"))


def test_the_difference_names_rooms_and_items_by_id():
    a = {"rooms": [{"id": "rack", "size": [1, 2, 3], "props": [{"id": "mesa", "at": [0, 0, 0]}]}]}
    b = {"rooms": [{"id": "rack", "size": [1, 2, 4], "props": [{"id": "mesa", "at": [1, 0, 0]}, {"id": "caixa"}]}]}
    lines = revisions.format_diff(revisions.diff(a, b))
    assert lines == ["~ /rooms/rack/size: [1, 2, 3] -> [1, 2, 4]", "~ /rooms/rack/props/mesa/at: [0, 0, 0] -> [1, 0, 0]",
                     '+ /rooms/rack/props/caixa: {"id": "caixa"}']
    assert revisions.format_diff(revisions.diff(a, a)) == ["(sem diferença)"]


def test_attach_puts_the_scene_in_the_edit_as_a_scene3d_source(pilot_ws):
    out = _new_pilot(pilot_ws)
    edit_path = pilot_ws / "edit.json"
    before = _load(edit_path)
    assert before["sources"]["SALA"]["kind"] == "screen"            # the F2 hand-declared room video
    assert cli.main(["attach", "--document", str(out), "--edit", str(edit_path), "--profile", "N6"]) == 0
    ed = _load(edit_path)
    assert ed["sources"]["SALA"] == {"kind": "scene3d", "document": "cena/scene.json", "profile": "N6"}
    r1 = next(t for t in ed["takes"] if t["id"] == "R1")
    assert r1["picture"] == {"source": "SALA", "start": 0.0}
    assert r1["frame"] == {"scale": 1.0, "cropX": 0, "cropY": 0} and r1["layers"] == before["takes"][0]["layers"]
    assert _load(revisions.revisions(edit_path)[0]) == before
    assert ed["overlay"] == before["overlay"] == {"timeline": "timeline.js"}      # an existing ad never gains overlay.color
    # the vertical ad reads it as its own contract
    from scene3d.person import adlink
    s = adlink.adlib().load_edit(edit_path).sources["SALA"]
    assert s.kind == "scene3d" and s.scene3d["document"] == out.resolve()
    # attaching again changes nothing and keeps no new revision
    assert cli.main(["attach", "--document", str(out), "--edit", str(edit_path), "--profile", "N6"]) == 0
    assert len(revisions.revisions(edit_path)) == 1


def test_attach_gives_every_covered_take_its_place_in_the_scene(tmp_path):
    shutil.copyfile(FIX / "edit" / "edit.json", tmp_path / "edit.json")
    out = tmp_path / "scene.json"
    data = author.new_document(tmp_path / "edit.json", out, brand="pixel", look="sala-servidor-fria",
                               rooms=["rack:sala-servidor:R1", "corredor:sala-servidor:1.5s", "escritorio:escritorio-pequeno:R2"],
                               rig="dolly-lateral")
    revisions.write_revision(out, data)
    ed, notes = author.attach(out, tmp_path / "edit.json", source="SALA", profile="N7")
    assert len(notes) == 1 and notes[0].startswith("sources.SALA substituída")     # the fixture's screen video
    starts = {t["id"]: t["picture"]["start"] for t in ed["takes"]}
    # R1 3.2 s (96 frames), B1 1.5 s (45), R2 from frame 141
    assert starts == {"R1": 0.0, "B1": 3.2, "R2": 4.7}
    assert ed["sources"]["SALA"]["profile"] == "N7"
    with pytest.raises(ValidationFailed):
        author.attach(FIX / "documents" / "invalid" / "asset-unknown.json", tmp_path / "edit.json")
