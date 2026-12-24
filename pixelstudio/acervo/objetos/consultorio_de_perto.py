"""O consultório de computador visto de perto: o dinossauro de brinquedo, a bolacha, a tomada, a mão que segura a bolacha, o computador deitado
recortado (para ficar na frente de um close) e o rosto deitado, de orelha na grade.
    from acervo.objetos import consultorio_de_perto as cp
    v.plano(..., sobre=[Sobre(lambda t:cp.pc_de_perto(), (100,214)), Sobre(cp.rosto_deitado('shiva',expressao='preocupado'), (46,139))])
    v.plano(..., estado={'pc_tampa':dict(ang=cp.giro_ventoinha(.8))})        a ventoinha engasga e dispara em .8 s
dino, bolacha e tomada devolvem (img, m, ancora); num Sobre use [:2]. Nos efeitos tomada, pinca e dino (acervo/efeitos/de_perto.py) eles já vêm postos na cena."""
import numpy as np, motor, formato, salas
from math import cos,sin,pi
from functools import lru_cache
from gente_tela import Tela as TelaG,RAMPA,rampa as _rampa
from efeitos import C
from acervo.objetos.maos import _sai,mao_dedos
from acervo.objetos import computador
FICHAS=[
 {'id':'desenho_dinossauro','nome':'dinossauro de perto','resumo':'dinossauro de brinquedo grande, de pé, para tela cheia','canal':'livre','codigo':'dino','exemplo':{'chama':[2.0]}},
 {'id':'desenho_bolacha','nome':'bolacha de perto','resumo':'bolacha redonda com gotas de chocolate, inteira ou deitada','canal':'livre','codigo':'bolacha','exemplo':{'chama':[2.0]}},
 {'id':'desenho_bolacha_mordida','nome':'bolacha mordida','resumo':'a mesma bolacha com uma mordida','canal':'livre','codigo':'bolacha','exemplo':{'chama':[2.0,True]}},
 {'id':'desenho_tomada','nome':'tomada de perto','resumo':'plugue de tomada claro, de dois pinos, em qualquer ângulo','canal':'livre','codigo':'tomada','exemplo':{'chama':[2.0,15]}},
 {'id':'desenho_bolacha_na_mao','nome':'bolacha na mão','resumo':'mão que traz uma bolacha; a mordida aparece no instante pedido','canal':'livre','codigo':'bolacha_na_mao','exemplo':{'chama':[]}},
 {'id':'desenho_pc_de_perto','nome':'computador de perto','resumo':'computador deitado, recortado, com a ventoinha que engasga e dispara','canal':'livre','codigo':'pc_de_perto','exemplo':{'chama':[]}},
 {'id':'desenho_rosto_deitado','nome':'rosto deitado','resumo':'o close de uma pessoa do elenco girado um quarto de volta, para escutar algo','canal':'livre','codigo':'rosto_deitado','exemplo':{'chama':['shiva']}},
]
if 'pc' not in RAMPA: _rampa('pc','#4A4550','#8A827C','#BDB3A2','#DDD3BC','#F0E8D2')
@lru_cache(64)
def dino(E=1.,vira=False):
    """Dinossauro de brinquedo, de pé, uns 30 px na escala 1, olhando para a direita. Âncora: entre os pés."""
    T=TelaG(E); s=-1 if vira else 1; n=lambda P:[(s*x,y) for x,y in P]; g='dino'
    T.poli(n([(-4,-9),(-13,-4),(-17,-6),(-19,-10),(-14,-9),(-9,-14)]),g,.12)                       # rabo
    T.poli(n([(-1,-8),(5,-8),(5,-1),(8,0),(-1,0)]),g,.22)                                         # perna de trás
    T.poli(n([(-8,-10),(-8,-16),(-3,-22),(3,-22),(7,-16),(6,-7),(0,-4),(-6,-5)]),g,-.02,[n([(-4,-9),(0,-6),(4,-8)])])   # corpo
    T.poli(n([(2,-7),(5.5,-13),(5,-19),(6.6,-16),(6.4,-8),(3,-5)]),'creme',.05)                       # barriga
    T.poli(n([(-7,-9),(0,-9),(-1,-3),(1,-1),(1,0),(-7,0)]),g,-.08,sombra=.14)                        # perna da frente
    T.poli(n([(-3,-20),(-2,-29),(2,-32),(8,-31.5),(13,-28.5),(13,-25),(7,-23.5),(4,-20)]),g,-.06,[n([(6,-25.5),(13,-26.2)])],sombra=.1)   # cabeça
    T.poli(n([(4,-17),(9,-16),(9,-14),(4,-14)]),g,.1)                                              # bracinho
    for x,y in((-3.5,-29),(-6,-24),(-9,-18),(-11,-12.5)): T.poli(n([(x-3,y-2.2),(x+1.5,y-1.6),(x+.5,y+3)]),'coral',-.05)   # crista
    T.px([(s*5-(1 if s<0 else 0),-29),(s*5-(1 if s<0 else 0),-28)],C('#111219')); T.px([(s*6-(1 if s<0 else 0),-29)],C('#F3ECD6')); return _sai(T)
