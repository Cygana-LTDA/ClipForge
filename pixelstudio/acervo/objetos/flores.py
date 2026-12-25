"""Flores em pixels: soltas, em ramalhete e em buquê; cartões, convite, anel, coração e mãos em close; e baldes e vasos para pôr numa sala.
Desenhos na grade do vídeo: uma Folha(w, h) recebe as formas e devolve (img, m) com .par(); buque e ramalhete devolvem também a âncora.
Tipos de flor: rosa, girassol, margarida, tulipa, bola, espiga. Cores: as chaves de R_ (rosa, creme, amarelo, laranja, lilas, ceu, folha...).
Numa sala: balde(S, x, z, y, tipo, cor), vaso_flor(...), fita(...) e desenho_em(S, f, x, y, z) para qualquer desenho seu. O balde usa a cor zinco
e o vaso a cor cremosa: crie-as com floricultura.cores()."""
import numpy as np,fonte,moveis
from functools import lru_cache
from salas import *
FICHAS=[
 {'id': 'balde', 'resumo': 'balde de lata com flores', 'canal': 'livre', 'cores': 'floricultura.cores', 'exemplo': {'args': [0, 3, 0, 'rosa', 'rosa']}},
 {'id': 'vaso_flor', 'resumo': 'vaso pequeno com flores', 'canal': 'livre', 'cores': 'floricultura.cores', 'exemplo': {'args': [0, 3, 0, 'tulipa', 'amarelo']}},
 {'id': 'fita', 'resumo': 'fita de cetim pendurada', 'canal': 'livre', 'cores': 'floricultura.cores', 'exemplo': {'args': [0, 1.2, 3, 0.7, 'rosa']}},
 {'id': 'desenho_em', 'resumo': 'qualquer desenho de flores.py posto na sala', 'canal': 'livre', 'cores': 'floricultura.cores', 'exemplo': {'sem_imagem': True}},
 {'id': 'desenho_buque', 'nome': 'desenho de buquê', 'resumo': 'buquê de rosas ou de girassóis, para tela cheia', 'canal': 'livre', 'exemplo': {'chama': ['rosas']}, 'codigo': 'buque'},
 {'id': 'desenho_buque_girassois', 'nome': 'buquê de girassóis', 'resumo': 'buquê de girassóis (girassol) pequeno, para pôr por cima da cena', 'canal': 'livre', 'exemplo': {'chama': ['girassois', 0.3]}, 'codigo': 'buque',
  'aprovacao': {'palavras': 'Eu gostei dos assets desse daqui', 'data': '2026-12-25', 'onde': 'prova P1, aprovada pelo usuário em 25/12/2026, sobre o vídeo p1-antes-depois'}},
 {'id': 'desenho_cartao', 'nome': 'desenho de cartão', 'resumo': 'cartão legível, com até três linhas e figura', 'canal': 'livre', 'exemplo': {'chama': [['PARA', 'VOCÊ']]}, 'codigo': 'cartao'},
 {'id': 'desenho_verso', 'resumo': 'as costas de um cartão', 'canal': 'livre', 'exemplo': {'chama': []}, 'codigo': 'verso'},
 {'id': 'desenho_convite', 'resumo': 'convite de festa pequeno', 'canal': 'livre', 'exemplo': {'chama': []}, 'codigo': 'convite'},
 {'id': 'desenho_celular', 'resumo': 'celular de frente, tocando', 'canal': 'livre', 'exemplo': {'chama': []}, 'codigo': 'celular'},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'desenho_em': {'kw': {'x': 0, 'y': 0, 'z': 3}, 'funcao': {'fz': 'ramalhete_rosa'}},
}

