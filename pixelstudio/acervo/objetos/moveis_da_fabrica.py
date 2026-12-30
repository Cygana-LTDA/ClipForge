"""A fábrica de colchões e o que aparece nela em cada mês: máquinas, colchões, nobreak gigante, rede, empilhadeira, São João, pilhas e a queda.
    Chame cores() antes de usar em outra sala. O lugar em que as peças nasceram está em acervo/lugares/fabrica.py."""
import numpy as np
from salas import *
from motor import acaso_v
FICHAS=[
 {'id': 'colchao', 'resumo': 'colchão deitado com costura em losangos e faixa colorida', 'canal': 'livre', 'codigo': 'colchao', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'pilha_de_colchoes', 'resumo': 'pilha de colchões num estrado, cada um um pouco fora do lugar', 'canal': 'livre', 'codigo': 'pilha', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'bordadeira_de_colchao', 'resumo': 'máquina larga que costura o pano do colchão em losangos', 'canal': 'livre', 'codigo': 'bordadeira', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'rolos_de_tecido', 'resumo': 'estante de ferro com rolos de tecido deitados', 'canal': 'livre', 'codigo': 'rolos_de_tecido', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'placar_do_mes', 'resumo': 'placar de parede com o mês; o texto vem do estado', 'canal': 'livre', 'codigo': 'placar_do_mes', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'janela_de_galpao', 'resumo': 'janela alta com dia, temporal ou noite lá fora', 'canal': 'livre', 'codigo': 'janelao', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'campanula_industrial', 'resumo': 'luminária de fábrica pendurada no teto', 'canal': 'livre', 'codigo': 'campanula', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'servidor_no_colchao', 'resumo': 'servidor em pé num colchão com rodinhas', 'canal': 'livre', 'codigo': 'carro_do_servidor', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'vidro_do_escritorio', 'resumo': 'esquadria da divisória de vidro entre o escritório e a fábrica', 'canal': 'livre', 'codigo': 'vidro_do_escritorio', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'canto_do_escritorio', 'resumo': 'aparador com gavetas, planta e miniatura de colchões', 'canal': 'livre', 'codigo': 'canto_do_escritorio', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'nobreak_gigante', 'resumo': 'nobreak do tamanho de um armário, num carrinho, com bateria no visor', 'canal': 'livre', 'codigo': 'nobreak_gigante', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'armario_de_rede', 'resumo': 'armário de rede com luzes vermelhas ou verdes', 'canal': 'livre', 'codigo': 'armario_de_rede', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'empilhadeira_menta', 'resumo': 'empilhadeira elétrica verde-menta, de lado, com um colchão no garfo', 'canal': 'livre', 'codigo': 'empilhadeira_menta', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'boleto_no_chao', 'resumo': 'boleto amassado, caído no chão', 'canal': 'livre', 'codigo': 'boleto_no_chao', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'bandeirinhas', 'resumo': 'duas voltas de bandeirinhas de São João na parede do fundo', 'canal': 'livre', 'codigo': 'bandeirinhas', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'posto_do_funcionario', 'resumo': 'mesa com monitor de lado e cadeira de rodinhas', 'canal': 'livre', 'codigo': 'posto_do_funcionario', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'colchao_de_surfe', 'resumo': 'colchão vermelho inclinado, para surfar em cima', 'canal': 'livre', 'codigo': 'prancha', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'pilha_que_tomba', 'resumo': 'pilha alta de colchões que tomba pelo estado, com o de cima solto', 'canal': 'livre', 'codigo': 'pilhao', 'cores': 'moveis_da_fabrica.cores'},
 {'id': 'colchoes_caidos', 'resumo': 'muitos colchões caídos, com vãos para as cabeças de quem está no meio', 'canal': 'livre', 'codigo': 'desabou', 'cores': 'moveis_da_fabrica.cores'},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'colchao': {'args': [0, 0, 3]},
 'pilha_de_colchoes': {'args': [0, 3, 5]},
 'bordadeira_de_colchao': {'args': [0, 4]},
 'rolos_de_tecido': {'args': [0, 4]},
 'placar_do_mes': {'args': [0, 0.8, 3]},
 'janela_de_galpao': {'args': [0, 0.4, 1.9, 1.7, 3]},
 'campanula_industrial': {'args': [0, 3, 1.6]},
 'servidor_no_colchao': {'args': [3]},
 'vidro_do_escritorio': {'args': []},
 'canto_do_escritorio': {'args': []},
 'nobreak_gigante': {'args': [3]},
 'armario_de_rede': {'args': [0, 3]},
 'empilhadeira_menta': {'args': [0, 4]},
 'boleto_no_chao': {'args': [0, 3]},
 'bandeirinhas': {'args': [-1.4, 8, 1.3, 3.5]},
 'posto_do_funcionario': {'args': [-0.3, 3]},
 'colchao_de_surfe': {'args': [0, 3]},
 'pilha_que_tomba': {'args': [14, 0, 4]},
 'colchoes_caidos': {'args': []},
}
LADO,FUNDO,TETO=5.2,12.5,5.4
def cores():
    rampa('fb_parede','#3E3444','#6E5A66','#A08488','#C8A8A0','#E0C8B8','#F2E2D0'); rampa('fb_barra','#1E3036','#35525A','#52767C','#76999C','#9CBAB8','#C4D8D2')
    rampa('fb_piso','#2A2632','#453F4E','#676070','#8A8290','#AAA2AA','#C8C0C2'); rampa('fb_ferro','#0E1016','#1C2028','#30363F','#4C545C','#6E767C','#9AA0A2')
    rampa('fb_pano','#6E6470','#A0949A','#CCBEB6','#E8DCCA','#F6EEDE','#FFFAF0'); rampa('fb_azul','#1E2A48','#34466E','#5470A0','#7E9CC4','#AAC2DC','#D2E0EC'); rampa('fb_rosa','#5A2434','#8A3C4C','#BC5E68','#DC8A8A','#EEB2AC','#F8D6CE'); rampa('fb_menta','#1E4440','#34685E','#589284','#86B8A6','#B2D6C4','#D8ECDE')
    rampa('fb_ceu','#141A34','#2A3860','#5A7EB0','#8CB4D6','#BCD8E6','#E6F0EE'); rampa('fb_luz','#6A4A2A','#A88246','#E0BE70','#F6DE9A','#FFF0C4','#FFFBEA'); rampa('fb_led','#0C2A1C','#14583A','#22945A','#40D080','#8CF4B4','#D8FFE4'); rampa('fb_vermelho','#2E0810','#5A0E18','#8E1420','#BE1622','#DA3A3C','#F0706A'); rampa('fb_papelao','#2E1E20','#5A3D2E','#8A6340','#B08856','#CCAA74','#E4CA9A')
