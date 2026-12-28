"""A trilha do vídeo, em volta fechada: python trilha.py som | video <mudo.mp4>. Nada é sobrescrito.
Todo som é posto num anel de 28 s: a cauda que passa do fim entra no começo. O som sai 12 ms antes do tempo da grade (ADIANTA), contado no ataque dele.
Os sons e a música moram em acervo/sons/hd.py e acervo/musicas/hd_por_dentro.py; aqui fica só onde cada um cai e a mistura."""
import os, subprocess, sys; AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [AQUI, os.path.dirname(os.path.dirname(AQUI))]
import estudio
import numpy as np
import filme_hd as F
from acervo.musicas import hd_por_dentro as M
from acervo.sons import hd as H
from som import base as B, compor as C, pista as P
from som.notas import pl

SR, N, ADIANTA = B.SR, 28 * B.SR, .012
ALVO, TETO = -14., -1.5
PLANOS = [0, 1.25, 4, 8, 12, 16, 18, 20, 22, 24, 25, 26, 28, 30]      # o 13 é vazio: o compositor apaga o fim dele, e não o da música
PECAS = ["disco", "anel", "parafusos do anel", "braco", "ima", "tampa", "parafusos da tampa"]
PESO = dict(zip(PECAS, "pesado medio leve leve medio pesado leve".split()))
FORCA = {"leve": -0.8, "medio": -0.6, "pesado": 0.0}      # dB; a tampa, a mais pesada, ganha mais 1,5
BIPE = {"Am": "E6", "G": "G6", "C": "E6", "F": "F6"}      # nota do acorde mais perto de 1.400 Hz
t_ = np.arange(N) / SR


def eventos():
    """Onde cada som cai: (segundo da grade, nome, (som, ataque), dB contra a música, quanto a música cede)."""
    r = lambda *a: np.random.default_rng(list(a)); enc = lambda i, peso, nota, ac="Am": H.encaixe_seco(r(7, i), peso, nota, BIPE[ac]); L = []
    põe = lambda t, nome, x, db, cede=0.: L.append((t, nome, x, db, cede))
    # freada: o intervalo dobra e a nota desce
    for i, (t, n) in enumerate(zip((.75, .8125, .875, .9375, 1., 1.125, 1.25, 1.5, 1.75, 2., 2.5, 3.75), "A5 G5 E5 D5 C5 A4 G4 E4 C4 C4 A3 A3".split())): põe(t, "freada", H.pio_freio(r(3, i), n, .055 + .004 * i), -5.5)
    for i, (t, n) in enumerate(((3., "E4"), (3.25, "C4"), (3.5, "A3"))): x, a = enc(20 + i, "leve", n); põe(t, "encaixe ao contrário", (x[:, ::-1].copy(), x.shape[1] / SR - a), -1.5, 2)
    põe(3.5, "vento", H.vento_camera(r(4), .9), -7)
    for i, ((a, b, c, d), n) in enumerate(zip(F.PASSOS_MOTOR, "A2 C3 E3 G3 A2 C3".split())): põe(a / 12, "motor", H.motor_puxa(r(5, i), n, (c - a) / 12), 3.0, 2.5)
    põe(8., "encaixe", enc(8, "pesado", "A3"), 2.5, 5); põe(9., "encaixe", enc(9, "medio", "C4"), 1.9, 5)
    for i, n in enumerate("E4 G4 A4".split()): põe(9.5 + .25 * i, "parafuso", H.parafuso_aperta(r(6, i), n), .5, 3)
    põe(12.75, "encaixe", enc(12, "leve", "E4"), 1.7, 4); põe(13.5, "sopro", H.ar_fino(r(13), 2.5), -13); põe(14.25, "fio", H.toque_agudo(r(14)), 1., 3)
    for i, (t, _) in enumerate(F.PULOS): põe(t, "passo do braço", H.braco_pula(r(16, i)), 0., 3)
    for i, (p, n, ac) in enumerate(zip(PECAS, M.ESCADA, M.ACORDES_P07[1:])): x = enc(i, PESO[p], n, ac); põe(18.25 + .25 * i, "encaixe", x, 2.5 + FORCA[PESO[p]] + (1.5 if p == "tampa" else 0))
    põe(21.25, "trava", H.trava_rampa(r(21)), .5, 4)
    põe(23., "queda", H.baque_queda(r(23)), 6., 6); põe(23., "raspada", H.raspa_metal(r(24)), -1.5)
    põe(24.605, "rebobina", H.rebobina(r(25)), 0., 2); põe(24., "chegada", H.acorde_chega(r(26)), 0.)
    põe(25.75, "vento", H.vento_camera(r(27), .6), -3.); põe(27.65, "vento", H.vento_camera(r(29), .5), -3.)
    for t in F.DOBRAS: põe(float(t), "2X", H.dobra_2x(r(11)), {8: -5., 10: -5., 18: 1.5, 20: 4., 12: 2., 16: 2.5, 25: 3.}.get(t, 1.), 0. if t == 18 else 3.)      # em 8 e 10 há encaixe ou parafuso junto, e ele manda
    return L


