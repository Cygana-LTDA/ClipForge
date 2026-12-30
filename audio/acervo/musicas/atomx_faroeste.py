"""O tema da AtomX: faroeste cômico, com assobio, violão e guitarra. Tema próprio: SI mi fá# SOL—, em Mi menor, que volta em
maior quando o problema se resolve. `partitura()` é a trilha de «Duelo no galpão»; `tema(dur)`, o tema sozinho.
Só notas: quem toca é audio/compor/partitura.py. Nenhuma amostra e nenhuma gravação."""
from audio.compor.notas import ac, bat, bl, fl, linha, mel, pl, tr

FICHAS=[
 {'id': 'atomx_faroeste', 'nome': 'Duelo no galpão, faroeste cômico', 'resumo': 'música da AtomX: faroeste cômico em Mi menor, com assobio, violão e guitarra', 'canal': 'atomx',
  'feita_para': 'Duelo no galpão', 'direitos': 'código próprio, sem amostra',
  'aprovacao': {'palavras': 'Aprovados', 'data': '2026-12-28', 'onde': 'à pergunta «A música e os efeitos da AtomX ficaram bons?», com o vídeo e as vozes de teste'},
  'descricao': {'de': 'agente que compôs, pela partitura; não foi ouvida por ele',
   'genero': ['faroeste', 'faroeste cômico', 'trilha de cinema'],
   'clima': ['engraçado', 'tenso', 'heroico', 'ensolarado'],
   'energia': {'nivel': 'média', 'muda': 'quase parada nos olhares; dispara no galope e cala de repente; volta alegre quando tudo funciona; fecha num acorde maior'},
   'serve_para': ['duelo ou disputa boba levada a sério', 'chegada de quem resolve', 'instalação ou obra que dá certo', 'história da AtomX'],
   'evita': ['drama a sério ou luto', 'cena romântica', 'fundo discreto para uma explicação longa: ela para e volta muitas vezes'],
   'trechos': [
    {'id': 'chegada', 'ouve': 'quatro notas de assobio sobre um acorde de violão', 'sensacao': 'alguém chegou para brigar', 'cena': 'abertura, apresentação do lugar'},
    {'id': 'olhos_dela', 'ouve': 'uma nota só de guitarra, com contrabaixo', 'sensacao': 'ameaça', 'cena': 'close de olhos'},
    {'id': 'olhos_dele', 'ouve': 'outra nota de guitarra, meio tom acima', 'sensacao': 'a ameaça responde', 'cena': 'close do adversário'},
    {'id': 'encara', 'ouve': 'surdo como um coração, e a guitarra segurando uma nota', 'sensacao': 'os dois se medem', 'cena': 'encarada, até uma frase quebrar o clima'},
    {'id': 'montagem', 'ouve': 'tambores num golpe por corte, e a guitarra subindo', 'sensacao': 'cada vez mais perto', 'cena': 'cortes rápidos de mãos e olhos'},
    {'id': 'saque', 'ouve': 'rufo curto de caixa', 'sensacao': 'fôlego preso', 'cena': 'instante antes da correria'},
    {'id': 'corrida', 'ouve': 'galope de violão e contrabaixo, com o tema no trompete', 'sensacao': 'disparada', 'cena': 'corrida até o mesmo lugar'},
    {'id': 'forasteiro', 'ouve': 'o assobio inteiro sobre o violão', 'sensacao': 'o herói apareceu', 'cena': 'silhueta na porta, chegada de quem resolve'},
    {'id': 'botas', 'ouve': 'violão dedilhado, com um contrabaixo por passo', 'sensacao': 'calma de quem sabe', 'cena': 'alguém anda devagar até a câmera'},
    {'id': 'fila', 'ouve': 'contrabaixo e violão em ponta de pé, com estalo de dedos', 'sensacao': 'curiosidade', 'cena': 'procurar, medir, seguir alguém em fila'},
    {'id': 'planta', 'ouve': 'violão subindo em maior', 'sensacao': 'a ideia aparece', 'cena': 'plano no papel, desenho da solução'},
    {'id': 'obra', 'ouve': 'o tema em maior na guitarra, com galope e bateria', 'sensacao': 'mão na massa', 'cena': 'instalação, conserto, tempo que passa'},
    {'id': 'pontos', 'ouve': 'vibrafone, uma nota para cada luz', 'sensacao': 'vai acendendo', 'cena': 'luzes ou itens que ligam um a um'},
    {'id': 'pegou', 'ouve': 'galope em maior com o trompete', 'sensacao': 'vitória', 'cena': 'funcionou, comemoração'},
    {'id': 'agacha', 'ouve': 'surdo cada vez mais forte', 'sensacao': 'lá vem', 'cena': 'antes de um puxão ou de uma revelação'},
    {'id': 'sem_x', 'ouve': 'um acorde aberto de violão', 'sensacao': 'resolvido', 'cena': 'frase de efeito'},
    {'id': 'por_do_sol', 'ouve': 'o assobio em maior sobre o galope manso', 'sensacao': 'missão cumprida', 'cena': 'o herói vai embora'},
    {'id': 'pao', 'ouve': 'a mesma nota de guitarra do começo', 'sensacao': 'vai começar de novo', 'cena': 'a disputa volta por uma bobagem'},
    {'id': 'pao_dela', 'ouve': 'a guitarra meio tom acima', 'sensacao': 'a ameaça responde', 'cena': 'close de olhos'},
    {'id': 'pao_dele', 'ouve': 'a guitarra grave e o surdo', 'sensacao': 'no limite', 'cena': 'instante antes da piada'},
    {'id': 'nota_errada', 'ouve': 'a guitarra erra a nota e escorrega', 'sensacao': 'ué', 'cena': 'alguém tira o motivo da briga'},
    {'id': 'assinatura', 'ouve': 'o assobio e um acorde maior de violão', 'sensacao': 'fim de faroeste', 'cena': 'última imagem, logotipo'},
   ]},
  'reuso': {'tema': 'python -m audio tema atomx_faroeste <segundos> <saida.wav>', 'conferido_s': [8, 90], 'volta': False,
   'como': 'num vídeo novo da marca, use o tema sozinho: ele alterna o assobio em menor e o galope em maior, e acaba no acorde. Para a música acompanhar viradas, copie a partitura para a pasta da história e troque os marcos',
   'ressalva': 'de 8 a 90 s foi conferido o encaixe, por cálculo; ninguém ouviu o tema sozinho, e ele não emenda em volta: para durar mais, gere com mais segundos'},
  # sai da partitura (python -m audio medido); audio/tests/test_sons.py recusa se ficar diferente. trecho: [de, até, batidas por minuto, quem toca]
  'medido': {'duracao_s': 45.9, 'volume_lufs': -16.0, 'tom': 'Mi menor', 'bpm': [102, 215], 'instrumentos': ['assobio', 'bumbo', 'caixa', 'contrabaixo', 'estalo de dedos', 'guitarra surf', 'prato', 'surdo', 'tambor', 'trompete com surdina', 'vibrafone', 'violão'], 'presa_a': {'planos': 22, 'falas': ['f02', 'f11']}, 'tema_de_20s': {'bpm': [203, 203], 'instrumentos': ['assobio', 'bumbo', 'caixa', 'contrabaixo', 'guitarra surf', 'prato', 'trompete com surdina', 'violão']},
   'trechos': {
    'chegada': [0.0, 1.6, None, ['assobio', 'violão']],
    'olhos_dela': [1.6, 3.2, None, ['contrabaixo', 'guitarra surf']],
    'olhos_dele': [3.2, 5.2, None, ['contrabaixo', 'guitarra surf']],
    'encara': [5.2, 6.8, 115, ['contrabaixo', 'guitarra surf', 'surdo']],
    'montagem': [8.8, 10.7, None, ['contrabaixo', 'guitarra surf', 'tambor']],
    'saque': [10.7, 11.2, None, ['caixa']],
    'corrida': [11.2, 11.9, 286, ['caixa', 'contrabaixo', 'trompete com surdina', 'violão']],
    'forasteiro': [14.9, 16.7, 137, ['assobio', 'violão']],
    'botas': [16.7, 19.4, 102, ['contrabaixo', 'violão']],
    'fila': [21.3, 24.2, 108, ['contrabaixo', 'estalo de dedos', 'violão']],
    'planta': [24.2, 26.5, 206, ['contrabaixo', 'violão']],
    'obra': [26.5, 28.7, 215, ['bumbo', 'caixa', 'contrabaixo', 'guitarra surf', 'violão']],
    'pontos': [28.7, 30.4, None, ['contrabaixo', 'vibrafone', 'violão']],
    'pegou': [30.4, 32.2, 229, ['caixa', 'contrabaixo', 'prato', 'trompete com surdina', 'violão']],
    'agacha': [32.2, 33.0, None, ['contrabaixo', 'surdo']],
    'sem_x': [33.0, 34.2, None, ['contrabaixo', 'violão']],
    'por_do_sol': [34.2, 36.2, 125, ['assobio', 'contrabaixo', 'violão']],
    'pao': [38.4, 40.2, None, ['contrabaixo', 'guitarra surf']],
    'pao_dela': [40.2, 40.8, None, ['contrabaixo', 'guitarra surf']],
    'pao_dele': [40.8, 42.0, None, ['contrabaixo', 'guitarra surf', 'surdo']],
    'nota_errada': [42.0, 42.6, None, ['guitarra surf']],
    'assinatura': [44.2, 45.9, None, ['assobio', 'contrabaixo', 'guitarra surf', 'prato', 'violão']],
   }}},
]

