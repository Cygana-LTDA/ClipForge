"""Send one `clipforge.clip-montage` document: simulate, save, look at frames, export. See references/composed-clip.md."""

from __future__ import annotations

import argparse
import base64
import itertools
import json
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Callable

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

FPS = 30


class Conflict(SystemExit):
    """The API refused because the sequence is not at the version the document expects."""


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Monta um clipe vertical a partir de um documento de montagem. Sem --apply, só simula.")
    parser.add_argument("document", type=Path, help="JSON do clipe (clipforge.clip-montage).")
    parser.add_argument("--project-id", required=True, type=uuid.UUID)
    parser.add_argument("--apply", action="store_true", help="Grava a versão da sequência.")
    parser.add_argument("--replace-current", action="store_true",
                        help="Com --apply: grava por cima da versão atual, seja qual for a escrita no JSON. A anterior fica no histórico.")
    parser.add_argument("--frames", type=Path, metavar="PASTA", help="Salva quadros prontos: o começo, o meio e o fim de cada trecho.")
    parser.add_argument("--at", metavar="0,1.5,8", help="Com --frames: outros instantes do clipe, em segundos.")
    parser.add_argument("--export", type=Path, metavar="ARQUIVO.mp4", help="Renderiza e salva o MP4 (nunca sobrescreve).")
    parser.add_argument("--api", default="http://127.0.0.1:5187/api")
    args = parser.parse_args(argv)
    if args.replace_current and not args.apply:
        parser.error("--replace-current só vale para gravar: use com --apply. A simulação já aceita a versão antiga.")
    if args.export and not args.apply:
        parser.error("--export lê a versão gravada: use com --apply.")
    if args.export and args.export.exists():
        parser.error(f"{args.export} já existe. Escolha outro nome.")
    return args


def frame_path(folder: Path, name: str, frame: int) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{name}-{frame:05d}.png"


def call(url: str, payload: Any | None = None, raw: bool = False, timeout: int = 120) -> Any:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"} if body else {})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            content = response.read()
    except urllib.error.HTTPError as error:
        try:
            details = json.loads(error.read())
        except json.JSONDecodeError:
            details = {}
        problems = details.get("problems") or [{"field": f"HTTP {error.code}", "message": details.get("error") or details.get("detail") or "erro sem detalhe"}]
        raise (Conflict if error.code == 409 else SystemExit)("\n".join(f"{item['field']}: {item['message']}" for item in problems)) from error
    except urllib.error.URLError as error:
        raise SystemExit(f"A API do ClipForge não respondeu em {url}: {error.reason}") from error
    return content if raw else json.loads(content)


def with_request_id(document: dict[str, Any], project: uuid.UUID, turn: int = 0) -> dict[str, Any]:
    """The same document gets the same id, so running the command again never writes a second version.

    `turn` is how many times this very document was already saved over this very version."""
    if document.get("requestId") and not turn:
        return document
    content = json.dumps(document, ensure_ascii=False, sort_keys=True)
    return {**document, "requestId": str(uuid.uuid5(project, content + (f"#{turn}" if turn else "")))}