def hx(*h): return np.array([[int(x[i:i+2],16) for i in (1,3,5)] for x in h],np.float32)/255
R_={'rosa':hx('#33122A','#66203F','#A02F4C','#DA4A61','#EA7580','#F6A9A2'),'creme':hx('#6A5548','#A58A6C','#CDB48C','#E8D7AE','#F7EDCF','#FFFAE8'),
 'amarelo':hx('#5A3414','#9C641C','#D9982A','#F2C042','#FADD7A','#FFF2B8'),'laranja':hx('#4A1C1A','#8A3A22','#C8612C','#EA8A44','#F6B070','#FFD7A4'),
 'lilas':hx('#2A1F42','#4B3A70','#77609E','#9F88C0','#C4B2DA','#E4DAEC'),'ceu':hx('#1C2A4A','#33508A','#5A7EB8','#88A8D2','#B8CCE4','#E0EAF0'),
 'folha':hx('#0E1E1A','#1B3A2A','#2F5A38','#4C7E44','#7AA354','#B4C876'),'eucalipto':hx('#18302E','#2C504A','#4C766A','#74998A','#A0BBA6','#CCD8C0'),
 'miolo':hx('#1C1210','#35201A','#54331F','#7A4C28','#A06C38','#C8954E'),'kraft':hx('#3A2620','#6E4A34','#9A6E4A','#BE9166','#D9B487','#EDD3AA'),
 'papel':hx('#5C5054','#948A86','#C9BDA8','#E8DDC4','#F6F0E0','#FFFCF2'),'metal':hx('#201F28','#3C424D','#666D76','#979B99','#C6C4B4','#ECE8D8'),
 'fair':hx('#3A2430','#74483F','#A06E55','#C49A78','#DFBA97','#F0D3B2'),'rosada':hx('#40242E','#824B46','#B0745F','#D3A184','#E6C2A0','#F3D9BE'),
 'tan':hx('#33202B','#643B34','#90583F','#B5805A','#CC9C72','#E0B78E'),'browns':hx('#2B1A26','#54302C','#7C4933','#9E6A47','#B88659','#D0A278'),
 'manga':hx('#4A3C40','#83706A','#B9A48A','#D8C7A2','#E8DDBC','#F7F0D8'),'paleto':hx('#0C0A10','#1E1A24','#322C36','#4A424A','#63585A','#7F726C'),
 'azul':hx('#0A0E1C','#141E38','#22305A','#354A7C','#55709A','#8098B8'),'cinza':hx('#34343E','#5C5E68','#8A8D90','#B2B3AC','#CFCBBB','#E6E2D2'),
 'mesa':hx('#2C1C1C','#5A3E32','#8A6448','#B28860','#CFA97C','#E4C69C'),'noite':hx('#0E1024','#161A36','#212549','#33325E','#4C4371','#6E5A80'),'ouro':hx('#4A2A12','#8A5A1C','#C88C2C','#EDBC4A','#FBE08A','#FFF6D0'),
 'branco':hx('#4A4550','#77707A','#A39B98','#C9BFAC','#E0D7BE','#F3ECD6'),'muro':hx('#17141F','#262131','#3A3346','#564C5F','#776A78','#988892')}