X = {"x": ("", 1), "o": ("", .55)}; EST = {"x": ("junto", 1)}; PRA = {"x": ("conduz", 1), "f": ("fecha", 1), "o": ("fecha", .6)}
SUR = {"x": ("solto", 1), "o": ("solto", .6)}
FIM = {"fim_video": 0}
SAQUE, BATE = pl(12, .5), pl(12, 1.27)      # começam a correr; os dois se espremem no X
ARRANCA = pl(23, .74)                       # a fita sai do chão
PEGA = pl(29, .45)                          # a mão leva o pão de queijo


def nota_de_duelo(n, grave, f=.8):
    return bl(1, [["surf", 0, 1.9, n, f, {}], ["baixo", 0, 1.7, grave, .62, {}]])


def galope(e, raiz, acorde):      # tum, tacatá
    return [["baixo", e, 1.6, raiz, .72, {}], ["nylon", e + 2, .8, acorde.split(), .5, {"rasga": 5}], ["nylon", e + 3, .8, acorde.split(), .42, {"rasga": -5}]]


MESA = dict(assobio=dict(pos=[-.2, 2.2], nivel_db=0, difuso=.34, ar=3), nylon=dict(pos=[-.5, 1.3], nivel_db=-2, ar=4), surf=dict(pos=[.3, 1.4], nivel_db=0, mola=.45, ar=3), baixo=dict(pos=[0, 1.3], nivel_db=-2, difuso=.12, ar=2),
            trompete=dict(pos=[.5, 2.0], nivel_db=-2, ar=4), vibrafone=dict(pos=[-.4, 1.8], nivel_db=-2, ar=6), surdo=dict(pos=[0, 1.8], nivel_db=-4), tom=dict(pos=[.2, 1.8], nivel_db=-2), bumbo=dict(pos=[0, 1.8], nivel_db=-5),
            caixa=dict(pos=[.1, 1.9], nivel_db=-6, ar=2), prato=dict(pos=[.7, 2.0], nivel_db=-9, ar=2), estalo=dict(pos=[.6, 1.5], nivel_db=-7, ar=3))