def _tudo(q): return np.ones(len(q.u),bool)
def colchao(S,x,y,z,w=1.5,d=1.05,h=.26,cor='fb_azul',giro=0,tomba=0):
    """Colchão deitado: matelassê em losangos em cima, faixa colorida e vivo nas bordas."""
    def t(q):
        k=(q.face!='topo')&(q.face!='base'); q.pinta(k&(q.v>h*.30)&(q.v<h*.70),cor,soma=.02); q.pinta(k&(np.abs(q.v-h*.5)<np.maximum(q.fv*.5,.008))&(np.mod(q.u,.16)<.10),cor,soma=.16)
        q.pinta(k&((q.v<np.maximum(q.fv,.018))|(q.v>h-np.maximum(q.fv,.018))),cor,soma=-.06); f=q.face=='topo'; q.pinta(f&((np.mod(q.u+q.v,.26)<np.maximum(q.fu,.016))|(np.mod(q.u-q.v,.26)<np.maximum(q.fu,.016))),nivel=-1)
    return S.caixa(x,y,z,w,h,d,'fb_pano',.06,tex=t,giro=giro,tomba=tomba)
def pilha(S,x,z,n=6,w=1.5,d=1.05,h=.26,semente=1,y=.12):
    """Pilha de colchões num estrado; cada um um pouco fora do lugar."""
    if y>.05: S.caixa(x,0,z,w*.94,y,d*.9,'fb_papelao',-.05)
    C=('fb_azul','fb_rosa','fb_menta')
    for i in range(n): a=float(acaso_v(np.array([i]),semente,1)[0]); b=float(acaso_v(np.array([i]),semente,2)[0]); colchao(S,x+(a-.5)*.13,y+i*(h+.012),z+(b-.5)*.08,w,d,h,C[(i+semente)%3],giro=(b-.5)*5)
