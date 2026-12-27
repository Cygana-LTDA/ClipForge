"""Where this module is on the machine: its folders, the main checkout behind a git worktree, the Node modules of the renderer and
the data files its pages read."""
from __future__ import annotations

import json
import os
from pathlib import Path

import media_tools

MODULE_DIR = Path(__file__).resolve().parents[2]      # verticalad/: renderer/, template/, covers/
# The brand kits are content of the Skill. The one place that names their folder (covers/cover.js has the same
# path in Node; tests/recorte/test_cover.py compares the two).
BRANDS_DIR = MODULE_DIR.parent / "skills" / "clipforge-vertical-ad" / "brands"


def _main_checkout(start: Path) -> Path | None:
    """The main checkout of the git worktree that holds `start`, or None (not a worktree, or unreadable).

    A worktree's root has a `.git` FILE ("gitdir: <main>/.git/worktrees/<name>"); that folder's
    `commondir` points to the shared `<main>/.git`, whose parent is the main checkout. Read without
    running git (the scripts must not depend on it being on PATH)."""
    for root in [start, *start.parents]:
        marker = root / ".git"
        if marker.is_dir():
            return None                      # the main checkout itself (or a plain clone)
        if not marker.is_file():
            continue
        try:
            text = marker.read_text(encoding="utf-8").strip()
            if not text.startswith("gitdir:"):
                return None
            gitdir = Path(text[len("gitdir:"):].strip())
            common = (gitdir / (gitdir / "commondir").read_text(encoding="utf-8").strip()).resolve()
        except OSError:
            return None
        return common.parent if common.name == ".git" else None
    return None


def renderer_ready(renderer: Path) -> bool:
    """True when the renderer's Node modules (puppeteer-core) can be loaded by `node` children.

    The renderer's own node_modules wins. A git worktree has none (node_modules is ignored by Git and
    `npm install` is a download, which needs the user's authorization): then the MAIN checkout's copy is
    used, through NODE_PATH in this process's environment (every renderer script loads it with
    require(), which honours NODE_PATH; the children inherit it), but only when that checkout's
    package-lock.json is byte-identical to ours, so the pinned puppeteer-core version (and the frames
    it draws) is the same. Before this, agents in worktrees made a directory junction by hand, which a
    careless cleanup (rm -rf) would follow into the main checkout."""
    if (renderer / "node_modules" / "puppeteer-core").exists():
        return True
    main = _main_checkout(renderer.resolve())
    if main is None:
        return False
    try:
        rel = renderer.resolve().relative_to(_worktree_root(renderer))
    except ValueError:
        return False
    # The second folder is where the renderer lived before 22/12/2026: a main checkout still on that version
    # serves its worktrees. Remove it when the three machines are on the new version.
    for other in (main / rel, main / "skills" / "clipforge-vertical-ad" / "renderer"):
        modules = other / "node_modules"
        try:
            same_lock = (other / "package-lock.json").read_bytes() == (renderer / "package-lock.json").read_bytes()
        except OSError:
            continue
        if same_lock and (modules / "puppeteer-core").exists():
            break
    else:
        return False
    paths = [p for p in os.environ.get("NODE_PATH", "").split(os.pathsep) if p]
    if str(modules) not in paths:
        os.environ["NODE_PATH"] = os.pathsep.join([str(modules), *paths])
        media_tools.log(f"renderer: usando o node_modules da checkout principal ({modules})")
    return True


def renderer_missing(renderer: Path) -> str:
    """The message of a build that cannot load the renderer's modules: what is missing and the command,
    which the agent only runs with the user's OK (npm install downloads puppeteer-core)."""
    main = _main_checkout(renderer.resolve())
    why = f"faltam os módulos do renderizador em {renderer / 'node_modules'}"
    if main is not None:
        why += (f"; esta é uma worktree e a checkout principal ({main}) não serve: não tem node_modules ou o "
                "package-lock.json dela é diferente do daqui")
    return f"{why}. Com o OK do usuário (baixa o puppeteer-core), rode uma vez: npm install --prefix \"{renderer}\""


def _worktree_root(start: Path) -> Path:
    for root in [start.resolve(), *start.resolve().parents]:
        if (root / ".git").exists():
            return root
    raise ValueError(f"{start} is not inside a git checkout")


def write_js(path: Path, name: str, obj) -> None:
    path.write_text(f"window.{name} = {json.dumps(obj, ensure_ascii=False, indent=1)};\n", encoding="utf-8")
