"""Efeitos dos vídeos aprovados, usados pelo nome depois de importar: from acervo.efeitos import de_perto.
    Efeito('tomada', quem='mae')                     o cabo solto do que ela carrega, com a tomada quicando na água
    Efeito('pinca', em=(90,150), leva='dino')         a mão com a pinça (em = a ponta; leva = None, 'bolacha' ou 'dino')
    Efeito('dino', em=(0,.9,3.3))                     o dinossauro de pé num ponto, com sombra
    Efeito('fita_arrancada', quem='atomx', c=(0,5))  o X de fita sai do chão e fica pendurado na mão
    Efeito('petalas'), Efeito('confete_canhoes')      a tela toda"""
import numpy as np
from math import sin,cos,pi
from efeitos import EFEITOS,XX,YY,C,W,H,cola,pontos,reta
from gente_tela import RAMPA
from acervo.efeitos.extras import mao_de
from acervo.objetos.consultorio_de_perto import dino,bolacha,tomada
from acervo.objetos.flores import Folha,ac
from acervo.objetos.maos import mao_pinca
FICHAS=[
 {'id':'tomada','nome':'tomada que quica','resumo':'cabo pendurado do que a pessoa carrega, com a tomada quicando na água','canal':'livre'},
 {'id':'pinca','nome':'pinça','resumo':'mão com pinça, vazia ou levando a bolacha ou o dinossauro','canal':'livre'},
 {'id':'dino','nome':'dinossauro em pé','resumo':'dinossauro de brinquedo em pé num ponto da cena, com sombra','canal':'livre'},
 {'id':'fita_arrancada','nome':'fita arrancada','resumo':'o X de fita do chão se solta e fica pendurado na mão de quem puxa','canal':'livre'},
 {'id':'petalas','nome':'pétalas','resumo':'pétalas que caem girando na frente da cena','canal':'livre'},
 {'id':'confete_canhoes','nome':'canhões de confete','resumo':'dois canhões de confete dos cantos de baixo e uma chuva do alto','canal':'livre'},
]
EXEMPLOS={
 'tomada':{'kw':{'quem':'florista'}},
 'pinca':{'kw':{'leva':'dino'}},
 'fita_arrancada':{'kw':{'quem':'florista','c':[0.6,3.0]}},
}
def cola_a(img,des,x,y,z=None,info=None):
    """Cola um desenho pela âncora."""
    i,m,(ax,ay)=des; return cola(img,i,m,int(round(x-ax)),int(round(y-ay)),z,info)
