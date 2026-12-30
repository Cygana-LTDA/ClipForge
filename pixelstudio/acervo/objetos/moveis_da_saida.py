"""Móveis do escritório em dois andares da Lotus: a escada, as luzes, os interruptores e o telefone vermelho. O lugar em que eles nasceram está em acervo/lugares/saida.py.
As medidas da escada valem para quem anda nela: degrau(x, cima) dá a altura e o z do degrau, e LUGAR, onde cabem 11 pessoas. Chame cores() antes de usar um móvel em outra sala."""
from salas import *
FICHAS=[
 {'id': 'escada_dois_lances', 'nome': 'escada em dois lances', 'resumo': 'escada de escritório em dois lances, com patamar e corrimão', 'canal': 'livre', 'cores': 'moveis_da_saida.cores'},
 {'id': 'fio_de_luzes', 'nome': 'pisca-pisca da escada', 'resumo': 'pisca-pisca que acompanha a lateral da escada', 'canal': 'livre', 'cores': 'moveis_da_saida.cores'},
 {'id': 'porta_saida', 'nome': 'porta da saída', 'resumo': 'porta vermelha da rua, no alto da escada', 'canal': 'livre', 'cores': 'moveis_da_saida.cores'},
 {'id': 'pendente', 'nome': 'luminária pendente', 'resumo': 'luminária de cúpula preta, com o miolo aceso', 'canal': 'livre', 'cores': 'moveis_da_saida.cores'},
 {'id': 'arandela', 'resumo': 'luz de parede, na parede da esquerda', 'canal': 'livre', 'cores': 'moveis_da_saida.cores'},
 {'id': 'interruptores', 'resumo': 'quatro teclas de luz na parede; cada uma aperta sozinha', 'canal': 'livre', 'cores': 'moveis_da_saida.cores'},
 {'id': 'calendario', 'nome': 'calendário', 'resumo': 'folhinha de destacar, com o mês e o dia que se pedir', 'canal': 'livre', 'cores': 'moveis_da_saida.cores'},
 {'id': 'mesa_do_telefone', 'resumo': 'mesa baixa com «LOTUS SQUAD» na frente', 'canal': 'lotus', 'cores': 'moveis_da_saida.cores'},
 {'id': 'telefone_vermelho', 'resumo': 'telefone vermelho de mesa, com tecla de viva-voz e luz de toque', 'canal': 'livre', 'cores': 'moveis_da_saida.cores'},
 {'id': 'caixa_de_natal', 'nome': 'caixa de Natal', 'resumo': 'caixa de papelão com os enfeites de Natal guardados', 'canal': 'livre', 'cores': 'moveis_da_saida.cores'},
 {'id': 'armario_da_escada', 'nome': 'armário da escada', 'resumo': 'armário baixo de gavetas com pastas, no vão da escada', 'canal': 'livre', 'cores': 'moveis_da_saida.cores'},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'escada_dois_lances': {'args': [], 'sala': {'esq': -4, 'dir': 4, 'fundo': 7.2, 'teto': 6.4}},
 'fio_de_luzes': {'args': [], 'sala': {'esq': -4, 'dir': 4, 'fundo': 7.2, 'teto': 6.4}},
 'porta_saida': {'args': [], 'sala': {'esq': -4, 'dir': 4, 'fundo': 7.0, 'teto': 6.4}},
 'pendente': {'args': [0, 2.2, 3], 'sala': {'esq': -4, 'dir': 4, 'teto': 6.4}},
 'arandela': {'args': [3.0], 'sala': {'esq': -2.35, 'dir': 3}, 'camera': {'giro': -40}},
 'interruptores': {'args': [], 'sala': {'esq': -2.35, 'dir': 3}, 'camera': {'x': -0.6, 'z': 3.2, 'giro': -62}},
 'calendario': {'args': [], 'sala': {'esq': -2.35, 'dir': 3}, 'camera': {'x': -0.6, 'z': 3.2, 'giro': -68}},
 'mesa_do_telefone': {'args': []},
 'telefone_vermelho': {'args': [], 'camera': {'y': 1.6, 'incl': -14}},
 'caixa_de_natal': {'args': [0, 3], 'camera': {'y': 1.6}},
 'armario_da_escada': {'args': [], 'sala': {'esq': -4, 'dir': 4, 'fundo': 7.2}},
}

