"""Mãos grandes: a mão do close (`Close(quem, mao='queixo')`) e a mão solta em primeiro plano (`mao_solta`). Uso: ROSTO.md, «Mãos».

A mão é montada em coordenadas próprias (pulso na raiz, dedos para cima) e só então posta, girada e espelhada: a luz é calculada depois, na tela,
por isso vem sempre da esquerda e de cima. Ela sai do punho de um braço inteiro, com ombro e cotovelo (rosto_braco.py), que toma o lugar do braço em
repouso daquele lado. É a mão do braço da direita da tela: com a palma à vista o polegar fica à esquerda; com o dorso à vista, à direita.
"""
import numpy as np
from functools import lru_cache
import rosto_braco as B
from rosto_traco import Tela,hexs
from gente_cores import PELE,PANO,RAMPA
from gente_elenco import ELENCO,GENTE
from gente_veste import ESTAMPA,no_rosto

# dedos: (pontos da base à ponta, largura). A ordem é a de pintar: o último fica por cima.
_IND,_MED,_ANU,_MIN=(-7.6,-21),(-2.4,-23),(2.8,-22.4),(7.6,-19.6)
def _reto(b,comp,abre): return [b,(b[0]+abre*.45,b[1]-comp*.5),(b[0]+abre,b[1]-comp)]
def _vira(p): return [(-x,y) for x,y in p]
_PALMA=[(-7,1),(-10,-7),(-10.6,-16),(-9.8,-23),(-3,-25.4),(4,-24.6),(10,-21),(10.6,-12),(8,-3),(7,1)]
_PUNHO=[(-7,1),(-10,-7),(-10.6,-15),(-9,-20),(0,-21.6),(8.6,-19.4),(10.4,-11),(8,-3),(7,1)]
_CURTOS=[([(7.2,-9),(7.4,-17.5)],5.2),([(2.6,-9),(2.7,-19.6)],5.6),([(-2.4,-9),(-2.5,-20.4)],5.8),([(-7.2,-9),(-7.4,-19.2)],5.8)]
_DORSO=_vira(_PUNHO)
_NOS=[([(-7.2,-15),(-7.4,-21.6)],5.2),([(-2.6,-16),(-2.7,-24)],5.6),([(2.4,-16),(2.5,-24.6)],5.8)]      # dedos dobrados vistos pelo dorso: só o primeiro osso
# dorso=True: o dorso está à vista (unha aparece). raiz = onde o punho encosta e eixo = para onde o braço entra, quando não é por baixo.
GESTOS={
 'aberta':dict(palma=_PALMA,dedos=[(_reto(_MIN,17,6.4),4.8),(_reto(_ANU,21.6,3.),5.4),(_reto(_MED,23.6,-.6),5.6),(_reto(_IND,21,-4.6),5.6),([(-8,-5),(-15,-12),(-19.4,-21)],6.2)],linhas=[[(-7,-8),(0,-12),(7,-11)],[(-6,-17.4),(1,-18.6),(7,-15.6)]]),
 'plana':dict(palma=_vira(_PALMA),dedos=[(_vira(_reto(_MIN,16.4,.2)),4.8),(_vira(_reto(_ANU,20.6,0)),5.4),(_vira(_reto(_MED,22.4,-.2)),5.6),(_vira(_reto(_IND,20,-.2)),5.6),([(8,-5),(13.4,-13),(13.8,-22)],5.8)],dorso=True,unhas=True),
 'punho':dict(palma=_PUNHO,dedos=[*_CURTOS,([(-9,-4),(-7,-10),(1.6,-11.4)],5.8)]),
 'aponta':dict(palma=_PUNHO,dedos=[(_reto((-7.2,-17),25,-.4),5.8),*_CURTOS[:3],([(-9,-4),(-7,-10),(1.6,-11.4)],5.8)]),
 # o indicador erguido, visto pelo dorso: dedo nos lábios
 'cala':dict(palma=_DORSO,dedos=[*_NOS,(_reto((7.,-17),25,-.6),5.8)],dorso=True,unhas='polegar'),
 # pensando: o indicador deita sobre o queixo, o polegar sobe pelo lado do rosto e os outros dedos ficam dobrados
 'pensa':dict(palma=_DORSO,dedos=[*_NOS,(_reto((7.,-17),22,-1.),5.6),([(8,-5),(14.4,-11),(17.,-21)],5.8)],dorso=True,unhas=True),
 # segurando algo em pé (celular, copo): os dedos dão a volta pela frente, e o braço entra pelo lado
 'segura':dict(palma=[(17,5),(9,-1),(6.4,-10),(5,-24),(8.4,-28.6),(13,-27),(17.4,-18),(22,-8),(26,-3)],raiz=(20.4,0),eixo=-34,dorso=True,dedos=[([(9.4,-5.6),(2,-6),(-6.4,-6)],5.4),([(10.6,-11.8),(2,-12.2),(-8,-12.2)],5.8),([(11,-18.2),(2,-18.8),(-8.2,-18.6)],5.8),([(10,-24.4),(2,-25.2),(-7.4,-25)],5.6)],atras=[([(6,-22),(-1,-30),(-6,-34)],6.)]),
 # telefone no ouvido, de perfil: o dorso à vista, os dedos para trás e o aparelho por baixo da mão. objeto = (x, y, graus) de onde ele sai
 'ouvido':dict(palma=_vira(_PALMA),dedos=[(_vira(_reto(_MIN,12,-1.)),4.8),(_vira(_reto(_ANU,15.5,-.6)),5.4),(_vira(_reto(_MED,17,0)),5.6),(_vira(_reto(_IND,15.5,.6)),5.6),([(8,-5),(13.,-12),(13.,-20)],5.8)],dorso=True,unhas=True,objeto=(-14,4,24)),
 # segurando algo pequeno e chato (cartão, foto, papel): polegar na frente, dedos atrás
 'pinca':dict(palma=[(-6,1),(-8.6,-7),(-8,-15),(-2,-19),(5,-19),(9.6,-13),(8.6,-4),(7,1)],atras=[([(6,-14),(7,-22),(3.6,-28)],5.2),([(2,-16),(2,-25),(-1.6,-31)],5.4)],dedos=[([(7.4,-11),(6.4,-16.6),(1.4,-17.6)],5.),([(-6.6,-6),(-8,-15),(-4.6,-24)],6.2)],unhas='polegar'),
}
# onde a mão chega no close, para o braço da direita da tela: gesto, punho, ângulo (graus, + gira para a direita) e z = (de, até) à frente do ombro. A origem é o meio
# dos olhos; com 'corpo', a base do pescoço, e aí não acompanha a cabeça. O cotovelo sai da conta: um número é a folga dele até o corpo; um par, onde a pose o quer, a partir do ombro. `lado_pose` é a de perfil; `lado='esq'`, o outro braço.
POSES={
 'queixo':dict(gesto='pensa',punho=(24,60),ang=-46,z=(30,75),cotovelo=(-10,64),lado_pose=dict(gesto='punho',punho=(-26,58),ang=14,z=(0,50),cotovelo=(-55, 64))),
 'silencio':dict(gesto='cala',punho=(-1,67),ang=-6,z=(35,75),cotovelo=(-26,60),lado_pose=dict(punho=(-36,58),ang=-4,z=(0,45),cotovelo=(-65, 63))),
 'peito':dict(gesto='plana',punho=(33,62),ang=-66,z=(28,48),corpo=True,lado_pose=dict(punho=(1,70),ang=-52,z=(0,40))),
 'boca':dict(gesto='plana',punho=(20,51),ang=-42,z=(30,75),cotovelo=(-10,58),lado_pose=dict(punho=(-34,55),ang=7,z=(0,45),cotovelo=(-62, 60))),
 'testa':dict(gesto='plana',punho=(24,4),ang=-52,z=(5,45),cotovelo=(34,-22),lado_pose=dict(punho=(-22,17),ang=-4,z=(0,12),cotovelo=(-76, 14))),
 'telefone':dict(gesto='segura',punho=(62,28),ang=0,z=(0,30),objeto='telefone',lado_pose=dict(gesto='ouvido',punho=(-21,35),ang=32,z=(0,45))),
 'mostra':dict(gesto='pinca',punho=(50,28),ang=-10,z=(20,60),corpo=True,cotovelo=20,objeto='cartao',lado_pose=dict(punho=(-48,14),ang=-8,z=(0,20),cotovelo=(-72, 63))),
 'segura':dict(gesto='segura',punho=(30,66),ang=0,z=(30,55),objeto='caneca',corpo=True,lado_pose=dict(punho=(-34,52),z=(0,45))),
 'aceno':dict(gesto='aberta',punho=(79,-6),ang=2,z=(10,55),corpo=True,cotovelo=26,lado_pose=dict(punho=(-52,2),ang=-8,z=(0,20),cotovelo=(-80, 50))),
 'aponta':dict(gesto='aponta',punho=(78,0),ang=-2,z=(10,55),corpo=True,cotovelo=26,lado_pose=dict(punho=(-52,4),ang=-8,z=(0,20),cotovelo=(-80, 50))),
 'punho':dict(gesto='punho',punho=(46,30),ang=-8,z=(15,60),corpo=True,cotovelo=20,lado_pose=dict(punho=(-48,20),ang=-10,z=(0,20),cotovelo=(-70, 69))),
}
_VISTOS={'pensa':2}      # quantos dos últimos dedos mostram a unha, quando não são todos
OBJETOS={}      # nome -> f(M): desenha na mão M, entre a palma e os dedos. O vídeo pode registrar os seus com @objeto('nome')
def objeto(*nomes):
    def d(f): OBJETOS.update(dict.fromkeys(nomes,f)); return f
    return d

