"""O tema da IRISAC: comédia romântica de orquestra pequena, em Ré maior. PERGUNTA lá-si-ré FÁ#—mi, para no ar;
RESPOSTA sol-fá#-si DÓ#—ré, resolve. `partitura()` é a trilha de «Casa comigo?»; `tema(dur)`, o tema sozinho.
Só notas: quem toca é audio/compor/continuo.py. Nenhuma amostra e nenhuma gravação."""
from functools import partial

from audio.compor import notas
from audio.compor.notas import ac, arp, bl, pl

FICHAS=[
 {'id': 'irisac_orquestra', 'nome': 'Casa comigo?, orquestra pequena', 'resumo': 'música da IRISAC: orquestra pequena de comédia romântica, em Ré maior', 'canal': 'irisac',
  'feita_para': 'Casa comigo?', 'direitos': 'código próprio, sem amostra',
  'aprovacao': {'palavras': 'Gostei da terceira', 'data': '2026-12-23', 'onde': 'escolha entre três músicas inteiras, com as vozes'},
  'descricao': {'de': 'agente que catalogou, pela partitura e pelas notas de quem compôs; não foi ouvida',
   'genero': ['comédia romântica', 'orquestra pequena', 'trilha de cinema'],
   'clima': ['romântico', 'engraçado', 'terno', 'esperançoso'],
   'energia': {'nivel': 'média', 'muda': 'agitada na correria do começo, baixa no pedido e na noite, alta no abraço'},
   'serve_para': ['pedido, reconciliação ou encontro com humor', 'correria de loja ou escritório que acaba bem', 'história que passa do aperto para o alívio', 'história da IRISAC'],
   'evita': ['suspense ou ação', 'vídeo de tecnologia fria, sem gente', 'fundo contínuo e neutro: ela tem silêncios e viradas'],
   'trechos': [
    {'id': 'caos1', 'ouve': 'pizzicato e piano seco no contratempo, com o clarinete respondendo', 'sensacao': 'pressa engraçada', 'cena': 'loja cheia, muita coisa ao mesmo tempo'},
    {'id': 'caos2', 'ouve': 'o clarinete corre por cima do pizzicato, com toques de celesta', 'sensacao': 'a pressa aumenta', 'cena': 'o acúmulo, a trapalhada'},
    {'id': 'duvida', 'ouve': 'um acorde torto segurado pelo clarinete e pelas cordas', 'sensacao': 'estranheza', 'cena': 'alguém percebe que algo está errado'},
    {'id': 'pedido', 'ouve': 'violino com a pergunta do tema, sobre harpa e cordas', 'sensacao': 'ternura', 'cena': 'pedido, declaração'},
    {'id': 'erro', 'ouve': 'a última nota do violino desafina e cai', 'sensacao': 'vergonha cômica', 'cena': 'a declaração foi para a pessoa errada'},
    {'id': 'encanador', 'ouve': 'o tema inteiro nas cordas, com harpa e piano', 'sensacao': 'romance de cinema', 'cena': 'encontro, olhar, chegada de quem ajuda'},
    {'id': 'chegada', 'ouve': 'um acorde de harpa e cordas que para antes do fim', 'sensacao': 'expectativa interrompida', 'cena': 'a porta abre, a cena muda'},
    {'id': 'noite', 'ouve': 'piano sozinho e lento, em tom menor', 'sensacao': 'cansaço, solidão', 'cena': 'fim do dia, preocupação'},
    {'id': 'solucao1', 'ouve': 'o piano recomeça o tema e o clarinete entra', 'sensacao': 'uma ideia nasce', 'cena': 'primeira parte da solução'},
    {'id': 'solucao2', 'ouve': 'clarinete e piano conversam', 'sensacao': 'confiança', 'cena': 'a solução avança'},
    {'id': 'solucao3', 'ouve': 'piano, clarinete e cordas juntos, com brilho de celesta', 'sensacao': 'alívio que cresce', 'cena': 'tudo se organiza'},
    {'id': 'aberto', 'ouve': 'um acorde aberto de harpa, piano e cordas', 'sensacao': 'respiro', 'cena': 'passagem de tempo, porta aberta'},
    {'id': 'semanas', 'ouve': 'o tema leve no clarinete, sobre pizzicato', 'sensacao': 'rotina feliz', 'cena': 'dias depois, trabalho em ordem'},
    {'id': 'pedido2', 'ouve': 'violino baixinho, com poucas notas de harpa', 'sensacao': 'nervosismo doce', 'cena': 'o segundo pedido'},
    {'id': 'espera', 'ouve': 'uma nota do violino segurada, quase sozinha', 'sensacao': 'fôlego preso', 'cena': 'antes da resposta'},
    {'id': 'sim', 'ouve': 'violino e cordas subindo, com a harpa', 'sensacao': 'a resposta chega', 'cena': 'o sim, a virada boa'},
    {'id': 'abraco', 'ouve': 'todos: o tema nas cordas e no clarinete, com piano, harpa e celesta', 'sensacao': 'alegria cheia', 'cena': 'abraço, comemoração'},
    {'id': 'placa', 'ouve': 'o fim do tema, ainda com todos', 'sensacao': 'triunfo carinhoso', 'cena': 'revelação do nome ou do resultado'},
    {'id': 'cadencia', 'ouve': 'um acorde final de cordas, harpa e piano', 'sensacao': 'conclusão', 'cena': 'a história fecha'},
    {'id': 'piada', 'ouve': 'piano e contrabaixo baixinho', 'sensacao': 'respiro bem-humorado', 'cena': 'a piada depois do fim'},
    {'id': 'fecho', 'ouve': 'um último acorde pequeno de harpa, piano e pizzicato', 'sensacao': 'sorriso', 'cena': 'última imagem'},
   ]},
  'reuso': {'tema': 'python -m audio tema irisac_orquestra <segundos> <saida.wav>', 'conferido_s': [8, 90], 'volta': False,
   'como': 'num vídeo novo da marca, use o tema sozinho: ele entra leve, passa pelo romance e acaba com todos. Para a música acompanhar viradas, copie a partitura para a pasta da história e troque os marcos',
   'ressalva': 'de 8 a 90 s foi conferido o encaixe, por cálculo; ninguém ouviu o tema sozinho, e ele não emenda em volta: para durar mais, gere com mais segundos'},
  # sai da partitura (python -m audio medido); audio/tests/test_sons.py recusa se ficar diferente. trecho: [de, até, batidas por minuto, quem toca]
  'medido': {'duracao_s': 49.9, 'volume_lufs': -16.0, 'tom': 'Ré maior', 'bpm': [67, 203], 'instrumentos': ['celesta', 'clarinete', 'contrabaixo', 'cordas', 'harpa', 'piano', 'pizzicato', 'violino'], 'presa_a': {'planos': 15, 'falas': ['f11']}, 'tema_de_20s': {'bpm': [125, 153], 'instrumentos': ['celesta', 'clarinete', 'contrabaixo', 'cordas', 'harpa', 'piano', 'pizzicato']},
   'trechos': {
    'caos1': [0.0, 2.7, 180, ['clarinete', 'contrabaixo', 'piano', 'pizzicato']],
    'caos2': [2.7, 5.6, 203, ['celesta', 'clarinete', 'contrabaixo', 'piano', 'pizzicato']],
    'duvida': [5.6, 6.6, 124, ['clarinete', 'contrabaixo', 'cordas', 'piano']],
    'pedido': [6.6, 8.3, 106, ['cordas', 'harpa', 'violino']],
    'erro': [8.3, 9.0, 83, ['cordas', 'harpa', 'violino']],
    'encanador': [15.4, 18.8, 124, ['cordas', 'harpa', 'piano']],
    'chegada': [18.8, 19.4, 97, ['cordas', 'harpa', 'piano']],
    'noite': [19.4, 24.8, 67, ['piano']],
    'solucao1': [27.9, 30.3, 137, ['clarinete', 'contrabaixo', 'piano']],
    'solucao2': [30.3, 31.9, 155, ['clarinete', 'contrabaixo', 'piano']],
    'solucao3': [31.9, 34.2, 145, ['celesta', 'clarinete', 'contrabaixo', 'cordas', 'piano']],
    'aberto': [34.2, 34.7, 120, ['contrabaixo', 'cordas', 'harpa', 'piano']],
    'semanas': [34.7, 38.6, 153, ['celesta', 'clarinete', 'contrabaixo', 'piano', 'pizzicato']],
    'pedido2': [38.6, 39.9, 135, ['harpa', 'violino']],
    'espera': [39.9, 40.7, 80, ['harpa', 'violino']],
    'sim': [42.1, 43.2, 159, ['contrabaixo', 'cordas', 'harpa', 'piano', 'violino']],
    'abraco': [43.2, 45.0, 206, ['celesta', 'clarinete', 'contrabaixo', 'cordas', 'harpa', 'piano']],
    'placa': [45.0, 46.2, 200, ['celesta', 'clarinete', 'contrabaixo', 'cordas', 'harpa', 'piano']],
    'cadencia': [46.2, 47.1, 68, ['celesta', 'contrabaixo', 'cordas', 'harpa', 'piano']],
    'piada': [47.1, 49.0, 126, ['contrabaixo', 'piano']],
    'fecho': [49.0, 49.9, 32, ['celesta', 'contrabaixo', 'cordas', 'harpa', 'piano', 'pizzicato']],
   }}},
]