def bordadeira(S,x,z,w=2.5):
    """Máquina de matelassê: o pano entra pelo rolo de cima e sai costurado em losangos."""
    def painel(q): f=q.face=='frente'; fx(q,f&q.ret(.09,.62,.33,.80),'fb_led',1); fx(q,f&q.ret(.12,.70,.26,.73),'fb_led',4); fx(q,f&q.ret(.12,.65,.21,.68),'fb_led',3); [fx(q,f&q.ret(.09+i*.09,.46,.15+i*.09,.52),c,4) for i,c in enumerate(('fb_vermelho','fb_luz','fb_led'))]
    for s in (-1,1): S.caixa(x+s*(w/2+.21),0,z,.42,1.95,.9,'fb_barra',.06,tex=painel)
    def pano(q): f=(q.face=='frente'); q.pinta(f&((np.mod(q.u+q.v,.30)<np.maximum(q.fu,.02))|(np.mod(q.u-q.v,.30)<np.maximum(q.fu,.02))),nivel=-1)
    S.caixa(x,.50,z-.16,w,.92,.05,'fb_pano',.05,tex=pano); S.caixa(x,.34,z,w,.18,.55,'fb_ferro',.08)
    def viga(q): f=q.face=='frente'; q.pinta(f&(q.v<.05),'fb_ferro'); fx(q,f&(np.mod(q.u,.20)<.10)&(q.v>.10)&(q.v<.14),'fb_barra',5)
    S.caixa(x,1.42,z,w,.30,.62,'fb_barra',.10,tex=viga)
    for i in range(12): S.caixa(x-w/2+.12+i*(w-.24)/11,1.30,z-.22,.022,.12,.022,'fb_ferro',.32,sombra=False)
    S.cilindro(x,2.0-w/2,z,.21,w,'fb_pano',.02,tomba=90)
def rolos_de_tecido(S,x,z,w=1.7):
    """Estante com rolos de tecido deitados, a ponta redonda virada para a frente."""
    for s in (-1,1): S.caixa(x+s*w/2,0,z,.07,2.3,.7,'fb_ferro',.12)
    C=('fb_rosa','fb_azul','fb_menta','fb_pano','fb_vermelho')
    for j in range(3):
        S.caixa(x,.18+j*.72,z,w,.05,.7,'fb_ferro',.14)
        for i in range(4):
            c=C[(i*2+j*3)%5]; S.cilindro(x-w/2+.27+i*.39,.23+j*.72-.18,z,.17,.64,c,.05,incl=-90,tex=lambda q:fx(q,(q.face=='topo')&(np.hypot(q.u-.17,q.v-.17)<.05),'fb_papelao',4))
