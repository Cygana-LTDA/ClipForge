"""Build a NON-blind browse page listing every generated clip by name.

Writes `<voice-root>/browse.html` (offline, no external resources): language
-> voice (system, kind) -> sentence -> one player per seed, plus the
determinism repeats. It plays the -16 LUFS copy when it exists, otherwise the
raw output, and shows RTF, WER and the Whisper transcript when available.
Clips from older configurations (for example an earlier clone reference) are
listed too, marked as such: nothing generated is hidden or deleted.

This page reveals which model made each clip. Listeners of the blind panel
must use `panel/<lang>/index.html` instead, before seeing this page.
"""

from __future__ import annotations

import argparse
import html
from pathlib import Path

import bench_common as common
import corpus as corpus_module
import textmetrics


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice-root", type=Path, required=True)
    args = parser.parse_args()
    root = args.voice_root
    corpus = corpus_module.load(root / "corpus.json")
    sentences = {item["id"]: item for item in corpus["sentences"]}
    catalog = common.load_catalog()
    current = {}
    for summary in common.read_jsonl(root / "runs" / "runs.jsonl"):
        current.update(summary.get("configHashes", {}))

    sections = []
    for language, title in (("pt-BR", "Português (Brasil)"), ("en", "English")):
        voice_blocks = []
        for voice in (voice for voice in catalog["voices"] if voice["lang"] == language):
            records = common.read_jsonl(root / "manifests" / f"{voice['id']}.jsonl")
            if not records:
                continue
            latest = common.latest_by_key(records)
            loudness = common.latest_by_key(common.read_jsonl(root / "loudness" / f"{voice['id']}.jsonl"), "rawFile")
            asr = common.latest_by_key(common.read_jsonl(root / "asr" / f"{voice['id']}.jsonl"), "rawFile")
            # Every OK record, including superseded configurations, is listed.
            ok = [record for record in records if record.get("status") == "ok"]
            failures = [record for record in latest.values() if record.get("status") != "ok"]
            rows = []
            for sentence_id in sorted({record["sentence"] for record in ok}, key=lambda s: list(sentences).index(s)):
                cells = []
                for record in sorted((r for r in ok if r["sentence"] == sentence_id),
                                     key=lambda r: (r.get("configHash") != current.get(voice["id"]), bool(r.get("repeatOf")), r["seed"])):
                    normalized = root / "clips" / voice["id"] / record["rawFile"]
                    path = f"clips/{voice['id']}/{record['rawFile']}" if normalized.exists() else f"raw/{voice['id']}/{record['rawFile']}"
                    label = f"seed {record['seed']}" + (" (repetição)" if record.get("repeatOf") else "")
                    if record.get("configHash") != current.get(voice["id"]):
                        label += " — config. antiga"
                    score = asr.get(record["rawFile"])
                    if score:
                        score = {**score, **textmetrics.score(sentences[sentence_id]["reference"], score["transcript"], language)}
                    details = f"RTF {record['rtf']:.2f}"
                    if score:
                        details += f" · WER {score['wer'] * 100:.0f}% · Whisper: “{html.escape(score['transcript'])}”"
                    if loudness.get(record["rawFile"], {}).get("peakLimited"):
                        details += " · limitador"
                    cells.append(f'<div class="take"><b>{html.escape(label)}</b><audio controls preload="none" src="{path}"></audio>'
                                 f'<small>{details}</small></div>')
                sentence = sentences[sentence_id]
                rows.append(f'<tr><td><code>{sentence_id}</code><br><small>{sentence["category"]}</small></td>'
                            f'<td>{html.escape(sentence["text"])}</td><td>{"".join(cells)}</td></tr>')
            failed = "".join(f"<li><code>{html.escape(record['key'])}</code>: {html.escape(record['status'])} "
                             f"{html.escape(str(record.get('error') or ''))}</li>" for record in failures)
            voice_blocks.append(
                f'<details><summary><b>{voice["id"]}</b> — {voice["system"]} ({voice["kind"]}) · {len(ok)} clipes'
                f'{f" · {len(failures)} falhas" if failures else ""}</summary>'
                f'{f"<ul>{failed}</ul>" if failed else ""}<table><tbody>{"".join(rows)}</tbody></table></details>')
        sections.append(f"<section><h2>{title}</h2>{''.join(voice_blocks) or '<p>Nenhum clipe.</p>'}</section>")

    page = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vozes F0 — todas as versões (não cego)</title><style>
body{{font:15px/1.45 system-ui,"Segoe UI",sans-serif;margin:0 auto;max-width:80rem;padding:1rem;color:#1f2733;background:#f5f6fa}}
details{{background:#fff;border:1px solid #c9d1df;border-radius:.4rem;margin:.5rem 0;padding:.4rem .8rem}}
summary{{cursor:pointer}} table{{border-collapse:collapse;width:100%;margin:.5rem 0}}
td{{border-top:1px solid #e1e6ef;padding:.4rem;vertical-align:top}} td:first-child{{width:6rem}} td:nth-child(2){{width:30%}}
.take{{display:inline-flex;flex-direction:column;margin:0 .8rem .6rem 0;max-width:22rem}} audio{{width:20rem;max-width:100%}}
small{{color:#5b6575}} .warn{{background:#fff4e5;border:1px solid #f0c27a;padding:.6rem;border-radius:.4rem}}
</style></head><body>
<h1>Vozes F0 — todas as versões geradas</h1>
<p class="warn">Esta página <b>revela o modelo de cada clipe</b>. Quem for avaliar o painel cego deve usar
<code>panel/&lt;idioma&gt;/index.html</code> antes de abrir esta página. Clipes de clonagem são da voz do usuário,
só para este benchmark privado.</p>
<p>Áudio normalizado a −16 LUFS (o original de cada modelo fica em <code>raw/</code>). WER pelo Whisper do pipeline,
diagnóstico. Clique numa voz para abrir.</p>
{''.join(sections)}
</body></html>
"""
    (root / "browse.html").write_text(page, encoding="utf-8")
    print(root / "browse.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