mel = partial(notas.mel, _acento=1.14, _porta=.11, _curta_liga=True, _solta=1)
Q8 = "A4:1 B4:1 D5:1 F#5:3/ E5:2"
QG = "A3:1 B3:1 D4:1 F#4:3/ E4:2"

# id, de, ate, alvo de e (s), faixa, fase do tempo forte
ESQUELETO = [
    ("caos1", pl(1), pl(3), .155, (.132, .178), 0),
    ("caos2", pl(3), pl(3, 2.95), .1475, (.13, .17), 0),
    ("duvida", pl(3, 2.95), pl(4), .16, (.1, .4), 0),
    ("pedido", pl(4), pl(5, -.22), .27, (.19, .34), 3),
    ("erro", pl(5, -.22), pl(5, .5), .27, (.1, .5), 0),
    ("encanador", pl(9), pl(11, -.62), .25, (.19, .31), 3),
    ("chegada", pl(11, -.62), pl(11), .25, (.1, .5), 0),
    ("noite", pl(11), pl(12, 1.36), .39, (.28, .47), 3),
    ("solucao1", pl(15), pl(16), .21, (.165, .265), 3),
    ("solucao2", pl(16), pl(16, 1.55), .194, (.15, .26), 0),
    ("solucao3", pl(16, 1.55), pl(16, 3.95, teto=pl(17, -.5)), .215, (.14, .28), 0),
    ("aberto", pl(16, 3.95, teto=pl(17, -.5)), pl(17), .2, (.02, 1.3), 0),
    ("semanas", pl(17), pl(19), .205, (.155, .25), 3),
    ("pedido2", pl(19), pl(20, -.75), .28, (.19, .36), 3),
    ("espera", pl(20, -.75), pl(20), .28, (.1, .5), 0),
    ("sim", pl(20, 1.45), pl(21), .189, (.13, .25), 3),
    ("abraco", pl(21), pl(22), .146, (.12, .18), 0),
    ("placa", pl(22), pl(22, 1.2), .15, (.11, .2), 0),
    ("cadencia", pl(22, 1.2), pl(23), .15, (.05, .6), 0),
    ("piada", pl(23), {"fala": "f11", "fim": .05}, .29, (.2, .38), 0),
    ("fecho", {"fala": "f11", "fim": .05}, {"fim_video": 0}, .2, (.005, 2), 0),
]
CALAM = {"erro", "noite", "espera"}


