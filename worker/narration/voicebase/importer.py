"""Traz as gravações de um gravador comum (Gravador do Windows: `Gravando (n).m4a`) para os nomes do roteiro.

Quem casa gravação e frase é a transcrição, não a ordem: a ordem só desempata. Repetição, frase pulada,
gravação a mais e fora de ordem são esperadas, e o que não fica claro vai para conferência.

Os arquivos de origem nunca são tocados. O que sai é uma cópia em WAV 48 kHz, 24 bits, mono, com ganho
linear e silêncio de borda completado: sem compressor, sem redução de ruído e sem som inventado. Uma origem
com perdas continua com perdas; isso fica registrado no manifesto. A saída tem o desenho de
`voices/pt-BR`, então `prepare` roda direto nela.

Só pede regravação o que o áudio prova (som cortado na borda do arquivo ou fala que não é a frase pedida,
que não casa e aparece como frase que falta) e a última palavra que ninguém ouviu, porque o corte da cópia
depende dela. Outra diferença de transcrição não prova erro de leitura.

As rodadas se somam: cada uma recebe só os arquivos novos, e o que já casou fica. Uma gravação nova da mesma
frase toma o lugar da anterior, que vai para `anteriores/`; a indicada pelo usuário (`assignments`) só sai
por outra indicação.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

import numpy as np

from . import analysis, manifest, metrics, script_gen
from ._paths import REPO, audio_post

RATE = 48_000
SOURCE_SUFFIXES = (".m4a", ".wav")
LOSSY_CODECS = ("aac", "mp3", "opus", "vorbis", "wmav2")
# Alvo do roteiro (fala entre -23 e -18 dBFS RMS). O teto de pico fica acima dos -6 do roteiro porque o
# ganho é linear e não há o que comprimir: abaixo dele a fala não chegaria à faixa.
TARGET_SPEECH_DBFS = -21.0
PEAK_CEILING_DBFS = -3.0
EDGE_SILENCE_SECONDS = 0.3
EDGE_RAMP_SECONDS = 0.005
# Uma frase só é aceita para uma gravação a partir desta semelhança; abaixo de `SURE`, é para conferir.
MATCH = 0.5
SURE = 0.85
UNSURE = 0.65
OUT_OF_ORDER_MATCH = 0.8
CLOSE = 0.05
# Corte na borda do arquivo: som contínuo, perto do nível da fala, por `CUT_WINDOW_FRAMES` de 10 ms. No fim
# ele vai até a última amostra. No começo o gravador abre com ~30 ms mudos, então o sinal é o som surgir
# já no nível da fala logo depois deles. Um clique isolado do botão de parar não é contínuo.
CUT_BELOW_SPEECH_DB = 15.0
ONSET_BELOW_SPEECH_DB = 8.0
CUT_WINDOW_FRAMES = 8
RECORDER_DEAD_SECONDS = 0.05
NEAR_EDGE_SECONDS = 0.05
DIGITAL_SILENCE_DBFS = -85.0
REFERENCE_SHORT_SECONDS = 12.0
# Leitura normal e «um pouco mais forte» têm o mesmo texto: a ordem separa e a energia confere.
STRONG_STEP_DB = 1.5
LONE_STRONG_DB = 3.0
# Vaga já preenchida em rodada anterior perde o empate para uma vazia.
FILLED_PENALTY = 0.02

Transcriber = Callable[[list[Path]], dict]


# ---------------------------------------------------------------- origem

def recording_order(path: Path) -> tuple[str, int]:
    """`Gravando.m4a` é o primeiro, depois `(2)`, `(3)`... pelo número, não pela ordem alfabética."""
    match = re.match(r"^(.*?)(?:\s*\((\d+)\))?$", path.stem)
    return match.group(1).casefold(), int(match.group(2) or 1)


def sources(folder: Path, names: list[str] | None = None) -> list[Path]:
    """A lista é fixada aqui: o que for gravado durante a importação fica para a rodada seguinte."""
    folder = Path(folder)
    if names:
        found = [folder / name for name in names]
        missing = [path.name for path in found if not path.is_file()]
        if missing:
            raise FileNotFoundError(f"Gravações não encontradas: {', '.join(missing)}")
    else:
        found = [path for path in folder.iterdir() if path.suffix.lower() in SOURCE_SUFFIXES and path.is_file()]
    if not found:
        raise ValueError(f"Nenhuma gravação .m4a ou .wav em {folder}")
    return sorted(found, key=recording_order)


def probe(path: Path, ffprobe: str = "ffprobe") -> dict:
    result = subprocess.run([ffprobe, "-v", "error", "-select_streams", "a:0", "-show_entries",
                             "stream=codec_name,sample_rate,channels,bit_rate", "-of", "json", str(path)],
                            check=True, capture_output=True, timeout=120)
    stream = json.loads(result.stdout)["streams"][0]
    codec = str(stream["codec_name"])
    return {"codec": codec, "lossy": codec in LOSSY_CODECS, "sampleRate": int(stream["sample_rate"]),
            "channels": int(stream["channels"]),
            "bitRate": int(stream["bit_rate"]) if str(stream.get("bit_rate", "")).isdigit() else None}


def decode(path: Path, ffmpeg: str = "ffmpeg") -> np.ndarray:
    """Mono 48 kHz em float, sem filtro (estéreo de um microfone só vira a média dos canais)."""
    result = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", "1",
                             "-ar", str(RATE), "-f", "f32le", "-"], check=True, capture_output=True,
                            timeout=audio_post.FFMPEG_TIMEOUT_SECONDS)
    samples = np.frombuffer(result.stdout, dtype="<f4").astype(np.float32)
    if not samples.size:
        raise ValueError(f"Sem áudio: {path.name}")
    return samples


def queue_environment() -> dict:
    """Ambiente do Whisper: só o modelo do cache local. A fila é a do whisper_lock.py, uma só por clone."""
    return {**os.environ, "HF_HUB_OFFLINE": "1", "PYTHONUTF8": "1"}


def whisper_batch(paths: list[Path], model: str = "small", language: str = "pt", cpu_threads: int = 10) -> dict:
    """Uma carga do Whisper para todos os arquivos, pela fila do Whisper e pelo agendador da máquina, que recebe
    quantos são: um lote grande não entra na fila com o tempo de um arquivo."""
    lock = REPO / "scheduler" / "whisper_lock.py"
    with tempfile.TemporaryDirectory() as folder:
        request, result = Path(folder, "pedido.json"), Path(folder, "resultado.json")
        request.write_text(json.dumps({"model": model, "language": language, "cpuThreads": cpu_threads,
                                       "files": [str(path) for path in paths]}), encoding="utf-8")
        subprocess.run([sys.executable, str(lock), "--log", "stdout", "--audios", str(len(paths)), "--model", model,
                        "--", sys.executable,
                        str(Path(__file__).with_name("transcribe_batch.py")), str(request), str(result)],
                       check=True, env=queue_environment(), stdout=sys.stderr)
        return json.loads(result.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- casamento com o roteiro

def similarity(expected: str, heard: str) -> float:
    reference, hypothesis = metrics.tokens(expected), metrics.tokens(heard)
    if not reference or not hypothesis:
        return 0.0
    return max(0.0, 1.0 - len(metrics.align(reference, hypothesis)) / max(len(reference), len(hypothesis)))


def _fit(take: dict, item: tuple[str, str | None]) -> float:
    """Semelhança de uma gravação com um item do roteiro; 0 quando não pode ser ele."""
    path, text = item
    if text is None:
        if not take["silent"]:
            return 0.0
        # O ruído de sala é longo (30 s no roteiro); uma respiração solta é curta.
        room = path.startswith("ruido-de-sala/")
        return 0.9 if room == (take["seconds"] >= 10) else 0.0
    if take["silent"]:
        return 0.0
    value = similarity(text, take["heard"])
    return value if value >= MATCH else 0.0


def assign(takes: list[dict], items: list[tuple[str, str | None]],
           filled: frozenset[int] = frozenset()) -> list[int | None]:
    """Item de cada gravação (ou None). Alinhamento em ordem, que aceita pular frase, sobrar gravação e
    repetir a mesma frase; depois, o que sobrou e é claro entra fora de ordem."""
    fits = [[_fit(take, item) for item in items] for take in takes]
    for row in fits:
        # Quem é claramente uma frase não vira outra só parecida para caber na ordem.
        top = max(row, default=0.0)
        if top >= SURE:
            row[:] = [value if value >= top - CLOSE else 0.0 for value in row]
        row[:] = [value - FILLED_PENALTY if value and index in filled else value for index, value in enumerate(row)]
    count, size = len(takes), len(items)
    best = np.full((count + 1, size + 1), -np.inf)
    best[0, 0] = 0.0
    back: dict[tuple[int, int], tuple[int, int | None]] = {}

    def offer(i: int, j: int, score: float, previous: int, item: int | None) -> None:
        if score > best[i, j] + 1e-12:
            best[i, j] = score
            back[i, j] = (previous, item)

    for i in range(count):
        for j in range(size + 1):
            if not np.isfinite(best[i, j]):
                continue
            offer(i + 1, j, best[i, j], j, None)
            # Repetir o item anterior vale um pouco menos que um item novo: as duas leituras de uma frase
            # (natural e forte) têm o mesmo texto.
            if j and fits[i][j - 1]:
                offer(i + 1, j, best[i, j] + fits[i][j - 1] - 0.46, j, j - 1)
            for k in range(j, size):
                if fits[i][k]:
                    # A pequena perda por item pulado desempata frases iguais (a âncora de cada sessão).
                    offer(i + 1, k + 1, best[i, j] + fits[i][k] - 0.45 - 0.001 * (k - j), j, k)
    result: list[int | None] = [None] * count
    j = int(np.argmax(best[count]))
    for i in range(count, 0, -1):
        previous, item = back[i, j]
        result[i - 1], j = item, previous
    filled = {item for item in result if item is not None}
    for i, item in enumerate(result):
        if item is None:
            options = [(fits[i][k], -k) for k in range(size) if k not in filled and fits[i][k] >= OUT_OF_ORDER_MATCH]
            if options:
                result[i] = -max(options)[1]
                takes[i]["outOfOrder"] = True
                filled.add(result[i])
    return result


def pick(candidates: list[dict]) -> dict:
    """Entre repetições, a última que está boa; se nenhuma está, a mais parecida (a última no empate)."""
    def whole(take: dict) -> bool:
        return not take["cut"] and not take.get("lastWordMissing")

    good = [take for take in candidates if take["fit"] >= SURE and whole(take)]
    if good:
        return good[-1]
    return max(enumerate(candidates), key=lambda pair: (whole(pair[1]), pair[1]["fit"], pair[0]))[1]


# ---------------------------------------------------------------- sinal

def gate_stats(samples: np.ndarray, rate: int) -> dict | None:
    """Quanto um filtro de ruído «come» a fala: silêncio digital dentro dela, cortes secos de som ainda
    audível e quanto sobra de som fraco (finais de palavra e consoantes fracas)."""
    try:
        found = analysis.analyze(samples, rate)
    except ValueError:
        return None
    speech = analysis.speech_level_dbfs(samples, rate)
    levels = analysis.frame_levels(samples, rate)
    inside = levels[int(found.start / analysis.HOP_SECONDS):int(found.end / analysis.HOP_SECONDS)]
    if inside.size < 10:
        return None
    silent = inside <= DIGITAL_SILENCE_DBFS
    starts = np.flatnonzero(silent[1:] & ~silent[:-1]) + 1
    # Queda de um som audível (20 a 40 ms antes) para zero: uma cauda natural desce aos poucos.
    abrupt = sum(1 for i in starts if i >= 4 and inside[i - 4:i - 1].max() > speech - 25)
    return {"digitalSilenceShare": round(float(silent.mean()), 4),
            "abruptCutsPerSecond": round(abrupt / (inside.size * analysis.HOP_SECONDS), 3),
            "weakSoundShare": round(float(((inside > speech - 35) & (inside <= speech - 15)).mean()), 4)}


def edges(samples: np.ndarray, rate: int, speech_dbfs: float) -> dict:
    """Silêncio nas pontas (o audível e o que sobra em volta da fala) e se o som está cortado nelas."""
    levels = analysis.frame_levels(samples, rate)
    audible = np.flatnonzero(levels >= analysis.SOUND_FLOOR_DBFS)
    total = samples.size / rate
    lead = float(audible[0]) * analysis.HOP_SECONDS if audible.size else total
    tail = total - min(total, (float(audible[-1]) + 1) * analysis.HOP_SECONDS) if audible.size else total
    speech = analysis.analyze(samples, rate)

    size = round(rate * analysis.HOP_SECONDS)

    def frames(piece: np.ndarray) -> np.ndarray:
        power = np.square(piece[: piece.size // size * size], dtype=np.float64).reshape(-1, size).mean(axis=1)
        return np.array([analysis.dbfs(float(value)) for value in np.sqrt(power)])

    def continuous(piece: np.ndarray) -> bool:
        return piece.size == CUT_WINDOW_FRAMES and bool(np.all(piece > speech_dbfs - CUT_BELOW_SPEECH_DB))

    # Alinhado ao fim: a sobra de menos de 10 ms fica no começo.
    closing = frames(samples[samples.size % size:])[-CUT_WINDOW_FRAMES:]
    opening = frames(samples)
    onset = np.flatnonzero(opening >= analysis.SOUND_FLOOR_DBFS)
    cut_start = False
    if onset.size and onset[0] * analysis.HOP_SECONDS <= RECORDER_DEAD_SECONDS:
        first = int(onset[0])
        cut_start = (continuous(opening[first:first + CUT_WINDOW_FRAMES])
                     and float(opening[first:first + 2].max()) > speech_dbfs - ONSET_BELOW_SPEECH_DB)
    return {"leadSeconds": round(lead, 3), "tailSeconds": round(max(0.0, tail), 3),
            "speechLeadSeconds": round(speech.start, 3), "speechTailSeconds": round(max(0.0, total - speech.end), 3),
            "cutStart": cut_start, "cutEnd": continuous(closing)}


def gain_for(speech_dbfs: float, peak_dbfs: float) -> float:
    return round(min(TARGET_SPEECH_DBFS - speech_dbfs, PEAK_CEILING_DBFS - peak_dbfs), 1)


def render(samples: np.ndarray, gain_db: float, lead_seconds: float, tail_seconds: float) -> tuple[np.ndarray, float, float]:
    """Ganho linear e silêncio digital até 0,3 s em cada ponta, com rampa de 5 ms onde o áudio é emendado."""
    out = samples.astype(np.float64) * 10 ** (gain_db / 20)
    add_start = max(0.0, EDGE_SILENCE_SECONDS - lead_seconds)
    add_end = max(0.0, EDGE_SILENCE_SECONDS - tail_seconds)
    ramp_size = min(out.size // 2, round(RATE * EDGE_RAMP_SECONDS))
    ramp = np.linspace(0.0, 1.0, ramp_size, endpoint=False)
    if add_start and ramp_size:
        out[:ramp_size] *= ramp
    if add_end and ramp_size:
        out[-ramp_size:] *= ramp[::-1]
    out = np.concatenate([np.zeros(round(RATE * add_start)), out, np.zeros(round(RATE * add_end))])
    return out.astype(np.float32), round(add_start, 3), round(add_end, 3)


def measure(samples: np.ndarray) -> dict:
    peak = analysis.dbfs(float(np.max(np.abs(samples))))
    result = {"seconds": round(samples.size / RATE, 2), "peakDbfs": round(peak, 1),
              "clippedSamples": int(np.count_nonzero(np.abs(samples) >= 0.999))}
    try:
        analysis.analyze(samples, RATE)
        speech = analysis.speech_level_dbfs(samples, RATE)
    except ValueError:
        return result | {"speechDbfs": None, "silent": True}
    return result | {"speechDbfs": round(speech, 1), "silent": speech < -50,
                     **edges(samples, RATE, speech), "gate": gate_stats(samples, RATE)}


# ---------------------------------------------------------------- veredito

def judge(path: str, text: str | None, take: dict) -> tuple[str, list[str]]:
    """«serve», «ressalva» ou «regravar», com o porquê em linguagem simples. As referências viram a voz e
    são julgadas com rigor; as amostras, com tolerância."""
    redo, care = [], []
    reference = path.startswith("referencias/")
    if take["clippedSamples"]:
        care.append("o som chega ao máximo em alguns pontos: ouça se distorceu")
    if text is None:
        return ("ressalva" if care else "serve"), care
    words = metrics.word_errors(text, take["heard"])
    if words["wordErrors"] and (reference or words["wer"] > 0.15):
        heard = "; ".join(f"«{a or 'nada'}» soou como «{b or 'nada'}»" for a, b in words["errors"][:4])
        care.append(f"a transcrição automática difere do texto ({heard}). Se você leu como está escrito, pode "
                    "ignorar; se leu diferente, corrija o .txt")
    if take.get("cutEnd"):
        redo.append("o som ainda estava saindo quando o arquivo acabou: espere meio segundo antes de parar")
    elif take.get("lastWordMissing"):
        redo.append(f"a última palavra («{take['lastWordMissing']}») não foi ouvida, e é por ela que a cópia é cortada. "
                    "Ouça o fim: se ela não estiver inteira, grave de novo; se estiver, confirme o texto na revisão "
                    "e a gravação vale")
    if take.get("cutStart"):
        # O corte do começo tira a primeira palavra ou só o ataque dela; quem separa os dois é o que se ouve.
        first = metrics.tokens(text)[0]
        if first not in metrics.tokens(take["heard"])[:3]:
            redo.append(f"a gravação começa já no meio do som e a primeira palavra («{first}») não está inteira: "
                        "espere meio segundo antes de falar")
        else:
            care.append("a gravação começa já no meio do som: pode faltar o comecinho da primeira palavra")
    if reference:
        near = [where for key, flag, where in (("speechLeadSeconds", "cutStart", "começo"),
                                                ("speechTailSeconds", "cutEnd", "fim"))
                if take.get(key, 1) < NEAR_EDGE_SECONDS and not take.get(flag)]
        if near:
            care.append(f"quase sem silêncio no {' e no '.join(near)}: completei na cópia, sem cortar fala")
        if take["seconds"] < REFERENCE_SHORT_SECONDS:
            care.append(f"referência de {take['seconds']:.0f} s (o roteiro pede 15 a 20)")
    if take["speechDbfs"] + take["gainDb"] < -26:
        care.append("ficou baixa mesmo depois do ajuste de volume (um estalo alto limitou o ganho)")
    if take.get("outOfOrder"):
        care.append("gravada fora da ordem do roteiro")
    if take["fit"] < UNSURE:
        care.append("não tenho certeza de que é esta frase: confira de ouvido")
    return ("regravar", redo + care) if redo else ("ressalva", care) if care else ("serve", [])


# ---------------------------------------------------------------- normal e forte

def strong_pairs(items: list[tuple[str, str | None]]) -> list[tuple[str, str]]:
    paths = {path for path, _ in items}
    return [(path, f"{path[:-4]}-forte.wav") for path, _ in items if f"{path[:-4]}-forte.wav" in paths]


def strength_doubts(rows: dict[str, dict], pairs: list[tuple[str, str]]) -> dict[str, str]:
    """Só levanta dúvida; nunca troca as leituras de lugar."""
    doubts: dict[str, str] = {}
    for normal, strong in pairs:
        if normal in rows and strong in rows:
            step = rows[strong]["speechDbfs"] - rows[normal]["speechDbfs"]
            if step < -STRONG_STEP_DB:
                doubts[normal] = doubts[strong] = ("a leitura tomada como normal saiu mais forte que a outra: "
                                                   "confira se estão trocadas")
            elif step < STRONG_STEP_DB:
                doubts[normal] = doubts[strong] = ("as duas leituras saíram com a mesma força: confira qual é a "
                                                   "normal e qual é a mais forte")
            continue
        # Uma leitura só: comparada às outras leituras normais do mesmo estilo.
        for path in (normal, strong):
            if path not in rows:
                continue
            others = [row["speechDbfs"] for other, row in rows.items()
                      if other != path and row["text"] and other.rsplit("/", 1)[0] == path.rsplit("/", 1)[0]
                      and not other.endswith("-forte.wav")]
            if len(others) >= 3 and rows[path]["speechDbfs"] > statistics.median(others) + LONE_STRONG_DB:
                doubts[path] = "saiu bem mais forte que as outras: confira se é a leitura «um pouco mais forte»"
    return doubts


# ---------------------------------------------------------------- importação

def _replaces(entry: dict, take: dict, verdict: str) -> bool:
    """Se a gravação `take` toma o lugar da que já está na vaga."""
    if take.get("explicit"):
        return True
    if entry["import"].get("explicit"):
        return False
    # Repetir uma rodada antiga não desfaz a regravação que veio depois.
    if take["sha256"] in (item["source"]["sha256"] for item in entry.get("previous", [])):
        return False
    return verdict != "regravar" or entry["import"].get("verdict") == "regravar"


def _retire(output: Path, relative: str, entry: dict) -> dict:
    """Guarda a gravação substituída, com o texto dela, fora das pastas que o preparo lê."""
    source = entry["source"]
    slug = re.sub(r"[^0-9a-z]+", "-", Path(source["file"]).stem.casefold()).strip("-")
    kept = f"anteriores/{relative[:-4]}--{slug}-{source['sha256'][:8]}.wav"
    (output / kept).parent.mkdir(parents=True, exist_ok=True)
    os.replace(output / relative, output / kept)
    text_path = (output / relative).with_suffix(".txt")
    if text_path.exists():
        os.replace(text_path, (output / kept).with_suffix(".txt"))
    # As cópias preparadas saem junto: no nome de sempre, a antiga seria medida no lugar da nova.
    copies = []
    for copy in entry.get("copies", []):
        path = output / copy["path"]
        if path.is_file() and manifest.sha256_file(path) == copy["sha256"]:
            moved = f"{kept[:-4]}.{copy['variant']}.wav"
            os.replace(path, output / moved)
            if path.with_suffix(".txt").exists():
                os.replace(path.with_suffix(".txt"), (output / moved).with_suffix(".txt"))
            copies.append({**copy, "path": moved})
    return {"path": kept, "sha256": entry["sha256"], "source": source, "import": entry["import"], "copies": copies}


def import_recordings(source: Path, output: Path, script_path: Path, *, files: list[str] | None = None,
                      assignments: dict[str, str] | None = None, current_reference: Path | None = None,
                      transcriber: Transcriber = whisper_batch, ffmpeg: str = "ffmpeg",
                      ffprobe: str = "ffprobe") -> dict:
    """Soma uma rodada à saída. `assignments` é {arquivo de origem: caminho do roteiro} dito pelo usuário."""
    output, script = Path(output), script_gen.load(script_path)
    items = script_gen.session_sequence(script)
    position = {path: index for index, (path, _) in enumerate(items)}
    found = sources(source, files)
    assignments = assignments or {}
    names = {path.name for path in found}
    for name, relative in assignments.items():
        if name not in names or relative not in position:
            raise ValueError(f"Indicação fora da lista ou do roteiro: {name} = {relative}")
    cache_path, report_path = output / "transcricoes.json", output / "relatorio-importacao.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    previous = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
    takes, unreadable = [], []
    for path in found:
        try:
            origin = probe(path, ffprobe)
            samples = decode(path, ffmpeg)
        except (subprocess.SubprocessError, ValueError, KeyError, IndexError):
            unreadable.append(path.name)
            continue
        takes.append({"file": path.name, "path": path, "sha256": manifest.sha256_file(path), "origin": origin,
                      **measure(samples)})
    pending = [take for take in takes if not take["silent"] and take["sha256"] not in cache]
    if pending:
        results = transcriber([take["path"] for take in pending])
        for take in pending:
            result = results.get(str(take["path"]), {"error": "sem resultado"})
            if "error" not in result:
                cache[take["sha256"]] = result["words"]
    for take in takes:
        take["heard"] = " ".join(word["text"] for word in cache.get(take["sha256"], []))
        take["cut"] = bool(take.get("cutStart") or take.get("cutEnd"))
        take["explicit"] = take["file"] in assignments
    output.mkdir(parents=True, exist_ok=True)
    manifest.write_json(cache_path, cache)

    document = manifest.load(output)
    current_shas = {take["sha256"] for take in takes}
    filled = frozenset(position[relative] for relative, entry in document["files"].items()
                       if relative in position and "source" in entry
                       and entry["source"]["sha256"] not in current_shas)
    free = [take for take in takes if not take["explicit"]]
    matches = dict(zip((take["file"] for take in free), assign(free, items, filled)))
    matches |= {name: position[relative] for name, relative in assignments.items()}
    chosen: dict[int, list[dict]] = {}
    for take in takes:
        item = matches.get(take["file"])
        if item is not None:
            text = items[item][1]
            # A indicada vale mesmo que o Whisper entenda pouco: a dúvida vai para o veredito.
            take["fit"] = similarity(text, take["heard"]) if take["explicit"] and text else _fit(take, items[item])
            take["lastWordMissing"] = metrics.last_word_missing(text, take["heard"]) if text else None
            chosen.setdefault(item, []).append(take)

    current = None
    if current_reference and Path(current_reference).is_file():
        current = gate_stats(decode(current_reference, ffmpeg), RATE)
    spoken = {index: next((take for take in candidates if take["explicit"]), None) or pick(candidates)
              for index, candidates in chosen.items()}
    gains = [gain_for(take["speechDbfs"], take["peakDbfs"]) for index, take in spoken.items() if items[index][1]]
    # Ruído de sala e respirações levam o ganho típico da fala: o ruído que o `prepare` mede é o que as frases têm.
    session_gain = round(statistics.median(gains), 1) if gains else 0.0
    rows = {row["path"]: row for row in previous.get("recordings", [])}
    refused = []
    for index in sorted(spoken):
        relative, text = items[index]
        take = spoken[index]
        take["gainDb"] = gain_for(take["speechDbfs"], take["peakDbfs"]) if text else min(session_gain, round(
            PEAK_CEILING_DBFS - take["peakDbfs"], 1))
        verdict, reasons = judge(relative, text, take)
        unused = [other["file"] for other in chosen[index] if other is not take]
        target = output / relative
        entry = document["files"].get(relative)
        if target.exists() and (entry is None or "source" not in entry
                                or manifest.sha256_file(target) != entry.get("sha256")):
            refused.append(relative)
            continue
        retired = list(entry.get("previous", [])) if entry else []
        if entry and "source" in entry and entry["source"]["sha256"] != take["sha256"]:
            if not _replaces(entry, take, verdict):
                if relative in rows:
                    rows[relative]["unusedTakes"] = sorted({*rows[relative]["unusedTakes"], take["file"], *unused})
                continue
            if target.exists():
                retired.append(_retire(output, relative, entry))
            entry = None
        explicit = take["explicit"] or bool(entry and entry["import"].get("explicit"))
        samples, added_start, added_end = render(decode(take["path"], ffmpeg), take["gainDb"],
                                                 take.get("leadSeconds", EDGE_SILENCE_SECONDS),
                                                 take.get("tailSeconds", EDGE_SILENCE_SECONDS))
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".tmp")
        analysis.write_pcm24(temporary, samples, RATE)
        os.replace(temporary, target)
        sha = manifest.sha256_file(target)
        if entry is None or entry.get("sha256") != sha:
            entry = {"sha256": sha, "copies": [], "review": None}
        entry["source"] = {"file": take["file"], "sha256": take["sha256"], **take["origin"]}
        entry["import"] = {"gainDb": take["gainDb"], "addedStartSeconds": added_start, "addedEndSeconds": added_end,
                           "heard": take["heard"], "match": round(take["fit"], 3), "verdict": verdict,
                           "gate": take.get("gate"), "explicit": explicit}
        if retired:
            entry["previous"] = retired
        entry["textSource"] = "roteiro"
        document["files"][relative] = entry
        if text:
            # O texto do roteiro é o ponto de partida; um `.txt` que o usuário já corrigiu fica.
            text_path = target.with_suffix(".txt")
            if not text_path.exists():
                text_path.write_text(text.strip() + "\n", encoding="utf-8")
        rows[relative] = {
            "path": relative, "file": take["file"], "text": text, "heard": take["heard"], "verdict": verdict,
            "reasons": reasons, "seconds": take["seconds"], "speechDbfs": take["speechDbfs"],
            "peakDbfs": take["peakDbfs"], "gainDb": take["gainDb"], "gate": take.get("gate"),
            "match": round(take["fit"], 3), "explicit": explicit, "unusedTakes": unused,
            "previousTakes": [{"file": item["source"]["file"], "path": item["path"]} for item in retired]}
    manifest.save(output, document)

    ordered = [rows[path] for path, _ in items if path in rows]
    doubts = strength_doubts({row["path"]: row for row in ordered if row["speechDbfs"] is not None},
                             strong_pairs(items))
    for row in ordered:
        # Recalculada a cada rodada: a outra leitura do par pode ter chegado agora.
        row["strengthDoubt"] = doubts.get(row["path"])
        if row["verdict"] != "regravar":
            row["verdict"] = "ressalva" if row["reasons"] or row["strengthDoubt"] else "serve"

    every = list(dict.fromkeys([*previous.get("files", []), *(path.name for path in found)]))
    used = {row["file"] for row in ordered} | {name for row in ordered for name in row["unusedTakes"]} \
        | {item["file"] for row in ordered for item in row.get("previousTakes", [])}
    unmatched = {item["file"]: item for item in previous.get("unmatched", [])}
    unmatched |= {take["file"]: {"file": take["file"], "heard": take["heard"], "seconds": take["seconds"]}
                  for take in takes if matches.get(take["file"]) is None}
    last = max((position[row["path"]] for row in ordered), default=-1)
    report = {
        "format": "clipforge.voice-import-report", "version": 1,
        "createdAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "sourceFolder": str(source), "files": every, "unreadable": unreadable,
        "recordings": ordered,
        "unmatched": [item for name, item in unmatched.items() if name not in used],
        # Só o que ficou para trás: o que vem depois da última gravação ainda não foi lido.
        "skipped": [path for index, (path, _) in enumerate(items[:last + 1]) if path not in rows],
        "refused": refused, "currentReferenceGate": current,
    }
    manifest.write_json(report_path, report)
    (output / "relatorio-importacao.md").write_text(markdown(report), encoding="utf-8")
    return report


def markdown(report: dict) -> str:
    rows = report["recordings"]
    total = {verdict: sum(row["verdict"] == verdict for row in rows) for verdict in ("serve", "ressalva", "regravar")}
    lines = ["# Importação das gravações", "",
             f"{len(report['files'])} arquivos lidos; {len(rows)} no lugar do roteiro: **{total['serve']} servem, "
             f"{total['ressalva']} servem com ressalva, {total['regravar']} para regravar**.", ""]

    def section(title: str, verdict: str) -> None:
        chosen = [row for row in rows if row["verdict"] == verdict]
        if not chosen:
            return
        lines.extend([f"## {title}", ""])
        for row in chosen:
            lines.append(f"- `{row['path']}` (era «{row['file']}»)" + (f": {row['text']}" if row["text"] else ""))
            lines.extend(f"  - {reason}" for reason in row["reasons"])
            if row.get("strengthDoubt"):
                lines.append(f"  - {row['strengthDoubt']}")
        lines.append("")

    section("Regravar", "regravar")
    section("Servem com ressalva", "ressalva")
    section("Servem", "serve")
    for title, key in (("Frases que faltam (antes da última gravada)", "skipped"),
                       ("Não deu para ler (ainda gravando?)", "unreadable"),
                       ("Não sobrescrevi (o arquivo na saída foi alterado por fora)", "refused")):
        if report[key]:
            lines.extend([f"## {title}", "", *[f"- `{name}`" for name in report[key]], ""])
    if report["unmatched"]:
        lines.extend(["## Gravações que não casaram com frase nenhuma", "",
                      *[f"- «{item['file']}» ({item['seconds']:.0f} s): {item['heard'] or 'sem fala'}"
                        for item in report["unmatched"]], ""])
    repeated = [row for row in rows if row["unusedTakes"] or row.get("previousTakes")]
    if repeated:
        lines.extend(["## Repetições e tentativas anteriores", ""])
        for row in repeated:
            notes = [f"usei «{row['file']}»" + (" (indicada por você)" if row.get("explicit") else "")]
            notes += [f"«{item['file']}» guardada em `{item['path']}`" for item in row.get("previousTakes", [])]
            if row["unusedTakes"]:
                notes.append(f"ficaram de fora {', '.join(row['unusedTakes'])}")
            lines.append(f"- `{row['path']}`: {'; '.join(notes)}")
        lines.append("")
    gates = [row["gate"] for row in rows if row["gate"] and row["text"]]
    if gates:
        def mean(key: str) -> float:
            return statistics.mean(gate[key] for gate in gates)

        current = report["currentReferenceGate"]
        lines.extend(["## Filtro de ruído (fator a comparar na medição do clone; não pede regravação)", "",
                      "| Medida, dentro da fala | Estas gravações | Referência atual |", "|---|---|---|"])
        for label, key, shown in (("Silêncio digital (som apagado)", "digitalSilenceShare", "{:.1%}"),
                                  ("Cortes secos por segundo", "abruptCutsPerSecond", "{:.2f}"),
                                  ("Som fraco (finais e consoantes)", "weakSoundShare", "{:.1%}")):
            lines.append(f"| {label} | {shown.format(mean(key))} | "
                         f"{shown.format(current[key]) if current else '-'} |")
        lines.append("")
    lines.extend(["## O que foi ajustado nas cópias", "",
                  "Volume, por ganho simples, até a faixa do roteiro, e silêncio completado nas pontas. Sem "
                  "compressor e sem redução de ruído. Os arquivos originais não foram alterados.", "",
                  "| Arquivo | Volume da fala gravada | Ganho |", "|---|---|---|"])
    lines.extend(f"| `{row['path']}` | {row['speechDbfs']} dBFS | {row['gainDb']:+.1f} dB |"
                 for row in rows if row["text"])
    return "\n".join(lines) + "\n"
