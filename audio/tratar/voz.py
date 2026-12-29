"""O tratamento de uma voz gravada: a limpeza e a força, em filtros do FFmpeg, e o toque de robô (a conta dele está em audio/tratar/robo.py)."""
import os
import numpy as np
from audio.base.erros import Erro
from audio.base.ffmpeg import grava_mono,le_som
from audio.tratar import robo as R
def robo(entrada,saida,dose):
    """Uma gravação com o toque de robô, do mesmo tamanho e com a mesma força."""
    if os.path.exists(saida): raise Erro(f'{saida} já existe; escolha outro nome')
    y=com_robo(le_som(entrada)[:,0],dose); grava_mono(saida,y*min(1,.95/max(np.abs(y).max(),1e-9))); print(saida); return saida
def com_robo(x,dose):
    if not 0<=dose<=1: raise Erro(f'--dose vai de 0 a 1, e veio {dose}')
    return R.robo(x,dose)


def voice_chain(sync: bool = False, rate: int = 48000) -> str:
    """The treatment of the voice bus. Two of its filters hold the sound back: afftdn two of its steps of rate // 80
    samples, and alimiter its look-ahead of 5 ms. Together, 1439 samples at 48 kHz: the voice came 30 ms after the mouth.

    `sync` (`mix.voiceSync`) gives the time back where it is lost, at any rate, and the sound is otherwise the same: silence
    after the last sample, so nothing is cut at the end, and the first samples of afftdn dropped; alimiter has its own switch.
    It is a choice because a voice that moves changes every video already made (docs/index.html#contratos)."""
    held = 2 * (rate // 80)
    before, after, limiter = (f"apad=pad_len={held},", f"atrim=start_sample={held},asetpts=PTS-STARTPTS,", ":latency=1") if sync else ("",) * 3
    return (f"{before}highpass=f=85,afftdn=nr=12:nf=-40:tn=1,{after}equalizer=f=220:t=q:w=1.0:g=-2,equalizer=f=3200:t=q:w=1.2:g=2.5,"
            "equalizer=f=9000:t=h:g=1.5,agate=threshold=0.012:ratio=2:attack=5:release=180:range=0.35,"
            f"acompressor=threshold=-20dB:ratio=3:attack=6:release=90:makeup=2,alimiter=limit=0.9:level=false{limiter}")


def loudnorm(alvo, pico, faixa=11) -> str:
    """O filtro que leva uma voz a `alvo` LUFS numa passada só, sem passar de `pico` dBTP. Serve a rascunho: a entrega usa duas passadas."""
    return f"loudnorm=I={alvo}:TP={pico}:LRA={faixa}"
