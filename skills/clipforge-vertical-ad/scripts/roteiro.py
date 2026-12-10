"""The shoot against its script: what the script asks for that the folder does not have.

Why: IRISAC «O desconto das duas» (09/12/2026). The script asked for the screen recording of the
panel with the conversation; the folder only had the camera takes, and nothing said so until the
script and the contact sheets were read side by side. The reaction «Toda vez isso!» was recorded
outside the script and was cut by length, when it was the hook. ingest.py --script runs this module.

Input: the script tab exported as Markdown or plain text (Google Docs: File > Download > .md or
.txt). Reading the tab straight from the Docs needs a Google credential the repository does not
have, so there is no downloader here. The Lotus scripts write one field per line:
`Fala — ...`, `Direção — ...`, `Tela — ...` (on-screen TEXT, not a screen recording),
`Gravação — ...`, `B-roll — item; item; item`, under time sections such as `## 0–5 s`.

What is checked, per kind:
- `tela` (screen recording: «gravação da tela», «grave o fluxo», «capture o chat»): a video whose
  name looks like a capture (RPReplay, Screen Recording, Gravação de Tela, captura, tela) or whose
  size is not a camera's (an iPhone recording is 886x1920, 0.46);
- `print` (screenshot: «print», «captura de tela»): an image file in the folder;
- `close` and `broll` («close», «em detalhe», «plano fechado», the `B-roll —` list): the takes
  without speech or named close/detalhe/broll. A close can also come out of a take with speech,
  so these are counted, never declared missing: «confira nas pranchas».
Only direction-like fields are read for these (Direção, Gravação, B-roll, Plano, Imagem, Cena and
unlabelled lines outside the review notes); `Tela —`, `Capa`, `Tela final`, `Lote ·` and the review
notes are not requests for material. A request after «sem», «nenhum» or «não» is ignored.

Speech: every `Fala —` (parenthesised directions and «» quotes handled) against the transcript of
every take with speech (ingest.json words), by word sequence similarity on accent-free tokens:
- `falas[]`: the share of each scripted line found in some take (`coverage`) and the takes;
- `unscripted[]`: takes whose words are mostly not in the script (`score` < UNSCRIPTED). A strong
  reaction recorded outside the script is a hook candidate: ask before cutting it (09/12).
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from pathlib import Path

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".heic", ".webp"}
UNSCRIPTED = 0.5          # a take with less than half of its words in the script is "outside the script"
SPOKEN = 0.5              # a scripted line with less than half of its words in any take is "not recorded"
CAMERA_ASPECTS = (9 / 16, 16 / 9, 3 / 4, 4 / 3, 1.0)
ASPECT_TOL = 0.03

KIND_PT = {"tela": "gravação de tela", "print": "print (captura de tela)", "close": "close/detalhe", "broll": "B-roll"}

SECTION_TIME = re.compile(r"^\s*#{0,6}\s*(\d+(?:[.,]\d+)?\s*[–—-]\s*\d+(?:[.,]\d+)?\s*s)\s*$")
HEADING = re.compile(r"^\s*#{1,6}\s+(.*)$")
LABEL = re.compile(r"^\s*(?:[-*•]\s+)?(?:\*\*|__)?\s*([^\W\d_][^—–:]{0,40}?)\s*(?:\*\*|__)?\s*(?:—|–|:|\s-\s)\s*(?:\*\*|__)?\s*(.*)$")
MD_ESCAPE = re.compile(r"\\([^\w\s])")       # a Markdown export escapes punctuation: «Oi\, tudo bem?»

SPEECH_LABELS = ("fala", "falas", "locucao", "narracao")
DIRECTION_LABELS = ("direcao", "gravacao", "b-roll", "broll", "b roll", "plano", "planos", "imagem", "imagens",
                    "cena", "visual", "insert", "inserts", "material")
SKIP_SECTIONS = ("notas", "tela final", "lote")

_T = r"(?:tela|painel|fluxo|aplicativo|app|site|sistema|navegador|chat|conversa)"
PATTERNS = {
    "print": [r"\bprints?\b", r"\bscreenshots?\b", r"\bcaptura(?:s)?\s+de\s+tela\b"],
    "tela": [r"\bgrav\w*\s+(?:(?:d[aoe]s?|a|o|os|as)\s+)?(?:(?!no\b|na\b|com\b|pelo\b|pela\b|em\b)\w+\s+){0,2}?" + _T + r"\b",
             r"\bcaptur(?!a\s+de\s+tela)\w*\s+(?:(?!no\b|na\b|com\b|em\b)\w+\s+){0,2}?" + _T + r"\b",
             r"\bscreen\s*record\w*", r"\bscreencast\b", r"\btela\s+gravada\b"],
    "close": [r"\bclose(?:-?up)?s?\b", r"\bem\s+detalhe\b", r"\bplano\s+(?:fechado|detalhe)\b", r"\bmacro\b"],
    "broll": [r"\bb[- ]?roll\b", r"\binserts?\b", r"\bcutaways?\b"],
}
NEGATION = re.compile(r"\b(?:sem|nenhum\w*|nao|nada\s+de)\b[^.;]{0,25}$")
SCREEN_NAME = re.compile(r"rpreplay|screen[\s_-]*record|grava[cç][aã]o[\s_-]+de[\s_-]+tela|captura|screencast|\btela\b", re.I)
CLOSE_NAME = re.compile(r"close|detalhe|b[\s_-]?roll|insert|cutaway", re.I)


def fold(text: str) -> str:
    """Lower case without accents (the patterns are written that way)."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", fold(text))


