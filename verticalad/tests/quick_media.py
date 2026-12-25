"""What makes the tests of the ad quicker without touching the ad (docs/index.html#testes-anuncio-rapidos). It is
switched on by conftest.py, inside the pytest process, and by nothing else: no script imports this file.

The page tests open the chrome-headless-shell the animation engine installed. The everyday Chrome takes about a second
per picture of a page that scrolls. The fixtures `everyday_browser` and `common_chrome` give a test the browser of a delivery."""
from __future__ import annotations

import os
from pathlib import Path

ENV = "CHROME_PATH"


def common_chrome() -> str | None:
    paths = (Path(f"C:/Program Files{x86}/Google/Chrome/Application/chrome.exe") for x86 in ("", " (x86)"))
    return next((str(p) for p in paths if p.is_file()), None)


def use_test_browser(shell: Path | None) -> str | None:
    """Points the renderer to the test browser. Returns what to tell the person when there is none; nothing is downloaded.
    A CHROME_PATH that is already set was chosen by someone and wins."""
    if ENV in os.environ:
        return None
    if shell is None:
        return ("chrome-headless-shell não instalado: os testes de página usam o Chrome comum e demoram mais "
                "(scripts/setup-animation.ps1 instala)")
    os.environ[ENV] = str(shell)
    return None
