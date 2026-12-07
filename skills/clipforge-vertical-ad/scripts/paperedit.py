"""Paper edit: one table row per take of an edit.json, to confirm roles and lines before (or after)
a render. Added 2026-12-07 after the Pixel skit «O chamado que todo T.I. recebe», where the roles of
each shot and the line under each reaction were checked by hand before the first render.

Per take: time on the video, the picture (source, cutaway, ramp or freeze), the voice (source, in
and out, audio mode), the words Whisper heard (<work>/words.json, written by build.py --stages
words), the caption text (`|` breaks shown as " / ", `*keywords*` in bold) and notes: a cutaway, a
zoom, and "fala ≠ legenda" when the heard words and the caption words differ.

usage:
  .venv/Scripts/python.exe skills/clipforge-vertical-ad/scripts/paperedit.py EDIT.json --work DIR
       [--roles "IMG_0205=Cliente (telefone),IMG_0208=T.I."] [--format md|html|both] [--out-dir DIR]

Writes <out-dir or work>/paper-edit.md and/or paper-edit.html (generated files, replaced on every
run). Read-only for edit.json, words.json and the raws. The edit.json stays the source of truth.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import adlib  # noqa: E402

AUDIO_MODE = {"voice": "", "ambient": "som ambiente", "mute": "mudo"}
COLUMNS = ["#", "No vídeo", "Trecho", "Imagem", "Voz", "Fala ouvida", "Legenda", "Obs."]


def parse_roles(spec: str | None) -> dict[str, str]:
    """--roles "ID=Name,ID=Name" -> source id -> who is in it (edit.json has no field for this)."""
    roles = {}
    for part in (spec or "").split(","):
        if "=" in part:
            k, v = part.split("=", 1)
            roles[k.strip()] = v.strip()
    return roles


def norm_words(text: str) -> list[str]:
    """Words for comparing speech and caption: no `|`, `*` or punctuation, lower case."""
    return [w for w in re.sub(r"[^\w\s]", " ", text.replace("|", " ").replace("*", "").lower()).split() if w]


def who(sid: str, roles: dict) -> str:
    return f"{sid} ({roles[sid]})" if sid in roles else sid


def rows(ed, words: dict | None, roles: dict) -> list[dict]:
    out = []
    for i, k in enumerate(ed.takes, 1):
        pic = k.picture
        if pic:
            img = f"{who(pic['source'], roles)} a partir de {float(pic['start']):.2f} s"
            sp = pic.get("speed")
            if sp:
                img += f", rampa {float(sp['from']):g}x → {float(sp.get('to', 1.0)):g}x"
            if pic.get("freeze"):
                img += ", congelada"
        else:
            img = f"{who(k.source, roles)} (a mesma tomada)"
        voice = f"{who(k.source, roles)} {k.start:.2f}–{k.end:.2f} s"
        if AUDIO_MODE.get(k.audio):
            voice += f", {AUDIO_MODE[k.audio]}"
        heard = None if words is None else " ".join(w[0] for w in words.get(k.id, []))
        notes = []
        if pic and pic["source"] != k.source:
            notes.append(f"corte: a imagem de {who(pic['source'], roles)} sobre a voz de {who(k.source, roles)}")
        if abs(k.zoom - 1.0) > 1e-6:
            notes.append(f"zoom {k.zoom:g}")
        if k.audio == "voice" and heard is not None and norm_words(heard) != norm_words(k.text):
            notes.append("fala ≠ legenda")
        if k.audio == "voice" and words is not None and not heard:
            notes.append("sem palavras transcritas")
        out.append({"n": i, "time": (k.out, k.out_end), "id": k.id, "picture": img, "voice": voice,
                    "heard": heard, "text": k.text if k.audio == "voice" else "", "notes": notes})
    return out


def caption_md(text: str) -> str:
    t = re.sub(r"\*(\S+)", r"**\1**", text.replace("|", " / "))
    return t.replace("\n", " ")


def caption_html(text: str) -> str:
    return re.sub(r"\*(\S+)", r"<b>\1</b>", html.escape(text).replace("|", " / "))


def md_cell(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ") if s else "—"


def header(ed, words: dict | None) -> list[str]:
    d = ed.data
    end = f"cartão final de {ed.end_frames / ed.fps:.2f} s a partir de {ed.end_card:.2f} s" if ed.end_frames else "sem cartão final"
    lines = [f"Marca {d.get('brand', '?')}, variante {ed.variant}, {len(ed.takes)} trechos, {ed.total:.2f} s "
             f"(abertura {ed.intro:.2f} s, {end})."]
    if words is None:
        lines.append("Sem words.json na pasta de trabalho: rode `build.py --stages words` para ver a fala ouvida.")
    return lines


def render_md(ed, table: list[dict], words) -> str:
    out = [f"# Paper edit: {ed.data.get('title', ed.path.stem)}", "", *header(ed, words), "",
           "| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    for r in table:
        a, b = r["time"]
        cells = [str(r["n"]), f"{a:.2f}–{b:.2f} ({b - a:.2f} s)", r["id"], md_cell(r["picture"]), md_cell(r["voice"]),
                 md_cell(r["heard"] or ""), caption_md(r["text"]).replace("|", "\\|") if r["text"] else "—",
                 md_cell("; ".join(r["notes"]))]
        out.append("| " + " | ".join(cells) + " |")
    out += ["", f"Gerado de `{ed.path.name}` e `words.json`. A fonte é o edit.json."]
    return "\n".join(out) + "\n"


def render_html(ed, table: list[dict], words) -> str:
    e = html.escape
    title = e(str(ed.data.get("title", ed.path.stem)))
    body = []
    for r in table:
        a, b = r["time"]
        notes = "<br>".join(f'<span class="{"warn" if n.startswith(("fala", "sem")) else ""}">{e(n)}</span>' for n in r["notes"])
        body.append("<tr>" + "".join(f"<td>{c}</td>" for c in [
            r["n"], f"{a:.2f}–{b:.2f}<br><small>{b - a:.2f} s</small>", f"<b>{e(r['id'])}</b>", e(r["picture"]),
            e(r["voice"]), e(r["heard"]) if r["heard"] else "—", caption_html(r["text"]) if r["text"] else "—",
            notes or ""]) + "</tr>")
    head = "".join(f"<th>{e(c)}</th>" for c in COLUMNS)
    info = "".join(f"<p>{e(x).replace('`build.py --stages words`', '<code>build.py --stages words</code>')}</p>" for x in header(ed, words))
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Paper edit: {title}</title>
<style>
body{{font:14px/1.45 system-ui,Segoe UI,sans-serif;margin:24px;color:#1d1d1f;background:#fff}}
h1{{font-size:20px;margin:0 0 6px}} p{{margin:2px 0;color:#555}}
table{{border-collapse:collapse;margin-top:16px;width:100%}}
th,td{{border:1px solid #d9d9de;padding:6px 8px;vertical-align:top;text-align:left}}
th{{background:#f3f3f6;font-weight:600}} tr:nth-child(even) td{{background:#fafafc}}
td:nth-child(1),td:nth-child(2),td:nth-child(3){{white-space:nowrap}} small{{color:#777}}
.warn{{color:#b42318;font-weight:600}} code{{background:#f3f3f6;padding:0 3px}}
</style></head><body>
<h1>Paper edit: {title}</h1>
{info}
<table><thead><tr>{head}</tr></thead><tbody>
{chr(10).join(body)}
</tbody></table>
<p><small>Gerado de {e(ed.path.name)} e words.json. A fonte é o edit.json.</small></p>
</body></html>
"""


