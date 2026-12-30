"""A bossa de sala de espera da Lotus, em Dó maior: a piada é a música não perceber nada enquanto tudo desaba atrás do vidro. O motivo é
«na-da», mi-dó. `partitura()` é a trilha de «Não aconteceu nada»; `tema(dur)`, o tema sozinho. Só notas: quem toca é
audio/compor/partitura.py. Nenhuma amostra e nenhuma gravação."""
from audio.compor.notas import arp, bat, bl, linha, mel, pl, tr

FICHAS=[
 {'id': 'lotus_bossa_de_espera', 'nome': 'Bossa de sala de espera', 'resumo': 'música da Lotus em Dó maior: bossa de sala de espera que não percebe o caos, e acaba em festa', 'canal': 'lotus',
  'feita_para': 'Não aconteceu nada', 'direitos': 'código próprio, sem amostra',
  'aprovacao': {'palavras': 'Salva os assets', 'data': '2026-12-29', 'onde': 'depois de receber os dois vídeos com som e a frase «Depois do teu ok, eu salvo», sobre a música e os efeitos; não disse se ouviu'},
  'descricao': {'de': 'agente que compôs, pela partitura; não foi ouvida por ele',
   'genero': ['bossa nova', 'música de sala de espera', 'comédia'],
   'clima': ['tranquilo', 'irônico', 'engraçado', 'ensolarado'],
   'energia': {'nivel': 'baixa', 'muda': 'calma o tempo todo; cala quando a luz cai, aperta em golpes curtos entre a caneta e a parede, e só no fim vira festa'},
   'serve_para': ['narração calma por cima de um caos', 'suporte que ninguém vê', 'rotina de escritório', 'história da Lotus'],
   'evita': ['urgência ou drama a sério', 'cena de ação que precise de música forte', 'luto'],
   'trechos': [
    {'id': 'sala_de_espera', 'ouve': 'vibrafone com a melodia, violão, contrabaixo e ganzá', 'sensacao': 'está tudo ótimo', 'cena': 'narração calma com confusão ao fundo'},
    {'id': 'como_se_nada', 'ouve': 'a mesma bossa, com o vibrafone', 'sensacao': 'como se nada tivesse acontecido', 'cena': 'volta de uma interrupção'},
    {'id': 'boleto', 'ouve': 'o contrabaixo desce e o vibrafone sobe torto', 'sensacao': 'desconfiança', 'cena': 'golpe que chega, algo errado'},
    {'id': 'sumiu', 'ouve': 'a bossa volta, com vibrafone e violão', 'sensacao': 'já passou', 'cena': 'problema que some'},
    {'id': 'vendeu_que_foi', 'ouve': 'a mesma melodia na flauta, com trombone e pandeiro', 'sensacao': 'mês bom', 'cena': 'vendas, movimento, novembro'},
    {'id': 'caneta1', 'ouve': 'uma nota presa de vibrafone e piano', 'sensacao': 'fôlego preso', 'cena': 'caneta que se aproxima do papel'},
    {'id': 'parede1', 'ouve': 'contrabaixo, tamborim e tambor em golpes curtos', 'sensacao': 'esforço', 'cena': 'todos seguram alguma coisa'},
    {'id': 'caneta2', 'ouve': 'a nota presa, meio tom acima', 'sensacao': 'aperta', 'cena': 'a caneta mais perto'},
    {'id': 'parede2', 'ouve': 'os golpes, meio tom acima', 'sensacao': 'não vai dar', 'cena': 'quase cai'},
    {'id': 'caneta3', 'ouve': 'a nota presa, mais um meio tom acima', 'sensacao': 'quase', 'cena': 'a caneta mais perto ainda'},
    {'id': 'parede3', 'ouve': 'os golpes, mais fortes', 'sensacao': 'no limite', 'cena': 'último esforço'},
    {'id': 'caneta4', 'ouve': 'a nota presa mais aguda, de vibrafone e piano', 'sensacao': 'agora', 'cena': 'a caneta encosta'},
    {'id': 'oi', 'ouve': 'duas notas de vibrafone', 'sensacao': 'oi', 'cena': 'aceno sem graça depois do silêncio'},
    {'id': 'nada_de_novo', 'ouve': 'a melodia devagar, na flauta e no violão', 'sensacao': 'carinho', 'cena': 'alguém entende e agradece'},
    {'id': 'a_pilha_vai', 'ouve': 'só a harpa, descendo', 'sensacao': 'queda macia', 'cena': 'desabamento sem barulho'},
    {'id': 'todos', 'ouve': 'a bossa em festa, com flauta, vibrafone e trombone', 'sensacao': 'todo mundo junto', 'cena': 'encerramento com a turma'},
    {'id': 'lotus_squad', 'ouve': 'o acorde de todos, e duas notas de vibrafone por cima', 'sensacao': 'piscadinha no fim', 'cena': 'assinatura, logotipo'},
   ]},
  'reuso': {'tema': 'python -m audio tema lotus_bossa_de_espera <segundos> <saida.wav>', 'conferido_s': [8, 90], 'volta': False,
   'como': 'num vídeo novo da marca, use o tema sozinho: ele alterna a bossa calma e a festa, e acaba com todos. Para a música acompanhar viradas, copie a partitura para a pasta da história e troque os marcos',
   'ressalva': 'de 8 a 90 s foi conferido o encaixe, por cálculo; ninguém ouviu o tema sozinho, e ele não emenda em volta: para durar mais, gere com mais segundos'},
  # sai da partitura (python -m audio medido); audio/tests/test_sons.py recusa se ficar diferente. trecho: [de, até, batidas por minuto, quem toca]
  'medido': {'duracao_s': 48.5, 'volume_lufs': -16.0, 'tom': 'Dó maior', 'bpm': [141, 206], 'instrumentos': ['contrabaixo', 'flauta', 'ganzá', 'harpa', 'pandeiro', 'piano', 'prato', 'surdo', 'tambor', 'tamborim', 'trombone com surdina', 'vibrafone', 'violão'], 'presa_a': {'planos': 15, 'falas': []}, 'tema_de_20s': {'bpm': [153, 205], 'instrumentos': ['contrabaixo', 'flauta', 'ganzá', 'pandeiro', 'piano', 'prato', 'surdo', 'trombone com surdina', 'vibrafone', 'violão']},
   'trechos': {
    'sala_de_espera': [0.0, 6.2, 154, ['contrabaixo', 'ganzá', 'vibrafone', 'violão']],
    'como_se_nada': [7.3, 13.7, 152, ['contrabaixo', 'ganzá', 'vibrafone', 'violão']],
    'boleto': [13.7, 16.0, 153, ['contrabaixo', 'vibrafone', 'violão']],
    'sumiu': [16.4, 24.8, 143, ['contrabaixo', 'ganzá', 'vibrafone', 'violão']],
    'vendeu_que_foi': [24.8, 29.4, 206, ['contrabaixo', 'flauta', 'pandeiro', 'surdo', 'trombone com surdina', 'violão']],
    'caneta1': [29.4, 30.4, None, ['piano', 'vibrafone']],
    'parede1': [30.4, 31.3, 333, ['contrabaixo', 'tambor', 'tamborim']],
    'caneta2': [31.3, 32.4, None, ['piano', 'vibrafone']],
    'parede2': [32.4, 33.2, 333, ['contrabaixo', 'tambor', 'tamborim']],
    'caneta3': [33.2, 33.7, None, ['piano', 'vibrafone']],
    'parede3': [33.7, 34.1, 333, ['contrabaixo', 'tambor', 'tamborim']],
    'caneta4': [34.1, 34.5, None, ['piano', 'vibrafone']],
    'oi': [37.5, 38.3, None, ['vibrafone']],
    'nada_de_novo': [40.0, 43.4, 141, ['contrabaixo', 'flauta', 'violão']],
    'a_pilha_vai': [43.4, 44.1, None, ['harpa']],
    'todos': [44.1, 46.5, 200, ['contrabaixo', 'flauta', 'pandeiro', 'prato', 'surdo', 'trombone com surdina', 'vibrafone', 'violão']],
    'lotus_squad': [46.5, 48.5, None, ['contrabaixo', 'flauta', 'piano', 'prato', 'surdo', 'trombone com surdina', 'vibrafone', 'violão']],
   }}},
]