ESQ,DIR,FUNDO,TETO=-2.35,2.35,7.,6.4
PASSO,SOBE=.30,.19; X0,X1=-1.75,1.25; PATAMAR=11*SOBE; ALTO=21*SOBE; Z1,Z2=5.75,6.55      # lance de baixo (z 5,75) e de cima (z 6,55)
FONE=(.50,.76,3.62)
def degrau(x,cima=False):
    """(altura, z) do degrau em x, no lance de baixo ou no de cima."""
    if x>=X1: return PATAMAR,Z1
    if cima: return (ALTO,Z2) if x<X1-9*PASSO else (PATAMAR+SOBE*(int((X1-x)/PASSO+1e-6)+1),Z2)
    return (0.,Z1) if x<X0 else (SOBE*(int((x-X0)/PASSO+1e-6)+1),Z1)
# um lugar para cada um dos 11, de baixo (perto do telefone) para a porta
LUGAR=[(-1.60,0),(-1.,0),(-.4,0),(.2,0),(.8,0),(1.50,0),(.5,1),(-.1,1),(-.7,1),(-1.3,1),(-1.92,1)]

# peças ----------------------------------------------------------------------------------------------------------------------------
def escada_dois_lances(S):
    def piso(q): fx(q,(q.face=='frente')&(q.v>q.h-np.maximum(.035,q.fv)),'ul_vermelho',3); q.pinta((q.face=='frente')&(q.v<=q.h-np.maximum(.035,q.fv)),'ul_ferro',soma=.02)
    k=dict(tex=piso)
    with S.nome('escada'):
        with S.junto():
            for i in range(10): h=(i+1)*SOBE; b=max(0.,h-SOBE-.16); S.caixa(X0+(i+.5)*PASSO,b,Z1,PASSO,h-b,.80,'ul_degrau',.02,**k)
            S.caixa((X1+DIR)/2,PATAMAR-.30,(Z1+Z2)/2,DIR-X1,.30,1.60,'ul_degrau',.02,**k)
        with S.junto():
            for i in range(9): h=PATAMAR+(i+1)*SOBE; S.caixa(X1-(i+.5)*PASSO,h-SOBE-.16,Z2,PASSO,SOBE+.16,.80,'ul_degrau',.02,**k)
            a=X1-9*PASSO; S.caixa((ESQ+a)/2,ALTO-.30,Z2,a-ESQ,.30,.80,'ul_degrau',.02,**k)
        L=9*PASSO; an=float(np.degrees(np.arctan2(SOBE,PASSO))); S.caixa(X1-L/2,PATAMAR+4.5*SOBE+.92,FUNDO-.09,L/np.cos(np.radians(an)),.045,.05,'ul_ferro',.05,tomba=-an,sombra=False)      # corrimão na parede, atrás das pessoas
        for i in (1,4.5,8): S.caixa(X1-i*PASSO,PATAMAR+i*SOBE+.84,FUNDO-.05,.03,.09,.06,'ul_ferro',sombra=False)
        S.caixa(1.55,0,Z1-.30,.10,PATAMAR-.30,.10,'ul_ferro',.05)
def fio_de_luzes(S):
    """Pisca-pisca na lateral do lance de cima. estado={'pisca': dict(luz=0)} apaga."""
    def t(q): fx(q,np.ones(len(q.u),bool),'luz',4)
    with S.nome('pisca'):
        for i in range(19): x=X1-.1-i*.146; h=PATAMAR+(X1-x)/PASSO*SOBE; S.caixa(x,h-.30-.05*abs(np.sin(i*np.pi/3)),Z2-.43,.035,.045,.02,'luz',tex=t,sombra=False)
def porta_saida(S,x=-1.90,w=.78,h=1.98):
    """Porta da rua no alto. estado={'porta_saida': dict(luz=0)} apaga a placa de saída."""
    def folha_(q):
        f=q.face=='frente'; v=f&q.ret(.14,.75,q.w-.14,q.h-.16); fx(q,v,'ul_noite',2); fx(q,v&(np.abs((q.u-.2)-(q.v-1.)*.5)<.05),'ul_noite',3); q.pinta(f&q.moldura(.12,.73,q.w-.12,q.h-.14),nivel=1); q.pinta(f&q.ret(.12,.10,q.w-.12,.55)&q.moldura(.12,.10,q.w-.12,.55),nivel=1); fx(q,f&q.ret(q.w-.12,.86,q.w-.06,1.04),'ul_metal',4)
    S.caixa(x,ALTO,FUNDO-.02,w+.16,h+.08,.06,'ul_ferro',.10,sombra=False)
    with S.nome('porta_rua'): S.caixa(x,ALTO,FUNDO-.06,w,h,.05,'ul_vermelho',.0,tex=folha_,sombra=False)
