"""Sala de espera clara, com cadeiras, balcão, porta com visor e frente de vidro para a rua. Lugares: recepcao_chuva e recepcao_sol.
Peças soltas (chame cores() antes): cadeira_espera(S, x, z, giro) e cartaz_raio (textura de «raio X» de computador, para quadro(..., tex=cartaz_raio)).
Controle: entrada 0..1. Grupos: porta, visor dict(aceso=), cadeiras, relogio, planta, balcao, aviso. Outra placa: ambiente('x')(lambda: recepcao.recepcao(True, 'CLÍNICA', 'SALA 1'))."""
from . import _raiz
from salas import *
from motor import acaso_v,cidade
def cores():
    """Neutros claros, de consultório: casa (parede), casa2 (barrado), piso_casa, tampo e gaveta."""
    rampa('casa','#4B4552','#7B7480','#ABA4A4','#CDC8C1','#DEDACF','#EEEADF'); rampa('casa2','#443E4B','#6F6875','#918C8E','#B0AEA9','#C6C5BC','#DBD8CC')
    rampa('piso_casa','#3A3641','#5E5963','#86818A','#A9A5A4','#C6C2B9','#DEDACE'); rampa('tampo','#4A4550','#7D7680','#ADA6A3','#CDC7BC','#E2DDD0','#F5F1E4'); rampa('gaveta','#3A3641','#5C5660','#837C80','#A8A19D','#C3BDB3','#DBD6C9')
def cartaz_raio(q):
    """Cartaz de «raio X» de um computador, humor de consultório."""
    f=q.face=='frente'; m=f&q.ret(.07,.20,q.w-.07,q.h-.08); fx(q,m,'azul',1); c=q.w/2; fx(q,m&q.ret(c-.13,.30,c+.13,.70),'azul',4); fx(q,m&q.ret(c-.11,.32,c+.11,.68),'azul',2)
    d=np.hypot(q.u-c,q.v-.43); fx(q,m&(np.abs(d-.075)<np.maximum(q.fu*.6,.008)),'papel',4); fx(q,m&(d<.02),'papel',4)
    for k in range(4): fx(q,m&(np.abs(q.v-.56-k*.03)<np.maximum(q.fv*.5,.005))&(np.abs(q.u-c)<.08),'papel',3)
    fx(q,f&q.ret(.09,.09,q.w-.09,.12),'preto',3); fx(q,f&q.ret(.09,.145,q.w-.2,.165),'metal',3)

CADEIRAS=(-1.95,-1.37,-.79,-.21); ZC=5.02; PORTA=1.22
def cadeira_espera(S,x,z,giro=0):
    with S.em(x,z,0,giro):
        with S.junto(): S.caixa(0,.40,0,.46,.05,.42,'tampo',.06); S.caixa(0,.50,.20,.46,.38,.04,'tampo',.04,incl=8)
        S.caixa(0,.34,.04,.06,.06,.30,'metal')
