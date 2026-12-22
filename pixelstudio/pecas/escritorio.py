"""Escritório à noite, com a copiadora grande que cospe folha. Lugar: escritorio_noite.
Móveis soltos: papel_impresso (folha com arte em qualquer resolução), copiadora, mesa_dupla (chame moveis.rampas() e cores() antes).
No vídeo, use estado=noite(...): é o escritório apagado mais o que você mudar. Controles: porta 0..1, sai 0..1 (a folha escorrega para fora da copiadora).
Grupos: teto_luz, imp_luz, fresta, corredor_luz, visor (dict(luz=0|1)), soltas, cartaz_parede (dict(titulo=, nome=)), fita, relogio, bebedouro."""
from . import _raiz
import numpy as np
from salas import *
from motor import cidade,janela_esq
from .cartaz import cartaz,documento,FW,FH
FLW=.45; FLH=FLW*FH/FW      # a folha: 45 x 47 cm
IMP=(.62,5.62)               # onde fica a copiadora
def _k(q,m): return float(np.clip(round(FLW/FW/max(float(np.median(q.fu[m])),1e-5)*4)/4,.5,3.5)) if m.any() else 1.
def papel_impresso(S,x,y,z,arte,incl=0,giro=0,frente=False,w=FLW,h=FLH):
    """Folha com arte vetorial: escolhe sozinha a resolução que dá um pixel de desenho por pixel de tela. arte(k, est) -> img."""
    def t(q):
        m=q.face==('frente' if frente else 'topo'); q.pinta(~m,cor=('papel',3))
        if m.any(): q.imagem(m,arte(_k(q,m)*w/FLW if w!=FLW else _k(q,m),q.est))
    if frente: return S.caixa(x,y,z,w,h,.012,'papel',tex=t,sombra=False)
    return S.caixa(x,y,z,w,.006,h,'papel',tex=t,incl=incl,giro=giro,sombra=False)
RAMPA_TRAY=57.
def folha(k,est): return documento(k,est.get('titulo','AVISO'),est.get('semente',0))
def copiadora(S,x,z,giro=0,arte=folha):
    """Impressora grande de escritório: a fenda é a boca, a folha escorrega na rampa da frente. Estados: 'folha_sai' dict(s=0..1) pelo
    controle 'sai'; 'tampa' (aceso) dict(luz); 'imp_luz' dict(luz); 'visor' dict(luz)."""
    W_,D=.70,.62
    with S.em(x,z,0,giro):
        with S.junto(): S.caixa(0,.06,.04,W_,.50,D-.08,'plast',.0,tex=lambda q:[q.pinta((q.face=='frente')&q.moldura(.03,.03+i*.155,q.w-.03,.165+i*.155),nivel=-1) or fx(q,(q.face=='frente')&q.ret(q.w*.38,.115+i*.155,q.w*.62,.135+i*.155),'preto',2) for i in range(3)])
        S.caixa(0,0,.04,W_-.08,.06,D-.16,'preto')
        S.caixa(0,.56,.02,W_,.36,D-.04,'plast',.03,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.07,.20,q.w-.07,.31),'preto',0),fx(q,(q.face=='frente')&q.ret(.07,.30,q.w-.07,.31),*(('luz',4) if q.est.get('boca',0)>.5 else ('preto',1)))))       # a fenda
        S.caixa(0,.92,0,W_+.02,.07,D,'plast',.05)
        with S.nome('fresta'): S.caixa(0,.99,0,W_-.06,.022,D-.05,'luz',tex=lambda q:fx(q,tudo(q),*(('luz',4) if q.est.get('luz',0)>.5 else ('preto',1))),sombra=False)
        with S.nome('tampa',pivo=(0,1.012,D/2-.04)): S.caixa(-.03,1.012,.02,W_-.10,.17,D-.06,'plast',.06,tex=lambda q:q.pinta((q.face=='frente')&(np.abs(q.v-.03)<q.fv*.6),nivel=-1))
        # painel com visor âmbar e dois botões
        with S.nome('visor'): S.caixa(.20,.965,-D/2-.04,.27,.03,.15,'preto',.12,incl=-38,tex=lambda q:(fx(q,(q.face=='topo')&q.ret(.03,.04,.16,.125),*(('ambar',4) if q.est.get('luz',1)>.5 else ('preto',2))),fx(q,(q.face=='topo')&q.ret(.05,.075,.13,.09)&(q.est.get('luz',1)>.5),'ambar',1),fx(q,(q.face=='topo')&q.ret(.19,.08,.22,.11),'led',3 if q.est.get('luz',1)>.5 else 0),fx(q,(q.face=='topo')&q.ret(.19,.04,.22,.065),'vermelho',3)))
        # rampa de saída com beirada
        a=np.radians(RAMPA_TRAY); L=.56; c0=(.86-np.sin(a)*L/2,-D/2+.03-np.cos(a)*L/2)
        S.caixa(0,c0[0]-.028,c0[1]+.01,W_-.12,.02,L,'preto',.10,incl=-RAMPA_TRAY); S.caixa(0,.86-np.sin(a)*L-.01,-D/2+.02-np.cos(a)*L,W_-.12,.07,.03,'preto',.16)
        for s in (-1,1): S.caixa(s*(W_/2-.045),c0[0]-.01,c0[1]+.01,.03,.05,L,'plast',-.02,incl=-RAMPA_TRAY)
        lim=L-.03; ps=FLH/2+.02
        with S.nome('folha_sai'): papel_impresso(S,0,.86-np.sin(a)*ps,-D/2+.02-np.cos(a)*ps,arte,incl=-RAMPA_TRAY)
        with S.nome('folha_antes'): papel_impresso(S,.012,.86-np.sin(a)*(ps+.012)-.004,-D/2+.026-np.cos(a)*(ps+.012),arte,incl=-RAMPA_TRAY,giro=0)
        with S.nome('imp_luz'): S.lampada(0,1.0,-D/2-.42,.62,1.5); S.lampada(0,1.25,.0,.45,1.7)
    S.controles['sai']=lambda v:{'folha_sai':dict(y=(1-v)*np.sin(a)*(FLH+.05),z=(1-v)*np.cos(a)*(FLH+.05))}
