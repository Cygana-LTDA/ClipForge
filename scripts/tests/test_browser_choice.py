"""Every program that opens a browser looks for it in the same places, in the same order (media/browsers.json).

The programs run for real up to the moment they would open it: a file loaded before them says which browsers this machine
has, and takes the place of puppeteer-core. The order is written here again on purpose: a change in the list changes which
browser draws the videos."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO))
from media import browser  # noqa: E402

CHROME, CHROME_32 = "C:/Program Files/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"
EDGE, EDGE_64 = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe"
CHOSEN = "D:/meu/chrome.exe"
# what CHROME_PATH says, the browsers the machine has, the one that opens
CASES = {
    "all of them": ("", [CHROME, CHROME_32, EDGE, EDGE_64], CHROME),
    "only Chrome": ("", [CHROME], CHROME),
    "only Edge": ("", [EDGE], EDGE),
    "only the 64-bit Edge": ("", [EDGE_64], EDGE_64),
    "the two Edges": ("", [EDGE_64, EDGE], EDGE),
    "none": ("", [], None),
    "CHROME_PATH": (CHOSEN, [CHOSEN, CHROME, EDGE], CHOSEN),
    "CHROME_PATH of a file that is gone": (CHOSEN, [CHROME, EDGE], CHROME),
    "CHROME_PATH and nothing else": (CHOSEN, [CHOSEN], CHOSEN),
    "only the 32-bit Chrome": ("", [CHROME_32], CHROME_32),
    "the 32-bit Chrome after Edge": ("", [CHROME_32, EDGE_64], EDGE_64),
}
MACHINE = r"""
const fs = require('fs'), Module = require('module');
const there = JSON.parse(process.env.BROWSERS_HERE), exists = fs.existsSync, load = Module._load;
fs.existsSync = p => /(chrome|msedge)\.exe$|\/(google-chrome|chromium|Google Chrome)$/.test(String(p)) ? there.includes(String(p)) : exists(p);
Module._load = function (name, ...rest) {
  if (!/puppeteer-core$/.test(name)) return load.call(this, name, ...rest);
  return { launch: async options => { console.log('OPENS ' + options.executablePath); process.exit(0); } };
};
"""
# program -> (its arguments, what it says without a browser)
PROGRAMS = {
    "carousel/motion.cjs": (["{repo}/carousel/canvas.mjs", "motion.json", "saida", "--frames", "0"], "Chrome ou Edge não encontrado. Configure CHROME_PATH."),
    "carousel/svg.cjs": (["a.svg", "a.png"], "Chrome ou Edge não encontrado. Configure CHROME_PATH."),
    "verticalad/renderer/frames.js": (["page.html", "saida", "--list", "1"], "Chrome/Edge not found; set CHROME_PATH"),
    "verticalad/renderer/capfit.js": (["page.html", "--in", "groups.json", "--out", "boxes.json"], "Chrome/Edge not found; set CHROME_PATH"),
    "verticalad/renderer/determinism.cjs": (["page.html", "saida", "--list", "1", "--configs", "current"], "Chrome/Edge not found; set CHROME_PATH"),
    "verticalad/renderer/site.cjs": (["map", "page.html"], "Chrome/Edge not found; set CHROME_PATH"),
    "verticalad/covers/cover.js": (["capa.json"], "Chrome/Edge não encontrado (defina CHROME_PATH)"),
}
FILES = {"machine.cjs": MACHINE, "page.html": "", "a.svg": "<svg/>", "groups.json": '{"items": []}',
         "capa.json": '{"image": "x.png", "out": "capa.jpg"}',
         "motion.json": json.dumps({"document": {"contract": "clipforge.motion-document", "version": 1, "durationFrames": 1, "background": "#111111", "layers": []}, "assets": []})}


def opened(repo: Path, program: str, folder: Path, chosen: str, there: list[str]) -> str:
    env = {k: v for k, v in os.environ.items() if k != "CHROME_PATH"} | {"BROWSERS_HERE": json.dumps(there)} | ({"CHROME_PATH": chosen} if chosen else {})
    args = [a.replace("{repo}", repo.as_posix()) for a in PROGRAMS[program][0]]
    done = subprocess.run(["node", "-r", "./machine.cjs", str(repo / program), *args], cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", timeout=30)
    return done.stdout.partition("OPENS ")[2].strip() or done.stderr


@pytest.mark.parametrize("case", CASES)
def test_python_chooses_as_node_does(monkeypatch, case):
    chosen, there, expected = CASES[case]
    monkeypatch.setenv(browser.ENV, chosen)
    monkeypatch.setattr(browser.os.path, "exists", lambda path: path in there)
    assert browser.find() == expected


@pytest.mark.skipif(not shutil.which("node"), reason="Node não disponível")
@pytest.mark.parametrize("program", PROGRAMS)
def test_a_program_opens_the_browser_of_the_list(tmp_path, program):
    for name, text in FILES.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    for case, (chosen, there, expected) in CASES.items():
        found = opened(REPO, program, tmp_path, chosen, there)
        assert found == expected if expected else PROGRAMS[program][1] in found, case
