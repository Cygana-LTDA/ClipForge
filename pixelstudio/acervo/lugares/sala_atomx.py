"""AtomX: sala técnica com a fila de racks à direita e um só cabo vermelho.

Muita coisa é posta pela TELA e não por metros: tl(px, py, z) devolve o ponto do mundo que cai naquele pixel. É o que deixa
cabos e réguas do rack com espessura exata em pixels.
"""
import sys
from motor import *
import motor as M, os
FICHAS=[
 {'id': 'atomx', 'nome': 'AtomX', 'resumo': 'sala de redes com racks e bobinas', 'canal': 'atomx'},
]
# Rampas frias; a luz ainda puxa um pouco ao quente, para casar com as do personagem.
rampa('concreto','#24242D','#3B3C47','#575A63','#73777D','#8F9496','#AEB1AC')
rampa('piso','#1D1F28','#30333E','#474C57','#60666F','#7C8287','#9DA19F')
rampa('forro','#14151C','#1E2029','#2A2D37','#3A3E49','#525761','#6D7277')
rampa('rack','#07080D','#0F1118','#191C26','#262A36','#3A404C','#59606A')
rampa('aco','#1A1E29','#2A313E','#3F4957','#566270','#75808A','#9AA2A4')
rampa('cabo','#2B2C36','#4A4C57','#70737B','#9A9C9F','#C6C6C0','#ECE9DC')
rampa('folha','#5A5D68','#83878F','#A9ADB0','#C8CAC7','#DEDDD4','#EFEDE2')
rampa('fria','#6E8088','#93A5AA','#B9C8C8','#D6E1DC','#EAF1EA','#FBFDF6')
rampa('led','#0C2A1E','#1C5A3A','#2E9A58','#5ED07E','#A6F0A8','#E0FFD8')
rampa('ambar','#3A200C','#7A4714','#B87420','#E6A53A','#F8CF72','#FFEFC0')
rampa('compensado','#241A1C','#46332E','#6E5140','#957052','#B8926A','#D6B68A')
rampa('azulao','#101726','#1B2A44','#29456A','#3D648C','#6189A6','#94B2BE')
S=Sala(cx=66); S.grao=.0015; F_=6.4; TETO=4.0; DIR=2.44
def tl(px,py,z): return ((px-S.cx)*z/S.f,S.olho-(py-S.hz)*z/S.f,z)
def m(px,z): return px*z/S.f

def fixa(q,k,cor):
    """Cor fixa que sobrevive ao filtro de pixel solto do motor: cada cor leva uma soma própria, que só serve de chave."""
    q.pinta(k,cor=cor); q.dt[k]=.03+.02*((NOMES.index(cor[0])*6+cor[1])%97)
def carimbo(q,x0,y0,linhas,cores):
    """Desenho em texto, um pixel por letra, com o canto de cima à esquerda no pixel (x0, y0) da tela."""
    for j,l in enumerate(linhas.strip('\n').split('\n')):
        for i,c in enumerate(l):
            if c in cores: fixa(q,(q.px==x0+i)&(q.py==y0+j),cores[c])

def cabo(pts,larg,cor=('cabo',4),tex=None,sombra=True):
    """Cabo com `larg` pixels na tela, em qualquer distância. cor fixa, ou tex própria."""
    p=Cabo(S,pts,larg/2/S.f,cor[0],tex=tex or (lambda q:fixa(q,q.u>-9,cor)),sombra=sombra); return S.junta(p)
def vermelho(q):
    """O cabo da marca: miolo vermelho em três tons e contorno branco dos dois lados."""
    for a,b,c in ((-9,-.62,('cabo',5)),(-.62,-.2,('vermelho',4)),(-.2,.2,('vermelho',3)),(.2,.62,('vermelho',2)),(.62,9,('cabo',4))): fixa(q,(q.u>=a)&(q.u<b),c)