def _orquestra():
    V, CL, V1, V2, VA, VC = "violino", "clarinete", "violinos1", "violinos2", "violas", "cellos"
    H, PN, B, PV, PA, PC, CE = "harpa", "piano", "contrabaixo", "pizz_violino", "pizz_viola", "pizz_cello", "celesta"

    def passo(e, baixo, vozes, v=.5):
        """Pizzicato de comédia: baixo no tempo, três vozes conduzidas no contratempo, piano seco dobrando."""
        a, b, c = vozes.split()
        return [[B, e, 1.4, baixo, v, {}], [PC, e, 1, baixo[:-1] + str(int(baixo[-1]) + 1), round(v * .8, 3), {}],
                [PA, e + 2, 1, a, round(v * .8, 3), {}], [PA, e + 2, 1, b, round(v * .75, 3), {}], [PV, e + 2, 1, c, round(v * .85, 3), {}],
                [PN, e + 2, .45, [b, c], round(v * .72, 3), {}]]

    s = {}
    s["caos1"] = [
        bl(4, passo(0, "A1", "G3 C#4 E4", .56), mel(CL, 0, "C#5:3> D5:1", .5)),
        {"cauda": [bl(4, passo(0, "G1", "B3 D4 G4")), bl(4, passo(0, "Bb1", "Bb3 D4 G4")),
                   bl(4, passo(0, "D2", "A3 D4 F#4"), mel(CL, 0, "D5:1.2", .4)),
                   bl(4, passo(0, "D#2", "A3 B3 F#4"), mel(PN, 0, "F#4:1 A4:1 C5:1 B4:1", .34)),
                   bl(4, passo(0, "E2", "G3 B3 E4"), mel(PN, 0, "G4:1.5", .34))], "min": 1, "max": 5},
        bl(4, passo(0, "A1", "G3 C#4 E4", .58), mel(CL, 1, "A4:1> B4:1 D5:1", .62)),
    ]
    s["caos2"] = [bl(20, passo(0, "D2", "A3 D4 F#4", .62), passo(4, "E2", "G3 B3 E4", .56), passo(8, "A1", "G3 C#4 E4", .58), passo(12, "D2", "F#3 A3 D4", .56), passo(16, "D#2", "F#3 A3 B3", .64),
                     mel(CL, 0, "F#5:2> F5:1 E5:2 G5:1> F#5:1 B4:1 C#5:1> E5:1 C#5:1 D5:2 A4:1> B4:1 D5:1 F#5:1> E5:1 D5:1 B4:1", .72),
                     [[CE, 0, 1, "F#6", .44, {}], [CE, 8, 1, "C#6", .36, {}], [CE, 11, 1, "D6", .36, {}], [CE, 16, 1, "F#6", .44, {}]],
                     mel(PC, 2, "F#2:1 r:3 G2:1 r:3 C#3:1 r:3 F#2:1 r:3 B2:1", .42))]
    s["duvida"] = [bl(4, [[B, 0, "fim-0.1", "G#1", .62, {}], [PN, 0, "fim-0.1", ["G#2", "D4", "F4"], .42, {"rasga": 5}]], mel(CL, 0, "F5:fim-0.10>", .62, vib=2),
                      mel(V2, 0, "D4:fim-0.08", .40), mel(VA, 0, "B3:fim-0.08", .42), mel(VC, 0, "G#2:fim-0.08", .44))]
    s["pedido"] = [bl(3, arp(H, 0, 1, "D3 A3 F#4", .42, 5), min=0, max=2),
                   bl(6, arp(H, 0, .75, "D3 A3 D4 F#4", .44, 5), arp(H, 3, .75, "B2 F#3 A3 D4", .44, 5), mel(VC, 0, "D3:3 B2:3", .30), mel(VA, 0, "A3:3 F#3:3", .28),
                      mel(V, 0, "A4:1 B4:1 D5:1 F#5:3/", .54))]
    s["erro"] = [bl(2, ac(H, 0, "fim", "A2 G3 B3 D4", .42, rasga=45), mel(VC, 0, "A2:fim", .30, solta=.04), mel(VA, 0, "G3:fim", .28, solta=.04),
                    [[V, 0, "fim", "E5", .52, {"liga": 1, "solta": .03, "desafina": {"marco": pl(5, .3), "cents": -210}}]])]
    s["encanador"] = [bl(4, arp(H, 0, .5, "D3 F#3 A3 D4 F#4 D4 A3 F#3", .40, 4), [[PN, 0, 4, ["D2", "A2"], .30, {"rasga": 8}]], min=0, max=3),
                      bl(8, arp(H, 0, .5, "D3 A3 D4 F#4 A4 F#4", .38, 4), arp(H, 3, .5, "G2 D3 B3 D4 A4 D4", .42, 4), arp(H, 6, .5, "F#2 C#3 A3 C#4", .40, 3),
                         [[PN, 0, 3, ["D2", "D3"], .32, {}], [PN, 3, 3, ["G2", "D3"], .36, {}], [PN, 6, 2, ["F#2", "C#3"], .34, {}]],
                         mel(V1, 0, QG, .66, vib=1.1), mel(VC, 0, "D3:3 G2:3 F#2:2", .44), mel(VA, 0, "F#3:3 B3:3 A3:2", .38), mel(V2, 3, "D5:3 C#5:2", .20)),
                      bl(6, arp(H, 0, .5, "E3 B3 D4 G4 B4 G4", .42, 4), arp(H, 3, .5, "A2 E3 G3 B3 E4 G4", .44, 4), [[PN, 0, 3, ["E2", "B2"], .36, {}], [PN, 3, 3, ["A2", "G3"], .38, {}]],
                         mel(V1, 0, "G4:1 F#4:1 B3:1 C#4:3/", .72, vib=1.1), mel(VC, 0, "E2:3 A2:3", .48), mel(VA, 0, "G3:3 G3:3", .40), mel(V2, 0, "D5:3 B4:3", .22))]
    s["chegada"] = [bl(2, ac(H, 0, 5, "D3 A3 D4 F#4 A4", .42, rasga=50), [[PN, 0, 4, ["D2", "A2"], .36, {}]], mel(V1, 0, "D4:fim>", .60, solta=.35), mel(VC, 0, "D3:fim", .46, solta=.35),
                       mel(VA, 0, "F#3:fim", .38, solta=.35), mel(V2, 0, "A4:fim", .22, solta=.35))]
    s["noite"] = [bl(4, arp(PN, 0, 1, "D3 A3 D4 F4", .28, 5), min=0, max=2),
                  bl(8, mel(PN, 0, "A3:1.5 Bb3:1.5 D4:1.5 F4:3.5 E4:3", .42), [[PN, 0, 3, "D2", .30, {}], [PN, 3, 3, ["Bb2", "D3"], .26, {}], [PN, 6, 2.4, ["A2", "G3"], .26, {}]]),
                  bl(4, mel(PN, 0, "G4:1.3 F4:1.3 Bb3:1.5 C#4:fim", .37), [[PN, 0, 3, ["G2", "D3"], .24, {}], [PN, 3, "fim", "A2", .28, {}]])]
    s["solucao1"] = [bl(4, arp(PN, 0, 1, "D3 A3 B3 F#4", .32, 3), min=0, max=2),
                     bl(8, mel(PN, 0, "A4:1.2 B4:1.2 D5:1.2 F#5:3 E5:2.4", .54), [[PN, 0, 3, ["D3", "F#3"], .30, {}], [PN, 3, 3, ["G2", "D3", "B3"], .32, {}], [PN, 6, 2, ["F#2", "A3"], .30, {}],
                                                                         [B, 3, 2.6, "G1", .42, {}], [B, 6, 1.8, "F#1", .40, {}]]),
                     bl(3, mel(CL, 0, "G4:1 F#4:1 B3:1", .56), [[PN, 0, 2.8, ["E2", "B2", "D4"], .28, {}], [B, 0, 2.7, "E2", .42, {}]])]
    s["solucao2"] = [bl(8, mel(CL, 0, "C#4:3 D4:1.8", .58), [[PN, 0, 2.8, ["A2", "G3"], .30, {}], [PN, 3, 2, ["D3", "A3"], .30, {}], [B, 0, 2.6, "A1", .44, {}], [B, 3, 2.6, "D2", .44, {}]],
                        mel(PN, 5, "A4:1.2 B4:1.2 D5:1.2", .52), mel(CL, 5, "F#4:1 G4:1 B4:1", .50))]
    s["solucao3"] = [bl(11, mel(PN, 0, "F#5:3 E5:2 G5:1.2 F#5:1.2 B4:1.2 C#5:3.2", .56), mel(CL, 0, "D5:3 C#5:2 B4:1 A4:1 G4:1 E4:3", .50),
                        mel(VC, 0, "D3:3 F#2:2 E2:3 A2:3", .34), mel(VA, 0, "A3:5 B3:3 G3:3", .32), mel(V2, 0, "F#4:3 E4:2 D4:3 C#4:3", .30),
                        [[B, 0, 2.6, "D2", .46, {}], [B, 3, 1.8, "F#1", .42, {}], [B, 5, 2.6, "E2", .44, {}], [B, 8, 2.6, "A1", .48, {}],
                         [CE, 0, 1, "F#6", .36, {}], [CE, 1.4, 1, "A5", .32, {}], [CE, 2.6, 1, "B5", .32, {}], [CE, 3.8, 1, "D6", .34, {}]])]
    s["aberto"] = [bl(2, ac(H, 0, "fim+0.3", "D3 A3 D4 F#4 B4 E5 A5", .46, rasga=42), [[PN, 0, "fim+0.1", ["D2", "A2", "D5"], .40, {}], [B, 0, "fim", "D2", .48, {}]],
                      mel(VC, 0, "D3:fim", .36), mel(VA, 0, "A3:fim", .32), mel(V2, 0, "F#4:fim", .30))]
    lv = .42
    s["semanas"] = [bl(4, passo(3, "D2", "A3 B3 F#4", lv), min=0, max=2),
                    bl(8, [[B, 0, 1.4, "A1", .4, {}]], passo(3, "D2", "A3 B3 F#4", lv), passo(7, "E2", "G3 B3 E4", lv), mel(CL, 0, Q8, .46)),
                    bl(8, passo(3, "A1", "G3 C#4 E4", lv), [[B, 6, 1.5, "D2", .46, {}], [PC, 6, 1, "D3", .4, {}], [PA, 6, 1, "A3", .38, {}], [PV, 6, 1, "F#4", .4, {}], [PN, 6, 1.4, ["A3", "F#4"], .34, {}],
                                                              [CE, 6, 1, "D6", .30, {}]], mel(CL, 0, "G5:1 F#5:1 B4:1 C#5:3 D5:1.8", .46))]
    s["pedido2"] = [bl(3, [[H, 0, 3, "D3", .34, {}]], min=0, max=2),
                    bl(6, mel(V, 0, "A4:1 B4:1 D5:1 F#5:3/", .34, vib=.8), [[H, 3, 4, "D3", .36, {}], [H, 3.5, 3, "A3", .26, {}]])]
    s["espera"] = [bl(2, [[H, 0, "fim", "A2", .34, {}]], mel(V, 0, "E5:fim", .30, vib=.6, solta=.05))]
    s["sim"] = [bl(6, mel(V, 0, "G5:1 F#5:1 B4:1", .66), mel(V1, 3, "C#5:3", .66), mel(V2, 0, "D4:3 G4:3", .40), mel(VA, 0, "B3:3 C#4:3", .42), mel(VC, 0, "E2:3 A2:3", .50),
                   [[B, 0, 2.6, "E2", .5, {}], [B, 3, 2.6, "A1", .58, {}], [PN, 0, 3, ["E3", "G3", "B3"], .36, {}], [PN, 3, 3, ["A2", "G3", "C#4"], .42, {}]],
                   arp(H, 3, .3, "A3 B3 C#4 E4 F#4 A4 B4 C#5 E5 F#5", .36, 3))]
    s["abraco"] = [bl(12, mel(V1, 0, "D5:1> A4:1> B4:1 D5:1 F#5:3> E5:2 G5:1> F#5:1 B4:1", .84), mel(CL, 0, "D5:1> A4:1> B4:1 D5:1 F#5:3> E5:2 G5:1> F#5:1 B4:1", .56),
                      mel(V2, 0, "A4:1> F#4:1> G4:1 B4:1 D5:3> C#5:2 E5:1> D5:1 G4:1", .60), mel(VA, 0, "F#4:4> B3:3 A3:2 B3:3", .56), mel(VC, 0, "D3:4> G2:3 F#2:2 E2:3", .64),
                      [[B, 0, 3.6, "D2", .68, {}], [B, 4, 2.7, "G1", .64, {}], [B, 7, 1.8, "F#1", .6, {}], [B, 9, 2.7, "E2", .62, {}],
                       [PN, 0, 3.6, ["D3", "A3", "D4", "F#4"], .52, {"rasga": 6}], [PN, 4, 2.8, ["G2", "D4", "F#4"], .48, {}], [PN, 7, 2, ["F#2", "C#4", "E4"], .44, {}], [PN, 9, 2.8, ["E2", "B3", "G4"], .48, {}],
                       [CE, 4, 1, "F#6", .46, {}], [CE, 7, 1, "E6", .40, {}], [CE, 9, 1, "G6", .42, {}]], ac(H, 0, 3.8, "D3 A3 D4 F#4 A4 D5", .5, rasga=28), arp(H, 4, .5, "G3 B3 D4 F#4 A4 D5", .4, 4))]
    s["placa"] = [bl(8, mel(V1, 0, "C#5:3> D5:2 Bb4:1> E5:1 C#5:1", .84), mel(CL, 0, "C#5:3> D5:2 Bb4:1> E5:1 C#5:1", .54), mel(V2, 0, "G4:3> F#4:1 G4:2 G4:2", .58),
                     mel(VA, 0, "E4:3> A3:1 Bb3:2 C#4:2", .54), mel(VC, 0, "A2:3> D3:1 G2:2 A2:2", .64),
                     [[B, 0, 2.6, "A1", .66, {}], [B, 3, 1, "D2", .56, {}], [B, 4, 1.8, "G1", .6, {}], [B, 6, 1.8, "A1", .64, {}],
                      [PN, 0, 2.8, ["A2", "G3", "E4"], .48, {}], [PN, 4, 1.9, ["G2", "Bb3", "D4"], .46, {}], [PN, 6, 1.9, ["A2", "G3", "C#4"], .46, {}], [CE, 3, 1, "D6", .44, {}]],
                     arp(H, 4, .4, "G3 Bb3 D4 E4 G4 Bb4 C#5 E5 G5 A5", .36, 3))]
    s["cadencia"] = [bl(2, ac(H, 0, "fim+0.4", "D3 A3 D4 F#4 A4 D5 F#5", .52, rasga=34), [[PN, 0, "fim+0.1", ["D2", "A3", "D4", "F#4"], .52, {"rasga": 8}], [B, 0, "fim", "D2", .68, {}], [CE, 0, 1, "D6", .46, {}],
                                                                                                 [CE, 1.2, 1, "A6", .30, {}]],
                        mel(V1, 0, "D5:fim-0.2>", .70, solta=.3), mel(V2, 0, "F#4:fim-0.2", .54, solta=.3), mel(VA, 0, "A3:fim-0.2", .50, solta=.3), mel(VC, 0, "D3:fim-0.2", .58, solta=.3))]
    s["piada"] = [bl(4, arp(PN, 0, 1, "D3 A3 B3 F#4", .30, 5), [[PN, 0, 3.8, "D2", .30, {}], [B, 0, 3.6, "D2", .30, {}]], min=1, max=4)]
    s["fecho"] = [{"se": .5, "blocos": [bl(1, ac(H, 0, "fim+0.5", "D3 A3 D4 F#4 A4", .5, rasga=45), [[PN, 0, "fim+0.3", ["D2", "A2", "D4"], .42, {}], [B, 0, .8, "D2", .55, {}], [PV, 0, .5, "D5", .5, {}], [CE, 0, 1, "D6", .32, {}]],
                                           mel(V2, 0, "F#4:fim-0.12", .34, solta=.12), mel(VA, 0, "A3:fim-0.12", .34, solta=.12), mel(VC, 0, "D3:fim-0.12", .38, solta=.12))]},
                  {"se": 0, "blocos": [bl(1, [[B, 0, .13, "D2", .6, {}], [PC, 0, .13, "D3", .55, {}], [PV, 0, .12, "D5", .62, {}], [PA, 0, .12, "F#4", .5, {}], [PN, 0, .1, ["D3", "D4"], .4, {}]])]}]
    mesa = {V: (0, (-.8, 2.6)), CL: (-.5, (.7, 3.0)), V1: (0, (-1.9, 3.0)), V2: (-6, (-.9, 3.5)), VA: (-6.5, (1.0, 3.5)), VC: (-7, (1.9, 3.0)), H: (-6.5, (-2.4, 3.6)), PN: (-4.5, (-.2, 3.0)),
            B: (-7.5, (1.6, 3.9)), PV: (-8, (-1.6, 3.0)), PA: (-8.5, (.9, 3.4)), PC: (-8, (1.8, 3.1)), CE: (-13, (-1.6, 4.0))}
    return dict(nome="comédia romântica de orquestra pequena", canta={"caos2": ["clarinete"], "duvida": ["clarinete"], "pedido": ["violino"], "erro": ["violino"], "encanador": ["violinos1"], "solucao3": ["piano", "clarinete"], "semanas": ["clarinete"], "pedido2": ["violino"], "sim": ["violino", "violinos1"], "abraco": ["violinos1", "clarinete"], "placa": ["violinos1", "clarinete"]},
                sala=.95, ar_db=6, balanco={"*": .5}, mesa=mesa, trechos=s)