def _viz(m,d): 
    a,b=d; r=np.zeros_like(m); r[max(b,0):len(m)+min(b,0),max(a,0):m.shape[1]+min(a,0)]=m[max(-b,0):len(m)+min(-b,0),max(-a,0):m.shape[1]+min(-a,0)]; return r
class Mao:
    """Uma mão posta na tela T. `peca` pinta uma forma com luz na borda de cima e da esquerda, sombra na de baixo e da direita e contato no que está atrás."""
    def __init__(s,T,pele,x,y,ang=0.,k=1.,vira=False,base=(0,0),raiz=(0,0),curta=1.):
        s.T,s.S,s.z=T,PELE[pele] if isinstance(pele,str) else pele,T.z; s.k=k; a=np.radians(ang); c,n=np.cos(a),np.sin(a); e=-1 if vira else 1
        def f(p): u,v=(p[:,0]-raiz[0])*k,(p[:,1]-raiz[1])*k*curta; return np.stack([(e*(x+u*c-v*n)+base[0]),y+u*n+v*c+base[1]],1)*T.z
        s.f=f; s.usa()
    def usa(s): s.T.f=s.f; s.T.u=1.
    def peca(s,m,r,n=3,contato=True,luz=True):
        T=s.T; m=np.asarray(m); q=max(1,int(round(s.z*.8)))
        if not m.any(): return m
        if contato:
            v=np.zeros_like(m)
            for d in ((q,0),(0,q),(q,q)): v|=_viz(m,d)
            v&=~m&T.m; T.img[v]=T.img[v]*.55+r[0]*.12; v=(_viz(m,(-1,0))|_viz(m,(0,-1)))&~m&T.m; T.img[v]=T.img[v]*.5+r[1]*.5
        T.pinta(m,r[n])
        if luz:
            esc=m&~(_viz(m,(-q,0))&_viz(m,(0,-q))); esc2=m&~(_viz(m,(-2*q,0))&_viz(m,(0,-2*q))); cla=m&~(_viz(m,(q,0))&_viz(m,(0,q)))
            T.pinta(esc2,r[max(n-1,0)]); T.pinta(cla&~esc2,r[min(n+1,4)]); T.pinta(esc&~cla,r[max(n-2,0)])
        return m
    def bola(s,x,y,r,ry=None): t=np.linspace(0,2*np.pi,12,False); return s.T.mask(np.stack([x+r*np.cos(t),y+(ry or r)*np.sin(t)],1))
    def dedo(s,p,w,unha=False):
        T=s.T; p=np.asarray(p,float); L=np.linspace(w*1.06,w*.86,len(p)); m=T.fita(p,L)|s.bola(*p[-1],w*.43)|s.bola(*p[0],w*.5); s.peca(m,s.S)
        if unha:
            d=p[-1]-p[-2]; d=d/max(np.hypot(*d),1e-6); u=s.bola(*(p[-1]+d*w*.06),w*.24,w*.3)&m; T.pinta(u,s.S[4]*.7+.3*hexs('#F6E4D2')[0])
    def desenha(s,gesto,obj=None,unhas=True):
        g=GESTOS[gesto]; T=s.T; f=s.f
        if obj is not None and g.get('objeto'):
            x,y,a=g['objeto']; a=np.radians(a); c,n=np.cos(a),np.sin(a); s.f=lambda p:f(np.stack([x+p[:,0]*c-p[:,1]*n,y+p[:,0]*n+p[:,1]*c],1)); s.usa(); obj(s); obj=None; s.f=f; s.usa()
        for p,w in g.get('atras',()): s.dedo(p,w)
        s.peca(T.mask(g['palma']),s.S)
        if obj is not None: s.usa(); obj(s); s.usa()
        n=len(g['dedos'])
        for i,(p,w) in enumerate(g['dedos']): s.dedo(p,w,unhas and (g.get('unhas') is True and i>=n-_VISTOS.get(gesto,n) or bool(g.get('unhas')) and i==n-1))
        for l in g.get('linhas',()): T.traco(l,s.S[2],None)