def mesa_dupla(S,x,z,giro,semente,nome):
    """Estação de trabalho: mesa, biombo baixo, monitor apagado, teclado, tralha de gente que já foi embora."""
    r=lambda *k:acaso(semente,*k)
    with S.nome(nome),S.em(x,z,0,giro):
        mesa_escritorio(S,0,0,0,w=1.42,d=.72,mat='movel',gaveta=1 if r('g')>.5 else -1); S.caixa(0,.10,.40,1.50,1.02,.045,'biombo',.04,tex=lambda q:(q.pinta((q.face=='frente')&q.moldura(0,0,q.w,q.h,.035),nivel=1),[fx(q,(q.face=='frente')&q.ret(.2+i*.17,.80-.05*(i%2),.31+i*.17,.93-.05*(i%2)),*c) for i,c in enumerate((('ambar',3),('papel',4),('vermelho',4),('papel',3),('ambar',4))) if r('n',i)>.35]))
        monitor(S,-.10+.2*r('m'),.12,.74,8-16*r('mg'),tela='off'); teclado(S,-.08,-.18,.74,3)
        if r('p')>.3: papeis(S,.50,-.05,.74,12)
        if r('c')>.4: S.cilindro(-.55,.74,-.12,.04,.095,'vermelho' if r('cc')>.5 else 'papel',.05)
        if r('l')>.5: S.caixa(-.58,.74,.16,.20,.27,.10,'biombo',.10); S.caixa(-.46,.74,.16,.07,.25,.17,'vermelho',.02)
        cadeira_giratoria(S,.10*r('d'),-.62-.12*r('e'),-25+50*r('f'),mat='preto',tom=.12)
def cores():
    """As cores que o lugar e os móveis soltos usam."""
    rampa('parede','#1B1626','#2A2136','#3A2E46','#4C3C55','#625066','#7D6A78'); rampa('carpete','#15111D','#211A2B','#2E2438','#3D3147','#504158','#69576B')
    rampa('forroe','#0D0B13','#15111C','#1E1826','#291F31','#372B3F','#4A3C50'); rampa('movel','#1C1822','#2D2532','#443843','#625259','#857270','#A9958A')
    rampa('plast','#1E1A26','#302937','#484050','#6A6068','#948983','#C3B7A6'); rampa('biombo','#1A1420','#2A1F2C','#40303C','#59424A','#765A5A','#987A70')
    rampa('noitec','#120E1C','#1C1529','#2A1E37','#3D2A47','#573A54','#7C5564'); rampa('caix','#14101A','#1F1926','#2C2432','#3C3240','#524552','#6E5E68')
@ambiente('escritorio_noite')
def _():
    S=Sala(cx=90,horiz=150); moveis.rampas(); cores(); S.amb,S.forca=.205,.10; S.alcance=1.6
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
    for n,(a,b,g,s) in dict(mesa1=(1.98,1.25,90,3),mesa2=(1.98,3.45,90,8),mesa3=(-1.98,1.75,-90,5),mesa4=(-1.98,4.1,-90,12)).items(): mesa_dupla(S,a,b,g,s,n)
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
