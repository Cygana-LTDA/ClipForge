"""Trilha gerada com um clima próprio do canal: atalho do carrossel para `musicgen.py --mood-file`.

Quem lê, confere e toca o clima é o gerador do anúncio (`verticalad/scripts/trilha/musicgen.py`); os dois caminhos
dão a mesma faixa. Aqui ficam só o endereço curto e o modelo para começar.

    python trilha_clima.py meu-clima.json --duration 27 --drop-at 19.5 --cuts 19.5,24 --register
    python trilha_clima.py --modelo punchy          imprime um clima de fábrica, para copiar e mudar

O arquivo tem `name` (letras minúsculas, números e hífen), `base` (o clima de fábrica de onde vêm os campos que
faltarem), `family` opcional (o arranjo de um clima de fábrica; sem ele, o arranjo comum: introdução, subida, virada
e final), `cutRange` opcional (faixa de BPM do --cuts) e os campos que mudam, com os nomes do gerador:

    { "name": "praia", "base": "calm-tech", "bpm": 104, "key": "C", "prog": [0, 3, 4, 3], "impact": 0 }

O clima inteiro vai na linha «Gerador:» da nota de licença, para a faixa poder ser refeita. Um reajuste
(`--from-track`) dessa faixa também passa por aqui, com o mesmo JSON.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

TRILHA = Path(__file__).resolve().parents[3] / "verticalad" / "scripts" / "trilha"
if str(TRILHA) not in sys.path:
    sys.path.insert(0, str(TRILHA))
import musicgen  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) == 2 and argv[0] == "--modelo" and argv[1] in musicgen.MOODS:
        campos = {k: v for k, v in musicgen.MOODS[argv[1]].items() if k != "title"}
        print(json.dumps({"name": "meu-clima", "base": argv[1], "cutRange": musicgen.CUT_RANGE[argv[1]], **campos},
                         ensure_ascii=False, indent=1))
        return 0
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 0 if argv and argv[0] in ("-h", "--help") else 2
    if any(a == "--mood" or a.startswith("--mood=") for a in argv[1:]):
        print("erro: o clima vem do JSON; tire o --mood", file=sys.stderr)
        return 2
    sys.argv = ["musicgen.py", "--mood-file", *argv]
    return musicgen.main()


if __name__ == "__main__":
    sys.exit(main())