CORT=(.17,.34,.52,.70,.87)
TINTA=hx('#26232B')[0]
class Folha:
    """Folha de pixels com formas sombreadas: luz de cima, à esquerda; contorno escuro opcional por forma."""
    def __init__(s,w,h): s.w,s.h=int(w),int(h); s.i=np.zeros((s.h,s.w,3),np.float32); s.m=np.zeros((s.h,s.w),bool); s.Y,s.X=np.mgrid[0:s.h,0:s.w]+.5
    def tom(s,m,r,t,borda=None):
        """Pinta m com a rampa r no tom t (0..1, escalar ou matriz). borda = nível do fio de contorno por dentro da forma."""
        if not m.any(): return m
        n=np.digitize(np.broadcast_to(t,m.shape),CORT); s.i[m]=R_[r][n][m]; s.m|=m
        if borda is not None: d=m&~(_ro(m)); s.i[d]=R_[r][borda]
        return m
    def cor(s,m,c): s.i[m]=c if not isinstance(c,tuple) else R_[c[0]][c[1]]; s.m|=m; return m
    def elipse(s,x,y,a,b=None,ang=0.,r='rosa',base=.55,luz=.34,borda=None):
        b=b or a; c,n=np.cos(np.radians(ang)),np.sin(np.radians(ang)); dx,dy=s.X-x,s.Y-y; u,v=(dx*c+dy*n)/a,(-dx*n+dy*c)/b; m=u*u+v*v<1; return s.tom(m,r,base-luz*((dx*.6+dy*.8)/max(min(a,b)*1.1,1)).clip(-1.2,1.2),borda)
    def capsula(s,x0,y0,x1,y1,r0,r1,r='tan',base=.62,luz=.36,borda=None):
        dx,dy=x1-x0,y1-y0; L=max(dx*dx+dy*dy,1e-6); u=(((s.X-x0)*dx+(s.Y-y0)*dy)/L).clip(0,1); ex,ey=s.X-x0-u*dx,s.Y-y0-u*dy; q=r0+(r1-r0)*u; d=np.hypot(ex,ey); return s.tom(d<q,r,base-luz*((ex*.55+ey*.83)/q),borda)
    def poli(s,P,r=None,t=.6,cor=None,borda=None):
        m=np.zeros((s.h,s.w),bool); Q=list(P)
        for (x1,y1),(x2,y2) in zip(Q,Q[1:]+Q[:1]):
            if y1!=y2: m^=((y1>s.Y)!=(y2>s.Y))&(s.X<(x2-x1)*(s.Y-y1)/(y2-y1)+x1)
        return s.cor(m,cor) if cor is not None else s.tom(m,r,t,borda)
    def ret(s,x0,y0,x1,y1,c,canto=0):
        m=(s.X>x0)&(s.X<x1)&(s.Y>y0)&(s.Y<y1)
        if canto: qx=np.maximum(np.maximum(x0+canto-s.X,s.X-(x1-canto)),0); qy=np.maximum(np.maximum(y0+canto-s.Y,s.Y-(y1-canto)),0); m&=np.hypot(qx,qy)<=canto
        return s.cor(m,c)
    def linha(s,x0,y0,x1,y1,c,e=1):
        n=int(max(abs(x1-x0),abs(y1-y0)))+1; u=np.linspace(0,1,n+1); X=np.floor(x0+(x1-x0)*u).astype(int); Y=np.floor(y0+(y1-y0)*u).astype(int)
        for a in range(e):
            for b in range(e): k=(X+a>=0)&(X+a<s.w)&(Y+b>=0)&(Y+b<s.h); s.i[Y[k]+b,X[k]+a]=R_[c[0]][c[1]] if isinstance(c,tuple) else c; s.m[Y[k]+b,X[k]+a]=True
    def letra(s,t,x,y,c,tam='p',neg=False,centro=True):
        q=fonte.escreve(t,tam,neg); h,w=q.shape; x0=int(round(x-w/2)) if centro else int(x); y0=int(y)-(fonte.TOPO*(2 if tam=='g' else 1)); s.cola(np.zeros((h,w,3),np.float32)+(R_[c[0]][c[1]] if isinstance(c,tuple) else c),q,x0,y0); return w
    def cola(s,i,m,x,y):
        x,y=int(round(x)),int(round(y)); h,w=m.shape; a,b,c,d=max(y,0),min(y+h,s.h),max(x,0),min(x+w,s.w)
        if a<b and c<d: k=m[a-y:b-y,c-x:d-x]; s.i[a:b,c:d][k]=i[a-y:b-y,c-x:d-x][k]; s.m[a:b,c:d]|=k
    def sombra(s,m,dx,dy,f=.62):
        """Escurece o que já está desenhado, com a forma m deslocada."""
        q=np.zeros_like(m); H,W=m.shape; q[max(dy,0):H+min(dy,0),max(dx,0):W+min(dx,0)]=m[max(-dy,0):H-max(dy,0),max(-dx,0):W-max(dx,0)]; q&=s.m; s.i[q]*=np.array([f,f*.96,f*1.04])
    def par(s): return s.i,s.m
    def corta(s):
        a=np.where(s.m.any(1))[0]; b=np.where(s.m.any(0))[0]; return s.i[a[0]:a[-1]+1,b[0]:b[-1]+1],s.m[a[0]:a[-1]+1,b[0]:b[-1]+1],(b[0],a[0])
