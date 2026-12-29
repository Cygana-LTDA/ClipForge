"""O tema da Cygana: filme de assalto que vira surf. Espreita em Mi menor: MI si, dó-lá#-SI | SOL— fá#-ré#-MI; na praia, o
mesmo em Sol maior. `partitura()` é a trilha de «Não pisca»; `tema(dur)`, o tema sozinho.
Só notas: quem toca é audio/compor/partitura.py. Nenhuma amostra e nenhuma gravação."""
from audio.compor.notas import ac, bat, bl, fl, linha, mel, pl, tr

FICHAS=[
 {'id': 'cygana_assalto', 'nome': 'Não pisca, assalto que vira surf', 'resumo': 'música da Cygana: filme de assalto em Mi menor que vira surf de praia', 'canal': 'cygana',
  'feita_para': 'Não pisca', 'direitos': 'código próprio, sem amostra',
  'aprovacao': {'palavras': 'B', 'data': '2026-12-24', 'onde': 'à pergunta «Qual das três músicas fica: A, B ou C?», com o vídeo mudo e os efeitos'},
  'descricao': {'de': 'agente que catalogou, pela partitura e pelas notas de quem compôs; não foi ouvida',
   'genero': ['filme de assalto', 'jazz de espião', 'surf rock'],
   'clima': ['engraçado', 'suspense', 'travesso', 'praiano'],
   'energia': {'nivel': 'média', 'muda': 'sobe na fuga e em cada entrada do surf; desce no cochilo e na ponta dos pés; fecha num acorde curto'},
   'serve_para': ['plano secreto, missão, vigia ou detetive com humor', 'virada de escritório para praia, férias ou verão', 'perseguição curta e cômica', 'história da Cygana'],
   'evita': ['drama a sério ou luto', 'cena romântica', 'fundo discreto para uma explicação longa: ela muda muito e chama atenção'],
   'trechos': [
    {'id': 'ronda', 'ouve': 'contrabaixo andando, estalo de dedos e o tema no vibrafone', 'sensacao': 'vigilância com deboche', 'cena': 'alguém de guarda, plano secreto, apresentação do vigia'},
    {'id': 'alivio', 'ouve': 'o tema em tom maior na guitarra surf', 'sensacao': 'alívio, folga', 'cena': 'fim do expediente, a tensão acaba'},
    {'id': 'rastro', 'ouve': 'contrabaixo sozinho descendo, com o vibrafone longe', 'sensacao': 'desconfiança', 'cena': 'algo sumiu, porta ou cofre aberto'},
    {'id': 'fuga', 'ouve': 'contrabaixo no dobro da pressa e golpes de trompete e trombone', 'sensacao': 'correria cômica', 'cena': 'perseguição, atraso, pânico leve'},
    {'id': 'surfe1', 'ouve': 'surf com bateria, e o tema em maior na guitarra', 'sensacao': 'festa de praia', 'cena': 'chegada à praia, férias, revelação alegre'},
    {'id': 'detetive', 'ouve': 'contrabaixo espaçado, vibrafone e uma pergunta do trompete', 'sensacao': 'investigação', 'cena': 'procurar pistas, olhar em volta'},
    {'id': 'cochilo', 'ouve': 'vibrafone em notas abertas, quase parando', 'sensacao': 'sono', 'cena': 'cochilo, tédio, tempo que não passa'},
    {'id': 'gota', 'ouve': 'contrabaixo descendo rápido e o vibrafone num toque alto', 'sensacao': 'susto pequeno', 'cena': 'alguém acorda, lembrança repentina'},
    {'id': 'surfe2', 'ouve': 'o mesmo surf, com som de alto-falante de celular', 'sensacao': 'a praia longe dali', 'cena': 'vídeo ou chamada na tela de um telefone'},
    {'id': 'mira', 'ouve': 'nota repetida no contrabaixo e o vibrafone tremendo, até calar', 'sensacao': 'tensão que sobe', 'cena': 'mira, cobiça, instante antes da frase da piada'},
    {'id': 'surfe3', 'ouve': 'o surf de novo, curto', 'sensacao': 'euforia', 'cena': 'comemorar antes da hora'},
    {'id': 'alavanca', 'ouve': 'a guitarra surf despenca na alavanca', 'sensacao': 'queda, vergonha', 'cena': 'confissão, plano que desaba'},
    {'id': 'cofre', 'ouve': 'contrabaixo e vibrafone subindo depressa', 'sensacao': 'o segredo se abre', 'cena': 'peça que encaixa, solução'},
    {'id': 'paz', 'ouve': 'o tema em maior, na guitarra surf, sobre contrabaixo e escovinha; no fim ficam contrabaixo e estalo de dedos', 'sensacao': 'tudo resolvido', 'cena': 'depois do conserto, férias merecidas'},
    {'id': 'segura', 'ouve': 'uma nota longa do contrabaixo e o vibrafone suspenso', 'sensacao': 'espera', 'cena': 'pausa antes da última piada'},
    {'id': 'ponta_dos_pes', 'ouve': 'passos do contrabaixo, um a um, dobrados no vibrafone', 'sensacao': 'espreita', 'cena': 'alguém tenta pegar algo sem ser visto'},
    {'id': 'agarra', 'ouve': 'golpe de trompete e trombone, e o contrabaixo volta a vigiar', 'sensacao': 'flagrante', 'cena': 'alguém é pego'},
    {'id': 'tema_final', 'ouve': 'o tema fecha no vibrafone com a guitarra surf', 'sensacao': 'missão cumprida', 'cena': 'despedida, assinatura'},
    {'id': 'acorde', 'ouve': 'um acorde de guitarra surf, vibrafone e trompete, que morre sozinho', 'sensacao': 'ponto final de agente secreto', 'cena': 'última imagem, logotipo'},
   ]},
  'reuso': {'tema': 'python -m audio tema cygana_assalto <segundos> <saida.wav>', 'conferido_s': [8, 90], 'volta': False,
   'como': 'num vídeo novo da marca, use o tema sozinho: ele alterna o assalto em menor e o surf em maior, e acaba no acorde. Para a música acompanhar viradas, copie a partitura para a pasta da história e troque os marcos',
   'ressalva': 'de 8 a 90 s foi conferido o encaixe, por cálculo; ninguém ouviu o tema sozinho, e ele não emenda em volta: para durar mais, gere com mais segundos'},
  # sai da partitura (python -m audio medido); audio/tests/test_sons.py recusa se ficar diferente. trecho: [de, até, batidas por minuto, quem toca]
  'medido': {'duracao_s': 49.9, 'volume_lufs': -16.0, 'tom': 'Mi menor', 'bpm': [112, 231], 'instrumentos': ['bateria com escovinha', 'bumbo', 'caixa', 'contrabaixo', 'estalo de dedos', 'guitarra surf', 'prato', 'trombone com surdina', 'trompete com surdina', 'vibrafone'], 'presa_a': {'planos': 18, 'falas': ['f10', 'f11']}, 'tema_de_20s': {'bpm': [117, 160], 'instrumentos': ['bateria com escovinha', 'bumbo', 'caixa', 'contrabaixo', 'estalo de dedos', 'guitarra surf', 'prato', 'trompete com surdina', 'vibrafone']},
   'trechos': {
    'ronda': [0.0, 6.8, 124, ['bateria com escovinha', 'contrabaixo', 'estalo de dedos', 'prato', 'trompete com surdina', 'vibrafone']],
    'alivio': [6.8, 9.1, 120, ['bateria com escovinha', 'contrabaixo', 'guitarra surf', 'prato', 'vibrafone']],
    'rastro': [9.7, 12.0, 120, ['contrabaixo', 'estalo de dedos', 'vibrafone']],
    'fuga': [12.0, 14.5, 231, ['bateria com escovinha', 'contrabaixo', 'prato', 'trombone com surdina', 'trompete com surdina', 'vibrafone']],
    'surfe1': [14.5, 17.5, 164, ['bumbo', 'caixa', 'contrabaixo', 'guitarra surf', 'prato']],
    'detetive': [17.5, 20.0, 120, ['bateria com escovinha', 'contrabaixo', 'estalo de dedos', 'trompete com surdina', 'vibrafone']],
    'cochilo': [20.0, 21.3, 97, ['bateria com escovinha', 'contrabaixo', 'vibrafone']],
    'gota': [21.3, 22.4, 188, ['contrabaixo', 'estalo de dedos', 'prato', 'vibrafone']],
    'surfe2': [22.4, 24.6, 164, ['bumbo', 'caixa', 'contrabaixo', 'guitarra surf', 'prato']],
    'mira': [24.6, 25.6, 158, ['bateria com escovinha', 'contrabaixo', 'trombone com surdina', 'vibrafone']],
    'surfe3': [26.5, 27.5, 164, ['bumbo', 'caixa', 'contrabaixo', 'guitarra surf', 'prato']],
    'alavanca': [27.5, 28.1, None, ['bumbo', 'guitarra surf', 'prato']],
    'cofre': [35.3, 36.4, 261, ['contrabaixo', 'prato', 'vibrafone']],
    'paz': [36.4, 40.8, 122, ['bateria com escovinha', 'contrabaixo', 'estalo de dedos', 'guitarra surf', 'prato', 'vibrafone']],
    'segura': [40.8, 42.8, None, ['contrabaixo', 'vibrafone']],
    'ponta_dos_pes': [42.8, 43.8, 295, ['contrabaixo', 'vibrafone']],
    'agarra': [43.8, 45.9, 112, ['bumbo', 'contrabaixo', 'estalo de dedos', 'trombone com surdina', 'trompete com surdina', 'vibrafone']],
    'tema_final': [45.9, 48.2, 117, ['bateria com escovinha', 'contrabaixo', 'estalo de dedos', 'guitarra surf', 'prato', 'vibrafone']],
    'acorde': [48.2, 49.9, None, ['contrabaixo', 'guitarra surf', 'prato', 'trompete com surdina', 'vibrafone']],
   }}},
]

