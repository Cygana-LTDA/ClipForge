"""Credits of the CC BY assets (decision of the user, 19/12/2026): the catalog's `attribution`, the
`credits` command, the render manifest and the text for the post's description."""
import json
import shutil

import pytest

from scene3d.library.__main__ import main as library_main
from scene3d.library.credits import credit_entries, credits_text, scene_asset_ids, write_credits
from scene3d.validate.document import validate_document

from .conftest import FIXTURES

CCBY_DOC = FIXTURES / "documents" / "invalid" / "license-not-accepted.json"


def _with_ccby(text: str) -> str:
    # the fixture refuses the CC BY-SA monitor; the same room with the CC BY one is valid
    assert text.count('"test_monitor_ccbysa"') == 1
    return text.replace('"test_monitor_ccbysa"', '"test_monitor_ccby"')


def test_cc_by_enters_a_scene_and_cc_by_sa_does_not(context):
    sa = validate_document(CCBY_DOC.read_text(encoding="utf-8"), doc_path=CCBY_DOC, edit=context["edit"],
                           library=context["library"])
    assert {i.code for i in sa.issues if i.severity == "error"} == {"asset.license_not_accepted"}
    by = validate_document(_with_ccby(CCBY_DOC.read_text(encoding="utf-8")), doc_path=CCBY_DOC,
                           edit=context["edit"], library=context["library"])
    assert by.valid, [i.line() for i in by.issues]
    # valid, with a warning the N0 repeats: the rule for a new scene is CC0 or an object of ours
    warned = [i for i in by.issues if i.code == "asset.credit_required"]
    assert [i.severity for i in warned] == ["warning"] and "test_monitor_ccby" in warned[0].message
    assert warned[0].path.endswith("/asset")
    from scene3d.lint.geometry import lint_scene
    hits = [f for f in lint_scene(by.resolved).findings if f.code == "asset.credit_required"]
    assert len(hits) == 1 and hits[0].slot and "CC-BY-4.0" in hits[0].detail
    entries = credit_entries(context["library"], scene_asset_ids(by.resolved))
    assert entries == [{"asset": "test_monitor_ccby", "title": "Monitor de teste", "author": "Autor Fictício",
                        "source": "https://sketchfab.com/3d-models/test-monitor-ccby", "license": "CC-BY-4.0",
                        "licenseUrl": "https://creativecommons.org/licenses/by/4.0/",
                        "authorPage": "https://sketchfab.com/autor-ficticio"}]


def test_credit_text_has_title_author_source_licence_and_change(context):
    entries = credit_entries(context["library"], ["test_desk", "test_monitor_ccby", "test_monitor_ccby"])
    text = credits_text(entries)
    assert text.splitlines() == [
        "Créditos dos modelos 3D (Creative Commons Atribuição):",
        "- «Monitor de teste», de Autor Fictício (https://sketchfab.com/autor-ficticio), "
        "https://sketchfab.com/3d-models/test-monitor-ccby, licença CC BY 4.0 "
        "(https://creativecommons.org/licenses/by/4.0/), adaptado para a cena 3D.",
    ]
    # only CC0: no credit, no file
    assert credit_entries(context["library"], ["test_desk"]) == [] and credits_text([]) == ""
    with pytest.raises(ValueError):
        credit_entries(context["library"], ["nao_existe"])


def test_write_credits_only_when_needed(tmp_path, context):
    assert write_credits(tmp_path / "a.txt", []) is None and not (tmp_path / "a.txt").exists()
    path = write_credits(tmp_path / "sub" / "a.txt", credit_entries(context["library"], ["test_monitor_ccby"]))
    assert path.read_text(encoding="utf-8").startswith("Créditos dos modelos 3D")
    assert [p.name for p in path.parent.iterdir()] == ["a.txt"], "sem temporário largado"


def _fixtures_copy(tmp_path):
    root = tmp_path / "fixtures"
    shutil.copytree(FIXTURES, root)
    return root