def _label_kind(label: str) -> str:
    lab = fold(label).strip()
    if lab in SPEECH_LABELS:
        return "fala"
    if lab in DIRECTION_LABELS or lab.split()[0] in DIRECTION_LABELS:
        return "direcao"
    return "outro"


def speech_text(text: str) -> str:
    """The spoken words of a `Fala —` value: «quoted» parts when there are any, without
    (stage directions); "" for «Sem fala.»."""
    quoted = re.findall(r"[«“\"]([^»”\"]+)[»”\"]", text)
    t = " ".join(quoted) if quoted else re.sub(r"\([^)]*\)", " ", text)
    t = re.sub(r"\s+", " ", t).strip()
    return "" if fold(t).strip(" .") in ("sem fala", "") else t


def _sentence(text: str, start: int, end: int) -> str:
    a = max(text.rfind(".", 0, start), text.rfind(";", 0, start)) + 1
    b = min([i for i in (text.find(".", end), text.find(";", end)) if i >= 0] or [len(text)])
    s = text[a:b].strip()
    return s if len(s) <= 160 else s[:157] + "..."


def find_requests(text: str) -> list[tuple[str, str]]:
    """[(kind, excerpt)] of the material a direction text asks for. The patterns run on the folded
    text (same length as the original for Portuguese: NFKD + dropped accents keep the positions of
    precomposed letters only, so the excerpt is cut from the folded text's own positions)."""
    folded, out, spans = fold(text), [], []
    for kind in ("print", "tela", "close", "broll"):
        for pat in PATTERNS[kind]:
            for m in re.finditer(pat, folded):
                if NEGATION.search(folded[max(0, m.start() - 30):m.start()]):
                    continue
                if any(a < m.end() and m.start() < b for a, b in spans):
                    continue                     # "captura de tela" is a print, not also a recording
                spans.append((m.start(), m.end()))
                out.append((kind, _sentence(folded, m.start(), m.end()), m.start()))
    original = _align(text, folded)
    return [(k, original(s)) for k, s, _ in sorted(out, key=lambda x: x[2])]


def _align(text: str, folded: str):
    """Maps an excerpt of the folded text back to the original wording when the lengths agree
    (precomposed accents); else returns the folded excerpt."""
    if len(text) != len(folded):
        return lambda s: s
    return lambda s: text[folded.find(s):folded.find(s) + len(s)] if s in folded else s


