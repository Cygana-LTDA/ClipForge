"""A trilha de «Como funciona um HD?»: videogame, 120 batidas por minuto, Lá menor, baixo em colcheias e nenhuma melodia, para os sons das peças serem o assunto.
Só notas; quem toca é audio/compor/partitura.py. `partitura()` é a trilha do vídeo; `tema(dur)`, a base sozinha. e = uma colcheia = 0,25 s.
De 18 a 20 s a bateria quase some: os sete encaixes são a percussão, e cada um é nota do acorde que o baixo toca naquela colcheia (ESCADA)."""
from audio.compor.notas import bat, bl, linha, pl, tr

FICHAS=[
 {'id': 'hd_por_dentro', 'nome': 'Como funciona um HD?, base de videogame', 'resumo': 'música da Shiva Labs: base de videogame a 120 por minuto, sem melodia, em Lá menor', 'canal': 'shiva', 'feita_para': 'Como funciona um HD?', 'direitos': 'código próprio, sem amostra',
  'aprovacao': {'palavras': 'Aprovado a musica', 'data': '2026-12-28', 'onde': 'prova de som, antes do roteiro; o vídeo com a música inteira foi aprovado depois, no mesmo dia'},
  'descricao': {'de': 'agente que compôs, pela partitura; não foi ouvida por ele',
   'genero': ['videogame', 'chiptune', 'base eletrônica'],
   'clima': ['curioso', 'técnico', 'animado'],
   'energia': {'nivel': 'média', 'muda': 'baixa nas explicações, para numa pausa aos 13,5 s e na queda, e cheia no fim'},
   'serve_para': ['vídeo que explica como uma coisa funciona', 'remontagem passo a passo, com o som das peças na frente', 'vídeo curto que dá a volta'],
   'evita': ['cena de emoção entre pessoas', 'vídeo que precisa de uma melodia para lembrar', 'fala longa por cima dos trechos cheios'],
   'trechos': [
    {'id': 'abertura', 'ouve': 'baixo em colcheias e bateria de videogame, com o acorde por cima; os golpes ficam mais raros', 'sensacao': 'curiosidade', 'cena': 'a máquina gira e freia'},
    {'id': 'motor', 'ouve': 'baixo parado numa nota, com poucos chiados', 'sensacao': 'atenção', 'cena': 'uma explicação em câmera lenta'},
    {'id': 'disco', 'ouve': 'o baixo anda mais e a bateria volta, baixa', 'sensacao': 'a coisa se move', 'cena': 'a segunda parte da explicação'},
    {'id': 'cabeca', 'ouve': 'tudo toca, a música para e sobra só o baixo; depois volta', 'sensacao': 'fôlego preso', 'cena': 'um detalhe minúsculo'},
    {'id': 'braco', 'ouve': 'baixo e bateria inteiros', 'sensacao': 'pressa boa', 'cena': 'movimento rápido'},
    {'id': 'remonta', 'ouve': 'um acorde novo a cada colcheia e quase nada de bateria, para os encaixes serem a percussão', 'sensacao': 'tudo se completa', 'cena': 'remontagem, uma peça por vez'},
    {'id': 'descansa', 'ouve': 'a base cheia', 'sensacao': 'calma com ritmo', 'cena': 'o que acontece ao desligar'},
    {'id': 'queda', 'ouve': 'um acorde forte e, de repente, só o baixo', 'sensacao': 'aflição', 'cena': 'a queda e o estrago'},
    {'id': 'volta', 'ouve': 'baixo e chiados corridos', 'sensacao': 'recomeço', 'cena': 'a cena volta no tempo'},
    {'id': 'cheia', 'ouve': 'a bateria mais densa da música', 'sensacao': 'velocidade', 'cena': 'a máquina a toda'},
    {'id': 'placa', 'ouve': 'dois acordes que pedem a volta ao começo', 'sensacao': 'pergunta no ar', 'cena': 'a pergunta do fim'},
   ]},
  'reuso': {'tema': 'python -m audio tema hd_por_dentro <segundos> <saida.wav>', 'conferido_s': [8, 90], 'volta': False,
   'como': 'use a base sozinha embaixo de uma explicação; os sons que encaixam devem ser notas do acorde que toca (ESCADA e ACORDES_P07 no arquivo)',
   'ressalva': 'de 8 a 90 s foi conferido o encaixe, por cálculo; ninguém ouviu a base sozinha. O comando não emenda em volta: no vídeo, quem fecha a volta é a trilha da história, com partitura(fim=pl(13))'},
  # sai da partitura (python -m audio medido); audio/tests/test_sons.py recusa se ficar diferente. trecho: [de, até, batidas por minuto, quem toca]
  'medido': {'duracao_s': 28.0, 'volume_lufs': -16.0, 'tom': 'Lá menor', 'bpm': [120, 120], 'instrumentos': ['videogame'], 'presa_a': {'planos': 11, 'falas': []}, 'tema_de_20s': {'bpm': [120, 120], 'instrumentos': ['videogame']},
   'trechos': {
    'abertura': [0.0, 4.0, 120, ['videogame']],
    'motor': [4.0, 8.0, 120, ['videogame']],
    'disco': [8.0, 12.0, 120, ['videogame']],
    'cabeca': [12.0, 16.0, 120, ['videogame']],
    'braco': [16.0, 18.0, 120, ['videogame']],
    'remonta': [18.0, 20.0, 120, ['videogame']],
    'descansa': [20.0, 22.0, 120, ['videogame']],
    'queda': [22.0, 24.0, 120, ['videogame']],
    'volta': [24.0, 25.0, 120, ['videogame']],
    'cheia': [25.0, 26.0, 120, ['videogame']],
    'placa': [26.0, 28.0, 120, ['videogame']],
   }}},
]

