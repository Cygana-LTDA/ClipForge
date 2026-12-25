"""Papel visto de perto: a folha que escapa e vem até a lente, a planta de um galpão com a rota desenhada a lápis e o bilhete de agradecimento.
    from acervo.objetos import papel_de_perto as pp
    v.plano(..., sobre=Sobre(pp.folha_na_lente,(formato.CX,formato.CY)))        1,6 s, e a folha cobre a tela: o corte é ali
    v.plano(None, dur=1.6, sobre=Sobre(lambda t:pp.planta(t,1.6),(formato.CX,formato.CY)))"""
import numpy as np, fonte, formato
from efeitos import C,XX,YY
from formato import W,H
from motor import acaso_v
from acervo.objetos.maos import Folha,mao_lapis
from acervo.objetos.cartaz import _letras,patinha,FW,FH,PAPEL,TIJOLO,PEL
FICHAS=[
 {'id':'desenho_folha_na_lente','nome':'folha que vem à lente','resumo':'folha de papel que voa girando até cobrir a tela inteira','canal':'livre','codigo':'folha_na_lente','exemplo':{'chama':[1.15]}},
 {'id':'desenho_planta_galpao','nome':'planta do galpão','resumo':'planta no papel, com a rota do cabo desenhada a lápis por uma mão','canal':'livre','codigo':'planta','exemplo':{'chama':[1.1,1.6]}},
 {'id':'desenho_bilhete_pata','nome':'bilhete com pata','resumo':'folha com uma palavra grande e uma marca de pata; a palavra é parâmetro','canal':'livre','codigo':'bilhete_pata','exemplo':{'chama':[2.0]}},
]
def folha_na_lente(t):
    """A folha escapa, gira no ar, chega à lente e vira o corte (t = segundos do plano). Traço sempre de 1 pixel."""
    f=Folha(W,H); T=(.12,.45,.85,1.15,1.38,1.60); g=lambda *v:float(np.interp(t,T,v)); x,y,w=formato.escolhe(((84,112,128,104,92,90),(236,150,92,96,140,160),(12,19,27,46,96,300)),((226,280,316,276,246,240),(214,140,84,86,120,135),(14,22,32,56,130,560))); x,y,w=g(*x),g(*y),g(*w); h=w*1.36; a=np.cos((t-.12)*7.2*min(1,1.6-t*.45)) if t<1.3 else -1.; a=np.sign(a)*max(abs(a),.16); b=g(.1,-.5,.35,-.35,.18,0)+.12*np.sin(t*8)
    e1=np.array([np.cos(b)*a,np.sin(b)*.8*a])*w/2; e2=np.array([-np.sin(b)*.7,np.cos(b)])*h/2; p=lambda u,q:tuple(np.array([x,y])+e1*u+e2*q)
    f.poli([p(-1,-1),p(1,-1),p(1,1),p(-1,1)],'#EFE7CB' if a<0 else '#C2B89E')
    if abs(a)>.3:
        k_=np.sign(a)
        for k,l in enumerate((.70,.45,.62,.35,.66,.52)): v=-.72+k*.27; d=max(.6/(h/2),.035); f.poli([p(k_*u,q) for u,q in ((-.72,v-d),(-.72+1.44*l/.70,v-d),(-.72+1.44*l/.70,v+d),(-.72,v+d))],'#9A9189' if a<0 else '#8E8478')
    return f.contorno('#45404A').fim()
