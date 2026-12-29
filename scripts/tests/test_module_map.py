"""scripts/module_map.py: the page of the modules says all that scripts/boundaries.json says, no more, and shows when it is old.

That the list is right for the code of today, drawing included, is asked by test_boundaries.py, which already reads all of it."""
import copy
import json
import re
import sys
from html import unescape
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
import boundaries  # noqa: E402
import module_map  # noqa: E402

LISTED = json.loads(boundaries.LIST.read_text(encoding="utf-8"))
FILES = {
    "som/base/onda.py": "", "som/voz/fala.py": "", "video/junta.py": "import som\nfrom som.base import onda",
    "skills/guia/faz.py": "import som", "skills/guia/SKILL.md": "rode som/voz/fala.py",
}


def small() -> dict:
    """A list of three modules, for the small repository above."""
    look = {"icon": "M0 0", "what": "Faz uma coisa."}
    return {
        "modules": {
            "som": {**look, "name": "Som", "entries": [{"says": "Tudo.", "door": ["som"]}, {"says": "A voz.", "door": ["som/voz"]}],
                    "inside": [{"parts": [{"name": "Base", "what": "Mede.", "at": ["base"]}, {"name": "Voz", "what": "Fala.", "at": ["voz"]}]}]},
            "video": {**look, "name": "Vídeo", "inside": [{"parts": [{"name": "Junta", "what": "Junta.", "at": ["junta.py"]}]}]},
            "skills": {**look, "name": "Guias", "inside": [{"parts": [{"name": "Guia", "what": "Ensina.", "at": ["guia"]}]}]},
            "skills/guia": {"what": "x"},
        },
        "groups": [{"name": "Caminho", "at": [1, 2], "modules": ["video"]}, {"name": "Guias", "at": [2, 1], "modules": ["skills"]},
                   {"name": "De todos", "at": [3, 1], "modules": ["som"]}],
        "links": {"video -> som": {"why": "O vídeo mede o som."}, "skills/guia -> som": {"why": "O guia mede o som."}},
        "talks": {"skills -> som": {"why": "O guia manda falar.", "door": ["som/voz"], "seen": {"skills/guia/SKILL.md": "som/voz"}}},
        "circles": [], "resources": [], "csharp": {"uses": {}, "circles": []},
    }


def small_code(files: dict = FILES) -> boundaries.Code:
    return boundaries.Code({path: text for path, text in files.items() if path.endswith(".py")}, list(files))


def problems(listed: dict, files: dict = FILES) -> list[str]:
    code = small_code(files)
    return boundaries.problems(code, listed) + boundaries.drawing_problems(code, listed, read=files.__getitem__)


def page(listed: dict, code=None) -> str:
    return module_map.draw(code or small_code(), listed)


@pytest.fixture(scope="module")
def real() -> str:
    """The page of the real list. Who enters by which door comes from the code, which these tests do not read."""
    code = small_code({})
    code.links = {}
    return page(LISTED, code)


def test_the_small_list_of_these_tests_is_right():
    assert problems(small()) == []


def test_the_page_has_every_link_of_the_list_on_both_sides_and_no_other(real):
    listed = {**LISTED["links"], **LISTED["talks"]}
    expected = []
    for pair in listed:
        a, b = map(boundaries.balloon, pair.split(" -> "))
        expected += [(a, "dentro", pair)] if a == b else [(a, "usa", pair), (b, "usado", pair)]
    found = []
    for module, body in re.findall(r'<li class="modulo" data-modulo="([\w-]+)">(.*?)</article>', real, re.S):
        for side, section in re.findall(r'<section class="(\w+)">(.*?)</section>', body, re.S):
            for pair, why in re.findall(r'data-liga="([^"]+)">(.*?)</(?:p|li)>', section):
                found.append((module, side, unescape(pair)))
                assert unescape(why) == listed[unescape(pair)]["why"]
    assert sorted(found) == sorted(expected)


def test_each_pair_of_balloons_has_one_line_and_an_address_to_follow(real):
    pairs = {tuple(map(boundaries.balloon, pair.split(" -> "))) for pair in {**LISTED["links"], **LISTED["talks"]}}
    assert sorted(re.findall(r'data-de="([^"]+)" data-para="([^"]+)"', real)) == sorted(p for p in pairs if p[0] != p[1])
    assert set(re.findall(r'href="#(modulo-[^"]+)"', real)) == set(re.findall(r' id="(modulo-[^"]+)"', real)) \
        == {f"modulo-{m}" for m in LISTED["modules"] if "/" not in m}


def test_the_page_shows_every_part_and_every_guide(real):
    said = [part for rule in LISTED["modules"].values() for group in rule.get("inside", []) for part in group["parts"]]
    assert len(said) > 90 and all(f'<strong>{module_map.text(p["name"])}</strong> <span>{module_map.text(p["what"])}</span>' in real for p in said)


def test_a_line_never_passes_over_a_balloon_and_ends_on_the_edge_of_the_right_one():
    spots = [(row, column) for row in range(1, module_map.ROWS + 1) for column in range(1, module_map.COLUMNS + 1)]
    boxes = {spot: (*module_map.corner(spot), module_map.WIDE, module_map.HIGH) for spot in spots}

    def touches(point, box):
        x, y, wide, high = box
        return x <= point[0] <= x + wide and y <= point[1] <= y + high

    for a in spots:
        for b in spots:
            if a == b:
                continue
            points = module_map.route(a, b)
            assert touches(points[0], boxes[a]) and touches(points[-1], boxes[b]), (a, b)
            for (x1, y1), (x2, y2) in zip(points, points[1:]):
                assert x1 == x2 or y1 == y2, (a, b)
                for spot, (x, y, wide, high) in boxes.items():
                    over = min(x1, x2) < x + wide and max(x1, x2) > x and min(y1, y2) < y + high and max(y1, y2) > y
                    assert not over, f"a linha de {a} para {b} passa sobre {spot}"