def placar_do_mes(S,x,y,z=FUNDO):
    """Placar de virar com o mês. estado={'mes': dict(txt='ABR')}."""
    def t(q): f=q.face=='frente'; fx(q,f,'fb_pano',4); letreiro(q,f,str(q.est.get('txt','DEZ')),('fb_vermelho',3),.60,y=.44); fx(q,f&(np.abs(q.v-.43)<np.maximum(q.fv*.5,.01)),'fb_pano',2)
    with S.nome('mes'): S.caixa(x,y-.08,z-.05,2.10,1.02,.08,'fb_ferro',.04,sombra=False); S.caixa(x,y,z-.12,1.90,.86,.06,'fb_pano',.1,tex=t,sombra=False)
def janelao(S,x,y,w=1.9,h=1.7,z=FUNDO):
    """Janela alta com o tempo lá fora. estado={'janelas': dict(tempo='temporal', raio=1)}."""
    S.caixa(x,y-.07,z-.03,w+.14,h+.14,.06,'fb_ferro',.12,sombra=False)
    def t(q):
        f=q.face=='frente'; T=q.est.get('tempo','dia')
        if T=='dia': fx(q,f,'fb_ceu',3); fx(q,f&(q.v<h*.42),'fb_ceu',4); c=np.zeros(len(q.u),bool)
        else: fx(q,f,'fb_ceu',4 if q.est.get('raio',0) else (1 if T=='temporal' else 0))
        if T=='dia':
            for a,b,r in ((.42,1.15,.17),(.62,1.20,.22),(.86,1.14,.16),(1.42,.72,.14),(1.60,.75,.18)): c|=(np.hypot(q.u-a,(q.v-b)*1.35)<r)
            fx(q,f&c,'fb_ceu',5)
        elif T=='temporal': fx(q,f&(np.mod(q.u*1.+q.v*.35+q.est.get('chove',0.)*0,.17)<.022)&(np.mod(q.v+q.est.get('chove',0.)*3.+np.floor(q.u/.17)*.23,.5)<.26),'fb_ceu',3)
        fx(q,f&(q.grade(q.u,q.fu,w/3)|(np.abs(q.v-h*.55)<np.maximum(q.fv*.6,.02))),'fb_ferro',2)
    S.caixa(x,y,z-.075,w,h,.03,'fb_ceu',.1,tex=t,sombra=False)
def campanula(S,x,z,y=3.55):
    """Luminária industrial pendurada."""
    S.cilindro(x,y+.26,z,.014,TETO-y-.26,'fb_ferro',sombra=False); S.cilindro(x,y,z,.34,.26,'fb_barra',.05,r2=.07,sombra=False,tex=lambda q:(fx(q,q.face=='base','fb_luz',5),fx(q,(q.face=='lado')&(q.v<.04),'fb_luz',4))); S.lampada(x,y-.15,z,.26,3.0)
def carro_do_servidor(S,z=5.6):
    """O servidor em pé num colchão com rodinhas. estado={'carro': dict(x=metros)}; a fumaça sai de FUMACA + x."""
    def serv(q):
        f=q.face=='frente'; q.pinta(f&q.moldura(.03,.03,q.w-.03,q.h-.03),nivel=1)
        for i in range(5):
            v=.12+i*.185; fx(q,f&q.ret(.07,v,q.w-.07,v+.135),'fb_ferro',1); fx(q,f&q.ret(.10,v+.05,.13,v+.085),'fb_vermelho',5); fx(q,f&q.ret(.17,v+.05,.20,v+.085),'fb_luz' if i%2 else 'fb_vermelho',4); q.pinta(f&q.ret(.27,v+.03,q.w-.10,v+.10)&(np.mod(q.u,.05)<.025),'fb_ferro',soma=.10)
    with S.nome('carro',pivo=(0,0,z)):
        for a in (-.72,.72):
            for b in (-.34,.34): S.cilindro(a,.0,z+b-.03,.085,.06,'fb_ferro',.05,incl=-90)
        S.caixa(0,.17,z,1.72,.07,.92,'fb_ferro',.10); colchao(S,0,.24,z,1.80,.98,.30,'fb_rosa')
        S.caixa(.10,.52,z,.66,1.08,.56,'fb_ferro',.13,tex=serv); S.caixa(-.95,.17,z,.05,.95,.05,'fb_ferro',.15); S.caixa(-.95,1.10,z,.05,.05,.70,'fb_vermelho',.05)