# cômodo ----------------------------------------------------------------------------------------------------------
def polilinha(a,b,pts):
    """Distância à linha quebrada e o vetor até o ponto mais perto."""
    d=np.full(len(a),9e9); vx=np.zeros(len(a)); vy=np.zeros(len(a))
    for (x0,y0),(x1,y1) in zip(pts,pts[1:]):
        e2=(x1-x0)**2+(y1-y0)**2; t=np.clip(((a-x0)*(x1-x0)+(b-y0)*(y1-y0))/e2,0,1); p,q=a-x0-t*(x1-x0),b-y0-t*(y1-y0); r=np.hypot(p,q); k=r<d
        d,vx,vy=np.where(k,r,d),np.where(k,p,vx),np.where(k,q,vy)
    return d,vx,vy
def canaleta(q,a,b,pts,larg,f):
    """Canaleta em relevo: quina clara do lado da luz (cima, esquerda) e escura do outro."""
    d,vx,vy=polilinha(a,b,pts); px=q.fu.max(); q.pinta(f&(d<larg/2),soma=.02); bo=f&(d<larg/2)&(d>=larg/2-px); luz=-vx*.55+vy*.8>0
    q.pinta(bo&luz,nivel=1); q.pinta(f&(d>=larg/2)&(d<larg/2+px)&~luz,nivel=-1)
def fundo(q):
    f=q.face=='frente'
    # abaixo da calha a parede recebe a luz do forro: é o que solta a roupa escura; acima, fica mais calma para o título
    q.pinta(f&(q.y<=2.80),soma=.19); q.pinta(f&(q.y>2.80),soma=-.07)
    for pts in ([(-3,3.62),(-.55,3.62),(.35,2.72)],[(-3,3.36),(-.65,3.36),(.0,2.71)],[(4,3.62),(1.95,3.62),(1.05,2.72)],[(-.69,1.0),(-.69,.62),(-.44,.37),(2,.37)]): canaleta(q,q.x,q.y,pts,.13,f&((q.y>2.8)|(q.y<1)))
    q.pinta(f&(q.y<=2.80)&(q.y>2.42)&(q.x+q.y>.98)&(q.x<2.30),nivel=-1)     # sombra da calha, desenhada reta
    q.pinta(f&(q.px>41)&(q.px<44)&(q.py>126)&(q.py<191),nivel=-1)     # sombra do cabo na descida
    q.pinta(f&(q.y<.13),'forro',soma=-.02); q.pinta(f&q._fio(q.y,q.fv,.14,.01),nivel=1)
def direita(q):
    f=q.face=='esq'; q.pinta(f,soma=-.05); q.pinta(f&(F_-q.z<.10),nivel=-1)
    canaleta(q,q.z,q.y,[(9,3.62),(0,3.62)],.13,f)
FURO=(.92,3.6)     # canto da placa que está aberta
def piso(q):
    f=q.face=='topo'; p=.6; i,j=np.floor((q.x+.28)/p).astype(int),np.floor(q.z/p).astype(int)
    q.pinta(f,soma=np.array([-.09,-.03,-.03,0,0,.09])[(acaso_v(i,j,3)*6).astype(int)])
    jx,jz=q.grade(q.x+.28,q.fu,p),q.grade(q.z,q.fv,p); q.pinta(f&(jx|jz),nivel=-1); q.pinta(f&~(jx|jz)&q.grade(q.z+q.fv,q.fv,p),nivel=1)
    for u,w in ((-.36,5.36),(.03,5.36),(-.34,5.74),(.02,5.74)): q.pinta(f&(q.x>u)&(q.x<u+.20)&(np.abs(q.z-w-(q.x-u)*.5)<.05),nivel=-1)     # sombra dos pés da escada
    # placa aberta: o olho segue até o fundo do vão, 0,10 m abaixo, onde passam os cabos penteados
    a,b=FURO; k=f&(q.x>=a)&(q.x<a+p)&(q.z>=b)&(q.z<b+p); h=.10; e=1+h/S.olho; X,Z=q.x*e,q.z*e
    fx=k&(X>=a)&(X<a+p)&(Z<b+p); fixa(q,k&~fx&(Z>=b+p),('forro',2)); fixa(q,k&(Z<b+p)&(X>=a+p),('forro',3)); fixa(q,k&(Z<b+p)&(X<a),('forro',1)); fixa(q,fx,('forro',0))
    for n in range(7): fixa(q,fx&(np.abs(Z-b-.25-n*.05)<.025),('cabo',(4,2,3,1,4,2,3)[n]))
    fixa(q,k&((q.x<a+q.fu)|(q.x>=a+p-q.fu)|(q.z>=b+p-q.fv)|(q.z<b+q.fv)),('aco',4))