FIM = {"fim_video": 0}
# «na-da», mi-dó: o motivo
A1, A2 = "G4:1 E5:2 C5:1 r:1 E5:2 C5:1", "D5:1 C5:1 A4:4 r:2"
A3, A4 = "A4:1 F5:2 D5:1 r:1 F5:2 D5:1", "E5:1 D5:1 B4:3 r:1 G4:2"
HARM = [("C2", "G2", "E3 B3 D4 G4"), ("A2", "E2", "G3 C4 E4"), ("D2", "A2", "F3 C4 E4"), ("G2", "D2", "F3 B3 E4")]
ESC = {"g": ("gira", .8), "x": ("toca", 1), ".": ("", 0)}
PAN = {"g": ("grave", 1), "p": ("plat", .55), "t": ("tapa", .8), "a": ("preso", .7)}
GAN = {"x": ("vai", 1), "o": ("volta", .6)}
TAMB = {"x": ("", 1), "o": ("", .6)}
SUR = {"x": ("solto", 1), "o": ("preso", .65)}
LUZ_CAI, LUZ_VOLTA = pl(2, 1.65), pl(2, 2.75)
PLIM = pl(15, .38)
DESABA = pl(18, -.683)      # a pilha cai, no fim do plano 17


def n(inst, t, d, nota, f, **op):
    return [inst, round(t, 3), d, nota, f, op]