FUMACA=(.10,1.58,5.6)
def vidro_do_escritorio(S,z=2.05,peitoril=.42):
    """Divisória de vidro do escritório: só a esquadria; o vidro é o reflexo que `brilho_do_vidro` desenha por cima da cena."""
    for x in (-.66,.70,-2.1,2.15): S.caixa(x,0,z,.045,3.6,.06,'fb_barra',-.06,sombra=False)
    S.caixa(0,0,z,6,peitoril,.10,'fb_barra',-.02,sombra=False); S.caixa(0,peitoril,z-.02,6,.04,.18,'fb_barra',.12,sombra=False); S.caixa(0,2.12,z,6,.05,.07,'fb_barra',-.04,sombra=False)
def canto_do_escritorio(S,z=1.72):
    """O que fica entre a dona e o vidro: aparador, planta, miniatura de colchão, pastas do ano e o encosto da cadeira dela."""
    def gav(q): f=q.face=='frente'; q.pinta(f&(q.grade(q.u,q.fu,.42)),nivel=-1); fx(q,f&(np.abs(np.mod(q.u,.42)-.21)<.05)&(np.abs(q.v-q.h+.09)<.008),'fb_luz',2)
    S.caixa(0,-.40,z,3.,.70,.34,'fb_papelao',-.05,tex=gav); S.caixa(0,.30,z,3.04,.03,.38,'fb_papelao',.10)
    colchao(S,.47,.33,z,.17,.12,.035,'fb_azul'); colchao(S,.475,.368,z,.17,.12,.035,'fb_rosa'); colchao(S,.465,.406,z,.17,.12,.035,'fb_menta')
    S.cilindro(-.48,.33,z,.05,.09,'fb_rosa',.05,r2=.062)
    for a,c,h_ in ((-34,-.07,.20),(-14,-.03,.27),(8,.01,.30),(26,.05,.24),(44,.08,.17)): S.caixa(-.48+c,.40,z,.028,h_,.012,'fb_menta',-.10,tomba=-a,sombra=False)
def nobreak_gigante(S,z=5.6):
    """Nobreak do tamanho de um armário, num carrinho. estado={'nobreak': dict(x=, ligado=1)}."""
    def f_(q):
        f=q.face=='frente'; on=q.est.get('ligado',0); q.pinta(f&q.moldura(.04,.04,q.w-.04,q.h-.04),nivel=1); letreiro(q,f,'NOBREAK',('fb_pano',5),.17,x=q.w/2,y=1.38)
        fx(q,f&q.ret(.30,.72,1.10,1.22),'fb_ferro',0); n=4 if on else 1
        for i in range(4): fx(q,f&q.ret(.36+i*.17,.80,.49+i*.17,1.14),'fb_led' if i<n and on else 'fb_vermelho' if i<n else 'fb_ferro',4 if i<n else 2)
        fx(q,f&q.ret(1.10,.88,1.15,1.06),'fb_ferro',0); q.pinta(f&(q.v>.14)&(q.v<.56)&(np.mod(q.v,.09)<.04)&(q.u>.2)&(q.u<q.w-.2),'fb_ferro',soma=.0)
    with S.nome('nobreak',pivo=(0,0,z)):
        for a in (-.55,.55):
            for b in (-.30,.30): S.cilindro(a,0,z+b-.03,.085,.06,'fb_ferro',.05,incl=-90)
        S.caixa(0,.17,z,1.5,.07,.86,'fb_ferro',.1); S.caixa(0,.24,z,1.42,1.62,.74,'fb_barra',-.12,tex=f_)
