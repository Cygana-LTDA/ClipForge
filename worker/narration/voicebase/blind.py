"""Audição às cegas das candidatas e junção das notas com o relatório da medição.

A chave fica numa pasta separada da que se entrega a quem ouve. O resultado é uma recomendação por
estilo: escolher e aprovar uma voz é do usuário, e este módulo não registra aprovação nenhuma.
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import json
import random
import secrets
import shutil
import statistics
from pathlib import Path

from . import evaluate, manifest

KEY_FORMAT = "clipforge.voice-blind-key"
VERSION = 1
COLUMNS = ["clipe", "nota", "ouvinte", "nativo", "comentario"]
# Critério de adoção de um modelo em docs/index.html#animacao-voz; para a escolha de referência é informativo.
NATIVE_LISTENERS = 3
SIMILARITY_MARGIN = 0.05


def make(reports: list[dict], output: Path, *, per_sentence: int = 1, rng: random.Random | None = None) -> dict:
    """Um painel: para cada frase, `per_sentence` falas de cada candidata, com nome e ordem aleatórios.

    A semente gira entre as frases, sempre a mesma para todas as candidatas de uma frase.
    """
    rng = rng or secrets.SystemRandom()
    labels = [report["candidate"]["label"] for report in reports]
    if len(set(labels)) != len(labels) or len(labels) < 2:
        raise ValueError("São precisas pelo menos 2 candidatas, com nomes diferentes")
    evaluate.compare(reports)  # recusa relatórios que não se comparam
    seeds = reports[0]["seeds"]
    if not 1 <= per_sentence <= len(seeds):
        raise ValueError(f"Falas por frase: de 1 a {len(seeds)}")
    panel = dt.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + f"{rng.randrange(1 << 16):04x}"
    listen, key_folder = Path(output) / panel / "ouvir", Path(output) / panel / "chave"
    (listen / "audio").mkdir(parents=True)
    key_folder.mkdir()

    takes = {(r["candidate"]["label"], t["sentenceId"], t["seed"]): t for r in reports for t in r["takes"]}
    sentences = sorted({(t["sentenceId"], t["style"], t["expected"]) for t in reports[0]["takes"]})
    clips, pages, used = {}, [], set()
    for index, (sentence, style, text) in enumerate(sentences):
        group = []
        for offset in range(per_sentence):
            seed = seeds[(index + offset) % len(seeds)]
            for label in labels:
                take = takes.get((label, sentence, seed))
                if take is None:
                    raise ValueError(f"Falta a fala {sentence}, semente {seed}, da candidata «{label}»")
                name = f"{rng.randrange(1 << 32):08x}"
                while name in used:
                    name = f"{rng.randrange(1 << 32):08x}"
                used.add(name)
                shutil.copyfile(take["wav"], listen / "audio" / f"{name}.wav")
                clips[name] = {"label": label, "sentenceId": sentence, "style": style, "seed": seed}
                group.append(name)
        rng.shuffle(group)
        pages.append((text, group))
    rng.shuffle(pages)

    with (listen / "notas.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(COLUMNS)
        writer.writerows([name, "", "", "", ""] for _, group in pages for name in group)
    (listen / "index.html").write_text(_page(panel, pages), encoding="utf-8")
    manifest.write_json(key_folder / "chave.json", {
        "format": KEY_FORMAT, "version": VERSION, "panel": panel, "clips": clips, "reports": reports})
    return {"panel": panel, "listen": str(listen), "key": str(key_folder / "chave.json"), "clips": len(clips)}


def _page(panel: str, pages: list[tuple[str, list[str]]]) -> str:
    blocks = []
    for number, (text, group) in enumerate(pages, 1):
        rows = "".join(
            f'<p data-clip="{name}"><code>{name}</code> <audio controls preload="none" src="audio/{name}.wav"></audio> '
            '<select><option value="">nota</option>' + "".join(f"<option>{n}</option>" for n in range(1, 6))
            + '</select> <input placeholder="comentário"></p>' for name in group)
        blocks.append(f"<h2>{number}. {html.escape(text)}</h2>{rows}")
    script = """