def bossa(e, h, f=1.0):
    """Um compasso: baixo no um e no três, violão fora do tempo, ganzá."""
    b, q, v = HARM[h]
    return ([["baixo", e, 2.6, b, .6 * f, {}], ["baixo", e + 3, .9, q, .38 * f, {}], ["baixo", e + 4, 3.4, q, .55 * f, {}]]
            + [["nylon", e + x, d, v.split(), round(.42 * f * p, 3), {"rasga": 6}] for x, d, p in ((0, 1.2, 1), (3, 1.6, .85), (6, 1.4, .9))]
            + bat("ganza", "xoxoxoxo", GAN, .42 * f, e0=e))


def volta(quem="vibrafone", f=.6):
    return bl(32, *[bossa(8 * i, i) for i in range(4)], *[mel(quem, 8 * i, a, f) for i, a in enumerate((A1, A2, A3, A4))])


def festa(e, h, f=1.0):
    b, q, v = HARM[h]
    return ([["baixo", e + x, 1.3, a, .66 * f, {}] for x, a in ((0, b), (3, q), (4, b), (6, q))] + [["nylon", e + x, .8, v.split(), .46 * f, {"rasga": 5}] for x in (1, 2, 4, 5, 7)]
            + bat("pandeiro", "gpptgpat", PAN, .5 * f, e0=e) + bat("surdo", "o...x...", SUR, .6 * f, e0=e))


def novembro():
    """A melodia em festa, na flauta."""
    return bl(32, *[festa(8 * i, i) for i in range(4)], *[mel("flauta", 8 * i, a, .7) for i, a in enumerate((A1, A2, A3, "E5:1 D5:1 B4:2 G4:1 A4:1 B4:1 D5:1"))],
        [["trombone", 0, 6, "G3", .42, {}], ["trombone", 8, 6, "G3", .42, {}], ["trombone", 16, 6, "A3", .44, {}], ["trombone", 24, 6, "B3", .46, {}]])


def todos():
    return bl(16, festa(0, 0, 1.1), festa(8, 2, 1.1)[:4] + festa(8, 3, 1.1)[4:], mel("flauta", 0, A1 + " D5:1 C5:1 A4:1 C5:1 D5:1 E5:1 F5:1 G5:1", .78), mel("vibrafone", 0, A1, .5), linha("vibrafone", 8, 1, "F4 A4 C5 A4 F4 B4 D5 F5", .42),
        [["trombone", 0, 7, "G3", .46, {}], ["trombone", 8, 4, "A3", .46, {}], ["trombone", 12, 3.8, "B3", .5, {}], ["prato", 0, 1, "", .5, {}]])


def _acorde():
    return [bl(1, [n("flauta", 0, .2, "E5", .7), n("flauta", .24, 1.0, "G5", .74), n("nylon", 0, 1.6, ["C3", "G3", "C4", "E4", "G4"], .58, rasga=22), n("baixo", 0, 1.5, "C2", .72), n("surdo", 0, .5, "solto", .72), n("prato", 0, 1, "", .5), n("trombone", 0, 1.0, "G3", .42),
        n("piano", 0, 1.7, ["C2", "G2", "E3", "C4"], .5, rasga=12), n("vibrafone", 1.35, .16, "E5", .46), n("vibrafone", 1.55, .4, "C5", .46)])]