def armario_de_rede(S,x=-1.08,z=4.95):
    def t(q):
        f=q.face=='frente'; on=q.est.get('ligado',0); fx(q,f&q.ret(.06,.10,q.w-.06,q.h-.30),'fb_ferro',1); letreiro(q,f,'REDE',('fb_pano',5),.13,y=q.h-.15)
        for i in range(5):
            for j in range(4): fx(q,f&q.ret(.10+j*.105,.20+i*.17,.17+j*.105,.27+i*.17),'fb_led' if on else 'fb_vermelho',4 if (on or (i+j)%2) else 2)
    with S.nome('rede'): S.caixa(x,0,z,.56,1.30,.50,'fb_barra',-.10,tex=t); S.caixa(x+.30,.44,z-.10,.06,.16,.16,'fb_luz',.05,sombra=False)
def empilhadeira_menta(S,x=1.30,z=6.5):
    """Empilhadeira elétrica, de lado, com o garfo para a direita e um colchão em cima. estado={'empilhadeira': dict(x=)}."""
    with S.nome('empilhadeira',pivo=(x,0,z)):
        for a,r in ((-.46,.21),(.42,.24)): S.cilindro(x+a,.0,z-.36,r,.12,'fb_ferro',-.02,incl=-90,tex=lambda q:fx(q,(q.face=='topo')&(np.hypot(q.u-.22,q.v-.22)<.09),'fb_pano',3))
        S.caixa(x-.10,.22,z,1.36,.44,.80,'fb_menta',-.05); S.caixa(x-.56,.60,z,.44,.42,.78,'fb_menta',.02); S.caixa(x-.14,.66,z,.36,.10,.5,'fb_ferro',.05); S.caixa(x-.34,.70,z,.10,.46,.5,'fb_ferro',.05)
        for a in (-.72,.44): S.caixa(x+a,.62,z,.06,1.36,.70,'fb_ferro',.10)
        S.caixa(x-.14,1.96,z,1.24,.07,.80,'fb_menta',.05); S.caixa(x+.70,.05,z,.09,2.30,.62,'fb_ferro',.16); S.caixa(x+1.15,.34,z,.95,.06,.5,'fb_ferro',.2); colchao(S,x+1.2,.40,z,1.1,.9,.24,'fb_rosa'); S.cilindro(x-.14,2.03,z,.07,.10,'fb_luz',.1,sombra=False,tex=lambda q:fx(q,_tudo(q),'fb_vermelho',4))
def boleto_no_chao(S,x=.42,z=5.15):
    """O boleto depois do corte, amassado no chão. estado={'caido': dict(visivel=False)} enquanto ele está no anzol."""
    def t(q): f=q.face=='topo'; fx(q,f,'fb_pano',5); fx(q,f&(q.v>q.h*.62),'fb_luz',2); fx(q,f&(q.v<q.h*.5)&(np.mod(q.u,.09)<.05)&(q.u>.08)&(q.u<q.w-.08),'fb_ferro',1)
    with S.nome('caido'): S.caixa(x,0,z,.86,.02,.62,'fb_pano',.1,tex=t,giro=12); S.caixa(x+.40,.01,z-.1,.12,.10,.4,'fb_pano',.0,tomba=24)
def bandeirinhas(S,x0=-4.8,n=25,topo=4.35,z0=FUNDO):
    """Duas voltas de bandeirinhas de São João na parede do fundo: x0= onde começa, n= quantas, topo= altura da volta de trás."""
    C=('fb_vermelho','fb_luz','fb_azul','fb_menta','fb_rosa')
    for j,(y,z) in enumerate(((topo,z0-.3),(topo-.35,z0-.6))):
        for i in range(n):
            x=x0+i*.40; h=y+.55*((x*.42+.6*j)%2-1)**2-.25
            def t(q,c=C[(i+j*2)%5]): f=q.face=='frente'; fx(q,f,c,4 if c!='fb_vermelho' else 3); fx(q,f&(q.v<.16-np.abs(q.u-.14)*1.15),'fb_parede',3)
            S.caixa(x,h,z,.28,.34,.01,'fb_pano',tex=t,sombra=False)