# coisas grandes na mão ---------------------------------------------------------------------------------------------------
def _pano(n): return RAMPA[n]
def _ret(M,x0,y0,x1,y1,r=1.6): return M.T.mask([(x0+r,y0),(x1-r,y0),(x1,y0+r),(x1,y1-r),(x1-r,y1),(x0+r,y1),(x0,y1-r),(x0,y0+r)],False)
@objeto('celular','telefone')
def _celular(M): M.peca(_ret(M,-9,-37,7,-2),_pano('shoe'),1); M.T.pinta(_ret(M,-7.4,-34.6,5.4,-5),_pano('slate')[2])
@objeto('celular_aceso')
def _aceso(M):
    M.peca(_ret(M,-9,-37,7,-2),_pano('shoe'),1); t=_ret(M,-7.4,-34.6,5.4,-5); M.T.pinta(t,hexs('#CFE3E4')[0])
    for y,a in ((-30,4),(-26,-1),(-21,3)): M.T.traco([(-5.4,y),(a,y)],hexs('#6E8F98')[0],1.4,t)
@objeto('caneca')
def _caneca(M):
    r=_pano('white'); T=M.T; M.peca(_ret(M,-22,-34,5,-2,2.4),r,3); T.pinta(_ret(M,-2,-32,4,-3),r[2]); M.peca(T.mask([(-22,-34),(-8.5,-37.4),(5,-34),(-8.5,-30.8)]),r,4); T.pinta(T.mask([(-19.6,-34),(-8.5,-36.2),(2.6,-34),(-8.5,-31.8)]),hexs('#4A2A20')[0])
