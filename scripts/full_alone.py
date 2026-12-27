"""A complete validation (`run_tests.py --full`) runs with no other test run beside it (docs/index.html#fila-recursos, «Suítes de teste»).

The lanes let a quick run in beside a --full, and the general one gives the next its turn: the tests of an agent took the memory
and the CPU of the run that decides an integration. So a --full closes the door, waits for whoever is already in the queue
or running, and opens it at the end; who arrives meanwhile waits outside, holding no place in any queue. Two OS locks, released by
the system when the runner dies. Renders and transcriptions do not pass here: the machine queue divides the machine with them."""
from __future__ import annotations

import sys
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scheduler"))
import jobqueue as jq  # noqa: E402

POLL_S = 1.0


@contextmanager
def door(folder: Path, full: bool, say):
    """Around the queue and the tests of one run; yields the seconds it waited, 0 when it went straight in. Entered with nothing of the queues in hand:
    a run that waited here with a lane would hold the very --full it waits for."""
    folder.mkdir(parents=True, exist_ok=True)
    started, said = time.monotonic(), False

    def take(lock, handle, why: str) -> None:
        nonlocal said
        while not lock(handle):
            if not said:
                say(why)
                said = True
            time.sleep(POLL_S)

    with open(folder / "completa-porta.lock", "a+b") as outside, open(folder / "completa-sala.lock", "a+b") as inside:
        if full:
            take(jq._try_lock, outside, "há outra validação completa em curso: espero ela acabar")
            take(jq._try_lock, inside, "validação completa: ninguém mais entra, e espero acabar quem já estava na fila")
        else:
            take(jq.try_lock_shared, outside, "há uma validação completa em curso, que roda sozinha: espero ela acabar, fora da fila")
            take(jq.try_lock_shared, inside, "")
            jq.unlock_shared(outside)
        try:
            yield time.monotonic() - started if said else 0.0
        finally:
            (jq._unlock if full else jq.unlock_shared)(inside)
            if full:
                jq._unlock(outside)