R = {"b": ("bumbo", 1), "c": ("caixa", .8), "h": ("chimbal", .6), ".": None}
# colcheia por colcheia, de 18,00 a 19,75
ACORDES_P07 = "Am Am Am G C C F F".split()
ESCADA = "A3 C4 D4 E4 G4 A4 C5".split()      # 18,25 a 19,75
NOTAS = {"Am": "A C E", "G": "G B D", "C": "C E G", "F": "F A C", "Em": "E G B"}
BAIXO = {"Am": "A2", "G": "G2", "C": "C3", "F": "F2", "Em": "E2"}
# as inversões mais próximas: o arpejo quase não anda, e quem sobe a escada são os encaixes
ARPEJO = {"Am": ("C4", [0, 4, 9]), "G": ("B3", [0, 3, 8]), "C": ("C4", [0, 4, 7]), "F": ("C4", [0, 5, 9]), "Em": ("B3", [0, 5, 8])}


def _acordes(A, f, baixo=.9):
    grave = linha("triangulo", 0, 1, " ".join(BAIXO[a] for a in A), baixo, dur=.80)
    arpejo = [["pulso2", i, .86, ARPEJO[a][0], round(f * (1.1 if i % 4 == 0 else .9), 3), dict(arp=ARPEJO[a][1], arp_q=2, duty=.25, cai=5, fica=.45, some=1)] for i, a in enumerate(A)]
    return grave + arpejo


GROOVE = "b.h.c.h.b.hbc.h."      # semicolcheias


def _baixo(A, f):
    return [n for n in _acordes(A, .01, f) if n[0] == "triangulo"]


def _desloca(notas, e):
    return [[n[0], n[1] + e, *n[2:]] for n in notas]


def _bate(desenho, f):
    return bat("ruido", desenho, R, f, passo=.5)


def _tr(id_, o_que, a, b, tam, *partes, **k):
    return tr(id_, o_que, a, b, "corta", [bl(tam, *partes)], e_s=.25, tom="Lá menor", **k)


def _peca(trechos):
    return dict(nome="hd por dentro", letra="H", sala=.2, tema_db=3, acentos=[],
                mesa=dict(triangulo=dict(pos=(0, 1), nivel_db=0), pulso2=dict(pos=(0, 1), nivel_db=-7), ruido=dict(pos=(0, 1), nivel_db=-8)), trechos=trechos)