SEIS = pl(4, .35, quadro=1)           # o ponteiro bate seis horas
CLIC = pl(5, .2, quadro=1)            # a palavra na tela preta
ENCAIXE = pl(17, .7, quadro=1)        # a vírgula entra e a linha acende
AGARRA = pl(21, .98, quadro=1)        # a mão fecha no dedo
GOTA = pl(10, 1.28, quadro=1)         # a gota acorda o olho
CONFESSA = fl(11, .5)
FECHA = pl(22, 2.3)                   # o olho fechou; a tela fecha logo depois
FIM = {"fim_video": 0}

# desenho de cada batida: letra -> (golpe, peso)
ESC = {"x": ("toca", 1), "o": ("toca", .5), "g": ("gira", 1)}
EST = {"x": ("junto", 1), "o": ("junto", .6)}
PRA = {"x": ("conduz", 1), "o": ("conduz", .55), "f": ("fecha", 1), "B": ("bate", 1)}
TB = ["E5:2. B4:2. C5:1 A#4:1 B4:2", "G4:3> F#4:1 D#4:2. E4:2"]
TG = ["G4:2> D4:2> E4:1 C#4:1 D4:2>", "B4:3> A4:1 F#4:2> G4:2"]


def anda(notas, f=.66, e0=0):
    return linha("baixo", e0, 2, notas, f, 1.75)


