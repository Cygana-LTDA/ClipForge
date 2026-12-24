"""Chuva e trovão, da demonstração horizontal do gato. O visual dela foi aprovado; estes sons ainda não foram aprovados de ouvido:
quem usar mostra o som ao usuário antes. Som por código: som/pecas.py. Ouvir: comandos/sons.py gerar."""
import numpy as np

from som.base import SR, papel, ruido, sopro
from som.pecas import S

FICHAS=[
 {'id': 'fundo_chuva_na_rua', 'nome': 'fundo de chuva na rua', 'resumo': 'fundo de chuva aberta, com gotas perto (ainda não aprovado de ouvido)', 'cena': 'rua, temporal', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3, 'ataque': 0.0, 'dura': 8.0, 'volume_db': -13, 'soa': 'fraco', 'fundo': True},
 {'id': 'fundo_chuva_la_fora', 'nome': 'fundo de chuva lá fora', 'resumo': 'fundo de chuva abafada, de dentro de casa (ainda não aprovado de ouvido)', 'cena': 'casa em dia de chuva', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 4, 'ataque': 0.0, 'dura': 8.0, 'volume_db': -20, 'soa': 'fraco', 'fundo': True},
 {'id': 'trovao', 'nome': 'trovão', 'resumo': 'trovão longe, que rola e some (ainda não aprovado de ouvido)', 'cena': 'temporal, susto, suspense', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 11, 'ataque': 0.0, 'dura': 3.6, 'volume_db': -13, 'soa': 'médio'},
]


def _laco(x, m=SR // 2):
    """O fim some dentro do começo: a volta não tem emenda."""
    f = np.linspace(0, np.pi / 2, m)
    y = x[:, :-m].copy()
    y[:, :m] = y[:, :m] * np.sin(f) + x[:, -m:] * np.cos(f)
    return y


def _chuva(rng, lo, hi, gotas, dens):
    n = S(8.5)
    comum = ruido(rng, n, lo, hi)      # o que os dois lados ouvem igual; o resto é de cada ouvido
    return _laco(np.stack([.8 * ruido(rng, n, lo, hi) + .6 * comum + gotas * papel(rng, n, dens, lo=900, hi=5200, dureza=2.4) for _ in 'ed']) * .05), 0.0


def fundo_chuva_na_rua(rng):
    """Chuva a céu aberto: chiado largo e gotas soltas perto."""
    return _chuva(rng, 350, 7500, .10, 160)


def fundo_chuva_la_fora(rng):
    """A mesma chuva atrás da parede: só o grave passa."""
    return _chuva(rng, 120, 620, 0., 1)


def trovao(rng):
    """Um estouro grave e três rolos que chegam depois."""
    n = S(3.6)
    y = np.array([sum(g * sopro(rng, n, 45, hi, s, t, t0) for g, hi, s, t, t0 in ((1., 170, .10, 2.6, 0.), (.7, 320, .04, 1., .02), (.6, 140, .35, 2.4, .7), (.4, 220, .2, 1.6, 1.3))) for _ in 'ed'])
    return y / np.abs(y).max() * .6, 0.0