def parse(text: str) -> dict:
    """{"falas": [{section, text, line}], "requires": [{kind, section, text, line}]} of a script."""
    section, falas, reqs = "", [], []
    seen, title = set(), True
    for n, raw in enumerate(text.splitlines(), 1):
        line = MD_ESCAPE.sub(r"\1", raw).strip()
        if not line:
            continue
        if title:                                # the tab title («# 09/12 — Irisac | ...»): no section
            title = False
            if HEADING.match(line) or "|" in line:
                continue
        m = SECTION_TIME.match(line)
        if m:
            section = re.sub(r"\s+", " ", m.group(1))
            continue
        h = HEADING.match(line)
        if h:
            section = h.group(1).strip("*_ ")
            continue
        bare = fold(line.strip("*_ "))
        if bare in ("tela final", "notas da revisao", "notas"):
            section = line.strip("*_ ")
            continue
        lm = LABEL.match(line)
        label, value = (lm.group(1), lm.group(2)) if lm else ("", line)
        kind = _label_kind(label) if label else "direcao"
        if kind == "fala":
            spoken = speech_text(value)
            if spoken:
                falas.append({"section": section, "text": spoken, "line": n})
            continue
        if kind != "direcao" or fold(section).startswith(SKIP_SECTIONS) and not fold(label).startswith(("b-roll", "broll", "b roll")):
            continue
        if fold(label).replace(" ", "").replace("-", "") == "broll":
            items = [x.strip(" .") for x in re.split(r";|\s·\s", value) if x.strip(" .")]
            for it in items:
                found = [k for k, _ in find_requests(it)]
                k = next((x for x in ("tela", "print", "close") if x in found), "broll")
                key = (k, fold(it))
                if key not in seen:
                    seen.add(key)
                    reqs.append({"kind": k, "section": section, "text": it, "line": n})
            continue
        for k, excerpt in find_requests(value):
            key = (k, fold(excerpt))
            if key not in seen:
                seen.add(key)
                reqs.append({"kind": k, "section": section, "text": excerpt, "line": n})
    return {"falas": falas, "requires": reqs}


# ------------------------------------------------------------------ the folder

def looks_like_screen(take: dict) -> str | None:
    """Why a take looks like a screen recording, or None."""
    name = Path(str(take.get("name") or take.get("file") or "")).name
    if SCREEN_NAME.search(name):
        return "nome"
    w, h = take.get("width"), take.get("height")
    if w and h and min(abs(w / h - a) / a for a in CAMERA_ASPECTS) > ASPECT_TOL:
        return f"tamanho {w}x{h}"
    return None


def material(doc: dict, root: Path | None, work: Path | None = None) -> dict:
    """What the folder has for each kind: screen-like videos, images, takes without speech."""
    screen = [{"take": t["name"], "why": why} for t in doc["takes"] if (why := looks_like_screen(t))]
    images = []
    if root is not None and root.is_dir():
        skip = (work / "sheets").resolve() if work else None
        for p in sorted(root.rglob("*")):
            if p.is_file() and p.suffix.lower() in IMAGE_EXT and not (skip and skip in p.resolve().parents):
                images.append(p.relative_to(root).as_posix())
    transcribed = any("speech" in t for t in doc["takes"])
    silent = [t["name"] for t in doc["takes"]
              if (transcribed and t.get("speech") is False) or not t.get("audio", True) or CLOSE_NAME.search(t["name"])]
    return {"screen": screen, "images": images, "silent": silent, "transcribed": transcribed}


# ------------------------------------------------------------------ speech

def _matched(a: list[str], b: list[str]) -> list[tuple[int, int, int]]:
    return [blk for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks() if blk.size]


def compare_speech(doc: dict, falas: list[dict]) -> tuple[list[dict], list[dict]]:
    """(falas with coverage and takes, takes outside the script)."""
    spoken = [(t["name"], [w["text"] for w in t.get("words") or []]) for t in doc["takes"] if t.get("speech")]
    fala_toks = [tokens(f["text"]) for f in falas]
    stream = [tok for ft in fala_toks for tok in ft]
    hit = [set() for _ in falas]
    by_fala = [dict() for _ in falas]
    unscripted = []
    for name, words in spoken:
        tt = tokens(" ".join(words))
        if not tt:
            continue
        got = sum(b.size for b in _matched(tt, stream)) if stream else 0
        score = got / len(tt)
        if score < UNSCRIPTED:
            unscripted.append({"take": name, "text": " ".join(words), "score": round(score, 2)})
        for i, ft in enumerate(fala_toks):
            if not ft:
                continue
            idx = {b.b + k for b in _matched(tt, ft) for k in range(b.size)}
            if idx:
                hit[i] |= idx
                by_fala[i][name] = len(idx) / len(ft)
    out = []
    for f, ft, h, takes in zip(falas, fala_toks, hit, by_fala):
        cov = len(h) / len(ft) if ft else 0.0
        best = [n for n, s in takes.items() if s >= 0.3]          # in ingest order
        out.append({**f, "coverage": round(cov, 2), "takes": best})
    return out, unscripted


