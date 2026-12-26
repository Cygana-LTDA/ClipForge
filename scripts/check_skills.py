"""Check the ClipForge Skills against the authoring standard in skills/README.md.

Run from anywhere: ``python scripts/check_skills.py`` (exit 0 = ok, 1 = problems found).

Why it exists: the Skills are read by agents with a limited context. Without a check they
grew back into monoliths (a 15k-token SKILL.md) and told agents to read the whole
docs/index.html (~86k tokens). Every rule below is one of the standard's rules; an
exception for a single Skill goes in EXCEPTIONS with its reason, never by raising a limit.

Read-only: it never writes a file. Skills under skills/_arquivadas/ are out of scope.
"""
from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SKILLS = REPO / "skills"
ARCHIVE = "_arquivadas"

# Limits of the standard (skills/README.md). Tokens are estimated as characters / 4, the
# same estimate used by the 2026-12 context analysis; real counts run 10-25% higher in pt-BR.
SKILL_MAX_TOKENS = 5000
SKILL_MAX_LINES = 500
DESCRIPTION_MAX_CHARS = 400
# Context budget: AGENTS.md is read by every agent on every task (the 200 lines of the CLAUDE.md
# guidance), and a reference is read whole when its task comes.
AGENTS_MAX_LINES = 200
REFERENCE_MAX_TOKENS = 8000
REFERENCE_SUMMARY_FROM_LINES = 100
SUMMARY_WINDOW_LINES = 30

# Per-Skill exceptions: {"<skill>": {"<rule>": "<reason>"}}. Rules: skill-size,
# description, whole-index, summary, version, reference-size:<file.md>. Keep it empty unless a Skill has a
# real reason.
EXCEPTIONS: dict[str, dict[str, str]] = {}

LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
# Only the architecture reference counts: other index.html files (the animation runtime
# bundle, prototypes) are not docs/index.html. "#<anchor>" and "#…" are placeholders.
INDEX_REF_RE = re.compile(r"docs/index\.html(#\S*)?")
INDEX_ANCHOR_RE = re.compile(r"docs/index\.html#([A-Za-z0-9_-]+)")
# Citations that live outside Markdown links. A path under a Skill must exist (in any tracked file);
# a section title written after a reference in a code comment must be one of its headings, in one of
# the two forms the code uses: ref.md «Title» and ref.md, "Title".
SKILL_PATH_RE = re.compile(r"(?<![\w/.])skills/[A-Za-z0-9_-]+/(?:references|scripts)/[A-Za-z0-9_./-]*[A-Za-z0-9_]")
# A path of code into the scripts of a Skill, in one string or joined piece by piece. The scripts serve only that Skill:
# what another module uses lives in a module at the root.
SKILL_SCRIPTS_RE = re.compile(r"""skills[/\\]+(?P<path>[A-Za-z0-9_-]+)[/\\]+scripts\b"""
                              r"""|["'](?P<joined>clipforge-[A-Za-z0-9_-]+)["']\s*[/,]\s*["']scripts["']""")
COMMENT_RE = re.compile(r"^\s*(#|//|/\*|\*|::)")
PLACEHOLDER_RE = re.compile(r"^[-_./]*[<{*$…]")
CODE_SUFFIXES = (".py", ".cs", ".ts", ".tsx", ".mjs", ".js", ".cjs", ".ps1")
TEXT_SUFFIXES = CODE_SUFFIXES + (".md", ".json", ".html", ".css")
REFERENCE_CITE_RE = re.compile(r"(?<![A-Za-z0-9_-])((?:skills/[A-Za-z0-9_-]+/)?references/[A-Za-z0-9_/-]+\.md)")
TITLE_RE = re.compile(r"""^`?\)?(?:\s*[,:;]?\s*(?:seção|section|§)?\s*«([^»]{1,120})»|,\s*"([^"\n]{1,80})")""")
COMMENT_LEAD_RE = re.compile(r"^\s*(?:///|//|/\*+|\*|#|::)?\s*")
# History and plans name files as they were or will be, not as they are; the checker's own tests
# are full of made-up citations, and the frozen copies of the old queue scripts stay as they were.
CITATION_EXEMPT = re.compile(r"(^|/)CHANGELOG\.md$|^scheduler/tests/fixtures/legacy_queue/|^docs/(melhorias-[^/]*|pendencias)\.md$|^scripts/tests/test_check_skills\.py$")
# metadata.version of the frontmatter, and the newest entry of the CHANGELOG: the first heading or
# top-level bold bullet that starts with a version ("## 1.2.0", "- **1.2.0 (date).**"); "Unreleased"
# headings and undated notes are not versions.
SKILL_VERSION_RE = re.compile(r"^metadata:[ \t]*\n(?:[ \t]+.*\n)*?[ \t]+version:[ \t]*[\"']?([0-9][^\s\"']*)", re.M)
CHANGELOG_VERSION_RE = re.compile(r"^(?:#{2,6}[ \t]+|[-*][ \t]+\*\*)\[?v?(\d+\.\d+\.\d+)", re.M)
SUMMARY_RE = re.compile(r"^\s*(#+\s*)?(\*\*)?(Conteúdo|Sumário|Contents)\b", re.I)
FENCE_RE = re.compile(r"^\s*```")


