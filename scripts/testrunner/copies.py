"""The same request in a copy of the repository (`--commit`, `--alone`): what goes to the copy and to the runner that
is in it."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import time
from datetime import datetime
from pathlib import Path

import changed_tests
import commit_paths
import deliveries
import jobqueue as jq
from testrunner import changes, common, execution


def run_on_commit(options: argparse.Namespace, args: list[str]) -> int:
    """The same request, by the runner of the commit, inside a copy of it (commit_checkout.py). The child waits for
    its turns like any other run; here only the copy is made."""
    import commit_checkout as cc
    if options.list or options.status:
        raise common.UsageError("--commit não vale com --list nem com --status")
    parts = bool(options.take or options.take_lines or options.pick or options.patch)
    if options.alone and (options.commit or options.base or not options.changed or not (options.suites or parts)):
        raise common.UsageError("--alone vale com --changed e os seus caminhos, sem --commit nem --base")
    mine = changes.named_files(options.suites) if options.alone else []
    python = common.find_python()
    main_root = common.main_checkout()
    started = time.monotonic()
    try:
        chosen = commit_paths.asked_parts(mine, options, lambda name: commit_paths.relative(common.ROOT, str(common.ROOT / name)))
        with cc.kept_checkout(common.ROOT, options.commit or "HEAD", common.lock_dir() / "copias", jq._try_lock, jq._unlock,
                            [common.ROOT] + ([main_root] if main_root else [])) as (copy, commit, missing):
            if missing:
                common.say(f"sem node_modules em {', '.join(missing)}: o package-lock.json do commit não é o de nenhum checkout")
            for name in mine:
                cc.put(common.ROOT / name, copy / name)
            if parts:
                names, notes = cc.put_parts(common.ROOT, copy, commit, mine, chosen)
                mine = list(dict.fromkeys([*mine, *names]))
                if not mine:
                    raise common.UsageError("nada muda com esses trechos")
                for note in notes:
                    common.say(note)
            if warning := cc.anchors_left_out(common.ROOT, copy, mine):
                common.say(warning)
            about = copy.parent / "entrega.json"
            about.write_text(json.dumps({"commit": commit, "worktree": str(common.ROOT), "taken": time.time(),
                                         "files": {name: deliveries.sha(copy / name) for name in mine}}), encoding="utf-8")
            ask = mine or list(options.suites)
            if options.changed:
                ask.insert(0, "--changed")
                if options.base or not (options.suites or mine):
                    # read here: the copy has no branch besides main
                    base = options.base or f"{commit}~1"
                    ask += ["--base", cc.git(common.ROOT, "rev-parse", "--verify", f"{base}^{{commit}}")]
            if options.full:
                ask.append("--full")
            if options.ram_mib is not None:
                ask += ["--ram-mib", str(options.ram_mib)]
            if options.measure or options.report:       # the report outlives the copy
                report = options.report or common.ROOT / "artifacts" / "test-runs" / datetime.now().strftime("%Y%m%d-%H%M%S")
                ask += ["--measure", "--report", str(Path(report).resolve())]
            if options.no_reuse:
                ask.append("--no-reuse")
            env = common.child_env(python)
            env.pop(common.DELIVERY_ENV, None)
            env[common.ORIGIN_ENV] = str(common.ROOT)
            env[changed_tests.BASE_ENV] = changed_tests.branch_base(common.ROOT, options.commit or "HEAD") or ""
            if mine and not options.no_reuse and not options.measure and not options.report:
                env[common.DELIVERY_ENV] = str(about)
            if (options.changed or options.full or {"library", "animation-e2e"} & set(options.suites)) \
                    and (copy / "animation" / "node_modules").is_dir():
                # not versioned, and the library's tests read it
                built = execution.run_process([shutil.which("npm") or "npm", "run", "build"], copy / "animation", env, 0, execution.Peaks())
                if built:
                    common.say("animation: o build do commit falhou")
                    return built
            common.say(f"cópia do commit {commit[:8]} pronta em {time.monotonic() - started:.0f} s: {copy}")
            return execution.run_process([python, str(copy / "scripts" / "run_tests.py"), *ask, *(["--", *args] if args else [])],
                                         copy, env, 0, execution.Peaks())
    except (cc.CheckoutError, commit_paths.Refused, re.error) as error:
        raise common.UsageError(str(error)) from error
