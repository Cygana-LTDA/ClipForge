"""AtomX, «Duelo no galpão»: efeitos, molduras e desenhos de tela inteira deste vídeo (tudo na grade 180x320)."""
import numpy as np, hashlib, efeitos, fonte
from efeitos import C,XX,YY,W,H,cola,pontos,reta
from motor import acaso,acaso_v
from acervo.efeitos.de_perto import _tira as tira
from acervo.efeitos.extras import LONA, _faixa, casco, dentro
from acervo.objetos.maos import LAPIS
from acervo.objetos.papel_de_perto import _dseg, _poe
COD=hashlib.sha1(open(__file__,'rb').read()).hexdigest()[:8]      # entra nos planos para o cache notar mudança aqui
# molduras: faixa de cinema para os olhos ---------------------------------------------------------------------------------
Y0,Y1=92,190
def faixa_fecha(img,t): u=min(1,t/.30); u=1-(1-u)**3; return _faixa(img,int(round(Y0*u)),int(round(H-(H-Y1)*u)))
def faixa(img,t): return _faixa(img,Y0,Y1)
efeitos.MOLDURAS.update(faixa=faixa,faixa_fecha=faixa_fecha)

# geometria ---------------------------------------------------------------------------------------------------------------
def e_claraboia(img,t,d,pt,info,teto=6.6,c=(0.,5.),meia=(1.55,1.25),forca=.13,n=46,cod=None):
    """O facho de sol que desce da claraboia, com a poeira dentro. Mesma direção do sol da sala."""
    cam=info['cam']; pr=info['prof']; dx,dz=-.36*teto,.30*teto; cor=C('#FFE3A6'); zs=[]
    for a,b in ((-1,-.36),(-.30,.30),(.36,1)):
        P=[cam.ve((c[0]+meia[0]*s+(dx if y else 0),y,c[1]+meia[1]*k+(dz if y else 0))) for s in (a,b) for k in (-1,1) for y in (0,teto)]
        if min(p[2] for p in P)<.35: continue
        zs.append(min(p[2] for p in P)); m=dentro(casco([p[:2] for p in P])); m&=pr>np.mean([p[2] for p in P])+.45; img[m]=img[m]+(cor-img[m])*forca
    i=np.arange(n); u=(acaso_v(i,1)*2-1)*meia[0]; v=(acaso_v(i,2)*2-1)*meia[1]; y=(acaso_v(i,3)*4.2-t*(.05+.10*acaso_v(i,4)))%4.2; u=u+.10*np.sin(t*.9+i); f=y/teto
    for k in range(n):
        X,Y,z=cam.ve((c[0]+u[k]+dx*f[k],y[k],c[1]+v[k]+dz*f[k]))
        if z>.4 and 0<=X<W and 0<=Y<H and pr[int(Y),int(X)]>z and np.sin(t*2.2+k*1.9)>-.5: img[int(Y),int(X)]=C('#FFF1C4') if k%3 else C('#E2C08A')
    return img
def e_poeira_luz(img,t,d,pt,info,n=40,x=(-1.8,1.8),y=(.1,3.),z=(6.,17.),cor='#FFE3A6',cod=None):
    """Poeira do mundo na luz do portão."""
    cam=info['cam']; pr=info['prof']
    for k in range(n):
        q=(x[0]+(x[1]-x[0])*acaso('a',k)+.15*np.sin(t+k),y[0]+((y[1]-y[0])*acaso('b',k)+t*(.05+.1*acaso('d',k)))%(y[1]-y[0]),z[0]+(z[1]-z[0])*acaso('c',k)); X,Y,zz=cam.ve(q)
        if zz>.4 and 0<=X<W and 0<=Y<H and pr[int(Y),int(X)]>zz and np.sin(t*2.+k*1.7)>-.4: img[int(Y),int(X)]=C(cor)
    return img