def still_frames(segments: list[dict[str, Any]], at: str | None) -> list[int]:
    if at:
        return sorted({int(round(float(second) * FPS)) for second in at.split(",")})
    return sorted({frame for piece in segments
                   for frame in (piece["startFrame"], (piece["startFrame"] + piece["endFrame"]) // 2, piece["endFrame"] - 1)})


def review(api: str, revision: str, **body: Any) -> tuple[str, Any]:
    """Runs one review in the machine queue and returns its job address and its result."""
    jobs = f"{api}/revisions/{revision}/reviews"
    job = call(jobs, {"schema": "clipforge.sequence-review", "version": 1, "requestId": str(uuid.uuid4()), **body})
    while job["status"] in ("queued", "running"):
        job = call(f"{jobs}/{job['id']}/wait?timeoutSeconds=20")
    if job["status"] != "completed":
        raise SystemExit(f"{body['mode']}: {job['status']}. {job.get('error') or job.get('errorMessage') or ''}")
    return f"{jobs}/{job['id']}", job["id"]


def save_frames(api: str, document: dict[str, Any], frames: list[int], folder: Path, name: str) -> None:
    # How many one request takes is the API's to say.
    most = call(f"{api}/capabilities")["montage"]["maxStills"] if frames else 1
    for start in range(0, len(frames), most):
        batch = ",".join(str(frame) for frame in frames[start:start + most])
        for item in call(f"{api}/montage/preview/frames?frames={batch}", document, timeout=600)["frames"]:
            path = frame_path(folder, name, item["frame"])
            path.write_bytes(base64.b64decode(item["png"]))
            print(f"quadro {item['frame']}: {path.resolve()}")


def number(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def loudness_advice(report: dict[str, Any]) -> str:
    """What really moves the loudness, which is not the same thing in each case. Measured on speech with effects: past the
    limiter, each dB more in the target gives about 0.7 dB, and less and less; without it, a target above the peak ceiling changes nothing."""
    after, profile, limit = report["measuredAfter"]["integratedLufs"], report["profile"], report.get("limit") or {}
    reached = f"baixar volume.loudness.targetLufs para perto de {number(after)}"
    if after > profile["targetLufs"]:
        return "O som saiu mais alto que o pedido. Tente: baixar volume.loudness.targetLufs pela diferença"
    if limit.get("reason") == "gain-range":
        return ("O ajuste já usou todo o ganho que pode (24 dB), e subir o alvo não muda nada. Tente: subir volume.gainDb no documento, "
                f"porque a gravação é muito baixa; ou {reached}")
    if limit.get("reason") == "true-peak":
        return (f"O teto de pico não deixa subir os {number(limit['shortfallLu'])} dB que faltam, e subir o alvo não muda nada. Tente: "
                f"\"limiter\": true em volume.loudness, que segura só os sons mais altos (ouça depois); ou {reached}")
    if report.get("limiterApplied") and (report.get("afterCheck") or {}).get("withinPeak") is False:
        return f"O limitador já segura os picos, e o pico passou do teto: subir o alvo só piora o pico. Tente: {reached}"
    if report.get("limiterApplied"):
        return ("O limitador segurou os picos, e isso tira volume. Tente: subir volume.loudness.targetLufs 1 ou 2 dB, que devolve só uma parte "
                f"e achata o som (ouça depois); ou {reached}")
    return "Tente: mudar volume.loudness.targetLufs pela diferença"


def volume_warnings(report: dict[str, Any]) -> list[str]:
    """What the finished sound did not meet. The file is saved anyway: the person decides whether it is good enough."""
    check, profile, after = (report.get(key) or {} for key in ("afterCheck", "profile", "measuredAfter"))
    found = []
    if check.get("withinLoudness") is False:
        found.append(f"o volume ficou em {number(after['integratedLufs'])} LUFS, e o pedido era {number(profile['targetLufs'])} "
                     f"com {number(profile['toleranceLufs'])} de folga. {loudness_advice(report)}; ou aceite como está.")
    if check.get("withinPeak") is False:
        found.append(f"o pico ficou em {number(after['truePeakDbtp'])} dBTP, acima do teto de {number(profile['maxTruePeakDbtp'])}. "
                     "Tente: baixar volume.loudness.maxTruePeakDbtp em 1 ou 2 dB (a codificação do MP4 soma pico) e gravar de novo; "
                     "ou aceite como está.")
    if None in (check.get("withinLoudness", True), check.get("withinPeak", True)):
        found.append("o volume do MP4 não pôde ser medido por inteiro. Ouça o arquivo antes de usar.")
    return found


def export(api: str, revision: str, target: Path, loudness: bool) -> None:
    address, job = review(api, revision, mode="export")
    if loudness:
        # The goal stored by the document is applied to the finished MP4: the picture is copied, only the sound is encoded again.
        level, _ = review(api, revision, mode="audio-level", audioLevel={"exportJobId": job, "adjustment": "normalize"},
                          startFrame=0, endFrame=FPS)
        report = call(f"{level}/artifact")
        shown = ("profile", "before", "measuredAfter", "limit", "limiterApplied", "afterCheck")
        print("volume:", json.dumps({key: report.get(key) for key in shown}, ensure_ascii=False))
        for warning in volume_warnings(report):
            print(f"aviso volume: {warning}")
        content = call(f"{level}/audio-level/mp4?download=true", raw=True, timeout=900)
    else:
        content = call(f"{address}/artifact", raw=True, timeout=900)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as file:
        file.write(content)
    print(f"clipe: {target.resolve()}")


def replace_current(api: str, document: dict[str, Any], project: uuid.UUID) -> tuple[dict[str, Any], dict[str, Any]]:
    """Saves the document over the current version, unless that version already is this document. Returns what was sent and the answer."""
    state = call(api)
    current = state["currentRevisionId"]
    known = {item["id"]: item["parentRevisionId"] for item in state["history"]}
    if current:
        # Sent as it was when it wrote the current version: the API gives back a version, or refuses without writing, because the one it expects is not the current.
        try:
            before, saved = first_turn(api, {**document, "expectedCurrentRevisionId": known[current]}, project, lambda found: found != current)
            print("--replace-current: a versão atual já é deste documento. Nada novo foi gravado.")
            return before, saved
        except Conflict:
            pass
    sent, saved = first_turn(api, {**document, "expectedCurrentRevisionId": current}, project, lambda found: found in known)
    # Printed because with it written in the JSON, running again without the option is the same request and writes nothing new.
    print(f"--replace-current: gravado por cima da versão {json.dumps(current)}, que fica no histórico.")
    return sent, saved


def first_turn(api: str, document: dict[str, Any], project: uuid.UUID, old: Callable[[str], bool]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Someone may have gone back to an earlier version, over which this document was already saved: the API then answers with that
    other version and writes nothing. Each answer like that moves on to the next id, so the command still repeats without duplicating."""
    for turn in itertools.count():
        sent = with_request_id(document, project, turn)
        saved = call(f"{api}/montage/apply", sent)
        if not old(saved["revision"]["id"]):
            return sent, saved
    raise AssertionError("unreachable")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    document = json.loads(args.document.read_text(encoding="utf-8-sig"))
    api = f"{args.api.rstrip('/')}/projects/{args.project_id}/sequence"
    result = None
    if args.replace_current:
        document, result = replace_current(api, document, args.project_id)
    elif "expectedCurrentRevisionId" not in document:
        current = call(api)["currentRevisionId"]
        raise SystemExit(f"expectedCurrentRevisionId: escreva {json.dumps(current)}, a versão atual do projeto. O clipe novo toma o lugar dela, e ela fica no histórico.")
    document = with_request_id(document, args.project_id)     # what --replace-current sent already has its own
    result = result or call(f"{api}/montage/{'apply' if args.apply else 'preview'}", document)
    for piece in result["segments"]:
        print(f"trecho {piece['index']}: {piece['startSeconds']} a {piece['endSeconds']} s do original, quadros {piece['startFrame']} a {piece['endFrame']} do clipe, {piece['words']} palavras")
    for note in result.get("notes") or []:
        print(f"aviso {note['field']}: {note['message']}")
    where = {segment: f"trecho {piece['index']}" for piece in result["segments"] for segment in piece.get("segmentIds") or []}
    for warning in result.get("warnings") or []:
        print(f"aviso {where.get(warning.get('segmentId'), 'texto')}: {warning['message']}")
    if not args.apply:
        if args.frames:
            save_frames(api, document, still_frames(result["segments"], args.at), args.frames, "simulado")
        if result.get("stale"):
            print(f"aviso versão: {result['stale']['message']} Para gravar por cima da atual, use --apply --replace-current.")
        print("Simulação: nada foi gravado. Repita com --apply.")
        return 0
    revision = result["revision"]["id"]
    print(f"versão {result['revision']['number']}: {revision}")
    if args.frames:
        # The API recognises the document it just saved and draws that version.
        save_frames(api, document, still_frames(result["segments"], args.at), args.frames, f"v{result['revision']['number']}")
    if args.export:
        export(api, revision, args.export, bool((document.get("volume") or {}).get("loudness")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