@lru_cache(64)
def bolacha(E=1.,mordida=False,deitada=1.):
    """Bolacha redonda com gotas. deitada<1 achata (vista de cima inclinada). Âncora: centro embaixo."""
    T=TelaG(E); n=22; q=deitada; P=[(9*cos(2*pi*i/n)*(1+.03*(i%2)),-9*q+9*q*sin(2*pi*i/n)) for i in range(n)]
    T.poli([(x,y+2.2) for x,y in P],'terra',.28); T.poli(P,'terra',-.10)
    for x,y in((-4,-3),(1,-5),(4,1),(-2,3),(5,-4),(-6,1)): T.poli([(x-1.2,-9*q+y*q-1),(x+1.2,-9*q+y*q-1),(x+1.2,-9*q+y*q+1),(x-1.2,-9*q+y*q+1)],'brown',.0)
    if mordida:
        i,m,a=_sai(T); i,m=i.copy(),m.copy(); yy,xx=np.mgrid[:m.shape[0],:m.shape[1]]
        for x,y in((9,-14),(10.5,-9),(5.5,-17)): m&=np.hypot(xx-a[0]-x*E,yy-a[1]-y*q*E)>4.3*E
        return i,m,a
    return _sai(T)
@lru_cache(64)
def tomada(E=1.,ang=0):
    """Tomada clara de dois pinos, contorno escuro; âncora = onde entra o cabo. Exagerada de propósito: é a pista da história."""
    T=TelaG(E); a=np.radians(ang); R=lambda P:[(x*cos(a)-y*sin(a),x*sin(a)+y*cos(a)) for x,y in P]
    # dois pinos compridos e separados, corpo de lados retos: com três pinos curtos e inclinada ela parecia uma mão
    T.poli(R([(-1.6,-4.4),(1.6,-4.4),(1.6,0),(-1.6,0)]),'shoe',.1)
    for x in(-2.9,2.9): T.poli(R([(x-1.7,7),(x+1.7,7),(x+1.7,15.2),(x-1.7,15.2)]),'shoe',.0); T.poli(R([(x-.8,7),(x+.8,7),(x+.8,14.3),(x-.8,14.3)]),'metal',-.45)
    T.poli(R([(-3.6,-1.8),(3.6,-1.8),(5.8,.6),(5.8,8.8),(-5.8,8.8),(-5.8,.6)]),'shoe',.1); T.poli(R([(-3.,-.8),(3.,-.8),(4.8,1.),(4.8,7.8),(-4.8,7.8),(-4.8,1.)]),'pc',-.22); T.risca(R([(-3.4,5.6),(3.4,5.6)]),RAMPA['pc'][1]); return _sai(T)