def test_the_page_opens_alone(real):
    assert not re.search(r'https?://|@import|url\(|<link(?! rel="icon" href="data:,")|<script src|<img', real)
    assert str(REPO) not in real and str(REPO.as_posix()) not in real


@pytest.mark.parametrize("change", [
    lambda new: new["links"]["video -> som"].update(why="Outro motivo."),
    lambda new: new["links"].pop("skills/guia -> som"),
    lambda new: new["talks"].pop("skills -> som"),
    lambda new: new["modules"]["som"].update(name="Áudio"),
    lambda new: new["modules"]["som"]["inside"][0]["parts"][0].update(what="Outra frase."),
    lambda new: new["modules"]["som"]["entries"][0].update(says="Outra entrada."),
    lambda new: new["groups"][0].update(name="Outro grupo"),
])
def test_any_change_of_the_list_changes_the_page(change):
    new = small()
    change(new)
    assert page(new) != page(small())


def test_who_enters_by_each_door_comes_from_the_code():
    assert "<strong>Tudo.</strong> <span>Quem usa: Guias e Vídeo.</span>" in page(small())
    assert "sem uma entrada combinada.</strong> <span>Quem usa: Vídeo.</span>" in page(small())        # som.base, which no entry explains
    only_the_door = small_code({**FILES, "video/junta.py": "import som"})
    assert "sem uma entrada combinada" not in page(small(), only_the_door)


@pytest.mark.parametrize(("change", "said"), [
    (lambda new: new["modules"]["som"].pop("icon"), "«som» não aparece no desenho sem icon"),
    (lambda new: new["modules"]["som"].pop("inside"), "«som» não aparece no desenho sem inside"),
    (lambda new: new["modules"]["som"].update(what="x" * 81), "«som»: what tem 81 letras"),
    (lambda new: new["modules"]["som"]["inside"][0]["parts"][1].update(at=["eco"]), "a parte «Voz» de som não existe mais: som/eco"),
    (lambda new: new["modules"]["skills"]["inside"][0]["parts"][0].update(at=["guia/faz.py"]), "guia fora do desenho: ponha skills/guia"),
    (lambda new: new["modules"]["som"]["entries"].pop(1), "«som»: diga em entries o que é som/voz"),
    (lambda new: new["modules"]["som"]["entries"][0]["door"].append("som.velha"), "«som»: ninguém mais entra por som.velha"),
    (lambda new: new["groups"].pop(2), "«som» aparece 0 vezes em groups"),
    (lambda new: new["groups"][0]["modules"].append("som"), "«som» aparece 2 vezes em groups"),
    (lambda new: new["talks"]["skills -> som"]["seen"].update({"skills/guia/SKILL.md": "outro comando"}), "a conversa skills -> som não se vê mais"),
    (lambda new: new["links"]["video -> som"].update(why="A API faz o render."), "o motivo de video -> som é para quem não programa, e tem «API»"),
])
def test_what_the_drawing_lacks_fails(change, said):
    new = small()
    change(new)
    assert any(said in p for p in problems(new)), problems(new)


def test_a_part_whose_folder_is_gone_fails():
    assert any("a parte «Voz» de som não existe mais" in p for p in problems(small(), {k: v for k, v in FILES.items() if "voz/" not in k}))


def test_two_modules_never_share_a_place():
    new = copy.deepcopy(small())
    new["groups"][1]["at"] = [1, 2]
    with pytest.raises(SystemExit, match="não há lugar para skills"):
        page(new)


def test_the_command_says_when_the_page_is_old(tmp_path, monkeypatch, capsys):
    listed, out = tmp_path / "boundaries.json", tmp_path / "modulos.html"
    listed.write_text(json.dumps(small()), encoding="utf-8")
    monkeypatch.setattr(boundaries, "LIST", listed)
    monkeypatch.setattr(boundaries, "read_repo", small_code)
    monkeypatch.setattr(boundaries.drawing_problems, "__defaults__", (FILES.__getitem__,))

    def run(*args) -> int:
        monkeypatch.setattr(sys, "argv", ["module_map.py", *map(str, args)])
        return module_map.main()

    assert run("--check", out) == 1                                     # there is no page yet
    assert run("--out", out) == 0 and run("--check", out) == 0
    out.write_bytes(out.read_bytes().replace(b"\n", b"\r\n"))            # Git on Windows writes the lines like this
    assert run("--check", out) == 0
    new = small()
    new["links"]["video -> som"]["why"] = "Outro motivo."
    listed.write_text(json.dumps(new), encoding="utf-8")
    assert run("--check", out) == 1 and "desenho velho" in capsys.readouterr().out
    new["modules"]["som"]["inside"][0]["parts"][0]["at"] = ["eco"]
    listed.write_text(json.dumps(new), encoding="utf-8")
    before = out.read_bytes()
    assert run("--out", out) == 1 and out.read_bytes() == before         # a wrong list draws nothing
