"""Tests for scripts/check_skills.py, the enforcer of the Skill authoring standard (skills/README.md)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_skills  # noqa: E402
import skills_cards  # noqa: E402
import skills_catalog  # noqa: E402

INDEX = '<html><body><main id="conteudo"><section id="contratos"></section><h4 id="cenario-3d-render"></h4></main></body></html>'
AGENTS = f"""# Agents

## Skill routing

{check_skills.INDEX_BEGIN}
| Quando o usuário pede algo como | Skill |
|---|---|
| «faz a demo», «mostra a demo», «refaz a demo» | `clipforge-demo` |
| «abre o par», «fecha o par», «troca o par» | `clipforge-peer` |
{check_skills.INDEX_END}

## Validation
"""
SKILL = """---
name: clipforge-demo
description: Does the demo. Use it for demos.
metadata:
  version: "1.0.0"
  requests: "faz a demo; mostra a demo; refaz a demo"
  creates: "no: só mostra o que já existe"
  why-own-skill: "Não é capítulo de clipforge-peer: a demo tem outro programa, outra tela e outro resultado."
---

# Demo

Read [the reference](references/guide.md#first) and `docs/index.html#cenario-3d-render`.
"""
PEER = """---
name: clipforge-peer
description: Does the peer. Use it for pairs.
metadata:
  version: "1.0.0"
  requests: "abre o par; fecha o par; troca o par"
  creates: "no: só mostra o que já existe"
  why-own-skill: "Não é capítulo de clipforge-demo: o par tem outro programa, outra tela e outro resultado."
---

# Peer
"""
REFERENCE = "# Guide\n\nConteúdo:\n\n- [First](#first)\n\n## First\n\n" + "line\n" * 120


def make_repo(tmp_path: Path, skill: str = SKILL, reference: str = REFERENCE, agents: str = AGENTS) -> Path:
    (tmp_path / "docs").mkdir(parents=True)
    (tmp_path / "docs" / "index.html").write_text(INDEX, encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text(agents, encoding="utf-8")
    refs = tmp_path / "skills" / "clipforge-demo" / "references"
    refs.mkdir(parents=True)
    (refs.parent / "SKILL.md").write_text(skill, encoding="utf-8")
    (refs / "guide.md").write_text(reference, encoding="utf-8")
    (refs.parent / "CHANGELOG.md").write_text("# Changelog\n\n## Unreleased\n\n- **1.0.0 (2026-01-01).** First.\n", encoding="utf-8")
    peer = tmp_path / "skills" / "clipforge-peer"
    peer.mkdir()
    (peer / "SKILL.md").write_text(PEER, encoding="utf-8")
    (peer / "CHANGELOG.md").write_text("## 1.0.0\n", encoding="utf-8")
    check_skills.Checker(tmp_path).write_cards()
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
    skill = SKILL.replace('  version: "1.0.0"\n', "")
    assert rules(make_repo(tmp_path, skill=skill)) == ["version"]


def test_a_version_in_the_text_that_is_not_the_one_of_the_header_fails(tmp_path):
    said = "\nMande `actor.skillVersion={}`. O contrato é o clipforge.demo 2.3.4.\n"
    assert rules(make_repo(tmp_path / "a", skill=SKILL + said.format("1.0.0"))) == []
    assert rules(make_repo(tmp_path / "b", skill=SKILL + said.format("0.9.0"))) == ["body-version"]


# --- the index of AGENTS.md (rule 11) ----------------------------------------------------------

def test_an_index_that_is_not_the_generated_one_fails_and_the_command_fixes_it(tmp_path):
    repo = make_repo(tmp_path, agents=AGENTS.replace("«faz a demo»", "«outra coisa»"))
    assert rules(repo) == ["index"]
    assert check_skills.Checker(repo).write_index()
    assert (repo / "AGENTS.md").read_text(encoding="utf-8") == AGENTS
    assert rules(repo) == []


def test_an_agents_file_without_the_place_of_the_index_fails_and_is_not_written(tmp_path):
    agents = AGENTS.replace(check_skills.INDEX_END + "\n", "")
    repo = make_repo(tmp_path, agents=agents)
    assert rules(repo) == ["index"]
    assert not check_skills.Checker(repo).write_index()
    assert (repo / "AGENTS.md").read_text(encoding="utf-8") == agents


def test_the_index_keeps_the_line_ends_of_the_file(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "AGENTS.md").write_bytes(AGENTS.replace("«faz a demo»", "«x»").replace("\n", "\r\n").encode("utf-8"))
    assert check_skills.Checker(repo).write_index()
    assert (repo / "AGENTS.md").read_bytes() == AGENTS.replace("\n", "\r\n").encode("utf-8")


# --- the cards of .claude/skills and .agents/skills (rule 17) -----------------------------------

def test_a_card_follows_its_skill_and_the_command_fixes_what_is_old_or_missing(tmp_path):
    repo = make_repo(tmp_path)
    face = repo / "skills/clipforge-demo/agents/openai.yaml"
    face.parent.mkdir()
    face.write_text("interface:\n", encoding="utf-8")
    skill = repo / "skills/clipforge-demo/SKILL.md"
    skill.write_text(SKILL.replace("Does the demo.", "Does another demo."), encoding="utf-8")
    assert rules(repo) == ["card"] * 3
    check_skills.Checker(repo).write_cards()
    assert rules(repo) == []
    for folder in (".claude/skills", ".agents/skills"):
        text = (repo / folder / "clipforge-demo/SKILL.md").read_text(encoding="utf-8")
        assert text.startswith("---\nname: clipforge-demo\ndescription: Does another demo. Use it for demos.\n---\n") and "`skills/clipforge-demo/SKILL.md`" in text


def test_a_leftover_card_goes_and_a_skill_written_there_is_refused_but_never_deleted(tmp_path):
    repo = make_repo(tmp_path)
    old, by_hand = repo / ".claude/skills/clipforge-old", repo / ".agents/skills/minha"
    old.mkdir()
    (old / "SKILL.md").write_text(skills_cards.card("clipforge-old", SKILL), encoding="utf-8")
    by_hand.mkdir()
    (by_hand / "SKILL.md").write_text(SKILL, encoding="utf-8")
    assert rules(repo) == ["card"] * 2
    check_skills.Checker(repo).write_cards()
    assert rules(repo) == ["card"] and not old.exists() and by_hand.is_dir()


# --- what a Skill says of itself (rules 11 and 16) ---------------------------------------------

def with_field(field: str, value: str) -> str:
    return "\n".join(f'  {field}: "{value}"' if line.startswith(f"  {field}:") else line for line in SKILL.split("\n"))


def indexed(repo: Path) -> Path:
    """The index follows the header, so that only the rule under test speaks."""
    check_skills.Checker(repo).write_index()
    check_skills.Checker(repo).write_cards()
    return repo


@pytest.mark.parametrize("requests", ["", "faz a demo; mostra a demo", "demo; mostra; refaz", ";;;", "usa a clipforge-demo; mostra a demo; refaz a demo"])
def test_requests_that_say_too_little_fail(tmp_path, requests):
    assert rules(indexed(make_repo(tmp_path, skill=with_field("requests", requests)))) == ["requests"]


def test_a_request_of_two_skills_fails_whatever_its_case_and_accents(tmp_path):
    assert rules(indexed(make_repo(tmp_path, skill=with_field("requests", "faz a demo; mostra a demo; Ábre o PAR!")))) == ["requests"]


@pytest.mark.parametrize("why", [
    "",
    "Porque sim, e porque ficou melhor assim para todo mundo que usa o sistema.",       # no Skill to compare with
    "Não é capítulo de clipforge-peer.",                                                # no reason
    "Não é capítulo de clipforge-demo: a demo tem outro programa, outra tela e outro resultado.",   # itself
    "Não é capítulo de clipforge-sumiu: a demo tem outro programa, outra tela e outro resultado.",  # not there
])
def test_a_skill_that_does_not_say_why_it_is_no_chapter_fails(tmp_path, why):
    assert rules(make_repo(tmp_path, skill=with_field("why-own-skill", why))) == ["why-own-skill"]


# --- a Skill that creates (rule 14) ------------------------------------------------------------

FULL = " ".join(["palavra"] * check_skills.CREATIVE_PART_MIN_WORDS)
CREATIVE = with_field("creates", "yes") + "\n[passo comum](../../canais/README.md)\n" + "".join(f"\n## {part}\n\n{FULL}\n" for part in check_skills.CREATIVE_PARTS)


def creative_repo(tmp_path: Path, skill: str) -> Path:
    return make_code(make_repo(tmp_path, skill=skill), "canais/README.md", "# Passo\n")


def test_a_creative_skill_with_the_three_parts_passes(tmp_path):
    assert rules(creative_repo(tmp_path, CREATIVE)) == []


@pytest.mark.parametrize("before, after", [
    ("## Você escolhe", "## Dicas"),
    (f"## Você escolhe\n\n{FULL}", "## Você escolhe\n\nTudo."),
    (f"## O programa exige\n\n{FULL}", f"## O programa exige\n\n```\n{FULL}\n```"),
    ("(../../canais/README.md)", "(references/guide.md)"),
    ('creates: "yes"', 'creates: ""'),
    ('creates: "yes"', 'creates: "no"'),
    ('creates: "yes"', 'creates: "no: não"'),
])
def test_a_creative_skill_without_a_part_fails(tmp_path, before, after):
    assert before in CREATIVE
    assert rules(creative_repo(tmp_path, CREATIVE.replace(before, after))) == ["creative"]


def test_a_creative_skill_sends_to_the_library_when_there_is_one(tmp_path):
    def repo(folder: str, skill: str) -> Path:
        root = creative_repo(tmp_path / folder, skill)
        make_code(root, "skills/clipforge-asset-library/SKILL.md",
                  PEER.replace("clipforge-peer", "clipforge-asset-library").replace("abre o par; fecha o par; troca o par", "acha uma peça; acha um som; acha um lugar"))
        return indexed(make_code(root, "skills/clipforge-asset-library/CHANGELOG.md", "## 1.0.0\n"))
    assert rules(repo("a", CREATIVE)) == ["creative"]
    assert rules(repo("b", CREATIVE + "\nProcure na [biblioteca](../clipforge-asset-library/SKILL.md).\n")) == []


# --- what the system does and no Skill teaches (rule 15) ---------------------------------------

FUNCTIONS = [
    ("tools/faz.py", 'if __name__ == "__main__":\n    main()\n', "`tools/faz.py` corta o vídeo em partes iguais"),
    ("som/__main__.py", "main()\n", "`python -m som` lista tudo o que toca"),
    ("tools/pinta.mjs", "main(process.argv)\n", "`pinta.mjs` desenha a folha de quadros"),
    ("frontend/src/shared/navigation.ts", "export const workspacePaths = {\n  demo: '/demo',\n} as const\n", "a tela `/demo` mostra o que está pronto"),
    (skills_catalog.ROUTES, "/api/demos/{id:guid}/resumo-curto GET\n  responde Ok\n", "`GET /demos/{id}/resumo-curto` diz o que falta fazer"),
    ("tools/capa.js", "main(process.argv)\n", "`capa.js` monta a capa do vídeo"),
    ("tools/folha.ts", "main(process.argv.slice(2))\n", "`folha.ts` monta a folha de quadros"),
    ("tools/liga.ps1", "Start-Process x\n", "`liga.ps1` abre o programa inteiro na tela"),
    ("animation/package.json", '{"scripts": {"folha": "node folha.ts"}}', "`npm run folha` mostra os quadros do documento"),
]


@pytest.mark.parametrize("name, code, lesson", FUNCTIONS, ids=[name for name, *_ in FUNCTIONS])
def test_a_function_no_skill_teaches_fails_and_a_lesson_settles_it(tmp_path, name, code, lesson):
    repo = make_code(make_repo(tmp_path / "a"), name, code)
    assert set(rules(repo)) == {"untaught"}
    assert rules(make_code(make_repo(tmp_path / "b", skill=SKILL + f"\n{lesson}.\n"), name, code)) == []


def test_a_new_subcommand_fails_even_when_its_program_is_taught(tmp_path):
    code = 'sub.add_parser("tocar")\nsub.add_parser("medir-tudo")\nif __name__ == "__main__":\n    main()\n'
    skill = SKILL + "\n`faz.py tocar` toca o som na hora.\n"
    found = check_skills.Checker(make_code(make_repo(tmp_path, skill=skill), "tools/faz.py", code)).run()
    assert len(found) == 1 and "tools/faz.py medir-tudo" in found[0]


@pytest.mark.parametrize("name, code", [("tools/tests/faz.py", FUNCTIONS[0][1]), ("tools/test_faz.py", FUNCTIONS[0][1]), ("tools/faz.py", "def faz(): pass\n")])
def test_tests_and_libraries_are_not_functions(tmp_path, name, code):
    assert rules(make_code(make_repo(tmp_path), name, code)) == []


def test_a_bare_name_or_a_file_nobody_points_at_teaches_nothing(tmp_path):
    name, code, lesson = FUNCTIONS[0]
    assert rules(make_code(make_repo(tmp_path / "a", skill=SKILL + "\n`tools/faz.py`\n"), name, code)) == ["untaught"]
    repo = make_code(make_repo(tmp_path / "b"), name, code)
    make_code(repo, "skills/clipforge-demo/references/solta.md", f"# Solta\n\n{lesson}.\n")
    assert rules(repo) == ["untaught"]


def test_an_internal_function_needs_a_reason_and_a_leftover_line_fails(tmp_path):
    name, code, lesson = FUNCTIONS[0]
    why = "Programa que só a fila chama, nunca um agente."

    def listed(folder: str, lines: dict, skill: str = SKILL) -> list[str]:
        repo = make_code(make_repo(tmp_path / folder, skill=skill), name, code)
        return rules(make_code(repo, "skills/internas.json", json.dumps(lines)))
    assert listed("a", {name: why}) == []
    assert listed("b", {"tools/*.py": why}) == []
    assert listed("f", {"tools/": why}) == ["untaught", "internal"]          # a whole folder would hide the next program
    assert listed("g", {"*.py": why}) == ["untaught", "internal"]            # and the star does not cross folders
    assert listed("c", {name: "interno"}) == ["internal"]
    assert listed("d", {name: why, "tools/sumiu.py": why}) == ["internal"]
    assert listed("e", {name: why}, SKILL + f"\n{lesson}.\n") == ["internal"]


@pytest.mark.parametrize("code, names", [
    ('for name in ("tocar", "medir-tudo"):\n    sub.add_parser(name)\n', ["tocar", "medir-tudo"]),
    ('for name, text in (("tocar", "a"), ("medir-tudo", "b")):\n    sub.add_parser(name, help=text)\n', ["tocar", "medir-tudo"]),
    ('def command(parent, name, text):\n    return parent.add_parser(name)\ncommand(sub, "tocar", "a")\ncommand(sub, name="medir-tudo", text="b")\n', ["tocar", "medir-tudo"]),
    ('for name in ("a", "b"):\n    def command(parent, name): return parent.add_parser(name)\n    command(sub, name)\n', ["a", "b"]),
    ("sub.add_parser(read_it())\n", [None]),
])
def test_a_subcommand_named_by_a_variable_is_seen(code, names):
    assert skills_catalog.subcommands(code) == names


def test_a_subcommand_whose_name_cannot_be_read_fails(tmp_path):
    code = 'for name in names():\n    sub.add_parser(name)\nif __name__ == "__main__":\n    main()\n'
    found = check_skills.Checker(make_code(make_repo(tmp_path, skill=SKILL + "\n`faz.py` corta o vídeo em partes iguais.\n"), "tools/faz.py", code)).run()
    assert len(found) == 1 and "[untaught]" in found[0] and "tools/faz.py" in found[0]


ROUTES = """# comentário
/api/demos/ GET
/api/demos/ POST
/api/demos/{id:guid} GET
/api/demos/{id:guid} DELETE
/api/demos/{id:guid}/cancel POST
/api/filmes/{id:guid}/cancel POST
/api/filmes/{id:guid}/lados/{side} GET
"""
LEARNED = """
- `GET /demos` traz a lista que existe agora.
- `POST /demos` cria uma demonstração vazia nova.
- `DELETE /demos/{id}` apaga uma delas sem volta.
- `/demos/{id}/cancel` para a que está rodando.
- Em `/filmes/{id}`, `…/cancel` para o filme em andamento.
- Ouça cada um em `/lados/antes` e `/lados/depois`, com fone.
"""


@pytest.mark.parametrize("without, missing", [
    ("", []),
    ("- `GET /demos` traz a lista que existe agora.\n", []),                      # the address alone reads, whatever verb is beside it
    ("- `POST /demos` cria uma demonstração vazia nova.\n", ["POST /api/demos"]),
    ("- `DELETE /demos/{id}` apaga uma delas sem volta.\n", ["DELETE /api/demos/{id}"]),
    ("- `/demos/{id}/cancel` para a que está rodando.\n", ["POST /api/demos/{id}/cancel"]),       # a word already taught for another thing
    ("- Em `/filmes/{id}`, `…/cancel` para o filme em andamento.\n", ["POST /api/filmes/{id}/cancel", "GET /api/filmes/{id}/lados/{side}"]),
    ("- Ouça cada um em `/lados/antes` e `/lados/depois`, com fone.\n", ["GET /api/filmes/{id}/lados/{side}"]),
])
def test_a_route_is_taught_by_its_verb_and_its_address(tmp_path, without, missing):
    repo = make_code(make_repo(tmp_path, skill=SKILL + LEARNED.replace(without, "")), skills_catalog.ROUTES, ROUTES)
    found = [p.partition("(api) ")[2].partition(": ")[0] for p in check_skills.Checker(repo).run()]
    assert found == missing


def test_a_route_that_says_what_it_is_for_needs_no_skill(tmp_path):
    record = "/api/demos GET\n  para que serve: Lista as demonstrações.\n  responde Ok Demo[]\n\n/api/demos POST\n  para que serve:\n  responde Ok Demo\n"
    found = check_skills.Checker(make_code(make_repo(tmp_path), skills_catalog.ROUTES, record)).run()
    assert len(found) == 1 and "[untaught]" in found[0] and "POST /api/demos" in found[0]


# --- a route that a Skill names and the API does not have -----------------------------------------

EXPLAINED = "\n".join(f"{line}\n  para que serve: Frase.\n" for line in [*ROUTES.splitlines()[1:], "/api/fontes/{nome} GET", "/api/filmes/{id:guid}/quadros/{n:int} GET"])


@pytest.mark.parametrize("line, wrong", [
    ("Use `/api/demos/{id}/apagar` no fim.", "/api/demos/{id}/apagar"),
    ("| Apagar | `DELETE /api/demos` |", "DELETE /api/demos (esse endereço só aceita GET, POST)"),
    ("`GET` ou `PUT` `http://127.0.0.1:5187/api/demos/{id}`", "PUT /api/demos/{id} (esse endereço só aceita DELETE, GET)"),
    ("`GET /api/demos/recentes` traz as novas.", "GET /api/demos/recentes"),
    ("Peça `POST …/pausar`.", "POST …/pausar"),
    ("Em `/demos/{id}/cancel` ou `…/pausar`, à escolha.", "…/pausar"),
    ("Abra `/demos/{id}/trechos`.", "/demos/{id}/trechos"),
    ('Invoke-RestMethod "$api/demos/$($d.id)/trechos" -Method Post', "POST /demos/$($d.id)/trechos"),
])
def test_a_skill_that_names_a_route_that_does_not_exist_fails(tmp_path, line, wrong):
    repo = make_code(make_repo(tmp_path, skill=f"{SKILL}\n{line}\n"), skills_catalog.ROUTES, EXPLAINED)
    found = check_skills.Checker(repo).run()
    assert len(found) == 1 and f"[route] rota que a API não tem: {wrong}. As que" in found[0]


@pytest.mark.parametrize("line", [
    *(f"`POST /api/demos/{name}/cancel`" for name in ("{demoId}", "{id:guid}", "<id da demo>", "$id", "$($d.id)", "…", "ID", ":id", "0d4f7a52-5d1e-4d0b-9a35-2f1c6b8e4a10")),
    "Tudo fica sob `/api/filmes/{id}`; `…/cancel` para.", "Base: http://127.0.0.1:5187/api.", "`GET /api/demos?limite=3`.", "`GET /filmes/{id}/quadros/12` e `GET /fontes/Exo%202`",
    "`GET http://127.0.0.1:5187/api/health` e `GET /openapi/v1.json`", "`GET, POST /demos`", "Na área `/filmes/{id}/…`, tudo.", "`POST D/{id}/cancel`",
    # what may be something else: a page, a file, a place in a document, the API of another site
    "`/editor/{id}`, `/historias/<nome>/video.py`, `…/layers/j/props`, `/pausar`", "`GET https://example.org/api/users`",
])
def test_an_address_that_exists_or_that_may_be_something_else_passes(tmp_path, line):
    assert rules(make_code(make_repo(tmp_path, skill=f"{SKILL}\n{line}\n"), skills_catalog.ROUTES, EXPLAINED)) == []


@pytest.mark.parametrize("text, fails", [
    ("Veja também `tools/faz.py`.", True),
    ("Veja também `tools/faz.py`.\nOutra frase, comprida, sobre um assunto qualquer.", True),
    ("O programa `tools/faz.py`\ncorta o vídeo em partes iguais.", False),
])
def test_a_name_in_an_empty_sentence_teaches_nothing(tmp_path, text, fails):
    name, code, _ = FUNCTIONS[0]
    assert rules(make_code(make_repo(tmp_path, skill=f"{SKILL}\n{text}\n"), name, code)) == (["untaught"] if fails else [])


# --- the links of docs/index.html to the Skills -------------------------------------------------

@pytest.mark.parametrize("target, fails", [("clipforge-demo/SKILL.md", False), ("clipforge-demo/references/guide.md", False), ("clipforge-antiga/SKILL.md", True), ("clipforge-demo/SKILL.md#sumiu", True)])
def test_a_broken_link_of_the_architecture_page_to_a_skill_fails(tmp_path, target, fails):
    repo = make_repo(tmp_path)
    index = repo / "docs" / "index.html"
    index.write_text(index.read_text(encoding="utf-8") + f'\n<a href="../skills/{target}">Skill</a>\n', encoding="utf-8")
    assert rules(repo) == (["link"] if fails else [])
