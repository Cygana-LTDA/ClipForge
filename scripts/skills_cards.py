"""The cards that register the Skills of skills/ in the two programs, only inside this repository.

Claude Code lists what is in .claude/skills and Codex what is in .agents/skills, and neither can be told to look in skills/.
Each Skill gets a card in both: the header that makes the program offer it, and one line that sends the agent to the real
file. A card and not a link: Git on Windows writes a symbolic link as a text file, and deleting a worktree with a folder
junction in it may delete the Skills themselves. And never a copy: a copy grows old, as the ones of ~/.codex/skills did.

scripts/check_skills.py writes the cards (--write-index) and refuses one that is missing, old or left over.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

FOLDERS = (".claude/skills", ".agents/skills")
CODEX = ".agents/skills"
CODEX_FACE = "agents/openai.yaml"  # the name and the example Codex shows; it only reads the one beside the card
MARK = "<!-- ficha gerada por `python scripts/check_skills.py --write-index`; não edite à mão -->"


def card(name: str, skill: str) -> str:
    """The card of one Skill, from the text of its SKILL.md."""
    description = re.search(r"\A---\n(?:.*\n)*?(description:.*)\n", skill)
    header = "\n".join(["---", f"name: {name}", *([description.group(1)] if description else []), "---"])
    return (f"{header}\n\n{MARK}\n\nEsta ficha só registra a Skill neste repositório. Leia agora `skills/{name}/SKILL.md`, a partir da raiz do repositório, e siga o que está lá.\n"
            f"Os caminhos relativos daquele arquivo partem de `skills/{name}/`.\n")


def expected(skills: list[Path]) -> dict[str, str]:
    """{path from the root of the repository: text} of every file the folders of the programs should have."""
    files = {}
    for skill in skills:
        text = card(skill.name, (skill / "SKILL.md").read_text(encoding="utf-8"))
        files.update({f"{folder}/{skill.name}/SKILL.md": text for folder in FOLDERS})
        if (skill / CODEX_FACE).is_file():
            files[f"{CODEX}/{skill.name}/{CODEX_FACE}"] = (skill / CODEX_FACE).read_text(encoding="utf-8")
    return files


def wrong(repo: Path, skills: list[Path]) -> list[str]:
    """The files that are missing or are not what comes out of the Skills."""
    return [rel for rel, text in expected(skills).items() if not (repo / rel).is_file() or (repo / rel).read_text(encoding="utf-8") != text]


def left_over(skills: list[Path], tracked: list[str]) -> list[str]:
    """The files of Git in those folders that no Skill of skills/ asks for: an old card, or a Skill written in the wrong place."""
    known = expected(skills)
    return [rel for rel in tracked if rel.startswith(tuple(f"{folder}/" for folder in FOLDERS)) and rel not in known]


def write(repo: Path, skills: list[Path]) -> None:
    """Write what is wrong and remove the cards of Skills that no longer exist. Only a folder whose SKILL.md has the mark is
    removed: anything else there was written by somebody."""
    for rel in wrong(repo, skills):
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(expected(skills)[rel], encoding="utf-8")
    names = {skill.name for skill in skills}
    for folder in FOLDERS:
        for old in (repo / folder).glob("*/SKILL.md"):
            if old.parent.name not in names and MARK in old.read_text(encoding="utf-8"):
                shutil.rmtree(old.parent)
