"""Volume em pixel art: formas 3D (distância com sinal) vistas de qualquer lado e pintadas em rampas de cor, sem suavizar borda.
Eixos: x para a direita, y para cima, z para quem olha. Unidade: 1 px na escala 1 = 1/63 m, a mesma das pessoas do estúdio.
Cada peça é uma função f(P, cheio): sem `cheio` devolve só a distância; com ele, (distância, material, linha, tom fixo ou nan).
Serve a quem não usa o esqueleto das pessoas (acervo/personagens/cygana.py): objeto, pé ou acessório que precisa girar para qualquer lado."""
import numpy as np
from math import sin,cos,radians
F=np.float32
def hexs(*h): return np.array([[int(x[i:i+2],16) for i in (1,3,5)] for x in h],F)/255
LUZ=np.array([-.52,.68,.52],F); LUZ/=np.linalg.norm(LUZ); MEIO=LUZ+np.array([0,0,1],F); MEIO/=np.linalg.norm(MEIO)
# material: 6 tons da sombra à luz, e brilho (cosseno a partir do qual o reflexo aparece; 2 = fosco)
MATS=[]; NOME={}
def material(nome,cores,brilho=2.,contraste=1.,claro=0.):
    NOME[nome]=len(MATS); MATS.append(dict(r=hexs(*cores.split()),brilho=brilho,c=contraste,s=claro)); return NOME[nome]
def rx(a): a=radians(a); return np.array([[1,0,0],[0,cos(a),-sin(a)],[0,sin(a),cos(a)]],F)
def ry(a): a=radians(a); return np.array([[cos(a),0,sin(a)],[0,1,0],[-sin(a),0,cos(a)]],F)
def rz(a): a=radians(a); return np.array([[cos(a),-sin(a),0],[sin(a),cos(a),0],[0,0,1]],F)
# distâncias ----------------------------------------------------------------------------------------------------------
def esfera(P,c,r): return np.linalg.norm(P-np.asarray(c,F),axis=1)-r
def elipse(P,c,r):
    r=np.asarray(r,F); q=(P-np.asarray(c,F)); k0=np.linalg.norm(q/r,axis=1); k1=np.linalg.norm(q/(r*r),axis=1); return k0*(k0-1)/np.maximum(k1,1e-5)
def caixa(P,c,h,r=0.,R=None):
    q=P-np.asarray(c,F); q=q@R if R is not None else q; q=np.abs(q)-(np.asarray(h,F)-r); return np.linalg.norm(np.maximum(q,0),axis=1)+np.minimum(q.max(1),0)-r
def cone(P,a,b,ra,rb):
    a=np.asarray(a,F); ba=np.asarray(b,F)-a; pa=P-a; h=np.clip(pa@ba/max(float(ba@ba),1e-6),0,1); return np.linalg.norm(pa-h[:,None]*ba,axis=1)-(ra+(rb-ra)*h)
def fio(P,pts,rs):
    d=np.full(len(P),1e3,F)
    for i in range(len(pts)-1): d=np.minimum(d,cone(P,pts[i],pts[i+1],rs[i],rs[i+1]))
    return d
def une(a,b,k):
    h=np.maximum(k-np.abs(a-b),0)/k; return np.minimum(a,b)-h*h*k*.25
def corta(a,b,k): return -une(-a,-b,k)
class Junta:
    """Soma de formas com material e número de linha: onde dois números se encontram, sai um risco escuro."""
    def __init__(s,n): s.d=np.full(n,1e3,F); s.m=np.zeros(n,np.int16); s.l=np.zeros(n,np.int16); s.t=np.full(n,np.nan,F)
    def poe(s,d,mat,linha=0,tom=None,k=0.):
        q=d<s.d; mat=NOME[mat] if isinstance(mat,str) else mat
        s.m[q]=mat if np.ndim(mat)==0 else mat[q]; s.l[q]=linha if np.ndim(linha)==0 else linha[q]; s.t[q]=np.nan if tom is None else (tom if np.ndim(tom)==0 else tom[q])
        s.d=une(s.d,d,k) if k else np.minimum(s.d,d); return s
    def sai(s,cheio): return (s.d,s.m,s.l,s.t) if cheio else s.d
