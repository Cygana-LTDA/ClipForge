"""O tema de fim de ano da Lotus: um só, em Sol maior, que aparece na caixinha de som da festa, no piano do «obrigado» e com todos no fim.
No meio, espionagem de escritório em Mi menor. `partitura()` é a trilha de «A última ligação»; `tema(dur)`, o tema sozinho. Só notas:
quem toca é audio/compor/partitura.py. Nenhuma amostra e nenhuma gravação."""
from audio.compor.notas import ac, arp, bat, bl, linha, mel, pl, tr

FICHAS=[
 {'id': 'lotus_obrigado', 'nome': 'Do susto ao obrigado', 'resumo': 'música da Lotus em Sol maior: festinha de cavaquinho, espionagem e um piano que agradece', 'canal': 'lotus',
  'feita_para': 'A última ligação', 'direitos': 'código próprio, sem amostra',
  'aprovacao': {'palavras': 'Salva os assets', 'data': '2026-12-29', 'onde': 'depois de receber os dois vídeos com som e a frase «Depois do teu ok, eu salvo», sobre a música e os efeitos; não disse se ouviu'},
  'descricao': {'de': 'agente que compôs, pela partitura; não foi ouvida por ele',
   'genero': ['trilha de cinema', 'choro de brinquedo', 'balada de piano'],
   'clima': ['caloroso', 'engraçado', 'tenso', 'emocionante'],
   'energia': {'nivel': 'média', 'muda': 'começa pequena na caixinha de som, aperta em menor até o susto, para, e volta devagar no piano; acaba com todos'},
   'serve_para': ['fim de ano e agradecimento', 'susto que acaba bem', 'cliente que liga para dizer obrigado', 'história da Lotus'],
   'evita': ['tutorial ou explicação técnica longa: ela para e volta muitas vezes', 'venda agressiva', 'luto'],
   'trechos': [
    {'id': 'caixinha', 'ouve': 'o tema no cavaquinho, com vibrafone, violão e pandeiro, dentro de um alto-falante pequeno', 'sensacao': 'festa de firma', 'cena': 'confraternização, abertura leve'},
    {'id': 'preparo', 'ouve': 'contrabaixo de espião e estalo de dedos, com um golpe por pessoa', 'sensacao': 'a equipe saca as ferramentas', 'cena': 'preparo, apresentação de um time'},
    {'id': 'todos_prontos', 'ouve': 'o contrabaixo sobe, os tambores apertam e o trompete cresce', 'sensacao': 'vai começar', 'cena': 'todos em posição'},
    {'id': 'na_ponta_do_pe', 'ouve': 'contrabaixo e violão em ponta de pé', 'sensacao': 'cuidado para não fazer barulho', 'cena': 'aproximação devagar'},
    {'id': 'mao_parada', 'ouve': 'surdo como um coração, com uma nota grave de piano', 'sensacao': 'fôlego preso', 'cena': 'instante antes de atender ou de abrir'},
    {'id': 'cabecas', 'ouve': 'cavaquinho, uma nota para cada cabeça', 'sensacao': 'curiosidade boba', 'cena': 'cabeças que aparecem em fila'},
    {'id': 'o_dedo_desce', 'ouve': 'piano grave, uma nota por batida, cada vez mais forte', 'sensacao': 'não tem mais volta', 'cena': 'dedo que desce até um botão'},
    {'id': 'pesadelos', 'ouve': 'trombone, trompete e tambor num golpe por imagem', 'sensacao': 'o pior aconteceu', 'cena': 'sequência de pesadelos'},
    {'id': 'nao_quebrou', 'ouve': 'duas notas de vibrafone', 'sensacao': 'ué', 'cena': 'ninguém entendeu'},
    {'id': 'murcha', 'ouve': 'o trombone desce, com o contrabaixo atrás', 'sensacao': 'decepção cômica', 'cena': 'todos murcham'},
    {'id': 'os_riscados', 'ouve': 'violão sozinho, dedilhado', 'sensacao': 'confissão', 'cena': 'alguém baixa a guarda'},
    {'id': 'obrigado', 'ouve': 'piano com o tema inteiro; na metade chegam harpa, contrabaixo e flauta', 'sensacao': 'gratidão', 'cena': 'agradecimento, retrospectiva'},
    {'id': 'cucos', 'ouve': 'violão pulado, com vibrafone', 'sensacao': 'relógio que brinca', 'cena': 'hora cheia, pergunta no ar'},
    {'id': 'correm', 'ouve': 'flauta que sobe, com cavaquinho e pandeiro', 'sensacao': 'corrida alegre', 'cena': 'todos correm para fora'},
    {'id': 'dois_mil_e_vinte_e_sete', 'ouve': 'o tema com todos, na flauta e no piano', 'sensacao': 'virada do ano', 'cena': 'fogos, prédio que acende'},
    {'id': 'lotus_squad', 'ouve': 'o acorde de todos, com a harpa subindo', 'sensacao': 'final feliz', 'cena': 'assinatura, logotipo'},
   ]},
  'reuso': {'tema': 'python -m audio tema lotus_obrigado <segundos> <saida.wav>', 'conferido_s': [8, 90], 'volta': False,
   'como': 'num vídeo novo da marca, use o tema sozinho: ele alterna a festinha de cavaquinho e o piano, e acaba com todos. Para a música acompanhar viradas, copie a partitura para a pasta da história e troque os marcos',
   'ressalva': 'de 8 a 90 s foi conferido o encaixe, por cálculo; ninguém ouviu o tema sozinho, e ele não emenda em volta: para durar mais, gere com mais segundos'},
  # sai da partitura (python -m audio medido); audio/tests/test_sons.py recusa se ficar diferente. trecho: [de, até, batidas por minuto, quem toca]
  'medido': {'duracao_s': 57.3, 'volume_lufs': -16.0, 'tom': 'Sol maior', 'bpm': [82, 240], 'instrumentos': ['cavaquinho', 'contrabaixo', 'estalo de dedos', 'flauta', 'harpa', 'pandeiro', 'piano', 'prato', 'surdo', 'tambor', 'trombone com surdina', 'trompete com surdina', 'vibrafone', 'violão'], 'presa_a': {'planos': 18, 'falas': []}, 'tema_de_20s': {'bpm': [91, 172], 'instrumentos': ['cavaquinho', 'contrabaixo', 'flauta', 'harpa', 'pandeiro', 'piano', 'prato', 'surdo', 'trombone com surdina', 'vibrafone', 'violão']},
   'trechos': {
    'caixinha': [0.0, 5.7, 168, ['cavaquinho', 'contrabaixo', 'pandeiro', 'vibrafone', 'violão']],
    'preparo': [7.4, 10.4, 240, ['contrabaixo', 'estalo de dedos', 'surdo', 'trompete com surdina', 'vibrafone']],
    'todos_prontos': [10.4, 12.4, 240, ['contrabaixo', 'estalo de dedos', 'tambor', 'trompete com surdina', 'violão']],
    'na_ponta_do_pe': [12.4, 15.7, 111, ['contrabaixo', 'violão']],
    'mao_parada': [15.7, 17.8, None, ['piano', 'surdo', 'vibrafone']],
    'cabecas': [23.4, 24.2, None, ['cavaquinho']],
    'o_dedo_desce': [26.1, 28.0, None, ['piano']],
    'pesadelos': [28.0, 31.0, 240, ['contrabaixo', 'piano', 'tambor', 'trombone com surdina', 'trompete com surdina']],
    'nao_quebrou': [32.4, 34.4, None, ['vibrafone']],
    'murcha': [34.4, 36.0, None, ['contrabaixo', 'trombone com surdina']],
    'os_riscados': [36.0, 38.9, 82, ['violão']],
    'obrigado': [38.9, 49.0, 95, ['contrabaixo', 'flauta', 'harpa', 'piano']],
    'cucos': [49.0, 51.2, 160, ['contrabaixo', 'vibrafone', 'violão']],
    'correm': [52.2, 53.8, 220, ['cavaquinho', 'contrabaixo', 'flauta', 'pandeiro', 'tambor']],
    'dois_mil_e_vinte_e_sete': [53.8, 55.8, 180, ['cavaquinho', 'contrabaixo', 'flauta', 'pandeiro', 'piano', 'prato', 'surdo', 'trombone com surdina', 'vibrafone', 'violão']],
    'lotus_squad': [55.8, 57.3, None, ['contrabaixo', 'flauta', 'harpa', 'piano', 'prato', 'surdo', 'trombone com surdina', 'vibrafone', 'violão']],
   }}},
]

