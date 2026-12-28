"""Base rooms with variants (scene3d/rooms, `clipforge.scene3d-room` v1): the repository's rooms are valid
and give the documents they gave as starters, the variants resolve in a fixed order and refuse to fight,
and `scene3d.author new` writes an ordinary document plus the note of where its rooms came from."""
import copy
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from scene3d import author, rooms
from scene3d.author import __main__ as cli
from scene3d.author import revisions, starters
from scene3d.author.ops import AuthorError
from scene3d.builder import plan
from scene3d.library.catalog import load_library
from scene3d.lint import boxes, collision
from scene3d.validate.document import validate_document

FIX = Path(__file__).resolve().parents[1] / "fixtures"
EXAMPLE = FIX / "rooms" / f"bancada-exemplo{rooms.SUFFIX}"
CASES = json.loads((FIX / "rooms" / "invalid.json").read_text(encoding="utf-8"))["cases"]

# Documents the starters wrote before they became base rooms (21/12/2026): moving them changed nothing.
# A deliberate change to a base room changes its line here: the electric panel and the rubbish bag of
# sala-servidor went off the shelf (23/12/2026).
WRITTEN_BY_THE_STARTERS = {
    "servidor": ("2c264321c406f3df8f7c2f8946f49927326d800e74a05a94d44a379648d25aaf",
                 dict(look="sala-servidor-fria", rooms=["rack:sala-servidor:R1"], cast={"R1": "leon"})),
    "escritorio": ("bc5d40b19dbb14013949cd1dbaadb2684212774b5b4e866abad2292f0aacfcb6",
                   dict(look="escritorio-dia", rooms=["sala:escritorio-pequeno:R1"], cast={"R1": "leon"})),
    "tres-salas": ("858090b6c8c836b5e0c0b7639df5e188268bebc34cf11e9acdcfe00d18853f77",
                   dict(look="sala-servidor-fria", rig="dolly-lateral", cast={"R2": "leon"}, title="t",
                        rooms=["rack:sala-servidor:R1", "corredor:sala-servidor:1.5s", "escritorio:escritorio-pequeno:R2"])),
}


@pytest.fixture
def example() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


@pytest.fixture
def base(example) -> rooms.RoomBase:
    return rooms.RoomBase(example, rooms.content_sha256(example))


@pytest.fixture
def ws(tmp_path, monkeypatch):
    """A workspace with the fixture edit and a rooms folder with the repository's rooms and the example."""
    folder = tmp_path / "rooms"
    folder.mkdir()
    for p in [*rooms.ROOMS_DIR.glob(f"*{rooms.SUFFIX}"), EXAMPLE]:
        shutil.copyfile(p, folder / p.name)
    monkeypatch.setattr(rooms, "ROOMS_DIR", folder)
    shutil.copyfile(FIX / "edit" / "edit.json", tmp_path / "edit.json")
    return tmp_path


def _errors(issues) -> set:
    return {(i.code, i.path) for i in issues if i.severity == "error"}


@pytest.mark.parametrize("name", rooms.names())
def test_every_room_of_the_repository_is_valid(name):
    data, issues = rooms.validate_file(rooms.ROOMS_DIR / f"{name}{rooms.SUFFIX}")
    assert not _errors(issues), [i.line() for i in issues]


@pytest.mark.parametrize("name", WRITTEN_BY_THE_STARTERS)
def test_a_base_room_writes_the_document_the_starter_wrote(tmp_path, name):
    want, options = WRITTEN_BY_THE_STARTERS[name]
    shutil.copyfile(FIX / "edit" / "edit.json", tmp_path / "edit.json")
    data = author.new_document(tmp_path / "edit.json", tmp_path / "scene.json", brand="pixel", **options)
    people = [p for r in data["rooms"] for p in r.get("cast", [])]
    assert people and all(p.pop("relight") is True for p in people), "a pessoa de uma cena nova acompanha a luz"
    assert hashlib.sha256(json.dumps(data, ensure_ascii=False).encode()).hexdigest() == want


def test_the_example_is_valid_and_warns_which_options_do_not_match():
    _, issues = rooms.validate_file(EXAMPLE)
    assert not _errors(issues), [i.line() for i in issues]
    assert [i.path for i in issues if i.code == "variant.conflict"] == ["/variants/bancada/baguncada"]


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_invalid_rooms(example, case):
    for ptr, value in case["ops"].items():
        *parents, last = ptr.strip("/").split("/")
        node = example
        for k in parents:
            node = node[int(k) if isinstance(node, list) else k]
        last = int(last) if isinstance(node, list) else last
        if value is None:
            del node[last]
        else:
            node[last] = value
    assert _errors(rooms.validate(example)) == {tuple(e) for e in case["errors"]}


