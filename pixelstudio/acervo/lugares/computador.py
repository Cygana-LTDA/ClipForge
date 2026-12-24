"""Computador de mesa que abre, deitado ou em pé, a manta xadrez que o embrulha e o lado de dentro dele, dez vezes maior. Lugar: dentro_do_computador.
Peças soltas (chame cores() antes): pc(S, x, z, y, giro, em_pe, nome) e manta_mesa(S, x, z, y, nome).
Estados: pc dict(aceso=1), pc_tampa dict(visivel=False, ang=), pc_vent dict(ang=), pc_bol1..3 (três bolachas escondidas), manta 0..1 (abre em quatro abas)."""
from salas import *
from motor import acaso_v
from acervo.objetos.computador import *
FICHAS=[
 {'id': 'dentro_do_computador', 'resumo': 'o interior de um computador, dez vezes maior, com bolachas', 'canal': 'livre'},
]

FR_X,FR_Y=.98,1.12
@ambiente('dentro_do_computador')
def _():
    S=Sala(cx=90,horiz=150,olho=1.15); S.deitada=dict(cx=240,hz=118,f=335); cores(); S.amb,S.forca=.17,.24; Z=4.5
    rampa('chapa','#12131C','#1E212E','#2E3342','#444B5A','#636B78','#8C9298'); rampa('assoalho','#2E1A20','#4E2E2A','#744634','#966044','#B47E58','#D2A076'); rampa('pessego','#4A2A30','#7C4A44','#AE7258','#D29A70','#E8BE8E','#F6DEB2')
    k=dict(sombra=False); E_,D_=-1.75,1.75
    def piso(q):
        t=q.face=='topo'; q.pinta(t&(q.grade(q.x,q.fu,.7)),nivel=-1); r=np.hypot(np.mod(q.x+.35,.7)-.35,np.mod(q.z,1.2)-.6); fx(q,t&(r<.06),'chapa',4); fx(q,t&(r<.06)&(np.abs(q.x-np.floor(q.x/.7+.5)*.7)<.015),'chapa',1)
        d=(q.z>2.0)&(np.abs(q.x)<FR_X*(1-(Z-q.z)*.10)); fx(q,t&d&(q.z>2.9),'pessego',2); fx(q,t&d&(q.z>3.7),'pessego',3)      # a luz do quarto entra pelo chão
    S.caixa(0,-.1,2.4,4,.1,4.4,'chapa',tex=piso,**k)
    def placa(q):
        f=q.face=='dir'; fx(q,f,'placa_mae',1); fx(q,f&(np.mod(q.y,.22)<np.maximum(q.fv,.03))&(acaso_v(np.floor(q.y/.22).astype(int),np.floor(q.z/.6).astype(int),2)>.35),'placa_mae',3); fx(q,f&(np.mod(q.z,.31)<np.maximum(q.fu,.03))&(acaso_v(np.floor(q.z/.31).astype(int),np.floor(q.y/.5).astype(int),5)>.5),'placa_mae',2)
    S.caixa(E_-.05,0,2.4,.1,3.4,4.4,'placa_mae',tex=placa,**k)
    for y,z,w,h,m in((.5,3.3,.8,.5,'preto'),(1.5,3.6,.5,.5,'chapa'),(1.6,2.6,.7,.4,'preto'),(.35,2.2,.5,.6,'preto')): S.caixa(E_+.06,y,z,.12,h,w,m,.1,tex=lambda q:(fx(q,(q.face=='dir')&q.ret(.08,q.h*.45,q.w*.6,q.h*.45+.04),'papel',2),fx(q,(q.face=='dir')&(np.hypot(q.u-.08,q.v-q.h+.08)<.03),'papel',3)))
    for i in range(4): S._põe('cil',E_+.14,.12+.0*i,2.75+.28*i,.24,(.09,.09,.24),'azulao',.1,lambda q:fx(q,q.face=='topo','metal',4),True,None,0,0,-90,arco=None,furo=0.,aberto=())
    S.caixa(D_+.05,0,2.4,.1,3.4,4.4,'chapa',.12,tex=lambda q:fx(q,(q.face=='esq')&(np.hypot(np.mod(q.z,.3)-.15,np.mod(q.y+.15*np.mod(np.floor(q.z/.3),2),.3)-.15)<.07)&(q.y>.9)&(q.y<2.6),'chapa',0),**k); S.caixa(0,3.2,2.4,4,.1,4.4,'chapa',-.1,**k)
    # a frente, por dentro: grade em cima com luz passando e a abertura rente ao chão
    def fr(q): f=q.face=='frente'; q.pinta(f&q.moldura(0,0,q.w,q.h,.04),nivel=1)
    with S.junto():
        S.caixa(-(FR_X+1.8)/2,0,Z,1.8-FR_X,3.3,.10,'chapa',.02,tex=fr,**k); S.caixa((FR_X+1.8)/2,0,Z,1.8-FR_X,3.3,.10,'chapa',.02,tex=fr,**k)
        S.caixa(0,FR_Y,Z,2*FR_X,3.3-FR_Y,.10,'chapa',.02,tex=lambda q:[fx(q,(q.face=='frente')&q.ret(.35,.55+.24*i,q.w-.35,.64+.24*i),'pessego',3 if i%2 else 4) for i in range(5)],**k)
    for a in(-FR_X-.03,FR_X+.03): S.caixa(a,0,Z-.06,.07,FR_Y+.06,.06,'chapa',.25,**k)
    S.caixa(0,FR_Y,Z-.06,2*FR_X+.13,.07,.06,'chapa',.25,**k)
    # lá fora: assoalho e parede quentes, fora de foco
    S.caixa(0,-.11,7.5,10,.10,5.9,'assoalho',.18,tex=lambda q:q.pinta((q.face=='topo')&q.grade(q.x,q.fu,1.2),nivel=-1),**k); S.caixa(0,0,10.4,12,5,.1,'pessego',.12,tex=lambda q:q.pinta(np.mod(q.x,1.6)<.8,soma=.1),**k); S.lampada(0,1.2,5.4,.55,3.6); S.lampada(0,.7,3.9,.22,2.4)
    # fios que pendem e poeira
    cabo(S,[(-1.2,3.2,3.4),(-1.1,2.3,3.3),(-.6,1.95,3.2),(.1,2.2,3.3),(.5,3.2,3.4)],.09,'vermelho',3); cabo(S,[(.7,3.2,2.9),(.9,2.1,2.9),(1.35,1.6,3.1),(1.6,1.0,3.3),(1.66,.0,3.4)],.08,'ambar',2); cabo(S,[(-1.6,3.2,2.6),(-1.3,2.6,2.6),(-1.2,3.2,2.5)],.08,'azulao',3)
    for i,(a,b) in enumerate(((-1.02,3.52),(-.48,3.72),(-.74,3.12))):
        with S.nome(f'bol{i+1}'): S.cilindro(a,0,b,.30,.11,'biscoito',.12,giro=i*40,tex=lambda q,i=i:([fx(q,(q.face=='topo')&(np.hypot(q.u-.30-.18*np.cos(j*2.4+i),q.v-.30-.18*np.sin(j*2.4+i))<.040),'biscoito',1) for j in range(6)],q.pinta((q.face=='lado')&(q.v<.03),nivel=-1)))
    for a,b,r in((1.1,3.9,.10),(1.25,3.75,.07),(-1.4,2.6,.09)): S.cilindro(a,0,b,r,r*.7,'metal',-.05,r2=r*.5)
    S.livre=dict(x=(-1.4,1.4),y=(.2,2.9),z=(-.5,3)); return S