FIM = {"fim_video": 0}
T1 = "D4:1 G4:2 A4:1 B4:3 A4:1 G4:2 E4:2 D4:4"
T2 = "D4:1 G4:2 A4:1 B4:3 D5:1 C5:2 B4:1 A4:1 G4:4"
PAN = {"g": ("grave", 1), "p": ("plat", .55), "t": ("tapa", .8), "a": ("preso", .7)}
SUR = {"x": ("solto", 1), "o": ("preso", .65)}
EST = {"x": ("junto", 1)}
TAMB = {"x": ("", 1), "o": ("", .6)}
ACORDES = [(0, "G2", "B3 D4 G4"), (8, "C3", "C4 E4 G4"), (12, "B2", "B3 D4 G4"), (16, "G2", "B3 D4 G4"), (20, "E2", "B3 E4 G4"), (24, "A2", "A3 C4 E4"), (26, "D2", "A3 C4 F#4"), (28, "G2", "B3 D4 G4")]


def n(inst, t, d, nota, f, **op):
    return [inst, round(t, 3), d, nota, f, op]


def sobe8(s):
    return " ".join("r:" + q[2:] if q[0] == "r" else q.split(":")[0][:-1] + str(int(q.split(":")[0][-1]) + 1) + ":" + q.split(":")[1] for q in s.split())