def test_the_file_is_named_after_the_id(tmp_path):
    shutil.copyfile(EXAMPLE, tmp_path / f"outra{rooms.SUFFIX}")
    assert ("id.file_mismatch", "/id") in _errors(rooms.validate_file(tmp_path / f"outra{rooms.SUFFIX}")[1])


def test_variants_apply_in_the_order_of_the_set_names(base):
    a, mark = rooms.resolve(base, {"periodo": "noite", "bancada": "baguncada"}, {"destaque": "ceramic_vase_01"})
    b, _ = rooms.resolve(base, {"bancada": "baguncada", "periodo": "noite"}, {"destaque": "ceramic_vase_01"})
    assert a == b and mark == [0.0, 0.0, -1.6] and "mark" not in a
    assert [p["id"] for p in a["props"]] == ["mesa", "caixa", "cabos-soltos", "destaque"]
    assert a["props"][1]["at"] == pytest.approx([-1.2, 0.0, -3.0]) and a["props"][1]["rotation"] == 15
    assert a["props"][3] == {"id": "destaque", "asset": "ceramic_vase_01", "at": [0.5, 0.78, -2.8], "rotation": 20}
    assert [x["preset"] for x in a["lights"]] == ["luz-pratica-teto", "luz-de-tela"]
    untouched, _ = rooms.resolve(base)
    assert [p["id"] for p in untouched["props"]] == ["mesa", "caixa"]


def _with(base, **sets) -> rooms.RoomBase:
    data = copy.deepcopy(base.data)
    data["variants"] = sets
    return rooms.RoomBase(data, "")


@pytest.mark.parametrize("a, b, clash", [
    # the same field; the item and one of its fields; an item both create
    ([{"op": "move", "prop": "caixa", "by": [0.1, 0, 0]}], [{"op": "set", "path": "props/caixa/at", "value": [0, 0, -3]}], "props/caixa/at"),
    ([{"op": "remove", "prop": "caixa"}], [{"op": "set", "path": "props/caixa/rotation", "value": 5}], "props/caixa"),
    ([{"op": "add", "prop": {"id": "x", "asset": "trashbag", "at": [0, 0, -1]}}],
     [{"op": "add", "prop": {"id": "x", "asset": "wall_clock", "at": [0, 2, -3.4]}}], "props/x"),
    # one hangs a prop on what the other takes away; one supposes what the other changes
    ([{"op": "remove", "prop": "mesa"}], [{"op": "add", "prop": {"id": "y", "asset": "ceramic_vase_01", "parent": "mesa"}}], "props/mesa"),
    ([{"op": "test", "path": "lights/teto/preset", "value": "teto-fluorescente"}],
     [{"op": "set", "path": "lights/teto/preset", "value": "luz-pratica-teto"}], "lights/teto/preset"),
    # different fields of one item, and an object added over a table that only moves, go together
    ([{"op": "move", "prop": "caixa", "by": [0.1, 0, 0]}], [{"op": "set", "path": "props/caixa/scale", "value": 1.1}], None),
    ([{"op": "move", "prop": "mesa", "by": [0.1, 0, 0]}], [{"op": "add", "prop": {"id": "y", "asset": "ceramic_vase_01", "parent": "mesa"}}], None),
])
def test_two_options_that_touch_the_same_thing_are_an_error(base, a, b, clash):
    room = _with(base, um={"sim": a}, outro={"sim": b})
    chosen = {"um": "sim", "outro": "sim"}
    if clash is None:
        rooms.resolve(room, chosen)
    else:
        with pytest.raises(AuthorError, match=f"mexem nos dois em {clash}:"):
            rooms.resolve(room, chosen)
        rooms.resolve(room, {"um": "sim"})       # alone, each one is fine


def test_unknown_choices_are_errors(base):
    for args, text in ((({"clima": "chuva"},), "não tem o conjunto"), (({"periodo": "tarde"},), "a opção não existe"),
                       (({}, {"vitrine": "wall_clock"}), "não tem o lugar")):
        with pytest.raises(AuthorError, match=text):
            rooms.resolve(base, *args)


