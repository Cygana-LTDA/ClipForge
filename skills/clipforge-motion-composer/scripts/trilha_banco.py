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
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
VERTICAL_AD = SCRIPTS_DIR.parents[2] / "verticalad" / "scripts" / "trilha"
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


def _music():
    if str(VERTICAL_AD) not in sys.path:
        sys.path.insert(0, str(VERTICAL_AD))
    import music
    return music


def medir(mp3: Path, drop_perto: float | None = None) -> dict:
    """BPM e drop da faixa (`music.analyze` da Skill vertical-ad). Com `drop_perto`, o drop é o tempo do bumbo
    perto desse instante (±2 s) com o maior salto de graves: serve quando a faixa tem vários drops."""
    music = _music()
    import numpy as np
    m = music.analyze(mp3)
    if drop_perto is None:
        return {"bpm": float(m["bpm"]), "drop": float(m["dropAt"])}
    a = music.decode_mono(mp3)
    sr = music.AN_SR
    mag = music.stft_mag(a)
    fps = sr / music.HOP
    freqs = np.fft.rfftfreq(2048, 1 / sr)
    bpm = float(m["bpm"])
    _, fase = music.refine_tempo(music.onset_envelope(mag[:, freqs < 150]), bpm, spread=0.0)
    p = 60 / bpm
    graves = mag[:, freqs < 150].sum(1)
    tempos = fase + p * np.arange(int((drop_perto - 2 - fase) / p), int((drop_perto + 2 - fase) / p) + 1)

    def salto(b):
        i, w = int(b * fps), int(p * fps)
        return graves[i:i + 4 * w].mean() / (graves[max(i - 4 * w, 0):i].mean() + 1e-9)
    return {"bpm": bpm, "drop": float(max(tempos, key=salto))}


def quadros_virada(bpm: float, minimo_s: float = 4.0, fps: int = FPS) -> int:
    """Quadros da virada para o corte do fecho cair na batida: o menor número de batidas que cobre `minimo_s`
    (o piso da virada pela fórmula), arredondado ao quadro. Ex.: 130 BPM → 9 batidas → 125 quadros."""
    p = 60 / bpm
    batidas = math.ceil(minimo_s / p - 1e-9)
    return round(batidas * p * fps)


def _lufs(arquivo: Path) -> float:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(arquivo), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace")
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1])


def cortar(mp3: Path, drop: float, virada_s: float, duracao_s: float, saida: Path, alvo: float = ALVO_LUFS) -> dict:
    """Corta `duracao_s` com o drop da fonte em `virada_s` do vídeo, com fade de 0,8 s no fim, normaliza para
    `alvo` LUFS (limitador perto de −1 dBTP) e completa com silêncio até a duração + 0,8 s."""
    ini = drop - virada_s
    if ini < 0:
        raise ValueError(f"o drop ({drop:.2f} s) vem antes da virada ({virada_s} s): escolha outro drop")
    saida = Path(saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    tmp = saida.with_suffix(".tmp.wav")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{ini:.3f}", "-t", f"{duracao_s:.4f}",
                    "-i", str(mp3), "-af", f"afade=t=in:d=0.02,afade=t=out:st={duracao_s - FADE_S:.3f}:d={FADE_S}",
                    "-ar", "48000", "-ac", "2", str(tmp)], check=True)
    ganho = alvo - _lufs(tmp)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(tmp), "-af",
                    f"volume={ganho:.2f}dB,alimiter=limit={LIMITE}:level=false,apad=whole_dur={duracao_s + FOLGA_S:.3f}",
                    "-c:a", "pcm_s16le", str(saida)], check=True)
    tmp.unlink(missing_ok=True)
    return {"inicio": round(ini, 3), "fim": round(ini + duracao_s, 3), "ganho_db": round(ganho, 2), "saida": saida}


def abertura_fraca(wav: Path, segundos: int = 3, limite_db: float = 6.0) -> bool:
    """True se os primeiros `segundos` ficam mais de `limite_db` abaixo da mediana do resto (vídeo abre fraco)."""
    import numpy as np
    music = _music()
    a = music.decode_mono(wav)
    sr = music.AN_SR
    n = len(a) // sr
    db = np.array([20 * np.log10(np.sqrt(np.mean(a[i * sr:(i + 1) * sr] ** 2)) + 1e-9) for i in range(n)])
    return bool(db[:segundos].mean() < np.median(db[segundos:]) - limite_db)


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
            m = {"bpm": medir(mp3)["bpm"], "drop": a.drop}
        else:
            m = medir(mp3, getattr(a, "drop_perto", None))
        destino = Path(a.saida) / f"previa-{_slug(mp3.stem)}.wav" if a.cmd == "previas" else Path(a.saida)
        r = cortar(mp3, m["drop"], a.virada, a.duracao, destino)
        aviso = " ABRE FRACA: descarte" if abertura_fraca(destino) else ""
        print(f"{mp3.stem}: {m['bpm']:.1f} BPM, drop {m['drop']:.3f} s, trecho {r['inicio']}-{r['fim']} s, "
              f"ganho {r['ganho_db']:+.1f} dB, virada com {quadros_virada(m['bpm'])} quadros -> {destino.name}{aviso}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