def _ro(m): p=np.pad(m,1); return p[:-2,1:-1]&p[2:,1:-1]&p[1:-1,:-2]&p[1:-1,2:]
# flores ---------------------------------------------------------------------------------------------------------------
def flor(F,x,y,R,tipo='rosa',r='rosa',g=0.,sombra=True):
    """Uma flor vista de frente com raio R em pixels. Pequena (R<4) vira mancha com miolo; grande ganha pétalas."""
    dx,dy=F.X-x,F.Y-y; d=np.hypot(dx,dy); an=np.arctan2(dy,dx)+g; luz=-(dx*.6+dy*.8)/R
    if sombra and R>=3: k=(np.hypot(dx-1.2,dy-1.4)<R*1.0)&F.m; F.i[k]*=.62
    if tipo=='rosa':
        if R<4.2: m=d<R; F.tom(m,r,.56+.26*luz); F.tom(np.hypot(dx+.3,dy+.3)<R*.38,r,.26); F.tom((np.hypot(dx+R*.45,dy+R*.5)<R*.3),r,.80); return
        bd=R*(1+.06*np.cos(5*an+1)); m=d<bd; f=d/bd; s=f*2.7-an/(2*np.pi); q=s-np.floor(s); F.tom(m,r,.60+.46*(q-.42)+.24*luz-.12*(f<.35),1); F.tom((d<R*.16),r,.3)
    elif tipo in('girassol','margarida'):
        n=13 if tipo=='girassol' else 9; c=np.abs(np.cos(an*n/2)); bd=R*(.70+.30*c**.6); m=d<bd; F.tom(m,r,.60+.20*luz-.20*(c<.42)+.10*(d/R-.6)); ce=.46 if tipo=='girassol' else .32
        if tipo=='girassol':
            F.tom(d<R*ce,'miolo',.42+.25*luz); 
            if R>7: k=(d<R*ce)&((np.floor(F.X)+np.floor(F.Y))%2==0)&(d>R*ce*.35); F.i[k]=R_['miolo'][3 if R<14 else 4]; F.tom((d<R*ce)&(d>R*ce-1.1),'miolo',.1)
        else: F.tom(d<max(1.1,R*ce),'amarelo',.55+.3*luz)
    elif tipo=='tulipa':
        a=np.abs(dx)/(R*.72); t=dy/R; bd=np.sqrt((1-np.clip(t,-1,1)**2).clip(0))*1.0; topo=-.95+.55*np.abs(np.mod(a*1.5+.75,1.5)-.75)*1.0; m=(a<bd*1.02+.05)&(t>topo)&(t<1); F.tom(m,r,.56+.24*luz-.14*(np.abs(dx-R*.22)<.6)+.0,None)
    elif tipo=='bola':
        m=d<R*(1+.05*np.cos(7*an)); h=np.sin(np.floor(F.X/1.6)*12.9+np.floor(F.Y/1.6)*78.2)*43758.5; h-=np.floor(h); F.tom(m,r,.52+.30*luz+.26*(h-.5))
    elif tipo=='espiga':
        for j in range(7): yy=y-R*1.6+j*R*.5; F.elipse(x+np.sin(j*2.1+g)*.6,yy,max(1.,R*(.18+.07*j)),max(.9,R*.32),0,r,.55-.03*j)
def folha_(F,x,y,L,ang,r='folha',larg=.34,t=.5,nervo=True):
    """Folha comprida: base em (x, y), comprimento L, ângulo em graus a partir do alto (positivo = direita)."""
    a=np.radians(ang); ux,uy=np.sin(a),-np.cos(a); u=((F.X-x)*ux+(F.Y-y)*uy)/L; v=((F.X-x)*-uy+(F.Y-y)*ux)/L; w=larg*np.sin(np.pi*np.clip(u,0,1)**.8)*.5; m=(u>0)&(u<1)&(np.abs(v)<w); F.tom(m,r,t+.12*(v<0)-.10*(v>0)-.05*u)
    if nervo and L>12: F.linha(x+ux*L*.08,y+uy*L*.08,x+ux*L*.85,y+uy*L*.85,(r,1 if t<.6 else 2))