@objeto('cartao')
def _cartao(M):
    r=_pano('white'); m=_ret(M,-20,-48,14,-24,.8); M.peca(m,r,3); T=M.T
    for y,a,b in ((-42,-15,2),(-37.6,-15,8),(-33.2,-15,5)): T.traco([(a,y),(b,y)],hexs('#8A7F84')[0],1.2,m)
@objeto('papel')
def _papel(M):
    r=_pano('white'); m=_ret(M,-22,-60,14,-16,.8); M.peca(m,r,3); T=M.T
    for i,b in enumerate((8,3,9,6,-2)): T.traco([(-17,-54+i*6.4),(b,-54+i*6.4)],hexs('#8A7F84')[0],1.2,m)
@objeto('flores')
def _flores(M):
    T=M.T; v=_pano('capa') if 'capa' in RAMPA else hexs('#1E2C20','#2E4630','#456A44','#6C9460','#9CBC84')
    for x,y in ((-14,-46),(-4,-54),(8,-50),(16,-42),(2,-40)): M.peca(T.fita([(-1,0),(x*.4,y*.5),(x,y)],[2.2,2.,1.6]),v,2,luz=False)
    for x,y,a in ((-18,-38,-.6),(18,-34,.6),(-6,-36,-.2),(9,-38,.3)): M.peca(T.mask([(x-5,y),(x,y-6),(x+6,y-1),(x,y+4)]),v,2)
    p=hexs('#6E1F33','#A33047','#D2506A','#EC8396','#F8C2C4')
    for x,y,q in ((-14,-48,6.6),(8,-52,6.8),(17,-42,6.),(-3,-57,7.),(2,-42,6.6)): M.peca(M.bola(x,y,q),p,2); M.peca(M.bola(x-.6,y-.6,q*.55),p,3,contato=False); T.pinta(M.bola(x,y,q*.2),p[1])
    M.peca(T.mask([(-9,-26),(8,-26),(5,2),(-6,2)],False),_pano('white'),3)