def festinha():
    """O tema na caixinha de som: cavaquinho, vibrafone e pandeiro."""
    q = mel("cavaco", 0, sobe8(T1 + " " + T2), .62) + bat("pandeiro", "gpptgpat" * 4, PAN, .5)
    for i, (e, b, v) in enumerate(ACORDES):
        fim = ACORDES[i + 1][0] if i < 7 else 32
        for x in range(e, fim, 2):
            q.append(["nylon", x + 1, .8, v.split(), .42, {"rasga": 5}])
        q.append(["baixo", e, 1.8, b, .6, {}])
    return bl(32, q, mel("vibrafone", 4, "D5:1 r:1 B4:1 r:9 D5:1 r:1 G5:1", .34))


def obrigado():
    """O tema inteiro no piano; na segunda metade entram harpa, contrabaixo e flauta."""
    q = mel("piano", 0, T1 + " " + T2, .56)
    for i, (e, b, v) in enumerate(ACORDES):
        fim = ACORDES[i + 1][0] if i < 7 else 32
        a = v.split()
        q.append(["piano", e, min(fim - e, 6), b, .34, {}])
        q += [["piano", e + k, 2.6, a[(k - 1) % 2], .22, {}] for k in range(1, fim - e) if k % 2 or fim - e == 2]
        if e >= 16:
            q.append(["baixo", e, fim - e - .2, b, .40, {}])
            q += arp("harpa", e, .5, " ".join(a[:3]), .30, 3)
    q += mel("flauta", 19, "B4:3 D5:1 C5:2 B4:1 A4:1 G4:3.6", .30)
    return bl(32, q)


def todos():
    """O tema com todos."""
    return bl(12, mel("flauta", 0, "D5:1 G5:2 A5:1 B5:3 D6:1 C6:2 B5:1 A5:1", .78), mel("piano", 0, "D4:1 G4:2 A4:1 B4:3 D5:1 C5:2 B4:1 A4:1", .5), mel("vibrafone", 0, "D5:1 G5:2 A5:1 B5:3 D5:1 C5:2 B4:1 A4:1", .36),
        [["baixo", 0, 3.6, "G2", .7, {}], ["baixo", 4, 3.6, "E2", .7, {}], ["baixo", 8, 1.8, "A2", .7, {}], ["baixo", 10, 1.8, "D2", .74, {}], ["trombone", 0, 3.8, "B3", .4, {}], ["trombone", 4, 3.8, "B3", .4, {}], ["trombone", 8, 2, "C4", .42, {}], ["trombone", 10, 2, "C4", .44, {}]],
        [["nylon", e, 1.5, a.split(), .46, {"rasga": 8}] for e, a in ((0, "G3 B3 D4 G4"), (2, "G3 B3 D4 G4"), (4, "E3 B3 E4 G4"), (6, "E3 B3 E4 G4"), (8, "A3 C4 E4"), (10, "A3 C4 F#4"))],
        linha("cavaco", 1, 2, "D5 D5 E5 E5 E5 F#5", .4, .8), bat("pandeiro", "gpptgpptgtgt", PAN, .6), bat("surdo", "x..xx..xx.x.", SUR, .7), [["prato", 0, 1, "", .5, {}]])