def ac(*k): import zlib; return zlib.crc32(repr(k).encode())/2**32
def ramalhete(e,tipo,r,larg=.42,alt=.42,n=13,raio=.062,folha='folha',sem=1,hastes=.12):
    """Flores em volta de uma haste, para pôr num balde ou vaso: larg e alt em metros, e = pixels por metro. Âncora = boca do balde."""
    w,h=int(larg*e*1.35)+8,int((alt+hastes)*e*1.18)+8; F=Folha(w,h); cx,cy=w/2,h-2; Rf=max(1.8,raio*e)
    for i in range(11): a=(i/10*2-1); folha_(F,cx+a*larg*e*.18,cy,(alt+hastes)*e*(.62+.3*ac(sem,i,'f'))*(1-.25*abs(a)),a*40,folha,.24,.30+.20*ac(sem,i),False)
    P=[]
    for i in range(n):
        u=(i+.5)/n; a=i*2.39996+sem; q=np.sqrt(u); P.append((cx+np.cos(a)*q*larg*e*.5,cy-hastes*e-alt*e*.40+np.sin(a)*q*alt*e*.42))
    P.sort(key=lambda p:p[1])
    if tipo=='espiga': 
        for x,y in P: F.linha(cx+(x-cx)*.3,cy,x,y,(folha,2))
    for i,(x,y) in enumerate(P): flor(F,x,y,Rf*(.88+.24*ac(sem,i,'r')),tipo,r if isinstance(r,str) else r[int(ac(sem,i,'c')*len(r))],i*1.3)
    if larg*e>14:
        for i in range(4): x,y=P[int(ac(sem,i,'g')*len(P))]; F.elipse(x+3*(ac(i,sem)-.5)*Rf,y+Rf*1.3,max(1.2,Rf*.45),max(1.,Rf*.3),40*(ac(i,sem,'a')-.5),folha,.5)
    return F.i,F.m,(cx,cy)
# buquês e cartões grandes ----------------------------------------------------------------------------------------------
def _laco(F,x,y,k,r='rosa'):
    for a in(-1,1): F.poli([(x,y),(x+a*13*k,y-8*k),(x+a*16*k,y-1*k),(x+a*12*k,y+6*k)],r,.60-.12*(a>0),borda=1); F.elipse(x+a*10*k,y-.6*k,3.4*k,2.3*k,0,r,.30); F.poli([(x+a*1,y+1),(x+a*7*k,y+18*k),(x+a*11*k,y+15*k),(x+a*4*k,y)],r,.55-.12*(a>0),borda=1)
    F.elipse(x,y,3.8*k,3.6*k,0,r,.62,borda=1)
@lru_cache(None)
def buque(tipo,k=1.,laco=True):
    """Buquê deitado visto de cima/de frente, flores para o alto. k=1 tem uns 92x120 px nas rosas e 76x104 nos girassóis. Âncora = nó do laço."""
    g=tipo=='rosas'; W=int(112*k)+8; H=int(154*k)+8; F=Folha(W,H); cx=W/2; no=110*k
    pr='papel' if g else 'kraft'
    F.poli([(cx-6*k,no),(cx-15*k,no+34*k),(cx+15*k,no+34*k),(cx+6*k,no)],pr,.50,borda=1); [F.linha(cx+a*2*k,no+2,cx+a*6*k,no+33*k,(pr,2)) for a in(-1,0,1)]
    for i in range(5): F.linha(cx+(i-2)*3*k,no+30*k,cx+(i-2)*5*k,no+41*k,('folha',2+(i%2)),max(1,int(1.6*k)))
    w=46*k if g else 38*k; F.poli([(cx-6*k,no+1),(cx-w,no-62*k),(cx-w*.62,no-74*k),(cx+w*.62,no-74*k),(cx+w,no-62*k),(cx+6*k,no+1)],pr,.42,borda=1)
    fl=[(a,L) for a,L in((-68,40),(68,40),(-48,46),(48,46),(-26,50),(26,50),(0,52))]
    for a,L in fl: folha_(F,cx+a*.32*k,no-52*k,L*k*(1. if g else .86),a,'eucalipto' if g else 'folha',.36,.52)
    if g:
        P=[(-31,-66,11),(31,-66,11),(-16,-84,11.5),(17,-83,11.5),(0,-94,11),(-37,-48,10),(38,-48,10),(-20,-62,13),(21,-61,13),(0,-73,14),(-9,-47,12),(13,-45,12)]
        for x,y in((-28,-88),(28,-90),(-44,-62),(45,-63),(7,-104)): 
            for j in range(3): F.elipse(cx+(x+j*3-3)*k,no+(y-j%2*4)*k,1.7*k,1.7*k,0,'creme',.9)
        for x,y,q in P: flor(F,cx+x*k,no+y*k,q*k,'rosa','rosa',x)
    else:
        for x,y,q in((-22,-72,15),(22,-74,15),(0,-56,16.5)): flor(F,cx+x*k,no+y*k,q*k,'girassol','amarelo',x*.1)
        for x,y in((-36,-58),(37,-56),(0,-90)):
            for j in range(3): F.elipse(cx+(x+j*3-3)*k,no+(y-j%2*3)*k,1.8*k,1.8*k,0,'creme',.8)
    q=[(cx-w,no-60*k),(cx-w*.45,no-44*k),(cx-2*k,no-31*k),(cx+w*.5,no-43*k),(cx+w,no-60*k),(cx+6*k,no+1),(cx-6*k,no+1)]; m=F.poli(q,pr,.74-.30*((F.X-cx)/w*.5+.5),borda=1)
    for a,b in((-.62,.55),(-.28,.80),(.25,.75),(.6,.5)): F.linha(cx+a*4*k,no-4*k,cx+a*w*.95,no-(30+22*abs(a))*k,(pr,2 if a<0 else 1))
    F.poli([(cx-w,no-60*k),(cx-w*.45,no-44*k),(cx-w*.3,no-39*k),(cx-w*.86,no-51*k)],pr,.92)
    if laco: _laco(F,cx,no,k,'rosa' if g else 'folha')
    i,m,(x0,y0)=F.corta(); return i,m,(cx-x0,no-y0)