def _assinatura():
    return [bl(1, mel("assobio", .08, "B4:.2 E5:.2 F#5:.17 G#5:.85", .66), ac("nylon", .0, 1.6, "E2 B2 E3 G#3 B3 E4", .6, rasga=30), [["surf", .65, 1.0, "E3", .5, {}], ["baixo", 0, 1.5, "E2", .6, {}], ["prato", .65, 1, "conduz", .35, {}]])]


def partitura():
    """A trilha de «Duelo no galpão», presa aos 30 planos dela e às falas f02 e f11."""
    corte = [0, .5, .917, 1.25, 1.583, 1.75]      # mãos e olhos: os seis cortes da montagem
    t = [
        tr("chegada", "o assobio chama o duelo", pl(1), pl(2), "livre", [bl(1, mel("assobio", .10, "B4:.22 E5:.22 F#5:.18 G5:.8", .62), ac("nylon", 0, 1.5, "E2 B2 E3 G3", .5, rasga=28))], tom="Mi menor", canta=["assobio"]),
        tr("olhos_dela", "uma nota de guitarra", pl(2), pl(3), "livre", [nota_de_duelo("E3", "E2")], tom="Mi menor"),
        tr("olhos_dele", "outra nota, meio tom acima", pl(3), pl(4), "livre", [nota_de_duelo("F3", "F2")], tom="Mi menor"),
        tr("encara", "coração batendo no surdo, até ele olhar o tablet", pl(4), fl(2, .44), "corta", [bl(4, [["baixo", 0, 3, "E2", .7, {}], ["surf", 0, 3.6, "B2", .6, {}]], bat("surdo", "xo..", SUR, .8))], "seco", e_s=.26, tom="Mi menor"),
        tr("montagem", "um golpe em cada corte, cada vez mais perto", pl(6), pl(12), "livre",
           [bl(1, [["tom", c, .3, ("baixo", "medio", "baixo", "medio", "alto", "alto")[i], .72 + .05 * i, {}] for i, c in enumerate(corte)],
               [["surf", c, d, n, .55 + .06 * i, {}] for i, (c, d, n) in enumerate(zip(corte, (.48, .4, .32, .32), ("E3", "F3", "G3", "A3")))], [["surf", 1.583, .33, "B3", .85, {"palheta": .055}], ["baixo", 0, 1.9, "E2", .6, {}]])], tom="Mi menor"),
        tr("saque", "a caixa segura o fôlego", pl(12), SAQUE, "livre", [bl(1, [["caixa", round(.04 + i * .055, 3), .05, "", .22 + .06 * i, {}] for i in range(8)])], tom="nenhum"),
        tr("corrida", "o galope dispara e bate de frente", SAQUE, BATE, "corta", [bl(8, galope(0, "E2", "B3 E4 G4"), galope(4, "D2", "A3 D4 F#4"), mel("trompete", 0, "B4:1 E5:1 F#5:1 G5:3 F#5:1 D5:1", .8), bat("caixa", "x.oxx.ox", X, .55))], "seco", e_s=.105, tom="Mi menor", canta=["trompete"]),
        tr("forasteiro", "o assobio inteiro contra o sol", pl(14), pl(15), "corta", [bl(8, mel("assobio", 0, "B4:1 E5:1 F#5:1 G5:3 F#5:1/ D5:1", .7), ac("nylon", 0, 7, "E2 B2 E3 G3 B3", .55, rasga=34), ac("nylon", 6, 2, "D3 A3 D4", .42, rasga=20))], e_s=.219, tom="Mi menor", canta=["assobio"]),
        tr("botas", "um dedilhado por passo, até «técnica?»", pl(15), pl(16), "corta", [bl(8, [["baixo", 0, 3.6, "E2", .66, {}], ["baixo", 4, 3.6, "D2", .6, {}]], linha("nylon", 0, 1, ". B3 E4 G4 . A3 D4 F#4", .4, 1.8))], "seco", e_s=.295, tom="Mi menor"),
        tr("fila", "os três andam em ponta de pé", pl(17), pl(18), "corta", [bl(10, linha("baixo", 0, 1, "E2 . G2 . A2 . A#2 . B2 .", .66, .7), linha("nylon", 0, 1, "E3 . G3 . A3 . A#3 . B3 .", .42, .6), bat("estalo", ".x.x.x.x.x", EST, .6))], "seco", e_s=.277, balanco=.5, tom="Mi menor"),
        tr("planta", "a ideia sobe pelo violão", pl(18), pl(20), "corta", [bl(8, linha("nylon", 0, 1, "G3 B3 D4 G4 B4 G4 D4 B3", .5, 2.4), [["baixo", 0, 7, "G2", .6, {}]]), bl(8, linha("nylon", 0, 1, "A3 C4 E4 A4 D4 F#4 A4 D5", .54, 2.4), [["baixo", 0, 3.8, "C2", .6, {}], ["baixo", 4, 3.8, "D2", .64, {}]])],
           e_s=.1458, tom="Sol maior"),
        tr("obra", "o tema em maior, com palmas de obra", pl(20), pl(21, .15), "corta", [bl(8, galope(0, "G2", "B3 D4 G4"), galope(4, "D2", "A3 D4 F#4"), mel("surf", 0, "D4:1 G4:1 A4:1 B4:3 A4:1 G4:1", .7), bat("bumbo", "x...x...", X, .7), bat("caixa", "..x...x.", X, .5)),
                                                                                    bl(8, galope(0, "C2", "C4 E4 G4"), galope(4, "D2", "A3 D4 F#4"), mel("surf", 0, "E4:2 G4:2 F#4:2 A4:2", .7), bat("bumbo", "x...x...", X, .7), bat("caixa", "..x...xx", X, .5))], e_s=.1395, tom="Sol maior", canta=["surf"]),
        tr("pontos", "uma nota para cada ponto que acende", pl(21, .15), pl(22), "livre", [bl(1, [["vibrafone", round(i * .32, 2), 1.6 - i * .3, n, .62 + .05 * i, {}] for i, n in enumerate("G4 B4 D5 G5".split())], [["baixo", 0, 1.5, "G2", .55, {}]], ac("nylon", 1.0, .65, "D3 A3 D4 F#4", .5, rasga=22))], tom="Sol maior", canta=["vibrafone"]),
        tr("pegou", "o galope volta em festa", pl(22), pl(23), "ajusta", [bl(8, galope(0, "G2", "B3 D4 G4"), galope(4, "C2", "C4 E4 G4"), mel("trompete", 0, "D5:1 G5:1 A5:1 B5:3 A5:1 G5:1", .62), bat("caixa", "x.oxx.ox", X, .42), bat("prato", "x...x...", PRA, .5)),
                                                                                  bl(2, galope(0, "D2", "A3 D4 F#4")[:2], min=0, max=6)], "seco", e_s=.125, faixa=[.10, .16], tom="Sol maior", canta=["trompete"]),
        tr("agacha", "o surdo espera o puxão", pl(23), ARRANCA, "livre", [bl(1, [["surdo", round(i * .185, 3), .1, "solto", .4 + .12 * i, {}] for i in range(4)], [["baixo", 0, .7, "D2", .5, {}]])], "seco", tom="Ré"),
        tr("sem_x", "um acorde aberto embaixo da frase", ARRANCA, pl(24), "livre", [bl(1, ac("nylon", 0, 1.2, "G2 D3 G3 B3 D4", .5, rasga=20), [["baixo", 0, 1.2, "G2", .5, {}]])], tom="Sol maior"),
        tr("por_do_sol", "o assobio em maior, o herói vai embora", pl(24), pl(25), "corta", [bl(8, mel("assobio", 0, "D5:1 G5:1 A5:1 B5:3 A5:1/ G5:1", .7), galope(0, "G2", "B3 D4 G4"), galope(4, "C2", "C4 E4 G4"))], "sala", e_s=.24, tom="Sol maior", canta=["assobio"]),
        tr("pao", "a mesma nota de guitarra do começo", pl(26), pl(27), "livre", [nota_de_duelo("E3", "E2")], tom="Mi menor"),
        tr("pao_dela", "meio tom acima", pl(27), pl(28), "livre", [nota_de_duelo("F3", "F2")], tom="Mi menor"),
        tr("pao_dele", "a nota mais grave, e o surdo", pl(28), PEGA, "livre", [bl(1, [["surf", 0, 1.15, "B2", .85, {}], ["baixo", 0, 1.1, "B1", .65, {}]], [["surdo", s, .1, "solto", .7, {}] for s in (.3, .6, .9)])], "seco", tom="Mi menor"),
        tr("nota_errada", "a guitarra erra a nota e escorrega", PEGA, fl(11, 0, -.02), "livre", [bl(1, [["surf", 0, .5, ["D#4", "E4"], .9, {"mergulha": -9}]])], "sala", tom="nenhum"),
        tr("assinatura", "o tema fecha em maior", pl(30), FIM, "livre", _assinatura(), "sala", tom="Mi maior", canta=["assobio"]),
    ]
    return dict(motor="trechos", letra="A", nome="Duelo no galpão, faroeste cômico", sala=.62, tema_db=3, trechos=t, mesa=MESA,
                acentos=[[SAQUE, "o galope"], [BATE, "corte seco"], [pl(16), "silêncio de comédia"], [pl(21, .15), "primeiro ponto"], [ARRANCA, "a fita sai"], [PEGA, "nota errada"], [pl(30), "assinatura"]])


