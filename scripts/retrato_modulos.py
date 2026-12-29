"""The portrait of the modules: the proof that moving code from one module to another changes no cache key and no picture
(docs/planos/correcao-modularidade.md). It records what the code answers for about the same inputs that the steps of the plan touch,
and later says, case by case, whether another version of the code still answers the same.

usage (from the root of the repository):
  python scripts/retrato_modulos.py grava   PASTA                     records, once, in a new folder outside Git
  python scripts/retrato_modulos.py confere PASTA [--codigo CHECKOUT]  compares the code of this checkout, or of another one
  python scripts/retrato_modulos.py lista
  options of both: --grupo chaves,pessoa   --tarefa TRECHO   --juntas N;   of confere: --diferencas PASTA_NOVA

`confere` ends with 0 when every case exists and is equal, 1 when one changed, is missing or is left over, 2 when it could not run.

`grava` and `confere` with everything take two to four minutes. For a step, only the groups it touches, one task at a time (the machine is shared):
  step 2: biblioteca              step 3: chaves,pessoa,biblioteca      step 4: chaves,pessoa,cenario
  step 5: chaves,pessoa,cenario   step 6: carrossel                     step 8: biblioteca
  step 7: none (only the API)     step 9: chaves,carrossel,biblioteca
  whoever validates a step, and step 10: all of them
  python scripts/retrato_modulos.py confere PASTA --grupo carrossel --juntas 1

THE RULE. The portrait is never recorded again to make a step pass. A difference is a defect of the step until somebody shows, in words, which
case had to change and why; then that case is judged by hand, and the portrait stays. The cases that a step changes on purpose are the ones that
EXPECTED names. When a step moves a piece, it changes scripts/retrato/enderecos.py, and nothing in the cases.

WHEN IT LEAVES. This program, scripts/retrato/ and scripts/tests/test_retrato_modulos.py leave the repository with step 10 of the plan («Fecho»),
after the last `confere` with everything joined, or when the user gives the plan up. In that last one the only cases that may differ are the ones
of EXPECTED, and each has been judged in writing: what changed, and why it is right; every other case is equal, and none is missing or left
over. They prove a change of address, and with no address left to change they would only be a second suite to keep.

How it works:
- the inputs (recordings made by code, ads, a 3D room, carousels) are made at the first `grava`, in PASTA/entradas, and never again; `confere`
  refuses to run if one byte of them is another;
- each task runs in a process of its own, inside a Job Object that measures the memory of it and of its children, with caches of its own; the whole
  run takes one turn of the machine's queue;
- a key does not depend on the folder of the code, on the machine or on the hour: retrato/caderno.py (Cleaner, Digests) says how, and for each
  thing it takes out scripts/tests/test_retrato_modulos.py has the change it could hide;
- the pictures taken from the screen of the browser, and only they, are compared with a tolerance (caderno.Notebook.screen): 45 dB in each square of
  64 pixels. A difference fainter than that is not seen there; the places and the marks of what is on the screen (rects.json, frames-sigs.json)
  are compared exactly, in obra/dados. What the build makes of them is compared exactly too, because it is made of the recorded ones.
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

for _threads in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_threads, "1")            # before numpy: less memory, and always the same sum

HERE = Path(__file__).resolve()
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent), str(ROOT / "scheduler")]
from retrato import caderno, tarefas  # noqa: E402

INPUTS = "entradas"
SCHEMA = "clipforge.modules-portrait"
# {the start of a case: why a step of the plan changes it}. A change there still fails: it is a list for whoever judges, not a permission.
EXPECTED = {
    "chaves/anuncio/interface/arquivos": "a etapa 9 muda frames.js, e a chave dos quadros muda uma vez (decisão 6 do plano)",
    "biblioteca/lista/voices": "a etapa 2 pode mudar NarrationEngines.cs de pasta, e a ficha diz de onde a voz vem",
}
# What a task may inherit from the shell: the queue is the real one. Any other CLIPFORGE_* would change what is recorded.
KEPT_ENV = ("CLIPFORGE_SCHEDULER_DIR", "CLIPFORGE_RENDER_LOCK_DIR", "CLIPFORGE_WHISPER_LOCK_DIR", "CLIPFORGE_JOB_CLASS", "CLIPFORGE_SCHEDULER_HELD")
SAME_MACHINE = ("python", "numpy", "onnxruntime", "ffmpeg", "node", "browser", "processor")


# ------------------------------------------------------------------ one task, in its process

def child(code: str, task: str, inputs: str, folder: str, work: str, answer: str, reference: str = "") -> int:
    # The folders of this program are not the ones of the code under proof.
    sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() not in (HERE.parent, ROOT / "scheduler")]
    under_proof = caderno.Code(code)
    old = read_index(Path(reference))["cases"] if reference else None
    book = caderno.Notebook(under_proof, task, Path(folder), Path(work), Path(inputs), old, Path(reference) if reference else None)
    error = None
    try:
        with book.digests:
            tarefas.TASKS[task].run(book)
    except BaseException:
        error = traceback.format_exc()
    Path(answer).write_text(json.dumps({"cases": book.cases, "changed": book.changed, "screens": book.screens, "error": error, "addresses": under_proof.used}, ensure_ascii=False), encoding="utf-8")
    return 1 if error else 0


def child_env(work: Path, ticket: str | None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("CLIPFORGE_", "VERTICALADS__", "NODE_PATH", "PYTHONPATH")) or k in KEPT_ENV}
    tmp = str(work / "tmp")
    env |= {"PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1", "TMP": tmp, "TEMP": tmp, "CLIPFORGE_VA_CACHE_DIR": str(work / "cache"),
            "CLIPFORGE_SCENE3D_CACHE": str(work / "cache3d"), "CLIPFORGE_LIBRARY_INDEX": str(work / "biblioteca" / "index.json"),
            # The heuristic that every machine has: OpenCV is optional, and with it the face would depend on what is installed.
            "CLIPFORGE_FACE_DETECTOR": "skin"}
    if ticket:
        env["CLIPFORGE_SCHEDULER_HELD"] = ticket
    return env


def run_tasks(code: Path, names: list[str], inputs: Path, folder: Path, reference: Path | None, together: int, ticket: str | None = None) -> dict[str, dict]:
    """{task: what it answered}, the longest first."""
    from testrunner.execution import Peaks
    from testrunner.process_tree import ProcessTree
    line = sorted(names, key=lambda n: -tarefas.TASKS[n].seconds)
    alive, done, peaks, whole, looked = {}, {}, {n: Peaks() for n in names}, Peaks(), 0.0
    root = Path(tempfile.mkdtemp(prefix="retrato-"))
    started = time.monotonic()
    try:
        while line or alive:
            while line and len(alive) < together:
                name = line.pop(0)
                work = root / name.replace("/", "-")
                (work / "caso").mkdir(parents=True)
                (work / "tmp").mkdir()
                log = open(work / "saida.txt", "wb")
                tree = ProcessTree(0)
                command = [sys.executable, str(HERE), "_tarefa", str(code), name, str(inputs), str(folder), str(work / "caso"), str(work / "resposta.json"),
                           *([str(reference)] if reference else [])]
                tree.start(command, code, child_env(work, ticket), log)
                alive[name] = (tree, work, log, time.monotonic())
            if time.monotonic() - looked > 0.25:
                looked = time.monotonic()
                whole.private_mib = max(whole.private_mib, sum(peaks[n].sample(tree) for n, (tree, *_) in alive.items()))
            for name, (tree, work, log, begun) in list(alive.items()):
                if tree.proc.poll() is None:
                    continue
                log.close()
                peak = peaks[name].private_mib
                tree.close()
                del alive[name]
                try:
                    answer = json.loads((work / "resposta.json").read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    answer = {"cases": {}, "changed": {}, "addresses": {}, "error": f"o processo saiu com {tree.proc.returncode} sem responder"}
                if answer["error"]:
                    answer["error"] += "\n--- o que a tarefa escreveu\n" + (work / "saida.txt").read_text(encoding="utf-8", errors="replace")[-3000:]
                seconds = time.monotonic() - begun
                done[name] = {**answer, "seconds": round(seconds, 1), "peakMiB": round(peak)}
                shutil.rmtree(work, ignore_errors=True)
                say(f"  {name:<24}{len(answer['cases']):>5} casos {seconds:7.1f} s {peak:6.0f} MB"
                    + (f"  {len(answer['changed'])} DIFERENTES" if answer["changed"] else "") + ("  ERRO" if answer["error"] else ""))
            time.sleep(0.05)
    finally:
        for tree, _, log, _ in alive.values():
            tree.kill()
            tree.close()
            log.close()
        shutil.rmtree(root, ignore_errors=True)
    say(f"{time.monotonic() - started:.0f} s ao todo; pico de {whole.private_mib:.0f} MB só das tarefas na RAM")
    return done


def in_the_queue(names: list[str], together: int, work):
    """`work(ticket)` inside one turn of the machine, with the memory measured in its largest tasks: nothing on top of it."""
    import scheduler
    peaks = sorted((tarefas.TASKS[n].mib for n in names), reverse=True)[:together]
    profile = scheduler.load_profile()
    row = scheduler.resolve_need("test-suite", profile, stage="scripts")
    from dataclasses import replace
    slots = max(1, min(together, len(peaks), profile.cpu_slots))
    need = replace(row, cpu_slots=slots, ram_mib=float(sum(peaks)), gpu=False, vram_mib=0.0)
    with scheduler.machine_turn("test-suite", "retrato dos módulos: " + ", ".join(sorted({n.split("/")[0] for n in names})), stage="retrato",
                                label="retrato", need=need, meter=False, estimate_s=float(sum(tarefas.TASKS[n].seconds for n in names)) / slots) as turn:
        return work(turn.ticket)


# ------------------------------------------------------------------ the two commands

def say(text: str) -> None:
    print(text, flush=True)


def read_index(folder: Path) -> dict:
    data = json.loads((folder / caderno.INDEX).read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA:
        raise SystemExit(f"{folder}: não é um retrato dos módulos")
    return data


def inputs_digest(folder: Path) -> str:
    lines = [f"{p.relative_to(folder).as_posix()} {caderno.digest(p.read_bytes())}" for p in sorted(folder.rglob("*")) if p.is_file()]
    return caderno.digest("\n".join(lines).encode())


def versions(code: Path) -> dict:
    def answer(*command: str) -> str:
        try:
            return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
        except OSError:
            return ""
    import importlib.metadata as packages
    # Chrome and Edge update themselves, and draw the carousel: the folder beside each has the version for name.
    programs = [Path(os.environ[v]) for v in ("ProgramFiles", "ProgramFiles(x86)") if os.environ.get(v)]
    browsers = sorted(f"{p.parents[1].name} {p.name}" for root in programs for p in root.glob("*/*/Application/*.*.*.*") if p.is_dir())
    found = {"python": sys.version.split()[0], "ffmpeg": answer("ffmpeg", "-version").split("\n")[0], "node": answer("node", "--version"),
             "browser": ", ".join(browsers), "processor": platform.processor(), "code": answer("git", "-C", str(code), "rev-parse", "HEAD")}
    for package in ("numpy", "onnxruntime"):
        try:
            found[package] = packages.version(package)
        except packages.PackageNotFoundError:
            found[package] = "não instalado"
    return found


def chosen(args) -> list[str]:
    groups = args.grupo.split(",") if args.grupo else list(tarefas.GROUPS)
    unknown = [g for g in groups if g not in tarefas.GROUPS]
    if unknown:
        raise SystemExit(f"não há grupo {', '.join(unknown)}; há {', '.join(tarefas.GROUPS)}")
    names = [n for n in tarefas.TASKS if n.split("/")[0] in groups and (not args.tarefa or args.tarefa in n)]
    if not names:
        raise SystemExit("nenhuma tarefa com este nome; veja `lista`")
    return names


def record(args) -> int:
    folder, names = Path(args.pasta).resolve(), chosen(args)
    if folder.is_relative_to(ROOT) and not folder.relative_to(ROOT).parts[:1] == ("artifacts",):
        raise SystemExit("o retrato fica fora do Git: escolha uma pasta em artifacts/")
    if (folder / caderno.INDEX).exists():
        raise SystemExit(f"{folder} já tem um retrato, e retrato não se regrava (veja o começo deste programa). Para outro, use uma pasta nova")
    if (folder / "imagens").exists():
        raise SystemExit(f"{folder} tem restos de uma gravação que não terminou; apague a pasta `imagens` dela ou use outra")
    folder.mkdir(parents=True, exist_ok=True)

    def work(ticket: str) -> dict[str, dict]:
        if not (folder / INPUTS).exists():
            say("fazendo as entradas (só nesta vez)")
            made = run_tasks(ROOT, [tarefas.PREPARE], folder / INPUTS, folder / f"{INPUTS}.parcial", None, 1, ticket)[tarefas.PREPARE]
            if made["error"]:
                raise SystemExit(made["error"])
            os.replace(folder / f"{INPUTS}.parcial", folder / INPUTS)
        return run_tasks(ROOT, names, folder / INPUTS, folder, None, args.juntas, ticket)
    done = in_the_queue([*names, *([] if (folder / INPUTS).exists() else [tarefas.PREPARE])], args.juntas, work)
    failed = {n: a["error"] for n, a in done.items() if a["error"]}
    if failed:
        for name, error in failed.items():
            say(f"\nERRO em {name}:\n{error}")
        shutil.rmtree(folder / "imagens", ignore_errors=True)
        say("\nnada foi gravado")
        return 2
    index = {"schema": SCHEMA, "version": 1, "recordedAt": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "versions": versions(ROOT),
             "inputs": inputs_digest(folder / INPUTS),
             "tasks": {n: {"cases": len(a["cases"]), "seconds": a["seconds"], "peakMiB": a["peakMiB"], "addresses": a["addresses"]} for n, a in done.items()},
             "cases": {k: v for n in names for k, v in done[n]["cases"].items()}}
    part = folder / (caderno.INDEX + ".parcial")
    part.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(part, folder / caderno.INDEX)
    screens_said(done)
    say(f"{len(index['cases'])} casos gravados em {folder}")
    return 0


def check(args) -> int:
    folder, code = Path(args.pasta).resolve(), Path(args.codigo).resolve()
    if not (code / "verticalad").is_dir():
        raise SystemExit(f"{code} não é uma pasta do ClipForge")
    index = read_index(folder)
    if inputs_digest(folder / INPUTS) != index["inputs"]:
        raise SystemExit("as entradas do retrato mudaram, e a comparação não valeria")
    now = versions(code)
    for what in SAME_MACHINE:
        if now[what] != index["versions"].get(what):
            say(f"ATENÇÃO: {what} mudou desde o retrato, e só isso já pode mudar imagens. Era {index['versions'].get(what)}; é {now[what]}")
    names = chosen(args)
    whole = not args.tarefa
    groups = {n.split("/")[0] for n in names}
    recorded = [n for n in index["tasks"] if n in names or whole and n.split("/")[0] in groups]
    errors = {n: "esta tarefa está no retrato e não existe mais em scripts/retrato" for n in recorded if n not in tarefas.TASKS}
    sides = Path(args.diferencas).resolve() if args.diferencas else folder / f"diferencas-{datetime.datetime.now():%Y%m%d-%H%M%S}"
    if sides.exists():
        raise SystemExit(f"{sides} já existe; escolha uma pasta nova")
    sides.mkdir(parents=True)
    # A task that the portrait does not have runs too: its cases are left over, and fail.
    done = in_the_queue(names, args.juntas, lambda ticket: run_tasks(code, names, folder / INPUTS, sides, folder, args.juntas, ticket))
    errors |= {n: a["error"] for n, a in done.items() if a["error"]}
    wanted = {k: v for k, v in index["cases"].items() if any(k.startswith(f"{n}/") for n in recorded)}
    result = caderno.compare(wanted, {k: v for a in done.values() for k, v in a["cases"].items()}, {k: v for a in done.values() for k, v in a["changed"].items()}, errors)
    report(result, wanted, index, done, code)
    if result["ok"]:
        shutil.rmtree(sides)
        return 0
    (sides / "diferencas.json").write_text(json.dumps({k: v for k, v in result.items() if k != "equal"}, ensure_ascii=False, indent=1), encoding="utf-8")
    say(f"os dois lados de cada diferença: {sides}")
    return 1


def screens_said(done: dict) -> None:
    drawn = [db for a in done.values() for db in a.get("screens", {}).values()]
    other = [db for db in drawn if db != math.inf]
    if drawn:
        say(f"\nimagens da tela do navegador: {len(drawn)}, {len(other)} com outros bytes" + (f"; o quadrado mais distante, {min(other):.1f} dB (mínimo {caderno.SCREEN_DB})" if other else ""))


def report(result: dict, wanted: dict, index: dict, done: dict, code: Path) -> None:
    screens_said(done)
    before = {k: v for t in index["tasks"].values() for k, v in t["addresses"].items()}
    moved = {k: (before[k], v) for a in done.values() for k, v in a["addresses"].items() if before.get(k, v) != v}
    if moved:
        say("\nmudaram de endereço:")
        for piece, (was, now) in sorted(moved.items()):
            say(f"  {piece}: {was} -> {now}")
    say("")
    equal = set(result["equal"])
    for group in tarefas.GROUPS:
        mine = [k for k in wanted if k.startswith(f"{group}/")]
        if mine:
            say(f"{group:<12}{len([k for k in mine if k in equal]):>5} de {len(mine)} iguais")
    for name, error in result["errors"].items():
        say(f"\nERRO em {name}:\n{error}")
    for label, names in (("FALTOU", result["missing"]), ("SOBROU", result["extra"])):
        for name in names:
            say(f"{label}  {name}")
    for name, what in result["changed"].items():
        why = next((w for start, w in EXPECTED.items() if name.startswith(start)), "")
        say(f"MUDOU   {name}: {what['says']}" + (f"\n        esperado no plano, e quem julga é gente: {why}" if why else ""))
    total = [f"{len(result['changed'])} mudaram, {len(result['missing'])} faltaram, {len(result['extra'])} sobraram, {len(result['errors'])} tarefas com erro"]
    say(f"\nTUDO IGUAL: {len(wanted)} casos, código {code}" if result["ok"] else "\nNÃO É IGUAL: " + total[0])


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["_tarefa"]:
        return child(*argv[1:])
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], epilog="A regra e o uso estão no começo do arquivo.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("lista", help="os grupos e as tarefas")
    for name, what in (("grava", "grava o retrato, uma vez só, numa pasta nova"), ("confere", "compara o código com o retrato")):
        p = commands.add_parser(name, help=what)
        p.add_argument("pasta")
        p.add_argument("--grupo", help=f"um ou mais, com vírgula: {', '.join(tarefas.GROUPS)}")
        p.add_argument("--tarefa", help="só as tarefas com este trecho no nome")
        p.add_argument("--juntas", type=int, default=3, help="tarefas ao mesmo tempo (padrão 3)")
        if name == "confere":
            p.add_argument("--codigo", default=str(ROOT), help="outra pasta de trabalho do ClipForge (padrão: esta)")
            p.add_argument("--diferencas", help="pasta nova para os dois lados de cada diferença")
    args = parser.parse_args(argv)
    if args.command == "lista":
        for name, task in tarefas.TASKS.items():
            say(f"{name:<24}~{task.seconds:>4} s ~{task.mib:>5} MB  {task.what}")
        return 0
    if args.juntas < 1:
        parser.error("--juntas é de 1 para cima")
    return {"grava": record, "confere": check}[args.command](args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit as stop:
        if isinstance(stop.code, str):
            print(stop.code, file=sys.stderr)
            sys.exit(2)
        raise
