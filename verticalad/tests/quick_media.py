"""What makes the tests of the ad quicker without touching the ad (docs/index.html#testes-anuncio-rapidos). Both are
switched on by conftest.py, inside the pytest process, and by nothing else: no field, flag or environment variable of the
program reaches them, and no script imports this file.

- the page tests open the chrome-headless-shell the animation engine installed. The everyday Chrome takes about a second
  per picture of a page that scrolls. The fixtures `everyday_browser` and `common_chrome` give a test the browser of a delivery;
- FFmpeg is told to encode H.264 in a hurry when the process starts. The scripts keep asking for the delivery quality, so
  what the tests read in commands, receipts and cache keys is the real thing. The fixture `final_quality` turns it off."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

ENV = "CHROME_PATH"
SLOW = ("medium", "slow")
# ultrafast alone would drop the B-frames, the CABAC, the 8x8 transform and the keyframe at a scene cut. The blocks are
# joined around exactly those (reordered timestamps, parameter sets, closed groups), so they stay.
HURRY = ["-preset", "ultrafast", "-bf", "3", "-coder", "1", "-sc_threshold", "40", "-x264-params", "8x8dct=1"]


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


def hurried(args):
    """The same FFmpeg command with a quick H.264 encode. Any other command comes back as it was."""
    if not isinstance(args, (list, tuple)) or not args or Path(str(args[0])).stem.lower() != "ffmpeg":
        return args
    out, slow = [], False
    for i, arg in enumerate(args):
        previous = args[i - 1] if i else None
        if arg == "-preset" and i + 1 < len(args) and args[i + 1] in SLOW:
            out += HURRY
            slow = True
        elif not (previous == "-preset" and arg in SLOW):
            out.append(arg)
    if not slow and "libx264" in args and not {"-preset", "-qp", "-bf", "-x264-params"} & set(map(str, args)):
        at = out.index("libx264") + 1           # no preset is medium
        out[at:at] = HURRY
    return out


class Popen(subprocess.Popen):
    """subprocess.run, check_output and the rest open their processes through subprocess.Popen."""

    def __init__(self, args, *rest, **kwargs):
        super().__init__(hurried(args), *rest, **kwargs)
