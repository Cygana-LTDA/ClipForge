"""Does YouTube still work with the yt-dlp of this machine?

usage:
  .venv/Scripts/python.exe worker/youtube/health.py

Compares the installed yt-dlp with the one pinned in worker/requirements.txt and with the newest stable one on PyPI, and
asks YouTube once for the formats of a public video, without downloading media. The answer goes to the screen and to
data/youtube-health.json, where the API reads it; the API runs this program once a day (docs/index.html#fonte-saude).
It never updates anything, never uses cookies, and sends nothing about the user or the project.

Exit code: 0 working; 1 outdated; 3 YouTube refused now, which is not a defect; 4 no internet; 5 it could not tell.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PYPI = "https://pypi.org/pypi/yt-dlp/json"
# "Big Buck Bunny", from the Blender Foundation: the first video in yt-dlp's own YouTube tests.
VIDEO = "https://www.youtube.com/watch?v=YE7VzlLtp-4"
EXIT = {"working": 0, "outdated": 1, "refused": 3, "offline": 4, "unknown": 5}
MESSAGES = {
    "working": "O YouTube respondeu e há vídeo para baixar.",
    "outdated": "O YouTube mudou e o yt-dlp ficou desatualizado. Os downloads do YouTube vão falhar até ele ser atualizado.",
    "degraded": "O YouTube mudou e o yt-dlp ficou desatualizado. Ainda baixa, mas perdeu parte das qualidades.",
    "refused": "O YouTube recusou a consulta agora. Não é defeito e costuma passar sozinho.",
    "offline": "Não houve resposta da internet para verificar.",
    "unknown": "A verificação não terminou. O motivo está no log local.",
}

# The same four kinds as YtDlpFailures.cs. tests/fixtures/ytdlp-errors.json keeps both sides equal.
REFUSED = re.compile(r"Sign in to confirm you.{1,3}re not a bot|requiring a captcha|rate-limited by YouTube|HTTP Error 429", re.I)
OFFLINE = re.compile(r"getaddrinfo failed|Failed to resolve|Name or service not known|Could not resolve host|"
                     r"Network is unreachable|Failed to establish a new connection|timed out", re.I)
OUTDATED = re.compile(r"challenge solving failed|Signature solving failed|(?<!and )only images are available|"
                      r"No video formats found", re.I)


def classify(output: str, provider: str = "youtube") -> str:
    # A warning may tell of a request that worked when repeated: the errors decide, when there is one.
    cause = "\n".join(line for line in output.splitlines() if line.startswith("ERROR:")) or output
    if provider == "youtube" and REFUSED.search(cause):
        return "refused"
    if OFFLINE.search(cause):
        return "offline"
    return "outdated" if provider == "youtube" and OUTDATED.search(output) else "other"


def order(version: str) -> tuple[int, ...]:
    """PyPI writes 2026.12.6 where yt-dlp writes 2026.12.06."""
    return tuple(int(part) for part in re.findall(r"\d+", version))


def pinned_version(requirements: Path) -> str | None:
    found = re.search(r"^yt-dlp(?:\[[^\]]*\])?==([\w.]+)", requirements.read_text(encoding="utf-8"), re.M)
    return found and found[1]


def latest_version() -> str | None:
    """The newest stable version, or None when PyPI does not answer: that alone is not a problem."""
    try:
        with urllib.request.urlopen(PYPI, timeout=15) as answer:
            return str(json.load(answer)["info"]["version"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def version_message(installed: str | None, pinned: str | None, latest: str | None) -> str | None:
    if installed and pinned and order(installed) != order(pinned):
        return (f"Esta máquina tem o yt-dlp {installed} e o ClipForge pede o {pinned}. "
                "Siga «Atualizar uma instalação» no README.")
    if latest and pinned and order(latest) > order(pinned):
        return f"Já existe o yt-dlp {latest}; o ClipForge pede o {pinned}. Só é problema se os downloads pararem."
    return None


def run(command: list[str], timeout: float) -> tuple[int, str, str]:
    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                          stdin=subprocess.DEVNULL, env={**os.environ, "PYTHONUTF8": "1"},
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return done.returncode, done.stdout, done.stderr


def probe(ytdlp: list[str], runtime: str | None, video: str) -> tuple[str, str, str]:
    """(status, message, raw output). One request for the formats; nothing is downloaded or tried again."""
    if runtime is None:
        return "unknown", "Falta o Deno ou o Node.js para verificar o YouTube.", ""
    try:
        code, out, err = run([*ytdlp, "--no-config", "--no-playlist", "--simulate", "--dump-single-json",
                              "--socket-timeout", "20", "--retries", "1", "--js-runtimes", runtime, video], 150)
    except subprocess.TimeoutExpired:
        return "offline", MESSAGES["offline"], "timed out"
    except OSError as error:
        return "unknown", MESSAGES["unknown"], str(error)
    if code:
        kind = classify(err)
        status = "unknown" if kind == "other" else kind
        return status, MESSAGES[status], err
    try:
        formats = json.loads(out).get("formats") or []
    except (ValueError, AttributeError):
        return "unknown", MESSAGES["unknown"], err
    if not any((item.get("vcodec") or "none") != "none" for item in formats):
        return "outdated", MESSAGES["outdated"], err
    return ("outdated", MESSAGES["degraded"], err) if OUTDATED.search(err) else ("working", MESSAGES["working"], err)


def read_state(path: Path) -> dict:
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        return state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        return {}


def merge(before: dict, now: dict) -> dict:
    """A refusal or a day without internet says nothing about the version: what was known of this one stays."""
    same = before.get("installedVersion") == now["installedVersion"]
    if now["status"] in ("refused", "offline", "unknown") and before.get("status") == "outdated" and same:
        return {**now, **{key: before.get(key) for key in ("status", "message", "statusAt")}}
    return now


def write_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        pending.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)


def default_python() -> str:
    local = REPO / ".venv" / "Scripts" / "python.exe"
    return str(local) if local.is_file() else sys.executable


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Confere se o yt-dlp desta máquina ainda lê o YouTube, sem baixar mídia.")
    ap.add_argument("--state", type=Path, default=REPO / "data" / "youtube-health.json", help="onde gravar o resultado")
    ap.add_argument("--python", default=default_python(), help="Python que tem o yt-dlp (padrão: o .venv do repositório)")
    ap.add_argument("--yt-dlp", help="executável do yt-dlp, no lugar do módulo Python")
    ap.add_argument("--js-runtime", choices=("deno", "node"), help="runtime JavaScript (padrão: Deno e, sem ele, Node.js)")
    ap.add_argument("--video", default=VIDEO, help="vídeo público consultado")
    ap.add_argument("--exit-zero", action="store_true", help="termina em 0 sempre que a verificação rodou (uso da API)")
    options = ap.parse_args(argv)

    ytdlp = [options.yt_dlp] if options.yt_dlp else [options.python, "-m", "yt_dlp"]
    try:
        code, out, _ = run([*ytdlp, "--version"], 60)
        installed = out.strip() if code == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        installed = None
    if installed is None:
        status, message, raw = "unknown", "O yt-dlp não abriu nesta máquina. Rode scripts/setup.ps1.", ""
    else:
        runtime = options.js_runtime or next((name for name in ("deno", "node") if shutil.which(name)), None)
        status, message, raw = probe(ytdlp, runtime, options.video)
    pinned, latest = pinned_version(REPO / "worker" / "requirements.txt"), latest_version()
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    state = merge(read_state(options.state), {
        "status": status, "message": message, "statusAt": at, "checkedAt": at, "installedVersion": installed,
        "pinnedVersion": pinned, "latestVersion": latest, "versionMessage": version_message(installed, pinned, latest)})
    write_state(options.state, state)

    print(f"{status}: {message}")
    if state["status"] != status:
        print(f"{state['status']}: {state['message']} (desde {state['statusAt']})")
    print(f"yt-dlp instalado {installed or '?'}, pedido {pinned or '?'}, último estável {latest or '?'}")
    if state["versionMessage"]:
        print(state["versionMessage"])
    if status != "working" and raw.strip():
        print(raw.strip(), file=sys.stderr)
    return 0 if options.exit_zero else EXIT[state["status"]]


if __name__ == "__main__":
    sys.exit(main())