# a planta ---------------------------------------------------------------------------------------------------------------
PM=15.; LX,LZ=8.6,(-6.,18.6)      # pixels por metro; limites do galpão de acervo/lugares/galpao.py
ROTA=((-1.5,17.9),(-1.5,12.6),(1.3,9.8),(1.3,4.6),(-1.5,1.8),(-1.5,-4.6)); PONTOS=((-1.5,14.6),(1.3,8.6),(1.3,5.0),(-1.5,-1.0))      # o cabo e os quatro pontos de rede do galpão, em metros (x, z)
def _folha():
    """A planta inteira, e a função que leva metros a pixels dela."""
    w,h=int(2*LX*PM)+60,int((LZ[1]-LZ[0])*PM)+70; o=np.zeros((h,w,3),np.float32)+C('#E8DFC8'); yy,xx=np.mgrid[0:h,0:w]; f=lambda x,z:(int(round(30+(x+LX)*PM)),int(round(35+(LZ[1]-z)*PM)))
    o[(xx%15==0)|((yy-5)%15==0)]=C('#D6CFBC'); o[(xx%75==0)|((yy-5)%75==0)]=C('#C2BFB2'); az=C('#2A3A56'); cl=C('#6E7F96'); sm=C('#C9C6BA')
    def ret(x0,z0,x1,z1,cor,e=1,ch=None):
        a,b=f(x0,z1),f(x1,z0)
        if ch is not None: o[a[1]:b[1],a[0]:b[0]]=ch
        for k in range(e): o[a[1]+k,a[0]:b[0]]=cor; o[b[1]-1-k,a[0]:b[0]]=cor; o[a[1]:b[1],a[0]+k]=cor; o[a[1]:b[1],b[0]-1-k]=cor
    ret(-LX,LZ[0],LX,LZ[1],az,3)
    for s in (-1,1):
        for x in (2.7,5.6):
            for z0,z1,n in ((7.1,17.5,4),(-4.8,3.,3)):
                p=(z1-z0)/n
                for i in range(n):
                    ret(s*x-.5,z0+i*p,s*x+.5,z0+i*p+p,az,1,sm); a,b=f(s*x-.5,z0+i*p+p),f(s*x+.5,z0+i*p); m=(yy>a[1])&(yy<b[1]-1)&(xx>a[0])&(xx<b[0]-1)&((xx+yy)%6==0); o[m]=cl
    a,b=f(-1.8,LZ[1]),f(1.8,LZ[1]); o[a[1]:a[1]+3,a[0]:b[0]]=C('#E8DFC8'); o[a[1]-1:a[1],a[0]:b[0]]=az
    x,y=f(0,5.); 
    for k in range(-5,6):
        for e in (0,1): o[y+k,x+k+e]=az; o[y+k,x-k+e]=az
    for txt,X,Z in (('PORTÃO',0,17.4),('SETOR A',-6.9,5.05),('SETOR B',5.0,5.05)): m=fonte.escreve(txt); X,Y=f(X,Z); _poe(o,m,X-m.shape[1]//2,Y-m.shape[0]//2,az)
    return o,f
def _poe(o,m,x,y,cor): h,w=m.shape; o[y:y+h,x:x+w][m]=cor
_F=[]
def _dseg(p,a,b): e=np.array(b)-a; l=np.hypot(*e); u=np.clip(((p[0]-a[0])*e[0]+(p[1]-a[1])*e[1])/l**2,0,1); return np.hypot(p[0]-a[0]-u*e[0],p[1]-a[1]-u*e[1]),u*l
def planta(t,dur,rota=ROTA,pontos_=PONTOS,v0=.0,v1=1.,fim=None):
    """Tela inteira: a mão desenha a rota em vermelho na planta e a janela acompanha a ponta do lápis.
    rota e pontos_ em metros da planta; de v0 a v1 = que parte da rota se desenha em `dur` segundos; fim = onde a ponta fica na tela. Devolve (img, m)."""
    fim=fim or formato.escolhe((90,150),(240,120))
    _F or _F.append(_folha()); F,f=_F[0]; u=min(1,max(0,t/dur)); u=u*u*(3-2*u); P=np.array([f(*p) for p in rota],float); L=np.hypot(*np.diff(P,axis=0).T); S=np.concatenate([[0],L.cumsum()]); d=(v0+(v1-v0)*u)*S[-1]
    i=min(np.searchsorted(S,d,'right')-1,len(L)-1); k=(d-S[i])/L[i]; ponta=P[i]+(P[i+1]-P[i])*k
    sobra=F.shape[1]-W; ox=int(round(np.clip(ponta[0]-fim[0],0,sobra))) if sobra>=0 else sobra//2; oy=int(round(np.clip(ponta[1]-fim[1],-60,F.shape[0]-H+20))); img=np.zeros((H,W,3),np.float32)+C('#4C3633'); a,b=max(0,-oy),min(H,F.shape[0]-oy); x0,x1=max(0,-ox),min(W,F.shape[1]-ox); img[a:b,x0:x1]=F[oy+a:oy+b,ox+x0:ox+x1]
    if a>0: Y=YY+oy; m=YY<a; img[m&(np.mod(Y,17)==0)]=C('#32242A'); img[a-2:a]=C('#32242A')
    if x0>0: m=(XX<x0)|(XX>=x1); img[m&(np.mod(YY+oy,17)==0)]=C('#32242A'); img[a:b,x0-2:x0]=img[a:b,x1:x1+2]=C('#32242A')      # na tela deitada a mesa aparece dos dois lados do papel
    T=[tuple(q-[ox,oy]) for q in P[:i+1]]+[tuple(ponta-[ox,oy])]
    for A,B in zip(T,T[1:]):
        e=np.array(B)-A; l=max(np.hypot(*e),1e-6); w=np.clip(((XX+.5-A[0])*e[0]+(YY+.5-A[1])*e[1])/l**2,0,1); q=np.hypot(XX+.5-A[0]-w*e[0],YY+.5-A[1]-w*e[1]); img[q<2.1]=C('#B02C2A'); img[(q<2.1)&(acaso_v(XX+ox,YY+oy,3)>.80)]=C('#C9493A')
    for p in pontos_:
        x,y=np.array(f(*p),float); j=np.argmin([_dseg((x,y),P[a],P[a+1])[0] for a in range(len(L))]); dd=S[j]+_dseg((x,y),P[j],P[j+1])[1]
        if d>=dd: q=np.hypot(XX+ox-x,YY+oy-y); r=5+3*max(0,1-(d-dd)/14); img[q<r+1.2]=C('#8A1B23'); img[q<r]=C('#E8DFC8'); img[q<r-2.2]=C('#B02C2A')
    x,y=ponta-[ox,oy]; i,m=mao_lapis(int(x),int(y)); img[m]=i[m]; return img,np.ones((H,W),bool)
def bilhete_pata(k=1.,texto='OBRIGADA!'):
    """Folha de 42 x 44 unidades, com k pixels por unidade: a pata em cima e a palavra embaixo. Numa sala: utensilios.folha(S, bilhete_pata(2), x, z)."""
    w,h=int(round(FW*k)),int(round(FH*k)); I=np.zeros((h,w,3),np.float32)+PAPEL; _letras(I,texto,w/2,h*.76,h*.13,TIJOLO,None,larg=w*.86); patinha(I,w*.5,h*.36,w*.145,PEL[1]); return I