# tela ------------------------------------------------------------------------------------------------------------------
class Tela:
    """Quadro w×h; a origem do mundo cai em (ox, oy). e = pixels por unidade."""
    def __init__(s,w,h,ox,oy,e=1.): s.w,s.h,s.ox,s.oy,s.e=w,h,ox,oy,e; s.z=np.full((h,w),-1e4,F); s.mat=np.full((h,w),-1,np.int16); s.lin=np.zeros((h,w),np.int32); s.tom=np.zeros((h,w),F); s.n=0
    def peca(s,f,c,raio,R=None,grupo=None,passo=.9,ganho=0.):
        """Desenha f, dada no espaço dela, com centro c e giro R (espaço da peça -> mundo). raio = o que ela alcança em volta de c."""
        s.n+=1; g=(grupo or s.n)*100; R=np.eye(3,dtype=F) if R is None else np.asarray(R,F); c=np.asarray(c,F); e=s.e
        x0,x1=int(np.floor(s.ox+(c[0]-raio)*e)),int(np.ceil(s.ox+(c[0]+raio)*e)); y0,y1=int(np.floor(s.oy-(c[1]+raio)*e)),int(np.ceil(s.oy-(c[1]-raio)*e)); x0,y0=max(x0,0),max(y0,0); x1,y1=min(x1,s.w),min(y1,s.h)
        if x0>=x1 or y0>=y1: return
        J,I=np.mgrid[y0:y1,x0:x1]; J=J.ravel(); I=I.ravel(); P=np.stack([(I+.5-s.ox)/e-c[0],(s.oy-J-.5)/e-c[1],np.full(I.size,raio,F)],1).astype(F); P=P@R; D=(np.array([0,0,-1],F)@R).astype(F)
        v=np.arange(I.size); t=np.zeros(I.size,F); ok=np.zeros(I.size,bool)
        for _ in range(70):
            d=f(P[v]+t[v,None]*D); t[v]+=d*passo; bate=d<.03; ok[v[bate]]=True; v=v[~bate&(t[v]<2*raio)]
            if not v.size: break
        k=np.nonzero(ok)[0]
        if not k.size: return
        Q=P[k]+t[k,None]*D; d,m,l,tf=f(Q,True); h=.35/max(e,1)**.5; N=np.zeros_like(Q)
        for u in ((1,-1,-1),(-1,-1,1),(-1,1,-1),(1,1,1)): u=np.array(u,F); N+=u*f(Q+u*h)[:,None]
        N/=np.maximum(np.linalg.norm(N,axis=1),1e-6)[:,None]; ao=np.clip(.45+.55*f(Q+N*2.4)/2.4,0,1)*np.clip(.6+.4*f(Q+N*5.)/5.,0,1); M=N@R.T
        ndl=M@LUZ; T=.12+.70*np.clip(ndl,-.12,1)+.20*(M[:,1]*.5+.5); T*=.45+.55*ao; C=np.array([a['c'] for a in MATS],F); S=np.array([a['s'] for a in MATS],F); B=np.array([a['brilho'] for a in MATS],F)
        T=.45+(T-.45)*C[m]+S[m]+ganho; T=np.where((M@MEIO)>B[m],1.3,T); fixo=~np.isnan(tf); T=np.where(fixo,tf+2,T)
        z=c[2]+raio-t[k]; j,i=J[k],I[k]; p=z>s.z[j,i]; j,i=j[p],i[p]; s.z[j,i]=z[p]; s.mat[j,i]=m[p]; s.lin[j,i]=g+l[p]; s.tom[j,i]=T[p]
    def pinta(s,risco=True,borda=1,luz=(1,1,1),contra=None):
        """Cor final: tons inteiros, limpeza de pixel solto, risco entre peças e borda. Devolve (img, máscara)."""
        m=s.mat>=0; fixo=s.tom>=1.5; n=np.where(fixo,np.round((s.tom-2)),np.digitize(s.tom,[.17,.33,.51,.71,1.05])).astype(int); L=np.where(m,s.lin,-1)
        def viz(a,dx,dy,v):
            r=np.full_like(a,v); h,w=a.shape; r[max(dy,0):h+min(dy,0),max(dx,0):w+min(dx,0)]=a[max(-dy,0):h+min(-dy,0),max(-dx,0):w+min(-dx,0)]; return r
        V=((1,0),(-1,0),(0,1),(0,-1)); K=n*50+s.mat
        for _ in range(2):      # pixel sozinho no meio de outro tom toma o tom da maioria
            q=[viz(K,*d,-9) for d in V]; so=m&~fixo; 
            for a in q: so&=(a!=K)
            for a in range(4):
                for b in range(a+1,4):
                    t=so&(q[a]==q[b])&(q[a]>=0)&(q[a]%50==s.mat); K[t]=q[a][t]; so&=~t
        n=np.where(m,K//50,0); esc=np.zeros(m.shape,int)
        if risco:
            for d in V:
                a,b,zz=viz(L,*d,-1),viz(m,*d,False),viz(s.z,*d,-1e4); outro=m&b&(a!=L)
                frente=outro&(zz>s.z+.9/max(s.e,1)); esc=np.maximum(esc,np.where(frente,2,0)); lado=outro&(np.abs(zz-s.z)<=.9/max(s.e,1))&((d==(1,0))|(d==(0,1))); esc=np.maximum(esc,np.where(lado&(a//100==L//100)&(L%100>0),1,0))
                q=m&b&(a==L)&(zz>s.z+3.2/max(s.e,1)); esc=np.maximum(esc,np.where(q,1,0))
        if borda:
            f=m&(~viz(m,-1,0,False)|~viz(m,0,-1,False)); esc=np.maximum(esc,np.where(f&~fixo,1,0))
        n=np.clip(n-esc,0,5); r=np.stack([a['r'] for a in MATS]); img=np.zeros(m.shape+(3,),F); img[m]=r[s.mat[m],n[m]]*np.asarray(luz,F)
        if contra is not None:   # fio de luz de trás, na borda de cima e da direita
            f=m&(~viz(m,-1,0,False)|~viz(m,0,1,False)); img[f]=img[f]*.35+hexs(contra)[0]*.65
        return img,m
