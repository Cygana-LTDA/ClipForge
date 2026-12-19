"""Tests for scripts/check_skills.py, the enforcer of the Skill authoring standard (skills/README.md)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_skills  # noqa: E402

INDEX = '<html><body><main id="conteudo"><section id="contratos"></section><h4 id="cenario-3d-render"></h4></main></body></html>'
AGENTS = "# Agents\n\n## Skill routing\n\n| Task | Skill |\n|---|---|\n| Demo | `clipforge-demo` |\n\n## Validation\n"
SKILL = """---
name: clipforge-demo
description: Does the demo. Use it for demos.
metadata:
  version: "1.0.0"
---

# Demo

Read [the reference](references/guide.md#first) and `docs/index.html#cenario-3d-render`.
"""
REFERENCE = "# Guide\n\nConteúdo:\n\n- [First](#first)\n\n## First\n\n" + "line\n" * 120


def make_repo(tmp_path: Path, skill: str = SKILL, reference: str = REFERENCE, agents: str = AGENTS) -> Path:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "index.html").write_text(INDEX, encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text(agents, encoding="utf-8")
    refs = tmp_path / "skills" / "clipforge-demo" / "references"
    refs.mkdir(parents=True)
    (refs.parent / "SKILL.md").write_text(skill, encoding="utf-8")
    (refs / "guide.md").write_text(reference, encoding="utf-8")
    return tmp_path


def rules(repo: Path) -> list[str]:
    return [p.split("[", 1)[1].split("]", 1)[0] for p in check_skills.Checker(repo).run()]


def test_repository_follows_the_standard():
    problems = check_skills.Checker().run()
    assert problems == [], "\n".join(problems)


def test_a_clean_skill_passes(tmp_path):
    assert rules(make_repo(tmp_path)) == []


def test_oversized_skill_fails(tmp_path):
    big = SKILL + "x" * (check_skills.SKILL_MAX_TOKENS * 4)
    assert "skill-size" in rules(make_repo(tmp_path, skill=big))


def test_long_description_fails(tmp_path):
    long = SKILL.replace("Does the demo. Use it for demos.", "d" * (check_skills.DESCRIPTION_MAX_CHARS + 1))
    assert "description" in rules(make_repo(tmp_path, skill=long))


@pytest.mark.parametrize("mention", ["`docs/index.html`", "../../docs/index.html (seção X)", "docs/index.html#"])
def test_whole_index_reads_fail(tmp_path, mention):
    skill = SKILL + f"\nRead {mention} first.\n"
    assert "whole-index" in rules(make_repo(tmp_path, skill=skill))


def test_placeholders_and_other_index_files_pass(tmp_path):
    skill = SKILL + "\nUpdate `docs/index.html#<anchor>` or `docs/index.html#…`; the bundle is `dist/runtime/index.html`.\n"
    assert rules(make_repo(tmp_path, skill=skill)) == []


def test_missing_index_anchor_fails(tmp_path):
    skill = SKILL + "\nSee `docs/index.html" + "#does-not-exist`.\n"  # split: the repo-wide scan reads this file
    assert "anchor" in rules(make_repo(tmp_path, skill=skill))


def test_broken_relative_link_and_anchor_fail(tmp_path):
    skill = SKILL + "\n[gone](references/missing.md) and [bad](references/guide.md#nope).\n"
    found = rules(make_repo(tmp_path, skill=skill))
    assert found.count("link") == 2


def test_long_reference_without_summary_fails(tmp_path):
    reference = "# Guide\n\n## First\n\n" + "line\n" * 120
    assert "summary" in rules(make_repo(tmp_path, reference=reference))


def test_skill_outside_the_routing_table_fails(tmp_path):
    agents = AGENTS.replace("`clipforge-demo`", "`clipforge-other`")
    found = rules(make_repo(tmp_path, agents=agents))
    assert "routing" in found


def test_archived_skills_are_ignored(tmp_path):
    repo = make_repo(tmp_path)
    archived = repo / "skills" / "_arquivadas" / "clipforge-old"
    archived.mkdir(parents=True)
    (archived / "SKILL.md").write_text("---\nname: clipforge-old\ndescription: " + "x" * 900 + "\n---\nRead `docs/index.html`.\n", encoding="utf-8")
    assert rules(repo) == []


def test_exceptions_are_per_skill_and_per_rule(tmp_path, monkeypatch):
    long = SKILL.replace("Does the demo. Use it for demos.", "d" * (check_skills.DESCRIPTION_MAX_CHARS + 1))
    repo = make_repo(tmp_path, skill=long)
    monkeypatch.setattr(check_skills, "EXCEPTIONS", {"clipforge-demo": {"description": "test"}})
    assert rules(repo) == []
    monkeypatch.setattr(check_skills, "EXCEPTIONS", {"clipforge-other": {"description": "test"}})
    assert "description" in rules(repo)


def test_slug_matches_github_anchors():
    assert check_skills.slug("Legenda × rosto conferida") == "legenda--rosto-conferida"
    assert check_skills.slug("3. Formato do `narrative.json`") == "3-formato-do-narrativejson"
    assert check_skills.slug('Fonte site (`sources.<id>.kind: "site"`)') == "fonte-site-sourcesidkind-site"
