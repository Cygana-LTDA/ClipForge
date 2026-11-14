"""Validate and optionally import a ClipForge candidate-import v2 file."""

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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Valida e importa candidatos no ClipForge local.")
    parser.add_argument("candidate_file", type=Path)
    parser.add_argument("--api", default="http://127.0.0.1:5187/api")
    parser.add_argument("--apply", action="store_true", help="Executa o POST após a validação.")
    return parser.parse_args()


def fail(message: str, details: Any | None = None) -> int:
    body: dict[str, Any] = {"ok": False, "error": message}
    if details is not None:
        body["details"] = details
    print(json.dumps(body, ensure_ascii=False, indent=2), file=sys.stderr)
    return 1


def load_candidate(path: Path) -> tuple[dict[str, Any], bytes, str, int]:
    if not path.is_file():
        raise ValueError(f"Arquivo não encontrado: {path}")
    raw = path.read_bytes()
    try:
        document = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"JSON inválido: {exc}") from exc
    if not isinstance(document, dict):
        raise ValueError("A raiz do JSON deve ser um objeto.")
    if document.get("contract") != "clipforge.candidate-import" or document.get("schemaVersion") != 2:
        raise ValueError("Use clipforge.candidate-import com schemaVersion 2.")
    project_id = document.get("projectId")
    try:
        project_id = str(uuid.UUID(str(project_id)))
    except (ValueError, AttributeError, TypeError) as exc:
        raise ValueError("projectId ausente ou inválido.") from exc
    producer = document.get("producer")
    if not isinstance(producer, dict) or not all(producer.get(key) for key in ("skillName", "skillVersion", "rubricVersion")):
        raise ValueError("producer completo é obrigatório.")
    candidate_document = document.get("candidateDocument")
    if not isinstance(candidate_document, dict) or candidate_document.get("schemaVersion") != 2:
        raise ValueError("candidateDocument.schemaVersion deve ser 2.")
    candidates = candidate_document.get("candidates")
    if not isinstance(candidates, list):
        raise ValueError("candidateDocument.candidates deve ser uma lista.")
    return document, raw, project_id, len(candidates)


def request_json(url: str, method: str = "GET", body: bytes | None = None) -> tuple[int, Any]:
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = response.read().decode("utf-8")
            return response.status, json.loads(payload) if payload else None
    except urllib.error.HTTPError as exc:
        payload = exc.read().decode("utf-8", errors="replace")
        try:
            details = json.loads(payload)
        except json.JSONDecodeError:
            details = payload
        raise RuntimeError(json.dumps({"status": exc.code, "response": details}, ensure_ascii=False)) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"API do ClipForge indisponível em {url}: {exc.reason}") from exc


def main() -> int:
    args = parse_args()
    try:
        _, raw, project_id, requested_count = load_candidate(args.candidate_file.resolve())
        api = args.api.rstrip("/")
        _, health = request_json(f"{api}/health")
        if not isinstance(health, dict) or health.get("status") != "ok":
            return fail("A API respondeu, mas não está saudável.", health)
        _, project = request_json(f"{api}/projects/{project_id}")
        if not isinstance(project, dict) or str(project.get("id", "")).lower() != project_id:
            return fail("A API não retornou o projeto esperado.", project)
        summary: dict[str, Any] = {
            "ok": True,
            "mode": "apply" if args.apply else "dry-run",
            "candidateFile": str(args.candidate_file.resolve()),
            "projectId": project_id,
            "projectName": project.get("name"),
            "requestedCandidateCount": requested_count,
            "endpoint": f"{api}/projects/{project_id}/candidate-imports",
        }
        if not args.apply:
            summary["message"] = "Validação concluída; nenhuma alteração foi realizada."
            print(json.dumps(summary, ensure_ascii=False, indent=2))
            return 0
        status, result = request_json(summary["endpoint"], "POST", raw)
        summary["httpStatus"] = status
        summary["alreadyImported"] = bool(result.get("alreadyImported")) if isinstance(result, dict) else None
        summary["acceptedCandidateCount"] = result.get("analysis", {}).get("candidateCount") if isinstance(result, dict) else None
        summary["analysisId"] = result.get("analysis", {}).get("id") if isinstance(result, dict) else None
        summary["errors"] = result.get("errors", []) if isinstance(result, dict) else []
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, RuntimeError) as exc:
        try:
            details = json.loads(str(exc))
        except json.JSONDecodeError:
            details = None
        return fail(str(exc) if details is None else "A operação foi rejeitada.", details)


if __name__ == "__main__":
    raise SystemExit(main())