def write_text(path: Path, text: str) -> None:
    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("edit")
    ap.add_argument("--work", required=True, help="build folder (words.json; the output goes here by default)")
    ap.add_argument("--roles", help='who is in each source: "IMG_0205=Cliente,IMG_0208=T.I."')
    ap.add_argument("--format", choices=["md", "html", "both"], default="both")
    ap.add_argument("--out-dir", help="where to write paper-edit.md/.html (default: --work)")
    args = ap.parse_args(argv)
    ed = adlib.load_edit(args.edit)
    work = Path(args.work).resolve()
    wpath = work / "words.json"
    words = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else None
    table = rows(ed, words, parse_roles(args.roles))
    out_dir = Path(args.out_dir).resolve() if args.out_dir else work
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    if args.format in ("md", "both"):
        write_text(out_dir / "paper-edit.md", render_md(ed, table, words))
        written.append(out_dir / "paper-edit.md")
    if args.format in ("html", "both"):
        write_text(out_dir / "paper-edit.html", render_html(ed, table, words))
        written.append(out_dir / "paper-edit.html")
    flagged = [f"{r['id']}: {'; '.join(r['notes'])}" for r in table if any(n.startswith(("fala", "sem")) for n in r["notes"])]
    for f in flagged:
        adlib.log(f"! {f}")
    adlib.log(f"paper edit: {len(table)} trechos -> " + ", ".join(str(p) for p in written))
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
