"""Trilha gerada com um clima próprio do canal, além dos três que o musicgen.py traz.

O gerador é o do anúncio (`verticalad/scripts/trilha/musicgen.py`) e não muda: este script lê um clima de um
JSON, acrescenta-o só neste processo e chama o gerador. Os três climas de fábrica dão a mesma faixa de antes.

    python trilha_clima.py meu-clima.json --duration 27 --drop-at 19.5 --cuts 19.5,24 --register
    python trilha_clima.py --modelo punchy          imprime um clima de fábrica, para copiar e mudar

O arquivo tem `name` (letras minúsculas, números e hífen), `base` (o clima de fábrica de onde vêm os campos que
faltarem), `cutRange` opcional (faixa de BPM do --cuts) e os campos que mudam, com os nomes do gerador:

    { "name": "praia", "base": "calm-tech", "bpm": 104, "key": "C", "prog": [0, 3, 4, 3], "impact": 0 }

O clima inteiro vai na linha «Gerador:» da nota de licença, para a faixa poder ser refeita. Um reajuste
(`--from-track`) dessa faixa também passa por aqui, com o mesmo JSON. Um clima próprio usa o arranjo comum
(introdução, subida, virada e final); quem não quer virada usa uma faixa autorizada do usuário.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

TRILHA = Path(__file__).resolve().parents[3] / "verticalad" / "scripts" / "trilha"
if str(TRILHA) not in sys.path:
    sys.path.insert(0, str(TRILHA))
import musicgen  # noqa: E402

BPM_MIN, BPM_MAX = 50, 200
ONDAS = ("saw", "square", "tri", "sine", "bell")
OPCOES = {"snare": ("clap", "snap", "clapsnare"), "scale": tuple(musicgen.SCALES), "bass.pattern": ("offbeat8", "octave8", "half"),
          "bass.kind": ONDAS, "pad.kind": ONDAS, "pluck.kind": ONDAS, "stabs.kind": ONDAS}


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _juntar(campo: str, base, novo):
    """`novo` sobre `base`, conferindo o tipo; objeto troca só as chaves dadas. None desliga um instrumento."""
    if isinstance(base, dict) and isinstance(novo, dict):
        estranhas = sorted(set(novo) - set(base))
        if estranhas:
            raise ValueError(f"{campo}: campo desconhecido {', '.join(estranhas)} (use {', '.join(sorted(base))})")
        return {k: _juntar(f"{campo}.{k}", v, novo[k]) if k in novo else v for k, v in base.items()}
    if isinstance(base, tuple) and isinstance(novo, list) and len(novo) == len(base) and all(map(_numero, novo)):
        return tuple(novo)
    if isinstance(base, list) and isinstance(novo, list) and novo and all(map(_numero, novo)):
        return novo
    if campo in OPCOES and novo not in OPCOES[campo]:
        raise ValueError(f"{campo}: use {', '.join(OPCOES[campo])}")
    if type(base) is type(novo) or (_numero(base) and _numero(novo)):
        return novo
    raise ValueError(f"{campo}: esperava algo como {json.dumps(base)}, veio {json.dumps(novo)}")


def ler_clima(dados: dict) -> tuple[str, dict, tuple[float, float]]:
    """(nome, clima do gerador, faixa de BPM). ValueError diz o campo e o que serve."""
    if not isinstance(dados, dict):
        raise ValueError("o clima precisa ser um objeto JSON")
    nome, base = dados.get("name"), dados.get("base")
    if not isinstance(nome, str) or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", nome):
        raise ValueError("name: use letras minúsculas, números e hífen")
    if nome in musicgen.MOODS:
        raise ValueError(f"name: {nome!r} é um clima de fábrica, que não muda; escolha outro nome")
    if base not in musicgen.MOODS:
        raise ValueError(f"base: use {', '.join(sorted(musicgen.MOODS))}")
    clima = {**musicgen.MOODS[base], "title": nome.replace("-", " ").title()}
    for campo, valor in dados.items():
        if campo in ("name", "base", "cutRange"):
            continue
        if campo not in clima:
            raise ValueError(f"campo desconhecido {campo!r} (use {', '.join(sorted(clima))}, cutRange)")
        # os instrumentos que um clima de fábrica desliga (None, False) seguem o formato do clima que os tem
        modelo = next((m[campo] for m in (clima, *musicgen.MOODS.values()) if isinstance(m[campo], dict)), clima[campo])
        desliga = campo in ("pluck", "stabs") and valor in (None, False)
        clima[campo] = None if desliga else _juntar(campo, modelo, valor)
    if clima["pluck"] is None and not clima["bell"] and not clima["stabs"]:
        raise ValueError("pluck, stabs e bell desligados: o acorde final precisa de um deles")
    if not BPM_MIN <= clima["bpm"] <= BPM_MAX:
        raise ValueError(f"bpm: de {BPM_MIN} a {BPM_MAX}")
    if len(clima["prog"]) != 4 or not all(isinstance(g, int) and 0 <= g <= 6 for g in clima["prog"]):
        raise ValueError("prog: quatro graus da escala, de 0 a 6")
    faixa = dados.get("cutRange", [clima["bpm"] * 0.8, clima["bpm"] * 1.25])
    if not isinstance(faixa, list) or len(faixa) != 2 or not all(map(_numero, faixa)) or not 0 < faixa[0] < faixa[1]:
        raise ValueError("cutRange: [menor BPM, maior BPM]")
    return nome, clima, (float(faixa[0]), float(faixa[1]))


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
    try:
        dados = json.loads(Path(argv[0]).read_text(encoding="utf-8-sig"))
        nome, clima, faixa = ler_clima(dados)
    except (OSError, ValueError) as e:
        print(f"erro: {argv[0]}: {e}", file=sys.stderr)
        return 2
    musicgen.MOODS[nome], musicgen.CUT_RANGE[nome] = clima, faixa
    musicgen.GENERATOR += f"; clima próprio {json.dumps(dados, ensure_ascii=False, separators=(',', ':'))}"
    reajuste = any(a == "--from-track" or a.startswith("--from-track=") for a in argv[1:])
    sys.argv = ["musicgen.py", *([] if reajuste else ["--mood", nome]), *argv[1:]]
    return musicgen.main()


if __name__ == "__main__":
    sys.exit(main())
