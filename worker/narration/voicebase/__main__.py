"""`python -m worker.narration.voicebase <comando>`; passos em
skills/clipforge-narration-producer/references/voice-base.md."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import coverage, script_gen


def _coverage(args) -> int:
    script = script_gen.load(args.source)
    problems = coverage.validate(script)
    counts = {} if problems else coverage.sound_counts(
        [coverage.plain(text) for text in coverage.recorded_texts(script)], script.get("foreignWords") or [])
    print(json.dumps({"problems": problems, "sounds": counts}, ensure_ascii=False, indent=2))
    return 1 if problems else 0


def _script(args) -> int:
    print(json.dumps(script_gen.generate(args.source, args.output), ensure_ascii=False))
    return 0


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="voicebase", description="Base de referência da voz clonada.")
    commands = root.add_subparsers(dest="command", required=True)
    check = commands.add_parser("coverage", help="confere a fonte de frases do roteiro")
    check.add_argument("--source", type=Path, required=True)
    check.set_defaults(run=_coverage)
    generate = commands.add_parser("roteiro", help="gera o roteiro de gravação")
    generate.add_argument("--source", type=Path, required=True)
    generate.add_argument("--output", type=Path, required=True)
    generate.set_defaults(run=_script)
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return args.run(args)
    except (ValueError, OSError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
