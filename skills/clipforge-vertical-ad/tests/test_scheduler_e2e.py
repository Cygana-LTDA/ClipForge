"""Acceptance checks of F1.5 that need the desktop, Blender and real renders (aceites 2, 3, 7 and 8; still
open in docs/pendencias.md). Skipped unless CLIPFORGE_SCHEDULER_E2E=1: run them on the desktop
after real work went through the scheduler, never on a notebook.

They read the real machine history (history.jsonl of %LOCALAPPDATA%\\ClipForge\\scheduler, or
CLIPFORGE_SCHEDULER_E2E_DIR), because the conftest points CLIPFORGE_SCHEDULER_DIR at a private
folder for every test.

The ROUND is the time window of the acceptance run: CLIPFORGE_SCHEDULER_E2E_SINCE_NS and, optionally,
CLIPFORGE_SCHEDULER_E2E_UNTIL_NS (time.time_ns(), the clock of every history line). Aceites 2 and 8 count
only runs that started and ended inside it: on 19/12/2026 aceite 2 passed on two overlapping pairs left in
the history by a round with a TEST table, which said nothing about the real configuration. Without the
window they skip.

- Aceite 2: on the desktop with cpuSlots 2, a build of the vertical ad and an EEVEE preview ran
  together inside the round (needs the per-stage declaration of the build and the room's
  declaration of the preview, job-resources.json v2: with the row's ceilings they never fit).
- Aceite 3: a Blender job and an API animation render never held the GPU at the same time.
- Aceite 7: the same render gives the same frame hashes alone and beside another job. Give the two
  frame-hash files (one per line, as frame-hashes.json or a text list) in
  CLIPFORGE_SCHEDULER_E2E_HASHES_ALONE and CLIPFORGE_SCHEDULER_E2E_HASHES_BESIDE. Use the N1 (Workbench,
  `exact` in the registry) for this exact check: the EEVEE of the N3 does not repeat its pixels even
  alone against alone (19/12/2026, 6 of 6 comparisons), so compare N3 manifests with
  `python -m scene3d.render compare A.json B.json`, which applies the profile's tolerance.
- Aceite 8: two jobs together finish before one after the other. Give the wall time of the pair run
  together and the sum of the two runs alone (seconds) in CLIPFORGE_SCHEDULER_E2E_TOGETHER_S and
  CLIPFORGE_SCHEDULER_E2E_SEQUENTIAL_S. It needs a real overlap inside the round (as aceite 2) and a gain
  of at least CLIPFORGE_SCHEDULER_E2E_MIN_GAIN (default 0.05, 5% of the sequential time): a run that only
  fit into the gaps between the build's stages is noise, not parallelism. If it fails, cpuSlots stays 1 in
  the desktop's machine.json (docs/index.html#agendador-regras), unless the user decides otherwise.
"""
import json
import os
from pathlib import Path

import pytest

import scheduler

pytestmark = pytest.mark.skipif(os.environ.get("CLIPFORGE_SCHEDULER_E2E") != "1",
                                reason="aceites com Blender e render real: só com CLIPFORGE_SCHEDULER_E2E=1 no desktop")

BUILD, PREVIEW = "vertical-ad-render", "blender-preview"


def _real_dir() -> Path:
    override = os.environ.get("CLIPFORGE_SCHEDULER_E2E_DIR")
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache")
    return Path(override) if override else base / "ClipForge" / "scheduler"


def _history():
    hist = scheduler.read_history(_real_dir(), tail_bytes=16 * 1024 * 1024)
    if not hist:
        pytest.skip(f"sem histórico em {_real_dir()}")
    return hist


def _round() -> tuple[int, int]:
    since = os.environ.get("CLIPFORGE_SCHEDULER_E2E_SINCE_NS")
    if not since:
        pytest.skip("informe a janela da rodada: CLIPFORGE_SCHEDULER_E2E_SINCE_NS (e _UNTIL_NS), em time.time_ns()")
    until = os.environ.get("CLIPFORGE_SCHEDULER_E2E_UNTIL_NS")
    return int(since), int(until) if until else 2 ** 63


def round_pairs(history: list[dict], since: int, until: int) -> list[tuple[dict, dict]]:
    """Build and preview pairs that overlapped, both runs started and ended inside [since, until]."""
    inside = [r for r in history if isinstance(r.get("t"), int) and since <= r["t"] <= until]
    return [(a, b) for a, b in scheduler.overlaps(inside) if {a.get("kind"), b.get("kind")} == {BUILD, PREVIEW}]


def test_aceite_2_build_and_eevee_preview_ran_together():
    since, until = _round()
    pairs = round_pairs(_history(), since, until)
    assert pairs, "nenhum build rodou ao lado de uma prévia do Blender dentro da janela da rodada"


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
        pytest.skip("informe CLIPFORGE_SCHEDULER_E2E_HASHES_ALONE e _BESIDE (hashes do N1; o N3 vai pelo render compare)")
    assert _hashes(alone) == _hashes(beside)


def test_aceite_8_two_jobs_together_finish_before_one_after_the_other():
    together, sequential = (os.environ.get(f"CLIPFORGE_SCHEDULER_E2E_{k}_S") for k in ("TOGETHER", "SEQUENTIAL"))
    if not together or not sequential:
        pytest.skip("informe CLIPFORGE_SCHEDULER_E2E_TOGETHER_S e _SEQUENTIAL_S")
    since, until = _round()
    assert round_pairs(_history(), since, until), \
        "sem sobreposição real na rodada: o tempo ganho veio dos intervalos entre etapas, não do paralelismo"
    gain = 1 - float(together) / float(sequential)
    minimum = float(os.environ.get("CLIPFORGE_SCHEDULER_E2E_MIN_GAIN", "0.05"))
    assert gain >= minimum, f"ganho de {gain:.1%}, abaixo de {minimum:.0%}: cpuSlots fica em 1 no machine.json do desktop"
