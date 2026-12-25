#!/usr/bin/env python
"""Helper for the clipforge-animation-composer Skill.

It removes the error-prone plumbing around the local animation API
(http://127.0.0.1:5187/api/animation) and the production pipeline that makes the
narration. It never decides anything editorial: the narrative, the document and
the approvals stay with the agent and the user.

Subcommands (run `composer.py <command> --help`):

  table      narrative.json -> the per-scene table the user approves (words and seconds
             at the measured pt-BR pace) plus warnings
  voices     the narration voices installed for a language, to choose narrative.json `voice`
  narrate    narrative.json -> production chain -> narration WAV + Whisper transcript
             (needs --scratch-approve: it approves the production gates itself)
  tracks     list the music catalog tracks (only the ones with a licence note can be mixed)
  asset      import an image/video/audio file into the animation project (idempotent by SHA-256);
             the assetId is printed and kept in the state under a name
  words      transcript.json -> word index, seconds and frames, to choose wordStart/wordEnd
  align      narrative.json + transcript.json -> suggested wordStart/wordEnd per scene
  save       document.json -> validate and save an immutable revision (--only-scene guard)
  diff       two documents -> which named scenes (and root fields) differ
  scenes     the current revision's scenes with start, end and middle frame
  lint       layout lint of the current revision (exit 1 on errors)
  preview    PNG of the middle frame of each (or one named) scene, and a contact sheet
  render     render a profile, wait, download, check the MP4

Invariants kept here on purpose:
  * the document bytes are sent exactly as written (the API stores them as received);
  * the transcript word indexes are the only temporal authority (`align` only proposes);
  * the user's own voice (a clone of a real person) narrates only when the user asked for it for a video
    of theirs: `narrate` never falls back to it, and says which voices exist instead;
  * nothing here publishes anything.
Standard library only, plus the repository's own `formats`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

# At the end of sys.path, as formats/__init__.py asks: nothing at the root may win over the standard library.
if (_ROOT := str(Path(__file__).resolve().parents[3])) not in sys.path:
    sys.path.append(_ROOT)
import formats  # noqa: E402

DEFAULT_API = "http://127.0.0.1:5187"
FPS = 30
# A cautious pt-BR planning pace: real takes went from 2.5 to 3.5 words/s, depending on the voice and the text.
# `wordsPerSecond` in the narrative replaces it; recalibrate with the first real narration.
DEFAULT_WPS = 2.7
# References the table compares with, never rules: `pace` in narrative.json changes or turns off (null) each one.
DEFAULT_PACE: dict[str, Any] = {"openingSeconds": 3.0, "sceneSeconds": 6.0, "totalSeconds": [15, 45], "variedSentences": True}
# Voice ids that are a clone of the user (docs/index.html#animacao-voz).
OWNER_VOICE_SUFFIX = ":clone-user"
# Narrative language -> narration profile language (the API has no plain "en").
PROFILE_LANGUAGE = {"pt-BR": "pt-br", "en": "en-us"}
STATE_FILE = "composer-state.json"
SENTENCE_END = re.compile(r"[.?!…]+[\"”’')\]]*$")


class ComposerError(Exception):
    """A problem the agent can fix; printed without a traceback."""


# ----------------------------------------------------------------------------- HTTP

class Response:
    def __init__(self, status: int, headers: dict[str, str], body: bytes):
        self.status, self.headers, self.body = status, headers, body

    def json(self) -> Any:
        return json.loads(self.body.decode("utf-8-sig"))


class Api:
    """Thin urllib client. `base` is the server root; routes are passed with their /api prefix."""

    def __init__(self, base: str = DEFAULT_API, timeout: float = 600):
        self.base = base.rstrip("/")
        self.timeout = timeout

    def request(self, method: str, path: str, *, body: Any = None, data: bytes | None = None,
                headers: dict[str, str] | None = None, ok: tuple[int, ...] = ()) -> Response:
        hdrs = dict(headers or {})
        payload = data
        if body is not None:
            payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json; charset=utf-8")
        elif data is not None:
            hdrs.setdefault("Content-Type", "application/json; charset=utf-8")
        req = urllib.request.Request(self.base + path, data=payload, method=method, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as res:
                return Response(res.status, dict(res.headers), res.read())
        except urllib.error.HTTPError as err:
            resp = Response(err.code, dict(err.headers), err.read())
            if err.code in ok:
                return resp
            raise ComposerError(describe_error(method, path, resp)) from None
        except urllib.error.URLError as err:
            raise ComposerError(f"API inacessível em {self.base}: {err.reason}. "
                                "Suba a API (README) ou use --api.") from None

    def get_json(self, path: str) -> Any:
        return self.request("GET", path).json()

    def post_json(self, path: str, body: Any = None, *, idempotent: bool = False) -> Any:
        headers = {"Idempotency-Key": str(uuid.uuid4())} if idempotent else None
        return self.request("POST", path, body=body if body is not None else None,
                            headers=headers).json()


def describe_error(method: str, path: str, resp: Response) -> str:
    try:
        err = resp.json()
    except Exception:
        return f"{method} {path} -> {resp.status} {resp.body[:400]!r}"
    if not isinstance(err, dict):
        return f"{method} {path} -> {resp.status} {str(err)[:400]}"
    lines = [f"{method} {path} -> {resp.status} {err.get('code', '')} {err.get('error') or err.get('message') or ''}".strip()]
    if err.get("hint"):
        lines.append(f"  dica: {err['hint']}")
    for issue in (err.get("issues") or [])[:30]:
        lines.append("  " + format_issue(issue))
    return "\n".join(lines)


def format_issue(issue: dict[str, Any]) -> str:
    frame = f" quadro {issue['frame']}" if issue.get("frame") is not None else ""
    text = f"{issue.get('severity', '?'):7} {issue.get('code', '')}{frame} {issue.get('path', '')} {issue.get('message', '')}"
    if issue.get("hint"):
        text += f" (dica: {issue['hint']})"
    return text.strip()


# ------------------------------------------------------------------------ narrative

_WORD = re.compile(r"[\w'’\-]+", re.UNICODE)


def tokens(text: str) -> list[str]:
    return _WORD.findall(text)


def norm_token(token: str) -> str:
    token = unicodedata.normalize("NFD", token.lower())
    token = "".join(c for c in token if unicodedata.category(c) != "Mn")
    return re.sub(r"[^\w]", "", token)


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.?!…])\s+", text.strip())
    return [p for p in parts if p]


def load_narrative(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    problems: list[str] = []
    if not isinstance(data, dict):
        raise ComposerError("narrative.json precisa ser um objeto.")
    for key in ("title", "language"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            problems.append(f"campo '{key}' ausente")
    if data.get("language") not in ("pt-BR", "en"):
        problems.append("language precisa ser 'pt-BR' ou 'en'")
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        problems.append("scenes precisa ter ao menos uma cena")
        scenes = []
    seen: set[str] = set()
    for i, scene in enumerate(scenes):
        label = f"scenes[{i}]"
        if not isinstance(scene, dict):
            problems.append(f"{label} precisa ser objeto")
            continue
        for key in ("name", "beat", "narration", "visual"):
            if not isinstance(scene.get(key), str) or not scene[key].strip():
                problems.append(f"{label}.{key} ausente")
        name = scene.get("name")
        if isinstance(name, str):
            if name in seen:
                problems.append(f"{label}.name repetido: '{name}' (os ajustes são pedidos pelo nome)")
            seen.add(name)
            if len(name) > 80:
                problems.append(f"{label}.name passa de 80 caracteres")
    pace = data.get("pace", {})
    if not isinstance(pace, dict) or set(pace) - set(DEFAULT_PACE):
        problems.append(f"pace aceita só {', '.join(DEFAULT_PACE)}")
    elif (total := pace.get("totalSeconds")) is not None and not (isinstance(total, list) and len(total) == 2):
        problems.append("pace.totalSeconds precisa ser [mínimo, máximo] ou null")
    voice = data.get("voice")
    if voice is not None and not (isinstance(voice, dict) and all(isinstance(voice.get(k), str) and voice[k].strip()
                                                                   for k in ("modelId", "voice"))):
        problems.append("voice precisa de 'modelId' e 'voice' (veja composer.py voices)")
    if problems:
        raise ComposerError("narrative.json inválido:\n  " + "\n  ".join(problems))
    return data


def pace_rows(narrative: dict[str, Any], wps: float | None = None) -> tuple[list[dict[str, Any]], list[str]]:
    wps = float(wps or narrative.get("wordsPerSecond") or DEFAULT_WPS)
    pace = {**DEFAULT_PACE, **narrative.get("pace", {})}
    rows: list[dict[str, Any]] = []
    warnings: list[str] = []
    for i, scene in enumerate(narrative["scenes"]):
        words = len(tokens(scene["narration"]))
        seconds = words / wps
        rows.append({"index": i, "name": scene["name"], "beat": scene["beat"], "words": words,
                     "seconds": round(seconds, 1), "scene": scene})
        if re.search(r"\d", scene["narration"]):
            warnings.append(f"'{scene['name']}': a narração tem dígitos; número, data, hora, moeda e porcentagem são "
                            "lidos, mas sinais como × ÷ / = − ² precisam ir por extenso.")
        if pace["sceneSeconds"] and seconds > pace["sceneSeconds"]:
            warnings.append(f"'{scene['name']}': {seconds:.1f} s; acima de {pace['sceneSeconds']:g} s, veja se o estilo quer a cena "
                            "parada ou um evento visual no meio.")
        if scene["narration"].strip()[-1] not in ".?!…":
            warnings.append(f"'{scene['name']}': a narração não termina em fim de frase (o corte da cena cai no meio de palavra).")
        if scene.get("sources") is None and re.search(r"\d", scene.get("onScreenText", "")) and not scene.get("claims"):
            warnings.append(f"'{scene['name']}': o texto na tela tem número, mas a cena não cita 'claims' com fonte.")
    first = sentences(narrative["scenes"][0]["narration"])
    limit = round(pace["openingSeconds"] * wps) if pace["openingSeconds"] else None
    if first and limit and len(tokens(first[0])) > limit:
        warnings.append(f"gancho: a primeira frase tem {len(tokens(first[0]))} palavras (~{len(tokens(first[0])) / wps:.1f} s); "
                        f"a referência é {pace['openingSeconds']:g} s (~{limit} palavras); abertura lenta é escolha do estilo.")
    total_words = sum(r["words"] for r in rows)
    total = total_words / wps
    low, high = pace["totalSeconds"] or (0, float("inf"))
    if total < low:
        warnings.append(f"total {total:.0f} s: abaixo de {low:g} s; confirme que é a duração combinada.")
    elif total > high:
        warnings.append(f"total {total:.0f} s: acima de {high:g} s; confirme que é a duração combinada.")
    lengths = [len(tokens(s)) for r in rows for s in sentences(r["scene"]["narration"])]
    if pace["variedSentences"] and len(lengths) >= 4 and len(set(lengths)) == 1:
        warnings.append("todas as frases têm o mesmo tamanho: se não for de propósito, varie.")
    return rows, warnings


def cmd_table(args: argparse.Namespace) -> int:
    narrative = load_narrative(Path(args.narrative))
    rows, warnings = pace_rows(narrative, args.wps)
    wps = args.wps or narrative.get("wordsPerSecond") or DEFAULT_WPS
    total_words = sum(r["words"] for r in rows)
    print(f"# {narrative['title']} ({narrative['language']}, {wps} palavras/s)\n")
    print("| # | Cena | Batida | Narração (exata) | Visual | Texto na tela | Template | Palavras | s |")
    print("|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        s = r["scene"]
        cells = [str(r["index"] + 1), s["name"], s["beat"], s["narration"], s["visual"],
                 s.get("onScreenText", "—"), s.get("template", "—"), str(r["words"]), f"{r['seconds']:.1f}"]
        print("| " + " | ".join(c.replace("|", "/").replace("\n", " ") for c in cells) + " |")
    print(f"\nTotal: {total_words} palavras, ~{total_words / wps:.1f} s de fala (mais pausas entre frases e a cena final).")
    sources = narrative.get("sources") or []
    if sources:
        print("\nFontes:")
        for src in sources:
            print(f"- {src.get('title', '')} — {src.get('url', '')} (acessada em {src.get('accessedAt', '?')})")
    if warnings:
        print("\nAvisos:")
        for w in warnings:
            print(f"- {w}")
    return 0


# ------------------------------------------------------------------- frames & words

def frame_floor(seconds: float) -> int:
    micro = int(seconds * 1_000_000 + 0.5)  # round half up, as the contract does
    return micro * FPS // 1_000_000


def frame_ceil(seconds: float) -> int:
    micro = int(seconds * 1_000_000 + 0.5)
    return -(-micro * FPS // 1_000_000)


def word_end_frame(start: float, end: float) -> int:
    """End frame of a word in the document timeline: max(ceil(end), floor(start) + 1)."""
    return max(frame_ceil(end), frame_floor(start) + 1)


def load_transcript(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    words = data["words"] if isinstance(data, dict) else data
    return [{"index": w["index"], "text": w["text"], "start": w["startSeconds"], "end": w["endSeconds"]} for w in words]


def cmd_words(args: argparse.Namespace) -> int:
    for w in load_transcript(Path(args.transcript)):
        print(f"{w['index']:>4}  {w['text']:<22} {w['start']:7.2f}-{w['end']:<7.2f} s   "
              f"quadros {frame_floor(w['start']):>4}-{word_end_frame(w['start'], w['end']):<4}")
    return 0


def align_scenes(narrative: dict[str, Any], words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Maps each scene's script text onto transcript word indexes.

    Whisper may split, merge or respell words, so this is a proposal: sequence-match the
    normalised tokens, take the last matched token of each scene as `wordEnd` and the first
    word after the previous scene as `wordStart`. The agent must read the result against
    `words` before writing timing.
    """
    script: list[tuple[int, str]] = []
    for si, scene in enumerate(narrative["scenes"]):
        for tok in tokens(scene["narration"]):
            script.append((si, norm_token(tok)))
    heard = [norm_token(w["text"]) for w in words]
    matcher = SequenceMatcher(a=[t for _, t in script], b=heard, autojunk=False)
    mapping: dict[int, int] = {}
    for block in matcher.get_matching_blocks():
        for k in range(block.size):
            mapping[block.a + k] = block.b + k
    results: list[dict[str, Any]] = []
    previous_end = -1
    cursor = 0
    for si, scene in enumerate(narrative["scenes"]):
        count = len(tokens(scene["narration"]))
        span = range(cursor, cursor + count)
        matched = [mapping[k] for k in span if k in mapping]
        cursor += count
        if not matched:
            results.append({"name": scene["name"], "wordStart": None, "wordEnd": None, "matched": 0,
                            "expected": count, "note": "nenhuma palavra casou"})
            continue
        end = max(matched)
        start = previous_end + 1
        last_scene = si == len(narrative["scenes"]) - 1
        if last_scene:
            end = len(words) - 1  # the last scene keeps everything that is left of the narration
        note = ""
        if not SENTENCE_END.search(words[end]["text"]) and not last_scene:
            note = "wordEnd não termina em fim de frase; confira"
        if len(matched) < 0.8 * count:
            note = (note + "; " if note else "") + f"só {len(matched)} de {count} palavras casaram"
        results.append({"name": scene["name"], "wordStart": start, "wordEnd": end, "matched": len(matched),
                        "expected": count, "note": note,
                        "text": " ".join(w["text"] for w in words[start:end + 1])})
        previous_end = end
    return results


