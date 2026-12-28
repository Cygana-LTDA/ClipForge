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
             (needs --scratch-approve: it approves the production gates itself), and which stretches
             were not heard as they are written
  tracks     list the music catalog tracks (only the ones with a licence note can be mixed)
  asset      import an image/video/audio file into the animation project (idempotent by SHA-256);
             the assetId is printed and kept in the state under a name
  words      transcript.json -> word index, seconds and frames, to choose wordStart/wordEnd
  align      narrative.json + transcript.json -> suggested wordStart/wordEnd per scene, and the real pauses
  save       document.json -> validate and save an immutable revision (--only-scene guard;
             --new-project for a piece without narration)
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
Standard library only, plus the repository's own `formats`. Beside this file: `narrative_file` (the narrative.json),
`word_timing` and `spoken_numbers` (transcript, pauses, what was heard) and `narration_wait` (what is shown while the API works).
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
from pathlib import Path
from typing import Any

# At the end of sys.path, as formats/__init__.py asks: nothing at the root may win over the standard library.
if (_ROOT := str(Path(__file__).resolve().parents[3])) not in sys.path:
    sys.path.append(_ROOT)
import formats  # noqa: E402
# The commands and the documents written as code (examples/) read these names from here.
from narrative_file import (DEFAULT_WPS, ComposerError, is_silent, load_narrative, pace_rows, paragraphs_of,  # noqa: E402
                            pause_lines, spoken_scenes, total_seconds)
from narration_wait import Progress, audio_line, job_line, narration_failure, narration_line, voice_catalog  # noqa: E402
from word_timing import (FPS, add_pauses, align_scenes, check_speech, frame_ceil, frame_floor, load_transcript,  # noqa: E402
                         loudness_windows, speech_lines, speech_windows, transcript_words, word_end_frame)

DEFAULT_API = "http://127.0.0.1:5187"
# Voice ids that are a clone of the user (docs/index.html#animacao-voz).
OWNER_VOICE_SUFFIX = ":clone-user"
# Narrative language -> narration profile language (the API has no plain "en").
PROFILE_LANGUAGE = {"pt-BR": "pt-br", "en": "en-us"}
STATE_FILE = "composer-state.json"
SOURCE_NAMES = {"document": "documento", "calculation": "conta própria"}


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