def e_bolha(img,t,d,pt,info,x=(1.4,-1.6),z=(5.7,5.7),r=.17,pula=.10,ini=0.,fim=None,cod=None):
    """Bola de plástico-bolha rolando como arbusto de faroeste: gira, dá pulinhos e faz sombra."""
    fim=d if fim is None else fim; u=(t-ini)/max(fim-ini,.01)
    if not -.02<=u<=1.02: return img
    X=x[0]+(x[1]-x[0])*u; Z=z[0]+(z[1]-z[0])*u; L=np.hypot(x[1]-x[0],z[1]-z[0]); an=-np.sign(x[1]-x[0])*L*u/r; y=pula*abs(np.sin(u*L*2.2)); cam=info['cam']; cx,cy,zz=cam.ve((X,y+r,Z)); R=r*cam.f/zz; pr=info['prof']
    if zz<.4: return img
    _,fy,_=cam.ve((X,0,Z)); k=(((XX-cx-2)/(R*1.15))**2+((YY-fy)/(max(1.5,R*.28)))**2<1)&(pr>zz-.15); img[k]=img[k]*np.array([.62,.60,.70])
    dx,dy=(XX+.5-cx)/R,(YY+.5-cy)/R; a=np.arctan2(dy,dx); q=np.hypot(dx,dy); borda=1+.07*np.sin(a*5+an*5)+.05*np.sin(a*3-1+an*3); m=(q<borda)&(pr>zz-.2)
    c,s=np.cos(an),np.sin(an); p1,p2=dx*c-dy*s,dx*s+dy*c; luz=-dx*.55-dy*.75; n=np.clip(np.floor(3.1+luz*1.7),1,5).astype(int); tab=np.array(LONA); cor=tab[n]
    g=.30; i,j=np.floor(p1/g+.5*np.mod(np.floor(p2/g),2)),np.floor(p2/g); fu,fv=np.mod(p1/g+.5*np.mod(j,2),1)-.5,np.mod(p2/g,1)-.5; bo=np.hypot(fu,fv); cor=np.where((bo<.36)[...,None],tab[np.minimum(n+1,5)],cor); cor=np.where(((bo<.18)&(acaso_v(i,j,3)>.35))[...,None],LONA[5],cor)
    dob=np.abs(np.sin(p1*3.1+p2*1.7+.6*np.sin(p2*4)))<.13; cor=np.where((dob&(q<.92))[...,None],tab[np.maximum(n-1,1)],cor); cor=np.where((q>borda-1.3/R)[...,None],LONA[1],cor); img[m]=cor[m]; return img
def e_onda_ap(img,t,d,pt,info,p=(0,4.6,5.),raio=5.,dur=.75,cor='#A6F0A8',cod=None):
    """Anel de sinal que se abre no ar, no plano do ponto de Wi-Fi."""
    cam=info['cam']
    for at,co in ((0.,cor),(.16,'#5ED07E')):
        u=(t-at)/dur
        if not 0<=u<1: continue
        r=raio*(1-(1-u)**2); Q=[cam.ve((p[0]+r*np.cos(a),p[1],p[2]+r*np.sin(a))) for a in np.linspace(0,2*np.pi,49)]
        for i,(A,B) in enumerate(zip(Q,Q[1:])):
            if A[2]>.4 and B[2]>.4 and (u<.6 or i%2==0) and max(abs(A[0]),abs(B[0]),abs(A[1]),abs(B[1]))<900: reta(img,A[0],A[1],B[0],B[1],C(co))
    return img
def mao(info,nome,lado='dir'):
    """Pixel da mão de um ator na tela."""
    a=next(a for a in info['atores'] if a['nome']==nome); X,Y,z=info['cam'].ve(a['p']); q=a['maos'][lado]; return X-a['ancora'][0]+q[0],Y-a['ancora'][1]+q[1],z