def partitura(fim=None):
    """A trilha dos doze planos. Acaba em Fá e Sol, que pedem o Lá menor do começo: o vídeo dá a volta.
    fim = o marco em que ela para. O compositor apaga os últimos 0,45 s do vídeo; quem quer a volta sem buraco põe um plano vazio depois do 12 e diz fim=pl(13)."""
    a = lambda s, f, b=.9: _acordes(s.split(), f, b)
    return _peca([
        _tr("abertura", "o HD gira e freia", pl(1), pl(3), 16, a("Am Am Am Am Am Am Am Am F F F F Am Am Am Am", .55), _bate(GROOVE + "b...h...b.......", .8)),
        _tr("motor", "as bobinas puxam o ímã", pl(3), pl(4), 16, a("Am Am Am Am Am Am Am Am Em Em Em Em Am Am Am Am", .22, .5), _bate("....h.......h..." * 2, .4)),
        _tr("disco", "o disco e os pontinhos", pl(4), pl(5), 16, a("Am Am Am Am Am Am Em Em Am Am Am Am F F F F", .45, .8), _bate(GROOVE * 2, .6)),
        # 13,5 a 14,25: só o baixo
        _tr("cabeca", "a cabeça voa; a música para e volta", pl(5), pl(6), 16, a("Am Am Am Am Am Am", .45, .8), _desloca(_baixo("Am Am Am".split(), .8), 6), _desloca(a("Am Am Am F F F F", .45, .8), 9), _bate("b.h.c.h.b.hb......h.b.hbc.h.b.hb", .6)),
        _tr("braco", "quem move o braço", pl(6), pl(7), 8, a("Am Am Am Am Em Em Em Em", .55), _bate(GROOVE, .8)),
        _tr("remonta", "tudo junto", pl(7), pl(8), 8, _acordes(ACORDES_P07, .28, .45), _bate("b..h...h...h...h", .35)),
        _tr("descansa", "onde ele descansa", pl(8), pl(9), 8, a("Am Am Am Am Am Am Am Am", .55), _bate(GROOVE, .8), sai="sala"),
        _tr("queda", "cai, e só o baixo fica", pl(9), pl(10), 8, a("F F F F", .55), _desloca(_baixo("Am Am Am Am".split(), .7), 4), _bate("b.h.c.h.........", .8)),
        _tr("volta", "a fita volta", pl(10), pl(11), 4, _baixo("Am Am Am Am".split(), .8), _bate("h.h.hhhh", .8)),
        _tr("cheia", "velocidade de verdade", pl(11), pl(12), 4, a("Am Am Am Am", .65), _bate("b.hbc.hb", 1.)),
        # sem uma saída marcada no último, o motor não toca o grupo dele e não avisa
        _tr("placa", "a pergunta do fim", pl(12), fim or {"fim_video": 0}, 8, a("F F F F G G G G", .6), _bate(GROOVE, .9), sai="sala")])


def tema(dur):
    """A base sozinha, de 8 s em diante: frases de 4 s em Lá menor, que alternam com Mi menor e Fá, e um Lá menor no fim."""
    if dur < 8:
        raise ValueError(f"o tema não cabe em {dur:g} s; use 8 s ou mais")
    n = int((dur - 1) // 4)
    frases = [("Am Am Am Am Em Em Em Em Am Am Am Am F F F F", .55, .8), ("Am Am Am Am F F F F Am Am Am Am G G G G", .6, .9)]
    T = [_tr(f"base{i + 1}", "a base", pl(1, 4 * i), pl(1, 4 * (i + 1)), 16, _acordes(frases[i % 2][0].split(), frases[i % 2][1]), _bate(GROOVE * 2, frases[i % 2][2])) for i in range(n)]
    return _peca(T + [_tr("fecho", "o acorde do fim", pl(1, 4 * n), {"fim_video": 0}, 2, _acordes(["Am", "Am"], .6), _bate("b...", .9), sai="sala")])