def coracao(F,x,y,R,r='rosa',base=.58,borda=None):
    u,v=(F.X-x)/R,-(F.Y-y)/R; m=(u*u+v*v*1.05-.62)**3-u*u*v**3*1.15<0; return F.tom(m,r,base-.24*(u*.6-v*.8),borda)
def chave(F,x,y,L,ang=40,r='metal'):
    """Chave inglesa de comprimento L."""
    a=np.radians(ang); ux,uy=np.sin(a),-np.cos(a); q=L*.11; F.capsula(x-ux*L*.42,y-uy*L*.42,x+ux*L*.28,y+uy*L*.28,q,q,r,.60,.30); cx,cy=x+ux*L*.36,y+uy*L*.36; F.elipse(cx,cy,L*.22,L*.22,0,r,.62,.3)
    gx,gy=(F.X-cx)*ux+(F.Y-cy)*uy,(F.X-cx)*-uy+(F.Y-cy)*ux; k=(gx>-L*.02)&(np.abs(gy)<L*.075)&(np.hypot(F.X-cx,F.Y-cy)<L*.27); F.m&=~k; F.i[k]=0
def anel(F,x,y,R):
    d=np.hypot(F.X-x,F.Y-y); F.tom((d<R)&(d>R*.70),'ouro',.62-.3*((F.X-x)*.5+(F.Y-y)*.8)/R); t=y-R*1.0; k=R*.62; F.poli([(x-k*.62,t-k*.9),(x+k*.62,t-k*.9),(x+k,t-k*.35),(x,t+k*.6),(x-k,t-k*.35)],'ceu',.92,borda=2); F.linha(x-k*.8,t-k*.35,x+k*.8,t-k*.35,('ceu',3))
@lru_cache(None)
def cartao(linhas,w=94,h=62,r='rosa',figura=None,g=False):
    """Cartão legível: até três linhas (a do meio na cor r). figura: 'anel', 'coracao' ou 'chave', no canto de cima. g=True: letra grande."""
    F=Folha(w+3,h+3); F.ret(2,2,w+3,h+3,('miolo',0)); F.ret(0,0,w,h,('papel',4)); m=(F.X<w)&(F.Y<h); f=(np.minimum(np.minimum(F.X,w-F.X),np.minimum(F.Y,h-F.Y)))
    F.i[m&(f>2.9)&(f<4.1)]=R_[r][3]; F.i[m&((F.X>w-1)|(F.Y>h-1))]=R_['papel'][2]; n=len(linhas); p=h/(n+.35)
    for i,l in enumerate(linhas): F.letra(l,w*(.40 if figura and i==0 else .5),p*(i+.55)-(5 if g else 1),(r,3) if i==1 else TINTA,'g' if g else 'p',i!=1)
    x,y=w*.82,p*.85
    if figura=='anel': anel(F,x,y+2,6.5)
    elif figura=='coracao': coracao(F,x,y,7,r)
    elif figura=='chave': K=Folha(18,18); chave(K,9,9,13,48); F.cola(*K.par(),x-9,y-9)
    return F.i,F.m
