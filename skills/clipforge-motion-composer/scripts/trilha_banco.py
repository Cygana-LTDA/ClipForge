"""Trilha dos carrosséis tirada do Banco de Músicas, com o drop no corte da virada (padrão de 14/12/2026).

O Leon recusou a trilha calma («não música de elevador») e depois recusou uma faixa ruim, em 14/12/2026. Ele
escolheu de ouvido entre prévias. Por isso:

1. Gere prévias de 3 a 5 faixas com energia do banco (`Clips\\Banco de Musicas\\`, eletrônica, trap, funk...),
   cada uma já cortada com a duração do vídeo, o drop no corte da virada e o volume final (−14 LUFS).
   Descarte a prévia que abre fraca (os 3 primeiros segundos mais de 6 dB abaixo do resto).
2. Mande as prévias ao Leon e espere ele escolher.
3. Corte a faixa escolhida para o vídeo e ajuste a virada para o corte do fecho também cair na batida
   (`quadros_virada`).

    python trilha_banco.py previas --virada 19 --duracao 26.1667 --saida <pasta> "<faixa 1>" "<faixa 2>" ...
    python trilha_banco.py cortar "<faixa>" --virada 19 --duracao 26.1667 --saida <arquivo.wav> [--drop 46.491 | --drop-perto 131]

Uma faixa é a pasta `Gênero\\Artista - Título` do banco (relativa a `Clips\\Banco de Musicas`) ou um caminho de MP3.
O WAV sai com silêncio até a duração + 0,8 s: a API do motion recusa a trilha com a duração exata do vídeo
(«curto demais para o trecho»). Rode com o Python do .venv do ClipForge (numpy), com ffmpeg no PATH.
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

# No fim do sys.path: nada da raiz do repositório pode vencer a biblioteca padrão.
if (_RAIZ := str(Path(__file__).resolve().parents[3])) not in sys.path:
    sys.path.append(_RAIZ)
import audio  # noqa: E402

FPS = 30
ALVO_LUFS = -14.0
FADE_S = 0.8
FOLGA_S = 0.8                 # silêncio depois do fim: a API recusa trilha com a duração exata
LIMITE = 0.89                 # alimiter, cerca de −1 dBTP


def banco() -> Path:
    import motion_base as mb
    return mb.raiz_clips() / "Banco de Musicas"


def achar_faixa(faixa: str | Path) -> Path:
    p = Path(faixa)
    if p.suffix.lower() in (".mp3", ".wav", ".m4a") and p.exists():
        return p
    pasta = p if p.is_dir() else banco() / p
    mp3s = sorted(pasta.glob("*.mp3"))
    if not mp3s:
        raise FileNotFoundError(f"nenhum MP3 em {pasta}")
    return mp3s[0]


def quadros_virada(bpm: float, minimo_s: float = 4.0, fps: int = FPS) -> int:
    """Quadros da virada para o corte do fecho cair na batida: o menor número de batidas que cobre `minimo_s`
    (o piso da virada pela fórmula), arredondado ao quadro. Ex.: 130 BPM → 9 batidas → 125 quadros."""
    p = 60 / bpm
    batidas = math.ceil(minimo_s / p - 1e-9)
    return round(batidas * p * fps)


def cortar(mp3: Path, drop: float, virada_s: float, duracao_s: float, saida: Path, alvo: float = ALVO_LUFS) -> dict:
    """Corta `duracao_s` com o drop da fonte em `virada_s` do vídeo, com fade de 0,8 s no fim, normaliza para
    `alvo` LUFS (limitador perto de −1 dBTP) e completa com silêncio até a duração + 0,8 s."""
    return audio.trecho_com_virada(mp3, drop, virada_s, duracao_s, saida, alvo=alvo, limite=LIMITE, fade_s=FADE_S, folga_s=FOLGA_S)


def _slug(nome: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", nome.lower()).strip("-")[:40]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nome in ("previas", "cortar"):
        s = sub.add_parser(nome)
        s.add_argument("faixas", nargs="+" if nome == "previas" else 1)
        s.add_argument("--virada", type=float, required=True, help="segundo do corte da virada no vídeo")
        s.add_argument("--duracao", type=float, required=True, help="duração do vídeo em segundos")
        s.add_argument("--saida", required=True, help="pasta das prévias ou arquivo WAV")
        if nome == "cortar":
            s.add_argument("--drop", type=float)
            s.add_argument("--drop-perto", type=float)
    a = ap.parse_args(argv)
    for faixa in a.faixas:
        mp3 = achar_faixa(faixa)
        if a.cmd == "cortar" and a.drop is not None:
            m = {"bpm": audio.medir(mp3)["bpm"], "drop": a.drop}
        else:
            m = audio.medir(mp3, getattr(a, "drop_perto", None))
        destino = Path(a.saida) / f"previa-{_slug(mp3.stem)}.wav" if a.cmd == "previas" else Path(a.saida)
        r = cortar(mp3, m["drop"], a.virada, a.duracao, destino)
        aviso = " ABRE FRACA: descarte" if audio.abertura_fraca(destino) else ""
        print(f"{mp3.stem}: {m['bpm']:.1f} BPM, drop {m['drop']:.3f} s, trecho {r['inicio']}-{r['fim']} s, "
              f"ganho {r['ganho_db']:+.1f} dB, virada com {quadros_virada(m['bpm'])} quadros -> {destino.name}{aviso}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