def cmd_table(args: argparse.Namespace) -> int:
    narrative = load_narrative(Path(args.narrative))
    rows, warnings = pace_rows(narrative, args.wps)
    wps = args.wps or narrative.get("wordsPerSecond") or DEFAULT_WPS
    total_words = sum(r["words"] for r in rows)
    total = total_seconds(narrative, float(wps))
    print(f"# {narrative['title']} ({narrative['language']}, {wps} palavras/s)\n")
    print("| # | Cena | Batida | Narração (exata) | Visual | Texto na tela | Template | Palavras | s |")
    print("|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        s = r["scene"]
        cells = [str(r["index"] + 1), s["name"], s["beat"], "(sem fala)" if is_silent(s) else s["narration"], s["visual"],
                 s.get("onScreenText", "—"), s.get("template", "—"), str(r["words"]), f"{r['seconds']:.1f}"]
        print("| " + " | ".join(c.replace("|", "/").replace("\n", " ") for c in cells) + " |")
    if not spoken_scenes(narrative):
        print(f"\nTotal: {total:.1f} s, sem narração.")
    else:
        print(f"\nTotal: {total_words} palavras, ~{total_words / wps:.1f} s de fala (mais pausas entre frases e a cena final).")
        if round(total, 1) != round(total_words / wps, 1):
            print(f"Com as esperas e as cenas sem fala: ~{total:.1f} s.")
    if pauses := pause_lines(narrative):
        print("\nParágrafos escolhidos:")
        for line in pauses:
            print(f"- {line}")
    sources = narrative.get("sources") or []
    if sources:
        print("\nFontes:")
        for src in sources:
            where = src.get("url", "") if src.get("origin") is None else f"{SOURCE_NAMES[src['origin']]}: {src['note']}"
            print(f"- {src.get('title', '')} — {where} (acessada em {src.get('accessedAt', '?')})")
    if warnings:
        print("\nAvisos:")
        for w in warnings:
            print(f"- {w}")
    return 0


# ------------------------------------------------------------------- frames & words

def cmd_words(args: argparse.Namespace) -> int:
    for w in load_transcript(Path(args.transcript)):
        print(f"{w['index']:>4}  {w['text']:<22} {w['start']:7.2f}-{w['end']:<7.2f} s   "
              f"quadros {frame_floor(w['start']):>4}-{word_end_frame(w['start'], w['end']):<4}")
    return 0


def cmd_align(args: argparse.Namespace) -> int:
    narrative = load_narrative(Path(args.narrative))
    if not spoken_scenes(narrative):
        words, results = [], align_scenes(narrative, [])
    elif not args.transcript:
        raise ComposerError("a peça tem fala: informe o transcript.json (só a peça sem fala dispensa).")
    else:
        words = load_transcript(Path(args.transcript))
        results = align_scenes(narrative, words)
        audio = Path(args.audio) if args.audio else Path(args.transcript).with_name("narration.wav")
        if args.audio or audio.exists():
            add_pauses(results, words, speech_windows(loudness_windows(audio)))
        else:
            print(f"sem {audio.name} ao lado da transcrição: as pausas reais não foram medidas (use --audio).", file=sys.stderr)
    for r in results:
        if "durationFrames" in r:
            print(f"{r['name']}: sem fala, durationFrames {r['durationFrames']}")
            continue
        if r["wordStart"] is None:
            print(f"{r['name']}: SEM CORRESPONDÊNCIA ({r['note']})")
            continue
        w0, w1 = words[r["wordStart"]], words[r["wordEnd"]]
        print(f"{r['name']}: wordStart {r['wordStart']} wordEnd {r['wordEnd']} "
              f"({w0['start']:.2f}-{w1['end']:.2f} s, quadros {frame_floor(w0['start'])}-{word_end_frame(w1['start'], w1['end'])}) "
              f"casadas {r['matched']}/{r['expected']}" + (f"  AVISO: {r['note']}" if r["note"] else ""))
        print(f"    ouvido: {r['text']}")
        if "speechEndSeconds" in r:
            tail = f"; tailFrames até {r['tailFrames']} segura a cena na pausa" if r.get("tailFrames") else ""
            print(f"    a voz para em {r['speechEndSeconds']:.2f} s (quadro {r['speechEndFrame']}), pausa de {r['pauseSeconds']:.2f} s{tail}")
    duration_ms = None
    if args.transcript:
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
    one are still filled by position. A silent scene has nothing to say and does not enter."""
    scenes = spoken_scenes(narrative)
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
        for paragraph in paragraphs_of(scene):
            paragraphs.append({"id": uid(), "text": paragraph["text"], "kind": "factual" if scene_claims else "editorial",
                               "claimIds": scene_claims, "pauseAfterMilliseconds": paragraph["pauseAfterMilliseconds"]})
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
    sources = [{"id": source_ids[s["id"]], "title": s["title"],
                **({"url": s["url"]} if s.get("origin") is None else {"origin": s["origin"], "note": s["note"]}),
                "accessedAt": s["accessedAt"]} for s in narrative.get("sources", [])]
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
    print("\n".join(voice_lines(voice_catalog(Api(args.api or DEFAULT_API)), args.language)))
    return 0


def choose_voice(api: Api, narrative: dict[str, Any], owner_request: str | None) -> dict[str, Any]:
    """The profile fields of the voice the narrative chose. Without a choice the API's default would answer, and in
    pt-BR that default is the user's own clone: refuse and show the voices rather than lend that voice to a piece."""
    catalog = voice_catalog(api)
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
    if not spoken_scenes(narrative):
        raise ComposerError("nenhuma cena tem fala: não há o que narrar. Monte o documento com durationFrames (composer.py align) "
                            'e grave com save document.json --new-project "Nome".')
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
    progress = Progress()
    while True:
        time.sleep(args.poll)
        state = api.get_json(f"{prod}/{pid}/narration")
        rev = state.get("currentRevision") or {}
        if rev and (rev.get("transcript") or {}).get("status") == "completed":
            break
        if why := narration_failure(state):
            raise ComposerError(f"narração/transcrição não concluiu ({why}).")
        line = narration_line(api, state)
        if time.time() - progress.started > args.timeout:
            raise ComposerError(f"narração/transcrição não concluiu em {args.timeout:g} s ({line}); ela continua na API: narrate … --resume {pid}")
        progress.say(line)
    progress.end()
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
    # Said now, while making the stretch again costs one take, and not after the document is written over it.
    speech = check_speech(narrative, transcript_words(transcript))
    (out / "speech-check.json").write_text(json.dumps(speech, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n".join(speech_lines(speech)))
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


def open_project(args: argparse.Namespace, state: dict[str, Any]) -> Api:
    """The API for `state`, that leaves with a project: the one it has, or the one --new-project makes now."""
    if args.new_project and state.get("projectId"):
        raise ComposerError(f"{args.state} já tem o projeto {state['projectId']}; para outro projeto, use outro --state.")
    if not args.new_project and not state.get("projectId"):
        raise ComposerError('informe o projeto: um --state com projectId, ou --new-project "Nome" para criar um sem narração.')
    api = make_api(args, state)
    state.setdefault("api", args.api or DEFAULT_API)
    if args.new_project:
        project = api.post_json("/api/animation/projects", {"name": args.new_project})
        state.update(projectId=project["id"], revisionId=None)
        # Written before anything else can fail: a repeat goes on in this project instead of making a second one.
        write_state(Path(args.state), state)
        print(f"projeto de animação {project['id']} ({args.new_project})")
    return api


def cmd_save(args: argparse.Namespace) -> int:
    state_path = Path(args.state)
    state = read_state(state_path) if state_path.exists() else {}
    raw = Path(args.document).read_bytes()
    if args.project:
        state["projectId"] = args.project
    elif args.new_project and not state.get("projectId"):
        # An invalid document leaves no empty project behind.
        check = make_api(args, state).request("POST", "/api/animation/validate", data=raw).json()
        if not check["valid"]:
            print("\n".join(format_issue(issue) for issue in check["issues"]))
            print("documento inválido: nenhum projeto foi criado. Se ele usa assets, crie o projeto com "
                  'asset ARQUIVO --new-project "Nome" e depois rode save.', file=sys.stderr)
            return 1
    api = open_project(args, state)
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


# The ones AnimationAssetStore.cs takes; `.json` is a Lottie animation.
ASSET_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov", ".m4v", ".webm", ".mkv",
                    ".wav", ".mp3", ".m4a", ".flac", ".ogg", ".json"}


def cmd_asset(args: argparse.Namespace) -> int:
    """Imports a file as a project asset (logo, backdrop, B-roll). The API stores the bytes once per SHA-256
    and answers 200 with the existing asset on a repeat, so re-running is safe. The state keeps name -> assetId,
    so the document is written with ids the agent did not copy by hand."""
    state_path = Path(args.state)
    state = read_state(state_path) if state_path.exists() or not args.new_project else {}
    path = Path(args.file)
    if path.suffix.lower() not in ASSET_EXTENSIONS:
        raise ComposerError(f"extensão {path.suffix or '(nenhuma)'} não é asset do motor: {sorted(ASSET_EXTENSIONS)}")
    data = path.read_bytes()
    api = open_project(args, state)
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
    progress = Progress()
    while status["job"]["status"] in ("queued", "running"):
        if time.time() - progress.started > timeout:
            raise ComposerError(f"o trabalho {job} passou de {timeout} s; ele continua na API (cancele com POST /api/animation/renders/{job}/cancel).")
        status = api.get_json(f"/api/animation/renders/{job}/wait?timeoutSeconds=20")
        progress.say(job_line(status["job"]))
    progress.end()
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
        print(audio_line(status["output"]["audio"]))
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
    p.add_argument("transcript", nargs="?", help="transcript.json (a peça sem fala dispensa)")
    p.add_argument("--audio", help="WAV da narração, para medir as pausas (padrão: narration.wav ao lado da transcrição)")
    p.add_argument("--json")
    p.add_argument("--tail", type=int, default=12, help="quadros de pausa depois do áudio na última cena (padrão 12)")
    p.set_defaults(func=cmd_align)

    p = sub.add_parser("save", help="valida e grava uma revisão")
    common(p)
    p.add_argument("document")
    which = p.add_mutually_exclusive_group()
    which.add_argument("--project")
    which.add_argument("--new-project", metavar="NOME", help="cria o projeto de animação (peça sem narração) e grava nele")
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
    p.add_argument("--new-project", metavar="NOME", help="cria antes o projeto de animação (peça sem narração)")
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