@lru_cache(None)
def verso(w=94,h=62,r='rosa'):
    """As costas (ou a capa) do cartão: papel com um coração pequeno."""
    F=Folha(w+3,h+3); F.ret(2,2,w+3,h+3,('miolo',0)); F.ret(0,0,w,h,('papel',3)); m=(F.X<w)&(F.Y<h); f=(np.minimum(np.minimum(F.X,w-F.X),np.minimum(F.Y,h-F.Y))); F.i[m&(f>2.9)&(f<4.1)]=R_['papel'][2]; coracao(F,w/2,h/2,h*.17,r); return F.i,F.m
def convite(w=40,h=30):
    """Convite de casamento pequeno, sem letra: coração entre duas alianças. Lê-se já com 30 px de largura."""
    F=Folha(w+2,h+2); F.ret(1,2,w+2,h+2,('miolo',0)); F.ret(0,0,w,h,('papel',5)); m=(F.X<w)&(F.Y<h); f=np.minimum(np.minimum(F.X,w-F.X),np.minimum(F.Y,h-F.Y)); F.i[m&(f>1.9)&(f<3.1)]=R_['rosa'][3]
    for s in(-1,1): d=np.hypot(F.X-w/2-s*w*.10,F.Y-h*.68); F.cor((d<h*.17)&(d>h*.17-1.6),('ouro',3))
    coracao(F,w/2,h*.34,h*.15,'rosa'); return F.i,F.m
def largo(i,m,u):
    """Estreita o desenho na horizontal (cartão virando), por colunas inteiras."""
    w=m.shape[1]; n=max(2,int(round(w*abs(u)))); c=np.clip(((np.arange(n)+.5)*w/n).astype(int),0,w-1); return i[:,c],m[:,c]
# mãos em close -----------------------------------------------------------------------------------------------------------
def mao_lado(F,x,y,pele='rosada',manga='manga',lado=1,k=1.,comp=70):
    """Mão que vem da borda (lado 1 = direita) e segura algo pela ponta: (x, y) = onde os dedos apertam."""
    s=lado; F.capsula(x+s*30*k,y+3*k,x+s*comp*k,y+9*k,8.5*k,11*k,pele,borda=1); 
    if manga: F.capsula(x+s*52*k,y+7*k,x+s*(comp+40)*k,y+14*k,14*k,17*k,manga,borda=1); F.capsula(x+s*49*k,y-3*k,x+s*47*k,y+16*k,4*k,4*k,manga,.75,.2,borda=1)
    F.capsula(x+s*20*k,y+1*k,x+s*30*k,y+3*k,13*k,11*k,pele,borda=None)
    for i in range(4): yy=y-10.5*k+i*6.6*k; F.capsula(x+s*16*k,yy+1,x-s*(1+(1.5 if i in(1,2) else 0))*k,yy,3.9*k,3.3*k,pele,.70,.34,borda=1); F.elipse(x-s*(1+(1.5 if i in(1,2) else 0))*k,yy-.6,1.7*k,1.5*k,0,pele,.95,.05)
def polegar(F,x,y,pele='fair',lado=1,k=1.,unha=None,manga=None):
    """Mão segurando a beira de baixo de um cartão: palma por trás e polegar na frente. lado 1 = mão direita da tela. (x, y) = ponta do polegar."""
    s=lado
    if manga: F.capsula(x+s*24*k,y+58*k,x+s*42*k,y+120*k,17*k,20*k,manga,borda=1)
    F.capsula(x+s*16*k,y+34*k,x+s*27*k,y+80*k,13*k,12*k,pele,.60,.34,borda=1); F.capsula(x+s*13*k,y+22*k,x+s*16*k,y+34*k,14*k,14*k,pele,.62,.3); F.capsula(x+s*6*k,y+17*k,x,y,6.8*k,5.2*k,pele,.70,.34,borda=1); F.elipse(x-s*.5*k,y-.8*k,3.1*k,3.*k,0,unha or pele,.90,.12)
