"""Um trecho de música para um vídeo, com a virada (drop) da faixa no segundo em que a imagem vira."""
from __future__ import annotations

import subprocess
from pathlib import Path

from audio.analisar.volume import loudness


def trecho_com_virada(faixa: Path, drop: float, virada_s: float, duracao_s: float, saida: Path, *, alvo: float, limite: float, fade_s: float,
                      folga_s: float) -> dict:
    """`duracao_s` da faixa com o drop dela em `virada_s`, `fade_s` de saída no fim, no volume `alvo` (LUFS) com as pontas em `limite` (de 0 a 1), e
    silêncio até a duração + `folga_s`. Os quatro números são de quem chama."""
    ini = drop - virada_s
    if ini < 0:
        raise ValueError(f"o drop ({drop:.2f} s) vem antes da virada ({virada_s} s): escolha outro drop")
    saida = Path(saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    tmp = saida.with_suffix(".tmp.wav")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{ini:.3f}", "-t", f"{duracao_s:.4f}",
                    "-i", str(faixa), "-af", f"afade=t=in:d=0.02,afade=t=out:st={duracao_s - fade_s:.3f}:d={fade_s}",
                    "-ar", "48000", "-ac", "2", str(tmp)], check=True)
    ganho = alvo - loudness(tmp, "-nostats")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(tmp), "-af",
                    f"volume={ganho:.2f}dB,alimiter=limit={limite}:level=false,apad=whole_dur={duracao_s + folga_s:.3f}",
                    "-c:a", "pcm_s16le", str(saida)], check=True)
    tmp.unlink(missing_ok=True)
    return {"inicio": round(ini, 3), "fim": round(ini + duracao_s, 3), "ganho_db": round(ganho, 2), "saida": saida}