@objeto('chave')
def _chave(M):
    r=_pano('ambar'); T=M.T; m=M.bola(-3,-36,7)&~M.bola(-3,-36,3.4); M.peca(m,r,3); M.peca(T.fita([(-3,-29),(-3,-10)],3.2,False),r,3); M.peca(_ret(M,-3,-16,4,-12,.3),r,2)

# o braço ------------------------------------------------------------------------------------------------------------------
def _tubo(T,P,L,r,sombra,pontas=(True,True),claro=4,raiz=None):
    """Um osso vestido: máscara e cor. P = pontos no plano da tela, L = largura em cada um; a luz corre de través, da borda que está à esquerda ou acima."""
    P=np.asarray(P,float); m=T.fita(P,L,False)
    for i,q in ((0,pontas[0]),(-1,pontas[1])):
        if q: t=np.linspace(0,2*np.pi,20,False); m|=T.mask(np.stack([P[i,0]+L[i]/2*np.cos(t),P[i,1]+L[i]/2*np.sin(t)],1))
    return m,_luz(T,P[0],P[-1],(L[0]+L[-1])/2,r,sombra,claro,raiz)
def _luz(T,a,b,w,r,sombra,claro=4,raiz=None):
    A,C=T.tr([a,b]); d=C-A; c=np.hypot(*d); d=d/max(c,1e-6); n=np.array([d[1],-d[0]]); n=n if n@[-.8,-.6]>0 else -n; q=abs(n@[-.8,-.6])**.5*min(1.,c/(w*T.z*.8)); u=((T.xx-A[0])*n[0]+(T.yy-A[1])*n[1])/(w*T.z/2)
    k=np.minimum(np.digitize(.5+.34*u*q-sombra,(.12,.36,.66,.92)),claro); return r[k if raiz is None else np.where(raiz&(k==2),3,k)]
@lru_cache(maxsize=64)
def _roupa(quem,vista,traje): import rosto; return rosto.mangas(quem,vista,traje)
def _veste(T,j,quem,vista,traje,lado,onde):
    m=_manga(T,j,quem,vista,traje,lado,onde)
    if onde=='braco':
        p=str(_roupa(quem,vista,traje)['dir' if vista=='lado' else lado][0]).removesuffix('_m')
        if p in ESTAMPA: no_rosto(T,m,p,T.tr([j['O'][:2]])[0]+(3,2),T.z)
    return m