def _ator(info,nome): return next((a for a in info['atores'] if a['nome']==nome),None)
def _tela_mao(info,a,l): X,Y,z=info['cam'].ve(a['p']); m=a['maos'][l]; return X-a['ancora'][0]+m[0],Y-a['ancora'][1]+m[1],z
def e_tomada(img,t,d,pt,info,quem='mae',vx=2.4,T=.36,fase=0.,frente=.30,tam=1.,**_):
    """O cabo de força pendurado da trouxa, com a tomada quicando no chão: respingo e anel de água a cada batida.
    quem = o ator; vx = velocidade dele em m/s; T = segundos por batida; frente = metros à frente do pé; tam = tamanho da tomada."""
    a=_ator(info,quem)
    if a is None or not a.get('maos'): return img
    (x1,y1,z),(x2,y2,_)=_tela_mao(info,a,'esq'),_tela_mao(info,a,'dir'); e=info['cam'].f/z; X,Y,_=info['cam'].ve(a['p']); s=1 if vx>=0 else -1
    x0,y0=(x1+x2)/2+s*.04*e,(y1+y2)/2+.02*e; u=((t+fase)/T)%1; k=int((t+fase)/T); h=.30*4*u*(1-u); px=X+s*(frente+.09*sin(2*pi*(u*.5+k*.5)))*e; py=Y+.02*e-h*e
    # batidas: a água fica no lugar em que a tomada tocou, então anda para trás na tela
    for j in range(3):
        tb=(u+j)*T; r=tb/.42
        if t-tb<-fase-T or r>=1: continue
        bx=X+s*frente*e-vx*tb*e; by=Y+.05*e; R=(.05+.30*r)*e; an=np.linspace(0,2*pi,60); an=an[(np.arange(60)//(3 if r<.5 else 5))%3>0] if r>.3 else an; pontos(img,bx+np.cos(an)*R,by+np.sin(an)*R*.30,C('#DCE8E0'),z=z,info=info)
        if r<.62:
            for i in range(9): w=(i-4)/4; q=r/.62; gx=bx+w*.26*e*q; gy=by-(.42-.22*abs(w))*e*(4*q*(1-q))*(.8+.3*((i*7)%3)); pontos(img,gx,gy,C('#F4FAF6') if i%2 else C('#B4C6C2'),tam=2 if q<.55 and e>70 else 1)
    # cabo: curva com barriga, 2 px, contorno claro de um lado para destacar no chão e na calça
    n=26; q=np.linspace(0,1,n); mx=(x0+px)/2+s*(.10+.06*sin(2*pi*u))*e; my=max(y0,py)*.45+min(y0,py)*.55; cx=(1-q)**2*x0+2*q*(1-q)*mx+q*q*px; cy=(1-q)**2*y0+2*q*(1-q)*my+q*q*py
    L=max(2,int(round(.022*e)))
    for i in range(n-1): reta(img,cx[i]+L-1,cy[i],cx[i+1]+L-1,cy[i+1],C('#5E6670'))
    for i in range(n-1): reta(img,cx[i],cy[i],cx[i+1],cy[i+1],C('#111219'),tam=L-1 or 1)
    cola_a(img,tomada(round(e/63*tam*8)/8,int(round((sin(2*pi*u)*24)/12))*12),px,py); return img
def e_pinca(img,t,d,pt,info,fecha=1.,leva=None,E=1.6,treme=0.,**_):
    """Mão com a pinça; `em` = ponta. leva = 'bolacha' ou 'dino' pendurado nela."""
    x,y=pt[0],pt[1]+(1 if treme and int(t*12)%2 else 0)
    if leva=='dino': cola_a(img,dino(E*.9),x-2*E,y+26*E)
    if leva=='bolacha': cola_a(img,bolacha(E*.9),x-5*E,y+14*E)
    return cola_a(img,mao_pinca(E,round(fecha*2)/2,comp=max(78,int(np.ceil((W-x)/E/8))*8+16) if x+78*E<W else 78),x,y)      # o braço sempre sai pela borda
def e_dino(img,t,d,pt,info,E=1.6,**_):
    """O dinossauro de pé num ponto do mundo, com sombra no metal."""
    H,W=img.shape[:2]; yy,xx=np.mgrid[0:H,0:W]; s=((xx-pt[0]+3*E)/(14*E))**2+((yy-pt[1]+1)/(3.2*E))**2<1; img[s]*=.62; return cola_a(img,dino(E),pt[0],pt[1])
def _tira(img,a,b,larg,z=None,info=None):
    """Um pedaço de fita: faixa clara com borda."""
    a,b=np.array(a,float),np.array(b,float); e=b-a; L=max(np.hypot(*e),1e-6); u=np.clip(((XX+.5-a[0])*e[0]+(YY+.5-a[1])*e[1])/L**2,0,1); q=np.hypot(XX+.5-a[0]-u*e[0],YY+.5-a[1]-u*e[1]); m=q<larg/2+.8
    img[m]=C('#77737A'); k=q<larg/2-.2; img[k]=C('#EAE3CC'); lado=((XX+.5-a[0])*e[1]-(YY+.5-a[1])*e[0])/L; img[k&(lado*np.sign(e[1] or 1)<-larg*.18)]=C('#FFFBE9'); return img
def e_fita_arrancada(img,t,d,pt,info,quem='atomx',c=(0.,5.),sobe=.32,lado=1,pele=('#33202B','#643B34','#90583F','#B5805A'),**_):
    """O X arrancado do chão: as quatro pontas saem do lugar e penduram na mão. t=0 é o puxão.
    quem = o ator; c = (x, z) do X no chão; sobe = segundos até a mão; lado = 1 ou -1, para onde ele abre; pele = quatro tons dos dedos que fecham por cima."""
    cam=info['cam']; p=mao_de(quem,info)
    if p is None: return img
    hx,hy=p; u=min(1,t/sobe); u=1-(1-u)**2; b=.44; P=[cam.ve((c[0]+s*b,.01,c[1]+k*b))[:2] for s,k in ((-1,-1),(1,1),(1,-1),(-1,1))]; O=cam.ve((c[0],.01,c[1]))[:2]; esc=cam.f/cam.ve((c[0],.5,c[1]+.3))[2]
    bal=np.sin(t*8)*np.exp(-t*1.3)*.22+np.sin(t*2.6)*.05; L=.40*esc; lp=lambda A,B,v:(A[0]+(B[0]-A[0])*v,A[1]+(B[1]-A[1])*v); w=max(4,.105*esc); H0=(hx,hy); q=lambda an,l=L:np.array((np.sin(an)*l,np.cos(an)*l)); la=1 if lado>0 else -1
    HO=tuple(np.array(H0)+q(la*.70+bal)); H_=[H0,tuple(HO+q(la*.62+bal*1.4)),tuple(HO+q(-la*.80+bal*1.3)),tuple(HO+q(la*2.30+bal))]      # uma ponta na mão; as outras três abrem em X
    O2=lp(O,HO,max(0,u*1.15-.15)); Q=[lp(P[i],H_[i],min(1,u*(1.6 if i==0 else 1.)) if i==0 else max(0,u*1.3-.3)) for i in range(4)]
    for i in (3,2,1,0): _tira(img,O2,Q[i],w)
    if u>.5:      # os dedos fecham por cima da ponta
        q=np.maximum(np.abs(XX+.5-hx)-3.6,0)+np.maximum(np.abs(YY+1.5-hy)-2.,0); img[q<3.2]=C(pele[0]); k=q<2.2; img[k]=C(pele[2]); img[k&(YY<hy-2)]=C(pele[3]); img[k&(YY>hy)&((XX-int(hx))%4==0)]=C(pele[1])
    return img
def _poe(img,F): i,m=F.par(); img[m]=i[m]; return img
def e_petalas(img,t,d,pt,info,n=None,s=1,cores=('rosa','creme','rosa'),**_):
    """Pétalas que caem girando na frente da cena. n = quantas (16 na tela em pé, o mesmo tanto por área na deitada); s = outra arrumação."""
    F=Folha(W,H); n=n or round(16*W*H/57600)
    for i in range(n):
        y=(ac(s,i)*(H+20)+t*(34+26*ac(s,i,'v')))%(H+20)-10; x=ac(s,i,'x')*W+9*np.sin(t*2.2+i); F.elipse(x,y,3.2,1.2+1.5*abs(np.sin(t*3+i)),40*np.sin(t*1.7+i),cores[i%len(cores)],.72)
    return _poe(img,F)
def e_confete_canhoes(img,t,d,pt,info,n=None,cores=('rosa','papel','rosa','amarelo'),**_):
    """Dois canhões, dos cantos de baixo, e uma chuva do alto: em meio segundo o quadro inteiro tem papel caindo."""
    n=n or round(130*W*H/57600); F=Folha(W,H); S=np.random.default_rng(7).random((n,3)); kx,ky=W/180,H/320
    for i in range(n):
        a,b,c=S[i]
        if i<n*.55: s_=1 if i%2 else -1; w=max(0,t-.18*c); x=W/2+s_*(W/2+6-w*(30+175*a)*kx/(1+1.1*w)); y=H+5-(300+330*b)*ky*w/(1+.9*w)+105*w*w
        else: x=a*W+7*np.sin(t*5+i); y=-8-270*c+t*(200+120*b)
        if -4<x<W+4 and -4<y<H+4: q=abs(np.sin(t*9+i)); F.elipse(x,y,2.4,.8+1.3*q,i*37+t*260,cores[i%len(cores)],.55+.3*q,.0)
    return _poe(img,F)
EFEITOS.update(tomada=e_tomada,pinca=e_pinca,dino=e_dino,fita_arrancada=e_fita_arrancada,petalas=e_petalas,confete_canhoes=e_confete_canhoes)
