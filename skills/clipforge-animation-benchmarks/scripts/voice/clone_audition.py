"""Audição curta da voz clonada gerada direto no motor, sem API, produção ou roteiro aprovado.

Só roda com o ok do usuário: a regra do projeto é gerar pela API (docs/index.html#animacao-voz), e o que
sai daqui serve para ouvir, não é medição do produto (sem o pós-processamento de `audio_post.py` e sem a
divisão em frases). As medições oficiais são as do `voicebase evaluate`.

Sem `--apply` é o plano: confere as referências (com a mesma exigência de texto revisado do `evaluate`),
grava o pedido, o corpus e as referências em `--output` e conta as falas, sem carregar modelo nenhum.
Com `--apply` gera (`supervise.py`, na vaga `narration-gpu` do agendador, uma candidata por vez), transcreve
pela fila do Whisper, mede e monta os pares A/B (`voicebase/blind.py`). Repetir o comando retoma: fala já
gerada ou transcrita não é refeita.

Roda com o Python do projeto (tem o faster-whisper):

    python clone_audition.py --output DIR --script roteiro.json --base BASE \
        --baseline atual.wav::atual.txt --style neutro=neutro.wav --style anuncio=anuncio.wav
    python clone_audition.py --output DIR --apply
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
for folder in (REPO, REPO / "worker" / "narration", REPO / "scheduler"):
    if str(folder) not in sys.path:
        sys.path.append(str(folder))      # no fim: nada daqui fica na frente dos módulos do benchmark

import bench_common as common
import corpus as corpus_module
import textprep
from worker.narration.voicebase import blind, evaluate, importer, manifest, metrics
from worker.narration.voicebase._paths import normalize_ptbr

FORMAT = "clipforge.voice-clone-audition"
VOICE_ID = "vox-clone-pt"
BASELINE = "atual"
VOICE_BENCH = Path.home() / ".cache" / "clipforge" / "voice-bench"
# O VoxCPM2 ocupa 9,7 GiB (benchmark) numa máquina de 16: falta de RAM física só deixa lento, e a produção
# narra assim; o que derruba a carga é não haver memória confirmável (commit). Folga = pico mais uma margem.
MIN_FREE_COMMIT_MIB = 12_000


def _audition_voice() -> dict:
    voice = next(item for item in common.load_catalog()["voices"] if item["id"] == VOICE_ID)
    return {**voice, "params": dict(voice["params"])}


def _hash(reference: dict) -> str:
    """O mesmo `configHash` que o supervisor calcula com os padrões dele."""
    catalog = common.load_catalog()
    context = {"attention": "sdpa", "max_new_tokens": 2048, "voxcpm_dtype": "float16"}
    return common.config_hash(_audition_voice(), catalog, context, reference)


def _corpus(sentences: list[dict]) -> dict:
    items = [{"id": f"pt-n{number:02d}", "lang": "pt-BR", "category": "narrative", "raw": item["text"],
              "text": textprep.normalize(item["text"], "pt-br"),
              "reference": normalize_ptbr.normalize(item["text"], for_tts=False),
              "source": item["id"], "style": item["style"]} for number, item in enumerate(sentences, 1)]
    return {"schema": corpus_module.SCHEMA, "version": 1, "subset": True, "sentences": items,
            "sha256": corpus_module.content_hash(items)}


def _split(value: str) -> tuple[Path, Path | None]:
    wav, _, text = value.partition("::")
    return Path(wav), Path(text) if text else None


def plan(output: Path, script: Path, base: Path, baseline: str, styles: dict[str, str],
         equivalences: dict[str, str] | None = None) -> dict:
    output = Path(output).resolve()
    sentences = [item for item in evaluate.reserved_sentences(script) if item["style"] in styles]
    missing = sorted(set(styles) - {item["style"] for item in sentences})
    if missing:
        raise ValueError(f"O roteiro não tem frase de teste do estilo: {', '.join(missing)}")
    tests = [item["text"] for item in evaluate.reserved_sentences(script)]
    wanted = [(BASELINE, None, baseline)] + [(f"nova-{style}", style, value) for style, value in styles.items()]
    candidates = []
    for label, style, value in wanted:
        wav, text = _split(value)
        item = evaluate.candidate(label, wav, text, base, tests)
        candidates.append({**item, "style": style, "textFile": str(Path(text or item["wav"]).with_suffix(".txt").resolve())})
    request = {"format": FORMAT, "version": 1, "base": str(Path(base).resolve()), "candidates": candidates,
               "sentences": sentences, "seeds": list(common.SEEDS)}
    if equivalences:        # só quando há: o pedido planejado antes desta opção continua igual a si mesmo
        request["equivalences"] = equivalences
    target = output / "pedido.json"
    if target.exists() and json.loads(target.read_text(encoding="utf-8")) != request:
        raise ValueError(f"{target} é de outro pedido: use outra --output")
    corpus = _corpus(sentences)
    jobs = {}
    for item in candidates:
        root = output / item["label"]
        common.write_json(root / "corpus.json", corpus)
        reference = {"schema": "clipforge.animation-f0.clone-reference", "version": 1, "label": item["label"],
                     # Aponta para o original, sem copiar: referência de voz não se duplica.
                     "wav": item["wav"], "wavSha256": item["referenceSha256"],
                     "durationSeconds": item["referenceSeconds"], "text": item["referenceText"]}
        common.write_json(root / "clone-reference" / "reference.json", reference)
        common.load_clone_reference(root / "clone-reference" / "reference.json")
        jobs[item["label"]] = len(_pending(root, corpus_module.load(root / "corpus.json"), reference))
    manifest.write_json(target, request)
    return {"output": str(output), "sentences": len(sentences), "seeds": len(common.SEEDS), "pendingTakes": jobs}


def _pending(root: Path, corpus: dict, reference: dict) -> list[dict]:
    voice = _audition_voice()
    return common.plan_jobs([voice], corpus, root, {VOICE_ID: _hash(reference)}, common.SEEDS, None, False, False)


def _release_failures(root: Path, corpus: dict, reference: dict) -> None:
    """Repetir o comando tenta de novo, uma vez, a fala que travou ou errou. O `--retry-failed` do supervisor não
    serve: com um erro que se repete, ele planeja a mesma fala sem parar."""
    for record in common.valid_records(root, VOICE_ID, _hash(reference), corpus["sha256"]).values():
        if record["status"] in ("hang", "crash", "error"):
            common.append_jsonl(root / "manifests" / f"{VOICE_ID}.jsonl", {**record, "status": "retry"})


def check_weights(models_root: Path) -> None:
    """Pesos conferidos pelo SHA-256 do download fixado antes de carregar."""
    record = json.loads((models_root / "provenance.json").read_text(encoding="utf-8"))
    files = [item for item in record["files"] if item["model"] == "voxcpm2"]
    if not files:
        raise ValueError("provenance.json não tem o voxcpm2")
    for item in files:
        path = models_root / "voxcpm2" / item["path"]
        if not path.is_file() or common.sha256_file(path) != item["sha256"]:
            raise ValueError(f"Peso ausente ou diferente do fixado: {path}")


def check_memory() -> None:
    from machine_usage import UsageMonitor

    usage = UsageMonitor(None).sample()

    def free(total, used):
        return None if total is None or used is None else total - used

    ram, commit = free(usage.ram_total_mib, usage.ram_used_mib), free(usage.commit_limit_mib, usage.commit_used_mib)
    shown = " · ".join(f"{name} {value:.0f} MiB" for name, value in (("RAM", ram), ("commit", commit)) if value is not None)
    print(f"memória livre antes da carga: {shown or 'sem leitura'}", flush=True)
    if commit is not None and commit < MIN_FREE_COMMIT_MIB:
        raise ValueError(f"Só {commit:.0f} MiB de memória confirmável livres (mínimo {MIN_FREE_COMMIT_MIB}): "
                         "feche programas e repita")


def supervise(root: Path, output: Path, bench: Path) -> None:
    """Uma candidata na vaga de GPU do agendador. A trava de medição fica fora (arquivo próprio): isto não é
    medição cronometrada, e a trava global pararia todo trabalho novo da máquina."""
    import scheduler

    command = [str(bench / "venv-cpu" / "Scripts" / "python.exe"), str(HERE / "supervise.py"), "--voice-root", str(root),
               "--group", "voxcpm2", "--voice", VOICE_ID, "--python", str(bench / "venv-qwen" / "Scripts" / "python.exe"),
               "--models-root", str(bench / "models"), "--clone-ref", str(root / "clone-reference" / "reference.json"),
               "--seeds", str(len(common.SEEDS)), "--no-determinism", "--lock-file", str(output / "geracao.lock")]
    with scheduler.machine_turn("narration-gpu", f"clone_audition {root.name}", label="audição de voz"):
        # Lida já na vez: antes dela a memória ainda está com os trabalhos que se está esperando.
        check_memory()
        # Prioridade abaixo do normal, herdada pelo processo do modelo: o usuário está no computador.
        subprocess.run(command, check=True, cwd=str(HERE),
                       creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))


def run(output: Path, *, bench: Path = VOICE_BENCH, generate: Callable[[Path, Path, Path], None] = supervise,
        transcriber: Callable[[list[Path]], dict] = importer.whisper_batch,
        weights: Callable[[Path], None] = check_weights, equivalences: dict[str, str] | None = None) -> dict:
    """`equivalences` troca a lista do plano: a grafia que o Whisper usou só aparece depois de transcrever, e
    remedir não gera nem transcreve de novo."""
    output = Path(output).resolve()
    request = json.loads((output / "pedido.json").read_text(encoding="utf-8"))
    if request.get("format") != FORMAT or request.get("version") != 1:
        raise ValueError("Pedido de formato ou versão desconhecida")
    # Uma lista só para todas as candidatas: a regra não pode valer para um lado do par e não para o outro.
    equivalences = request.get("equivalences", {}) if equivalences is None else equivalences
    started = time.monotonic()
    tests = [item["text"] for item in request["sentences"]]
    for item in request["candidates"]:
        # A referência ou a revisão podem ter mudado desde o plano.
        current = evaluate.candidate(item["label"], Path(item["wav"]), Path(item["textFile"]), Path(request["base"]), tests)
        if (current["referenceSha256"], current["referenceText"]) != (item["referenceSha256"], item["referenceText"]):
            raise ValueError(f"A referência «{item['label']}» mudou desde o plano: planeje de novo em outra --output")
    for item in request["candidates"]:
        root = output / item["label"]
        corpus = corpus_module.load(root / "corpus.json")
        reference = common.load_clone_reference(root / "clone-reference" / "reference.json")
        _release_failures(root, corpus, reference)
        if _pending(root, corpus, reference):
            weights(bench / "models")
            generate(root, output, bench)

    found = {}
    for item in request["candidates"]:
        root = output / item["label"]
        corpus = corpus_module.load(root / "corpus.json")
        reference = common.load_clone_reference(root / "clone-reference" / "reference.json")
        records = common.valid_records(root, VOICE_ID, _hash(reference), corpus["sha256"])
        takes = []
        for sentence in corpus["sentences"]:
            for seed in common.SEEDS:
                record = records.get(common.job_key(VOICE_ID, sentence["id"], seed))
                if not record or record.get("status") != "ok":
                    state = "não gerada" if not record else f"{record['status']}: {record.get('error', '')}"
                    raise ValueError(f"Fala {item['label']} {sentence['source']} semente {seed} {state}; "
                                     f"veja {root / 'runs'}")
                takes.append({"sentenceId": sentence["source"], "style": sentence["style"], "seed": seed,
                              "expected": sentence["raw"], "wav": str(root / "raw" / VOICE_ID / record["rawFile"])})
        found[item["label"]] = takes

    cache_path = output / "transcricoes.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    hashes = {take["wav"]: common.sha256_file(Path(take["wav"])) for takes in found.values() for take in takes}
    pending = [Path(wav) for wav, sha in hashes.items() if sha not in cache]
    if pending:
        for path, result in transcriber(pending).items():
            if "error" in result:
                raise ValueError(f"O Whisper não leu {path}: {result['error']}")
            cache[hashes[str(Path(path))]] = " ".join(word["text"] for word in result["words"])
        manifest.write_json(cache_path, cache)

    reports = {}
    for item in request["candidates"]:
        takes = [{**take, "heard": cache[hashes[take["wav"]]]} for take in found[item["label"]]]
        measured, summary = evaluate.measure(takes, equivalences)
        reports[item["label"]] = {
            "format": evaluate.REPORT_FORMAT, "version": evaluate.REPORT_VERSION,
            "metricsVersion": metrics.METRICS_VERSION,
            "createdAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            # Marca que não veio da API: não se compara com relatório do `evaluate`.
            "generatedBy": "clone_audition (direto no motor, sem pós-processamento)",
            "candidate": item, "profile": {"modelId": "voxcpm2", "modelVersion": None, "voice": VOICE_ID},
            "transcription": {"model": "small", "language": "pt"}, "seeds": list(common.SEEDS), "equivalences": equivalences,
            "summary": summary, "takes": measured}
        manifest.write_json(output / item["label"] / "relatorio.json", reports[item["label"]])
    styles = {item["style"]: reports[item["label"]] for item in request["candidates"] if item["style"]}
    audition = blind.pairs(reports[BASELINE], styles, output / "audicao")
    return {**audition, "minutes": round((time.monotonic() - started) / 60, 1),
            "wer": {label: report["summary"]["wer"] for label, report in reports.items()}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, required=True, help="pasta da audição, fora do Git")
    parser.add_argument("--script", type=Path, help="roteiro.json com as frases de teste (no plano)")
    parser.add_argument("--base", type=Path, help="base das referências novas (no plano)")
    parser.add_argument("--baseline", help="voz de hoje: WAV ou WAV::TXT (no plano)")
    parser.add_argument("--style", action="append", default=[], metavar="ESTILO=WAV", help="referência nova (no plano)")
    parser.add_argument("--bench", type=Path, default=VOICE_BENCH, help="pasta dos ambientes e pesos do benchmark")
    parser.add_argument("--equivalences", type=Path,
                        help='JSON {"grafia ouvida": "grafia esperada"}, no plano ou no --apply (que troca a do plano)')
    parser.add_argument("--apply", action="store_true", help="gera na GPU, transcreve e monta a página")
    args = parser.parse_args(argv)
    try:
        equivalences = metrics.load_equivalences(args.equivalences) if args.equivalences else None
        if args.apply:
            result = run(args.output, bench=args.bench, equivalences=equivalences)
        else:
            if not (args.script and args.base and args.baseline and args.style):
                parser.error("o plano precisa de --script, --base, --baseline e --style")
            if any("=" not in item for item in args.style):
                parser.error("--style é ESTILO=WAV")
            result = plan(args.output, args.script, args.base, args.baseline, dict(item.split("=", 1) for item in args.style),
                          equivalences)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps({"ok": True, **result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