def test_credits_command(tmp_path, capsys):
    root = _fixtures_copy(tmp_path)
    doc = root / "documents" / "invalid" / "license-not-accepted.json"
    catalog = str(root / "library" / "library.json")
    # CC BY-SA: the scene is refused, no credit is written
    assert library_main(["credits", str(doc), "--catalog", catalog, "--out", str(tmp_path / "c.txt")]) == 2
    assert "asset.license_not_accepted" in capsys.readouterr().err and not (tmp_path / "c.txt").exists()
    doc.write_text(_with_ccby(doc.read_text(encoding="utf-8")), encoding="utf-8")
    assert library_main(["credits", str(doc), "--catalog", catalog, "--out", str(tmp_path / "c.txt")]) == 0
    assert "«Monitor de teste», de Autor Fictício" in capsys.readouterr().out
    assert "CC BY 4.0" in (tmp_path / "c.txt").read_text(encoding="utf-8")
    # a scene of CC0 assets needs no credit
    valid = root / "documents" / "valid" / "pilot-layer.json"
    assert library_main(["credits", str(valid), "--catalog", catalog]) == 0
    assert "nenhum crédito é exigido" in capsys.readouterr().out


def test_render_manifest_carries_the_credits(tmp_path, monkeypatch):
    """The render writes `credits` and `<stem>.creditos.txt` only when the scene uses CC BY, and N7
    warns; the render itself is replaced (its own tests cover it), only the credit step runs."""
    from scene3d.library.catalog import load_library
    from scene3d.render import pipeline
    lib = load_library(FIXTURES / "library" / "library.json")
    logs = []
    req = pipeline.Request(document=CCBY_DOC, profile="N7", library=lib)
    data = {"profile": {"id": "N7"}, "assets": [{"id": "test_desk"}, {"id": "test_monitor_ccby"}]}
    manifest = {}
    path = tmp_path / "cena-N7.creditos.txt"
    pipeline._note_credits(req, data, manifest, path, logs.append)
    assert [e["asset"] for e in manifest["credits"]] == ["test_monitor_ccby"]
    assert path.is_file() and any(line.startswith("! crédito pendente") for line in logs)
    # the same output without CC BY: no field, and the old file goes away with it
    manifest = {}
    pipeline._note_credits(req, {"profile": {"id": "N6"}, "assets": [{"id": "test_desk"}]}, manifest, path,
                           logs.append)
    assert "credits" not in manifest and not path.exists()


def test_fixture_catalog_keeps_one_asset_per_licence_case(context):
    lib = context["library"]
    assert lib.get("test_monitor_ccby").needs_credit and lib.get("test_monitor_ccby").license_accepted
    sa = lib.get("test_monitor_ccbysa")
    assert sa.license_id == "CC-BY-SA-4.0" and not sa.license_accepted and not sa.needs_credit
    raw = json.loads((FIXTURES / "library" / "library.json").read_text(encoding="utf-8"))
    assert "attribution" not in next(a for a in raw["assets"] if a["id"] == "test_monitor_ccbysa")


def test_the_counters_of_the_repository_catalog_credit_their_authors():
    """The 12 counters of 19/12/2026: the 11 from Sketchfab give one CC BY line each, with the
    author's page and the model page; the Poly Haven one (CC0) gives none."""
    from scene3d.library.catalog import load_library
    from .test_library import COUNTERS, COUNTERS_CC_BY
    lib = load_library()
    ids = sorted(COUNTERS)
    entries = credit_entries(lib, ids)
    assert [e["asset"] for e in entries] == [i for i in ids if i in COUNTERS_CC_BY]
    text = credits_text(entries)
    assert len(text.splitlines()) == 1 + len(COUNTERS_CC_BY)
    for e in entries:
        assert e["license"] == "CC-BY-4.0" and e["author"] == COUNTERS_CC_BY[e["asset"]]
        assert f"de {e['author']} ({e['authorPage']}), {e['source']}, licença CC BY 4.0" in text
    assert "Painted Wooden Cabinet" not in text
