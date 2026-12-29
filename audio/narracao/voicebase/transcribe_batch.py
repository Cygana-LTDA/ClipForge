"""Transcreve vários arquivos curtos carregando o Whisper uma vez só.

Roda dentro de `whisper_lock.py` (fila do Whisper, depois o agendador da máquina), nunca solto. As opções
são as da transcrição do pipeline (`worker/transcription/transcribe.py`): CPU, int8, beam 5, VAD e
palavras com tempo, sem condicionar no texto anterior. Os modelos vêm do cache local.

Uso: python transcribe_batch.py pedido.json resultado.json
pedido: {"model": "small", "language": "pt", "cpuThreads": 10, "files": ["a.m4a", ...]}
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    request = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    from faster_whisper import WhisperModel

    model = WhisperModel(request["model"], device="cpu", compute_type="int8", cpu_threads=request["cpuThreads"],
                         num_workers=1, local_files_only=True)
    results = {}
    for number, name in enumerate(request["files"], 1):
        print(f"transcrevendo {number}/{len(request['files'])}", flush=True)
        try:
            segments, _ = model.transcribe(name, language=request["language"], beam_size=5, vad_filter=True,
                                           word_timestamps=True, condition_on_previous_text=False)
            words = [{"text": word.word.strip(), "start": round(word.start, 3), "end": round(word.end, 3),
                      "probability": round(word.probability, 4)}
                     for segment in segments for word in segment.words or []]
            results[name] = {"words": words}
        except Exception as error:  # um arquivo ilegível (ainda gravando) não derruba os outros
            results[name] = {"error": str(error)}
    Path(argv[1]).write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