def teto(q):
    v=q.grade(q.x+.3,q.fu,.9,.10); q.pinta(q.u>-9,cor=('forro',1)); q.pinta(v,nivel=1); q.pinta(q.grade(q.x+.3-.10,q.fu,.9),nivel=-1); q.pinta(q.grade(q.z,q.fv,1.2,0,.2)&~v,nivel=-1)
PX_=(12-66)*F_/S.f     # centro da porta
S.comodo(vaos_fundo=[(PX_-.43,0,PX_+.43,2.1)],esq=-2.0,dir=DIR,fundo=F_,teto=TETO,tex_fundo=fundo,tex_dir=direita,tex_piso=piso,tex_teto=teto,mat='concreto',mat_piso='piso',mat_teto='forro')
# luminária de forro, acima da faixa do título
with S.nome('luminaria'):
    S.caixa(.35,TETO-.07,3.62,1.7,.07,.30,'aco',sombra=False,tex=lambda q:(fixa(q,(q.face=='base')&q.ret(.05,.04,q.w-.05,q.h-.04),('fria',4)),fixa(q,(q.face=='base')&q.ret(.05,.04,q.w-.05,q.h-.04)&(np.abs(q.v-.15)<.014),('fria',1)),[fixa(q,(q.face=='base')&q.ret(.09,c-.022,q.w-.09,c+.022),('fria',5)) for c in (.092,.208)]))
S.cilindro(1.74,TETO-.05,4.7,.17,.05,'folha',r2=.19,sombra=False,tex=lambda q:(fixa(q,q.u>-9,('folha',0)),fixa(q,q.face=='base',('folha',1)),fixa(q,(q.face=='base')&(np.hypot(q.u-.19,q.v-.19)<.09),('folha',2)))); S.caixa(1.74,TETO-.06,4.62,.03,.01,.03,'led',.4,sombra=False)     # ponto de Wi-Fi no forro

# racks -----------------------------------------------------------------------------------------------------------
ZR,LR,AR=5.0,31,104            # frente do rack: profundidade, largura e altura em pixels
YR=S.olho+m(22,ZR); FR=1.1     # topo e fundo em metros
class Folha:
    """Frente do rack pixel a pixel: cada ponto guarda (rampa, nível)."""
    def __init__(s,w,h,cor): s.c=np.empty((h,w),object); s.ret(0,0,w,h,cor)
    def ret(s,x,y,w,h,cor):
        for j in range(max(0,y),min(s.c.shape[0],y+h)):
            for i in range(max(0,x),min(s.c.shape[1],x+w)): s.c[j,i]=cor
    def tex(s,x0,y0):
        cores=sorted({c for l in s.c for c in l}); n=np.array([[cores.index(c) for c in l] for l in s.c]); h,w=n.shape
        def t(q):
            i,j=q.px-x0,q.py-y0; f=(q.face=='frente')&(i>=0)&(i<w)&(j>=0)&(j<h); cod=np.full(len(i),-1); cod[f]=n[j[f],i[f]]
            for k,c in enumerate(cores): fixa(q,cod==k,c)
        return t