def surfe(i):
    """Compasso i do surf: 8 colcheias retas."""
    t, q = [("G2", "G3 B3 D4"), ("D2", "A3 D4 F#4")][i]
    return (linha("baixo", 0, 1, " ".join([t] * 6 + ["B2", "A2"] if i == 0 else [t] * 4 + ["G2"] * 4), .6, .8) + [n for e in (2, 6) for n in ac("surf2", e, 1.7, q, .55, rasga=9)]
            + bat("bumbo", "x..xx...", {"x": ("", 1)}, .8) + bat("caixa", ["..x...x.", "..x..xxx"][i], {"x": ("", 1)}, .62) + bat("prato", "xoxoxoxo", PRA, .5))


def tema_surfe(i):
    m = mel("surf", 0, TG[i], .8)
    if i == 1:
        m[-1] = ["surf", 6, 1.95, "G4", .8, {"palheta": .068}]
    return m


SURFE = [bl(8, surfe(i), tema_surfe(i)) for i in (0, 1)]


def _vib(e, d, n, f, **k):
    return ac("vibrafone", e, d, n, f, **k)


def _ronda():
    """O tema em Mi menor: entrada, pergunta, resposta e uma subida que estica."""
    return [
        bl(8, anda("E2 G2 A2 A#2", .72), bat("estalo", "..x...x.", EST, .85), bat("prato", "..f...f.", PRA, .4)),
        bl(8, anda("B2 A2 G2 F#2"), mel("vibrafone", 0, TB[0], .74), bat("estalo", "..x...x.", EST, .8), bat("prato", "..f...f.", PRA, .45), bat("escova", "g...g...", ESC, .6)),
        bl(8, anda("E2 G2 F#2 D#2"), mel("vibrafone", 0, TB[1], .74), mel("trompete", 0, TB[1], .34), bat("estalo", "..x...x.", EST, .8), bat("prato", "..f...f.", PRA, .45), bat("escova", "g...g...", ESC, .6)),
        {"tam": 2, "min": 1, "max": 5, "cauda": [bl(2, anda(n, .6 + .05 * i), bat("estalo", "x.", EST, .55 + .08 * i), bat("escova", "oo", ESC, .5 + .06 * i), _vib(0, .8, v, .42 + .06 * i), _vib(1, .8, w, .36 + .06 * i))
                                                 for i, (n, v, w) in enumerate((("B2", "B4", "C5"), ("C3", "C5", "C#5"), ("C#3", "C#5", "D5"), ("D3", "D5", "D#5"), ("D#3", "D#5 A5", "D#5 A5")))]},
    ]