def _janela(blocos, e0, e1):
    """Recorta de um trecho as notas que começam entre e0 e e1: a versão curta, quando a cena encolhe."""
    out, pos = [], 0
    for b in blocos:
        for n in b["notas"] if b.get("min", 1) else []:
            if e0 <= pos + n[1] < e1:
                d = n[2] if isinstance(n[2], str) else min(n[2], e1 - pos - n[1])
                out.append([n[0], pos + n[1] - e0, d, *n[3:]])
        pos += b["tam"] if b.get("min", 1) else 0
    return bl(e1 - e0, out)


def _curtas(s):
    """Cena curta demais para a frase toda: a frase perde um membro inteiro em vez de correr."""
    s["solucao1"] = [{"se": 1.81, "blocos": s["solucao1"]}, {"se": 0, "blocos": [_janela(s["solucao1"], 0, 8)]}]
    b = _janela(s["solucao3"], 0, 3)
    c = _janela(s["solucao3"], 8, 11)
    s["solucao3"] = [{"se": 1.53, "blocos": s["solucao3"]}, {"se": 0, "blocos": [b, c]}]
    s["pedido2"] = [{"se": 1.13, "blocos": s["pedido2"]}, {"se": 0, "blocos": [_janela(s["pedido2"], 2, 6)]}]