def posto_do_funcionario(S,x=-.42,z=5.9):
    """Mesa com monitor de lado, e a cadeira de rodinhas. estado={'cadeira': dict(x=)}."""
    S.caixa(x+.62,.70,z,.95,.05,.70,'fb_papelao',.12)
    for a in (.20,1.04): S.caixa(x+a,0,z,.05,.70,.60,'fb_ferro',.1)
    S.caixa(x+.82,.75,z,.24,.03,.24,'fb_ferro',.1); S.caixa(x+.84,.78,z,.04,.16,.04,'fb_ferro',.1); S.caixa(x+.80,.88,z,.06,.42,.60,'fb_ferro',.08); S.caixa(x+.44,.75,z,.16,.025,.42,'fb_ferro',.2)
    with S.nome('cadeira',pivo=(x,0,z)):
        S.caixa(x,.40,z,.46,.07,.46,'fb_vermelho',-.02); S.caixa(x-.24,.52,z,.06,.50,.42,'fb_vermelho',-.02); S.cilindro(x,.10,z,.03,.30,'fb_ferro'); S.caixa(x,.07,z,.46,.04,.10,'fb_ferro',.1)
        for a in (-.20,.20): S.cilindro(x+a,0,z-.08,.05,.05,'fb_ferro',incl=-90)
def prancha(S,x=-.28,z=4.95):
    """O colchão de surfe. estado={'prancha': dict(x=, y=)}."""
    with S.nome('prancha',pivo=(x,.76,z)): colchao(S,x,.76,z,1.55,.62,.22,'fb_vermelho',tomba=-9)
PX_,PZ=.95,7.3
def _camada(S,i,x,z,C): a=float(acaso_v(np.array([i]),7,1)[0])-.5; colchao(S,x+a*.10-.012*i*i*.5,.10+i*.272,z,1.5,1.05,.26,C[i%3])
def pilhao(S,n=14,x=PX_,z=PZ):
    """A pilha mais alta da fábrica, tombando para a esquerda. estado={'pilhao': dict(tomba=graus)}; o de cima é outro grupo: 'solto'."""
    C=('fb_rosa','fb_azul','fb_menta')
    with S.nome('pilhao',pivo=(x-.70,.1,z)):
        for i in range(n-1): _camada(S,i,x,z,C)
    with S.nome('solto',pivo=(x-.70,.1,z)): _camada(S,n-1,x,z,C)
    S.caixa(x,0,z,1.42,.10,.95,'fb_papelao',-.05)
    for i,xx in enumerate((-1.25,.05,1.35)): [colchao(S,xx,j*.27,6.35,1.28,.62,.26,C[(i+j)%3]) for j in range(3)]      # o degrau da fileira de trás
def desabou(S):
    """Os colchões depois da queda, em camadas: atrás, no meio e na frente, com vãos para as 11 cabeças."""
    C=('fb_rosa','fb_azul','fb_menta')
    L=[(-1.5,.10,7.6,8,6),(.10,.25,7.7,-6,-3),(1.6,.10,7.6,5,-6),(-1.35,.36,6.35,6,5),(.0,.30,6.4,-5,-4),(1.35,.40,6.35,7,3),(-1.4,.0,6.3,0,0),(0.,.0,6.3,0,0),(1.4,.0,6.3,0,0),(-1.15,.20,4.95,-7,-5),(.12,.12,4.9,5,3),(1.25,.22,4.95,-6,6),(-1.1,-.08,4.85,3,0),(.2,-.10,4.8,0,0),(1.3,-.08,4.85,-3,0)]
    for i,(x,y,z,g,b) in enumerate(L): colchao(S,x,y,z,1.46,.62,.25,C[i%3],giro=g,tomba=b)