def _manga(T,j,quem,vista,traje,lado,onde):
    """Pinta o braço (onde='braco') ou o antebraço ('antebraco') da junta j. Devolve a máscara. Os dois acabam no mesmo cotovelo redondo e ali não há risco entre eles: é um braço
    só, dobrado; o risco volta no lado de dentro da dobra, onde o pano se junta."""
    cor,longa,xadrez,barra=_roupa(quem,vista,traje)['dir' if vista=='lado' else lado]; M=j['medidas']; r=PANO[cor] if isinstance(cor,str) else cor; S=PELE[GENTE[quem]['pele']]; O,C,H=(np.asarray(j[k][:2],float) for k in 'OCH'); pa,pe=M['pano'],M['pele']
    q=max(1,int(round(T.z*.8))); lon=lambda p:np.hypot(*(np.stack([T.xx,T.yy])-T.tr([p])[0][:,None,None]))/T.z; uni=lambda v:v/max(np.hypot(*v),1e-6)
    def poe(m,cor_,livre=None):      # contorno: 1 px escuro em volta, mais forte embaixo e à direita; livre = onde ele não entra
        v=(_viz(m,(q,0))|_viz(m,(0,q))|_viz(m,(q,q)))&~m&T.m; w=(_viz(m,(-1,0))|_viz(m,(0,-1)))&~m&T.m&~v
        if livre is not None: v&=~livre; w&=~livre
        T.img[v]=T.img[v]*.5+r[0]*.18; T.img[w]=T.img[w]*.72+r[1]*.12; T.pinta(m,cor_); return m
    if onde=='braco':
        d=C-O; c=max(np.hypot(*d),1e-6); d=d/c; n=np.array([-d[1],d[0]]); so=.24 if vista=='frente' and lado=='dir' else .08; A=T.tr([O,O+d]); e_=uni(A[1]-A[0]); frente=((T.xx-A[0][0])*e_[0]+(T.yy-A[0][1])*e_[1])/T.z; tronco=T.m.copy()
        R=pa[0]*.95; cava=lon(O-(R*.5,R*.4)); R*=.68; ombro=cava<R*1.12; claro=np.where(cava<R*2.6,1,2) if so>.2 else 4; raiz=(cava<R*2.6) if vista=='frente' and lado=='esq' else None; fora=tronco&((cava<R)|(frente<0)|((d[0]>.3)&(T.xx*e_[0]*np.sign(d[0])<A[0][0]*e_[0]*np.sign(d[0]))))      # a manga nasce da cava: uma costura curva no ombro, e dali para dentro é só o tronco; o braço aberto não passa por cima dele. Perto da cava o tom é o do tronco (claro, raiz)
        if vista=='lado': fora=np.zeros_like(tronco); ombro=frente<0; cava=np.full_like(cava,9e9)      # de perfil o ombro inteiro está à vista, redondo
        cobre=lambda m:m&~fora
        def costura(m): T.pinta(m&tronco&(cava<R+1.1),r[1])
        if vista=='frente': m=T.mask([B.leva(quem,p)+(0,j['O'][1]-M['ombro'][1]) for p in B.OMBRO_REDONDO])&~tronco; T.pinta(m,r[1 if lado=='dir' else 3]); ombro=ombro|_viz(m,(1,1))|m
        if longa:
            m,cor_=_tubo(T,[O,(O+C)/2,C],[pa[0],(pa[0]+pa[1])/2,pa[1]],r,so,claro=claro,raiz=raiz); m=poe(cobre(m),cor_,ombro)
            for u,l in ((.55,.34),):
                if c>34: T.pinta(T.fita([O+d*c*u-n*pa[1]*l,O+d*(c*u+2.6),O+d*(c*u+.6)+n*pa[1]*l*.7],[.6,1.5,.6]),r[1],m)
            costura(m)
        else:
            m0,cor_=_tubo(T,[(O+C)/2,C],[pe[0]*1.04,pe[0]],S,so-.04); m0=poe(cobre(m0),cor_,ombro); f=O+d*c*.74; m,cor_=_tubo(T,[O,(O+f)/2,f],[pa[0],pa[0]*.97,pa[0]*.94],r,so,(True,False),claro,raiz); m=poe(cobre(m),cor_,ombro)
            if c>24: T.pinta(T.fita([f-d*2.2-n*pa[0]*.46,f-d*1.6,f-d*2.2+n*pa[0]*.46],[.8,.8,.8],False),r[1],m); T.pinta(T.fita([O+d*c*.44-n*pa[0]*.3,O+d*(c*.44+3),O+d*(c*.44+1)+n*pa[0]*.3],[.6,1.5,.6]),r[1],m)
            if barra is not None and c>12: T.pinta(T.fita([f-d*2.2-n*pa[0]*.5,f-d*1.2,f-d*2.2+n*pa[0]*.5],[3.4,3.4,3.4]),barra[2],m)
            costura(m); m=m|m0
    else:
        d=H-C; c=max(np.hypot(*d),1e-6); d=d/c; n=np.array([-d[1],d[0]]); so=.02 if longa else -.06; w=pa[1] if longa else pe[0]; livre=lon(C)<w*.62; dentro=uni(uni(O-C)+d); x=np.array([-dentro[1],dentro[0]]); seno=max(np.sqrt(max(0.,(1-uni(O-C)@d)/2)),.25); canto=min(w*.5/seno,np.hypot(*(O-C))*.8); dobrado=np.hypot(*(O-C))>w*.55 and uni(O-C)@d>-.75      # canto = onde as duas bordas de dentro se cruzam
        if longa:
            m0,cor_=_tubo(T,[H-d*4,H+d*1.5],[pe[2],pe[2]],S,so,(False,False)); poe(m0,cor_); f=H-d*1.; m,cor_=_tubo(T,[C,(C+f)/2,f],[pa[1],(pa[1]+pa[2])/2*1.02,pa[2]],r,so,(True,False)); m=poe(m,cor_,livre)
            if c>20: T.pinta(T.fita([f-d*4.6-n*pa[2]*.5,f-d*4.2,f-d*4.6+n*pa[2]*.5],[.8,.8,.8],False),r[1],m)
            if dobrado:      # o pano se junta por dentro do cotovelo: duas dobras saindo do mesmo canto
                K=C+dentro*canto
                for a,l in ((.34,.6),(-.3,.42)): T.pinta(T.fita([K,K-dentro*w*l*.5+x*w*a*.3,K-dentro*w*l+x*w*a],[1.6,1.3,.6]),r[1],m|(T.m&(lon(C)<w*.5)))
            elif c>30: T.pinta(T.fita([C+d*c*.2-n*pa[1]*.3,C+d*(c*.2+2.6),C+d*(c*.2-.6)+n*pa[1]*.4],[.6,1.5,.6]),r[1],m)
        else:
            m,cor_=_tubo(T,[C,C+d*c*.34,H],[pe[0],pe[1],pe[2]],S,so,(True,True)); m=poe(m,cor_,livre)
            if dobrado: K=C+dentro*canto; T.pinta(T.fita([K,K-dentro*w*.2,K-dentro*w*.4+x*w*.12],[1.4,1.2,.6]),S[1],m)
    if xadrez and longa: from rosto_elenco import _xadrez; _xadrez(type('c',(),dict(T=T)),m,cor)
    return m
