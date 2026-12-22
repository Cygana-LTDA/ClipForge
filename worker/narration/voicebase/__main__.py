"""`python -m worker.narration.voicebase <comando>`; passos em
skills/clipforge-narration-producer/references/voice-base.md."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import coverage, prepare, script_gen
from ._paths import VOICES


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


def _prepare(args) -> int:
    summary = prepare.prepare(args.base, tail_mode=args.tail_mode, tail_ms=args.tail_ms, head_ms=args.head_ms,
                              keep_final_breath=args.keep_final_breath,
                              transcriber=prepare.whisper_transcriber if args.whisper else None)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if summary["errors"] else 0


def _review(args) -> int:
    print(json.dumps({"reviewed": prepare.review(args.base, args.files, args.user_words)}, ensure_ascii=False))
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
    copies = commands.add_parser("prepare", help="confere os originais e gera cópias em 24 kHz")
    copies.add_argument("--base", type=Path, default=VOICES)
    copies.add_argument("--tail-mode", choices=sorted(prepare.TAIL_DEFAULT_MS), default="silencio")
    copies.add_argument("--tail-ms", type=int)
    copies.add_argument("--head-ms", type=int, default=prepare.HEAD_MS)
    copies.add_argument("--keep-final-breath", action="store_true")
    copies.add_argument("--whisper", action="store_true", help="rascunha e confere textos com o Whisper (pela fila)")
    copies.set_defaults(run=_prepare)
    reviewed = commands.add_parser("review", help="registra a revisão do texto feita pelo usuário")
    reviewed.add_argument("--base", type=Path, default=VOICES)
    reviewed.add_argument("--user-words", required=True, help="o que o usuário disse, literalmente")
    reviewed.add_argument("files", nargs="+", help="WAVs originais, relativos à base")
    reviewed.set_defaults(run=_review)
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return args.run(args)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