def _fecho():
    return bl(8, anda("E2 G2 F#2 B1", .66), mel("vibrafone", 0, "G4:3> F#4:1 D#4:2. F#4:2", .74), mel("surf", 0, "G4:3> F#4:1 D#4:2 F#4:2", .5), bat("estalo", "..x...x.", EST, .8), bat("escova", "g...g...", ESC, .6), bat("prato", "x.oxx.ox", PRA, .4))


def _acorde():
    return bl(1, ac("surf", 0, .95, "E3 B3 G4 B4 D#5 F#5", .72, rasga=24), [["baixo", 0, 1.2, "E2", .7, {}], ["prato", 0, 1.6, "conduz", .32, {}], ["trompete", 0, .75, "D#5", .22, {}]], _vib(.0, 1.05, "G4 B4 D#5 F#5", .5, rasga=16))


MESA = dict(baixo=dict(pos=[0, 1.3], nivel_db=-1, difuso=.12, ar=2), vibrafone=dict(pos=[-.6, 1.6], nivel_db=0, ar=7), estalo=dict(pos=[.6, 1.5], nivel_db=-7, ar=3), escova=dict(pos=[.35, 1.9], nivel_db=-7),
                  prato=dict(pos=[.75, 2.0], nivel_db=-7.5, ar=2), trompete=dict(pos=[.5, 2.0], nivel_db=-4, ar=4), trombone=dict(pos=[.8, 2.2], nivel_db=-6), surf=dict(pos=[-.25, 1.2], nivel_db=0, mola=.38, ar=5),
                  surf2=dict(pos=[.7, 1.6], nivel_db=-7, mola=.5, ar=2), bumbo=dict(pos=[0, 1.8], nivel_db=-5), caixa=dict(pos=[.1, 1.9], nivel_db=-6, ar=2))


