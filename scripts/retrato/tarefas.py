"""The list of the tasks. Each file of cases says its own with `@task`."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

GROUPS = ("chaves", "pessoa", "cenario", "biblioteca", "carrossel")
PREPARE = "entradas/tudo"


@dataclass(frozen=True)
class Task:
    run: Callable
    seconds: int            # how long it took and the peak of the memory that only it uses, measured on the desktop: for the order and for the queue
    mib: int

    @property
    def what(self) -> str:
        return (self.run.__doc__ or "").strip().split("\n")[0]


_all: dict[str, Task] = {}


def task(name: str, seconds: int, mib: int):
    def put(run: Callable) -> Callable:
        if name in _all:
            raise RuntimeError(f"duas tarefas com o nome {name}")
        _all[name] = Task(run, seconds, mib)
        return run
    return put


from . import biblioteca, carrossel, cenario, chaves, entradas, pessoa  # noqa: E402,F401  (each one fills the list)

# In the order of the groups. The one that makes the inputs is not a case.
TASKS = dict(sorted(_all.items(), key=lambda kv: (GROUPS.index(kv[0].split("/")[0]) if kv[0] != PREPARE else -1, kv[0])))
