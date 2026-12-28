"""The narration of a piece on disk, its takes and the voice tests: what `narrate`, `retake` and `voice-test` share.

A take is one audio of a paragraph. The API keeps all of them, so making a stretch again or going back to an older one
publishes another narration revision where every other stretch has the same bytes. The animation project does not change.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

from narrative_file import ComposerError, load_narrative
from narration_wait import ACTIVE, Progress, job_line, narration_failure, narration_line
from word_timing import check_speech, speech_lines, transcript_words, unchecked_speech

PROD = "/api/production-projects"
TESTS = "/api/narration-tests"


def wait_revision(api: Any, args: argparse.Namespace, pid: str, before: str | None = None, job: str | None = None) -> dict[str, Any]:
    """The current narration revision once it is transcribed. With `before`, the one that comes after it, made by `job`."""
    progress = Progress()
    again = f"narrate … --resume {pid}" if before is None else "a tomada nova fica na lista do retake"
    while True:
        time.sleep(args.poll)
        state = api.get_json(f"{PROD}/{pid}/narration")
        rev = state.get("currentRevision") or {}
        if before is not None and rev.get("id") == before:
            # The revision on screen is still the old one: only its job says how the new one goes.
            state = {**state, "currentRevision": None, "jobs": [item for item in state.get("jobs") or [] if item["id"] == job]}
            rev = {}
        if rev and (rev.get("transcript") or {}).get("status") == "completed":
            progress.end()
            return rev
        if why := narration_failure(state):
            raise ComposerError(f"narração/transcrição não concluiu ({why}).")
        line = narration_line(api, state)
        if time.time() - progress.started > args.timeout:
            raise ComposerError(f"narração/transcrição não concluiu em {args.timeout:g} s ({line}); ela continua na API: {again}")
        progress.say(line)


def _write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_narration(api: Any, narrative: dict[str, Any], out: Path, ids: dict[str, Any], rev: dict[str, Any], project: str) -> dict[str, Any]:
    """Downloads the audio and the transcript of `rev` and writes everything the document needs from them. Returns the
    narration block of the document without the caption fixes."""
    route = f"{PROD}/{ids['productionProjectId']}/narration/revisions/{rev['id']}"
    transcript = api.get_json(f"{route}/transcript")
    _write_json(out / "transcript.json", transcript)
    (out / "narration.wav").write_bytes(api.request("GET", f"{route}/audio").body)
    ids = {**ids, "narrationRevisionId": rev["id"], "transcriptRevisionId": rev["transcript"]["transcriptRevisionId"]}
    (out / "ids.json").write_text(json.dumps(ids, indent=2) + "\n", encoding="utf-8")
    # The narration block comes from the package export: `basis.narration` carries the transcript content hash, so
    # nothing is read from the data root on disk.
    # `brand` is required as soon as the manifest has more than one kit (pixel and lotus since F6) and the project
    # has no document yet; it comes from the approved narrative.
    body: dict[str, Any] = {"language": narrative["language"], "narrationRevisionId": rev["id"],
                            "transcriptRevisionId": ids["transcriptRevisionId"]}
    if narrative.get("brand"):
        body["brand"] = narrative["brand"]
    basis = api.request("POST", f"/api/animation/projects/{project}/package", body=body).json()["basis"]["narration"]
    # `basis.narration` may carry extra identity fields; the document block has exactly these three, and the fixes.
    block = {k: basis[k] for k in ("narrationRevisionId", "transcriptRevisionId", "transcriptContentHash")}
    spelling = api.get_json(f"{route}/spelling")
    fixes = spelling["captionFixes"]
    _write_json(out / "audio-narration.json", {**block, **({"captionFixes": fixes} if fixes else {})})
    words = transcript["words"]
    print(f"narração {rev['id']} ({transcript.get('durationMilliseconds')} ms, {len(words)} palavras, modelo {transcript.get('model')})")
    print("\n".join(refused_lines(transcript) + spelling_lines(spelling)))
    # Said now, while making the stretch again costs one take, and not after the document is written over it. What is
    # checked is what a pass without the script as a hint heard: with it, Whisper writes the script over a voice mistake.
    check = transcript.get("speechCheck") or {"status": "unchecked", "reason": "a API não diz o que foi ouvido sem pista"}
    if check["status"] == "checked":
        speech = check_speech(narrative, transcript_words(check))
        print(f"fala ouvida sem pista pelo modelo {check['model']}")
    else:
        speech = unchecked_speech(narrative)
        print(f"sem conferência da fala: {check.get('reason')}")
    _write_json(out / "speech-check.json", speech)
    print("\n".join(speech_lines(speech, len(spelling["left"]))))
    return block


def refused_lines(transcript: dict[str, Any]) -> list[str]:
    return [f"transcrição refeita: a saída do modelo {item['model']} foi recusada ({item['reason']})" for item in transcript.get("refused") or []]


def spelling_lines(spelling: dict[str, Any]) -> list[str]:
    before, after, total = spelling["differentBefore"], spelling["differentAfter"], spelling["scriptWords"]
    # Of the caption alone: what is written like the script may have been said in another way.
    lines = [f"legenda: das {total} palavras, {before} saíram escritas diferente do roteiro e {after} continuam depois da correção (captionFixes em audio-narration.json)"
             if before else f"legenda: as {total} palavras estão escritas como no roteiro"]
    return lines + [f"  ouça, sem correção proposta: roteiro «{item['script'] or '(nada)'}» · ouvido «{item['heard'] or '(nada)'}»" for item in spelling["left"]]


# ------------------------------------------------------------------------- takes

def _number(text: str, what: str) -> int:
    if not re.fullmatch(r"[0-9]+", text):
        raise ComposerError(f"{what}: esperado um número, veio «{text}»")
    return int(text)


def _paragraph(paragraphs: list[dict[str, Any]], number: str) -> dict[str, Any]:
    wanted = _number(number, "trecho")
    found = next((item for item in paragraphs if item["number"] == wanted), None)
    if found is None:
        raise ComposerError(f"não há trecho {wanted}; a narração tem {len(paragraphs)}")
    return found


def choices(paragraphs: list[dict[str, Any]], again: list[str], use: list[str]) -> dict[str, Any]:
    """The part of the job request the options ask for: `--again N[:SEED]` and `--use N:TAKE`."""
    body: dict[str, Any] = {"regenerateParagraphIds": [], "seeds": [], "takes": []}
    for item in again:
        number, _, seed = item.partition(":")
        paragraph = _paragraph(paragraphs, number)["paragraphId"]
        if seed:
            body["seeds"].append({"paragraphId": paragraph, "seed": _number(seed, "seed")})
        else:
            body["regenerateParagraphIds"].append(paragraph)
    for item in use:
        number, _, take = item.partition(":")
        paragraph = _paragraph(paragraphs, number)
        at = _number(take, "tomada")
        if not 1 <= at <= len(paragraph["takes"]):
            raise ComposerError(f"o trecho {paragraph['number']} tem {len(paragraph['takes'])} tomada(s), e não a {at}")
        body["takes"].append({"paragraphId": paragraph["paragraphId"], "segmentId": paragraph["takes"][at - 1]["segmentId"]})
    return {name: value for name, value in body.items() if value}


def take_lines(paragraphs: list[dict[str, Any]], speech: list[dict[str, Any]]) -> list[str]:
    lines = []
    for i, paragraph in enumerate(paragraphs):
        # The check has one row per paragraph of the script, in its order.
        row = speech[i] if len(speech) == len(paragraphs) else {"ok": True}
        lines.append(f"{paragraph['number']}. «{paragraph['text']}»"
                     + ("  fala não conferida" if row["ok"] is None else "" if row["ok"] else f"  ATENÇÃO, ouvido «{row['heard']}»"))
        for k, take in enumerate(paragraph["takes"], start=1):
            seed = "sem seed" if take.get("seed") is None else f"seed {take['seed']}"
            review = {"approved": ", aprovada", "rejected": ", rejeitada"}.get((take.get("review") or {}).get("decision"), "")
            lines.append(f"   {'*' if take['current'] else ' '} tomada {k}: {seed}, {take['durationMilliseconds'] / 1000:.1f} s, revisão {take['revisionNumber']}{review}")
    return lines


def save_takes(api: Any, pid: str, paragraphs: list[dict[str, Any]], folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for paragraph in paragraphs:
        for k, take in enumerate(paragraph["takes"], start=1):
            route = f"{PROD}/{pid}/narration/revisions/{take['revisionId']}/segments/{take['segmentId']}/audio"
            (folder / f"trecho-{paragraph['number']:02d}-tomada-{k}.wav").write_bytes(api.request("GET", route).body)
    print(f"tomadas em {folder}")


def retake(api: Any, args: argparse.Namespace, state: dict[str, Any], new_key: Any) -> dict[str, Any] | None:
    """Lists the takes or, with --again and --use, publishes a revision with them. Returns the new narration block."""
    out = Path(args.out)
    if not (out / "ids.json").exists():
        raise ComposerError(f"{out / 'ids.json'} não existe: rode narrate antes, com o mesmo --out")
    narrative = load_narrative(Path(args.narrative))
    ids = json.loads((out / "ids.json").read_text(encoding="utf-8-sig"))
    pid = ids["productionProjectId"]
    current = api.get_json(f"{PROD}/{pid}/narration").get("currentRevision")
    if not current:
        raise ComposerError("esta produção ainda não tem narração pronta")
    takes_route = f"{PROD}/{pid}/narration/revisions/{current['id']}/takes"
    paragraphs = api.get_json(takes_route)
    if args.save_takes:
        save_takes(api, pid, paragraphs, Path(args.save_takes))
    if not args.again and not args.use:
        # The check on disk is of the narration on disk: another agent, or the screen, may have published one after it.
        check = out / "speech-check.json"
        same = ids.get("narrationRevisionId") == current["id"] and check.exists()
        print("\n".join(take_lines(paragraphs, json.loads(check.read_text(encoding="utf-8-sig")) if same else [])))
        return None
    if not state.get("projectId"):
        raise ComposerError("o estado não tem projeto de animação: rode narrate antes, com o mesmo --out")
    body = {"scriptRevisionId": current["scriptRevisionId"], "profileId": current["profileId"], "expectedRevisionId": current["id"],
            **choices(paragraphs, args.again or [], args.use or [])}
    job = api.request("POST", f"{PROD}/{pid}/narration/jobs", body=body, headers={"Idempotency-Key": new_key()}).json()
    rev = wait_revision(api, args, pid, before=current["id"], job=job["id"])
    before = {item["paragraphId"]: next(take["audioSha256"] for take in item["takes"] if take["current"]) for item in paragraphs}
    after = {item["paragraphId"]: next(take["audioSha256"] for take in item["takes"] if take["current"])
             for item in api.get_json(f"{PROD}/{pid}/narration/revisions/{rev['id']}/takes")}
    same = sum(before.get(paragraph) == audio for paragraph, audio in after.items())
    print(f"{len(after) - same} trecho(s) com outro som; {same} com o mesmo, byte a byte")
    return write_narration(api, narrative, out, ids, rev, state["projectId"])


# ------------------------------------------------------------------- voice tests

def voice_test(api: Any, args: argparse.Namespace, voice: dict[str, Any], language: str, new_key: Any) -> int:
    """One test per seed of the same texts: what Whisper heard in each, and the audios to listen to."""
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    seeds = args.seed or [None]
    tests = []
    for seed in seeds:
        body = {**voice, "language": language, "texts": args.text, "transcribe": True, **({} if seed is None else {"seed": seed})}
        tests.append((seed, api.request("POST", TESTS, body=body, headers={"Idempotency-Key": new_key()}).json()))
    narrative = {"language": args.language, "scenes": [{"name": "teste", "paragraphs": args.text}]}
    failed = 0
    for seed, test in tests:
        name = "sem seed" if seed is None else f"seed {seed}"
        done = _wait_test(api, args, test["id"], name)
        audio = done.get("audio")
        if not audio:
            failed += 1
            print(f"{name}: a voz não saiu ({done['job'].get('errorMessage') or done['job']['status']})")
            continue
        path = out / f"teste-{'padrao' if seed is None else f'seed-{seed}'}.wav"
        path.write_bytes(api.request("GET", f"{TESTS}/{test['id']}/audio").body)
        if done["transcript"]["status"] != "completed":
            failed += 1
            print(f"{name}: {path} (sem transcrição: {done['transcript'].get('errorMessage') or done['transcript']['status']})")
            continue
        words = transcript_words(api.get_json(f"{TESTS}/{test['id']}/transcript"))
        rows = check_speech(narrative, words)
        print(f"{name}: {sum(row['ok'] for row in rows)} de {len(rows)} falas como no texto · {path}")
        wrong = [row["text"] for row in rows if not row["ok"]]
        # The whole of it: of a line where no word matched, nobody can tell which words were its own.
        print(f"  diferente: {' · '.join(f'«{text}»' for text in wrong)}; ouvido: «{' '.join(word['text'] for word in words)}»" if wrong
              else "  tudo certo pelo Whisper; ouça antes de escolher")
    print("para narrar com uma delas: \"seed\" no parágrafo do narrative.json, ou retake --again N:SEED")
    return 1 if failed else 0


def _wait_test(api: Any, args: argparse.Namespace, test_id: str, name: str) -> dict[str, Any]:
    progress = Progress()
    while True:
        time.sleep(args.poll)
        test = api.get_json(f"{TESTS}/{test_id}")
        transcript = test["transcript"]
        busy = test["job"]["status"] in ACTIVE or transcript["status"] in ACTIVE
        if not busy:
            progress.end()
            return test
        job = test["job"]["id"] if test["job"]["status"] in ACTIVE else transcript.get("jobId")
        line = f"{name}: " + (job_line(api.get_json(f"/api/jobs/{job}")) if job else "transcrição")
        if time.time() - progress.started > args.timeout:
            raise ComposerError(f"o teste {test_id} não concluiu em {args.timeout:g} s ({line}); ele continua na API")
        progress.say(line)


def add_commands(sub: Any, commands: dict[str, Any], default_api: str) -> None:
    def waiting(p: argparse.ArgumentParser) -> None:
        p.add_argument("--poll", type=float, default=5)
        p.add_argument("--timeout", type=float, default=1800)

    p = sub.add_parser("retake", help="lista as tomadas de cada trecho, gera um trecho de novo ou volta a uma tomada",
                       description="Sem --again nem --use, só lista. Os outros trechos ficam com o mesmo som, e o projeto de animação é o mesmo.")
    p.add_argument("narrative")
    p.add_argument("--out", required=True, help="a pasta do narrate")
    p.add_argument("--api", help=f"raiz da API (padrão do estado ou {default_api})")
    p.add_argument("--again", action="append", metavar="N[:SEED]", help="gera o trecho N de novo, com a seed dita ou a da revisão nova")
    p.add_argument("--use", action="append", metavar="N:TOMADA", help="usa no trecho N uma tomada da lista")
    p.add_argument("--save-takes", metavar="PASTA", help="baixa o som de todas as tomadas, para ouvir")
    waiting(p)
    p.set_defaults(func=commands["retake"])

    p = sub.add_parser("voice-test", help="diz as mesmas falas com várias seeds e mostra o que saiu certo, sem criar produção")
    p.add_argument("text", nargs="+", help="uma fala por argumento")
    p.add_argument("--voice", required=True, metavar="modelId/voz", help="da lista de composer.py voices")
    p.add_argument("--language", choices=("pt-BR", "en"), default="pt-BR")
    p.add_argument("--seed", type=int, action="append", help="repita para comparar várias")
    p.add_argument("--style", help="estilo da voz, se ela aceitar")
    p.add_argument("--owner-voice", metavar="FRASE", help="o pedido literal do usuário para usar a voz clonada dele")
    p.add_argument("--out", required=True)
    p.add_argument("--api", default=default_api)
    waiting(p)
    p.set_defaults(func=commands["voice-test"])


def warn_moved_words() -> None:
    print("os índices das palavras podem ter mudado: rode align, refaça os do documento, troque o bloco audio.narration "
          "e grave com save no mesmo projeto", file=sys.stderr)