def pendente(S,x,y,z,r=.21):
    """Cúpula preta com miolo aceso."""
    S.cilindro(x,y+.20,z,.012,TETO-y-.20,'ul_ferro',sombra=False); S.cilindro(x,y,z,r,.20,'ul_ferro',.12,r2=.05,sombra=False,tex=lambda q:(fx(q,(q.face=='lado')&(q.v<.045),'luz',4),fx(q,q.face=='base','luz',5))); S.cilindro(x,y-.05,z,.075,.06,'luz',r2=.09,sombra=False,tex=lambda q:fx(q,np.ones(len(q.u),bool),'luz',5)); S.lampada(x,y-.1,z,.30,2.4)
def arandela(S,z,y=2.35):
    """Luz de parede do lado esquerdo."""
    S.caixa(ESQ+.05,y-.07,z,.10,.14,.10,'ul_ferro',.1,sombra=False); S.cilindro(ESQ+.15,y-.12,z,.085,.24,'luz',r2=.11,sombra=False,tex=lambda q:fx(q,np.ones(len(q.u),bool),'luz',4)); S.lampada(ESQ+.25,y,z,.30,1.9)
def interruptores(S,z=4.35,y=1.12):
    """Quatro teclas, uma por fileira. estado={'tecla0': dict(aperta=1)} desliga a de cima."""
    S.caixa(ESQ+.012,y-.03,z,.024,.50,.21,'ul_metal',.08,sombra=False)
    for i in range(4):
        def t(q,i=i): d=q.est.get('aperta',0); f=q.face=='dir'; q.pinta(f&((q.v<q.h/2) if not d else (q.v>=q.h/2)),nivel=-1); fx(q,f&q.ret(q.w-.030,q.h/2-.008,q.w-.014,q.h/2+.008),*(('ul_vermelho',4) if not d else ('ul_ferro',2)))
        with S.nome(f'tecla{i}'): S.caixa(ESQ+.034,y+.345-i*.115,z,.022,.092,.155,'ul_papel',.04,tex=t,sombra=False)
def calendario(S,z=3.98,y=1.18):
    """Folhinha de destacar. estado={'folhinha': dict(mes='JAN', dia='1')} troca a data."""
    def t(q):
        f=q.face=='dir'; h=float(np.max(q.h)); fx(q,f&(q.v>h-.115),'ul_vermelho',3); letreiro(q,f,str(q.est.get('mes','DEZ')),('ul_papel',5),.052,y=h-.058); letreiro(q,f,str(q.est.get('dia','31')),('ul_ferro',1),.150,y=.165,tam='g'); fx(q,f&(np.abs(q.v-.045)<q.fv*.6)&(q.u>.05)&(q.u<q.w-.05),'ul_papel',2)
    S.caixa(ESQ+.008,y-.03,z,.016,.46,.34,'ul_ferro',.1,sombra=False)
    with S.nome('folhinha'): S.caixa(ESQ+.022,y,z,.014,.40,.29,'ul_papel',.10,tex=t,sombra=False)
def mesa_do_telefone(S,x=.56,z=3.68,w=1.22,d=.56,h=.76):
    def frente(q):
        f=q.face=='frente'; fx(q,f&(q.v<.07),'ul_ferro',0); fx(q,f&(np.abs(q.v-h+.10)<np.maximum(q.fv*.6,.010)),'ul_vermelho',3); letreiro(q,f,'LOTUS',('ul_papel',5),.105,x=.345,y=.38); letreiro(q,f,'SQUAD',('ul_vermelho',4),.105,x=.885,y=.38)
    with S.nome('mesa'): S.caixa(x,0,z,w,h-.05,d,'ul_ferro',.10,tex=frente); S.caixa(x,h-.05,z,w+.08,.05,d+.08,'ul_degrau',.10)
