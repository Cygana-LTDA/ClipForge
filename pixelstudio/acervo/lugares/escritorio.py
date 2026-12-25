"""Escritório à noite, com a copiadora grande que cospe folha. Lugar: escritorio_noite.
Móveis soltos: papel_impresso (folha com arte em qualquer resolução), copiadora, mesa_dupla (chame moveis.rampas() e cores() antes).
No vídeo, use estado=noite(...): é o escritório apagado mais o que você mudar. Controles: porta 0..1, sai 0..1 (a folha escorrega para fora da copiadora).
Grupos: teto_luz, imp_luz, fresta, corredor_luz, visor (dict(luz=0|1)), soltas, cartaz_parede (dict(titulo=, nome=)), fita, relogio, bebedouro."""
import numpy as np
import formato
from salas import *
from motor import cidade,janela_esq
from acervo.objetos.cartaz import cartaz,documento,FW,FH
from acervo.objetos.escritorio import *
FICHAS=[
 {'id': 'escritorio_noite', 'nome': 'escritório à noite', 'resumo': 'escritório apagado com copiadora que cospe folhas', 'canal': 'livre', 'exemplo': {'estado': {'teto_luz': {'luz': 0}, 'corredor_luz': {'luz': 0}, 'cartaz_parede': {'visivel': False}, 'fita': {'visivel': False}, 'folha_antes': {'visivel': False}, 'sai': 0.6, 'sol': 1.6}}},
]