def partitura():
    """A trilha de «Não pisca», presa aos 22 planos dela e às falas f10 e f11."""
    alivio = [bl(8, anda("G2 . D2 .", .6), _vib(0, 7, "F#4 A4 B4 E5", .52, rasga=22), mel("surf", 0, "G4:2 D4:2 E4:1 C#4:1 D4:4", .7), bat("escova", "g.x.g.x.", ESC, .6), bat("prato", "x..ox..o", PRA, .4)),
              bl(8, anda("C2 . G2 .", .6), _vib(0, 7, "E4 G4 B4 D5", .5, rasga=22), mel("surf", 2, "B4:3 A4:1 F#4:2", .7), bat("escova", "g.x.g.x.", ESC, .6), bat("prato", "x..ox..o", PRA, .4))]
    corre = lambda a, v: bl(8, linha("baixo", 0, 1, a, .68, .9), bat("prato", "x.oox.oo", PRA, .5), bat("escova", "o.xoo.xo", ESC, .7), v)
    golpe = lambda e, f, n=("G4", "B4", "D#5"), d=.9: [["trompete", e, d, n[2], f, {}], ["trombone", e, d, n[0], f, {}], *_vib(e, d, n[1] + " " + n[2], f * .7)]
    paz = [bl(8, anda("E2 . B1 .", .62), _vib(1, 2.4, "G#4 B4 D#5", .42, ate=pl(19)), _vib(5, 2, "G#4 C#5 D#5", .38, ate=pl(19)), mel("surf", 0, "E4:2> B3:2 C#4:1 A#3:1 B3:2", .7, ate=pl(19)),
              bat("escova", "g.x.g.x.", ESC, .6, ), bat("prato", "x.oxx.ox", PRA, .4)),
           bl(8, anda("C#2 . F#2 B1", .62), _vib(1, 2.4, "E4 G#4 B4", .42, ate=pl(19)), mel("surf", 0, "G#4:3> F#4:1 D#4:2 E4:2", .7, ate=pl(19)), bat("escova", "g.x.g.x.", ESC, .6), bat("prato", "x.oxx.ox", PRA, .4)),
           bl(2, anda("B1", .6), min=1, max=5)]
    for b in paz:      # no plano 19 sobram o baixo e os estalos
        for n in b["notas"]:
            if n[0] in ("escova", "prato"):
                n[5]["ate"] = pl(19)
        b["notas"] += [["estalo", e, .5, "junto", .8, {"de": pl(19)}] for e in ((2, 6) if b["tam"] == 8 else (0,))]
    t = [
        tr("ronda", "a ronda do vigia: baixo andando, estalos e o tema no vibrafone", pl(1), SEIS, "ajusta", _ronda(), e_s=.25, faixa=[.215, .295], balanco=.63, tom="Mi menor", canta=["vibrafone"]),
        tr("alivio", "acabou o turno: o tema vira maior", SEIS, CLIC, "corta", alivio, "seco", e_s=.25, balanco=.63, tom="Sol maior", canta=["surf"]),
        tr("rastro", "o cofre aberto: o baixo desce sozinho", pl(6), pl(7), "corta", [bl(10, [["baixo", 0, 3.6, "E2", .8, {}], ["baixo", 4, 1.6, "D#2", .62, {}], ["baixo", 6, 3.5, "D2", .7, {}]], _vib(2, 1.6, "E4 B4", .36), _vib(5, 4, "F4 B4", .48), bat("estalo", "..x...x.x.", EST, .7))],
           e_s=.25, balanco=.63, tom="Mi menor"),
        tr("fuga", "a fuga: tudo no dobro da pressa", pl(7), pl(8), "corta",
           [corre("E2 G2 A2 A#2 B2 A#2 A2 G2", golpe(0, .85) + golpe(3, .6)), corre("E2 G2 A2 A#2 B2 C3 C#3 D3", mel("vibrafone", 0, TB[0], .7) + golpe(7, .55)), corre("D#3 D3 C#3 C3 B2 A#2 A2 G2", mel("vibrafone", 0, TB[1], .7) + golpe(5, .7))],
           "seco", e_s=.13, balanco=.58, pulso_e=2, tom="Mi menor", canta=["vibrafone"]),
        tr("surfe1", "a praia: surf com o tema do assalto em maior", pl(8), pl(9), "corta", SURFE, "seco", e_s=.183, tom="Sol maior", canta=["surf"]),
        tr("detetive", "o olho procura pistas", pl(9), pl(10), "corta", [bl(10, [["baixo", 0, 3.6, "E2", .72, {}], ["baixo", 4, 1.7, "D2", .6, {}], ["baixo", 6, 3.6, "C#2", .66, {}]], mel("vibrafone", 0, "E5:2. B4:2. C5:1 A#4:1 B4:4", .55),
                                                                                [["trompete", 7, 2.6, "F4", .55, {"wah": 1}]], bat("escova", "g...g...g.", ESC, .6), bat("estalo", "..o...o...", EST, .6))], e_s=.25, balanco=.63, tom="Mi menor"),
        tr("cochilo", "a banda cochila junto", pl(10), GOTA, "corta", [bl(8, [["baixo", 0, 3, "E2", .5, {}]], linha("vibrafone", 0, 1, "G4 B4 D5 F#5 D5 B4 G4 E4", .36, 3), bat("escova", "g...g...", ESC, .4))], e_s=.31, tom="Mi menor"),
        tr("gota", "a gota acorda a banda", GOTA, pl(11), "corta", [bl(8, linha("baixo", 0, 1, "E3 D3 B2 A#2 A2 G2 E2 .", .7, .9), _vib(0, .6, "F#5 B5", .72), bat("estalo", "x.x.x.x.", EST, .7), bat("prato", "o.o.o.o.", PRA, .5))], "seco", e_s=.16, balanco=.6, tom="Mi menor"),
        tr("surfe2", "o surf dentro do telefone", pl(11), pl(12), "corta", SURFE[::-1], "seco", e_s=.183, tom="Sol maior", efeito="celular", canta=["surf"]),
        tr("mira", "o olho mira a boia; tudo cala no «minha»", pl(12), fl(10, .62), "corta", [bl(8, linha("baixo", 0, 1, "E2 E2 E2 E2 E2 E2 E2 E2", .5, .7), linha("vibrafone", 0, .5, "B4 C5 " * 8, .34, .7), [["trombone", 0, 7.5, "E3", .30, {}]], bat("escova", "oooooooo", ESC, .5))],
           "seco", e_s=.19, tom="Mi menor"),
        tr("surfe3", "o surf até a confissão", pl(13), CONFESSA, "corta", SURFE, e_s=.183, tom="Sol maior", canta=["surf"]),
        tr("alavanca", "a guitarra despenca na alavanca", CONFESSA, fl(11, .5, .62), "livre", [bl(1, [["surf", 0, .6, "F#4", .9, {"mergulha": -17}], ["bumbo", 0, .3, "", .8, {}], ["prato", 0, .1, "fecha", .6, {}]])], "sala", morre=pl(14, -.03), tom="nenhum"),
        tr("cofre", "o segredo do cofre: a vírgula encaixa", ENCAIXE, pl(18), "corta", [bl(12, [["baixo", 0, 9, "E2", .72, {}], ["prato", 0, 1, "conduz", .5, {}]], linha("vibrafone", 0, 1, "E4 G#4 B4 D#5 F#5 G#5 B5 D#6 F#5 G#5 B5 E6", .55, 9))], e_s=.115, tom="Mi maior"),
        tr("paz", "assalto de férias: o tema em maior; no plano 19 ficam baixo e estalos", pl(18), pl(20), "ajusta", paz, e_s=.238, faixa=[.20, .275], balanco=.62, tom="Mi maior", canta=["surf"]),
        tr("segura", "o baixo segura uma nota", pl(20), pl(21), "livre", [bl(1, [["baixo", 0, 1.7, "B1", .7, {}]], _vib(.0, 1.8, "A4 D#5", .34))], "sala", tom="Si (dominante)"),
        tr("ponta_dos_pes", "o baixo na ponta dos pés", pl(21), AGARRA, "ajusta",
           [{"tam": 1, "min": 3, "max": 8, "cauda": [bl(1, [["baixo", 0, .45, n, .42 + .04 * i, {}]], _vib(0, .4, v, .26 + .04 * i)) for i, (n, v) in enumerate((("G2", "G4"), ("G#2", "G#4"), ("A2", "A4"), ("A#2", "A#4"), ("B2", "B4"), ("C3", "C5"), ("C#3", "C#5"), ("D3", "D5")))]}],
           e_s=.2, faixa=[.13, .30], pulso_e=1, tom="Mi menor"),
        tr("agarra", "metais no agarrão, e o vigia segue de guarda", AGARRA, pl(22), "ajusta",
           [bl(4, golpe(0, .95, ("G4", "C#5", "E5"), .7), [["baixo", 0, 1.8, "E2", .95, {}], ["bumbo", 0, .3, "", .7, {}]], bat("estalo", "x.x.", EST, .9)),
            bl(2, anda("G2", .5), bat("estalo", "o.", EST, .7), min=1, max=6)], e_s=.25, faixa=[.19, .30], balanco=.6, tom="Mi menor"),
        tr("tema_final", "o tema fecha", pl(22), FECHA, "ajusta",
           [bl(1, [["baixo", 0, .9, "B1", .55, {}]], _vib(0, .8, "D#5", .4), min=0, max=5),
            _fecho()],
           e_s=.25, faixa=[.20, .295], balanco=.62, tom="Mi menor", canta=["vibrafone"]),
        tr("acorde", "o acorde do agente secreto sobre a piscada", FECHA, FIM, "livre",
           [_acorde()], "sala", tom="Mi menor com sétima maior"),
    ]
    return dict(motor="trechos", letra="B", nome="Filme de assalto que acaba em surf", sala=.46, tema_db=3, trechos=t, acentos=[
        [pl(1), "baixo e estalos"], [SEIS, "o tema vira maior"], [CLIC, "corte seco"], [pl(6), "baixo sozinho"], [pl(7), "golpe de metais e fuga"], [pl(8), "surf"], [GOTA, "vibrafone na gota"], [fl(10, .62), "tudo cala no «minha»"],
        [CONFESSA, "a guitarra despenca"], [ENCAIXE, "vibrafone sobe"], [pl(19), "só baixo e estalos"], [pl(20), "nota segurada"], [AGARRA, "golpe de metais"], [FECHA, "acorde final"]],
        mesa=MESA)


