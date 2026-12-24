"""Sala de uma casa à noite, com mesa de trabalho, impressora pequena, caixa de papelão e arranhador de gato. Lugar: casa.
Móveis soltos: notebook_lista, impressorinha, caixa_do_gato, arranhador (chame moveis.rampas() e cores() antes). A janela da frente deixa a câmera entrar por fora (z de −2,2 a 0).
No vídeo, use estado=em_casa(...). Controles: abas 0..1 (caixa abre), sai2 0..1 (o papel sobe da impressora). Grupos: caixa, imp2, led2 dict(luz=),
notebook dict(titulo=, opcoes=, linha=, certo=), abajur, luz_mesa, sofa, tapete, arranhador, foto, parede_janela, caixilho."""
import numpy as np
import formato
from salas import *
from motor import cidade
from acervo.objetos.cartaz import cartaz
from acervo.objetos.escritorio import papel_impresso
from acervo.objetos.casa import *
FICHAS=[
 {'id': 'casa', 'resumo': 'sala de casa à noite: mesa, impressora, caixa, arranhador e sofá', 'canal': 'livre', 'exemplo': {'estado': {'sai2': 0, 'abas': 0, 'led2': {'luz': 0}}}},
]

MESA=(.10,2.90)                               # a mesa de trabalho; quem senta fica atrás, em z = 3,45
PX,CXX=.02,.72                                # x da impressora pequena e da caixa
@ambiente('casa')
def _():
    S=Sala(cx=90,horiz=150,olho=1.42); S.deitada=dict(cx=240,hz=100,f=335); moveis.rampas(); cores(); S.amb,S.forca=.30,.26; S.alcance=1.4
    ESQ,DIR,FU,TE=-2.3,2.3,5.3,2.65; VF=(-1.85,1.0,-.35,2.2); J=(-.52,.92,.52,2.12)
    def par(q,a,f): q.pinta(f&(q.y<.13),cor=('alvo',2)); q.pinta(f&q._fio(q.y,q.fv,.14,.01),cor=('alvo',4)); q.pinta(f,soma=.05); q.pinta(f&(q.y<.86)&(q.y>.15),'olivac',soma=.06); q.pinta(f&(q.y<.86)&(q.y>.15)&(np.mod(a,.22)<q.fu),nivel=-1); q.pinta(f&(np.abs(q.y-.88)<.025),cor=('caix',4))
    def fundo(q): par(q,q.x,q.face=='frente'); q.pinta(q.face!='frente',cor=('caix',4))
    def esq(q): par(q,q.z,q.face=='dir')
    def dir_(q): par(q,q.z,q.face=='esq')
    def piso(q):
        f=q.face=='topo'; l=.16; i=np.floor(q.x/l).astype(int); q.pinta(f,soma=np.array([-.08,-.03,0,0,.03,.06])[(acaso_v(i,np.floor((q.z+acaso_v(i)*2)/1.1).astype(int))*6).astype(int)]); q.pinta(f&(q.grade(q.x,q.fu,l)|(np.mod(q.z+acaso_v(i)*2,1.1)<q.fv)),nivel=-1)
    S.comodo(esq=ESQ,dir=DIR,fundo=FU,teto=TE,frente=0.,vaos_fundo=[VF],tex_fundo=fundo,tex_esq=esq,tex_dir=dir_,tex_piso=piso,mat='parede',mat_piso='taco',mat_teto='tetoc')
    # parede da frente com a janela por onde a câmera entra
    with S.nome('parede_janela'),S.junto():
        k=dict(sombra=False,tex=lambda q:(q.pinta(q.face=='frente',cor=('noitec',2)),q.pinta((q.face=='frente')&(np.mod(q.y,.12)<q.fv),cor=('noitec',1)),par(q,q.x,q.face=='tras'),q.pinta((q.face!='frente')&(q.face!='tras'),cor=('caix',3))))
        S.caixa((ESQ-.2+J[0])/2,0,-.08,J[0]-ESQ+.2,TE,.16,'parede',**k); S.caixa((DIR+.2+J[2])/2,0,-.08,DIR+.2-J[2],TE,.16,'parede',**k); S.caixa(0,0,-.08,J[2]-J[0],J[1],.16,'parede',**k); S.caixa(0,J[3],-.08,J[2]-J[0],TE-J[3],.16,'parede',**k)
    with S.nome('caixilho'),S.junto():
        for a in (J[0]+.03,J[2]-.03): S.caixa(a,J[1],-.09,.06,J[3]-J[1],.08,'caix',.1,sombra=False)
        for b in (J[1],J[3]-.06): S.caixa(0,b,-.09,J[2]-J[0],.06,.08,'caix',.1,sombra=False)
    S.caixa(0,J[1]-.05,-.12,J[2]-J[0]+.16,.05,.24,'caix',.05,sombra=False)
    x0,y0,x1,y1=VF
    with S.junto():
        for a in (x0+.03,(x0+x1)/2,x1-.03): S.caixa(a,y0,FU+.08,.06,y1-y0,.05,'caix',.1,sombra=False)
        for b in (y0,(y0+y1)/2,y1-.05): S.caixa((x0+x1)/2,b,FU+.08,x1-x0,.05,.05,'caix',.1,sombra=False)
    S.caixa((x0+x1)/2,y0-.05,FU-.05,x1-x0+.16,.05,.2,'caix',.08)
    for a,b in ((x0-.10,.26),(x1+.10,.26)): S.caixa(a,.72,FU-.07,b,1.72,.07,'olivac',.02,tex=lambda q:q.pinta((q.face=='frente')&(np.mod(q.u,.085)<.03),nivel=-1))      # cortinas
    S.caixa((x0+x1)/2,2.44,FU-.07,x1-x0+.75,.035,.035,'caix',.0)
    S.ceu=cidade(S.cx,160,[(-99,('noitec',4)),(12,('noitec',4)),(26,('noitec',3)),(50,('noitec',2)),(80,('noitec',1))],[('noitec',2,36,18),('noitec',1,22,14)],janelas=('ambar',3),semente=9)
    with S.nome('tapete'): tapete(S,.1,3.1,2.9,2.5,'olivac',filete='caix',tom=.02,borda=.10)
    with S.nome('sofa'):
        sofa(S,-1.32,4.55,0,w=1.55,mat='olivac'); S.caixa(-1.72,.46,4.42,.34,.30,.12,'amar',.02,incl=-14,giro=8)
        S.caixa(-1.02,.455,4.36,.52,.05,.42,'amar',.10,giro=-12); S.caixa(-1.0,.50,4.44,.30,.035,.26,'amar',.18,giro=10)      # a capa de chuva
        S.cilindro(-1.34,.50,4.22,.045,.20,'preto',.1,incl=-90,giro=60); S.cilindro(-1.30,.50,4.13,.07,.05,'vermelho',.12,incl=-90,giro=60)      # a lanterna
    with S.nome('mesa'): mesa_escritorio(S,*MESA,0,w=2.0,d=.66,mat='caix',gaveta=0)
    with S.nome('notebook'): notebook_lista(S,-.60,2.93)
    with S.nome('mouse'): S.caixa(-.27,.74,3.05,.07,.03,.11,'alvo',.1); S.caixa(-.27,.74,3.05,.17,.004,.19,'olivac',.0)
    S.cilindro(-.80,.74,2.70,.030,.15,'preto',.12); S.cilindro(-.80,.89,2.70,.032,.06,'vermelho',.12,r2=.05); impressorinha(S,PX,2.88); caixa_do_gato(S,CXX,2.88)
    with S.nome('abajur'): luminaria_pe(S,1.62,4.70,h=1.62,forca=.34,raio=3.2)
    with S.nome('luz_mesa'): S.lampada(.2,2.35,2.2,.20,3.4)
    with S.nome('arranhador'): arranhador(S,1.62,3.72)
    with S.nome('foto'): S.caixa(.42,1.42,FU-.02,.50,.56,.04,'caix',.1,tex=lambda q:q.pinta((q.face=='frente')&q.moldura(.0,.0,q.w,q.h,.03),nivel=1)); papel_impresso(S,.42,1.46,FU-.045,lambda k,e:cartaz(k)[int(40*k):int(136*k),int(22*k):int(104*k)],frente=True,w=.42,h=.48)
    prateleira(S,1.18,1.72,FU,w=.62,mat='caix',itens=((.05,.24,'vermelho',.0),(.06,.20,'olivac',.05),(.05,.26,'papel',-.05),(.07,.22,'amar',.0),(.03,0,'',0),(.12,.12,'papelao',.1),(.05,.23,'olivac',-.02))); prateleira(S,1.18,1.32,FU,w=.62,mat='caix',itens=((.14,.14,'papel',0),(.05,0,'',0),(.06,.22,'ardosia',.1),(.05,.25,'amar',.0),(.06,.21,'vermelho',.05)))
    planta(S,-2.02,3.55,1.25,pote='corda',semente=4); S.cilindro(1.08,0,2.15,.11,.055,'vermelho',.08,r2=.13); S.cilindro(1.08,.05,2.15,.09,.01,'papelao',-.05); S.cilindro(1.38,0,2.05,.10,.05,'ardosia',.1,r2=.12)
    planta_redonda(S,*formato.escolhe((-1.25,1.55),(-2.0,.75)),alt=.95,r=.17,h=.30,fr=.085,vaso='corda')
    # parede da janela, por dentro (contraplano)
    for a in (-.72,.72): S.caixa(a,.55,.07,.34,1.75,.06,'olivac',.02,tex=lambda q:q.pinta((q.face=='tras')&(np.mod(q.u,.085)<.03),nivel=-1))
    quadro(S,-1.55,1.25,.0,180,w=.55,h=.7,mat='olivac',moldura='caix',tex=lambda q:fx(q,(q.face=='frente')&(np.hypot(q.u-.27,q.v-.34)<.15),'amar',3)); gaveteiro(S,1.45,.02,180,w=1.0,h=.8,col=2,lin=3,mat='caix')
    S.livre=dict(x=(-2.,2.),y=(.2,2.5),z=(-2.2,4.9)); S.luz_ator=(.97,.92,.86); return S
CASA={'sai2':0,'abas':0,'led2':dict(luz=0)}
def em_casa(**k):
    """Estado inicial da casa, com as mudanças pedidas: em_casa(abas=1, sai2=.5)."""
    e={a:(dict(b) if isinstance(b,dict) else b) for a,b in CASA.items()}; e.update(k); return e
