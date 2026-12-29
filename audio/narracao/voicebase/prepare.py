"""Confere os originais da gravação e gera cópias novas em 24 kHz mono, cortadas por regra.

Os originais nunca são alterados. O corte importa porque o VoxCPM2 continua o áudio da referência: o
começo e o fim do clipe e a exatidão do texto passam para a fala gerada. Por isso há variantes de fim
(`tail_mode`, `tail_ms`, inspiração final mantida), que a medição compara em vez de adivinhar.
"""
from __future__ import annotations

import datetime as dt
import os
import secrets
import shutil
import subprocess
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from . import analysis, importer, manifest, metrics, script_gen
from ._paths import VOICES, audio_post

SOURCE_RATE, SOURCE_BITS = 48_000, 24
ROLES = {"referencias": "referencia", "amostras": "amostra", "teste": "teste", "ancoras": "ancora",
         "ruido-de-sala": "ruido", "respiracoes": "respiracao"}
WITH_TEXT = ("referencia", "amostra", "teste", "ancora")
TAIL_DEFAULT_MS = {"silencio": 300, "seco": 0}
HEAD_MS = 100
PEAK_LIMIT_DBFS = -5.5
SPEECH_RANGE_DBFS = (-23.0, -18.0)
NOISE_LIMIT_DBFS = -55.0
MIN_EDGE_MS = 150
REFERENCE_SECONDS = (12.0, 25.0)

def originals(base: Path) -> list[tuple[str, str]]:
    """(caminho relativo, papel) de cada WAV original, em ordem estável."""
    found = []
    for folder, role in ROLES.items():
        for path in sorted((base / folder).rglob("*.wav")):
            found.append((path.relative_to(base).as_posix(), role))
    return found


def script_texts(base: Path) -> dict[str, str]:
    path = base / "roteiro" / "roteiro.json"
    return dict(script_gen.recordings(script_gen.load(path))) if path.exists() else {}


def room_noise_dbfs(base: Path) -> float | None:
    """O mais silencioso dos ruídos de sala (RMS do arquivo inteiro)."""
    levels = []
    for path in sorted((base / "ruido-de-sala").glob("*.wav")):
        samples = analysis.read_recording(path).samples.astype(np.float64)
        levels.append(analysis.dbfs(float(np.sqrt(np.mean(samples ** 2)))))
    return round(min(levels), 1) if levels else None


def inspect(recording: analysis.Recording, role: str, noise: float | None,
            peak_limit: float = PEAK_LIMIT_DBFS) -> tuple[dict, analysis.Speech | None]:
    issues: list[dict] = []

    def issue(level: str, code: str, message: str) -> None:
        issues.append({"level": level, "code": code, "message": message})

    if (recording.rate, recording.bits, recording.channels) != (SOURCE_RATE, SOURCE_BITS, 1):
        issue("erro", "formato", f"esperado WAV 48000 Hz, 24 bits, mono; veio {recording.rate} Hz, "
                                 f"{recording.bits} bits, {recording.channels} canal(is)")
    samples = recording.samples
    peak = analysis.dbfs(float(np.max(np.abs(samples))))
    clipped = int(np.count_nonzero(np.abs(samples) >= 0.999))
    measures = {"rate": recording.rate, "bits": recording.bits, "channels": recording.channels,
                "durationSeconds": round(recording.seconds, 3), "peakDbfs": round(peak, 1), "clippedSamples": clipped,
                "issues": issues}
    if clipped:
        issue("erro", "clipping", f"{clipped} amostra(s) no topo: regrave com menos ganho")
    elif peak > peak_limit:
        issue("aviso", "pico-alto", f"pico em {peak:.1f} dBFS (o roteiro pede até -6)")
    if role == "ruido":
        level = analysis.dbfs(float(np.sqrt(np.mean(samples.astype(np.float64) ** 2))))
        measures["noiseFloorDbfs"] = round(level, 1)
        if level > NOISE_LIMIT_DBFS:
            issue("aviso", "sala-ruidosa", f"ruído da sala em {level:.1f} dBFS")
        return measures, None
    if role == "respiracao":
        return measures, None
    try:
        speech = analysis.analyze(samples, recording.rate, noise)
    except ValueError as error:
        issue("erro", "sem-fala", str(error))
        return measures, None
    level = analysis.speech_level_dbfs(samples, recording.rate)
    leading = speech.start * 1000
    trailing = (recording.seconds - speech.end) * 1000
    measures |= {"speechRmsDbfs": round(level, 1), "leadingSilenceMs": round(leading), "trailingSilenceMs": round(trailing),
                 "breathBefore": speech.breath_before is not None, "breathAfter": speech.breath_after is not None}
    if not SPEECH_RANGE_DBFS[0] <= level <= SPEECH_RANGE_DBFS[1]:
        issue("aviso", "nivel-da-fala", f"fala em {level:.1f} dBFS RMS (faixa -23 a -18)")
    if leading < MIN_EDGE_MS or trailing < MIN_EDGE_MS:
        issue("aviso", "ponta-curta", f"silêncio de {leading:.0f} ms no começo e {trailing:.0f} ms no fim "
                                      "(o roteiro pede ~300 ms)")
    if speech.breath_after is not None:
        issue("aviso", "inspiracao-no-fim", f"inspiração no fim ({speech.breath_after.level_dbfs} dBFS)")
    if role == "referencia" and not REFERENCE_SECONDS[0] <= recording.seconds <= REFERENCE_SECONDS[1]:
        issue("aviso", "duracao", f"referência com {recording.seconds:.1f} s (o roteiro pede 15 a 20)")
    return measures, speech


