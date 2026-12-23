"""The sheet of a search: one HTML file with the pictures inside, made to be read on a phone. It shows the pictures that
exist and lists the items still without one, with the reason when it is known; `python -m library previews` makes them."""
from __future__ import annotations

import base64
import html
import shutil
import subprocess
from pathlib import Path

from .contract import KINDS
from .paths import ROOT, is_url, resolve

TYPES = {".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
WHOLE_BYTES = 200_000           # a bigger picture (a 2k texture has megabytes) is made smaller
WIDTH = 480

STYLE = """
:root{color-scheme:dark}*{box-sizing:border-box}
body{margin:0;padding:16px;background:#15171f;color:#f2efe6;font:16px/1.45 system-ui,sans-serif}
main{max-width:1100px;margin:auto}h1{font-size:24px;line-height:1.2;margin:0 0 4px}h2{font-size:19px;margin:28px 0 10px}
p{margin:0}.note{color:#b9bccb;margin:6px 0 16px;overflow-wrap:anywhere}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));gap:14px}
article{background:#222531;border-radius:10px;overflow:hidden}article div{padding:12px 14px}
img{display:block;width:100%;height:190px;object-fit:contain;padding:10px;background:#3a3f4f}
h3{font-size:18px;line-height:1.25;margin:0 0 4px;overflow-wrap:anywhere}.meta{color:#b9bccb;font-size:14px;margin-top:6px}
code{display:block;margin-top:8px;font-size:13px;color:#ffd9a0;overflow-wrap:anywhere;user-select:all}
"""


def picture(card: dict, root: Path = ROOT) -> str | None:
    """The preview as a data URI, None when there is none that can be shown."""
    path = resolve(card["preview"], root) if card["preview"] and not is_url(card["preview"]) else None
    if path is None or not path.is_file() or path.suffix.lower() not in TYPES:
        return None
    kind, data = TYPES[path.suffix.lower()], path.read_bytes()
    if len(data) > WHOLE_BYTES and kind != "image/svg+xml":
        kind, data = "image/jpeg", _smaller(path)
    return f"data:{kind};base64,{base64.b64encode(data).decode()}" if data else None


def _smaller(path: Path) -> bytes:
    """One still picture through FFmpeg: light enough not to need the machine queue."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return b""
    done = subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-i", str(path), "-vf", f"scale='min({WIDTH},iw)':-2",
                           "-frames:v", "1", "-q:v", "4", "-f", "image2pipe", "-c:v", "mjpeg", "-"], capture_output=True, timeout=60)
    return done.stdout if done.returncode == 0 else b""


def _card(card: dict, image: str | None, why: str = "") -> str:
    e = html.escape
    facts = [KINDS[card["kind"]], card["style"], f"versão {card['version']}" if card["version"] else "",
             f"dono: {card['owner'] or 'não dito'}", f"licença: {card['license'] or 'não dita'}"]
    top = f'<img src="{image}" alt="{e(card["title"])}">' if image else ""
    summary = f"<p>{e(card['summary'])}</p>" if card["summary"] else ""
    reason = f'<p class="meta">sem imagem: {e(why)}</p>' if why and not image else ""
    return (f'<article>{top}<div><h3>{e(card["title"])}</h3>{summary}<p class="meta">{e(" · ".join(f for f in facts if f))}</p>{reason}'
            f'<code>{e(card["id"])}</code></div></article>')


def page(cards: list[dict], title: str, lead: str, notices: list[str], root: Path = ROOT, without: dict[str, str] | None = None) -> tuple[str, list[str]]:
    """(the page, the ids without a picture)."""
    images = [(c, picture(c, root)) for c in cards]
    drawn, bare = [(c, i) for c, i in images if i], [c for c, i in images if not i]
    e = html.escape
    count = f"{len(cards)} itens: {len(drawn)} com imagem, {len(bare)} ainda sem. {lead}".strip()
    parts = [f"<h1>{e(title)}</h1>", f'<p class="note">{e(count)}</p>']
    if drawn:
        parts.append(f'<h2>Com imagem ({len(drawn)})</h2><div class="grid">{"".join(_card(c, i) for c, i in drawn)}</div>')
    if bare:
        parts.append(f'<h2>Ainda sem imagem ({len(bare)})</h2><div class="grid">{"".join(_card(c, None, (without or {}).get(c["id"], "")) for c in bare)}</div>')
    if notices:
        parts.append("<h2>O que falta nesta máquina</h2>" + "".join(f'<p class="note">{e(n)}</p>' for n in notices))
    body = "\n".join(parts)
    return (f'<!doctype html>\n<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{e(title)}</title><style>{STYLE}</style></head><body><main>\n{body}\n</main></body></html>\n"), [c["id"] for c in bare]