def tema(dur):
    """O tema da marca num vídeo de `dur` segundos (de 8 em diante): o assobio em menor, o galope, a volta em maior e o acorde final."""
    corpo = dur - 1.75
    assobio = [bl(8, mel("assobio", 0, "B4:1 E5:1 F#5:1 G5:3 F#5:1/ D5:1", .7), galope(0, "E2", "B3 E4 G4"), galope(4, "D2", "A3 D4 F#4"))]
    menor = [bl(8, mel("trompete", 0, "B4:1 E5:1 F#5:1 G5:3 F#5:1 D5:1", .7), galope(0, "E2", "B3 E4 G4"), galope(4, "D2", "A3 D4 F#4"), bat("caixa", "x.oxx.ox", X, .5))]
    maior = [bl(8, mel("surf", 0, a, .7), galope(0, g, c), galope(4, "D2", "A3 D4 F#4"), bat("bumbo", "x...x...", X, .7), bat("caixa", b, X, .5))
             for a, g, c, b in (("D4:1 G4:1 A4:1 B4:3 A4:1 G4:1", "G2", "B3 D4 G4", "..x...x."), ("E4:2 G4:2 F#4:2 A4:2", "C2", "C4 E4 G4", "..x...xx"))]
    volta = 8 * .24 + 24 * .15
    n, mais = min(((n, m) for n in range(1, int(dur / 4) + 2) for m in (0, 1)), key=lambda q: abs(corpo - q[0] * volta - q[1] * 8 * .24))
    k = corpo / (n * volta + mais * 8 * .24)
    if not .85 <= k <= 1.17:
        raise ValueError(f"o tema não cabe em {dur:g} s; use 8 s ou mais")
    t, out = 0.0, []

    def poe(id_, o_que, blocos, e_s, **op):
        nonlocal t
        ate = t + sum(b["tam"] for b in blocos) * e_s * k
        out.append(tr(id_, o_que, pl(1, round(t, 4)), pl(1, round(ate, 4)), "ajusta", blocos, e_s=e_s, faixa=[round(e_s * .82, 4), round(e_s * 1.18, 4)], **op))
        t = ate
    for i in range(1, n + 1):
        poe(f"assobio{i}", "o assobio em menor", assobio, .24, tom="Mi menor", canta=["assobio"])
        poe(f"galope{i}", "o galope, com o tema no trompete", menor, .15, tom="Mi menor", canta=["trompete"])
        poe(f"maior{i}", "o tema em maior, na guitarra", maior, .15, tom="Sol maior", canta=["surf"])
    if mais:
        poe("despedida", "o assobio volta", assobio, .24, tom="Mi menor", canta=["assobio"])
    out.append(tr("assinatura", "o tema fecha em maior", pl(1, round(t, 4)), FIM, "livre", _assinatura(), "sala", tom="Mi maior", canta=["assobio"]))
    return dict(motor="trechos", letra="A", nome="Faroeste cômico: o tema", sala=.62, tema_db=3, trechos=out, acentos=[], mesa=MESA)