def _acorde():
    return [bl(1, [n("flauta", 0, 1.1, "G5", .72), n("piano", 0, 1.45, ["G1", "G2", "D3", "G3", "B3"], .6, rasga=14), n("nylon", 0, 1.4, ["G2", "D3", "G3", "B3", "D4", "G4"], .55, rasga=24), n("baixo", 0, 1.3, "G2", .72), n("surdo", 0, .5, "solto", .75),
        n("prato", 0, 1, "", .5), n("trombone", 0, 1.0, "D4", .4), n("vibrafone", .02, 1.4, "D5", .4)], arp("harpa", .05, .06, "G3 B3 D4 G4 B4 D5 G5 B5 D6 G6", .5, 1.2))]


MESA = dict(piano=dict(pos=[-.2, 1.7], nivel_db=0, difuso=.32, ar=4), harpa=dict(pos=[-.9, 2.2], nivel_db=-6, ar=3), cavaco=dict(pos=[-.5, 1.4], nivel_db=-2, ar=3), nylon=dict(pos=[.4, 1.4], nivel_db=-3, ar=4),
            flauta=dict(pos=[.2, 1.8], nivel_db=-1, difuso=.32, ar=3), vibrafone=dict(pos=[.6, 1.7], nivel_db=-3, ar=5), baixo=dict(pos=[0, 1.3], nivel_db=-2, difuso=.12, ar=2),
            trombone=dict(pos=[.3, 2.0], nivel_db=-3, ar=4), trompete=dict(pos=[-.4, 2.0], nivel_db=-5, ar=4), surdo=dict(pos=[0, 1.8], nivel_db=-4), tom=dict(pos=[.2, 1.8], nivel_db=-3), pandeiro=dict(pos=[-.35, 1.5], nivel_db=-9, ar=2),
            estalo=dict(pos=[.6, 1.5], nivel_db=-9, ar=3), tamborim=dict(pos=[-.6, 1.6], nivel_db=-10, ar=2), prato=dict(pos=[.7, 2.0], nivel_db=-11, ar=2))