def dedos_atras(F,x,y,pele='fair',lado=1,k=1.):
    """Pontas dos dedos que aparecem do lado do cartão: desenhe antes dele."""
    for i in range(3): F.capsula(x+lado*6*k,y+i*8.5*k,x-lado*8*k,y+i*8.5*k+1,4.6*k,4.6*k,pele,.6,.34,borda=1)
# aparelho e móveis com flor ------------------------------------------------------------------------------------------------
@lru_cache(None)
def celular(cor='rosa',aceso=True,k=1.):
    """Celular em pé, de frente, tocando: tela com uma conversa piscando. Uns 22x38 px em k=1."""
    w,h=int(22*k),int(38*k); F=Folha(w,h); F.ret(0,0,w,h,('miolo',0),3*k); F.ret(.8,.8,w-.8,h-.8,('metal',1),2.6*k); F.ret(2,3.5*k,w-2,h-4*k,(cor,3) if aceso else ('noite',1)); 
    if aceso:
        F.ret(2,3.5*k,w-2,3.5*k+5*k,(cor,2)); F.ret(4,12*k,w-6*k,17*k,('papel',5),1); F.ret(7*k,19*k,w-4,24*k,('papel',4),1); F.ret(4,26*k,w-8*k,30*k,('papel',5),1)
    F.ret(w/2-2*k,1.6,w/2+2*k,2.6,('metal',3)); return F.i,F.m
def balde(S,x,z,y,tipo,cor,r=.125,h=.24,mat='zinco',larg=.40,alt=.38,n=13,raio=.060,folha='folha',sem=1,nome=None):
    """Balde de lata com flores."""
    S.cilindro(x,y,z,r*.78,h,mat,.02,r2=r,tex=lambda q:(q.pinta((q.face=='lado')&(np.abs(q.v-h*.80)<np.maximum(q.fv*.55,.006)),nivel=-1),q.pinta((q.face=='lado')&(q.v>h-np.maximum(q.fv,.012)),nivel=1)))
    e=moveis._escala(S,x,y,z); f=lambda k:ramalhete(e*k,tipo,cor,larg,alt,n,raio,folha,sem); i,m,a=f(1.); S.recorte(i,m,x,y+h-.01,z-.001,a,refaz=f)
def vaso_flor(S,x,z,y,tipo,cor,r=.05,h=.16,mat='cremosa',larg=.22,alt=.20,n=7,raio=.05,sem=1):
    torno(S,x,y,z,[(0,r*.7),(h*.3,r),(h*.7,r*.8),(h,r*.6)],mat); e=moveis._escala(S,x,y,z); f=lambda k:ramalhete(e*k,tipo,cor,larg,alt,n,raio,'folha',sem,.05); i,m,a=f(1.); S.recorte(i,m,x,y+h-.01,z-.001,a,refaz=f)
def _fita(e,L,cor,sem=0,larg=.06):
    F=Folha(int(.34*e)+4,int(L*e)+3); c=F.w/2; w=max(1.2,larg*e/2); v=F.Y/e; x=c+np.sin(v*9+sem*2)*.035*e*(v/L+.2); m=(np.abs(F.X-x)<w)&(F.Y<L*e); F.tom(m,cor,.62+.22*np.cos(v*9+sem*2)); 
    k=m&(F.Y>L*e-w*1.6)&(np.abs(F.X-x)<(F.Y-(L*e-w*1.6))*.7); F.m&=~k; return F.i,F.m,(c,0)
def fita(S,x,y,z,L,cor,sem=0,larg=.06):
    e=moveis._escala(S,x,y,z); f=lambda k:_fita(e*k,L,cor,sem,larg); i,m,a=f(1.); S.recorte(i,m,x,y,z,a,sombra=False,refaz=f)
def ramalhete_rosa(e): return ramalhete(e,'rosa','rosa')
def desenho_em(S,fz,x,y,z,sombra=False):
    """Recorte feito por fz(escala em px por metro) -> (img, m, ancora)."""
    e=moveis._escala(S,x,y,z); i,m,a=fz(e); S.recorte(i,m,x,y,z,a,sombra=sombra,refaz=lambda k:fz(e*k))
