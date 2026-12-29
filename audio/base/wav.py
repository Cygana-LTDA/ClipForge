"""O WAV deste módulo: estéreo, 16 bits, 48 kHz, inteiro ou aos pedaços. Som de fora entra por audio/base/ffmpeg.py ou gravacao.py."""
import wave
from contextlib import contextmanager

import numpy as np

from audio.base.sinal import SR


def inteiros(x, rng=None):
    """O som em 16 bits, com dither de semente fixa. Onde ele é zero de verdade continua zero: o silêncio de uma piada
    não ganha chiado. Em pedaços, o mesmo `rng` passa de um para o outro."""
    y = x.T * 32767
    y = np.where(y == 0, 0, y + (np.random.default_rng(0) if rng is None else rng).triangular(-1, 0, 1, y.shape))
    return np.clip(np.round(y), -32768, 32767).astype("<i2")


def pronto(x):
    """O som como sairia de um WAV gravado e aberto de novo: gerado na hora ou lido do disco, a pista é a mesma."""
    return inteiros(x).T / 32768


def grava(path, x):
    """WAV novo de 16 bits; não sobrescreve."""
    grava_aos_poucos(path, lambda i, j: x[:, i:j], x.shape[1])


def grava_aos_poucos(path, le, n, passo=30 * SR):
    """O mesmo WAV sem ter o som inteiro na memória: le(i, j) devolve as amostras i a j."""
    with open(path, "xb") as f:
        escreve(f, le, n, passo)


def escreve(f, le, n, passo=30 * SR):
    """O mesmo WAV num arquivo já aberto, ou na memória."""
    rng = np.random.default_rng(0)
    with wave.open(f, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.setnframes(n)
        for a in range(0, n, passo):
            w.writeframes(inteiros(le(a, min(n, a + passo)), rng).tobytes())


@contextmanager
def _abre(path):
    try:
        w = wave.open(str(path))
    except (wave.Error, EOFError) as e:
        raise ValueError(f"{path}: não é um WAV que eu saiba ler, ou está cortado") from e
    with w:
        _confere(w, path)
        yield w


def _confere(w, path):
    if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (2, 2, SR):
        raise ValueError(f"{path}: precisa ser WAV estéreo, 16 bits, {SR} Hz")


def le(path):
    """Um WAV estéreo de 16 bits a 48 kHz, como os que `grava` faz."""
    with _abre(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2).T / 32768


@contextmanager
def aberto(path):
    """(le, n) do mesmo WAV, lido só onde se pede."""
    with _abre(path) as w:
        def trecho(i, j):
            w.setpos(i)
            return np.frombuffer(w.readframes(j - i), "<i2").reshape(-1, 2).T / 32768
        yield trecho, w.getnframes()