def _monta(esqueleto, g, canta, trechos):
    return dict(g, motor="continuo", letra="C", canta=canta, trechos=trechos, mesa={k: {"nivel_db": v[0], "pos": list(v[1])} for k, v in g["mesa"].items()},
                esqueleto=[{"id": i, "de": a, "ate": b, "e_alvo_s": x, "e_faixa_s": list(fx), "fase": f, "cala": i in CALAM} for i, a, b, x, fx, f in esqueleto])


def partitura():
    """A trilha de «Casa comigo?», presa aos 23 planos dela e à fala f11."""
    g = _orquestra()
    _curtas(g["trechos"])
    return _monta(ESQUELETO, g, g["canta"], g["trechos"])


# o tema sozinho: leve (clarinete e pizzicato), romance (violinos e harpa) e todos (o abraço), que sempre fecha
_PARTES = {"leve": (("leve", "semanas", 16, .205, (.15, .26), 3),), "romance": (("romance", "encanador", 14, .25, (.185, .315), 3),),
           "todos": (("abraco", "abraco", 12, .146, (.115, .185), 0), ("vira", "placa", 8, .146, (.115, .185), 0))}


def _fila(dur):
    """(partes, quanto o andamento muda, segundos do acorde final): a combinação que menos mexe no andamento."""
    pares = [["leve", "todos"], ["leve", "romance", "todos"], ["romance", "todos"], ["leve", "leve", "todos"], ["leve", "todos", "romance", "todos"]]
    out = []
    for n in range(int(dur / 9) + 1):
        for v in pares:
            ps = pares[1] * n + v
            tam = sum(e * x for p in ps for _, _, e, x, _, _ in _PARTES[p])
            acorde = min(2.8, max(1.6, dur - tam))
            if dur > acorde:
                k = (dur - acorde) / tam
                out.append((max(k, 1 / k), len(ps), ps, k, acorde))
    if not out or min(out)[0] > 1.24:
        raise ValueError(f"o tema não cabe em {dur:g} s; use 8 s ou mais")
    return min(out)[2:]


def tema(dur):
    """O tema da marca num vídeo de `dur` segundos (de 8 em diante): entra leve, passa pelo romance e fecha com todos."""
    fila, k, _ = _fila(dur)
    g = _orquestra()
    esq, trechos, canta, t = [], {}, {}, 0.0
    for i, p in enumerate(fila):
        for nome, cena, e, x, faixa, fase in _PARTES[p]:
            id_ = f"{nome}{i + 1}"
            esq.append((id_, pl(1, round(t, 4)), pl(1, round(t + e * x * k, 4)), x, faixa, fase))
            trechos[id_] = [b for b in g["trechos"][cena] if b["min"]]
            canta[id_] = g["canta"][cena]
            t += e * x * k
    esq.append(("cadencia", pl(1, round(t, 4)), {"fim_video": -.9}, .15, (.05, 2), 0))
    trechos["cadencia"] = g["trechos"]["cadencia"]
    return _monta(esq, dict(g, nome="Orquestra pequena: o tema"), canta, trechos)
