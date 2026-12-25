"""Quarto de criança à noite, com câmera baixa: tapete redondo, cama de manta xadrez, brinquedos, escrivaninha com computador, abajur e janela com
lua. Lugar: quarto."""
from salas import *
from motor import acaso_v
from acervo.objetos.computador import cores,pc,xadrez
FICHAS=[
 {'id': 'quarto', 'resumo': 'quarto de criança à noite, câmera baixa, brinquedos e abajur', 'canal': 'livre'},
]

@ambiente('quarto')
def _():
    S=Sala(cx=90,horiz=150,olho=.62); S.deitada=dict(cx=240,hz=140,f=335); cores(); S.amb,S.forca=.24,.44
    rampa('pessego','#4A2A30','#7C4A44','#AE7258','#D29A70','#E8BE8E','#F6DEB2'); rampa('assoalho','#2E1A20','#4E2E2A','#744634','#966044','#B47E58','#D2A076'); rampa('roupa','#3A2E4A','#5E4E70','#8A7896','#B4A4B4','#D6CCCC','#F0EAE0')
    E_,D_,F_,T_=-1.9,1.9,4.2,2.6
    def pap(q,a,f,l): q.pinta(l&(np.mod(a,.30)<.15),soma=.09); q.pinta(l&(q.y<.13),cor=('papel',3)); q.pinta(l&q._fio(q.y,q.fv,.14,.01),cor=('papel',5)); s=np.hypot(np.mod(a+.15*np.mod(np.floor(q.y/.4),2),.30)-.15,np.mod(q.y,.4)-.2); fx(q,l&(s<np.maximum(.018,f*.8))&(q.y>.2),'pessego',5)
    def tab(q): t=q.face=='topo'; i=np.floor(q.z/.16).astype(int); q.pinta(t,soma=.05*(acaso_v(i,1,2)-.5)*2); q.pinta(t&(q.grade(q.z,q.fv,.16)|(np.mod(q.x+acaso_v(i,3)*1.7,1.7)<q.fu)),nivel=-1)
    S.comodo(E_,D_,F_,T_,frente=-.8,tex_esq=lambda q:pap(q,q.z,q.fu,q.face=='dir'),tex_fundo=lambda q:pap(q,q.x,q.fu,q.face=='frente'),tex_dir=lambda q:pap(q,q.z,q.fu,q.face=='esq'),tex_piso=tab,mat='pessego',mat_piso='assoalho',mat_teto='pessego')
    # tapete redondo, em anéis
    S.cilindro(-.15,0,2.75,1.15,.014,'roupa',tex=lambda q:[fx(q,(q.face=='topo')&(np.hypot(q.u-1.15,q.v-1.15)<r),c,n) for r,c,n in((1.15,'azulao',3),(1.02,'roupa',4),(.80,'vermelho',4),(.66,'roupa',4),(.40,'ambar',3),(.2,'roupa',5))],sombra=False)
    pc(S,.66,2.86,.014,giro=62,em_pe=True); cabo(S,[(.80,.10,3.05),(1.05,.02,3.3),(1.3,.02,3.9),(1.35,.3,4.18)],.018,'preto',2)
    mesa_escritorio(S,1.15,3.75,0,w=1.3,d=.6,h=.72,mat='madeira',gaveta=1); monitor(S,1.05,3.8,.72,0,w=.56,h=.36,tela='off'); teclado(S,1.05,3.56,.72); [S.cilindro(1.52+.02*i,.72,3.62,.012,.16+.02*i,c,.1) for i,c in enumerate(('vermelho','ambar','azulao'))]; S.cilindro(1.54,.72,3.62,.045,.09,'azulao',.1)
    # cama com manta xadrez
    S.caixa(-1.45,0,3.55,.95,.24,1.4,'madeira',.02); S.caixa(-1.45,.24,3.55,.90,.16,1.36,'roupa',.05); S.caixa(-1.42,.27,3.35,1.0,.17,.95,'manta',.05,tex=lambda q:xadrez(q)); S.caixa(-1.45,.40,4.0,.6,.12,.3,'papel',.08); S.caixa(-1.45,0,4.17,.98,.86,.06,'madeira',.05)
    # abajur aceso numa mesinha, janela com lua, desenhos na parede, prateleira
    S.caixa(-.72,0,3.98,.38,.46,.34,'madeira',.06,tex=lambda q:(q.pinta((q.face=='frente')&q.fioh(q.h*.5),nivel=-1),fx(q,(q.face=='frente')&(np.hypot(q.u-q.w/2,np.abs(q.v-q.h/2)-.11)<.018),'ambar',3)))
    S.cilindro(-.72,.46,3.98,.06,.03,'vermelho',.1); S.cilindro(-.72,.49,3.98,.018,.14,'vermelho',.1); S.cilindro(-.72,.62,3.98,.15,.20,'luz',r2=.09,sombra=False,tex=lambda q:(fx(q,np.ones(len(q.u),bool),'luz',3),fx(q,q.v<.10,'luz',4))); S.lampada(-.72,.75,3.75,.42,2.2)
    def noite(q,f): fx(q,f,'azulao',1); fx(q,f&(q.v<.35),'azulao',2); fx(q,f&(np.hypot(q.u-.62,q.v-.62)<.10)&(np.hypot(q.u-.57,q.v-.66)>.09),'luz',5); i,j=np.floor(q.u/.05).astype(int),np.floor(q.v/.05).astype(int); fx(q,f&(acaso_v(i,j,4)>.93),'luz',4)
    janela(S,.05,1.22,F_,w=.9,h=.85,mat='papel',vidro=noite); [S.caixa(.05+a*.56,1.02,F_-.09,.24,1.2,.07,'vermelho',.05,tex=lambda q:q.pinta(np.mod(q.u,.08)<.035,nivel=-1)) for a in(-1,1)]; S.caixa(.05,2.18,F_-.09,1.5,.04,.05,'madeira')
    def rab(k):
        def t(q):
            f=q.face=='frente'
            if k==0: fx(q,f&(np.hypot(q.u-.10,q.v-.24)<.05),'ambar',3); fx(q,f&q.ret(.16,.05,.30,.17),'vermelho',3); fx(q,f&(q.v>.17)&(q.v<.17+(.08-np.abs(q.u-.23))),'azulao',3); fx(q,f&(q.v<.05)&(q.v>.03),'verde',4)
            else: fx(q,f&q.ret(.08,.08,.22,.18),'dino',3); fx(q,f&q.ret(.18,.16,.28,.24),'dino',3); fx(q,f&q.ret(.09,.04,.12,.09),'dino',2); fx(q,f&q.ret(.18,.04,.21,.09),'dino',2); fx(q,f&(np.hypot(q.u-.25,q.v-.21)<.012),'preto',0)
        return t
    quadro(S,1.0,1.42,F_,w=.36,h=.30,mat='papel',moldura='papel',tex=rab(0)); quadro(S,1.48,1.36,F_,w=.36,h=.30,mat='papel',moldura='papel',tex=rab(1))
    # brinquedos espalhados, em camadas
    for a,b,h,c in((-.95,3.35,0,'vermelho'),(-.80,3.33,0,'azulao'),(-.88,3.34,.13,'ambar')): S.caixa(a,h,b,.13,.13,.13,c,.05,giro=10,tex=lambda q:q.pinta((q.face=='frente')&q.moldura(.02,.02,q.w-.02,q.h-.02),nivel=1))
    torno(S,1.28,0.,2.35,[(0,.03),(.02,.08),(.07,.12),(.13,.13),(.19,.115),(.24,.07),(.26,.02)],'vermelho',.05)
    with S.em(-.98,2.12,0,-24): S.caixa(0,.035,0,.26,.06,.13,'azulao',.05); S.caixa(-.02,.095,0,.13,.05,.11,'vidro',.05); [S._põe('cil',a,.0,b,.03,(.035,.035,.03),'preto',.1,None,True,None,0,-90,0,arco=None,furo=0.,aberto=()) for a in(-.08,.08) for b in(-.07,.07)]
    for a,b,c,g in((.62,2.2,'vermelho',20),(.74,2.12,'ambar',-35),(.50,2.08,'verde',70)): S.caixa(a,0,b,.15,.018,.018,c,.15,giro=g)
    S.livre=dict(x=(-1.6,1.6),y=(.1,2.3),z=(-.6,3.6)); return S