def recepcao(sol=False,placa='RECEPÇÃO',porta='LAB'):
    """placa = letreiro da parede do fundo; porta = a plaquinha em cima da porta."""
    S=Sala(cx=90,horiz=158,olho=1.45); cores(); S.amb,S.forca=(.34,.50) if sol else (.31,.50); ESQ,DIR,F,T=-2.45,2.35,5.5,3.05; FR=-1.5
    rampa('nuvem',*(('#6FA3C4','#86B6D0','#A6CCDA','#CBE0DE','#E9EEDF','#FBF6E4') if sol else ('#55606E','#6C7886','#8592A0','#9FAAB2','#B6BEC1','#CDD2CF'))); rampa('lajota',*(('#4A4652','#6E6870','#98908E','#BEB4A6','#DCD2BD','#F2EAD3') if sol else ('#23283A','#343B4E','#4C5566','#69737F','#89929A','#ACB3B5')))
    def par(q,a,f,lado):
        q.pinta(lado,soma=.06); b=lado&(q.y<1.10); q.pinta(b,'casa2'); q.pinta(b&q.grade(a,f,.30),nivel=-1); q.pinta(lado&q._fio(q.y,q.fv,1.12,.045),cor=('preto',3)); q.pinta(lado&q._fio(q.y,q.fv,1.165,.01),cor=('casa',5)); q.pinta(lado&(q.y<.10),cor=('preto',2))
        q.pinta(lado&(q.y>T-.42)&(q.y<T-.42+np.maximum(q.fv,.02)),nivel=-1)
    def piso(q):
        t=q.face=='topo'; i,j=np.floor(q.x/.5).astype(int),np.floor(q.z/.5).astype(int); q.pinta(t,soma=.04+.05*((i+j)%2)); q.pinta(t&((i+j)%2==0)&(q.z>-1.5),nivel=-1); q.pinta(t&(q.grade(q.x,q.fu,.5)|q.grade(q.z,q.fv,.5)),nivel=-1)
        g=(np.abs(q.x-PORTA+.0)<.045)&(q.z>1.2)|(np.abs(q.z-1.2)<.045)&(q.x>.35)&(q.x<PORTA+.045)|(np.abs(q.x-.35)<.045)&(q.z<1.2); q.pinta(t&g,cor=('vermelho',3))      # a linha no chão, como a de hospital, que leva à porta do fundo
    k=dict(sombra=False); S.esq,S.dir,S.fundo,S.teto,S.esp=ESQ,DIR,F,T,.2; L=DIR-ESQ; M=(DIR+ESQ)/2; P=F-FR
    S.caixa(M,0,F+.1,L+.4,T,.2,'casa',tex=lambda q:par(q,q.x,q.fu,q.face=='frente'),**k)
    with S.nome('parede_esq'): S.caixa(ESQ-.1,0,(F+FR)/2,.2,T,P,'casa',tex=lambda q:par(q,q.z,q.fu,q.face=='dir'),**k)
    with S.nome('parede_dir'): S.caixa(DIR+.1,0,(F+FR)/2,.2,T,P,'casa',.10,tex=lambda q:par(q,q.z,q.fu,q.face=='esq'),**k)
    S.caixa(M,-.1,(F+FR)/2,L+.4,.1,P+.4,'piso_casa',tex=piso,**k); S.caixa(M,T,(F+FR)/2,L+.4,.1,P+.4,'casa',tex=lambda q:(q.pinta(q.face=='base',cor=('casa',3)),q.pinta((q.face=='base')&(q.grade(q.x,q.fu,.8)|q.grade(q.z,q.fv,.8)),cor=('casa',2))),**k)
    # frente envidraçada: vitrine, porta de correr e a rua lá fora
    with S.junto():
        for a,b,y0,y1 in((ESQ-.2,-2.05,0,T),(-2.05,-.60,0,.55),(-2.05,-.60,2.35,T),(-.60,-.35,0,T),(-.35,1.05,2.35,T),(1.05,DIR+.2,0,T)): S.caixa((a+b)/2,y0,FR-.1,b-a,y1-y0,.2,'casa',tex=lambda q:par(q,q.x,q.fu,q.face=='tras'),**k)
    porta_vidro(S,.35,FR-.05,180,w=1.38,h=2.27,nome='entrada',fundo=('nuvem',4)); reflexos(S,-1.325,.55,FR-.05,1.45,1.8,180)
    for a in(-2.05,-1.325,-.60): S.caixa(a,.55,FR-.05,.05,1.8,.07,'preto',.1)
    for a in(.55,2.30): S.caixa(-1.325,a,FR-.05,1.45,.05,.07,'preto',.1)
    with S.nome('aviso'): quadro(S,1.68,1.35,FR,180,w=1.0,h=.40,mat='preto',moldura='metal',texto='ABERTO',cor=('led',4),alt=.17)
    S.caixa(0,-.14,FR-3.2,14,.12,6.0,'lajota',tex=lambda q:(q.pinta((q.face=='topo')&(q.grade(q.x,q.fu,.55)|q.grade(q.z,q.fv,.55)),nivel=-1)),**k).espelho=3 if not sol else 0; S.caixa(0,-.14,FR-9.4,14,.10,6.4,'asfalto',.05,**k)
    with S.em(0,FR-9.0,0,180):
        fachada(S,-2.2,0,4.2,4.2,mat='tijolo',vaos=[],tijolo=True); fachada(S,2.4,0,4.6,3.4,mat='azulao',vaos=[])
        for a,m in((-3.1,'luz'),(-1.5,'luz'),(1.3,'luz'),(3.1,'luz')): S.caixa(a,.8,-.03,1.1,1.3,.06,'papel',tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.07,.07,q.w-.07,q.h-.07),'luz' if not sol else 'vidro',2 if not sol else 4),q.pinta((q.face=='frente')&(np.abs(q.u-q.w/2)<.03),'papel')))
        toldo(S,-2.3,2.6,0,w=3.2)
    poste(S,1.8,FR-2.6,h=4.,aceso=not sol); arvore(S,-3.0,FR-3.2,alt=3.2)
    # parede do fundo
    with S.nome('cadeiras'):
        S.caixa((CADEIRAS[0]+CADEIRAS[-1])/2,.30,ZC+.05,2.2,.05,.06,'metal'); [S.caixa(a,0,ZC+.05,.05,.30,.05,'metal') or S.caixa(a,0,ZC+.03,.07,.025,.44,'metal') for a in(-1.75,-.41)]
        for a in CADEIRAS: cadeira_espera(S,a,ZC)
    quadro(S,-1.08,1.66,F,w=1.7,h=.42,mat='preto',moldura='metal',texto=placa,cor=('papel',5),alt=.17)
    with S.nome('relogio'): relogio(S,.24,2.12,F,r=.21,hora=4.5)
    bebedouro(S,.30,5.25)
    with S.nome('visor'):
        def vis(q): f=q.face=='frente'; d=np.hypot(q.u-q.w/2,q.v-1.52); fx(q,f&(d<.215),'metal',3); fx(q,f&(d<.18),'luz' if q.est.get('aceso',1) else 'casa2',4 if q.est.get('aceso',1) else 2); fx(q,f&(d<.18)&(q.v<1.44)&(np.abs(q.u-q.w/2)<.10),'casa',2); fx(q,f&(d<.18)&(np.mod(q.u-q.v*.6,.22)<.035),'papel',5); fx(q,f&q.ret(.10,.10,q.w-.10,.32),'metal',3)
        porta_parede(S,PORTA,F,0,w=.92,h=2.12,mat='gaveta',batente='preto',nome='porta',tex=vis,fora=('casa',4))
    quadro(S,PORTA,2.30,F,w=.86,h=.28,mat='preto',moldura='metal',texto=porta,cor=('luz',4),alt=.153)
    # esquerda: planta, cartaz e revistas; direita: balcão com computador, sineta e prateleira
    n=len(S.pecas)      # a luz vem de fora da parede esquerda: quadro pendurado nela jogaria sombra no meio do piso
    quadro(S,ESQ,1.42,4.1,-90,w=.7,h=.95,mat='papel',tex=cartaz_raio); quadro(S,ESQ,1.45,2.6,-90,w=.9,h=.7,mat='azul',moldura='metal',tex=lambda q:(fx(q,(q.face=='frente')&(np.abs(q.v-.35-.16*np.exp(-((np.mod(q.u,.45)-.22)/.03)**2)+.1*np.exp(-((np.mod(q.u,.45)-.29)/.03)**2))<np.maximum(q.fv*.8,.014))&(q.u>.06)&(q.u<q.w-.06),'led',4)))
    for p in S.pecas[n:]: p.sombra=False
    with S.nome('planta'): vaso(S,-2.08,3.55,.20,.40,'preto'); planta_redonda(S,-2.08,3.55,alt=1.5,r=.2,h=.4,fr=.13,vaso='preto')
    with S.nome('balcao'):
        balcao(S,2.0,2.7,90,w=2.0,h=1.02,d=.62,mat='gaveta',tampo='tampo',faixa='preto'); monitor(S,2.05,2.35,1.02,-60,w=.5,h=.32,tela='ligada'); S.cilindro(1.86,1.02,3.1,.05,.02,'metal',.1); S.cilindro(1.86,1.04,3.1,.045,.04,'ambar',.1,r2=.012); papeis(S,1.95,3.42,1.02,80); vaso_redondo(S,1.95,1.95,1.02,.09,.13,'preto'); planta_redonda(S,1.95,1.95,1.02,alt=.42,r=.09,h=.13,fr=.05,vaso='preto')
    prateleira(S,DIR,1.75,2.7,90,w=1.3,mat='tampo')
    with S.nome('porta_guarda'): S.cilindro(-.05,0,FR+.42,.13,.48,'metal',.05,aberto=('topo',)); [S.caixa(-.05+a,.1,FR+.42+b,.03,.72,.03,c,tomba=g) for a,b,c,g in((-.03,.02,'vermelho',8),(.04,-.02,'azulao',-9),(.0,.04,'preto',3))]
    tapete(S,.35,FR+.55,1.3,.75,'preto','metal',.06)
    n=len(S.pecas)
    for a in(1.2,3.8): luminaria_tubo(S,-.1,a,w=2.2,forca=.10,raio=3.)
    for p in S.pecas[n:]: p.sombra=False      # a sombra dos tubos caía no meio do piso, sem dono
    if sol: S.sol=dict(dir=(-1,.62,-.55),panos=[(1.2,1.4,2.1,2.9),(2.25,1.4,3.15,2.9),(3.9,1.4,4.7,2.9)],forca=.20)
    from motor import cidade; S.ceu=cidade(S.cx,160,[(-99,('nuvem',4)),(30,('nuvem',3)),(80,('nuvem',2))],[('nuvem',1,60,11)],janelas=('nuvem',2)); S.livre=dict(x=(-2.1,2.1),y=(.25,2.8),z=(-1.2,5.)); return S
@ambiente('recepcao_chuva')
def _(): return recepcao(False)
@ambiente('recepcao_sol')
def _(): return recepcao(True)