def anel(x, y, t, g):
    """Soma y em x a partir do segundo t; o que passa do fim volta pelo começo."""
    i = (int(round(t * SR)) + np.arange(y.shape[1])) % N; x[:, i] += y * g      # nenhum som passa de 28 s
def cala(x):
    """60 ms de silêncio total antes do baque."""
    b = 23. - ADIANTA - .001; return x * (1 - np.clip((t_ - (b - .065)) / .005, 0, 1) * np.clip((b - t_) / .001 + 1, 0, 1))


def giro():
    """O motor de fundo segue a velocidade da tela; no plano do motor ele cala, e no do disco fica baixo."""
    q = np.arange(0, 28, .01); k = np.array([F.passo_em(x) for x in q], float); vel = np.clip(1 - k / 8, 0, 1) * ~((q >= 4) & (q < 8)); vel[(q >= 8) & (q < 12)] *= .6
    return H.giro_motor(np.random.default_rng(28), 28, k, vel)[0]


def mistura():
    """Música, giro e efeitos, somados antes do volume final."""
    T = P.Tempos(dict(dur=30, falas=[], planos=[dict(plano=i + 1, ini=a, dur=b - a) for i, (a, b) in enumerate(zip(PLANOS, PLANOS[1:]))]))
    x, _, info = C.compor(M.partitura(fim=pl(13)), T, proc=1); print("avisos da música:", info["avisos"])
    m = np.array(x[:, :N]); m[:, :x.shape[1] - N] += x[:, N:]; ref = B.forca(m[:, 18 * SR:20 * SR])
    g = giro(); g *= 10 ** ((ref - 9.5 - B.forca(g[:, :SR])) / 20); y, cede = np.zeros((2, N)), np.zeros(N)
    for t, nome, (s, a), db, c in eventos():
        anel(y, s, t - a - ADIANTA, 10 ** ((ref + db - B.forca(s)) / 20))
        if c: q = np.mod(t_ - (t - ADIANTA) + 14, 28) - 14; cede = np.maximum(cede, c * np.clip(1 + q / .008, 0, 1) * np.clip(1 - (q - .10) / .12, 0, 1))
    h = 10 ** (-cede / 20); return m * h + g * h + y


def acaba(x):
    """No volume pedido, com o limitador vendo três voltas seguidas: o fim e o começo saem iguais aos de um laço."""
    x = cala(x); g = 1.
    for _ in range(14):
        y = B.limiter(np.tile(x * g, 3), 10 ** ((TETO - .7) / 20), release=.06)[:, N:2 * N]; g *= 10 ** ((ALVO - B.lufs(y)) / 20)
    print(f"  ganho {20 * np.log10(g):.2f} dB, LUFS {B.lufs(y):.2f}, pico real {20 * np.log10(B.true_peak(y)):.2f}, limitador até {20 * np.log10(np.abs(x * g).max() / np.abs(y).max()):.1f} dB"); return y


def novo(nome):
    a = os.path.join(AQUI, nome)
    if os.path.exists(a): raise SystemExit(f"{a} já existe; nada foi mudado")
    return a
def som(): a = novo("shiva-hd-por-dentro.wav"); B.grava(a, acaba(mistura())); print(a)
def video(mudo):
    """O mudo com a trilha; a imagem é copiada, sem codificar de novo."""
    a = novo("shiva-hd-por-dentro-com-som.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-n", "-i", mudo, "-i", os.path.join(AQUI, "shiva-hd-por-dentro.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-aac_pns", "0", "-movflags", "+faststart", a], stdin=subprocess.DEVNULL, check=True, timeout=100); print(a)


if __name__ == "__main__":
    if sys.argv[1:] == ["som"]: som()
    elif len(sys.argv) == 3 and sys.argv[1] == "video": video(sys.argv[2])
    else: raise SystemExit(__doc__)