# ------------------------------------------------------------------ the check

def check(doc: dict, script_path: Path, root: Path | None = None, work: Path | None = None) -> dict:
    """The `script` block of ingest.json (additive): requests, the folder's material, what is
    missing, the scripted lines and the takes outside the script."""
    text = script_path.read_text(encoding="utf-8-sig")
    parsed = parse(text)
    mat = material(doc, root, work)
    pool = {"tela": [s["take"] for s in mat["screen"]], "print": mat["images"],
            "close": mat["silent"], "broll": mat["silent"]}
    reqs = []
    for r in parsed["requires"]:
        have = pool[r["kind"]]
        if r["kind"] in ("tela", "print"):
            status = "ok?" if have else "falta"
        else:
            status = "confira"
        reqs.append({**r, "status": status, "candidates": have[:8]})
    out = {"file": str(script_path), "requires": reqs, "material": mat,
           "missing": [{"kind": r["kind"], "section": r["section"], "text": r["text"]} for r in reqs if r["status"] == "falta"]}
    if mat["transcribed"]:
        falas, unscripted = compare_speech(doc, parsed["falas"])
        out["falas"] = falas
        out["unscripted"] = unscripted
        out["notRecorded"] = [{"section": f["section"], "text": f["text"]} for f in falas if f["coverage"] < SPOKEN]
    else:
        out["falas"] = [{**f, "coverage": None, "takes": []} for f in parsed["falas"]]
    return out


def report_lines(sc: dict) -> list[str]:
    """Portuguese lines for the ingest summary."""
    lines = [f"roteiro ({Path(sc['file']).name}): {len(sc['falas'])} falas, {len(sc['requires'])} pedidos de material"]
    where = lambda r: f" ({r['section']})" if r.get("section") else ""
    for r in sc["requires"]:
        if r["status"] == "falta":
            what = ("nenhum vídeo com cara de captura (nome RPReplay, Screen Recording, Gravação de Tela, captura; "
                    "ou tamanho que não é de câmera) na pasta") if r["kind"] == "tela" else "nenhuma imagem na pasta"
            lines.append(f"! falta {KIND_PT[r['kind']]}: «{r['text']}»{where(r)}: {what}")
        elif r["status"] == "ok?":
            lines.append(f"{KIND_PT[r['kind']]}: «{r['text']}»{where(r)}: candidatos {', '.join(r['candidates'])} (confira)")
    visual = [r for r in sc["requires"] if r["kind"] in ("close", "broll")]
    if visual:
        silent = sc["material"]["silent"]
        asked = "; ".join(f"«{r['text']}»{where(r)}" for r in visual[:6]) + (f" e mais {len(visual) - 6}" if len(visual) > 6 else "")
        if not sc["material"]["transcribed"]:
            lines.append(f"close/B-roll: o roteiro pede {len(visual)} ({asked}); sem transcrição não sei quais tomadas são sem fala: confira nas pranchas")
        else:
            has = f"{len(silent)} tomada(s) sem fala ({', '.join(silent[:8])})" if silent else "nenhuma tomada sem fala"
            flag = "! " if len(silent) < len(visual) else ""
            lines.append(f"{flag}close/B-roll: o roteiro pede {len(visual)} ({asked}); a pasta tem {has}. "
                         "Um close pode sair de tomada com fala: confira nas pranchas")
    if "notRecorded" in sc:
        for f in sc["notRecorded"]:
            lines.append(f"! fala do roteiro sem tomada: «{f['text']}»{where(f)}")
        for u in sc["unscripted"]:
            lines.append(f"! fala gravada fora do roteiro: {u['take']} «{u['text']}» "
                         "(reação forte fora do roteiro é candidata a gancho: pergunte antes de cortar)")
    else:
        lines.append("falas não comparadas: o ingest foi sem transcrição")
    return lines
