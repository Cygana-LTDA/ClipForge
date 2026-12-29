"""docs/index.html cites only what exists: links, anchors, source files and `python -m` modules.

The text is written by hand and the code moves under it. A rule here asks only what a program can be sure of: a name with a
placeholder, a shortened path or a file that is born while the program runs is left out, and the reader judges those."""
import html
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SOURCE = r"[\w-]+(?:/[\w.-]+)+\.(?:py|cs|csproj|ts|tsx|mjs|cjs|ps1)"


def problems(page: str, folder: Path) -> list[str]:
    repo, found = folder.parent, []
    ids = re.findall(r'\bid="([^"]+)"', page)
    found += [f"id repetido: {name}" for name in sorted({name for name in ids if ids.count(name) > 1})] if len(ids) != len(set(ids)) else []
    exists: dict[Path, bool] = {}

    def there(path: Path) -> bool:
        return exists.setdefault(path, path.exists())

    for number, line in enumerate(page.splitlines(), 1):
        for target in re.findall(r'(?:href|src)="([^"]+)"', line):
            file, _, anchor = target.partition("#")
            if not file and anchor not in ids:
                found.append(f"linha {number}: âncora inexistente: #{anchor}")
            elif file and not re.match(r"[a-z]+:", file) and not there(folder / file):
                found.append(f"linha {number}: arquivo inexistente: {file}")
        for code in re.findall(r"<code[^>]*>(.*?)</code>", line):
            code = html.unescape(re.sub(r"<[^>]+>", "", code)).strip()
            if re.fullmatch(SOURCE, code) and there(repo / code.split("/")[0]) and "/dist/" not in code and not there(repo / code):
                found.append(f"linha {number}: arquivo inexistente: {code}")
            for module in re.findall(r"python(?:\.exe)? -m ([a-z_][\w.]*)", code):
                place = repo / module.replace(".", "/")
                if there(repo / module.split(".")[0]) and not (there(place.with_name(place.name + ".py")) or there(place / "__main__.py")):
                    found.append(f"linha {number}: python -m {module} não abre")
    return found


def test_reference_cites_only_what_exists():
    page = (REPO / "docs/index.html").read_text(encoding="utf-8")
    assert problems(page, REPO / "docs") == []


def test_each_wrong_name_is_told(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "som/voz").mkdir(parents=True)
    (tmp_path / "som/voz/fala.py").write_text("", encoding="utf-8")
    right = ('<h2 id="som">Som</h2><a href="#som">x</a> <code>som/voz/fala.py</code> <code>python -m som.voz.fala</code> <code>data/x/y.py</code>')
    assert problems(right, tmp_path / "docs") == []
    wrong = ('<h2 id="som">Som</h2><h2 id="som">Som</h2>\n<a href="#sumiu">x</a> <a href="outra.html#a">x</a>\n'
             '<code>som/voz/canto.py</code>\n<code>python -m som.voz.canto</code>')
    assert problems(wrong, tmp_path / "docs") == [
        "id repetido: som", "linha 2: âncora inexistente: #sumiu", "linha 2: arquivo inexistente: outra.html",
        "linha 3: arquivo inexistente: som/voz/canto.py", "linha 4: python -m som.voz.canto não abre"]