MESA = dict(vibrafone=dict(pos=[-.4, 1.6], nivel_db=0, ar=5), nylon=dict(pos=[.4, 1.3], nivel_db=-2, ar=4), baixo=dict(pos=[0, 1.3], nivel_db=-2, difuso=.12, ar=2), ganza=dict(pos=[-.7, 1.5], nivel_db=-14, ar=1),
            flauta=dict(pos=[.15, 1.7], nivel_db=0, difuso=.30, ar=3), trombone=dict(pos=[.5, 2.0], nivel_db=-5, ar=4), pandeiro=dict(pos=[-.35, 1.5], nivel_db=-9, ar=2), surdo=dict(pos=[0, 1.8], nivel_db=-5),
            tamborim=dict(pos=[.6, 1.6], nivel_db=-9, ar=2), tom=dict(pos=[.2, 1.8], nivel_db=-4), prato=dict(pos=[.7, 2.0], nivel_db=-11, ar=2), piano=dict(pos=[-.2, 1.7], nivel_db=-3, difuso=.3, ar=4), harpa=dict(pos=[-.9, 2.2], nivel_db=-6, ar=3))


def partitura():
    """Presa aos 18 planos do video.py."""
    caneta = lambda i, a, b, nota, f: tr(f"caneta{i}", "a caneta desce: uma nota presa", a, b, "livre", [bl(1, [n("vibrafone", .01, 1.2, nota, f), n("piano", .01, 1.2, ["A1", "A2"], f * .8)])], "seco", tom="Lá menor")
    parede = lambda i, a, b, nota, f: tr(f"parede{i}", "atrás dela, todo mundo segura", a, b, "corta", [bl(4, linha("baixo", 0, 1, nota, f, .8), bat("tamborim", "xoxx", TAMB, f), bat("tom", "x.x.", {"x": ("medio", 1)}, f * .8))], "seco", e_s=.09, tom="Lá menor")
    t = [
        tr("sala_de_espera", "a bossa mais tranquila do mundo, na frente do caos", pl(1), LUZ_CAI, "ajusta", [volta()], "seco", e_s=.195, faixa=[.155, .24], balanco=.53, tom="Dó maior", canta=["vibrafone"]),
        # a luz cai: a música cai junto. Volta como se nada
        tr("como_se_nada", "a luz volta e a bossa continua de onde estava", LUZ_VOLTA, pl(4), "ajusta", [volta()], "segue", e_s=.198, faixa=[.155, .25], balanco=.53, tom="Dó maior", canta=["vibrafone"]),
        tr("boleto", "o baixo desconfia e o vibrafone sobe torto", pl(4), pl(4, 2.35), "ajusta", [bl(12, linha("baixo", 0, 1, "A2 . G#2 . G2 . F#2 . F2 . E2 .", .6, 1.5), linha("nylon", 1, 2, "E4 E4 E4 D#4 D4 D4", .34, .7), linha("nylon", 1, 2, "C4 C4 C4 C4 B3 G#3", .32, .7),
            mel("vibrafone", 1, "A4:1 r:1 B4:1 r:1 C5:1 r:1 D#5:1 r:1 E5:3", .5))], "seco", e_s=.196, faixa=[.15, .25], tom="Lá menor"),
        tr("sumiu", "o papel some e a bossa volta, com o café e tudo", pl(4, 2.70), pl(6), "ajusta", [bl(8, bossa(0, 0), mel("vibrafone", 0, A1, .55)), bl(8, bossa(0, 1), mel("vibrafone", 0, A2, .55)), bl(8, bossa(0, 2), mel("vibrafone", 0, A3, .55), min=1, max=2), bl(8, bossa(0, 3), mel("vibrafone", 0, A4, .55))],
            "segue", e_s=.21, faixa=[.16, .30], balanco=.53, tom="Dó maior", canta=["vibrafone"]),
        tr("vendeu_que_foi", "novembro em festa: a mesma melodia, com flauta e trombone", pl(6), pl(8), "ajusta", [novembro()], "seco", e_s=.146, faixa=[.115, .18], balanco=.53, tom="Dó maior", canta=["flauta"]),
        # 8-14: caneta, parede, caneta, parede
        caneta(1, pl(8), pl(9), "A4", .42), parede(1, pl(9), pl(10), "A2 A2 G#2 A2", .55), caneta(2, pl(10), pl(11), "A#4", .46), parede(2, pl(11), pl(12), "A#2 A#2 A2 A#2", .62), caneta(3, pl(12), pl(13), "B4", .52),
        parede(3, pl(13), pl(14), "B2 B2 A#2 B2", .7), caneta(4, pl(14), pl(15), "C5", .6),
        # 15-16: PLIM, e ela olha. Quase nada
        tr("oi", "duas notas para o aceno do Lotus", pl(16, 1.5), pl(16, 2.3), "livre", [bl(1, [n("vibrafone", .02, .25, "E5", .4), n("vibrafone", .27, .4, "C5", .38)])], "sala", tom="Dó maior"),
        # 17: ela entendeu
        tr("nada_de_novo", "a melodia devagar, na flauta e no violão", pl(17), DESABA, "ajusta", [bl(16, mel("flauta", 0, "r:1 E5:2 C5:1 r:1 E5:2 C5:1 D5:1 C5:1 A4:2 G4:1 A4:1 B4:2", .5, vib=1), arp("nylon", 0, 1, "C3 G3 B3 E4 B3 G3", .42, 3), arp("nylon", 8, 1, "F3 C4 E4 A4", .42, 3), arp("nylon", 12, 1, "G2 F3 B3 D4", .42, 3),
            [["baixo", 0, 7, "C2", .42, {}], ["baixo", 8, 3.6, "F2", .42, {}], ["baixo", 12, 3.4, "G2", .42, {}]])], "seco", e_s=.212, faixa=[.16, .27], tom="Dó maior", canta=["flauta"]),
        tr("a_pilha_vai", "só a harpa cai com os colchões: a pilha não faz barulho", DESABA, pl(18), "livre", [bl(1, [n("harpa", round(.045 * i, 3), .3, q, .5) for i, q in enumerate("C6 A5 G5 E5 D5 C5 A4 G4 E4 D4 C4".split())])], "segue", tom="Dó maior"),
        tr("todos", "a bossa vira festa, com todo mundo", pl(18), pl(18, 2.4), "ajusta", [todos()], "segue", e_s=.15, faixa=[.115, .19], balanco=.53, tom="Dó maior", canta=["flauta"]),
        tr("lotus_squad", "o acorde de todos, com «na-da» por cima", pl(18, 2.4), FIM, "livre", _acorde(), "sala", tom="Dó maior", canta=["flauta"]),
    ]
    return dict(motor="trechos", letra="N", nome="Não aconteceu nada: bossa de sala de espera", sala=.55, tema_db=3, trechos=t, mesa=MESA,
                acentos=[[LUZ_CAI, "a luz cai"], [LUZ_VOLTA, "a luz volta"], [pl(4, 2.35), "o corte"], [pl(6), "novembro"], [PLIM, "PLIM"], [pl(17), "ela entendeu"], [pl(18), "festa"], [pl(18, 2.4), "assinatura"]])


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
    """O tema da marca num vídeo de `dur` segundos (de 8 em diante): a bossa calma, a festa, todos juntos e o acorde final."""
    calma = ("bossa", "a bossa calma, no vibrafone", volta(), .195, dict(balanco=.53, tom="Dó maior", canta=["vibrafone"]))
    festa = ("festa", "a mesma melodia em festa, na flauta", novembro(), .146, dict(balanco=.53, tom="Dó maior", canta=["flauta"]))
    fim = ("todos", "a bossa com todo mundo", todos(), .15, dict(balanco=.53, tom="Dó maior", canta=["flauta"]))
    t, out = _tema(dur, 1.95, [calma, festa, fim], [("entrada", "o fim da melodia, no vibrafone", _metade(volta()), *calma[3:])])
    out.append(tr("lotus_squad", "o acorde de todos, com «na-da» por cima", pl(1, round(t, 4)), FIM, "livre", _acorde(), "sala", tom="Dó maior", canta=["flauta"]))
    return dict(motor="trechos", letra="N", nome="Bossa de sala de espera: o tema", sala=.55, tema_db=3, trechos=out, acentos=[], mesa=MESA)