def cut(recording: analysis.Recording, speech: analysis.Speech, *, tail_mode: str, tail_ms: int, head_ms: int,
        keep_final_breath: bool) -> tuple[np.ndarray, int]:
    """Trecho do original a copiar e quantos milissegundos de silêncio digital acrescentar depois."""
    rate, total = recording.rate, recording.samples.size
    start = max(0.0, speech.start - head_ms / 1000)
    if speech.breath_before is not None:
        start = max(start, min(speech.breath_before.end, speech.start))
    end = speech.end
    limit = recording.seconds
    if speech.breath_after is not None:
        if keep_final_breath:
            end = speech.breath_after.end
        else:
            limit = speech.breath_after.start
    silence = tail_ms
    if tail_mode == "seco":
        # Corte seco: a margem é do próprio áudio e nunca alcança a inspiração.
        end, silence = max(end, min(end + tail_ms / 1000, limit)), 0
    piece = recording.samples[round(start * rate):min(total, round(end * rate))]
    return audio_post.fade_edges(piece, rate), silence


@contextmanager
def _scratch(parent: Path):
    """Pasta ao lado do destino, para o último passo ser só trocar de nome. Sem tempfile, pelo motivo de manifest.write_json."""
    folder = parent / f".{os.getpid()}-{secrets.token_hex(4)}"
    folder.mkdir()
    try:
        yield folder
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def convert(piece: np.ndarray, rate: int, silence_ms: int, destination: Path, ffmpeg: str) -> float:
    """24 kHz mono PCM16, só reamostrado: a referência não passa por filtro nenhum."""
    with _scratch(destination.parent) as folder:
        source, resampled, final = Path(folder, "in.wav"), Path(folder, "out.wav"), Path(folder, "final.wav")
        analysis.write_pcm24(source, piece, rate)
        subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-i", str(source), "-ac", "1",
                        "-ar", str(audio_post.SAMPLE_RATE), "-c:a", "pcm_s16le", "-f", "wav", str(resampled)],
                       check=True, capture_output=True, timeout=audio_post.FFMPEG_TIMEOUT_SECONDS)
        pcm = audio_post.read_wav(resampled)
        if abs(pcm.size - piece.size * audio_post.SAMPLE_RATE / rate) > 2:
            raise ValueError("A conversão mudou a duração")
        pcm = np.concatenate([pcm, np.zeros(audio_post.SAMPLE_RATE * silence_ms // 1000, dtype="<i2")])
        audio_post.write_wav(final, pcm)
        final.rename(destination)
    return round(pcm.size / audio_post.SAMPLE_RATE, 3)


def variant_name(tail_mode: str, tail_ms: int, head_ms: int, keep_final_breath: bool) -> str:
    name = f"{tail_mode}-{tail_ms}"
    if head_ms != HEAD_MS:
        name += f"-inicio-{head_ms}"
    return name + ("-com-inspiracao" if keep_final_breath else "")


def _free_name(path: Path) -> Path:
    candidate, number = path, 2
    while candidate.exists():
        candidate = path.with_name(f"{path.stem}~{number}{path.suffix}")
        number += 1
    return candidate


def _transcribe(base: Path, found: list[tuple[str, str]], hashes: dict[str, str], document: dict, texts: dict[str, str],
                transcriber: importer.Transcriber) -> dict[str, dict]:
    """O que falta ouvir, numa carga só do modelo: referência com o texto por revisar e gravação sem texto
    nenhum. O que já foi ouvido do mesmo áudio está no manifesto."""
    pending = []
    for relative, role in found:
        entry = document["files"].get(relative, {})
        if role not in WITH_TEXT or entry.get("sha256") == hashes[relative] and entry.get("whisperDraft"):
            continue
        text_path = (base / relative).with_suffix(".txt")
        text = text_path.read_text(encoding="utf-8-sig").strip() if text_path.exists() else texts.get(relative)
        reviewed = entry.get("sha256") == hashes[relative] and manifest.text_status(entry, text) == manifest.TEXT_REVIEWED
        if not text or role == "referencia" and not reviewed:
            pending.append(relative)
    if not pending:
        return {}
    results = transcriber([base / relative for relative in pending])
    return {relative: results.get(str(base / relative), {"error": "sem resultado"}) for relative in pending}


def prepare(base: Path = VOICES, *, tail_mode: str = "silencio", tail_ms: int | None = None, head_ms: int = HEAD_MS,
            keep_final_breath: bool = False, transcriber: importer.Transcriber | None = None, ffmpeg: str = "ffmpeg") -> dict:
    """Repetível: cópia já feita do mesmo original com as mesmas opções é reaproveitada."""
    if tail_mode not in TAIL_DEFAULT_MS:
        raise ValueError("tail_mode é «silencio» ou «seco»")
    tail_ms = TAIL_DEFAULT_MS[tail_mode] if tail_ms is None else tail_ms
    if not 0 <= tail_ms <= 2000 or not 0 <= head_ms <= 1000:
        raise ValueError("Margem fora da faixa (fim 0 a 2000 ms, começo 0 a 1000 ms)")
    base = Path(base)
    if not base.is_dir():
        raise FileNotFoundError(f"Pasta da base não existe: {base}")
    document = manifest.load(base)
    variant = variant_name(tail_mode, tail_ms, head_ms, keep_final_breath)
    noise = room_noise_dbfs(base)
    texts = script_texts(base)
    summary = {"variant": variant, "files": 0, "copied": 0, "reused": 0, "errors": [], "warnings": [], "pendingReview": 0}
    found = originals(base)
    hashes = {relative: manifest.sha256_file(base / relative) for relative, _ in found}
    transcribed = _transcribe(base, found, hashes, document, texts, transcriber) if transcriber else {}
    for relative, role in found:
        path = base / relative
        sha = hashes[relative]
        previous = document["files"].get(relative, {})
        # Outro áudio no mesmo nome é outra gravação: revisão e cópias antigas não valem para ela.
        entry = previous if previous.get("sha256") == sha else {"sha256": sha, "copies": [], "review": None}
        entry["role"] = role
        try:
            recording = analysis.read_recording(path)
            # O ganho da importação é linear e pode subir o pico acima do que se pede ao gravar.
            limit = importer.PEAK_CEILING_DBFS + 0.1 if "import" in entry else PEAK_LIMIT_DBFS
            measures, speech = inspect(recording, role, noise, limit)
        except ValueError as error:
            measures, speech = {"issues": [{"level": "erro", "code": "ilegivel", "message": str(error)}]}, None
        entry.update(measures)
        summary["files"] += 1
        text = None
        if "words" in transcribed.get(relative, {}):
            entry["whisperDraft"] = " ".join(word["text"] for word in transcribed[relative]["words"])
        elif relative in transcribed:
            entry["issues"].append({"level": "aviso", "code": "whisper-falhou",
                                    "message": f"o Whisper não leu o arquivo: {transcribed[relative]['error']}"})
        if role in WITH_TEXT:
            text_path = path.with_suffix(".txt")
            if not text_path.exists():
                draft = texts.get(relative)
                source = "roteiro"
                if draft is None and transcriber is not None:
                    draft, source = entry.get("whisperDraft"), "whisper"
                if draft:
                    text_path.write_text(draft.strip() + "\n", encoding="utf-8")
                    entry["textSource"] = source
            if text_path.exists():
                text = text_path.read_text(encoding="utf-8-sig").strip()
            heard = entry.get("whisperDraft") or entry.get("import", {}).get("heard")
            # A revisão do usuário, palavra por palavra contra o áudio, vale mais que o Whisper.
            if text and heard and manifest.text_status(entry, text) != manifest.TEXT_REVIEWED:
                if last := metrics.last_word_missing(text, heard):
                    entry["issues"].append({"level": "erro", "code": "ultima-palavra", "message":
                                            f"a última palavra («{last}») não foi ouvida, e o fim da cópia é cortado por ela; "
                                            "cópia não gerada. Ouça o fim da gravação: se a palavra não estiver inteira, "
                                            "regrave; se estiver, registre a revisão do texto e rode prepare de novo"})
                elif role == "referencia" and entry.get("whisperDraft") and metrics.tokens(heard) != metrics.tokens(text):
                    entry["issues"].append({"level": "aviso", "code": "whisper-discorda",
                                            "message": f"o Whisper ouviu: {heard}"})
            if not text:
                entry["issues"].append({"level": "erro", "code": "sem-texto",
                                        "message": "sem .txt ao lado e sem roteiro (use --whisper para rascunhar)"})
            entry["text"] = text
            entry["textStatus"] = manifest.text_status(entry, text)
            summary["pendingReview"] += entry["textStatus"] == manifest.TEXT_PENDING
        errors = [item for item in entry["issues"] if item["level"] == "erro"]
        summary["errors"] += [f"{relative}: {item['message']}" for item in errors]
        summary["warnings"] += [f"{relative}: {item['message']}" for item in entry["issues"] if item["level"] == "aviso"]
        if role in WITH_TEXT and speech is not None and not [e for e in errors if e["code"] != "sem-texto"]:
            existing = next((copy for copy in entry["copies"] if copy["variant"] == variant
                             and (base / copy["path"]).is_file()
                             and manifest.sha256_file(base / copy["path"]) == copy["sha256"]), None)
            if existing is None:
                target = _free_name(base / "preparado" / variant / relative)
                target.parent.mkdir(parents=True, exist_ok=True)
                piece, silence = cut(recording, speech, tail_mode=tail_mode, tail_ms=tail_ms, head_ms=head_ms,
                                     keep_final_breath=keep_final_breath)
                seconds = convert(piece, recording.rate, silence, target, ffmpeg)
                existing = {"variant": variant, "path": target.relative_to(base).as_posix(),
                            "sha256": manifest.sha256_file(target), "durationSeconds": seconds, "tailMode": tail_mode,
                            "tailMs": tail_ms, "headMs": head_ms, "keptFinalBreath": keep_final_breath}
                entry["copies"].append(existing)
                summary["copied"] += 1
            else:
                summary["reused"] += 1
            if text:
                # O .txt da cópia é derivado do .txt do original e acompanha as correções.
                (base / existing["path"]).with_suffix(".txt").write_text(text + "\n", encoding="utf-8")
        document["files"][relative] = entry
        manifest.save(base, document)
    document["roomNoiseDbfs"] = noise
    document["preparedAt"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    manifest.save(base, document)
    return summary


def review(base: Path, relatives: list[str], user_words: str) -> list[str]:
    """Registra que o usuário conferiu o texto, palavra por palavra, contra o áudio.

    `user_words` é o que o usuário disse, literalmente: um agente nunca preenche isto por conta própria.
    """
    if not user_words.strip():
        raise ValueError("Informe as palavras literais do usuário sobre a revisão do texto")
    base = Path(base)
    document = manifest.load(base)
    staged = []
    for relative in relatives:
        relative = Path(relative).as_posix()
        entry = document["files"].get(relative)
        text_path = (base / relative).with_suffix(".txt")
        if entry is None or not text_path.is_file():
            raise ValueError(f"Arquivo fora do manifesto ou sem texto (rode prepare antes): {relative}")
        if manifest.sha256_file(base / relative) != entry["sha256"]:
            raise ValueError(f"O áudio mudou desde o preparo (rode prepare de novo): {relative}")
        staged.append((relative, entry, text_path.read_text(encoding="utf-8-sig").strip()))
    for relative, entry, text in staged:
        entry["review"] = {"textSha256": manifest.sha256_text(text), "userWords": user_words.strip(),
                           "reviewedAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
        entry["text"], entry["textStatus"] = text, manifest.TEXT_REVIEWED
    manifest.save(base, document)
    return [relative for relative, _, _ in staged]