def slug(heading: str) -> str:
    """GitHub-style heading anchor: lower case, punctuation dropped, spaces to hyphens."""
    text = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return text.replace(" ", "-")


def md_anchors(path: Path) -> set[str]:
    anchors: set[str] = set()
    seen: dict[str, int] = {}
    in_fence = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        m = re.match(r"^#{1,6}\s+(.*?)\s*#*\s*$", line)
        if in_fence or not m:
            continue
        base = slug(m.group(1))
        n = seen.get(base, 0)
        anchors.add(base if n == 0 else f"{base}-{n}")
        seen[base] = n + 1
    return anchors


def html_ids(path: Path) -> set[str]:
    return set(re.findall(r'\bid="([^"]+)"', path.read_text(encoding="utf-8")))


def frontmatter(text: str) -> dict[str, str]:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    fields: dict[str, str] = {}
    if m:
        for line in m.group(1).splitlines():
            kv = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
            if kv:
                fields[kv.group(1)] = kv.group(2).strip().strip('"')
    return fields


def strip_code(text: str) -> list[tuple[int, str]]:
    """Lines outside fenced code blocks, with their 1-based numbers."""
    out, in_fence = [], False
    for i, line in enumerate(text.splitlines(), 1):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append((i, line))
    return out


def headings(path: Path) -> list[str]:
    out, in_fence = [], False
    for line in path.read_text(encoding="utf-8").splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        m = re.match(r"^#{1,6}\s+(.*?)\s*#*\s*$", line)
        if m and not in_fence:
            out.append(m.group(1))
    return out


def plain_title(text: str) -> str:
    """A heading as a comment quotes it: no backticks, no leading number, one space, lower case."""
    text = re.sub(r"^\d+[.)]\s*", "", text.replace("`", "").replace("**", "").strip())
    return " ".join(text.split()).lower()


def has_section(path: Path, title: str) -> bool:
    """The title is a heading of the file, or the start of one (a heading often goes on with a
    detail in parentheses that the citation leaves out), or its anchor."""
    wanted = plain_title(title)
    for heading in headings(path):
        found = plain_title(heading)
        if found == wanted or slug(heading) == title.strip().lower():
            return True
        if found.startswith(wanted) and not found[len(wanted)].isalnum():
            return True
    return False