def e_fita(img,t,d,pt,info,nome='atomx',c=(0.,5.),sobe=.32,lado=1,cod=None):
    """O X arrancado do chão: as quatro pontas saem do lugar e penduram na mão. t=0 é o puxão."""
    cam=info['cam']; hx,hy,_=mao(info,nome); u=min(1,t/sobe); u=1-(1-u)**2; b=.44; P=[cam.ve((c[0]+s*b,.01,c[1]+k*b))[:2] for s,k in ((-1,-1),(1,1),(1,-1),(-1,1))]; O=cam.ve((c[0],.01,c[1]))[:2]; esc=cam.f/cam.ve((c[0],.5,c[1]+.3))[2]
    bal=np.sin(t*8)*np.exp(-t*1.3)*.22+np.sin(t*2.6)*.05; L=.40*esc; lp=lambda A,B,v:(A[0]+(B[0]-A[0])*v,A[1]+(B[1]-A[1])*v); w=max(4,.105*esc); H0=(hx,hy); q=lambda an,l=L:np.array((np.sin(an)*l,np.cos(an)*l)); la=1 if lado>0 else -1
    HO=tuple(np.array(H0)+q(la*.70+bal)); H_=[H0,tuple(HO+q(la*.62+bal*1.4)),tuple(HO+q(-la*.80+bal*1.3)),tuple(HO+q(la*2.30+bal))]      # uma ponta na mão; as outras três abrem em X
    O2=lp(O,HO,max(0,u*1.15-.15)); Q=[lp(P[i],H_[i],min(1,u*(1.6 if i==0 else 1.)) if i==0 else max(0,u*1.3-.3)) for i in range(4)]
    for i in (3,2,1,0): tira(img,O2,Q[i],w)
    if u>.5:      # os dedos fecham por cima da ponta
        q=np.maximum(np.abs(XX+.5-hx)-3.6,0)+np.maximum(np.abs(YY+1.5-hy)-2.,0); img[q<3.2]=C('#33202B'); k=q<2.2; img[k]=C('#90583F'); img[k&(YY<hy-2)]=C('#B5805A'); img[k&(YY>hy)&((XX-int(hx))%4==0)]=C('#643B34')
    return img
efeitos.EFEITOS.update(claraboia=e_claraboia,poeira_luz=e_poeira_luz,bolha=e_bolha,onda_ap=e_onda_ap,fita=e_fita)

