"""Create ClipForge cuts and wait for their automatic renders when requested."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

CAPTION_STYLES = ("karaoke", "minimal", "tiktok", "gaming", "mrbeast", "clean", "custom")
COLOR_PATTERN = re.compile(r"^#[0-9a-fA-F]{6}$")


def valid_uuid(value: str) -> str:
    try:
        return str(uuid.UUID(value))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"UUID inválido: {value}") from exc


def valid_color(value: str) -> str:
    if not COLOR_PATTERN.fullmatch(value):
        raise argparse.ArgumentTypeError("Use uma cor hexadecimal no formato #RRGGBB.")
    return value.upper()


def clip_spec(value: str) -> dict[str, Any]:
    parts = [part.strip() for part in value.split("|", 2)]
    if len(parts) < 2:
        raise argparse.ArgumentTypeError('Use o formato "START|END|TITLE".')
    try:
        start, end = float(parts[0]), float(parts[1])
    except ValueError as exc:
        raise argparse.ArgumentTypeError("START e END precisam ser números.") from exc
    if start < 0 or end <= start:
        raise argparse.ArgumentTypeError("O intervalo precisa ter início >= 0 e fim maior que o início.")
    return {"startSeconds": start, "endSeconds": end, "title": parts[2] if len(parts) == 3 and parts[2] else None}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Cria e renderiza cortes no ClipForge.")
    parser.add_argument("--project-id", required=True, type=valid_uuid)
    parser.add_argument("--analysis-id", type=valid_uuid)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--all-eligible", action="store_true")
    selection.add_argument("--candidate-id", action="append", type=valid_uuid)
    selection.add_argument("--clip", action="append", type=clip_spec, metavar="START|END|TITLE")
    parser.add_argument("--approve-pending", action="store_true")
    parser.add_argument("--subtitles", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--caption-style", choices=CAPTION_STYLES, default="karaoke")
    parser.add_argument("--font-name", default="Arial")
    parser.add_argument("--text-color", type=valid_color, default="#FFFFFF")
    parser.add_argument("--highlight-color", type=valid_color, default="#FFE800")
    parser.add_argument("--font-size", type=int, choices=range(32, 101), default=68, metavar="32..100")
    parser.add_argument("--position", choices=("top", "center", "bottom"), default="bottom")
    look = parser.add_argument_group("aparência do corte", "Sem nenhuma destas opções, o corte sai com o fundo desfocado, o número, o título e a barra.")
    look.add_argument("--background", choices=("blur", "full-screen"), help="full-screen cobre a tela e perde as laterais.")
    look.add_argument("--number", action=argparse.BooleanOptionalAction, help="Número do corte.")
    look.add_argument("--title", action=argparse.BooleanOptionalAction, help="Título animado na tela.")
    look.add_argument("--progress", action=argparse.BooleanOptionalAction, help="Barra de progresso.")
    parser.add_argument("--apply", action="store_true", help="Cria/aprova os cortes e inicia os renders automáticos.")
    parser.add_argument("--wait", action="store_true", help="Aguarda os renders automáticos terminarem.")
    parser.add_argument("--api", default="http://127.0.0.1:5187/api")
    args = parser.parse_args()
    if args.wait and not args.apply:
        parser.error("--wait exige --apply")
    if args.approve_pending and not args.analysis_id:
        parser.error("--approve-pending exige --analysis-id")
    if args.clip and (args.analysis_id or args.approve_pending):
        parser.error("--clip não pode ser combinado com opções de lote editorial")
    if args.caption_style != "custom" and any(
        (args.font_name != "Arial", args.text_color != "#FFFFFF", args.highlight_color != "#FFE800", args.font_size != 68, args.position != "bottom")
    ):
        parser.error("As opções personalizadas exigem --caption-style custom")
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


def eligibility(candidate: dict[str, Any], approve_pending: bool = False) -> str | None:
    if candidate.get("promotedClipId"):
        return "already_promoted"
    if not candidate.get("isFromCurrentTranscript"):
        return "stale_transcript"
    if candidate.get("deduplicationState") != "kept":
        return "deduplication_suppressed"
    eligible_states = {"selected", "not_selected"}
    if approve_pending:
        eligible_states.add("pending")
    if candidate.get("rankingState") not in eligible_states:
        return "ranking_ineligible"
    if candidate.get("reviewState") == "rejected":
        return "human_rejected"
    return None


def compact(candidate: dict[str, Any], reason: str | None = None) -> dict[str, Any]:
    item = {
        "candidateId": candidate.get("id"), "title": candidate.get("title"),
        "startSeconds": candidate.get("startSeconds"), "endSeconds": candidate.get("endSeconds"),
        "reviewState": candidate.get("reviewState"), "rankingState": candidate.get("rankingState"),
    }
    if candidate.get("promotedClipId"):
        item["promotedClipId"] = candidate["promotedClipId"]
    if reason:
        item["reason"] = reason
    return item


def caption_options(args: argparse.Namespace) -> dict[str, Any] | None:
    if args.caption_style != "custom":
        return None
    return {
        "fontName": args.font_name, "textColor": args.text_color,
        "highlightColor": args.highlight_color, "fontSize": args.font_size, "position": args.position,
    }


def appearance(args: argparse.Namespace) -> dict[str, Any]:
    """Only what was asked for: a field nobody chose stays out, so the API keeps its own default and a batch
    repeated without these options keeps the request id it always had."""
    chosen = {"background": args.background, "showNumber": args.number, "showTitle": args.title, "showProgress": args.progress}
    chosen = {name: value for name, value in chosen.items() if value is not None}
    return {"appearance": chosen} if chosen else {}


def stable_request_id(project_id: str, clips: list[dict[str, Any]]) -> str:
    canonical = json.dumps({"projectId": project_id, "clips": clips}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "clipforge-producer-v1:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def wait_for_jobs(api: str, jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    deadline = time.monotonic() + 12 * 60 * 60
    pending = {job["id"]: job for job in jobs}
    while pending and time.monotonic() < deadline:
        for job_id in list(pending):
            _, job = request_json(f"{api}/jobs/{job_id}")
            pending[job_id] = job
            if job.get("status") not in {"queued", "running"}:
                pending.pop(job_id)
                jobs = [job if item["id"] == job_id else item for item in jobs]
        if pending:
            time.sleep(2)
    if pending:
        raise RuntimeError(f"Tempo limite excedido ao aguardar {len(pending)} render(es).")
    return jobs


def wait_for_clips(api: str, project_id: str, clip_ids: list[str]) -> list[dict[str, Any]]:
    deadline = time.monotonic() + 12 * 60 * 60
    wanted = {clip_id.lower() for clip_id in clip_ids}
    while time.monotonic() < deadline:
        _, project = request_json(f"{api}/projects/{project_id}")
        clips = [clip for clip in project.get("clips", []) if str(clip.get("id", "")).lower() in wanted]
        if len(clips) == len(wanted) and all(clip.get("status") not in {"queued", "rendering"} for clip in clips):
            return clips
        time.sleep(2)
    raise RuntimeError(f"Tempo limite excedido ao aguardar {len(wanted)} corte(s).")


def main() -> int:
    args = parse_args()
    api = args.api.rstrip("/")
    options = caption_options(args)
    look = appearance(args)
    report: dict[str, Any] = {
        "ok": False, "mode": "apply" if args.apply else "dry-run", "projectId": args.project_id,
        "sourceMode": "intervals" if args.clip else "candidates", "automaticRender": True,
        "waitRequested": args.wait, "subtitlesEnabled": args.subtitles,
        "captionStyle": args.caption_style, "captionStyleOptions": options, **look,
        "humanApprovalOverride": args.approve_pending, "eligible": [], "skipped": [], "clips": [], "renderJobs": [],
        "preparationFailures": [],
    }
    try:
        _, health = request_json(f"{api}/health")
        if health.get("status") != "ok":
            raise RuntimeError("A API respondeu, mas não está saudável.")
        _, project = request_json(f"{api}/projects/{args.project_id}")
        report["projectName"] = project.get("name")
        report["outputDirectory"] = f"Clips\\{project.get('name')}"

        if args.clip:
            duration = float(project.get("durationSeconds") or 0)
            for index, clip in enumerate(args.clip, 1):
                if clip["endSeconds"] > duration or clip["endSeconds"] - clip["startSeconds"] > 180:
                    raise ValueError(f"Intervalo {index} ultrapassa a mídia ou o limite de 180 segundos.")
                report["eligible"].append({"index": index, **clip})
            if not args.apply:
                report["ok"] = True
                report["message"] = "Dry-run concluído; nenhuma alteração foi realizada."
                print(json.dumps(report, ensure_ascii=False, indent=2))
                return 0
            prepared_clips = [{**clip, "subtitlesEnabled": args.subtitles, "captionStyle": args.caption_style,
                               "captionStyleOptions": options, **look} for clip in args.clip]
            payload = {"clips": prepared_clips, "requestId": stable_request_id(args.project_id, prepared_clips)}
            _, created = request_json(f"{api}/projects/{args.project_id}/clips/batch", "POST", payload)
            report["clips"] = created.get("clips", [])
            report["renderJobs"] = created.get("jobs", [])
            report["preparationFailures"] = created.get("failures", [])
            if args.wait:
                report["renderJobs"] = wait_for_jobs(api, report["renderJobs"])
        else:
            _, analyses = request_json(f"{api}/projects/{args.project_id}/analyses")
            analysis = choose_analysis(analyses, args.analysis_id)
            report["analysisId"] = analysis.get("id")
            if args.approve_pending and analysis.get("provider") != "gpt-file-import":
                raise ValueError("--approve-pending só pode ser usado em um lote gpt-file-import identificado.")
            _, candidates = request_json(f"{api}/analyses/{report['analysisId']}/candidates")
            requested_ids = set(args.candidate_id or [])
            if requested_ids:
                found_ids = {str(item.get("id", "")).lower() for item in candidates}
                missing = sorted(requested_ids - found_ids)
                if missing:
                    raise ValueError(f"Candidatos não encontrados no lote: {', '.join(missing)}")
                candidates = [item for item in candidates if str(item.get("id", "")).lower() in requested_ids]
            targets: list[dict[str, Any]] = []
            for candidate in candidates:
                reason = eligibility(candidate, args.approve_pending)
                if reason is None:
                    targets.append(candidate)
                    report["eligible"].append(compact(candidate))
                else:
                    report["skipped"].append(compact(candidate, reason))
            if not args.apply:
                report["ok"] = True
                report["message"] = "Dry-run concluído; nenhuma alteração foi realizada."
                print(json.dumps(report, ensure_ascii=False, indent=2))
                return 0
            new_clip_ids: list[str] = []
            for candidate in targets:
                candidate_id = candidate["id"]
                try:
                    request_json(f"{api}/candidates/{candidate_id}/review", "PUT", {
                        "state": "approved", "startSeconds": candidate["startSeconds"], "endSeconds": candidate["endSeconds"],
                        "subtitlesEnabled": args.subtitles, "captionStyle": args.caption_style, "captionStyleOptions": options, **look,
                    })
                    _, clip = request_json(f"{api}/candidates/{candidate_id}/promote", "POST", {
                        "subtitlesEnabled": args.subtitles, "captionStyle": args.caption_style, "captionStyleOptions": options, **look,
                    })
                    new_clip_ids.append(clip["id"])
                    report["clips"].append({"candidateId": candidate_id, **clip})
                except (RuntimeError, KeyError) as exc:
                    report["preparationFailures"].append({"candidateId": candidate_id, "error": str(exc)})
            if args.wait and new_clip_ids:
                completed = wait_for_clips(api, args.project_id, new_clip_ids)
                by_id = {clip["id"].lower(): clip for clip in completed}
                report["clips"] = [{**item, **by_id.get(item["id"].lower(), {})} for item in report["clips"]]

        failed_jobs = [job for job in report["renderJobs"] if job.get("status") in {"failed", "cancelled"}]
        failed_clips = [clip for clip in report["clips"] if clip.get("status") == "failed"]
        if failed_jobs or failed_clips or report["preparationFailures"]:
            report["error"] = "Uma ou mais preparações ou renderizações falharam; os demais itens foram preservados."
            print(json.dumps(report, ensure_ascii=False, indent=2), file=sys.stderr)
            return 1
        report["ok"] = True
        report["message"] = "Cortes criados e renderizações automáticas enfileiradas ou concluídas."
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (RuntimeError, ValueError, KeyError) as exc:
        report["error"] = str(exc)
        print(json.dumps(report, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
