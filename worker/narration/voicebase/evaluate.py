"""Mede uma referência candidata gerando o conjunto de teste reservado pela API de narração.

A geração passa sempre pela API e pela fila da máquina, nunca direto no motor: é o mesmo caminho da
produção, com a mesma normalização e o mesmo pós-processamento. Sem produção indicada, usa o teste de voz da
API (`clipforge.narration-test`, docs/index.html#narracao-teste), que nunca entra em peça. A API lê a referência da configuração
dela (`Narration:Gpu:CloneReferenceWav`/`CloneReferenceText`), então cada candidata pede a API iniciada
com ela; o hash da voz do catálogo é conferido contra a candidata antes de gastar GPU, para não medir a
referência errada.

Nada aqui aprova áudio, referência ou voz.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Callable

from . import analysis, manifest, metrics, script_gen
from ._paths import REPO
from .prepare import ROLES

REPORT_FORMAT = "clipforge.voice-evaluation"
REPORT_VERSION = 1
MODEL_ID, VOICE, LANGUAGE = "voxcpm2-clone", "voxcpm2:clone-user", "pt-br"
# Sementes efetivas do trecho, iguais para todas as candidatas.
TAKE_SEEDS = (1000, 2000, 3000)
DEFAULT_API = "http://127.0.0.1:5187/api"

Transport = Callable[[str, str, "bytes | None", dict], "tuple[int, bytes]"]


def _direct(method: str, url: str, body: bytes | None, headers: dict) -> tuple[int, bytes]:
    # Sem proxy: a voz não sai da máquina por configuração de ambiente.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with opener.open(request, timeout=120) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def skill_version() -> str:
    """Versão da Skill que opera a avaliação, gravada na auditoria da API (`actor.skillVersion`)."""
    text = (REPO / "skills" / "clipforge-narration-producer" / "SKILL.md").read_text(encoding="utf-8")
    return re.search(r'^\s*version:\s*"([^"]+)"', text, re.M).group(1)


class Api:
    def __init__(self, base: str = DEFAULT_API, transport: Transport = _direct) -> None:
        parts = urllib.parse.urlsplit(base)
        if parts.scheme not in ("http", "https") or parts.hostname not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("A API precisa ser a local (127.0.0.1, localhost ou [::1])")
        self.base, self.transport = base.rstrip("/"), transport

    def bytes(self, method: str, path: str, body: dict | None = None, key: str | None = None) -> bytes:
        headers = {}
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if key:
            headers["Idempotency-Key"] = key
        status, payload = self.transport(method, self.base + path, data, headers)
        if not 200 <= status < 300:
            raise ValueError(f"A API respondeu {status} em {method} {path}: {payload[:600].decode('utf-8', 'replace')}")
        return payload

    def json(self, method: str, path: str, body: dict | None = None, key: str | None = None):
        return json.loads(self.bytes(method, path, body, key))


def _dotnet_string(value: str) -> str:
    """Escape do JavaScriptEncoder padrão do System.Text.Json (conferido com o .NET 10)."""
    short = {"\\": "\\\\", "\b": "\\b", "\t": "\\t", "\n": "\\n", "\f": "\\f", "\r": "\\r"}
    out = []
    for char in value:
        if char in short:
            out.append(short[char])
        elif char in "\"<>&'+`" or not 32 <= ord(char) < 127:
            units = char.encode("utf-16-be")
            out += [f"\\u{units[i:i + 2].hex().upper()}" for i in range(0, len(units), 2)]
        else:
            out.append(char)
    return '"' + "".join(out) + '"'


def voice_identity_json(reference_sha256: str, reference_text: str, cfg: str, steps: int) -> str:
    """O mesmo JSON que NarrationWorker.Gpu.cs (GpuVoiceAsync) resume em `voicesSha256` para o clone VoxCPM2."""
    return ('{"engine":"voxcpm2","mode":"clone","settings":{"cfgValue":' + cfg + ',"inferenceTimesteps":' + str(int(steps))
            + '},"referenceSha256":"' + reference_sha256 + '","referenceText":' + _dotnet_string(reference_text) + "}")


def voice_hash(reference_sha256: str, reference_text: str, cfg: str = "2.0", steps: int = 10) -> str:
    return hashlib.sha256(voice_identity_json(reference_sha256, reference_text, cfg, steps).encode("ascii")).hexdigest()


def candidate(label: str, wav: Path, text_file: Path | None, base: Path, test_texts: list[str], *,
              cfg: str = "2.0", steps: int = 10, experimental: bool = False) -> dict:
    """Confere a candidata. `experimental` libera só o texto não revisado, para medir um erro de propósito."""
    wav = Path(wav).resolve()
    text_file = Path(text_file) if text_file else wav.with_suffix(".txt")
    if not wav.is_file() or not text_file.is_file():
        raise ValueError(f"Referência sem WAV ou sem texto: {wav} / {text_file}")
    text = text_file.read_text(encoding="utf-8-sig").strip()
    sha = manifest.sha256_file(wav)
    words = metrics.tokens(text)
    if any(metrics.tokens(test) == words for test in test_texts):
        raise ValueError("Frase do conjunto de teste não pode ser referência")
    in_manifest = False
    # Vale a base pedida e qualquer outra que contenha o arquivo: apontar a base errada não dispensa a revisão.
    containing = [folder for folder in wav.parents if (folder / manifest.FILE_NAME).is_file()]
    bases = [Path(base).resolve(), *containing]
    for relative, entry in (pair for folder in dict.fromkeys(bases) for pair in manifest.load(folder)["files"].items()):
        retired = [item for old in entry.get("previous", []) for item in (old, *old.get("copies", []))]
        if not experimental and any(item["sha256"] == sha for item in retired):
            raise ValueError(f"Essa é uma gravação substituída de {relative}: use a atual")
        if entry.get("sha256") == sha or any(copy["sha256"] == sha for copy in entry.get("copies", [])):
            if entry.get("role") == "teste":
                raise ValueError(f"Gravação reservada para teste não pode ser referência: {relative}")
            in_manifest = True
            if not experimental and manifest.text_status(entry, text) != manifest.TEXT_REVIEWED:
                raise ValueError(f"O texto de {relative} ainda não foi revisado pelo usuário (voicebase review)")
    # Dentro de uma base, só se mede o que o manifesto conhece (cópia velha ou mexida fica de fora). A voz de
    # hoje, na raiz de `voices/pt-BR`, não é parte da base.
    if not experimental and not in_manifest and any(
            wav.relative_to(folder).parts[0] in ("preparado", "anteriores", *ROLES) for folder in containing):
        raise ValueError(f"{wav.name} não está no manifesto desta base (cópia antiga ou alterada): rode prepare")
    return {"label": label, "wav": str(wav), "referenceSha256": sha, "referenceText": text,
            "referenceSeconds": round(analysis.read_recording(wav).seconds, 3), "cfgValue": cfg,
            "inferenceTimesteps": int(steps), "inManifest": in_manifest, "experimental": experimental,
            "voicesSha256": voice_hash(sha, text, cfg, steps)}


def environment_for(item: dict) -> str:
    text = item["referenceText"].replace("'", "''")
    return (f"$env:Narration__Gpu__CloneReferenceWav = '{item['wav']}'\n"
            f"$env:Narration__Gpu__CloneReferenceText = '{text}'\n"
            f"$env:Narration__Gpu__VoxCpm__CfgValue = '{item['cfgValue']}'\n"
            f"$env:Narration__Gpu__VoxCpm__InferenceTimesteps = '{item['inferenceTimesteps']}'")


def check_installed(api: Api, item: dict) -> dict:
    catalog = api.json("GET", "/narration-models")
    model = next((entry for entry in catalog if entry["id"] == MODEL_ID), None)
    if model is None:
        raise ValueError("O clone VoxCPM2 não está instalado nesta API (GET /narration-models)")
    reason = (model.get("unavailableVoices") or {}).get(VOICE)
    if reason:
        raise ValueError(f"Voz indisponível: {reason}")
    if model["voicesSha256"] != item["voicesSha256"]:
        raise ValueError("A API está com outra referência ou outros parâmetros. Reinicie-a com:\n" + environment_for(item))
    return model


class Run:
    """Estado gravado antes de cada escrita na API, para retomar com a mesma chave sem gastar GPU de novo."""

    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)
        self.path = self.folder / "execucao.json"
        self.state = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {"takes": {}}

    def save(self) -> None:
        manifest.write_json(self.path, self.state)


def _wait(api: Api, narration: str, read: Callable[[dict], "tuple[str, object, str | None]"], what: str,
          poll: float, timeout: float, sleep: Callable[[float], None]):
    deadline = time.monotonic() + timeout
    while True:
        status, value, error = read(api.json("GET", narration))
        if status == "completed":
            return value
        if status in ("failed", "cancelled", "missing"):
            raise ValueError(f"{what}: {status}. {error or ''}".strip())
        if time.monotonic() > deadline:
            raise ValueError(f"{what}: ainda «{status}» depois de {timeout / 60:.0f} min; retome com --resume")
        sleep(poll)


def _actor(key: str, agent_run_id: str | None) -> dict:
    if not agent_run_id:
        return {}
    return {"actor": {"requestId": key, "agentRunId": agent_run_id, "skill": "clipforge-narration-producer",
                      "skillVersion": skill_version()}}


def _generate_test(api: Api, run: Run, item: dict, sentences: list[dict], seed: int, *, agent_run_id: str | None,
                   poll: float, timeout: float, sleep: Callable[[float], None]) -> dict:
    """As frases reservadas num teste de voz. Não há revisões, então a semente pedida é a que se usa."""
    record = run.state["takes"].setdefault(str(seed), {})
    if "testRequest" not in record:
        key = str(uuid.uuid4())
        record["testRequest"] = {"key": key, "body": {
            "modelId": MODEL_ID, "voice": VOICE, "language": LANGUAGE, "seed": seed, "transcribe": True,
            "texts": [sentence["text"] for sentence in sentences], **_actor(key, agent_run_id)}}
        run.save()
    if "testId" not in record:
        request = record["testRequest"]
        record["testId"] = api.json("POST", "/narration-tests", request["body"], request["key"])["id"]
        run.save()
    path = f"/narration-tests/{record['testId']}"

    def result(test: dict):
        job, transcript = test["job"], test["transcript"]
        if job["status"] != "completed":
            return job["status"], None, job.get("errorMessage")
        return transcript["status"], test, transcript.get("errorMessage")

    test = _wait(api, path, result, f"teste de voz {record['testId']}", poll, timeout, sleep)
    if test["document"]["profile"]["voicesSha256"] != item["voicesSha256"]:
        raise ValueError(f"O teste de voz {record['testId']} usou outra referência; comece outra execução")
    segments = [{**segment, "audioPath": f"{path}/segments/{segment['number']}/audio"} for segment in test["audio"]["segments"]]
    return {"segments": segments, "transcript": api.json("GET", f"{path}/transcript")}


def _generate_seed(api: Api, project: str, run: Run, item: dict, model: dict, seed: int, *, agent_run_id: str | None,
                   poll: float, timeout: float, sleep: Callable[[float], None]) -> dict:
    narration = f"/production-projects/{project}/narration"
    record = run.state["takes"].setdefault(str(seed), {})

    if "profileRequest" not in record:
        state = api.json("GET", narration)
        if not state.get("scriptRevisionId"):
            raise ValueError("A produção não tem roteiro aprovado: o usuário precisa aprovar o roteiro de teste")
        current = (state.get("currentRevision") or {}).get("number", 0)
        # A revisão N usa seed + N - 1 (NarrationEngines.TakeSeed): descontado aqui, toda candidata usa a mesma.
        profile_seed = seed - current
        if profile_seed < 0:
            raise ValueError("A produção já tem revisões demais para estas sementes; use uma produção nova")
        key = str(uuid.uuid4())
        record["profileRequest"] = {"key": key, "body": {
            "expectedScriptRevisionId": state["scriptRevisionId"], "modelId": model["id"], "voice": VOICE, "speed": 1.0,
            "language": LANGUAGE, "seed": profile_seed, **_actor(key, agent_run_id)}}
        run.save()
    if "profileId" not in record:
        request = record["profileRequest"]
        record["profileId"] = api.json("POST", f"{narration}/profiles", request["body"], request["key"])["id"]
        run.save()
    if "jobRequest" not in record:
        state = api.json("GET", narration)
        key = str(uuid.uuid4())
        record["jobRequest"] = {"key": key, "body": {
            "scriptRevisionId": record["profileRequest"]["body"]["expectedScriptRevisionId"], "profileId": record["profileId"],
            "expectedRevisionId": state.get("currentRevisionId"), **_actor(key, agent_run_id)}}
        run.save()
    if "jobId" not in record:
        request = record["jobRequest"]
        record["jobId"] = api.json("POST", f"{narration}/jobs", request["body"], request["key"])["id"]
        run.save()

    def job(state: dict):
        found = next((entry for entry in state["jobs"] if entry["id"] == record["jobId"]), None)
        if found is None:
            raise ValueError(f"O job {record['jobId']} não está nesta produção; confira a API e a pasta retomada")
        return found["status"], found.get("resultRevisionId"), found.get("errorMessage")

    record["revisionId"] = _wait(api, narration, job, f"job {record['jobId']}", poll, timeout, sleep)
    run.save()
    revision_path = f"{narration}/revisions/{record['revisionId']}"

    def transcript(_: dict):
        revision = api.json("GET", revision_path)
        status = revision["transcript"]
        return status["status"], revision, status.get("errorMessage")

    revision = _wait(api, narration, transcript, f"transcrição da revisão {record['revisionId']}", poll, timeout, sleep)
    segments = [{**segment, "audioPath": f"{revision_path}/segments/{segment['id']}/audio"} for segment in revision["segments"]]
    return {"segments": segments, "transcript": api.json("GET", f"{revision_path}/transcript")}


def segment_words(segments: list[dict], words: list[dict]) -> list[list[dict]]:
    """Palavras da transcrição do master em cada trecho, pelo meio da palavra."""
    result, cursor = [], 0.0
    for segment in sorted(segments, key=lambda entry: entry["number"]):
        end = cursor + segment["durationMilliseconds"] / 1000
        limit = end + segment["pauseAfterMilliseconds"] / 1000
        result.append([word for word in words if cursor <= (word["startSeconds"] + word["endSeconds"]) / 2 < limit])
        cursor = limit
    if result:
        # O Whisper às vezes estende a última palavra além do fim do áudio: ela é do último trecho.
        result[-1] += [word for word in words if (word["startSeconds"] + word["endSeconds"]) / 2 >= cursor]
    return result


def measure(takes: list[dict], equivalences: dict[str, str] | None = None, noise_dbfs: float | None = None,
            embedder=None, real: list[str] | None = None, real_pairs: list | None = None) -> tuple[list[dict], dict]:
    """`takes`: {sentenceId, seed, expected, heard, wav}. Devolve as medidas por fala e o resumo."""
    measured, clips, rate = [], [], None
    for take in takes:
        recording = analysis.read_recording(Path(take["wav"]))
        if rate not in (None, recording.rate):
            raise ValueError("As falas medidas precisam ter a mesma taxa de amostragem")
        rate = recording.rate
        words = metrics.word_errors(take["expected"], take["heard"], equivalences)
        entry = {**take, **words, **metrics.speech_measures(recording.samples, rate, words["referenceWords"], noise_dbfs)}
        measured.append(entry)
        clips.append((f"{take['sentenceId']}#{take['seed']}", recording.samples))
    if not measured:
        raise ValueError("Nada para medir")
    onsets = metrics.copied_onsets(clips, rate)
    summary = {
        "takes": len(measured),
        "wer": round(sum(e["wordErrors"] for e in measured) / max(1, sum(e["referenceWords"] for e in measured)), 4),
        "secondsPerWordMedian": round(statistics.median(e["secondsPerWord"] for e in measured), 3),
        "paceOutOfRangeRate": round(sum(e["paceOutOfRange"] for e in measured) / len(measured), 4),
        "breathBeforeRate": round(sum(e["breathBefore"] is not None for e in measured) / len(measured), 4),
        "maxOnsetCorrelation": onsets["maxOnsetCorrelation"], "copiedOnsetRate": onsets["copiedOnsetRate"],
        "copiedOnsets": onsets["copiedOnsets"],
        "similarity": metrics.speaker_similarity([e["wav"] for e in measured], real or [], real_pairs or [], embedder),
    }
    return measured, summary


def evaluate(api: Api, project: str | None, item: dict, sentences: list[dict], folder: Path, *, seeds=TAKE_SEEDS,
             equivalences: dict[str, str] | None = None, agent_run_id: str | None = None, poll: float = 5.0,
             timeout: float = 3600.0, sleep: Callable[[float], None] = time.sleep,
             log: Callable[[str], None] = lambda _: None) -> dict:
    """`sentences`: as frases de teste ({id, style, text}). `folder`: pasta da execução (nova ou a retomar).
    Sem `project`, gera por testes de voz; com ele, pelas revisões daquela produção."""
    folder = Path(folder)
    model = check_installed(api, item)
    run = Run(folder)
    identity = {"candidate": item["voicesSha256"], "project": project, "seeds": list(seeds)}
    if run.state.setdefault("identity", identity) != identity:
        raise ValueError("A pasta é de outra execução (candidata, produção ou sementes diferentes)")
    folder.mkdir(parents=True, exist_ok=True)
    run.save()
    by_words = {" ".join(metrics.tokens(sentence["text"])): sentence for sentence in sentences}
    takes, transcription = [], None
    for seed in seeds:
        log(f"seed {seed}: gerando pela API")
        waiting = {"agent_run_id": agent_run_id, "poll": poll, "timeout": timeout, "sleep": sleep}
        result = (_generate_seed(api, project, run, item, model, seed, **waiting) if project
                  else _generate_test(api, run, item, sentences, seed, **waiting))
        segments = sorted(result["segments"], key=lambda entry: entry["number"])
        texts = [" ".join(metrics.tokens(segment["text"])) for segment in segments]
        if sorted(texts) != sorted(by_words):
            raise ValueError("Os trechos gerados não são as frases de teste (use avaliacao-documento.json)")
        transcript = result["transcript"]
        transcription = {"model": transcript["model"], "language": transcript["language"]}
        for segment, text, words in zip(segments, texts, segment_words(segments, transcript["words"])):
            sentence = by_words[text]
            wav = folder / "audio" / f"{sentence['id']}-seed{seed}.wav"
            wav.parent.mkdir(parents=True, exist_ok=True)
            wav.write_bytes(api.bytes("GET", segment["audioPath"]))
            takes.append({"sentenceId": sentence["id"], "style": sentence["style"], "seed": seed,
                          "expected": sentence["text"], "heard": " ".join(word["text"] for word in words),
                          "wav": str(wav)})
    measured, summary = measure(takes, equivalences)
    report = {
        "format": REPORT_FORMAT, "version": REPORT_VERSION, "metricsVersion": metrics.METRICS_VERSION,
        "createdAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "candidate": item, "profile": {"modelId": model["id"], "modelVersion": model["version"], "voice": VOICE},
        "transcription": transcription, "seeds": list(seeds), "equivalences": equivalences or {},
        "summary": summary, "takes": measured,
    }
    manifest.write_json(folder / "relatorio.json", report)
    (folder / "relatorio.md").write_text(compare([report]), encoding="utf-8")
    return report


def reserved_sentences(script_path: Path) -> list[dict]:
    script = script_gen.load(script_path)
    found = [{"id": item["id"], "style": item["style"], "text": script_gen.reading_text(item["text"]).strip()}
             for item in script["sentences"] if item.get("test")]
    if not found:
        raise ValueError("O roteiro não tem frases de teste")
    return found


def load_report(path: Path) -> dict:
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    if report.get("format") != REPORT_FORMAT or report.get("version") != REPORT_VERSION:
        raise ValueError(f"Relatório de formato ou versão desconhecida: {path}")
    return report


def compare(reports: list[dict]) -> str:
    """Tabela em Markdown; relatórios de regras ou transcrição diferentes não entram na mesma."""
    keys = {(r["metricsVersion"], (r.get("transcription") or {}).get("model"),
             tuple(sorted({t["sentenceId"] for t in r["takes"]})), tuple(r["seeds"])) for r in reports}
    if len(keys) > 1:
        raise ValueError("Os relatórios usam regras, modelo, frases ou sementes diferentes: não se comparam")
    lines = ["| Candidata | cfg/passos | WER | s/palavra | fora do ritmo | inspira antes | começo copiado (máx.) | similaridade |",
             "|---|---|---|---|---|---|---|---|"]
    for report in reports:
        item, summary = report["candidate"], report["summary"]
        similarity = summary["similarity"]
        shown = similarity["status"] if similarity["value"] is None else f"{similarity['value']:.3f} (teto {similarity['ceiling']})"
        lines.append(
            f"| {item['label']} | {item['cfgValue']}/{item['inferenceTimesteps']} | {summary['wer']:.1%} | "
            f"{summary['secondsPerWordMedian']:.2f} | {summary['paceOutOfRangeRate']:.0%} | "
            f"{summary['breathBeforeRate']:.0%} | {summary['maxOnsetCorrelation']:.2f} | {shown} |")
    return "\n".join(lines) + "\n"