# a planta do galpão no papel ---------------------------------------------------------------------------------------------
PM=15.; LX,LZ=8.6,(-6.,18.6)      # pixels por metro; limites do galpão
def _folha():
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
    for txt,X,Z in (('PORTÃO',0,17.4),('SETOR A',-6.9,5.05),('SETOR B',5.0,5.05)): m=fonte.escreve(txt); X,Y=f(X,Z); cola(o_:=o,az,m,X-m.shape[1]//2,Y-m.shape[0]//2) if False else _poe(o,m,X-m.shape[1]//2,Y-m.shape[0]//2,az)
    return o,f
_F=[]
def folha():
    if not _F: _F.append(_folha())
    return _F[0]
def lapis(img,x,y):
    CO={'s':'#2A1418','b':'#E47A7E','v':'#8A1B23','V':'#C9493A','m':'#DFBD8C','p':'#A87A50','r':'#B02C2A'}
    L=LAPIS.strip('\n').split('\n'); h=len(L)
    for j,l in enumerate(L):
        for i,c in enumerate(l):
            if c!='.': X,Y=int(x)+i-6,int(y)+j-h+1; (0<=X<W and 0<=Y<H) and img.__setitem__((Y,X),C(CO[c]))
def mao_lapis(img,x,y):
    """Mão segurando o lápis, de cima; a ponta fica em (x, y)."""
    P=[C(h) for h in ('#33202B','#643B34','#90583F','#B5805A','#CC9C72')]; X=XX-x+3; Y=YY-y+3
    def el(cx,cy,rx,ry,an): c,s=np.cos(an),np.sin(an); u,v=(X-cx)*c+(Y-cy)*s,-(X-cx)*s+(Y-cy)*c; return (u/rx)**2+(v/ry)**2
    def forma(L,base):
        q=np.min([el(*e) for e in L],0); img[q<1.0]=P[0]; k=np.min([el(e[0],e[1],e[2]-1.3,e[3]-1.3,e[4]) for e in L],0)<1; img[k]=P[base]; return k
    a=(X>30)&(Y>-6+(X-30)*.55)&(Y<30+(X-30)*.86); img[a]=P[0]; b=(X>30)&(Y>-4.5+(X-30)*.55)&(Y<28.5+(X-30)*.86); img[b]=P[3]; img[b&(Y>16+(X-30)*.76)]=P[2]; img[b&(Y>24+(X-30)*.83)]=P[1]; img[b&(Y<2+(X-30)*.57)]=P[4]      # antebraço nu
    k=forma([(34,12,20,14,.55),(24,6,13,9,.5)],3); img[k&(Y>14+(X-30)*.45)]=P[2]; img[k&(Y<0+(X-26)*.55)]=P[4]
    lapis(img,x,y)
    for e in ((16,1,9,4.4,-.55),(20,9,10,4.4,-.15),(24,16,9.5,4.4,.15)): k=forma([e],3); img[k&(el(e[0]-1,e[1]-1.8,e[2]-3,1.6,e[4])<1)]=P[4]; img[k&(el(e[0]+1,e[1]+2.4,e[2]-2,1.6,e[4])<1)]=P[2]
def planta(t,dur,rota,pontos_,v0=.0,v1=1.,fim=(90,150)):
    """Tela inteira: a mão desenha a rota em vermelho na planta e a janela acompanha a ponta do lápis."""
    F,f=folha(); u=min(1,max(0,t/dur)); u=u*u*(3-2*u); P=np.array([f(*p) for p in rota],float); L=np.hypot(*np.diff(P,axis=0).T); S=np.concatenate([[0],L.cumsum()]); d=(v0+(v1-v0)*u)*S[-1]
    i=min(np.searchsorted(S,d,'right')-1,len(L)-1); k=(d-S[i])/L[i]; ponta=P[i]+(P[i+1]-P[i])*k
    ox=int(round(np.clip(ponta[0]-fim[0],0,F.shape[1]-W))); oy=int(round(np.clip(ponta[1]-fim[1],-60,F.shape[0]-H+20))); img=np.zeros((H,W,3),np.float32)+C('#4C3633'); a,b=max(0,-oy),min(H,F.shape[0]-oy); img[a:b]=F[oy+a:oy+b,ox:ox+W]
    if a>0: Y=YY+oy; m=YY<a; img[m&(np.mod(Y,17)==0)]=C('#32242A'); img[a-2:a]=C('#32242A')
    T=[tuple(q-[ox,oy]) for q in P[:i+1]]+[tuple(ponta-[ox,oy])]
    for A,B in zip(T,T[1:]):
        e=np.array(B)-A; l=max(np.hypot(*e),1e-6); w=np.clip(((XX+.5-A[0])*e[0]+(YY+.5-A[1])*e[1])/l**2,0,1); q=np.hypot(XX+.5-A[0]-w*e[0],YY+.5-A[1]-w*e[1]); img[q<2.1]=C('#B02C2A'); img[(q<2.1)&(acaso_v(XX+ox,YY+oy,3)>.80)]=C('#C9493A')
    for p in pontos_:
        x,y=np.array(f(*p),float); j=np.argmin([_dseg((x,y),P[a],P[a+1])[0] for a in range(len(L))]); dd=S[j]+_dseg((x,y),P[j],P[j+1])[1]
        if d>=dd: q=np.hypot(XX+ox-x,YY+oy-y); r=5+3*max(0,1-(d-dd)/14); img[q<r+1.2]=C('#8A1B23'); img[q<r]=C('#E8DFC8'); img[q<r-2.2]=C('#B02C2A')
    x,y=ponta-[ox,oy]; mao_lapis(img,int(x),int(y)); return img,np.ones((H,W),bool)