def frente_rack(unidades,sem):
    """unidades = lista de (tipo, altura em px), de cima para baixo. Devolve a folha e a linha de cada unidade."""
    F=Folha(LR,AR,('rack',0)); F.ret(0,0,LR,AR,('rack',2)); F.ret(0,0,1,AR,('rack',5)); F.ret(1,0,1,AR,('rack',3)); F.ret(LR-1,0,1,AR,('rack',1)); F.ret(0,0,LR,1,('rack',5)); F.ret(1,1,LR-2,1,('rack',3)); F.ret(2,2,LR-4,AR-6,('rack',0)); F.ret(0,AR-4,LR,1,('rack',4))
    y=3; onde=[]
    for n,(tipo,h) in enumerate(unidades):
        x,w=5,21; onde.append(y); r=lambda *k:acaso(sem,n,*k)
        if tipo=='patch':
            F.ret(x,y,w,h,('aco',2)); F.ret(x,y,w,1,('aco',4)); F.ret(x,y+h-1,w,1,('aco',1))
            for i in range(1,w-1,2): F.ret(x+i,y+1,1,2,('rack',0) if r(i)<.25 else ('cabo',5 if i%4==1 else 3))
        if tipo=='fios':
            for i in range(1,w-1,2): F.ret(x+i,y,1,h,('cabo',4 if i%4==1 else 2))
            F.ret(x,y+h//2,w,1,('rack',1))
        if tipo=='switch':
            F.ret(x,y,w,h,('aco',2)); F.ret(x,y,w,1,('aco',4)); F.ret(x,y+h-1,w,1,('aco',1)); F.ret(x+1,y+2,w-6,2,('rack',0))
            for i in range(1,w-5,2): F.ret(x+i,y+1,1,1,('ambar',3) if r(i)<.16 else ('led',3) if r(i)<.8 else ('led',1))
            for i in range(1,w-5,2): F.ret(x+i,y+2,1,1,('cabo',4 if i%4==1 else 3))
            F.ret(x+w-3,y+2,1,1,('led',4))
        if tipo=='org': F.ret(x,y,w,h,('rack',2)); F.ret(x,y,w,1,('rack',4)); [F.ret(x+i,y+1,1,h-2,('rack',0)) for i in range(2,w-1,3)]
        if tipo=='servidor':
            F.ret(x,y,w,h,('rack',3)); F.ret(x,y,w,1,('rack',5)); F.ret(x,y+h-1,w,1,('rack',1)); F.ret(x,y+1,1,h-2,('aco',4)); F.ret(x+w-1,y+1,1,h-2,('aco',3))
            for i in range(2,w-6,4): F.ret(x+i,y+2,3,h-3,('rack',1)); F.ret(x+i,y+2,3,1,('rack',4))
            F.ret(x+w-4,y+2,1,1,('led',3 if r(1)<.8 else 1)); F.ret(x+w-4,y+4,1,1,('ambar',3) if r(2)<.3 else ('led',2))
        if tipo=='discos':
            F.ret(x,y,w,h,('rack',2)); F.ret(x,y,w,1,('rack',5))
            for i in range(1,w-2,3): F.ret(x+i,y+2,2,h-3,('rack',4)); F.ret(x+i+1,y+2,1,h-3,('rack',3)); F.ret(x+i,y+h-2,1,1,('led',3) if r(i)<.6 else ('led',1))
        if tipo=='cego': F.ret(x,y,w,h,('rack',1)); F.ret(x,y,w,1,('rack',3))
        if tipo=='nobreak':
            F.ret(x,y,w,h,('rack',3)); F.ret(x,y,w,1,('rack',5)); F.ret(x,y+h-1,w,1,('rack',1))
            for j in range(3,h-2,2): F.ret(x+8,y+j,w-10,1,('rack',1))
            for j in range(3): F.ret(x+2+j*2,y+3,1,1,('led',3))
        y+=h+(tipo not in ('patch','fios'))
    # feixes penteados nas duas laterais, com abraçadeira
    for a in (2,LR-4):
        F.ret(a,6,1,AR-28,('cabo',3)); F.ret(a+1,6,1,AR-28,('cabo',1))
        for j in range(12,AR-24,11): F.ret(a,j,2,1,('rack',0))
    return F,onde
def lateral(q):
    e=q.face=='esq'; q.pinta(e,soma=-.10); q.pinta(e&q.moldura(.06,.06,q.w-.06,q.h-.06),nivel=-1); q.pinta(e&q.fioh(q.h*.52,.02),nivel=-1); q.pinta(e&(q.u>q.w-q.fu),nivel=1)
    for a in (1.45,.45): q.pinta(e&q.ret(.25,a,q.w-.25,a+.36)&(np.mod(q.v,.08)<.04),nivel=-1)
def rack(px,uni,sem):
    F,onde=frente_rack(uni,sem); w=m(LR,ZR); x=(px-S.cx)*ZR/S.f+w/2; t=F.tex(px,S.hz-22)
    S.caixa(x,.0,ZR+FR/2,w,YR,FR,'rack',tex=lambda q:(lateral(q),t(q))); return onde
R1=[('cego',3),('patch',4),('fios',5),('switch',5),('org',3),('patch',4),('fios',5),('switch',5),('cego',3),('servidor',6),('servidor',6),('servidor',6),('discos',9),('discos',9),('nobreak',12)]
R2=[('patch',4),('fios',5),('switch',5),('org',3),('servidor',6),('servidor',6),('cego',5),('discos',9),('servidor',6),('servidor',6),('servidor',6),('cego',4),('nobreak',12),('nobreak',8)]
PX1=118; 
with S.nome('rack1'): on1=rack(PX1,R1,1)
with S.nome('rack2'): rack(PX1+LR,R2,2)

# calha, cabos penteados e o cabo vermelho ------------------------------------------------------------------------
ZC=6.08
def barra(px0,px1,py0,py1,z,esp,mat,tom=0.,**k):
    a,b=tl(px0,py1,z),tl(px1,py0,z); return S.caixa((a[0]+b[0])/2,a[1],z+esp/2,b[0]-a[0],b[1]-a[1],esp,mat,tom,**k)
with S.junto():
    barra(-4,164,110,111,ZC,.02,'aco',.15,sombra=False); barra(-4,164,121,123,ZC,.30,'aco',.10,sombra=False)
    for p in range(4,164,16): barra(p,p+1,111,121,ZC,.02,'aco',.12,sombra=False)
for i,c in enumerate(((3,'cabo'),(1,'cabo'),(4,'cabo'),(2,'cabo'))): cabo([tl(-6,117.5+i,6.2),tl(164,117.5+i,6.2)],1,(c[1],c[0]),sombra=False)
for p in (22,84,152):    # mão-francesa a 45°
    cabo([tl(p+.5,123,6.1),tl(p+.5,133,6.36)],1.4,('aco',2),sombra=False)
for a,b in ((131,7),(156,4)):
    barra(a,a+b*2-1,123,152,6.16,.02,'cabo',sombra=False,tex=lambda q:fixa(q,q.u>-9,('cabo',0)))     # fundo escuro, para os fios se separarem
    for i in range(b): cabo([tl(a+.5+i*2,152,6.0),tl(a+.5+i*2,119,6.15)],1,('cabo',(4,2,3)[i%3]),sombra=False)
    for y in (128,138): cabo([tl(a+.5,y+.5,5.95),tl(a+b*2-1.5,y+.5,5.95)],1,('cabo',0),sombra=False)     # abraçadeira do feixe
YS=S.hz-22+on1[7]+3
ZP=ZR-.05
with S.nome('cabo_vermelho'):
    cabo([tl(129.5,YS,ZP),tl(124.5,YS,ZP),tl(120.5,YS-4,ZP),tl(120.5,143.5,ZP),tl(105.5,128.5,ZC-.05),tl(105.5,119.5,ZC-.05),tl(101.5,115.5,ZC-.05),tl(44.5,115.5,ZC-.05),tl(39.5,120.5,ZC-.05),tl(39.5,125.5,ZC-.05),tl(39.5,134,F_-.05),tl(39.5,193,F_-.05)],5,tex=vermelho,sombra=False)
with S.nome('plugue'):
    barra(130,134,int(YS)-2,int(YS)+3,ZP-.03,.06,'cabo',tex=lambda q:(fixa(q,q.u>-9,('cabo',3)),fixa(q,q.py==int(YS)-2,('cabo',5)),fixa(q,q.px==133,('rack',1))))
def ponto(q):
    f=q.face=='frente'; q.pinta(f,cor=('folha',4)); q.pinta(f&q.moldura(0,0,q.w,q.h),cor=('folha',2))
with S.junto(): barra(34,45,190,201,F_-.04,.04,'folha',tex=ponto)
barra(37,42,190,195,F_-.10,.06,'rack',.3)

# parede da esquerda: porta e planta baixa ------------------------------------------------------------------------
def vidro(q):
    fixa(q,(q.face=='frente')&q.ret(q.w-.135,.92,q.w-.055,1.09),('rack',2))
    f=q.face=='frente'; a=q.ret(q.w-.24,1.12,q.w-.10,1.86); fixa(q,f&a,('ambar',3)); fixa(q,f&a&(q.v<1.36),('ambar',2)); fixa(q,f&a&(np.abs(q.v-1.36)<q.fv*.6),('ambar',1)); fixa(q,f&a&(np.abs((q.v-1.55)-(q.u-q.w+.24)*1.)<q.fv*.9),('ambar',4)); q.pinta(f&q.moldura(q.w-.265,1.095,q.w-.075,1.885),cor=('rack',2))
porta(S,PX_,vao=True,mat='aco',batente='forro',tex=vidro)
PLANTA='''
###########################
#.......#........#........#
#.......#........#........#
#..o....#...o....#...o....#
#................#........#
#.......#.................#
####.####........#........#
#.......#####.#########.###
#.......#.................#
#..o....#.................#
#.........................#
#.......#....o.......o....#
#.......#.................#
##########.################
'''
def planta_baixa(q):
    f=q.face=='frente'; q.pinta(f,cor=('folha',4)); q.pinta(f&(q.v<q.fv*1.2),cor=('folha',2))
    carimbo(q,49,137,PLANTA,{'#':('aco',1),'o':('rack',3)})
    for i in (48,76): fixa(q,f&(q.px==i)&(q.py==136),('azulao',3))     # alfinetes
    fixa(q,f&(q.py==153)&(q.px>64)&(q.px<76),('aco',4)); fixa(q,f&(q.py==155)&(q.px>68)&(q.px<76),('aco',4)); fixa(q,f&(q.py>152)&(q.py<156)&(q.px>48)&(q.px<54),('aco',3))
with S.nome('planta_baixa'):
    barra(47,78,135,158,F_-.02,.02,'folha',tex=planta_baixa)
# chão ------------------------------------------------------------------------------------------------------------
def bobina(px,z,r,larg,giro,cor=('cabo',4),disco='compensado',y=0.):
    """Carretel em pé, com o eixo quase virado para a câmera."""
    with S.em((px-S.cx)*z/S.f,z,y+r,giro):
        def disco_(q):
            c=q.face=='topo'; d=np.hypot(q.u-r,q.v-r); an=np.arctan2(q.v-r,q.u-r); fixa(q,c&(d>r-q.fv*1.1),(disco,4)); fixa(q,c&(np.abs(d-r*.46)<q.fv*.6),(disco,2)); fixa(q,c&(d<r*.17),('rack',0))
            for k in range(3): fixa(q,c&(np.hypot(q.u-r-np.cos(k*2.094+.5)*r*.72,q.v-r-np.sin(k*2.094+.5)*r*.72)<q.fv*.9),(disco,1))
        with S.junto():
            for s in (-1,1): S.cilindro(0,-.0125,s*larg/2,r,.025,disco,-.06,incl=-90,tex=disco_)
        S.cilindro(0,-larg/2+.02,0,r*.80,larg-.04,cor[0],.10,incl=-90,tex=lambda q:q.pinta(np.mod(q.v,m(4.4,z))<m(2.2,z),nivel=-1))
with S.nome('bobina'):
    bobina(20,3.95,.27,.24,32)
def escada(px,z,h,giro):
    """Escada curta de abrir, com três degraus e plataforma."""
    with S.em((px-S.cx)*z/S.f,z,0,giro):
        a=11; c=h/np.cos(np.radians(a)); av=h*np.tan(np.radians(a))/2
        for s in (-1,1): S.caixa(s*.17,h/2-c/2,av,.035,c,.03,'aco',.0,incl=-a,sombra=False)
        for s in (-1,1): S.caixa(s*.20,h/2-c/2,-av,.04,c,.05,'metal',.06,incl=a,sombra=False)
        for k in range(1,4): S.caixa(0,h*k/4,-2*av*(1-k/4),.36,.035,.12,'metal',.02,sombra=False)
        S.caixa(0,h,0,.46,.04,.2,'aco',.12,sombra=False)
with S.nome('escada'):
    escada(59,5.55,1.12,0)
with S.nome('carretel'):
    S.recorte(*desenho('''
.aaaaaaaaaaa.
aabbbbbbbbbcc
dddddddddddde
..wgvgwgvgh..
..wgvgwgvgh..
..wgvgwgvgh..
..wgvgwgvgh..
..wgvgwgvgh..
aaaaaaaaaaacc
dddddddddddde
''',dict(a=('compensado',5),b=('compensado',4),c=('compensado',4),d=('compensado',3),e=('compensado',2),w=('cabo',4),g=('cabo',2),v=('cabo',3),h=('cabo',1))),(59-66)*5.5/S.f,1.16,5.5,(6.5,10))     # carretel pequeno, em cima da escada
def caixa_ferr(px,z,giro):
    with S.em((px-S.cx)*z/S.f,z,0,giro):
        S.caixa(0,0,0,.44,.17,.22,'azulao',.02,tex=lambda q:q.pinta((q.face=='frente')&(q.ret(.08,q.h-.05,.12,q.h)|q.ret(q.w-.12,q.h-.05,q.w-.08,q.h)),cor=('metal',4)))
        S.caixa(0,.17,0,.45,.05,.23,'azulao',.14)
        for s in (-1,1): S.caixa(s*.09,.22,0,.025,.05,.03,'metal')
        S.caixa(0,.27,0,.22,.028,.035,'metal',.1); S.caixa(-.165,.22,-.02,.075,.075,.05,'ambar',.02,tex=lambda q:q.pinta((q.face=='frente')&(np.hypot(q.u-q.w/2,q.v-q.h/2)<.02),cor=('rack',2)))
with S.nome('caixa_ferramentas'):
    caixa_ferr(48,3.45,-12)
# placa tirada do piso, com a ventosa de duas bocas em cima
with S.nome('placa'):
    with S.em((151-66)*3.12/S.f,3.12,0,-7):
        S.caixa(0,0,0,.58,.045,.50,'piso',.12,sombra=False,tex=lambda q:(q.pinta(q.face!='topo',soma=-.22),q.pinta((q.face=='topo')&q.moldura(.04,.04,q.w-.04,q.h-.04),nivel=-1)))
        for s in (-1,1): S.cilindro(s*.12,.045,0,.06,.03,'rack',.1)
        S.caixa(0,.075,0,.30,.03,.035,'ambar',-.08)
S.personagem('atomx',.385,4.0)
if __name__=='__main__': salva(sys.argv[1],S.render(sem=('pessoa',) if 'vazia' in sys.argv else ()))      # python -m acervo.lugares.sala_atomx saida.png [vazia]