def normaliza(mao):
    """'queixo', dict(pose=..., lado=..., x=, y=, ang=, k=, objeto=, sobe=) ou uma lista deles -> tupla que serve de chave."""
    if not mao: return ()
    L=mao if isinstance(mao,(list,tuple)) else [mao]; R=[]
    for q in L:
        q=dict(pose=q) if isinstance(q,str) else {k:v for k,v in q.items() if v is not None}; fora=set(q)-{'pose','gesto','lado','x','y','ang','k','objeto','sobe'}
        if fora: raise ValueError(f"mao: não conheço {sorted(fora)}; use pose, gesto, lado, x, y, ang, k, objeto, sobe")
        if q.get('pose') not in POSES: raise ValueError(f"mao={q.get('pose')!r} não existe; há {', '.join(POSES)}")
        if q.get('gesto') not in (None,*GESTOS): raise ValueError(f"gesto {q['gesto']!r} não existe; há {', '.join(GESTOS)}")
        if q.get('objeto') not in (None,False,'nenhum',*OBJETOS): raise ValueError(f"objeto na mão do close: {q['objeto']!r} não existe; há {', '.join(sorted(OBJETOS))}. Registre o seu com @rosto_mao.objeto('nome')")
        if q.get('lado','dir') not in ('dir','esq'): raise ValueError("mao: lado é 'dir' ou 'esq' (lado da tela, sem espelho)")
        R.append(tuple(sorted((k,round(float(v),2) if isinstance(v,(int,float)) and not isinstance(v,bool) else v) for k,v in q.items())))
    return tuple(R)
def lados(maos): return tuple(sorted({dict(q).get('lado','dir') for q in maos if dict(q).get('sobe',1.)>PARADO}))
PARADO=.02      # abaixo disso o braço é o do busto, em repouso
def braco_da(quem,vista,q,cab=(0,0),resp=0.):
    """A junta (rosto_braco.junta) de uma mão pedida, já com o lugar da cabeça, os ajustes e a altura da pessoa. É o que o desenho usa, e o que o teste mede."""
    q=dict(q); P=dict(POSES[q['pose']]); P.update({'cotovelo':14.,**P['lado_pose']} if vista=='lado' else {}); g=GESTOS[q.get('gesto') or P['gesto']]; e=-1 if q.get('lado','dir')=='esq' and vista=='frente' else 1; c=GENTE[quem]; kx,ky=c.get('corpo',(1,1)); px,py=P['punho']
    if P.get('corpo'): px,py=px*kx-(10 if vista=='lado' and c.get('crianca') else 0),py*ky      # de lado, a cabeça de criança avança mais que o corpo: a mão fica à frente dela
    else: px+=e*((1 if vista=='lado' else -3)+cab[0]); py+=-43+(7 if c.get('crianca') else 0)+cab[1]+min(0,c.get('queixo',36)-36)*(py>30)
    ang=P['ang']+q.get('ang',0.)+g.get('eixo',0.); j=B.junta(quem,vista,(round(px+e*q.get('x',0.),1),round(py+q.get('y',0.),1)),ang,P['z'],P.get('cotovelo',14.),q.get('sobe',1.),resp,q.get('objeto',P.get('objeto')) not in (None,False,'nenhum')); j.update(vira=e<0,gesto=q.get('gesto') or P['gesto'],objeto=q.get('objeto',P.get('objeto')),ang=j['ang']-g.get('eixo',0.),k=q.get('k',1.)); return j