class Checker:
    def __init__(self, repo: Path = REPO):
        self.repo = repo
        self.skills_dir = repo / "skills"
        self.index = repo / "docs" / "index.html"
        self.index_ids = html_ids(self.index) if self.index.exists() else set()
        self.problems: list[str] = []
        self._anchor_cache: dict[Path, set[str]] = {}
        self._tracked: list[str] | None = None
        self._lines: dict[str, list[str]] = {}

    def problem(self, path: Path, line: int | None, rule: str, msg: str) -> None:
        rel = path.relative_to(self.repo).as_posix()
        where = f"{rel}:{line}" if line else rel
        self.problems.append(f"{where}: [{rule}] {msg}")

    def excepted(self, skill: str, rule: str) -> bool:
        return rule in EXCEPTIONS.get(skill, {})

    # --- links -------------------------------------------------------------------------
    def check_links(self, path: Path) -> None:
        for n, line in strip_code(path.read_text(encoding="utf-8")):
            for target in LINK_RE.findall(line):
                if re.match(r"^[a-z]+:", target) or target.startswith("<"):
                    continue
                file_part, _, anchor = target.partition("#")
                dest = path if not file_part else (path.parent / file_part).resolve()
                if not dest.exists():
                    self.problem(path, n, "link", f"link para arquivo inexistente: {target}")
                    continue
                if not anchor or dest.is_dir():
                    continue
                if dest.suffix == ".md":
                    anchors = self._anchor_cache.setdefault(dest, md_anchors(dest))
                    if anchor.lower() not in anchors:
                        self.problem(path, n, "link", f"âncora inexistente: {target}")
                elif dest.suffix == ".html" and anchor not in html_ids(dest):
                    self.problem(path, n, "link", f"âncora inexistente: {target}")

    def check_index_refs(self, path: Path, skill: str | None) -> None:
        """No whole-index reads: every mention of index.html carries an anchor that exists."""
        for n, line in strip_code(path.read_text(encoding="utf-8")):
            for m in INDEX_REF_RE.finditer(line):
                anchor = m.group(1)
                name = re.match(r"#([A-Za-z0-9_-]*)", anchor).group(1) if anchor else ""
                if anchor and anchor[1:2] in ("<", "…"):
                    continue
                if not name:
                    if not (skill and self.excepted(skill, "whole-index")):
                        self.problem(path, n, "whole-index", "cite a seção do docs/index.html pela âncora (docs/index.html#<secao>), nunca o arquivo inteiro")
                elif name not in self.index_ids:
                    self.problem(path, n, "anchor", f"âncora inexistente no docs/index.html: #{name}")

    # --- skills ------------------------------------------------------------------------
    def skill_dirs(self) -> list[Path]:
        return sorted(p for p in self.skills_dir.iterdir() if p.is_dir() and not p.name.startswith(("_", ".")) and (p / "SKILL.md").exists())

    def check_skill(self, d: Path, routed: set[str]) -> None:
        skill = d.name
        md = d / "SKILL.md"
        text = md.read_text(encoding="utf-8")
        tokens = len(text) / 4
        lines = text.count("\n") + 1
        if (tokens > SKILL_MAX_TOKENS or lines > SKILL_MAX_LINES) and not self.excepted(skill, "skill-size"):
            self.problem(md, None, "skill-size", f"SKILL.md com ~{tokens:.0f} tokens e {lines} linhas (limite {SKILL_MAX_TOKENS} tokens e {SKILL_MAX_LINES} linhas): mova o detalhe para references/")
        fm = frontmatter(text)
        desc = fm.get("description", "")
        if not desc:
            self.problem(md, None, "description", "frontmatter sem description")
        elif len(desc) > DESCRIPTION_MAX_CHARS and not self.excepted(skill, "description"):
            self.problem(md, None, "description", f"description com {len(desc)} caracteres (limite {DESCRIPTION_MAX_CHARS}): diga o que faz e quando usar, sem listar o conteúdo")
        if fm.get("name") != skill:
            self.problem(md, None, "name", f"name do frontmatter ({fm.get('name')!r}) difere da pasta")
        self.check_version(d, text)
        if skill not in routed:
            self.problem(md, None, "routing", "Skill fora da tabela de roteamento do AGENTS.md")
        docs = [md] + sorted((d / "references").glob("*.md")) if (d / "references").is_dir() else [md]
        for doc in docs:
            self.check_links(doc)
            self.check_index_refs(doc, skill)
        for ref in docs[1:]:
            ref_text = ref.read_text(encoding="utf-8")
            if len(ref_text) / 4 > REFERENCE_MAX_TOKENS and not self.excepted(skill, f"reference-size:{ref.name}"):
                self.problem(ref, None, "reference-size", f"reference com ~{len(ref_text) / 4:.0f} tokens (limite {REFERENCE_MAX_TOKENS}): divida por assunto, para quem abre ler só o que precisa")
            ref_lines = ref_text.splitlines()
            if len(ref_lines) > REFERENCE_SUMMARY_FROM_LINES and not self.excepted(skill, "summary"):
                if not any(SUMMARY_RE.match(l) for l in ref_lines[:SUMMARY_WINDOW_LINES]):
                    self.problem(ref, None, "summary", f"reference com {len(ref_lines)} linhas sem sumário («Conteúdo:») nas primeiras {SUMMARY_WINDOW_LINES} linhas")

    def check_version(self, d: Path, text: str) -> None:
        """Rule 10: a Skill has a version and a CHANGELOG, and they say the same number."""
        if self.excepted(d.name, "version"):
            return
        declared = SKILL_VERSION_RE.search(text)
        changelog = d / "CHANGELOG.md"
        if declared is None:
            self.problem(d / "SKILL.md", None, "version", "frontmatter sem metadata.version")
        if not changelog.is_file():
            self.problem(d / "SKILL.md", None, "version", "Skill sem CHANGELOG.md")
            return
        newest = CHANGELOG_VERSION_RE.search(changelog.read_text(encoding="utf-8"))
        if newest is None:
            self.problem(changelog, None, "version", "CHANGELOG sem entrada com versão (## x.y.z ou - **x.y.z …**)")
        elif declared is not None and newest.group(1) != declared.group(1):
            self.problem(changelog, None, "version", f"a primeira entrada é a {newest.group(1)}, o SKILL.md diz {declared.group(1)}: suba os dois juntos")

    def routed_skills(self) -> set[str]:
        agents = self.repo / "AGENTS.md"
        if not agents.exists():
            return set()
        text = agents.read_text(encoding="utf-8")
        m = re.search(r"^## Skill routing\b.*?(?=^## )", text, re.S | re.M)
        section = m.group(0) if m else ""
        return set(re.findall(r"`(clipforge-[a-z0-9-]+)`", section))

    def check_repo_index_anchors(self) -> None:
        """Every index.html#anchor cited anywhere in tracked text files must exist."""
        for rel in self.tracked_files():
            if rel.startswith(f"skills/{ARCHIVE}/") or not rel.endswith((".md", ".py", ".cs", ".ts", ".tsx", ".mjs", ".js", ".cjs", ".ps1", ".json", ".html")):
                continue
            path = self.repo / rel
            for n, line in enumerate(self.lines_of(rel), 1):
                for anchor in INDEX_ANCHOR_RE.findall(line):
                    if anchor not in self.index_ids:
                        self.problem(path, n, "anchor", f"âncora inexistente no docs/index.html: #{anchor}")

    # --- citations outside Markdown links --------------------------------------------------
    def tracked_files(self) -> list[str]:
        """Files Git tracks; every file when the folder is not a repository (the tests)."""
        if self._tracked is None:
            try:
                self._tracked = subprocess.run(["git", "-C", str(self.repo), "ls-files"], capture_output=True,
                                               text=True, encoding="utf-8", check=True).stdout.splitlines()
            except (OSError, subprocess.CalledProcessError):
                self._tracked = sorted(p.relative_to(self.repo).as_posix() for p in self.repo.rglob("*") if p.is_file())
        return self._tracked

    def lines_of(self, rel: str) -> list[str]:
        """The lines of a tracked text file, read once for every repository-wide rule; [] when it
        is missing or not UTF-8."""
        if rel not in self._lines:
            try:
                self._lines[rel] = (self.repo / rel).read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                self._lines[rel] = []
        return self._lines[rel]

    def reference_candidates(self, source: str, cited: str) -> list[Path]:
        """The files a citation may mean: the full path, else the reference of the Skill that holds the
        citing file, else any Skill's reference with that name (code outside a Skill omits the Skill)."""
        if cited.startswith("skills/"):
            return [p for p in [self.repo / cited] if p.is_file()]
        parts = source.split("/")
        if parts[0] == "skills" and len(parts) > 2 and (self.skills_dir / parts[1] / cited).is_file():
            return [self.skills_dir / parts[1] / cited]
        return [p for d in self.skill_dirs() if (p := d / cited).is_file()]

    def check_citations(self) -> None:
        for rel in self.tracked_files():
            if rel.startswith(f"skills/{ARCHIVE}/") or not rel.endswith(TEXT_SUFFIXES) or CITATION_EXEMPT.search(rel):
                continue
            path, lines = self.repo / rel, self.lines_of(rel)
            code = rel.endswith(CODE_SUFFIXES)
            for n, line in enumerate(lines, 1):
                for m in SKILL_PATH_RE.finditer(line):
                    if not PLACEHOLDER_RE.match(line[m.end():]) and not (self.repo / m.group(0)).exists():
                        self.problem(path, n, "citation", f"caminho inexistente: {m.group(0)}")
                if not code:
                    continue
                for m in REFERENCE_CITE_RE.finditer(line):
                    cited = m.group(1)
                    found = self.reference_candidates(rel, cited)
                    if not found:
                        if not cited.startswith("skills/"):       # a full path was reported above
                            self.problem(path, n, "citation", f"reference inexistente: {cited}")
                        continue
                    # the title may wrap to the next comment line
                    tail = " ".join([line[m.end():], *(COMMENT_LEAD_RE.sub("", x) for x in lines[n:n + 2])])
                    title = TITLE_RE.match(tail)
                    if title is None:
                        continue
                    wanted = " ".join((title.group(1) or title.group(2)).split())
                    if not any(has_section(p, wanted) for p in found):
                        self.problem(path, n, "citation", f"seção inexistente em {cited}: «{wanted}»")

    def code_lines(self, rel: str) -> list[tuple[int, str]]:
        """The lines of a code file without comments and docstrings, which may name where something came from."""
        lines, prose = self.lines_of(rel), set()
        if rel.endswith(".py"):
            try:
                tree = ast.parse("\n".join(lines))
            except SyntaxError:
                tree = ast.Module(body=[], type_ignores=[])
            for node in ast.walk(tree):
                if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    prose |= set(range(node.lineno, node.end_lineno + 1))
        return [(n, line) for n, line in enumerate(lines, 1) if n not in prose and not COMMENT_RE.match(line)]

    def check_scripts_stay_home(self) -> None:
        """Rule 13: code outside a Skill never runs, reads or imports skills/<skill>/scripts."""
        for rel in self.tracked_files():
            if rel.startswith(f"skills/{ARCHIVE}/") or not rel.endswith(CODE_SUFFIXES + (".csproj",)) or CITATION_EXEMPT.search(rel):
                continue
            # parsing every code file costs seconds, and commit_paths.py pays it: only the files that name a script folder
            if not any(SKILL_SCRIPTS_RE.search(line) for line in self.lines_of(rel)):
                continue
            for n, line in self.code_lines(rel):
                for m in SKILL_SCRIPTS_RE.finditer(line):
                    skill = m.group("path") or m.group("joined")
                    if not rel.startswith(f"skills/{skill}/"):
                        self.problem(self.repo / rel, n, "skill-scripts", f"código de fora usa os scripts da Skill {skill}: leve o que é comum para um módulo na raiz")

    def check_agents_size(self, agents: Path) -> None:
        lines = len(agents.read_text(encoding="utf-8").splitlines())
        if lines > AGENTS_MAX_LINES:
            self.problem(agents, None, "agents-size", f"AGENTS.md com {lines} linhas (limite {AGENTS_MAX_LINES}): leve o detalhe para uma Skill ou para o docs/index.html")

    def check_channels(self) -> None:
        """The style step the creative Skills share and the versioned channel files (canais/): links only,
        never the style in them. A channel file Git ignores is the user's and is not checked."""
        for rel in self.tracked_files():
            if rel.startswith("canais/") and rel.endswith(".md") and (self.repo / rel).is_file():
                self.check_links(self.repo / rel)
                self.check_index_refs(self.repo / rel, None)

    def run(self) -> list[str]:
        routed = self.routed_skills()
        for d in self.skill_dirs():
            self.check_skill(d, routed)
        if (self.repo / "AGENTS.md").exists():
            self.check_agents_size(self.repo / "AGENTS.md")
        for doc in (self.repo / "AGENTS.md", self.skills_dir / "README.md"):
            if doc.exists():
                self.check_links(doc)
                self.check_index_refs(doc, None)
        for skill in sorted(routed):
            if not (self.skills_dir / skill / "SKILL.md").exists():
                self.problem(self.repo / "AGENTS.md", None, "routing", f"a tabela de roteamento cita uma Skill que não existe: {skill}")
        self.check_channels()
        self.check_repo_index_anchors()
        self.check_citations()
        self.check_scripts_stay_home()
        return self.problems


def main() -> int:
    problems = Checker().run()
    for p in problems:
        print(p)
    print(f"check_skills: {len(problems)} problema(s)" if problems else "check_skills: ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