def bolacha_na_mao(morde=1.02,pele='fair',manga='black',larg=None):
    """f(t) -> (img, m): a mão segura a bolacha, que aparece mordida do segundo `morde` em diante. larg = largura do desenho; na tela deitada o braço é mais comprido."""
    larg=larg or formato.escolhe(150,300); alt=90 if larg<=150 else 140
    def f(t):
        i=np.zeros((alt,larg,3),np.float32); m=np.zeros((alt,larg),bool)
        for d,x,y in((bolacha(1.9,t>=morde),40,58),(mao_dedos(1.35,pele,manga,comp=62 if larg<=150 else (larg-52)/1.35+8),52,42)):
            a,b,(ax,ay)=d; x0,y0=int(round(x-ax)),int(round(y-ay)); h,w=b.shape; q=np.s_[max(y0,0):min(y0+h,alt),max(x0,0):min(x0+w,larg)]; r=np.s_[max(-y0,0):max(-y0,0)+q[0].stop-q[0].start,max(-x0,0):max(-x0,0)+q[1].stop-q[1].start]; i[q]=np.where(b[r][...,None],a[r],i[q]); m[q]|=b[r]
        return i,m
    return f
_SALA=[]
@lru_cache(128)
def pc_de_perto(ang=0.,y=.55,incl=-14.,z=.35,tampa=True,aceso=0):
    """(img, m) do computador deitado, na resolução do vídeo. ang = ângulo da ventoinha (giro_ventoinha); tampa=False mostra por dentro; aceso=1 acende a luz.
    A sala dele é só dele: a paleta de quem estava em cena volta no fim."""
    nomes,pal=list(motor.NOMES),motor.PAL
    try:
        if not _SALA:
            motor.NOMES[:]=salas._BASE[0]; motor.PAL=salas._BASE[1].copy(); S=salas.Sala(cx=90,horiz=150,olho=.5); computador.cores(); S.amb,S.forca=.31,.52; computador.pc(S,0,1.2,0); S.guarda_paleta(); _SALA.append(S)
        S=_SALA[0]; S.ativa(); des=S._aplica({'pc_tampa':dict(ang=round(ang,2),visivel=tampa),'pc_vent':dict(ang=round(ang,2)),'pc':dict(aceso=aceso)}); cam=S.cam0.com(x=0,y=y,z=z,incl=incl,cx=formato.CX,hz=formato.escolhe(150,130),f=252.)
        try: g=S.geometria(cam,True); img=S.compoe(g,[],(),[]); m=np.isfinite(g['prof'])
        finally: des()
    finally: motor.NOMES[:]=nomes; motor.PAL=pal
    l=np.where(m.any(1))[0]; c=np.where(m.any(0))[0]; q=np.s_[l[0]:l[-1]+1,c[0]:c[-1]+1]; return img[q].copy(),m[q].copy()
def giro_ventoinha(t0,acel=26.,maxi=17.):
    """Ângulo da ventoinha: parada, engasga e dispara a partir de t0. Serve em pc_de_perto(ang=f(t)) e em estado={'pc_tampa': dict(ang=f)}."""
    def f(t):
        if t<t0-.42: return 0.
        if t<t0: return .30*np.sin((t-t0+.42)/.42*np.pi*2)*.8
        u=t-t0; q=maxi/acel; return float(np.round(.5*acel*u*u if u<q else .5*maxi*q+maxi*(u-q),2))
    return f
def rosto_deitado(quem,sentido=-1,boca=None,**k):
    """f(t) -> (img, m): o close de frente girado um quarto de volta, sem perder pixel. sentido=-1: topo da cabeça para a direita; 1: para a esquerda.
    boca = função t -> (boca, falando) para ele falar deitado; o resto é o de rosto.busto (expressao=, olhar=, extras=...)."""
    import rosto
    def f(t): b,fala=boca(t) if boca else (0,False); r=rosto.busto(quem,boca=b,falando=fala,t=round(t*12)/12,**k); return np.rot90(r['img'],sentido),np.rot90(r['m'],sentido)
    return f