def cmd_align(args: argparse.Namespace) -> int:
    narrative = load_narrative(Path(args.narrative))
    words = load_transcript(Path(args.transcript))
    results = align_scenes(narrative, words)
    for r in results:
        if r["wordStart"] is None:
            print(f"{r['name']}: SEM CORRESPONDÊNCIA ({r['note']})")
            continue
        w0, w1 = words[r["wordStart"]], words[r["wordEnd"]]
        print(f"{r['name']}: wordStart {r['wordStart']} wordEnd {r['wordEnd']} "
              f"({w0['start']:.2f}-{w1['end']:.2f} s, quadros {frame_floor(w0['start'])}-{word_end_frame(w1['start'], w1['end'])}) "
              f"casadas {r['matched']}/{r['expected']}" + (f"  AVISO: {r['note']}" if r["note"] else ""))
        print(f"    ouvido: {r['text']}")
    duration_ms = None
    try:
        duration_ms = json.loads(Path(args.transcript).read_text(encoding="utf-8-sig")).get("durationMilliseconds")
    except (OSError, ValueError, AttributeError):
        pass
    if duration_ms:
        audio_end = -(-int(duration_ms) * FPS // 1000)
        print(f"\náudio: {duration_ms} ms = {audio_end} quadros. A última cena pode usar durationFrames = "
              f"{audio_end + args.tail} - (quadro de fim da cena anterior): o fim do áudio não é cortado "
              "(audio.narration.trailing_cut) e sobra uma pausa final de "
              f"{args.tail} quadros.")
    if args.json:
        Path(args.json).write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


# --------------------------------------------------------------- production chain

def uid() -> str:
    return str(uuid.uuid4())


def build_script_document(narrative: dict[str, Any], claim_ids: dict[str, str]) -> dict[str, Any]:
    """clipforge.script-import v2 `document` from the approved narrative: one section per scene, in the free
    structure. Only a narrative that names a `sectionKind` asks for the four-part structure; there, scenes without
    one are still filled by position."""
    scenes = narrative["scenes"]
    free = not any(scene.get("sectionKind") for scene in scenes)
    sections = []
    for i, scene in enumerate(scenes):
        kind = "section" if free else scene.get("sectionKind")
        if kind is None:
            if i == 0:
                kind = "hook"
            elif i == len(scenes) - 1 and len(scenes) > 1:
                kind = "conclusion"
            elif i == len(scenes) - 2 and len(scenes) > 3:
                kind = "payoff"
            else:
                kind = "development"
        scene_claims = [claim_ids[c] for c in scene.get("claims", [])]
        paragraphs = []
        for sentence in sentences(scene["narration"]):
            paragraphs.append({"id": uid(), "text": sentence, "kind": "factual" if scene_claims else "editorial",
                               "claimIds": scene_claims, "pauseAfterMilliseconds": 0})
        sections.append({"id": uid(), "title": scene["name"], "kind": kind, "paragraphs": paragraphs})
    return {"title": narrative["title"], "language": narrative["language"], **({"structure": "free"} if free else {}),
            "sections": sections,
            "glossary": [{"term": g["term"], "pronunciation": g["pronunciation"]} for g in narrative.get("glossary", [])]}


def build_research_document(narrative: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    source_ids = {s["id"]: uid() for s in narrative.get("sources", [])}
    claim_ids: dict[str, str] = {}
    claims = []
    for claim in narrative.get("claims", []):
        claim_ids[claim["id"]] = uid()
        claims.append({"id": claim_ids[claim["id"]], "text": claim["text"], "classification": "verified",
                       "evidence": [{"sourceId": source_ids[e["source"]], "excerpt": e["excerpt"]} for e in claim["evidence"]]})
    sources = [{"id": source_ids[s["id"]], "title": s["title"], "url": s["url"], "accessedAt": s["accessedAt"]}
               for s in narrative.get("sources", [])]
    return {"sources": sources, "claims": claims, "gaps": []}, claim_ids


def is_owner_voice(voice: str) -> bool:
    return voice.endswith(OWNER_VOICE_SUFFIX)


def voice_lines(catalog: list[dict[str, Any]], language: str) -> list[str]:
    """One line per installed voice of `language`, then the ones that exist but cannot be used now."""
    code = language.lower()
    lines, missing = [], []
    for model in catalog:
        if not any(l == code or l.startswith(code + "-") for l in model.get("languages") or []):
            continue
        for voice in model.get("voices") or []:
            notes = ["aceita estilo"] if model.get("supportsStyle") else []
            if is_owner_voice(voice):
                notes.append("voz do próprio usuário: só quando ele pedir, para um vídeo dele")
            lines.append(f"  modelId {model['id']}, voice {voice}" + (f" ({'; '.join(notes)})" if notes else ""))
        missing += [f"  indisponível: {voice} ({reason})" for voice, reason in (model.get("unavailableVoices") or {}).items()]
    return (lines or ["  nenhuma voz instalada para este idioma"]) + missing


def cmd_voices(args: argparse.Namespace) -> int:
    print(f"vozes de narração em {args.language}:")
    print("\n".join(voice_lines(Api(args.api or DEFAULT_API).get_json("/api/narration-models"), args.language)))
    return 0


def choose_voice(api: Api, narrative: dict[str, Any], owner_request: str | None) -> dict[str, Any]:
    """The profile fields of the voice the narrative chose. Without a choice the API's default would answer, and in
    pt-BR that default is the user's own clone: refuse and show the voices rather than lend that voice to a piece."""
    catalog = api.get_json("/api/narration-models")
    voice = narrative.get("voice")
    if voice is None:
        code = PROFILE_LANGUAGE[narrative["language"]]
        marks = [(m["id"], m["defaultVoices"][code]) for m in catalog if code in (m.get("defaultVoices") or {})]
        if not marks or is_owner_voice(marks[0][1]):
            raise ComposerError("escolha a voz com o usuário e grave em narrative.json, por exemplo "
                                '"voice": { "modelId": "…", "voice": "…" }. Vozes:\n'
                                + "\n".join(voice_lines(catalog, narrative["language"])))
        voice = {"modelId": marks[0][0], "voice": marks[0][1]}
    if is_owner_voice(voice["voice"]) and not (owner_request or "").strip():
        raise ComposerError(f"{voice['voice']} é a voz do próprio usuário. Só entra quando ele pede, para um vídeo dele: "
                            'repita com --owner-voice "a frase dele, palavra por palavra". Outras vozes:\n'
                            + "\n".join(voice_lines(catalog, narrative["language"])))
    print(f"voz: {voice['modelId']} / {voice['voice']}", file=sys.stderr)
    return {k: voice[k] for k in ("modelId", "voice", "style", "speed") if voice.get(k) is not None}


def cmd_narrate(args: argparse.Namespace) -> int:
    if not args.scratch_approve:
        raise ComposerError(
            "narrate aprova os portões de briefing, pesquisa e roteiro da produção por conta própria. "
            "Use --scratch-approve só em raiz de dados descartável ou quando o usuário mandou aprovar. "
            "Na raiz real, os portões são do usuário (Skills de produção; /production).")
    narrative = load_narrative(Path(args.narrative))
    if not narrative.get("sources") or not narrative.get("claims"):
        raise ComposerError("narrative.json precisa de 'sources' e 'claims' com evidências (a pesquisa é obrigatória "
                            "na produção). Sem fato a citar, a narração ainda precisa de ao menos uma fonte do tema.")
    api = Api(args.api)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    prod = "/api/production-projects"
    if args.resume:
        # A run that failed after the narration job was queued (or finished) resumes here instead of creating a
        # new production: a second narration would spend GPU minutes and give another take of the voice.
        return finish_narration(api, args, narrative, out, {"productionProjectId": args.resume})
    voice = choose_voice(api, narrative, args.owner_voice)
    # The brief's `format` is the production pipeline's own field (it has no vertical value); the size of the
    # video is the one of the animation document, vertical or horizontal.
    brief = {"title": narrative["title"], "language": narrative["language"], "audience": narrative.get("audience", "Público geral"),
             "format": "16:9", "targetDurationSeconds": int(narrative.get("targetSeconds", 25))}
    created = api.post_json(prod, {"brief": brief}, idempotent=True)
    pid, brief_rev = created["id"], created["currentRevisionId"]
    approve = {"decision": "approved", "confirmed": True, "reason": "aprovação delegada (--scratch-approve)"}
    api.post_json(f"{prod}/{pid}/revisions/{brief_rev}/review", approve, idempotent=True)
    research_doc, claim_ids = build_research_document(narrative)
    research = api.post_json(f"{prod}/{pid}/research/imports", {"package": {
        "contract": "clipforge.research-import", "version": 1, "productionProjectId": pid, "briefRevisionId": brief_rev,
        "expectedResearchRevisionId": None, "document": research_doc}}, idempotent=True)
    research_rev = research["currentRevisionId"]
    api.post_json(f"{prod}/{pid}/research/revisions/{research_rev}/review", {"decision": "approved", "confirmed": True}, idempotent=True)
    script = api.post_json(f"{prod}/{pid}/script/imports/apply", {
        "contract": "clipforge.script-import", "version": 2, "productionProjectId": pid, "briefRevisionId": brief_rev,
        "researchRevisionId": research_rev, "expectedRevisionId": None,
        "document": build_script_document(narrative, claim_ids)}, idempotent=True)
    script_rev = script["revision"]["id"]
    api.post_json(f"{prod}/{pid}/script/revisions/{script_rev}/review", {"decision": "approved", "confirmed": True}, idempotent=True)
    profile_body: dict[str, Any] = {"expectedScriptRevisionId": script_rev,
                                    "language": PROFILE_LANGUAGE[narrative["language"]], "speed": 1, **voice}
    if args.seed is not None:
        profile_body["seed"] = args.seed
    profile = api.post_json(f"{prod}/{pid}/narration/profiles", profile_body, idempotent=True)
    profile_id = profile.get("id") or profile["profile"]["id"]
    api.post_json(f"{prod}/{pid}/narration/jobs", {"scriptRevisionId": script_rev, "profileId": profile_id,
                                                   "expectedRevisionId": None}, idempotent=True)
    print(f"produção {pid} (se algo falhar daqui em diante: narrate … --resume {pid})", file=sys.stderr)
    return finish_narration(api, args, narrative, out, {
        "productionProjectId": pid, "briefRevisionId": brief_rev, "researchRevisionId": research_rev,
        "scriptRevisionId": script_rev, "profileId": profile_id, "voice": voice,
        **({"ownerVoiceRequest": args.owner_voice} if is_owner_voice(voice["voice"]) else {})})


def finish_narration(api: Api, args: argparse.Namespace, narrative: dict[str, Any], out: Path, ids: dict[str, Any]) -> int:
    """Waits for the narration transcript, downloads WAV and transcript, creates the animation project and writes
    the narration block from the exchange package."""
    prod = "/api/production-projects"
    pid = ids["productionProjectId"]
    started = time.time()
    while True:
        time.sleep(args.poll)
        state = api.get_json(f"{prod}/{pid}/narration")
        rev = state.get("currentRevision") or {}
        status = (rev.get("transcript") or {}).get("status")
        print(f"\rnarração {int(time.time() - started)} s revisão={rev.get('id', '-')} transcrição={status or '-'}   ",
              end="", file=sys.stderr, flush=True)
        if rev and status == "completed":
            break
        if status in ("failed", "cancelled") or time.time() - started > args.timeout:
            raise ComposerError(f"narração/transcrição não concluiu (status {status}): {json.dumps(state)[:600]}")
    print(file=sys.stderr)
    rev_id = rev["id"]
    transcript = api.get_json(f"{prod}/{pid}/narration/revisions/{rev_id}/transcript")
    (out / "transcript.json").write_text(json.dumps(transcript, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "narration.wav").write_bytes(api.request("GET", f"{prod}/{pid}/narration/revisions/{rev_id}/audio").body)
    ids = {**ids, "narrationRevisionId": rev_id, "transcriptRevisionId": rev["transcript"]["transcriptRevisionId"]}
    (out / "ids.json").write_text(json.dumps(ids, indent=2) + "\n", encoding="utf-8")
    # The animation project and the narration block come from the package export: `basis.narration`
    # carries the transcript content hash, so nothing is read from the data root on disk.
    project = api.post_json("/api/animation/projects", {"name": args.project_name or narrative["title"][:100]})
    # `brand` is required as soon as the manifest has more than one kit (pixel and lotus since F6) and the project
    # has no document yet; it comes from the approved narrative.
    package_body: dict[str, Any] = {"language": narrative["language"], "narrationRevisionId": rev_id,
                                    "transcriptRevisionId": ids["transcriptRevisionId"]}
    if narrative.get("brand"):
        package_body["brand"] = narrative["brand"]
    package = api.request("POST", f"/api/animation/projects/{project['id']}/package", body=package_body).json()
    block = package["basis"]["narration"]
    # `basis.narration` may carry extra identity fields; the document block has exactly these three.
    narration_block = {k: block[k] for k in ("narrationRevisionId", "transcriptRevisionId", "transcriptContentHash")}
    (out / "audio-narration.json").write_text(json.dumps(narration_block, indent=2) + "\n", encoding="utf-8")
    state_path = out / STATE_FILE
    state_path.write_text(json.dumps({"api": args.api, "projectId": project["id"], "revisionId": None,
                                      "narration": narration_block}, indent=2) + "\n", encoding="utf-8")
    words = transcript["words"]
    print(f"produção {pid}\nnarração {rev_id} ({transcript.get('durationMilliseconds')} ms, {len(words)} palavras, modelo {transcript.get('model')})")
    print(f"projeto de animação {project['id']}\narquivos em {out}")
    return 0


# ----------------------------------------------------------- state, save, preview

def read_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise ComposerError(f"estado não encontrado: {path}. Rode 'narrate' ou 'save --project ID --api URL' primeiro.")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_state(path: Path, state: dict[str, Any]) -> None:
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def make_api(args: argparse.Namespace, state: dict[str, Any]) -> Api:
    return Api(args.api or state.get("api") or DEFAULT_API)


def changed_scenes(old: dict[str, Any], new: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(names of scenes that differ or were added/removed, root fields that differ).

    Used by `save --only-scene`: an adjustment asked for one named scene must not silently
    touch another scene, the audio block or the data series.
    """
    root = sorted(k for k in set(old) | set(new) if k != "scenes" and old.get(k) != new.get(k))
    old_by = {s["name"]: s for s in old.get("scenes", [])}
    new_by = {s["name"]: s for s in new.get("scenes", [])}
    changed = sorted(n for n in set(old_by) | set(new_by) if old_by.get(n) != new_by.get(n))
    if [s["name"] for s in old.get("scenes", [])] != [s["name"] for s in new.get("scenes", [])] and not changed:
        changed.append("(ordem das cenas)")
    return changed, root


def cmd_diff(args: argparse.Namespace) -> int:
    old = json.loads(Path(args.old).read_text(encoding="utf-8-sig"))
    new = json.loads(Path(args.new).read_text(encoding="utf-8-sig"))
    changed, root = changed_scenes(old, new)
    print("cenas diferentes:", ", ".join(changed) if changed else "nenhuma")
    print("campos da raiz diferentes:", ", ".join(root) if root else "nenhum")
    return 0


def cmd_save(args: argparse.Namespace) -> int:
    state_path = Path(args.state)
    state = read_state(state_path) if state_path.exists() else {}
    if args.project:
        state["projectId"] = args.project
    if not state.get("projectId"):
        raise ComposerError("informe --project (ou use um --state com projectId).")
    api = make_api(args, state)
    state.setdefault("api", args.api or DEFAULT_API)
    raw = Path(args.document).read_bytes()
    project_id = state["projectId"]
    current = api.get_json(f"/api/animation/projects/{project_id}")["project"].get("currentRevisionId")
    if args.only_scene:
        if not current:
            raise ComposerError("--only-scene exige uma revisão anterior para comparar.")
        old = json.loads(api.request("GET", f"/api/animation/projects/{project_id}/revisions/{current}/document").body.decode("utf-8-sig"))
        changed, root = changed_scenes(old, json.loads(raw.decode("utf-8-sig")))
        extra = [n for n in changed if n not in args.only_scene]
        if extra or root:
            raise ComposerError(f"--only-scene {args.only_scene}: o documento também mudou {extra or ''} {('campos ' + str(root)) if root else ''}. "
                                "Desfaça essas mudanças ou tire a trava.")
        if not changed:
            print("nenhuma cena mudou; nada a salvar.")
            return 0
    check = api.request("POST", f"/api/animation/validate?projectId={project_id}", data=raw).json()
    for issue in check.get("issues", []):
        print(format_issue(issue))
    if not check["valid"]:
        print("documento inválido: nada foi gravado.", file=sys.stderr)
        return 1
    query = f"?expectedCurrentRevisionId={current or 'none'}"
    saved = api.request("POST", f"/api/animation/projects/{project_id}/revisions{query}", data=raw).json()
    rev = saved["revision"]
    state.update({"revisionId": rev["id"], "revisionNumber": rev["number"]})
    write_state(state_path, state)
    summary = saved.get("summary") or check.get("summary") or {}
    print(f"revisão {rev['number']} {rev['id']} ({'nova' if saved.get('created') else 'igual à atual'}); "
          f"{summary.get('durationFrames')} quadros, {len(summary.get('scenes', []))} cenas")
    return 0


def current_revision(api: Api, state: dict[str, Any], explicit: str | None = None) -> str:
    if explicit:
        return explicit
    if state.get("revisionId"):
        return state["revisionId"]
    project = api.get_json(f"/api/animation/projects/{state['projectId']}")["project"]
    if not project.get("currentRevisionId"):
        raise ComposerError("o projeto não tem revisão salva (rode 'save').")
    return project["currentRevisionId"]


def revision_summary(api: Api, state: dict[str, Any], rev: str) -> dict[str, Any]:
    raw = api.request("GET", f"/api/animation/projects/{state['projectId']}/revisions/{rev}/document").body
    check = api.request("POST", f"/api/animation/validate?projectId={state['projectId']}", data=raw).json()
    if not check["valid"]:
        raise ComposerError("a revisão não valida mais:\n  " + "\n  ".join(format_issue(i) for i in check["issues"]))
    document = json.loads(raw)
    return {**check["summary"], "width": document.get("width"), "height": document.get("height")}


def load_state_api(args: argparse.Namespace) -> tuple[dict[str, Any], Api, str]:
    state = read_state(Path(args.state))
    api = make_api(args, state)
    return state, api, current_revision(api, state, getattr(args, "revision", None))


ASSET_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov", ".m4v", ".webm", ".mkv",
                    ".wav", ".mp3", ".m4a", ".flac", ".ogg"}


def cmd_asset(args: argparse.Namespace) -> int:
    """Imports a file as a project asset (logo, backdrop, B-roll). The API stores the bytes once per SHA-256
    and answers 200 with the existing asset on a repeat, so re-running is safe. The state keeps name -> assetId,
    so the document is written with ids the agent did not copy by hand."""
    state_path = Path(args.state)
    state = read_state(state_path)
    api = make_api(args, state)
    path = Path(args.file)
    if path.suffix.lower() not in ASSET_EXTENSIONS:
        raise ComposerError(f"extensão {path.suffix or '(nenhuma)'} não é asset do motor: {sorted(ASSET_EXTENSIONS)}")
    data = path.read_bytes()
    route = f"/api/animation/projects/{state['projectId']}/assets?fileName={urllib.parse.quote(path.name)}"
    body = api.request("POST", route, data=data, headers={"Content-Type": "application/octet-stream"}).json()
    asset = body["asset"]
    name = args.name or path.stem
    state.setdefault("assets", {})[name] = asset["assetId"]
    write_state(state_path, state)
    status = "importado" if body.get("created") else "já existia (mesmos bytes)"
    print(f"{name}: {asset['assetId']} ({asset['kind']}, {asset['bytes']} bytes, {status})")
    return 0


def cmd_tracks(args: argparse.Namespace) -> int:
    """Lists the catalog tracks `audio.music.trackId` may use. Only `applicable` tracks (audio file and licence
    note on disk) can be mixed; the rest are shown so the agent knows why a favourite is missing."""
    api = Api(args.api or DEFAULT_API)
    catalog = api.get_json("/api/vertical-ads/tracks")
    usable = [t for t in catalog.get("tracks", []) if t.get("applicable")]
    print(f"catálogo {catalog.get('path')}: {len(usable)} de {len(catalog.get('tracks', []))} faixas usáveis")
    for t in catalog.get("tracks", []):
        mark = "ok " if t.get("applicable") else "-- "
        why = "" if t.get("applicable") else ("  (sem arquivo)" if not t.get("fileExists") else "  (sem nota de licença)")
        extra = ", ".join(f"{k} {t[k]}" for k in ("duration", "bpm", "dropAt") if t.get(k) is not None)
        print(f"{mark}{t['id']}  {t.get('title') or ''}  [{extra}]{why}")
    return 0


def cmd_scenes(args: argparse.Namespace) -> int:
    state, api, rev = load_state_api(args)
    summary = revision_summary(api, state, rev)
    print(f"revisão {rev}: {summary['durationFrames']} quadros ({summary['durationSeconds']} s)")
    for s in summary["scenes"]:
        print(f"{s['index'] + 1:>2}. {s['name']}  [{s['template']['id'] if s.get('template') else 'camadas'}]  "
              f"quadros {s['startFrame']}-{s['endFrame']} (meio {s['middleFrame']})")
    return 0


def slug(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:48] or "cena"


def wait_job(api: Api, status: dict[str, Any], timeout: float) -> dict[str, Any]:
    """Follows a render or lint job of the machine queue until it ends."""
    job = status["job"]["id"]
    started = time.time()
    while status["job"]["status"] in ("queued", "running"):
        if time.time() - started > timeout:
            raise ComposerError(f"o trabalho {job} passou de {timeout} s; ele continua na API (cancele com POST /api/animation/renders/{job}/cancel).")
        status = api.get_json(f"/api/animation/renders/{job}/wait?timeoutSeconds=20")
        print(f"\r{status['job']['status']} {status['job'].get('stage') or ''} {status['job'].get('progress', 0)}%   ",
              end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    return status


def cmd_lint(args: argparse.Namespace) -> int:
    state, api, rev = load_state_api(args)
    path = f"/api/animation/projects/{state['projectId']}/revisions/{rev}/lint"
    result = api.request("POST", path).json()
    # Not known yet: the answer is the job that makes it (202), and asking again reads the result.
    if "job" in result:
        status = wait_job(api, result, args.timeout)
        if status["job"]["status"] != "completed":
            raise ComposerError(f"lint {status['job']['status']}: {json.dumps(status.get('failure') or status['job'], ensure_ascii=False)[:1500]}")
        result = api.request("POST", path).json()
        if "job" in result:
            raise ComposerError("as regras do lint mudaram enquanto ele rodava; rode de novo.")
    print(f"lint da revisão {rev}: {result['errors']} erros, {result['warnings']} avisos "
          f"(quadros de layout {result.get('layoutFrames')}, movimento {result.get('motionFrames')})")
    for issue in result.get("issues", []):
        print(format_issue(issue))
    if args.out:
        Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 1 if result["errors"] else 0


def cmd_preview(args: argparse.Namespace) -> int:
    state, api, rev = load_state_api(args)
    summary = revision_summary(api, state, rev)
    wanted = args.scene or []
    names = [s["name"] for s in summary["scenes"]]
    unknown = [n for n in wanted if n not in names]
    if unknown:
        raise ComposerError(f"cena inexistente: {unknown}. Cenas: {names}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    base = f"/api/animation/projects/{state['projectId']}/revisions/{rev}"
    for s in summary["scenes"]:
        if wanted and s["name"] not in wanted:
            continue
        png = api.request("GET", f"{base}/frames/{s['middleFrame']}").body
        target = out / f"{s['index'] + 1:02d}-{slug(s['name'])}-f{s['middleFrame']}.png"
        target.write_bytes(png)
        print(f"{target} ({s['name']}, quadro {s['middleFrame']})")
    if args.sheet:
        sheet = out / f"contact-sheet-r{rev[:8]}.png"
        sheet.write_bytes(api.request("GET", f"{base}/contact-sheet?samples={args.samples}").body)
        print(f"{sheet} (folha de contato)")
    print("Abra os PNGs e olhe: texto cortado, área segura, contraste, cena errada.")
    return 0


# (numerator, denominator) of the document's size: a delivery has all of it, a draft two thirds (720 on the short side).
PROFILE_SCALE = {"draft": (2, 3), "delivery": (1, 1)}


def profile_size(summary: dict[str, Any], profile: str) -> tuple[int, int]:
    """The size of the MP4 of a revision, from the format of its document (formats/formats.json)."""
    size = (summary["width"], summary["height"])
    found = formats.for_size(*size)
    if found is None:
        raise ComposerError(f"o documento é {size[0]}x{size[1]}, que não é um formato de vídeo conhecido")
    part, whole = PROFILE_SCALE[profile]
    return found.width * part // whole, found.height * part // whole


def check_probe(probe: dict[str, Any], size: tuple[int, int], expected_frames: int, narrated: bool) -> list[str]:
    problems: list[str] = []
    width, height = size
    if (probe.get("width"), probe.get("height")) != (width, height):
        problems.append(f"tamanho {probe.get('width')}x{probe.get('height')} (esperado {width}x{height})")
    if probe.get("videoCodec") != "h264":
        problems.append(f"codec {probe.get('videoCodec')} (esperado h264)")
    if probe.get("frameRate") != "30/1":
        problems.append(f"taxa {probe.get('frameRate')} (esperado 30/1)")
    if probe.get("frames") != expected_frames:
        problems.append(f"{probe.get('frames')} quadros (esperado {expected_frames})")
    if narrated and not (probe.get("audioStreams") and probe.get("audioCodec") == "aac" and probe.get("audioSampleRate") == 48000):
        problems.append("faixa de áudio AAC 48 kHz ausente")
    return problems


def cmd_render(args: argparse.Namespace) -> int:
    state, api, rev = load_state_api(args)
    summary = revision_summary(api, state, rev)
    base = f"/api/animation/projects/{state['projectId']}/revisions/{rev}"
    resp = api.request("POST", f"{base}/renders", body={"profile": args.profile}, ok=(422,))
    if resp.status == 422:
        print(describe_error("POST", f"{base}/renders", resp), file=sys.stderr)
        print("Render recusado: corrija o lint e salve uma revisão nova (não force).", file=sys.stderr)
        return 1
    status = wait_job(api, resp.json(), args.timeout)
    job = status["job"]["id"]
    # A delivery whose lint nobody ran yet lints as the first step of the job: the same refusal of the 422, later.
    if (status.get("failure") or {}).get("code") == "animation.lint_blocking":
        for issue in (status.get("lint") or {}).get("issues", []):
            print(format_issue(issue), file=sys.stderr)
        print("Render recusado: corrija o lint e salve uma revisão nova (não force).", file=sys.stderr)
        return 1
    if status["job"]["status"] != "completed":
        print(f"render {status['job']['status']}: {json.dumps(status.get('failure') or status['job'], ensure_ascii=False)[:1500]}", file=sys.stderr)
        return 1
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(api.request("GET", f"/api/animation/renders/{job}/video").body)
    # The job status (probe, encoder, audio loudness, hashes) is the render's receipt: keep it next to the MP4.
    out.with_name(out.name + ".status.json").write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    probe = status["output"]["probe"]
    narrated = bool(summary.get("narration"))
    problems = check_probe(probe, profile_size(summary, args.profile), summary["durationFrames"], narrated)
    print(f"{out}  {out.stat().st_size} bytes  sha256 {digest[:16]}…  {probe['width']}x{probe['height']} "
          f"{probe['frames']} quadros {probe['durationSeconds']} s  encoder {status['output'].get('encoder')}")
    if status["output"].get("audio"):
        print("áudio:", json.dumps(status["output"]["audio"], ensure_ascii=False)[:300])
    check_with_ffmpeg(out, summary, Path(args.check_dir) if args.check_dir else None)
    for p in problems:
        print(f"PROBLEMA: {p}", file=sys.stderr)
    return 1 if problems else 0


def check_with_ffmpeg(video: Path, summary: dict[str, Any], check_dir: Path | None) -> None:
    """Independent check of the MP4 (the API's probe is the first one): ffprobe, plus one PNG per scene middle."""
    ffprobe, ffmpeg = shutil.which("ffprobe"), shutil.which("ffmpeg")
    if not ffprobe or not ffmpeg:
        print("ffprobe/ffmpeg fora do PATH: conferência independente pulada.")
        return
    info = subprocess.run([ffprobe, "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,nb_frames,duration",
                           "-of", "json", str(video)], capture_output=True, text=True, check=False)
    print("ffprobe:", " ".join(info.stdout.split())[:400])
    if check_dir is None:
        return
    check_dir.mkdir(parents=True, exist_ok=True)
    for s in summary["scenes"]:
        target = check_dir / f"{s['index'] + 1:02d}-{slug(s['name'])}.png"
        subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(video), "-vf", f"select=eq(n\\,{s['middleFrame']})",
                        "-frames:v", "1", str(target)], check=False)
        print(f"{target} (quadro {s['middleFrame']} do MP4)")


# ----------------------------------------------------------------------------- CLI

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="composer.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--state", default=STATE_FILE, help=f"arquivo de estado (padrão {STATE_FILE})")
        p.add_argument("--api", help=f"raiz da API (padrão do estado ou {DEFAULT_API})")

    p = sub.add_parser("table", help="tabela de aprovação da narrativa")
    p.add_argument("narrative")
    p.add_argument("--wps", type=float, help=f"palavras por segundo (padrão {DEFAULT_WPS})")
    p.set_defaults(func=cmd_table)

    p = sub.add_parser("voices", help="vozes de narração instaladas para um idioma")
    p.add_argument("--language", choices=("pt-BR", "en"), default="pt-BR")
    p.add_argument("--api", help=f"raiz da API (padrão {DEFAULT_API})")
    p.set_defaults(func=cmd_voices)

    p = sub.add_parser("narrate", help="narração e transcrição pela produção (portões aprovados por --scratch-approve)")
    p.add_argument("narrative")
    p.add_argument("--out", required=True)
    p.add_argument("--api", default=DEFAULT_API)
    p.add_argument("--scratch-approve", action="store_true")
    p.add_argument("--seed", type=int)
    p.add_argument("--owner-voice", metavar="FRASE", help="o pedido literal do usuário para usar a voz clonada dele")
    p.add_argument("--project-name")
    p.add_argument("--resume", metavar="PRODUCTION_ID", help="retoma uma produção já criada (não gera outra narração)")
    p.add_argument("--poll", type=float, default=5)
    p.add_argument("--timeout", type=float, default=1800)
    p.set_defaults(func=cmd_narrate)

    p = sub.add_parser("words", help="palavras da transcrição com índice, segundos e quadros")
    p.add_argument("transcript")
    p.set_defaults(func=cmd_words)

    p = sub.add_parser("align", help="propõe wordStart/wordEnd por cena")
    p.add_argument("narrative")
    p.add_argument("transcript")
    p.add_argument("--json")
    p.add_argument("--tail", type=int, default=12, help="quadros de pausa depois do áudio na última cena (padrão 12)")
    p.set_defaults(func=cmd_align)

    p = sub.add_parser("save", help="valida e grava uma revisão")
    common(p)
    p.add_argument("document")
    p.add_argument("--project")
    p.add_argument("--only-scene", action="append", help="só estas cenas podem ter mudado em relação à revisão atual")
    p.set_defaults(func=cmd_save)

    p = sub.add_parser("diff", help="cenas e campos que mudaram entre dois documentos")
    p.add_argument("old")
    p.add_argument("new")
    p.set_defaults(func=cmd_diff)

    p = sub.add_parser("tracks", help="faixas do catálogo de trilhas (só as com nota de licença entram na mixagem)")
    p.add_argument("--api", help=f"raiz da API (padrão {DEFAULT_API})")
    p.set_defaults(func=cmd_tracks)

    p = sub.add_parser("asset", help="importa um arquivo como asset do projeto (logo, fundo, B-roll)")
    common(p)
    p.add_argument("file")
    p.add_argument("--name", help="nome no estado (padrão: nome do arquivo sem extensão)")
    p.set_defaults(func=cmd_asset)

    p = sub.add_parser("scenes", help="cenas da revisão com quadros")
    common(p)
    p.add_argument("--revision")
    p.set_defaults(func=cmd_scenes)

    p = sub.add_parser("lint", help="lint de layout")
    common(p)
    p.add_argument("--revision")
    p.add_argument("--out", help="salva o resultado JSON")
    p.add_argument("--timeout", type=float, default=1800, help="segundos de espera pelo trabalho na fila (padrão 1800)")
    p.set_defaults(func=cmd_lint)

    p = sub.add_parser("preview", help="PNG do meio de cada cena e folha de contato")
    common(p)
    p.add_argument("--revision")
    p.add_argument("--out", required=True)
    p.add_argument("--scene", action="append", help="só esta cena (repita para várias)")
    p.add_argument("--sheet", action="store_true", help="também a folha de contato")
    p.add_argument("--samples", type=int, default=6)
    p.set_defaults(func=cmd_preview)

    p = sub.add_parser("render", help="renderiza, espera, baixa e confere")
    common(p)
    p.add_argument("--revision")
    p.add_argument("--profile", choices=sorted(PROFILE_SCALE), default="delivery")
    p.add_argument("--out", required=True)
    p.add_argument("--check-dir", help="grava um PNG do MP4 no meio de cada cena")
    p.add_argument("--timeout", type=float, default=1800)
    p.set_defaults(func=cmd_render)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ComposerError as err:
        print(f"erro: {err}", file=sys.stderr)
        return 2
    except (OSError, KeyError, ValueError) as err:
        print(f"erro: {type(err).__name__}: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