def partitura():
    """Presa aos 30 planos do video.py."""
    vai = "E2 . G2 . A2 A#2 B2 ."
    t = [
        tr("caixinha", "o tema, pequeno, na caixa de som da turma, até alguém desligar", pl(1), pl(3, .7), "ajusta", [festinha()], "seco", e_s=.178, faixa=[.13, .24], balanco=.54, tom="Sol maior", efeito="celular", canta=["cavaco"]),
        # 4-7: cada um saca o que tem, um instrumento por pessoa
        tr("preparo", "baixo de espião e estalos; um golpe por pessoa", pl(4), pl(7), "ajusta", [bl(24, linha("baixo", 0, 1, vai + " " + vai + " " + vai, .7, .85), bat("estalo", "..x...x." * 3, EST, .6),
            [["vibrafone", 0, 3, ["E4", "B4", "D5"], .5, {}], ["surdo", 0, .5, "solto", .7, {}], ["trompete", 8, .7, "B4", .6, {}], ["trompete", 9, 1.6, "E5", .66, {}], ["surdo", 8, .5, "solto", .7, {}],
             ["vibrafone", 16, 1, "B4", .5, {}], ["vibrafone", 17, 1, "D#5", .5, {}], ["vibrafone", 18, 1, "F#5", .54, {}], ["vibrafone", 19, 4, "B5", .6, {}], ["surdo", 16, .5, "solto", .7, {}]])], "segue", e_s=.125, faixa=[.1, .16], tom="Mi menor"),
        tr("todos_prontos", "o baixo sobe e os tambores apertam", pl(7), pl(8), "ajusta", [bl(16, linha("baixo", 0, 1, "E2 . G2 . A2 A#2 B2 . C3 . B2 . C3 C#3 D3 D#3", .74, .85), bat("estalo", "..x...x...x.x.x.", EST, .6),
            bat("tom", "........x.x.xxxx", {"x": ("medio", 1)}, .5), mel("trompete", 8, "E4:2> G4:2> B4:1 C5:1 C#5:1 D#5:1", .55), ac("nylon", 0, 4, "E3 B3 E4 G4", .42, rasga=16))], "seco", e_s=.125, faixa=[.1, .16], tom="Mi menor"),
        tr("na_ponta_do_pe", "contrabaixo na ponta do pé, embaixo da fala", pl(8), pl(9), "ajusta", [bl(12, linha("baixo", 0, 1, "E2 . . G2 . . F#2 . . D#2 . .", .6, .7), linha("nylon", 0, 1, ". E3 . . G3 . . F#3 . . D#3 .", .34, .6))], "seco", e_s=.27, faixa=[.2, .36], tom="Mi menor"),
        tr("mao_parada", "o coração, em cima do telefone", pl(9), pl(10), "livre", [bl(1, [n("surdo", a, .4, "solto", f) for a, f in ((.35, .5), (.55, .36), (1.05, .6), (1.25, .42), (1.68, .72), (1.86, .5))], [n("vibrafone", .8, 1.3, "D#5", .26), n("piano", .02, 2.0, "E1", .4)])], "seco", tom="nenhum"),
        # 10-12: silêncio, só os efeitos. 13: as cabeças
        tr("cabecas", "uma nota para cada cabeça que aparece", pl(13), pl(13, .78), "livre", [bl(1, [n("cavaco", round(.20 + .05 * i, 3), .1, q, .5 + .02 * i) for i, q in enumerate("E4 F#4 G4 A4 B4 C5 D5 E5 F#5".split())])], "sala", tom="Mi menor"),
        tr("o_dedo_desce", "o piano grave bate com o relógio, cada vez mais forte", pl(14), pl(15), "livre", [bl(1, [n("piano", a, .45, ["E1", "E2"], f) for a, f in ((0, .3), (.5, .38), (1.0, .48), (1.5, .62))])], "seco", tom="Mi menor"),
        tr("pesadelos", "metal torto e tambor, um golpe por pesadelo", pl(15), pl(18), "ajusta", [bl(24, linha("baixo", 0, 1, "E2 . F2 . E2 . F2 F2 " * 2 + "E2 F2 E2 F2 E2 F2 E2 F2", .8, .8),
            bat("tom", "x...x...x..x..x.x.x.x.xx", {"x": ("baixo", 1)}, .75), [["trompete", 8 * i, 2.6, a, .8, {}] for i, a in enumerate(("F5", "F#5", "G5"))], [["trombone", 8 * i, 3.2, a, .85, {}] for i, a in enumerate(("E3", "F3", "F#3"))],
            [["piano", 8 * i, 3, a.split(), .7, {}] for i, a in enumerate(("E2 F2 B2", "F2 F#2 C3", "F#2 G2 C#3"))], linha("trombone", 20, 1, "G3 G#3 A3 A#3", .8))], "seco", e_s=.125, faixa=[.1, .16], tom="nenhum"),
        # 18: para tudo. 19-20: o alívio bobo
        tr("nao_quebrou", "duas notas de quem não entendeu nada", pl(19), pl(20), "livre", [bl(1, [n("vibrafone", .02, .5, "G4", .3), n("vibrafone", 1.70, .22, "D5", .42), n("vibrafone", 1.86, .3, "B4", .4)])], "segue", tom="Sol maior"),
        tr("murcha", "o trombone murcha com eles", pl(20), pl(21), "livre", [bl(1, [n("trombone", .15, .28, "D4", .6, wah=1), n("trombone", .48, .28, "C#4", .58, wah=1), n("trombone", .81, .28, "C4", .56, wah=1), n("trombone", 1.12, .44, "B3", .6, wah=1, mergulho=1),
            n("baixo", .15, .3, "G2", .5), n("baixo", .48, .3, "F#2", .5), n("baixo", .81, .3, "F2", .5), n("baixo", 1.12, .4, "E2", .54)])], "sala", tom="Sol maior"),
        tr("os_riscados", "violão sozinho embaixo da confissão", pl(21), pl(22), "ajusta", [bl(8, linha("nylon", 0, 1, "E3 B3 E4 G4 C3 G3 C4 E4", .42, 3))], "segue", e_s=.365, faixa=[.26, .48], tom="Mi menor"),
        tr("obrigado", "o piano entra com o tema inteiro; no meio chegam harpa, baixo e flauta", pl(22), pl(26), "ajusta", [obrigado()], "sala", e_s=.316, faixa=[.24, .4], tom="Sol maior", canta=["piano"]),
        tr("cucos", "o violão pula com os cucos e para na pergunta", pl(26), pl(29), "ajusta", [bl(12, linha("baixo", 0, 2, "C3 . D3 . D2 .", .5, 1.5), linha("nylon", 1, 2, "G4 G4 F#4 F#4 C4 C4", .36, .8), linha("nylon", 1, 2, "E4 E4 D4 D4 A3 A3", .34, .8),
            mel("vibrafone", 0, "r:4 E5:1 D5:1 r:1 A4:1 B4:1 C5:1 D5:2", .46))], "seco", e_s=.187, faixa=[.14, .27], tom="Sol maior"),
        # 29: apaga, toca, e agora todos correm sorrindo
        tr("correm", "a subida até a rua", pl(29, .95), pl(30), "ajusta", [bl(12, mel("flauta", 0, "D5:1 E5:1 F#5:1 D5:1 E5:1 F#5:1 G5:1 A5:1 B5:1 A5:1 B5:1 C6:1", .62), linha("cavaco", 0, 1, "D5 . D5 D5 . D5 D5 . D5 D5 D5 D5", .5), bat("pandeiro", "gpptgpptgtgt", PAN, .6),
            linha("baixo", 0, 1, "D2 . D3 . D2 . D3 . D2 D3 D2 D3", .7), bat("tom", "........xxxx", {"x": ("medio", 1)}, .5))], "segue", e_s=.137, faixa=[.1, .18], tom="Sol maior", canta=["flauta"]),
        tr("dois_mil_e_vinte_e_sete", "o tema com todos, até a última janela", pl(30), pl(30, 2.0), "ajusta", [todos()], "segue", e_s=.167, faixa=[.13, .21], tom="Sol maior", canta=["flauta"]),
        tr("lotus_squad", "o acorde de todos, com a harpa subindo", pl(30, 2.0), FIM, "livre", _acorde(), "sala", tom="Sol maior", canta=["flauta"]),
    ]
    return dict(motor="trechos", letra="U", nome="A última ligação: do susto ao obrigado", sala=.62, tema_db=3, trechos=t, mesa=MESA,
                acentos=[[pl(3, .7), "alguém desliga a música"], [pl(4), "o preparo"], [pl(10), "o balão"], [pl(15), "pesadelo"], [pl(18), "para tudo"], [pl(22), "o piano"], [pl(30), "2027"], [pl(30, 2.0), "assinatura"]])