def tema(dur):
    """O tema da marca num vídeo de `dur` segundos (de 8 em diante): o assalto em menor, a virada em surf e o acorde de agente secreto."""
    corpo = dur - 1.7
    opcoes = [(n, com, fim) for n in range(1, int(dur / 6) + 2) for com in (0, 1) for fim in (0, 1)]
    tam = lambda q: q[0] * (16 * .25 + 16 * .183) + (q[1] + q[2]) * 8 * .25
    n, com, fim = min(opcoes, key=lambda q: abs(corpo - tam(q)))
    k = corpo / tam((n, com, fim))
    if not .85 <= k <= 1.17:
        raise ValueError(f"o tema não cabe em {dur:g} s; use 8 s ou mais")
    entrada, pergunta, resposta, _ = _ronda()
    t, out = 0.0, []

    def poe(id_, o_que, blocos, e_s, folga, **op):
        nonlocal t
        ate = t + sum(b["tam"] for b in blocos) * e_s * k
        out.append(tr(id_, o_que, pl(1, round(t, 4)), pl(1, round(ate, 4)), "ajusta", blocos, e_s=e_s, faixa=[round(e_s * (1 - folga), 4), round(e_s * (1 + folga), 4)], **op))
        t = ate
    for i in range(n):
        poe(f"assalto{i + 1}", "o tema espreita", [entrada] * (com if i == 0 else 0) + [pergunta, resposta], .25, .18, balanco=.63, tom="Mi menor", canta=["vibrafone"])
        poe(f"surfe{i + 1}", "o tema em maior, na guitarra", SURFE, .183, .18, tom="Sol maior", canta=["surf"])
    if fim:
        poe("volta", "o tema fecha", [_fecho()], .25, .18, balanco=.62, tom="Mi menor", canta=["vibrafone"])
    out.append(tr("acorde", "o acorde do agente secreto", pl(1, round(t, 4)), {"fim_video": 0}, "livre", [_acorde()], "sala", tom="Mi menor com sétima maior"))
    return dict(motor="trechos", letra="B", nome="Assalto que vira surf: o tema", sala=.46, tema_db=3, trechos=out, acentos=[], mesa=MESA)
