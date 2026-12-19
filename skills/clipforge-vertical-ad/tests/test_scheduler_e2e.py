"""Acceptance checks of F1.5 that need the desktop, Blender and real renders (aceites 2, 3, 7 and 8; still
open in docs/pendencias.md). Skipped unless CLIPFORGE_SCHEDULER_E2E=1: run them on the desktop
after real work went through the scheduler, never on a notebook.

They read the real machine history (history.jsonl of %LOCALAPPDATA%\\ClipForge\\scheduler, or
CLIPFORGE_SCHEDULER_E2E_DIR), because the conftest points CLIPFORGE_SCHEDULER_DIR at a private
folder for every test.

- Aceite 2: on the desktop with cpuSlots 2, a build of the vertical ad and an EEVEE preview ran
  together (needs the F0 numbers in job-resources.json: without them Blender counts as the whole
  machine and never runs beside anything).
- Aceite 3: a Blender job and an API animation render never held the GPU at the same time.
- Aceite 7: the same render gives the same frame hashes alone and beside another job. Give the two
  frame-hash files (one per line, as frame-hashes.json or a text list) in
  CLIPFORGE_SCHEDULER_E2E_HASHES_ALONE and CLIPFORGE_SCHEDULER_E2E_HASHES_BESIDE.
- Aceite 8: two jobs together finish before one after the other. Give the wall time of the pair run
  together and the sum of the two runs alone (seconds) in CLIPFORGE_SCHEDULER_E2E_TOGETHER_S and
  CLIPFORGE_SCHEDULER_E2E_SEQUENTIAL_S; if it fails, cpuSlots stays 1 in the desktop's machine.json
  (docs/index.html#agendador-regras).
"""
import json
import os
from pathlib import Path

import pytest

import scheduler

pytestmark = pytest.mark.skipif(os.environ.get("CLIPFORGE_SCHEDULER_E2E") != "1",
                                reason="aceites com Blender e render real: só com CLIPFORGE_SCHEDULER_E2E=1 no desktop")


def _real_dir() -> Path:
    override = os.environ.get("CLIPFORGE_SCHEDULER_E2E_DIR")
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache")
    return Path(override) if override else base / "ClipForge" / "scheduler"


def _history():
    hist = scheduler.read_history(_real_dir(), tail_bytes=16 * 1024 * 1024)
    if not hist:
        pytest.skip(f"sem histórico em {_real_dir()}")
    return hist


def test_aceite_2_build_and_eevee_preview_ran_together():
    pairs = scheduler.overlaps(_history())
    kinds = [{a.get("kind"), b.get("kind")} for a, b in pairs]
    assert {"vertical-ad-render", "blender-preview"} in kinds, "nenhum build rodou ao lado de uma prévia EEVEE"


def test_aceite_3_never_two_gpu_jobs_at_once():
    hist = _history()
    gpu_kinds = {r.get("kind") for r in hist if "gpu" in (r.get("slots") or [])}
    assert gpu_kinds & {"blender-preview", "blender-cycles"} and "animation-render" in gpu_kinds, \
        "o histórico ainda não tem Blender e render de animação para comparar"
    assert scheduler.overlaps(hist, gpu_only=True) == []


def _hashes(path: str):
    text = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(text)
        return data if isinstance(data, list) else data.get("frames", data)
    except ValueError:
        return [line.strip() for line in text.splitlines() if line.strip()]


def test_aceite_7_same_frame_hashes_alone_and_beside_another_job():
    alone, beside = (os.environ.get(f"CLIPFORGE_SCHEDULER_E2E_HASHES_{k}") for k in ("ALONE", "BESIDE"))
    if not alone or not beside:
        pytest.skip("informe CLIPFORGE_SCHEDULER_E2E_HASHES_ALONE e _BESIDE")
    assert _hashes(alone) == _hashes(beside)


def test_aceite_8_two_jobs_together_finish_before_one_after_the_other():
    together, sequential = (os.environ.get(f"CLIPFORGE_SCHEDULER_E2E_{k}_S") for k in ("TOGETHER", "SEQUENTIAL"))
    if not together or not sequential:
        pytest.skip("informe CLIPFORGE_SCHEDULER_E2E_TOGETHER_S e _SEQUENTIAL_S")
    assert float(together) < float(sequential), "sem ganho: cpuSlots fica em 1 no machine.json do desktop"
