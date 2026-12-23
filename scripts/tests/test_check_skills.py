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
    (refs.parent / "CHANGELOG.md").write_text("# Changelog\n\n## Unreleased\n\n- **1.0.0 (2026-01-01).** First.\n", encoding="utf-8")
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


def test_a_broken_link_in_a_channel_file_fails(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "canais").mkdir()
    channel = repo / "canais" / "README.md"
    channel.write_text("# Passo\n\n[a Skill](../skills/clipforge-demo/SKILL.md)\n", encoding="utf-8")
    assert rules(repo) == []
    channel.write_text("# Passo\n\n[sumiu](../skills/clipforge-demo/nada.md)\n", encoding="utf-8")
    assert rules(repo) == ["link"]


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


# --- citations in code (comments cannot use Markdown links) ------------------------------------

def make_code(repo: Path, name: str, text: str) -> Path:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return repo


GUIDE = REFERENCE + "\n## 8. Versões\n\n## Camadas (`layers`)\n"


@pytest.mark.parametrize("comment", [
    "# see references/guide.md «First»",
    "// the format is in references/guide.md, \"Versões\".",
    "# references/guide.md «Camadas»",
    "# (skills/clipforge-demo/references/guide.md «Camadas (`layers`)»)",
    "# the rules are in references/guide.md\n# «First»",
    "# run skills/clipforge-demo/references/guide.md.",
    "# every skills/clipforge-demo/references/template-<id>.md and skills/clipforge-demo/scripts/{a,b}.py",
])
def test_good_citations_in_code_pass(tmp_path, comment):
    repo = make_code(make_repo(tmp_path, reference=GUIDE), "tools/a.py", comment + "\n")
    assert rules(repo) == []


@pytest.mark.parametrize("comment", [
    "# see references/guide.md «Gone»",
    "// references/guide.md, \"Sumiu\"",
    "# references/nada.md has it",
    "# the rules are in references/guide.md\n# «Gone»",
    "# skills/clipforge-demo/scripts/nada.py",
    "# references/guide.md «Fir»",
])
def test_broken_citations_in_code_fail(tmp_path, comment):
    repo = make_code(make_repo(tmp_path, reference=GUIDE), "tools/a.py", comment + "\n")
    assert rules(repo) == ["citation"]


def test_a_list_of_paths_is_not_read_as_a_title(tmp_path):
    repo = make_code(make_repo(tmp_path), "tools/a.cs",
                     '    "skills/clipforge-demo/references/guide.md", "skills/clipforge-demo/SKILL.md"\n')
    assert rules(repo) == []


def test_history_keeps_the_names_of_its_time(tmp_path):
    repo = make_code(make_repo(tmp_path), "skills/clipforge-demo/CHANGELOG.md",
                     "## 1.0.0\n\nMoved skills/clipforge-demo/scripts/old.py.\n")
    assert "scripts/old.py" in (repo / "skills" / "clipforge-demo" / "CHANGELOG.md").read_text(encoding="utf-8")
    assert rules(repo) == []


# --- the scripts of a Skill serve only that Skill -------------------------------------------------

@pytest.mark.parametrize("name, code", [
    ("tools/a.py", 'SCRIPTS = ROOT / "skills" / "clipforge-demo" / "scripts"\n'),
    ("tools/a.py", 'sys.path.insert(0, "skills/clipforge-demo/scripts")\n'),
    ("tools/a.mjs", "const dir = join(root, 'skills', 'clipforge-demo', 'scripts');\n"),
    ("tools/a.cs", 'var dir = Path.Combine(root, "skills", "clipforge-demo", "scripts");\n'),
    ("tools/a.csproj", '<Content Include="../skills/clipforge-demo/scripts/x.json" />\n'),
    ("skills/clipforge-other/scripts/a.py", 'SCRIPTS = HERE.parents[1] / "clipforge-demo" / "scripts"\n'),
])
def test_code_outside_a_skill_cannot_use_its_scripts(tmp_path, name, code):
    repo = make_code(make_repo(tmp_path), name, code)
    (repo / "skills" / "clipforge-demo" / "scripts").mkdir()
    (repo / "skills" / "clipforge-demo" / "scripts" / "x.json").write_text("{}", encoding="utf-8")
    assert rules(repo) == ["skill-scripts"]


@pytest.mark.parametrize("name, code", [
    ("skills/clipforge-demo/tests/a.py", 'SCRIPTS = ROOT / "skills" / "clipforge-demo" / "scripts"\n'),
    ("tools/a.py", '"""The table came from skills/clipforge-demo/scripts/x.json."""\n# see skills/clipforge-demo/scripts/x.json\n'),
    ("tools/a.cs", "    // same hashes as skills/clipforge-demo/scripts/x.json\n"),
    ("tools/a.py", 'BRANDS = ROOT / "skills" / "clipforge-demo" / "brands"\n'),
])
def test_its_own_scripts_and_a_comment_about_them_pass(tmp_path, name, code):
    repo = make_code(make_repo(tmp_path), name, code)
    (repo / "skills" / "clipforge-demo" / "scripts").mkdir(exist_ok=True)
    (repo / "skills" / "clipforge-demo" / "scripts" / "x.json").write_text("{}", encoding="utf-8")
    assert rules(repo) == []


# --- context budget ----------------------------------------------------------------------------

def test_oversized_reference_fails_unless_excepted(tmp_path, monkeypatch):
    big = REFERENCE + "x" * (check_skills.REFERENCE_MAX_TOKENS * 4)
    repo = make_repo(tmp_path, reference=big)
    assert rules(repo) == ["reference-size"]
    monkeypatch.setattr(check_skills, "EXCEPTIONS", {"clipforge-demo": {"reference-size:guide.md": "test"}})
    assert rules(repo) == []


def test_oversized_agents_file_fails(tmp_path):
    agents = AGENTS + "line\n" * check_skills.AGENTS_MAX_LINES
    assert rules(make_repo(tmp_path, agents=agents)) == ["agents-size"]


# --- version and CHANGELOG (rule 10) -----------------------------------------------------------

@pytest.mark.parametrize("changelog", [
    "## 1.0.0\n\n- First.\n",
    "## [1.0.0] - 2026-01-01\n",
    "- **1.0.0 (2026-01-01).** First.\n\n## 0.9.0\n",
    "## Unreleased\n\n- **A note without a version.**\n\n- **1.0.0 — first.**\n",
])
def test_the_newest_changelog_entry_is_the_version(tmp_path, changelog):
    repo = make_code(make_repo(tmp_path), "skills/clipforge-demo/CHANGELOG.md", "# Changelog\n\n" + changelog)
    assert rules(repo) == []


def test_version_and_changelog_out_of_step_fail(tmp_path):
    repo = make_code(make_repo(tmp_path), "skills/clipforge-demo/CHANGELOG.md", "## 1.1.0\n\n## 1.0.0\n")
    assert rules(repo) == ["version"]
    (repo / "skills" / "clipforge-demo" / "CHANGELOG.md").unlink()
    assert rules(repo) == ["version"]


def test_a_skill_without_a_version_fails(tmp_path):
    skill = SKILL.replace('metadata:\n  version: "1.0.0"\n', "")
    assert rules(make_repo(tmp_path, skill=skill)) == ["version"]