def _tema(dur, final, seguidos, abre):
    """Os pedaços, na ordem, que melhor enchem `dur` segundos, e quanto esticar cada um."""
    corpo = dur - final
    seg = lambda q: sum(b["tam"] * e for _, _, b, e, _ in q)
    fim = seguidos.pop()
    opcoes = [abre * h + [seguidos[(i + s) % 2] for i in range(c)] + [fim] for h in (0, 1) for s in (0, 1) for c in range(int(dur / 4) + 2) if h + c]
    melhor = min(opcoes, key=lambda q: abs(corpo / seg(q) - 1))
    k = corpo / seg(melhor)
    if not .85 <= k <= 1.17:
        raise ValueError(f"o tema não cabe em {dur:g} s; use 8 s ou mais")
    t, out = 0.0, []
    for i, (id_, o_que, bloco, e_s, op) in enumerate(melhor):
        ate = t + bloco["tam"] * e_s * k
        out.append(tr(f"{id_}{i + 1}", o_que, pl(1, round(t, 4)), pl(1, round(ate, 4)), "ajusta", [bloco], e_s=e_s, faixa=[round(e_s * .82, 4), round(e_s * 1.18, 4)], **op))
        t = ate
    return t, out


def _metade(bloco):
    """Só a segunda metade, que é onde a melodia acaba."""
    return {**bloco, "tam": bloco["tam"] // 2, "notas": [[n[0], n[1] - bloco["tam"] // 2, *n[2:]] for n in bloco["notas"] if n[1] >= bloco["tam"] // 2]}


def tema(dur):
    """O tema da marca num vídeo de `dur` segundos (de 8 em diante): a festinha, o piano, todos juntos e o acorde final."""
    festa = ("festinha", "o tema no cavaquinho", festinha(), .178, dict(balanco=.54, tom="Sol maior", canta=["cavaco"]))
    piano = ("piano", "o tema no piano", obrigado(), .316, dict(tom="Sol maior", canta=["piano"]))
    fim = ("todos", "o tema com todos", todos(), .167, dict(tom="Sol maior", canta=["flauta"]))
    t, out = _tema(dur, 1.4, [festa, piano, fim], [("entrada", "o fim do tema, no cavaquinho", _metade(festinha()), *festa[3:])])
    out.append(tr("lotus_squad", "o acorde de todos, com a harpa subindo", pl(1, round(t, 4)), FIM, "livre", _acorde(), "sala", tom="Sol maior", canta=["flauta"]))
    return dict(motor="trechos", letra="U", nome="Do susto ao obrigado: o tema", sala=.62, tema_db=3, trechos=out, acentos=[], mesa=MESA)
