"""Send one `clipforge.clip-montage` document: simulate, save, look at frames, export. See references/composed-clip.md."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

FPS = 30


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Monta um clipe vertical a partir de um documento de montagem. Sem --apply, só simula.")
    parser.add_argument("document", type=Path, help="JSON do clipe (clipforge.clip-montage).")
    parser.add_argument("--project-id", required=True, type=uuid.UUID)
    parser.add_argument("--apply", action="store_true", help="Grava a versão da sequência.")
    parser.add_argument("--frames", type=Path, metavar="PASTA", help="Salva quadros prontos: o começo, o meio e o fim de cada trecho.")
    parser.add_argument("--at", metavar="0,1.5,8", help="Com --frames: outros instantes do clipe, em segundos.")
    parser.add_argument("--export", type=Path, metavar="ARQUIVO.mp4", help="Renderiza e salva o MP4 (nunca sobrescreve).")
    parser.add_argument("--api", default="http://127.0.0.1:5187/api")
    args = parser.parse_args(argv)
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
        raise SystemExit("\n".join(f"{item['field']}: {item['message']}" for item in problems)) from error
    except urllib.error.URLError as error:
        raise SystemExit(f"A API do ClipForge não respondeu em {url}: {error.reason}") from error
    return content if raw else json.loads(content)


def with_request_id(document: dict[str, Any], project: uuid.UUID) -> dict[str, Any]:
    """The same document gets the same id, so running the command again never writes a second version."""
    if document.get("requestId"):
        return document
    content = json.dumps(document, ensure_ascii=False, sort_keys=True)
    return {**document, "requestId": str(uuid.uuid5(project, content))}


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


def export(api: str, revision: str, target: Path, loudness: bool) -> None:
    address, job = review(api, revision, mode="export")
    if loudness:
        # The goal stored by the document is applied to the finished MP4: the picture is copied, only the sound is encoded again.
        level, _ = review(api, revision, mode="audio-level", audioLevel={"exportJobId": job, "adjustment": "normalize"},
                          startFrame=0, endFrame=FPS)
        report = call(f"{level}/artifact")
        print("volume:", json.dumps({key: report.get(key) for key in ("profile", "before", "measuredAfter", "limit")}, ensure_ascii=False))
        content = call(f"{level}/audio-level/mp4?download=true", raw=True, timeout=900)
    else:
        content = call(f"{address}/artifact", raw=True, timeout=900)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as file:
        file.write(content)
    print(f"clipe: {target.resolve()}")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    document = json.loads(args.document.read_text(encoding="utf-8-sig"))
    api = f"{args.api.rstrip('/')}/projects/{args.project_id}/sequence"
    if "expectedCurrentRevisionId" not in document:
        current = call(api)["currentRevisionId"]
        raise SystemExit(f"expectedCurrentRevisionId: escreva {json.dumps(current)}, a versão atual do projeto. O clipe novo toma o lugar dela, e ela fica no histórico.")
    document = with_request_id(document, args.project_id)
    result = call(f"{api}/montage/{'apply' if args.apply else 'preview'}", document)
    for piece in result["segments"]:
        print(f"trecho {piece['index']}: {piece['startSeconds']} a {piece['endSeconds']} s do original, quadros {piece['startFrame']} a {piece['endFrame']} do clipe, {piece['words']} palavras")
    for note in result.get("notes") or []:
        print(f"aviso {note['field']}: {note['message']}")
    where = {segment: f"trecho {piece['index']}" for piece in result["segments"] for segment in piece.get("segmentIds") or []}
    for warning in result.get("warnings") or []:
        print(f"aviso {where.get(warning.get('segmentId'), 'texto')}: {warning['message']}")
    if not args.apply:
        for frame in still_frames(result["segments"], args.at) if args.frames else ():
            path = frame_path(args.frames, "simulado", frame)
            path.write_bytes(call(f"{api}/montage/preview/frame?frame={frame}", document, raw=True))
            print(f"quadro {frame}: {path.resolve()}")
        print("Simulação: nada foi gravado. Repita com --apply.")
        return 0
    revision = result["revision"]["id"]
    print(f"versão {result['revision']['number']}: {revision}")
    if args.frames:
        for frame in still_frames(result["segments"], args.at):
            address, _ = review(api, revision, mode="frame", startFrame=frame)
            path = frame_path(args.frames, f"v{result['revision']['number']}", frame)
            path.write_bytes(call(f"{address}/artifact", raw=True))
            print(f"quadro {frame}: {path.resolve()}")
    if args.export:
        export(api, revision, args.export, bool((document.get("volume") or {}).get("loudness")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