IMP=(.62,5.62)               # onde fica a copiadora
@ambiente('escritorio_noite')
def _():
    S=Sala(cx=90,horiz=150); S.deitada=dict(cx=240,hz=87,f=335); moveis.rampas(); cores(); S.amb,S.forca=.205,.10; S.alcance=1.6
    V=[(.95,.92,2.35,2.35),(2.75,.92,4.15,2.35),(4.55,.92,5.75,2.35)]; VF=(-2.25,.92,-.62,2.35)
    def par(q,a,f):
        q.pinta(f&(q.y<.10),'preto',soma=.05); q.pinta(f&q._fio(q.y,q.fv,.11,.01),nivel=1); q.pinta(f&(np.abs(q.y-2.60)<np.maximum(q.fv*.6,.012)),nivel=-1)
    def esq(q): par(q,q.z,q.face=='dir'); q.pinta(q.face!='dir',cor=('caix',4))
    def fundo(q): par(q,q.x,q.face=='frente'); q.pinta(q.face!='frente',cor=('caix',4))
    def dir_(q): par(q,q.z,q.face=='esq')
    def tras(q): par(q,q.x,q.face=='tras')
    def piso(q):
        f=q.face=='topo'; l=.5; i,j=np.floor((q.x-.10)/l).astype(int),np.floor((q.z+.05)/l).astype(int); q.pinta(f,soma=np.array([-.03,.0,.0,.035])[(acaso_v(i,j,5)*4).astype(int)]); q.pinta(f&(q.grade(q.x,q.fu,l,0,.10)|q.grade(q.z,q.fv,l,0,-.05)),nivel=-1)
        a=q.est.get('porta',0.)
        if a>.05: d=q.z+1.6; q.pinta(f&(d<3.0)&(q.x>.15-1.0*min(a,1)-.18*d)&(q.x<.15+.10*d),nivel=1); q.pinta(f&(d<1.9)&(q.x>.15-1.0*min(a,1)-.10*d)&(q.x<.15+.04*d),nivel=1)
    def teto(q): g=q.grade(q.x,q.fu,.62,0,.31)|q.grade(q.z,q.fv,.62); q.pinta(g,nivel=1)
    S.comodo(esq=-2.7,dir=2.7,fundo=6.2,teto=2.85,vaos_esq=V,vaos_fundo=[VF],tex_esq=esq,tex_fundo=fundo,tex_dir=dir_,tex_piso=piso,tex_teto=teto,mat='parede',mat_piso='carpete',mat_teto='forroe')
    S.fecha(frente=-1.6,mat='parede',tex_dir=dir_,tex_esq=esq,tex_frente=tras)
    P=[]
    for v in V: P+=janela_esq(S,v,2,1,mat='caix')
    S.sol=dict(dir=(-1,.78,-.30),panos=P,forca=.42)
    x0,y0,x1,y1=VF
    with S.junto():
        for a in (x0+.025,(x0+x1)/2,x1-.025): S.caixa(a,y0,6.29,.05,y1-y0,.05,'caix',.1,sombra=False)
        for b in (y0,y1-.05): S.caixa((x0+x1)/2,b,6.29,x1-x0,.05,.05,'caix',.1,sombra=False)
    S.caixa((x0+x1)/2,y0-.05,6.16,x1-x0+.14,.05,.18,'movel',.05)
    S.ceu=cidade(S.cx,170,[(-99,('noitec',4)),(10,('noitec',4)),(24,('noitec',3)),(48,('noitec',2)),(84,('noitec',1))],[('noitec',2,58,15),('noitec',1,40,12),('noitec',0,24,17)],janelas=('ambar',3))
    # luzes do teto (apagadas quase o vídeo todo)
    for i,(a,b) in enumerate(((0,1.6),(0,4.2))):
        with S.nome('teto_luz'): S.caixa(a,2.79,b,1.24,.06,.40,'forroe',.1,sombra=False,tex=lambda q:fx(q,(q.face=='base')&q.ret(.05,.05,q.w-.05,q.h-.05),*(('luz',5) if q.est.get('luz',0)>.5 else ('caix',2)))); S.lampada(a,2.5,b,.36,4.6)
    for n,(a,b,g,s) in dict(mesa1=(1.98,1.25,90,3),mesa2=(1.98,3.45,90,8),mesa3=(-1.98,formato.escolhe(1.75,.95),-90,5),mesa4=(-1.98,4.1,-90,12)).items(): mesa_dupla(S,a,b,g,s,n)
    with S.nome('impressora'): copiadora(S,*IMP)
    with S.nome('relogio'): relogio(S,-.34,1.98,6.2,r=.20,hora=17.667,mat='caix')
    with S.nome('cartaz_parede'): papel_impresso(S,1.88,.95,6.185,lambda k,e:cartaz(k,e.get('titulo','PROCURA-SE'),e.get('nome','GATINHO')),frente=True,w=.98,h=.98*FH*4/FW/3)
    with S.nome('fita'): [S.caixa(1.88+a*.45,.93+b*1.33,6.175,.12,.05,.008,'papel',.05,tomba=a*b*35,sombra=False) for a in (-1,1) for b in (0,1)]
    planta_redonda(S,-.28,5.75,alt=1.05,r=.17,h=.30,fr=.085,mat='verde',vaso='caix')
    # parede da porta (contraplano)
    porta_parede(S,-.35,-1.6,180,w=1.0,h=2.15,mat='movel',batente='caix',nome='porta',fora=('ambar',4))
    def corr(q):
        f=q.face=='frente'; v=q.v/q.h; a=np.abs(q.u-q.w/2)/q.w; fx(q,tudo(q),'ambar',3); fx(q,f&(v<.17)&(a<.5-v*.85),'ambar',2); m=f&(a<.355)&(v>=.17)&(v<.88); fx(q,m,'ambar',4); fx(q,f&(v>=.88)&(a<.5-(1-v)*1.2),'ambar',5); fx(q,m&(a<.14)&(v<.62),'ambar',2); fx(q,m&(a<.12)&(v<.61),'ambar',3)
    with S.em(-.35,-1.6,0,180): S.caixa(0,0,-.010,1.0,2.15,.004,'preto',tex=corr,sombra=False); extintor(S,-1.25,-1.5); quadro(S,1.35,1.20,-1.6,180,w=1.2,h=.8,mat='biombo',moldura='caix',tex=lambda q:[fx(q,(q.face=='frente')&q.ret(.12+i*.26,.16+.3*(i%2),.32+i*.26,.42+.3*(i%2)),*c) for i,c in enumerate((('papel',3),('ambar',3),('papel',4),('vermelho',3)))])
    with S.nome('corredor_luz'): S.lampada(-.35,1.6,-1.2,.55,2.6)
    with S.nome('interruptor'): S.caixa(1.02,1.12,.62,.09,.13,.02,'papel',.1)
    with S.nome('bebedouro'): bebedouro(S,-2.35,-.9,-90)
    lixeira(S,1.20,5.70,r=.13)
    with S.nome('soltas'):
        for i,(a,b,g,c,l) in enumerate(((.55,4.75,14,0,1),(.05,4.95,-32,2,2),(1.05,4.55,40,1,3),(-.35,4.45,68,1,2),(.45,4.25,-12,1,1),(-.85,5.05,20,2,0),(.95,5.0,-60,0,2),(-.65,3.75,-25,0,3),(.98,3.72,24,2,1),(.18,3.62,80,1,0),(-1.15,3.2,10,2,3),(-.25,2.9,-48,0,0),(.72,2.95,-8,1,1),(-.75,2.3,35,2,2),(.35,2.1,60,0,1))): papel_impresso(S,a,.004+i*.0012,b,lambda k,e,i=i:documento(k,('AVISO','RECIBO','PEDIDO')[i%3],i),giro=g)
    S.livre=dict(x=(-2.4,2.4),y=(.08,3.6),z=(-1.4,5.5)); S.luz_ator=(.62,.55,.72); return S
APAGADO={'teto_luz':dict(luz=0),'imp_luz':dict(luz=0),'fresta':dict(luz=0),'corredor_luz':dict(luz=0),'cartaz_parede':dict(visivel=False),'fita':dict(visivel=False),'sol':.35,'soltas':dict(visivel=False),'folha_antes':dict(visivel=False)}
def noite(**k):
    """Estado do escritório apagado, com as mudanças pedidas: noite(porta=.9, soltas=dict(visivel=True))."""
    e={a:(dict(b) if isinstance(b,dict) else b) for a,b in APAGADO.items()}
    for a,b in k.items(): e[a]=dict(e[a],**b) if isinstance(b,dict) and isinstance(e.get(a),dict) else b
    return e
