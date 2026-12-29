"""`python -m audio.narracao.voicebase <comando>`; passos em
skills/clipforge-narration-producer/references/voice-base.md."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import webbrowser
from pathlib import Path

from . import blind, coverage, evaluate, importer, metrics, prepare, script_gen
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
                              transcriber=importer.whisper_batch if args.whisper else None)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if summary["errors"] else 0


def _review(args) -> int:
    print(json.dumps({"reviewed": prepare.review(args.base, args.files, args.user_words)}, ensure_ascii=False))
    return 0


def _evaluate(args) -> int:
    if bool(args.agent_run_id) != bool(args.skill_version):
        raise ValueError("--agent-run-id e --skill-version vão juntos: a API só registra um agente com os dois")
    agent = {"agentRunId": args.agent_run_id, "skillVersion": args.skill_version} if args.agent_run_id else None
    script = args.script or args.base / "roteiro" / "roteiro.json"
    sentences = evaluate.reserved_sentences(script)
    item = evaluate.candidate(args.label, args.reference, args.text, args.base, [s["text"] for s in sentences],
                              cfg=args.cfg, steps=args.steps, experimental=args.experimental)
    if not args.apply:
        print(f"Plano (nada foi gravado nem gerado): {len(sentences)} frases x {len(evaluate.TAKE_SEEDS)} sementes "
              f"pela API {args.api}, {f'produção {args.project}' if args.project else 'teste de voz sem produção'}, candidata «{args.label}».\n\n"
              f"A API precisa estar iniciada com:\n{evaluate.environment_for(item)}\n\nRepita com --apply.")
        return 0
    label = re.sub(r"[^A-Za-z0-9_-]+", "-", args.label).strip("-") or "candidata"
    folder = args.resume or args.base / "avaliacao" / f"{dt.datetime.now():%Y%m%d-%H%M%S}-{label}"
    if args.resume is None and folder.exists():
        raise FileExistsError(f"A pasta já existe: {folder}")
    equivalences = metrics.load_equivalences(args.equivalences) if args.equivalences else None
    print(f"Execução em {folder} (retome com --resume)", file=sys.stderr)
    report = evaluate.evaluate(evaluate.Api(args.api), args.project, item, sentences, folder,
                               equivalences=equivalences, agent=agent,
                               log=lambda line: print(line, file=sys.stderr, flush=True))
    print(evaluate.compare([report]))
    print(folder / "relatorio.json")
    return 0


def _compare(args) -> int:
    print(evaluate.compare([evaluate.load_report(path) for path in args.reports]))
    return 0


def _blind_make(args) -> int:
    reports = [evaluate.load_report(path) for path in args.reports]
    print(json.dumps(blind.make(reports, args.output, per_sentence=args.per_sentence), ensure_ascii=False, indent=2))
    return 0


def _blind_pairs(args) -> int:
    by_style = {}
    for pair in args.style:
        style, separator, path = pair.partition("=")
        if not separator:
            raise ValueError(f"--style espera <estilo>=<relatorio.json>: {pair}")
        by_style[style] = evaluate.load_report(Path(path))
    made = blind.pairs(evaluate.load_report(args.baseline), by_style, args.output, limit=args.limit)
    print(json.dumps(made, ensure_ascii=False, indent=2))
    if args.open:
        webbrowser.open(Path(made["page"]).resolve().as_uri())
    return 0


def _blind_join(args) -> int:
    result = blind.join(args.key, args.scores, baseline=args.baseline, margin=args.similarity_margin)
    print(blind.markdown(result))
    print(result["path"])
    return 0


def _import(args) -> int:
    assignments = {}
    for pair in args.assign:
        name, separator, relative = pair.partition("=")
        if not separator:
            raise ValueError(f"--assign espera <arquivo>=<caminho do roteiro>: {pair}")
        assignments[name] = relative
    report = importer.import_recordings(args.source, args.output, args.script or VOICES / "roteiro" / "roteiro.json",
                                        files=args.files, assignments=assignments,
                                        current_reference=args.current_reference)
    print(importer.markdown(report))
    print(args.output / "relatorio-importacao.md")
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
    bring = commands.add_parser("import", help="casa gravações comuns (m4a/wav) com o roteiro e ajusta o volume")
    bring.add_argument("source", type=Path, help="pasta das gravações (só leitura)")
    bring.add_argument("--output", type=Path, required=True, help="pasta com o desenho de voices/pt-BR")
    bring.add_argument("--script", type=Path, help="roteiro.json (padrão: voices/pt-BR/roteiro/roteiro.json)")
    bring.add_argument("--files", nargs="+", help="lista fixa de nomes (padrão: tudo o que há agora)")
    bring.add_argument("--assign", action="append", default=[], metavar="ARQUIVO=CAMINHO",
                       help="gravação que o usuário indicou para uma vaga, ex.: \"Gravando (38).m4a=referencias/neutro-v1.wav\"")
    bring.add_argument("--current-reference", type=Path, default=VOICES / "clone-reference.24k.wav",
                       help="referência atual, para comparar o efeito do filtro de ruído")
    bring.set_defaults(run=_import)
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
    measure = commands.add_parser("evaluate", help="gera o conjunto de teste pela API e mede a candidata")
    measure.add_argument("--reference", type=Path, required=True, help="WAV 24 kHz da candidata")
    measure.add_argument("--text", type=Path, help="transcrição exata (padrão: o .txt ao lado)")
    measure.add_argument("--label", required=True)
    measure.add_argument("--project", help="produção com o roteiro de teste aprovado (padrão: teste de voz, sem produção)")
    measure.add_argument("--api", default=evaluate.DEFAULT_API)
    measure.add_argument("--base", type=Path, default=VOICES)
    measure.add_argument("--script", type=Path, help="roteiro.json (padrão: <base>/roteiro/roteiro.json)")
    measure.add_argument("--cfg", default="2.0", help="Narration:Gpu:VoxCpm:CfgValue da API, como escrito lá")
    measure.add_argument("--steps", type=int, default=10)
    measure.add_argument("--equivalences", type=Path, help='JSON {"grafia ouvida": "grafia esperada"}')
    measure.add_argument("--experimental", action="store_true", help="aceita texto não revisado (teste de erro)")
    measure.add_argument("--resume", type=Path, help="pasta de uma execução interrompida")
    measure.add_argument("--agent-run-id", help="identificador da execução do agente, para a auditoria da API; pede --skill-version")
    measure.add_argument("--skill-version", help="metadata.version do SKILL.md da Skill que o agente está seguindo")
    measure.add_argument("--apply", action="store_true", help="grava os pedidos na API (usa a GPU)")
    measure.set_defaults(run=_evaluate)
    table = commands.add_parser("compare", help="tabela de relatórios comparáveis")
    table.add_argument("reports", nargs="+", type=Path)
    table.set_defaults(run=_compare)
    panel = commands.add_parser("blind", help="audição às cegas").add_subparsers(dest="action", required=True)
    make = panel.add_parser("make", help="monta o painel a partir dos relatórios")
    make.add_argument("reports", nargs="+", type=Path)
    make.add_argument("--output", type=Path, default=VOICES / "avaliacao" / "cegas")
    make.add_argument("--per-sentence", type=int, default=1, help="falas de cada candidata por frase")
    make.set_defaults(run=_blind_make)
    short = panel.add_parser("pairs", help="audição curta A/B: voz atual contra a nova, áudio embutido")
    short.add_argument("--baseline", type=Path, required=True, help="relatorio.json da voz atual")
    short.add_argument("--style", action="append", required=True, metavar="ESTILO=RELATORIO",
                       help="relatório da referência nova daquele estilo, ex.: neutro=.../relatorio.json")
    short.add_argument("--output", type=Path, default=VOICES / "avaliacao" / "cegas")
    short.add_argument("--limit", type=int, default=blind.PAIR_LIMIT)
    short.add_argument("--open", action="store_true", help="abre a página no navegador")
    short.set_defaults(run=_blind_pairs)
    join = panel.add_parser("join", help="junta as notas ao relatório")
    join.add_argument("--key", type=Path, required=True)
    join.add_argument("--baseline", default="atual")
    join.add_argument("--similarity-margin", type=float, default=blind.SIMILARITY_MARGIN)
    join.add_argument("scores", nargs="+", type=Path)
    join.set_defaults(run=_blind_join)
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
