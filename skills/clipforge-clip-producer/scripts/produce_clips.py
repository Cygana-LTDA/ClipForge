"""Promote ClipForge candidates into clips and optionally render them."""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


def valid_uuid(value: str) -> str:
    try:
        return str(uuid.UUID(value))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"UUID inválido: {value}") from exc


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Promove candidatos do ClipForge para cortes.")
    parser.add_argument("--project-id", required=True, type=valid_uuid)
    parser.add_argument("--analysis-id", type=valid_uuid)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--all-eligible", action="store_true")
    selection.add_argument("--candidate-id", action="append", type=valid_uuid)
    parser.add_argument("--subtitles", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--apply", action="store_true", help="Aprova e promove os candidatos elegíveis.")
    parser.add_argument("--render", action="store_true", help="Enfileira a renderização dos cortes promovidos.")
    parser.add_argument("--wait", action="store_true", help="Aguarda os jobs de renderização terminarem.")
    parser.add_argument("--api", default="http://127.0.0.1:5187/api")
    args = parser.parse_args()
    if args.render and not args.apply:
        parser.error("--render exige --apply")
    if args.wait and not args.render:
        parser.error("--wait exige --render")
    return args


def request_json(url: str, method: str = "GET", payload: Any | None = None, timeout: int = 30) -> tuple[int, Any]:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            content = response.read().decode("utf-8")
            return response.status, json.loads(content) if content else None
    except urllib.error.HTTPError as exc:
        content = exc.read().decode("utf-8", errors="replace")
        try:
            details = json.loads(content)
        except json.JSONDecodeError:
            details = content
        raise RuntimeError(json.dumps({"status": exc.code, "response": details}, ensure_ascii=False)) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"API do ClipForge indisponível em {url}: {exc.reason}") from exc


def choose_analysis(analyses: list[dict[str, Any]], requested_id: str | None) -> dict[str, Any]:
    if requested_id:
        analysis = next((item for item in analyses if str(item.get("id", "")).lower() == requested_id), None)
        if analysis is None:
            raise ValueError("O lote solicitado não pertence a este projeto.")
        return analysis
    analysis = next((item for item in analyses if int(item.get("candidateCount") or 0) > 0), None)
    if analysis is None:
        raise ValueError("O projeto não possui um lote com candidatos.")
    return analysis


def eligibility(candidate: dict[str, Any]) -> str | None:
    if candidate.get("promotedClipId"):
        return "already_promoted"
    if not candidate.get("isFromCurrentTranscript"):
        return "stale_transcript"
    if candidate.get("deduplicationState") != "kept":
        return "deduplication_suppressed"
    if candidate.get("rankingState") not in {"selected", "not_selected"}:
        return "ranking_ineligible"
    if candidate.get("reviewState") == "rejected":
        return "human_rejected"
    return None


def compact(candidate: dict[str, Any], reason: str | None = None) -> dict[str, Any]:
    item = {
        "candidateId": candidate.get("id"),
        "title": candidate.get("title"),
        "startSeconds": candidate.get("startSeconds"),
        "endSeconds": candidate.get("endSeconds"),
        "reviewState": candidate.get("reviewState"),
        "rankingState": candidate.get("rankingState"),
    }
    if candidate.get("promotedClipId"):
        item["promotedClipId"] = candidate["promotedClipId"]
    if reason:
        item["reason"] = reason
    return item


def wait_for_job(api: str, job_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + 12 * 60 * 60
    while time.monotonic() < deadline:
        _, job = request_json(f"{api}/jobs/{job_id}")
        if job.get("status") not in {"queued", "running"}:
            return job
        time.sleep(2)
    raise RuntimeError(f"Tempo limite excedido ao aguardar o job {job_id}.")


def main() -> int:
    args = parse_args()
    api = args.api.rstrip("/")
    report: dict[str, Any] = {
        "ok": False,
        "mode": "apply" if args.apply else "dry-run",
        "renderRequested": args.render,
        "subtitlesEnabled": args.subtitles,
        "projectId": args.project_id,
        "eligible": [],
        "skipped": [],
        "clips": [],
        "renderJobs": [],
    }
    try:
        _, health = request_json(f"{api}/health")
        if health.get("status") != "ok":
            raise RuntimeError("A API respondeu, mas não está saudável.")
        _, project = request_json(f"{api}/projects/{args.project_id}")
        report["projectName"] = project.get("name")
        _, analyses = request_json(f"{api}/projects/{args.project_id}/analyses")
        analysis = choose_analysis(analyses, args.analysis_id)
        report["analysisId"] = analysis.get("id")
        _, candidates = request_json(f"{api}/analyses/{report['analysisId']}/candidates")
        requested_ids = set(args.candidate_id or [])
        if requested_ids:
            found_ids = {str(item.get("id", "")).lower() for item in candidates}
            missing = sorted(requested_ids - found_ids)
            if missing:
                raise ValueError(f"Candidatos não encontrados no lote: {', '.join(missing)}")
            candidates = [item for item in candidates if str(item.get("id", "")).lower() in requested_ids]
        targets: list[dict[str, Any]] = []
        existing_clip_ids: list[str] = []
        for candidate in candidates:
            reason = eligibility(candidate)
            if reason is None:
                targets.append(candidate)
                report["eligible"].append(compact(candidate))
            else:
                report["skipped"].append(compact(candidate, reason))
                if reason == "already_promoted":
                    existing_clip_ids.append(candidate["promotedClipId"])
        if not args.apply:
            report["ok"] = True
            report["message"] = "Dry-run concluído; nenhuma alteração foi realizada."
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0
        promoted_clip_ids = list(existing_clip_ids)
        for candidate in targets:
            candidate_id = candidate["id"]
            try:
                request_json(f"{api}/candidates/{candidate_id}/review", "PUT", {
                    "state": "approved",
                    "startSeconds": candidate["startSeconds"],
                    "endSeconds": candidate["endSeconds"],
                })
                _, clip = request_json(f"{api}/candidates/{candidate_id}/promote", "POST", {
                    "subtitlesEnabled": args.subtitles,
                })
                promoted_clip_ids.append(clip["id"])
                report["clips"].append({"candidateId": candidate_id, **clip})
            except (RuntimeError, KeyError) as exc:
                report["error"] = f"Falha ao promover {candidate_id}: {exc}"
                report["remainingCandidateIds"] = [item["id"] for item in targets if item["id"] != candidate_id and item["id"] not in {entry.get("candidateId") for entry in report["clips"]}]
                print(json.dumps(report, ensure_ascii=False, indent=2), file=sys.stderr)
                return 1
        if args.render:
            for clip_id in dict.fromkeys(promoted_clip_ids):
                _, job = request_json(f"{api}/clips/{clip_id}/render", "POST", {})
                report["renderJobs"].append(job)
            if args.wait:
                report["renderJobs"] = [wait_for_job(api, job["id"]) for job in report["renderJobs"]]
                failed = [job for job in report["renderJobs"] if job.get("status") != "completed"]
                if failed:
                    report["error"] = "Uma ou mais renderizações não foram concluídas."
                    print(json.dumps(report, ensure_ascii=False, indent=2), file=sys.stderr)
                    return 1
        report["ok"] = True
        report["message"] = "Cortes promovidos com sucesso." if not args.render else "Cortes promovidos e renderização processada."
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (RuntimeError, ValueError) as exc:
        report["error"] = str(exc)
        print(json.dumps(report, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
