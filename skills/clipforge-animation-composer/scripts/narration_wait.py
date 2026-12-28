"""What the composer shows while the API works: which voices are being checked, and what a job is doing or waiting for."""
from __future__ import annotations

import sys
import time
from collections.abc import Callable
from typing import Any

from narrative_file import ComposerError

ACTIVE = ("queued", "running")


def show(text: str) -> None:
    """One line that is rewritten on a terminal; in a log, where nothing is rewritten, one line per message."""
    if sys.stderr.isatty():
        print(f"\r{text:<110}", end="", file=sys.stderr, flush=True)
    else:
        print(text, file=sys.stderr, flush=True)


class Progress:
    """Says what is happening, without repeating the same line in a log."""

    def __init__(self, every: float = 30):
        self.started = time.time()
        self.every = every
        self.last: tuple[str, float] = ("", 0.0)

    def say(self, text: str) -> None:
        now = time.time()
        if text == self.last[0] and now - self.last[1] < self.every and not sys.stderr.isatty():
            return
        self.last = (text, now)
        show(f"{int(now - self.started)} s · {text}")

    def end(self) -> None:
        if self.last[0] and sys.stderr.isatty():
            print(file=sys.stderr)


def job_line(job: dict[str, Any]) -> str:
    """«na fila: Esperando outro trabalho terminar no computador.» or «rodando: Renderizando 40%»."""
    if job["status"] == "queued":
        return f"na fila: {job.get('waitReason') or 'esperando a vez'}"
    names = {"running": "rodando", "completed": "pronto", "failed": "falhou", "cancelled": "cancelado"}
    detail = " ".join(part for part in (job.get("stage") or "", f"{job.get('progress') or 0}%") if part)
    return f"{names.get(job['status'], job['status'])}: {detail}"


def voice_catalog(api: Any, sleep: Callable[[float], None] = time.sleep, timeout: float = 900) -> list[dict[str, Any]]:
    """GET /api/narration-models. On a new copy of the server the first answer checks some 18 GB of weights, for minutes: the
    short read says which models are still being checked, so the wait is seen."""
    progress = Progress()
    while True:
        catalog = api.get_json("/api/narration-models?wait=false")
        checking = [model["id"] for model in catalog if model.get("checking")]
        if not checking:
            progress.end()
            return catalog
        if time.time() - progress.started > timeout:
            raise ComposerError(f"as vozes ainda estão sendo conferidas depois de {int(timeout)} s: {', '.join(checking)}. "
                                "A conferência continua na API; repita daqui a pouco.")
        progress.say(f"conferindo os arquivos das vozes (só na primeira vez de cada servidor): faltam {', '.join(checking)}")
        sleep(2)


def narration_line(api: Any, state: dict[str, Any]) -> str:
    """What the narration of a production is doing now: the voice, then the Whisper pass over it."""
    transcript = (state.get("currentRevision") or {}).get("transcript") or {}
    jobs = state.get("jobs") or []
    name, job_id = "voz", None
    if transcript.get("status") in ACTIVE:
        name, job_id = "transcrição", transcript.get("jobId")
    elif active := next((job for job in jobs if job["status"] in ACTIVE), None):
        job_id = active["id"]
    if job_id is None:
        return "narração: " + (transcript.get("status") or (jobs[0]["status"] if jobs else "começando"))
    # Only this route says why a job waits.
    return f"{name} {job_line(api.get_json(f'/api/jobs/{job_id}'))}"


def narration_failure(state: dict[str, Any]) -> str | None:
    """Why the narration will not finish, or None while it still can."""
    transcript = (state.get("currentRevision") or {}).get("transcript") or {}
    if transcript.get("status") in ("failed", "cancelled"):
        return f"transcrição {transcript['status']}: {transcript.get('errorMessage') or 'sem detalhe'}"
    jobs = state.get("jobs") or []
    if not state.get("currentRevision") and jobs and jobs[0]["status"] in ("failed", "cancelled"):
        return f"voz {jobs[0]['status']}: {jobs[0].get('errorMessage') or 'sem detalhe'}"
    return None


def audio_line(audio: dict[str, Any]) -> str:
    """The audio report of a render (docs/index.html#animacao-audio) in one line."""
    def level(name: str, unit: str) -> str:
        value = audio.get(name)
        return "?" if value is None else f"{value:.1f} {unit}"
    return (f"áudio: {', '.join(audio.get('sources') or []) or 'sem fontes'}; ajuste {audio.get('normalization')}; "
            f"volume {level('inputIntegratedLufs', 'LUFS')} → {level('outputIntegratedLufs', 'LUFS')}; "
            f"pico {level('inputTruePeakDb', 'dBTP')} → {level('outputTruePeakDb', 'dBTP')}")