SOBRA=(110,130)      # o braço sai da largura e da altura do busto; a tela cresce para ele caber inteiro
def poe(img,m,org,z,quem,maos,vista='frente',cab=(0,0),espelho=False,resp=0.,traje=''):
    """Desenha os braços que gesticulam sobre o busto (img, m) já sem os de repouso daqueles lados. org = âncora do busto. Devolve (img, m, âncora, caixas das mãos)."""
    a,b=(int(round(v*z)) for v in SOBRA); h,w=m.shape; I=np.zeros((h+b,w+2*a,3),np.float32); N=np.zeros((h+b,w+2*a),bool); I[:h,a:a+w]=img; N[:h,a:a+w]=m; I[h:]=I[h-1]; N[h:]=N[h-1]
    T=Tela(w+2*a,h+b,org[0]+a,org[1],espelho); T.z=z; T.img=I; T.m=N; C=[]
    for q in map(dict,maos):
        if q.get('sobe',1.)<=PARADO: continue
        j=braco_da(quem,vista,q,cab,resp); lado=q.get('lado','dir'); e=-1 if j['vira'] else 1; tras=vista=='lado' and lado=='esq'; busto=(T.img.copy(),T.m.copy())
        reto=lambda: (setattr(T,'f',lambda p:np.stack([e*p[:,0],p[:,1]],1)*z),setattr(T,'u',1.))
        if tras: T.img=np.zeros_like(T.img); T.m=np.zeros_like(T.m)
        reto(); _veste(T,j,quem,vista,traje,lado,'braco')
        _veste(T,j,quem,vista,traje,lado,'antebraco'); g=GESTOS[j['gesto']]; o=j['objeto']; o=OBJETOS[o] if o and o!='nenhum' else None; gesto=j['gesto']
        M=Mao(T,GENTE[quem]['pele'],*j['H'][:2],j['ang'],j['medidas']['mao']*j['k'],j['vira'],(0,0),g.get('raiz',(0,0)),j['curta']); tinha=T.m.copy(); marca=T.img.copy(); M.desenha(gesto,o,not tras); l,co=np.where((T.img!=marca).any(-1)|(T.m&~tinha))
        if tras: v=busto[1]; T.img[v]=busto[0][v]; T.m|=v
        if len(l): C.append((int(co.min()),int(l.min()),int(co.max())+1,int(l.max())+1))
    return T.img,T.m,(org[0]+a,org[1]),tuple(C)
@lru_cache(maxsize=256)
def _solta(quem,gesto,ang,k,vira,obj,braco):
    T=Tela(260,260,130,130); g=GESTOS[gesto]; e=-1 if vira else 1
    if braco:
        a=np.radians(ang+g.get('eixo',0.)); m=B.medidas(quem,'frente'); f=k/m['mao']; m={**m,'pano':tuple(w*f for w in m['pano']),'pele':tuple(w*f for w in m['pele'])}; T.f=lambda p:np.stack([e*p[:,0],p[:,1]],1); c=np.array([-np.sin(a),np.cos(a)])*braco*k
        _veste(T,dict(O=c*2,C=c,H=np.zeros(2),medidas=m),quem,'frente','','dir','antebraco')
    Mao(T,GENTE[quem]['pele'],0,0,ang,k,vira,(0,0),g.get('raiz',(0,0))).desenha(gesto,OBJETOS[obj] if obj else None); l,c=np.where(T.m); s=(slice(l.min(),l.max()+1),slice(c.min(),c.max()+1)); i,m=T.img[s],T.m[s]; i.setflags(write=False); m.setflags(write=False); return i,m
def mao_solta(quem,gesto='aponta',ang=0,k=1.4,lado='dir',objeto=None,braco=70):
    """Só a mão, na pele e na manga da pessoa, para `Sobre`: dedo que aponta para um rosto, mão que entrega, mão que segura. Devolve (img, m)."""
    if gesto not in GESTOS: raise ValueError(f"gesto {gesto!r} não existe; há {', '.join(GESTOS)}")
    return _solta(quem,gesto,float(ang),float(k),lado=='esq',objeto,braco)