def _new(ws: Path, *more: str, brand: str = "shiva-labs", room: str = "bancada:@bancada-exemplo:R1") -> int:
    return cli.main(["new", "--edit", str(ws / "edit.json"), "--out", str(ws / "cena" / "scene.json"), "--brand", brand,
                     "--look", "escritorio-noite", "--room", room, "--cast", "R1=leon", *more])


def test_new_writes_an_ordinary_document_and_says_where_the_room_came_from(ws, capsys):
    assert _new(ws, "--variant", "periodo=noite", "--variant", "bancada/bancada=baguncada",
                "--hero", "destaque=ceramic_vase_01") == 0
    out = ws / "cena" / "scene.json"
    data = json.loads(out.read_text(encoding="utf-8"))
    assert validate_document(data, doc_path=out).valid
    assert "bancada-exemplo" not in out.read_text(encoding="utf-8")          # a copy, not a reference
    assert data["rooms"][0]["kit"] == "escritorio-pequeno" and data["rooms"][0]["cast"][0]["mark"] == [0.0, 0.0, -1.6]
    [entry] = revisions.read_origin(out)
    [room] = entry["rooms"]
    assert room == {"room": "bancada", "base": "bancada-exemplo", "sha256": rooms.load("bancada-exemplo", ws / "rooms").sha256,
                    "variants": {"bancada": "baguncada", "periodo": "noite"}, "places": {"destaque": "ceramic_vase_01"}}
    assert entry["documentSha256"] == hashlib.sha256(out.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    capsys.readouterr()
    assert cli.main(["revisions", "--document", str(out)]) == 0
    assert "sala-base bancada-exemplo" in capsys.readouterr().out


def test_new_refuses_and_writes_nothing(ws, capsys):
    for more, kw, text in (
        (["--variant", "arrumacao=sem-caixa", "--variant", "bancada=baguncada"], {}, "mexem nos dois em props/caixa"),
        (["--variant", "clima=chuva"], {}, "nenhuma sala-base tem"),
        (["--variant", "cozinha/periodo=noite"], {}, "não tem a sala"),
        (["--variant", "periodo=noite", "--variant", "periodo=dia"], {}, "repetido"),
        ([], {"brand": "pixel"}, "é da marca shiva-labs"),
        ([], {"room": "bancada:@nao-ha:R1"}, "não existe"),
        ([], {"room": "bancada:cozinha:R1"}, "não tem sala inicial"),
    ):
        assert _new(ws, *more, **kw) == 2
        assert text in capsys.readouterr().err
    assert not (ws / "cena").exists()


@pytest.mark.parametrize("what", ["chaleira", "carpet016"])       # nobody's name, and a material of the catalog
def test_an_object_that_does_not_exist_says_which_ones_fit_the_place(ws, capsys, what):
    assert _new(ws, "--hero", f"destaque={what}", room="bancada:@bancada-tecnica:R1") == 2
    err = capsys.readouterr().err
    assert f"destaque={what}: o objeto não existe" in err and not (ws / "cena").exists()
    fits = err.partition("cabem: ")[2].splitlines()[0].split(", ")
    assert "vintage_electric_kettle" in fits and "nobreak-torre" in fits
    assert "sofa_01" not in fits and "carpet016" not in fits      # wider than the bench; not an object
    rooms.resolve(rooms.load("bancada-tecnica"), {}, {"destaque": fits[-1]})


def test_the_content_hash_does_not_depend_on_the_line_ends(tmp_path):
    raw = EXAMPLE.read_bytes().replace(b"\r\n", b"\n")
    (tmp_path / EXAMPLE.name).write_bytes(raw.replace(b"\n", b"\r\n"))
    assert rooms.load("bancada-exemplo", tmp_path).sha256 == rooms.load("bancada-exemplo", FIX / "rooms").sha256


def test_a_title_is_checked_and_changes_neither_the_hash_nor_the_scene(example):
    named = {**example, "title": "Bancada técnica"}
    assert not _errors(rooms.validate(named)) and rooms.content_sha256(named) == rooms.content_sha256({k: v for k, v in example.items() if k != "title"})
    assert rooms.resolve(rooms.RoomBase(named, "")) == rooms.resolve(rooms.RoomBase(example, ""))
    for bad in ("", "  ", "x" * 61, 3, None):
        assert ("type.invalid", "/title") in _errors(rooms.validate({**example, "title": bad}))


def test_the_rooms_command_lists_what_can_be_chosen(ws, capsys):
    assert cli.main(["rooms"]) == 0
    out = capsys.readouterr().out
    assert "@bancada-exemplo: kit escritorio-pequeno, marca shiva-labs; lugares: destaque; periodo: dia, noite" in out
    bad = ws / f"ruim{rooms.SUFFIX}"
    bad.write_text("{}", encoding="utf-8")
    assert cli.main(["rooms", "--file", str(bad)]) == 2


# ---------------------------------------------------------------- the technical bench

BENCH_OPTIONS = ("fundo", "lado")


def _bench(option: str, heroes: dict | None = None) -> tuple[dict, list]:
    return rooms.resolve(rooms.load("bancada-tecnica"), {"bancada": option}, heroes)


def _bench_scene(tmp_path, option: str, heroes=()):
    shutil.copyfile(FIX / "edit" / "edit.json", tmp_path / "edit.json")
    data, _ = author.compose_document(tmp_path / "edit.json", tmp_path / "scene.json", brand="shiva-labs", look="escritorio-dia",
                                      rooms=["oficina:@bancada-tecnica:R1"], cast={"R1": "pessoa"},
                                      variants=[f"bancada={option}"], heroes=heroes)
    result = validate_document(data, doc_path=tmp_path / "scene.json")
    assert result.valid, [i.line() for i in result.issues]
    return result.resolved


@pytest.mark.parametrize("option", BENCH_OPTIONS)
def test_the_bench_has_no_box_warning_and_no_rule_reaches_the_document(tmp_path, option):
    scene = _bench_scene(tmp_path, option, ["destaque=ceramic_vase_01"])
    room = scene.rooms[0]
    assert "position" not in json.dumps(room.data)
    assert [(f.code, f.prop, f.detail) for f in collision.room_findings(scene, room)] == []


def test_what_is_on_the_bench_goes_with_it_to_the_other_wall():
    on_bench = [{p["id"]: p["at"] for p in _bench(o)[0]["props"] if p.get("parent") == "bancada"} for o in BENCH_OPTIONS]
    assert on_bench[0] == on_bench[1] and {"gabinete", "lupa", "manta"} <= set(on_bench[0])


@pytest.mark.parametrize("option", BENCH_OPTIONS)
def test_the_clutter_of_the_kit_stays_off_the_tools(option):
    """The kit hangs its cork board where the draw says, without looking at what hangs above the floor. The
    room's `seed` was chosen so that it misses the panel with the look seed every new document gets (starters.SEED)."""
    room, mark = _bench(option)
    library = load_library()
    pls = {p.id: p for p in boxes.placements(room, library)}
    feet = [plan.footprint(p["at"], boxes.prop_size(p, library), float(p.get("rotation", 0.0)), 1.0)
            for p in room["props"] if "parent" not in p]
    feet.append((mark[0] - 0.45, mark[2] - 0.45, mark[0] + 0.45, mark[2] + 0.45))
    layout = plan.wear_layout(rooms.load("bancada-tecnica").data["kit"], room["size"], feet, starters.SEED, plan.draw_key(room, "qualquer-id"))
    x0 = min(c[0] for c in boxes.corners(pls["painel"]))
    if option == "fundo":
        assert layout["board"]["x"] + 0.45 < x0
    else:       # the panel is on the side wall: the board only has to miss the case at the end of the bench
        assert layout["board"]["x"] + 0.45 < min(c[0] for c in boxes.corners(pls["gabinete"]))


def test_a_room_with_a_seed_keeps_its_clutter_under_any_name(tmp_path):
    room = _bench_scene(tmp_path, "fundo").rooms[0].data
    assert plan.draw_key(room, "a") == plan.draw_key(room, "b") == str(rooms.load("bancada-tecnica").data["seed"])


def test_the_table_of_kits(capsys):
    assert cli.main(["kits", "--json", "--brand", "shiva-labs"]) == 0
    entries = {e["id"]: e for e in json.loads(capsys.readouterr().out)}
    assert entries["bancada-tecnica"]["variants"] == {"bancada": list(BENCH_OPTIONS)}
    assert entries["bancada-tecnica"]["places"] == ["destaque"]
    assert set(entries["bancada-tecnica"]["about"]) == {"scenes", "fits", "background"}
    assert cli.main(["kits", "--brand", "pixel"]) == 0
    out = capsys.readouterr().out
    assert "@sala-servidor" in out and "bancada-tecnica" not in out        # a room of another brand is not offered