def telefone_vermelho(S,p=FONE):
    """O telefone. estado: 'telefone' (mexe tudo), 'monofone' (visivel, y, tomba), 'botao_viva' (aceso=1), 'luz_toque' (aceso=1)."""
    x,y,z=p
    def corpo(q):
        f=q.face=='topo'
        for i in range(3):
            for j in range(4): fx(q,f&q.ret(.018+i*.034,.020+j*.029,.044+i*.034,.041+j*.029),'ul_papel',5)
    def viva(q):
        a=q.est.get('aceso',0); f=q.face=='topo'; h=float(np.max(q.h)); fx(q,f,'ul_vermelho' if a else 'ul_papel',4 if a else 5); [letreiro(q,f,x,('ul_papel',5) if a else ('ul_ferro',0),.028,y=h*k) for x,k in (('VIVA',.72),('VOZ',.27))]
    def luz_(q): a=q.est.get('aceso',0); fx(q,np.ones(len(q.u),bool),'ul_vermelho',5 if a else 1)
    with S.nome('telefone',pivo=(x,y,z)),S.em(x,z,y,0):
        S.caixa(0,0,0,.27,.030,.24,'ul_vermelho',-.05); S.caixa(0,.02,.045,.25,.085,.10,'ul_vermelho',-.10,sombra=False)
        with S.em(0,-.005,.055,0,-30):      # o painel inclinado, com as teclas
            S.caixa(0,0,0,.255,.050,.200,'ul_vermelho',-.07,tex=corpo)
            with S.nome('botao_viva'): S.caixa(.062,.05,-.020,.112,.012,.100,'ul_papel',tex=viva,sombra=False)
            with S.nome('luz_toque'): S.caixa(.062,.05,.058,.112,.012,.022,'luz',tex=luz_,sombra=False)
        for a in (-1,1): S.caixa(a*.075,.085,.085,.040,.070,.050,'ul_vermelho',-.02)
        with S.nome('monofone'),S.junto(): S.caixa(0,.175,.085,.250,.034,.044,'ul_vermelho',.0); S.caixa(-.112,.142,.085,.062,.040,.062,'ul_vermelho',-.04); S.caixa(.112,.142,.085,.062,.040,.062,'ul_vermelho',-.04)
        cabo(S,[(-.125-.0052*i,.030+.014*np.cos(i*1.9)-.0005*i,.03-.0035*i+.012*np.sin(i*1.9)) for i in range(48)],.0042,'ul_vermelho',2)
def caixa_de_natal(S,x,z,giro=0):
    """O Natal já guardado: caixa aberta com bolas e festão."""
    def t(q): letreiro(q,q.face=='frente','NATAL',('ul_ferro',1),.125,y=.15); q.pinta((q.face!='topo')&(np.abs(q.u-q.w/2)<.03)&(q.v>.24),nivel=1)
    with S.nome('caixa_natal'),S.em(x,z,0,giro):
        S.caixa(0,0,0,.52,.30,.38,'papelao',.03,tex=t); S.caixa(0,.30,0,.47,.004,.33,'papelao',-.30,sombra=False)
        for a,b,c,r in ((-.15,.05,'ul_vermelho',.075),(.02,-.03,'ul_metal',.068),(.17,.04,'ul_vermelho',.070),(.06,.10,'ul_papel',.060)): S.cilindro(a,.28,b,r,.055,c,.02,r2=r*1.05); S.cilindro(a,.335,b,r*1.05,.045,c,.12,r2=r*.45)
        for s_ in (-1,1): S.caixa(s_*.33,.27,0,.17,.012,.38,'papelao',.08,tomba=s_*-26)
def armario_da_escada(S):
    """Armário baixo com pastas no vão da escada."""
    def gav(q): f=q.face=='frente'; q.pinta(f&(q.grade(q.u,q.fu,.36)|q.grade(q.v,q.fv,.29)),nivel=-1); fx(q,f&(np.abs(np.mod(q.u,.36)-.18)<.05)&(np.abs(np.mod(q.v,.29)-.20)<np.maximum(q.fv*.6,.008)),'ul_metal',4)
    S.caixa(.62,0,6.35,1.08,.87,.45,'ul_ferro',.12,tex=gav)
    for i,(a,c) in enumerate(((.25,'ul_vermelho'),(.34,'ul_papel'),(.43,'ul_metal'),(.52,'ul_vermelho'))): S.caixa(a,.87,6.32,.075,.30-.02*(i%2),.26,c,.05)

def cores():
    rampa('ul_parede','#33293A','#5C4A50','#8A7068','#B29482','#CDB299','#E4CEB2'); rampa('ul_piso','#1E161C','#35262A','#523A36','#6F4F42','#8C6850','#A98564'); rampa('ul_degrau','#2A1C20','#4C3230','#744C3E','#9C6A4E','#BE8A62','#DCAE80')
    rampa('ul_ferro','#0B0B12','#16171F','#24262F','#363942','#50535B','#74767A'); rampa('ul_vermelho','#2E0810','#5A0E18','#8E1420','#BE1622','#DA3A3C','#F0706A'); rampa('ul_metal','#2A2C36','#4A4D57','#70737A','#989A9A','#BEBDB4','#E2DDCE')
    rampa('ul_papel','#5A535C','#8A8286','#B3AAA4','#D3C9BA','#E8DFCC','#F6F0E0'); rampa('ul_noite','#070A18','#0D1430','#16234A','#243A66','#3C5A86','#6A8AAA')
