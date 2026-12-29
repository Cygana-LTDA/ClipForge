"""O toque de robô numa gravação inteira. A conta está em audio/tratar/robo.py."""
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