const value = s => '"' + String(s).replaceAll('"', '""') + '"';
document.getElementById('export').onclick = () => {
  const who = document.getElementById('who').value.trim();
  if (!who) { alert('Escreva o seu nome antes de salvar.'); return; }
  const native = document.getElementById('native').checked ? 'sim' : 'nao';
  const rows = ['clipe;nota;ouvinte;nativo;comentario'];
  document.querySelectorAll('[data-clip]').forEach(p => rows.push([p.dataset.clip, p.querySelector('select').value,
    value(who), native, value(p.querySelector('input').value)].join(';')));
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob(['\\ufeff' + rows.join('\\r\\n')], {type: 'text/csv'}));
  link.download = 'notas-' + who.replace(/\\W+/g, '-') + '.csv';
  link.click();
};
"""
    return ('<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Audição ' + panel + "</title>"
            "<style>body{font:16px system-ui;max-width:60rem;margin:2rem auto;padding:0 1rem}audio{vertical-align:middle}"
            "</style><h1>Audição às cegas</h1><p>Dê de 1 (ruim) a 5 (ótima) para cada fala: naturalidade, pronúncia e "
            "parecença com a voz. Não feche a página antes de salvar.</p>"
            '<p><input id="who" placeholder="seu nome"> <label><input type="checkbox" id="native"> sou falante nativo de '
            'português do Brasil</label> <button id="export">Salvar notas</button></p>'
            + "".join(blocks) + "<script>" + script + "</script></html>")


def read_scores(path: Path, clips: dict) -> list[dict]:
    text = Path(path).read_text(encoding="utf-8-sig")
    header = text.splitlines()[0] if text.strip() else ""
    rows = list(csv.DictReader(text.splitlines(), delimiter=";" if ";" in header else ","))
    if not rows or not set(COLUMNS[:2]) <= set(rows[0]):
        raise ValueError(f"Arquivo de notas sem as colunas «clipe» e «nota»: {path}")
    scores = []
    for row in rows:
        note = (row.get("nota") or "").strip()
        if not note:
            continue
        if row["clipe"] not in clips:
            raise ValueError(f"{Path(path).name}: o clipe {row['clipe']} não é deste painel")
        if note not in {"1", "2", "3", "4", "5"}:
            raise ValueError(f"{Path(path).name}: nota {note!r} fora de 1 a 5")
        listener = (row.get("ouvinte") or "").strip() or Path(path).stem
        scores.append({"clip": row["clipe"], "score": int(note), "listener": listener,
                       "native": (row.get("nativo") or "").strip().casefold() in ("sim", "s", "true", "1"),
                       "comment": (row.get("comentario") or "").strip()})
    if not scores:
        raise ValueError(f"Nenhuma nota preenchida: {path}")
    return scores


def _style_metrics(report: dict, style: str) -> dict:
    takes = [take for take in report["takes"] if take["style"] == style]
    copied = {name for pair in report["summary"]["copiedOnsets"] for name in (pair["a"], pair["b"])}
    return {
        "wer": round(sum(t["wordErrors"] for t in takes) / max(1, sum(t["referenceWords"] for t in takes)), 4),
        "breathBeforeRate": round(sum(t["breathBefore"] is not None for t in takes) / len(takes), 4),
        "copiedOnsetRate": round(sum(f"{t['sentenceId']}#{t['seed']}" in copied for t in takes) / len(takes), 4),
        "similarity": report["summary"]["similarity"],
    }


def choose(candidates: dict[str, dict], baseline: str, margin: float = SIMILARITY_MARGIN) -> dict:
    """Melhor nota entre as candidatas que não pioram WER nem respiração em relação à linha de base.

    Com similaridade medida, também não pode ficar mais que `margin` abaixo do teto real × real.
    """
    reference = candidates[baseline]
    for label, item in candidates.items():
        reasons = []
        if label != baseline:
            if item["wer"] > reference["wer"]:
                reasons.append("WER pior")
            if item["breathBeforeRate"] > reference["breathBeforeRate"]:
                reasons.append("mais inspiração antes da fala")
            if item["copiedOnsetRate"] > reference["copiedOnsetRate"]:
                reasons.append("mais começos copiados")
            similarity = item["similarity"]
            if similarity["value"] is not None and similarity["ceiling"] is not None \
                    and similarity["value"] < similarity["ceiling"] - margin:
                reasons.append("similaridade longe do teto real × real")
        item["rejectedBecause"] = reasons
    eligible = {label: item["score"] for label, item in candidates.items()
                if not item["rejectedBecause"] and item["score"] is not None}
    if not eligible:
        return {"recommended": None, "tied": []}
    best = max(eligible.values())
    winners = sorted(label for label, score in eligible.items() if score == best)
    # Em empate com a linha de base, fica a voz de hoje: trocar de voz precisa de um ganho ouvido.
    if baseline in winners:
        return {"recommended": baseline, "tied": [label for label in winners if label != baseline]}
    return {"recommended": winners[0] if len(winners) == 1 else None, "tied": winners if len(winners) > 1 else []}


def join(key_path: Path, score_files: list[Path], *, baseline: str = "atual", margin: float = SIMILARITY_MARGIN) -> dict:
    key = json.loads(Path(key_path).read_text(encoding="utf-8"))
    if key.get("format") != KEY_FORMAT or key.get("version") != VERSION:
        raise ValueError("Chave de formato ou versão desconhecida")
    reports = {report["candidate"]["label"]: report for report in key["reports"]}
    if baseline not in reports:
        raise ValueError(f"A linha de base «{baseline}» não está no painel: sem ela não há o que não piorar")
    scores = [score for path in score_files for score in read_scores(path, key["clips"])]
    seen = [(s["listener"], s["clip"]) for s in scores]
    if len(seen) != len(set(seen)):
        raise ValueError("O mesmo ouvinte deu duas notas para um clipe")
    listeners = {score["listener"]: score["native"] for score in scores}

    def mean(label: str, style: str | None) -> tuple[float | None, int]:
        values = [s["score"] for s in scores if key["clips"][s["clip"]]["label"] == label
                  and style in (None, key["clips"][s["clip"]]["style"])]
        return (round(statistics.mean(values), 3) if values else None), len(values)

    styles = {}
    for style in sorted({clip["style"] for clip in key["clips"].values()}):
        candidates = {}
        for label, report in reports.items():
            score, count = mean(label, style)
            candidates[label] = {"score": score, "scores": count, **_style_metrics(report, style)}
        decision = choose(candidates, baseline, margin)
        styles[style] = {**decision, "candidates": candidates}
    result = {
        "panel": key["panel"], "baseline": baseline, "similarityMargin": margin,
        "listeners": len(listeners), "nativeListeners": sum(listeners.values()),
        "enoughNativeListeners": sum(listeners.values()) >= NATIVE_LISTENERS,
        "overall": {label: dict(zip(("score", "scores"), mean(label, None))) for label in reports},
        "styles": styles,
        "comments": [{"label": key["clips"][s["clip"]]["label"], "listener": s["listener"], "comment": s["comment"]}
                     for s in scores if s["comment"]],
        "approval": None,
    }
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder = Path(key_path).parent
    manifest.write_json(folder / f"resultado-{stamp}.json", result)
    (folder / f"resultado-{stamp}.md").write_text(markdown(result), encoding="utf-8")
    result["path"] = str(folder / f"resultado-{stamp}.md")
    return result


def markdown(result: dict) -> str:
    lines = [f"# Audição {result['panel']}", "",
             f"Ouvintes: {result['listeners']} ({result['nativeListeners']} nativos de pt-BR; o critério de adoção pede "
             f"{NATIVE_LISTENERS}). Linha de base: «{result['baseline']}».", "",
             "Recomendação, não aprovação: a escolha é do usuário.", ""]
    for style, data in result["styles"].items():
        recommended = data["recommended"] or ("empate: " + ", ".join(data["tied"]) if data["tied"] else "nenhuma")
        lines += [f"## {style}: {recommended}", "",
                  "| Candidata | Nota | Notas | WER | Inspira antes | Começo copiado | Similaridade | Fora por |",
                  "|---|---|---|---|---|---|---|---|"]
        for label, item in data["candidates"].items():
            similarity = item["similarity"]
            shown = similarity["status"] if similarity["value"] is None else f"{similarity['value']:.3f}"
            lines.append(f"| {label} | {item['score'] if item['score'] is not None else '-'} | {item['scores']} | "
                         f"{item['wer']:.1%} | {item['breathBeforeRate']:.0%} | {item['copiedOnsetRate']:.0%} | {shown} | "
                         f"{', '.join(item['rejectedBecause']) or '-'} |")
        lines.append("")
    return "\n".join(lines)
