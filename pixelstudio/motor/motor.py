"""Motor das salas em pixel art (estilo 2). Só numpy + FFmpeg.

USO (veja sala_lotus.py):
    from motor import *
    S = Sala(cx=112)                               # câmera reta; cx = coluna do ponto de fuga
    S.comodo(esq=-1.55, fundo=6.6, teto=4.2, vaos_esq=[(z0,y0,z1,y1)], tex_fundo=..., tex_piso=...)
    with S.em(x, z, giro=20): S.caixa(0,0,0, .5,.4,.5, 'preto')
    mesa(S, ...); cadeira(S, ...); estante(S, ...)
    S.personagem('lotus', x=-.2, z=4.0)
    salva('sala-x.png', S.render())

COORDENADAS em metros: x para a direita (0 = câmera), y para cima (0 = piso), z para longe da câmera.
Uma peça é dada pelo CENTRO da base (x, z), pela altura da base y e pelas medidas w (x), h (y), d (z).
Em z = 4,0 um metro tem 63 px, a escala do personagem; em z = 6,6 tem 38 px. Nada menor que 1 px se lê:
use S.px(z) para saber quantos metros um pixel vale ali.

TOM: cada ponto tem um tom 0..1 (luz + sombra + contato + textura) que vira um dos 6 níveis da rampa do material.
Uma textura é uma função tex(q) que pinta a face com q.pinta(mascara, rampa, tom): ver a classe Face.
Com a luz padrão: topo 0,625; face esquerda 0,64; frente 0,50; direita 0,27; em sombra, menos ~0,25. Os cortes estão em CORTES.
Se uma superfície grande sai manchada, o tom dela caiu em cima de um corte: some ou tire 0,03 a 0,05, ou fixe com cor=(rampa, nível).
Sala nova: Sala(limpa=True) já evita isso e guarda as linhas de 1 px de cor fixa.
Depois de mexer aqui, rode tests/test_desenho.py: as cinco salas têm de continuar iguais.
"""
import sys, zlib, numpy as np
from io_ import write
import formato
from formato import W,H,ZOOM
def hexs(*h): return np.array([[int(x[i:i+2],16) for i in (1,3,5)] for x in h],np.float32)/255
# Rampas de 6 níveis: a sombra puxa ao roxo, a luz ao quente, como nas do personagem.
RAMPAS={
 'parede':['#2A242D','#463D45','#645A5C','#7F736E','#988A7D','#B3A38D'],
 'parede2':['#302931','#50464C','#706565','#8B7E77','#A39586','#BDAD96'],
 'teto':['#19161D','#29242B','#3B343A','#4F474A','#655B5A','#7E7269'],
 'madeira':['#1B141C','#32242A','#4C3633','#664A3C','#80604A','#9E7C5C'],
 'nogueira':['#130E15','#241920','#382628','#4E352F','#694A3A','#86634A'],
 'cinza':['#1C1A22','#302C36','#474149','#5F575A','#776D69','#91857A'],
 'preto':['#08090D','#111219','#1B1D27','#292B36','#403C40','#5E5751'],
 'vermelho':['#2C0A12','#56111A','#8A1B23','#B02C2A','#C9493A','#DE7A55'],
 'metal':['#201F28','#3C3B45','#5C5B60','#7F7C76','#9C9682','#C2BA9E'],
 'papel':['#45404A','#6E6770','#9A9189','#C2B89E','#DAD0B0','#EFE7CB'],
 'verde':['#0D1417','#172524','#24392E','#3B543A','#5E744A','#8F9A62'],
 'azul':['#090B16','#141A30','#212B49','#34426A','#4C5B7A','#74819A'],
 'ardosia':['#0B0E14','#171C25','#26303B','#374450','#505A5C','#727872'],
 'rosa':['#3A1428','#6B2440','#A23450','#D04A60','#E47A7E','#F2AE9E'],
 'branco':['#4A4550','#77707A','#A39B98','#C9BFAC','#E0D7BE','#F3ECD6'],
 'luz':['#C9905A','#E0B070','#F0CC88','#F8E0A6','#FDEFC6','#FFF8E2'],
}
NOMES=list(RAMPAS); PAL=np.stack([hexs(*RAMPAS[n]) for n in NOMES])
CORTES=(.14,.31,.48,.65,.83)
def rampa(nome,*cores):
    """Registra (ou troca) uma rampa de 6 cores, da mais escura para a mais clara."""
    global PAL
    if nome not in NOMES: NOMES.append(nome); PAL=np.concatenate([PAL,hexs(*cores)[None]])
    else: PAL[NOMES.index(nome)]=hexs(*cores)
def _blur(a):
    for ax in (0,1): a=(np.roll(a,1,ax)+a+np.roll(a,-1,ax))/3
    return a
def giro_m(yaw=0,pitch=0,roll=0):
    a,b,c=np.radians([yaw,pitch,roll]); ca,sa,cb,sb,cc,sc=np.cos(a),np.sin(a),np.cos(b),np.sin(b),np.cos(c),np.sin(c)
    return np.array([[ca,0,sa],[0,1,0],[-sa,0,ca]])@np.array([[1,0,0],[0,cb,-sb],[0,sb,cb]])@np.array([[cc,-sc,0],[sc,cc,0],[0,0,1]])
def acaso(*k):
    """Número fixo 0..1 para uma chave: o mesmo em toda execução."""
    return zlib.crc32(repr(k).encode())/2**32
def acaso_v(i,j=0,s=0):
    """O mesmo para arrays de inteiros."""
    n=np.sin(np.asarray(i)*127.1+np.asarray(j)*311.7+s*74.7)*43758.5453; return n-np.floor(n)

class _Px(np.ndarray):
    """Coluna ou linha na tela da câmera ORIGINAL. min, max e ptp olham só os pontos que aquela câmera via, para um desenho
    posto a partir do canto da face não andar quando a câmera anda."""
    proj=None
    def __array_finalize__(s,o): s.proj=None
    def __getitem__(s,k):
        r=super().__getitem__(k)
        if isinstance(r,_Px) and s.proj is not None:
            try: r.proj=s.proj[k]
            except Exception: r.proj=None
        return r
    def _so(s): a=np.asarray(s); return a[s.proj] if s.proj is not None and s.proj.shape==a.shape and s.proj.any() else a
    def min(s,*a,**k): return s._so().min(*a,**k)
    def max(s,*a,**k): return s._so().max(*a,**k)
    def ptp(s,*a,**k): b=s._so(); return b.max()-b.min()
class Face:
    """O que uma textura recebe. u (direita) e v (cima) em metros a partir do canto inferior esquerdo de quem olha a face
    de frente; no topo, v vai para longe. fu, fv: metros por pixel ali. x, y, z: ponto no mundo. w, h: tamanho da face."""
    usou=False
    def __init__(s,**k): s.__dict__.update(k)
    @property
    def px(s): s.usou=True; r=s.px_.view(_Px); r.proj=s.proj; return r
    @property
    def py(s): s.usou=True; r=s.py_.view(_Px); r.proj=s.proj; return r
    def perto(s,u,v):
        """Índice do ponto da câmera original mais perto de (u, v): âncora de um desenho em pixels."""
        d=np.abs(s.u-u)+np.abs(s.v-v); return int(np.argmin(np.where(s.proj,d,np.inf)))
    def ret(s,u0,v0,u1,v1): return (s.u>=u0)&(s.u<u1)&(s.v>=v0)&(s.v<v1)
    def _fio(s,a,f,p,e): e=np.maximum(e,f); return (a>=p-e/2)&(a<p+e/2)
    def fiov(s,u,e=0.): return s._fio(s.u,s.fu,u,e)
    def fioh(s,v,e=0.): return s._fio(s.v,s.fv,v,e)
    def moldura(s,u0,v0,u1,v1,e=0.):
        eu,ev=np.maximum(e,s.fu),np.maximum(e,s.fv); d=s.ret(u0,v0,u1,v1); return d&~((s.u>=u0+eu)&(s.u<u1-eu)&(s.v>=v0+ev)&(s.v<v1-ev))
    def grade(s,a,f,passo,e=0.,fase=0.):
        """Juntas a cada `passo` ao longo da coordenada a (com metros por pixel f), com 1 px no mínimo."""
        e=np.maximum(e,f); return np.mod(a-fase,passo)<e
    def pinta(s,m,rampa=None,tom=None,soma=0.,cor=None,nivel=0):
        """rampa troca o material; tom fixa o tom (ignora a luz); soma muda a luz antes dos 6 níveis (pode não mudar a cor);
        nivel = +1 ou -1 muda a cor sempre: use em juntas, frisos e molduras; cor = (nome, nível) fixa a cor."""
        if nivel: s.dn[m]+=nivel
        if rampa is not None: s.r[m]=NOMES.index(rampa)
        if tom is not None: s.fixo[m]=tom
        if isinstance(soma,np.ndarray) or soma: s.dt[m]+=(soma[m] if isinstance(soma,np.ndarray) else soma)
        if cor is not None: s.r[m]=NOMES.index(cor[0]); s.fixo[m]=(np.array((0,)+CORTES)+.05)[cor[1]]

    def ocupa(s,m,nome):
        """Guarda onde caiu na tela um desenho que se lê (tela, cartaz, folha): a legenda automática desvia dele. Não entra na medida de letra pequena, que é só do `letreiro`."""
        if getattr(s,'letras',None) is None: return
        k=np.broadcast_to(m,len(s.u)); k=k if s.proj.all() else k&~s.proj
        if k.any(): j=s.tela[k[:len(s.tela)]]; l,c=j//W,j%W; s.letras.append((nome,None,0.,0.,1.,(int(c.min()),int(l.min()),int(c.max())+1,int(l.max())+1)))
    rgb=None
    def imagem(s,m,img,mask=None,u0=0.,v0=0.,larg=None,alt=None):
        """Estica um desenho (h,w,3 em 0..1) na face, a partir do canto (u0, v0) de baixo: cartaz, folha. Recebe só sombra em degraus."""
        h,w=img.shape[:2]; larg=larg or float(np.max(s.w)); alt=alt or float(np.max(s.h)); c=np.floor((s.u-u0)/larg*w+1e-6).astype(int); l=np.floor((alt-(s.v-v0))/alt*h+1e-6).astype(int); k=m&(c>=0)&(c<w)&(l>=0)&(l<h)
        if mask is not None: k[k]=mask[l[k],c[k]]
        if s.rgb is None: s.rgb=np.full((len(s.u),3),np.nan)
        s.ocupa(k,'imagem'); s.rgb[k]=img[l[k],c[k]]; s.fixo[k]=.5; s.dt[k]+=.001*(l[k]*w+c[k]+1)
    def risco(s,a0,b0,a1,b1,a=None,b=None):
        """Reta de 1 px entre dois pontos. Sem a/b usa u e v da face; nas paredes passe a=q.x (ou q.z) e b=q.y."""
        a=s.u if a is None else a; b=s.v if b is None else b
        if abs(b1-b0)/np.median(s.fv)>abs(a1-a0)/np.median(s.fu): return ((b-b0)*(b-b1)<=0)&(np.abs(a-(a0+(a1-a0)*(b-b0)/(b1-b0)))<s.fu*.55)
        return ((a-a0)*(a-a1)<=0)&(np.abs(b-(b0+(b1-b0)*(a-a0)/(a1-a0)))<s.fv*.55)
    def carimbo(s,u0,v1,linhas,cores):
        """Desenho em texto 1:1 em pixels numa face de frente para a câmera; (u0, v1) é o canto de cima à esquerda."""
        k=s.perto(u0,v1); x0,y0=s.px[k],s.py[k]
        for j,l in enumerate(linhas.strip('\n').split('\n')):
            for i,c in enumerate(l):
                if c in cores: s.pinta((s.px==x0+i)&(s.py==y0+j),cor=cores[c])

LADOS=('esq','dir','base','topo','frente','tras')
class Peca:
    def __init__(s,tipo,c,R,med,mat,tom,tex,grupo,sombra,so,arco=None,furo=0.,aberto=()):
        s.brilho=0.; s.espelho=0; s.tipo,s.c,s.R,s.med,s.mat,s.tom,s.tex,s.grupo,s.sombra,s.so,s.arco,s.furo,s.aberto=tipo,np.array(c,float),R,med,mat,tom,tex,grupo,sombra,so,arco,furo,aberto
        r=np.linalg.norm(med if tipo=='caixa' else (max(med[0],med[1]),med[2]/2)); s.raio=r; s.R0,s.c0,s.est,s.some=s.R,s.c,{},False
    @property
    def meia(s):
        a,b,c=s.med; return np.array([a,b,c]) if s.tipo=='caixa' else np.array([max(a,b),c/2,max(a,b)]) if s.tipo=='cil' else np.full(3,s.raio)
    def cantos(s): return s.meia*np.array([[a,b,c] for a in (-1,1) for b in (-1,1) for c in (-1,1)])
    def hit(s,o,d,longe=None,eps=1e-4):
        """Distância até a peça (inf se não toca) e a face tocada."""
        ol=(o-s.c)@s.R; dl=d@s.R; dl=np.where(np.abs(dl)<1e-9,1e-9,dl)
        if s.tipo=='caixa':
            h=np.array(s.med); a=(-h-ol)/dl; b=(h-ol)/dl; mn=np.minimum(a,b); mx=np.maximum(a,b)
            ax=mn.argmax(-1); tn=mn.max(-1); tf=mx.min(-1); ok=(tn<tf)&(tn>eps)
            t=np.where(ok,tn,np.inf); sg=np.take_along_axis(dl,ax[...,None],-1)[...,0]
            return t,ax*2+(sg<0)
        r0,r1,h=s.med; k=(r1-r0)/h; m=(r0+r1)/2; q=m+k*ol[...,1]; kd=k*dl[...,1]
        A=dl[...,0]**2+dl[...,2]**2-kd**2; B=ol[...,0]*dl[...,0]+ol[...,2]*dl[...,2]-q*kd; C=ol[...,0]**2+ol[...,2]**2-q**2
        A=np.where(np.abs(A)<1e-12,1e-12,A); D=B*B-A*C; sq=np.sqrt(np.maximum(D,0)); t=np.full(D.shape,np.inf); f=np.zeros(D.shape,int)
        for sg in (-1,1):
            ti=(-B+sg*sq*np.sign(A))/A; y=ol[...,1]+ti*dl[...,1]; ok=(D>0)&(ti>eps)&(np.abs(y)<=h/2)
            if s.arco:
                an=np.degrees(np.arctan2(ol[...,0]+ti*dl[...,0],-(ol[...,2]+ti*dl[...,2]))); ok&=(an>=s.arco[0])&(an<=s.arco[1])
            up=ok&(ti<t); t=np.where(up,ti,t); f=np.where(up,0,f)
        for yy,face,r in ((-h/2,2,r0),(h/2,3,r1)):
            if LADOS[face] in s.aberto: continue
            ti=(yy-ol[...,1])/dl[...,1]; X=ol[...,0]+ti*dl[...,0]; Z=ol[...,2]+ti*dl[...,2]; q2=X*X+Z*Z; ok=(ti>eps)&(q2<=r*r)&(q2>=s.furo**2)
            if s.arco: an=np.degrees(np.arctan2(X,-Z)); ok&=(an>=s.arco[0])&(an<=s.arco[1])
            up=ok&(ti<t); t=np.where(up,ti,t); f=np.where(up,face,f)
        return t,f
    def coords(s,P,f):
        """u, v, normal e tamanho da face para pontos P (n,3)."""
        l=(P-s.c)@s.R; x,y,z=l.T; n=np.zeros_like(l)
        if s.tipo=='caixa':
            a,b,c=s.med; u=np.choose(f,[c-z,z+c,x+a,x+a,x+a,a-x]); v=np.choose(f,[y+b,y+b,z+c,z+c,y+b,y+b]); w=np.array([2*c,2*c,2*a,2*a,2*a,2*a])[f]; h=np.array([2*b,2*b,2*c,2*c,2*b,2*b])[f]
            n[np.arange(len(f)),f//2]=np.where(f%2,1,-1); n[f==4]=(0,0,-1); n[f==5]=(0,0,1)
        else:
            r0,r1,hh=s.med; lat=f==0; r=np.maximum(np.hypot(x,z),1e-6); an=np.arctan2(x,-z); rm=max(r0,r1)
            u=np.where(lat,an*rm+np.pi*rm,x+rm); v=np.where(lat,y+hh/2,z+rm); w=np.where(lat,2*np.pi*rm,2*rm); h=np.where(lat,hh,2*rm)
            k=(r1-r0)/hh; n[lat]=np.stack([x/r,-k*np.ones_like(x),z/r],-1)[lat]; n[f==3]=(0,1,0); n[f==2]=(0,-1,0); n/=np.linalg.norm(n,axis=-1,keepdims=True)
        return u,v,n@s.R.T,w,h

class Cabo(Peca):
    """Tubo por uma linha quebrada no espaço (pts em metros), com cotovelos cheios. r é o raio dividido pela distância: a largura em pixels não muda.
    A textura recebe q.u = afastamento do eixo na tela, de -1 (esquerda ou cima) a 1, e q.v = comprimento desde o começo."""
    def __init__(s,S,pts,r,mat='cabo',tom=0.,tex=None,sombra=True):
        s.p=np.array(pts,float); s.r=r; c=(s.p.min(0)+s.p.max(0))/2; S._g+=1; s.olho=np.array([0,S.olho,0.]); s.folga=r*np.abs(s.p[:,2]).max()
        super().__init__('cabo',c,np.eye(3),(.05,.05,1.),mat,tom,tex,S._gf or S._g,sombra,None); s.raio=np.linalg.norm(s.p-c,axis=1).max()+r*s.p[:,2].max()
        s.ini=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(s.p,axis=0),axis=1))])
    @property
    def meia(s): return np.abs(s.p-s.c0).max(0)+s.folga
    def _perto(s,o,d):
        best=None
        for i in range(len(s.p)-1):
            A,e=s.p[i],s.p[i+1]-s.p[i]; w=o-A; a=(d*d).sum(-1); b=d@e; c=e@e; D=(d*w).sum(-1); E=w@e
            den=np.maximum(a*c-b*b,1e-12); u=np.clip((a*E-b*D)/den,0,1); t=(u*b-D)/a; q=w+t[...,None]*d-u[...,None]*e; r=np.sqrt((q*q).sum(-1))/(A[2]+u*e[2])
            if best is None: best=[r,t,u*0+i,u]
            else:
                k=r<best[0]
                for j,x in enumerate((r,t,u*0+i,u)): best[j]=np.where(k,x,best[j])
        return best
    def _la(s,P): return P if s.c is s.c0 and s.R is s.R0 else (P-s.c)@s.R+s.c0
    def hit(s,o,d,longe=None,eps=1e-4):
        r,t,i,u=s._perto(s._la(o),d if s.R is s.R0 else d@s.R); t=t-np.sqrt(np.maximum(s.r**2-r**2,0)); v=s.est.get('v')
        if v is not None: i=i.astype(int); r=np.where(s.ini[i]+u*(s.ini[i+1]-s.ini[i])>v*s.ini[-1],np.inf,r)      # estado={'cabo': dict(v=0..1)}: cresce ao longo do caminho
        return np.where((r<s.r)&(t>eps),t,np.inf),np.zeros(r.shape,int)
    def coords(s,P,f):
        P=s._la(P); O=s._la(s.olho); d=P-O; r,t,i,u=s._perto(np.broadcast_to(O,P.shape),d); i=i.astype(int); e=(s.p[1:]-s.p[:-1])[i]; ax=s.p[i]+u[:,None]*e
        n=P-ax; n/=np.maximum(np.linalg.norm(n,axis=-1,keepdims=True),1e-9); q=O+t[:,None]*d-ax
        lado=np.sign(q[:,0]*.8-q[:,1]*.6+1e-9); L=np.linalg.norm(e,axis=1)
        return lado*r/s.r,s.ini[i]+u*L,n@s.R.T,np.full(len(P),2.),np.full(len(P),s.ini[-1])
class Vazada(Peca):
    """Peça com um vão de forma livre: vao(P) é verdadeiro onde o ponto P (n, 3) do mundo some. Use vazar(peça, vao)."""
    def hit(s,o,d,longe=None,eps=1e-4):
        t,f=Peca.hit(s,o,d,longe,eps); k=np.isfinite(t); P=np.broadcast_to(o,d.shape)[k]+t[k][:,None]*d[k]; v=s.vao(P); i=tuple(a[v] for a in np.where(k)); t[i]=np.inf
        return t,f
def vazar(p,vao): p.__class__=Vazada; p.vao=vao; return p
class Camera:
    """Posição (x, y, z) em metros, giro em graus (+ = vira para a direita), incl em graus (+ = olha para cima), lente f em pixels
    (252 = a das salas; 180 abre, 380 fecha) e o ponto de fuga na tela (cx, hz).
    Mudar cx e hz é a panorâmica que não treme: a imagem anda por pixels inteiros, sem redesenhar a perspectiva."""
    __slots__=('x','y','z','giro','incl','f','cx','hz')
    def __init__(s,x=0.,y=1.63,z=0.,giro=0.,incl=0.,f=252.,cx=90.,hz=160.): s.x,s.y,s.z,s.giro,s.incl,s.f,s.cx,s.hz=map(float,(x,y,z,giro,incl,f,cx,hz))
    def tupla(s): return tuple(round(getattr(s,k),5) for k in s.__slots__)
    def __repr__(s): return 'Camera('+', '.join(f'{k}={v:g}' for k,v in zip(s.__slots__,s.tupla()))+')'
    def com(s,**k): d={a:getattr(s,a) for a in s.__slots__}; d.update(k); return Camera(**d)
    def mais(s,**k): return s.com(**{a:getattr(s,a)+v for a,v in k.items()})
    @property
    def O(s): return np.array([s.x,s.y,s.z])
    @property
    def R(s): return np.eye(3) if not s.giro and not s.incl else giro_m(s.giro,-s.incl)
    def ve(s,p):
        """Ponto do mundo -> (coluna, linha, profundidade) na tela."""
        q=(np.asarray(p,float)-s.O)@s.R; z=max(q[2],1e-6); return s.cx+q[0]*s.f/z, s.hz-q[1]*s.f/z, q[2]
    def encaixa(s,z=4.):
        """Arredonda a pose para o assunto (a z metros) andar por pixels inteiros: é o que tira a tremedeira do travelling."""
        e=z/s.f; g=np.degrees(1/s.f); return s.com(x=round(s.x/e)*e,y=round(s.y/e)*e,giro=round(s.giro/g)*g if s.giro else 0.,incl=round(s.incl/g)*g if s.incl else 0.,cx=round(s.cx),hz=round(s.hz))

LIMPA=.055     # em Sala(limpa=True), a variação de tom que não conta: dois raios de contato (.34/14 cada)
ACESAS=('luz','luzb','fria','led','ambar')     # rampas que se apagam com luz=0
class Grupo:
    def __init__(s,nome,pivo=None): s.nome,s.pivo,s.pecas,s.recortes,s.pontos=nome,pivo,[],[],[]

class Sala:
    def __init__(s,cx=112,horiz=168,f=252.,olho=1.63,limpa=False,luz_fraca=0.):
        """limpa=True, para sala nova: a linha de 1 px pintada com cor fixa nunca some, a superfície grande e clara sai num nível só
        (sombra, sol e lâmpada continuam) e o recorte do personagem não depende da cor dele. As cinco salas aprovadas ficam sem.
        luz_fraca=.15: lâmpada e lanterna que somam menos que isso a um ponto não o clareiam. É para a luz fraca que, numa parede lisa, só aparece como uma curva grande."""
        s.limpa,s.luz_fraca=limpa,luz_fraca; s.cx,s.hz,s.f,s.olho=cx,horiz,f,olho; s.pecas=[]; s.recortes=[]; s.pontos=[]; s.sol=None; s.ceu=None
        s.chave=np.array([-.66,.64,-.42]); s.chave/=np.linalg.norm(s.chave)
        s.amb,s.forca,s.grao=.27,.56,.004; s.alcance=2.6   # luz geral, luz de cima à esquerda, até onde a sombra dela cai
        s.esq,s.fundo,s.teto,s.esp,s.dir=-99.,99.,99.,.22,99.
        s._pil=[(np.eye(3),np.zeros(3))]; s._g=0; s._gf=None; s._nomes=[]; s.grupos={}; s.controles={}; s.livre=None; s._proj=None
        g=np.random.default_rng(11); n=_blur(g.random((H,W))); s.ruido=(n-n.mean())/n.std()
    def px(s,z): return z/s.f
    def tela(s,x,y,z): return s.cx+x*s.f/z, s.hz-(y-s.olho)*s.f/z
    @property
    def cam0(s): return Camera(0,s.olho,0,0,0,s.f,s.cx,s.hz)
    deitada=None      # na tela horizontal, o que muda na câmera do lugar: S.deitada=dict(cx=240,hz=140,f=420,z=...). None = o lugar ainda não tem enquadramento próprio e usa o da vertical
    @property
    def abertura(s):
        """A câmera com que o lugar aparece. Na vertical é cam0. Na horizontal, cam0 com o que `deitada` disser: cam0 não muda, porque é nela que se ancoram as texturas e os recortes."""
        return s.cam0.com(**s.deitada) if formato.HORIZONTAL and s.deitada else s.cam0
    @property
    def _em_pe(s): return s.cx<formato.ORIGINAL[0]      # desenhada para a tela vertical: o ponto de fuga cai dentro dela
    @property
    def camera_emprestada(s):
        """Verdadeiro na tela horizontal, no lugar que ainda aparece com a câmera da vertical."""
        return formato.HORIZONTAL and s.deitada is None and s._em_pe
    # montagem ----------------------------------------------------------------------------------------------------
    def em(s,x=0,z=0,y=0,giro=0,incl=0,tomba=0):
        """Contexto: as peças criadas dentro ficam no referencial de um móvel posto em (x, y, z) e girado."""
        S=s
        class C:
            def __enter__(c): R,t=S._pil[-1]; S._pil.append((R@giro_m(giro,incl,tomba),t+R@np.array([x,y,z],float))); return S
            def __exit__(c,*a): S._pil.pop()
        return C()
    def junto(s):
        """Contexto: as peças criadas dentro contam como uma só para o contorno (sem linha entre elas)."""
        S=s
        class C:
            def __enter__(c): c.a=S._gf; S._g+=1; S._gf=S._g; return S
            def __exit__(c,*a): S._gf=c.a
        return C()
    def nome(s,n,pivo=None):
        """Contexto: dá nome às peças criadas dentro, para o vídeo mover, girar, esconder ou acender: estado={'n': dict(x=.2, giro=30)}.
        pivo = ponto (x, y, z) do mundo em volta do qual o grupo gira; sem ele, o centro da base do que foi criado."""
        S=s
        class C:
            def __enter__(c): S.grupos.setdefault(n,Grupo(n,None if pivo is None else S._pil[-1][1]+S._pil[-1][0]@np.array(pivo,float))); S._nomes.append(n); return S
            def __exit__(c,*a): S._nomes.pop()
        return C()
    def _põe(s,tipo,x,y,z,alt,med,mat,tom,tex,sombra,so,giro,incl,tomba,**k):
        R,t=s._pil[-1]; s._g+=1; r=giro_m(giro,incl,tomba); c=t+R@(np.array([x,y,z],float)+(r@np.array([0,alt/2,0]) if not incl and not tomba else np.array([0,alt/2,0])))
        return s.junta(Peca(tipo,c,R@r,med,mat,tom,tex,s._gf or s._g,sombra,so,**k))
    def junta(s,p):
        """Acrescenta uma Peca já pronta (classe própria), com os nomes do contexto."""
        s.pecas.append(p); [s.grupos[n].pecas.append(p) for n in s._nomes]; return p
    def caixa(s,x,y,z,w,h,d,mat='cinza',tom=0.,tex=None,giro=0,incl=0,tomba=0,sombra=True,so=None):
        """Caixa com o centro da base em (x, y, z). Com incl/tomba, gira em torno do próprio centro."""
        return s._põe('caixa',x,y,z,h,(w/2,h/2,d/2),mat,tom,tex,sombra,so,giro,incl,tomba)
    def cilindro(s,x,y,z,r,h,mat='cinza',tom=0.,tex=None,r2=None,arco=None,furo=0.,aberto=(),giro=0,incl=0,tomba=0,sombra=True):
        """Cilindro em pé, ou cone cortado (r embaixo, r2 em cima). arco=(a,b) em graus, 0 = virado para a câmera: balcão curvo;
        com arco, `furo` tira o miolo das tampas. aberto=('base',) mostra o lado de dentro. incl=-90 deita com o topo virado para a câmera (relógio de parede; a face é 'topo')."""
        return s._põe('cil',x,y,z,h,(r,r if r2 is None else r2,h),mat,tom,tex,sombra,None,giro,incl,tomba,arco=arco,furo=furo,aberto=aberto)
    def recorte(s,img,m,x,y,z,ancora=None,sombra=True,nome=None,refaz=None):
        """Desenho feito à mão (h,w,3) com máscara, 1:1 em pixels, com o pixel `ancora` (col, lin) sobre o ponto (x, y, z).
        Vira uma placa sempre de frente para a câmera; de longe ou de perto é reescalado. refaz(e) -> (img, m, ancora) redesenha
        o recorte na escala e (1 = a original), melhor que reescalar."""
        R,t=s._pil[-1]; p=t+R@np.array([x,y,z],float); h,w=m.shape; ax,ay=ancora or (w/2,h); X,Y=s.tela(*p)
        r=dict(img=img,m=m,p=p,ax=ax,ay=ay,x0=int(round(X-ax)),y0=int(round(Y-ay)),sombra=sombra,nome=nome,refaz=refaz,e0=s.f/p[2] if p[2]>0 else s.f/4.,cache={})
        s.recortes.append(r); [s.grupos[n].recortes.append(r) for n in s._nomes]
    def personagem(s,who,x=0.,z=4.,elipse=True):
        from e2 import draw,mascara,BG,SH
        i=draw(who); m=mascara(who) if s.limpa else ~((np.abs(i-BG).max(-1)<1e-5)|(np.abs(i-SH).max(-1)<1e-5)); s.recorte(i,m,x,0,z,(44.5,128),nome='pessoa'); s.pe=(s._pil[-1][1]+s._pil[-1][0]@np.array([x,0,z],float)) if elipse else None
    pe=None
    def lampada(s,x,y,z,forca=.35,raio=2.5):
        """Luz pontual sem sombra: faz uma mancha clara, em degraus, na parede e no tampo."""
        R,t=s._pil[-1]; s.pontos.append((t+R@np.array([x,y,z],float),forca,raio)); [s.grupos[n].pontos.append(len(s.pontos)-1) for n in s._nomes]
    def comodo(s,esq=-1.55,dir=3.2,fundo=6.6,teto=4.2,frente=.5,vaos_esq=(),vaos_fundo=(),vaos_dir=(),tex_esq=None,tex_fundo=None,tex_dir=None,tex_piso=None,tex_teto=None,mat='parede',mat_piso='madeira',mat_teto='teto',esp=.22,parede_dir=None):
        """Piso, teto e paredes. Um vão é (a0, y0, a1, y1): z na parede esquerda, x na do fundo. Textura de parede usa q.x/q.y/q.z.
        A parede da direita só vem sozinha quando dir < 3, como nas salas aprovadas; parede_dir=True a cria em sala larga, False a tira."""
        s.esq,s.fundo,s.teto,s.esp,s.dir=esq,fundo,teto,esp,dir
        def par(a0,a1,vaos,por):
            with s.junto():
                a=a0
                for v0,y0,v1,y1 in sorted(vaos):
                    por(a,v0,0,teto); por(v0,v1,0,y0) if y0>0 else None; por(v0,v1,y1,teto); a=v1
                por(a,a1,0,teto)
        k=dict(sombra=False)
        with s.nome('parede_esq'): par(frente,fundo,vaos_esq,lambda a,b,c,d:s.caixa(esq-esp/2,c,(a+b)/2,esp,d-c,b-a,mat,tex=tex_esq,**k))
        with s.nome('parede_fundo'): par(esq-esp,dir+esp,vaos_fundo,lambda a,b,c,d:s.caixa((a+b)/2,c,fundo+esp/2,b-a,d-c,esp,mat,tex=tex_fundo,**k))
        if dir<3 if parede_dir is None else parede_dir:
            with s.nome('parede_dir'): par(frente,fundo,vaos_dir,lambda a,b,c,d:s.caixa(dir+esp/2,c,(a+b)/2,esp,d-c,b-a,mat,tex=tex_dir,**k))
        with s.nome('piso'): s.caixa((esq+dir)/2,-.1,(frente+fundo)/2,dir-esq+2*esp,.1,fundo-frente+2*esp,mat_piso,tex=tex_piso,**k)
        with s.nome('teto'): s.caixa((esq+dir)/2,teto,(frente+fundo)/2,dir-esq,.1,fundo-frente,mat_teto,tex=tex_teto,**k)
    def corredor(s,lado,a0,a1,h=2.1,prof=1.5,mat='preto',claro='cinza'):
        """Fundo de um vão de porta: um corredor curto e escuro atrás da parede. lado 'fundo' (a = x), 'dir' ou 'esq' (a = z)."""
        def chao(q): q.pinta(q.u>-1,cor=(claro,2)); q.pinta(np.mod(q.x+q.z,.5)<q.fu,cor=(claro,1))
        def par(q): q.pinta(q.u>-1,cor=(claro,1)); q.pinta(q.y<.1,cor=('preto',1))
        def fim(q): q.pinta(q.u>-1,cor=(claro,3)); q.pinta(q.y<.1,cor=('preto',2))
        c=(a0+a1)/2; w=a1-a0; e=.1; L=.4; k=dict(sombra=False); p0=dict(fundo=s.fundo,dir=s.dir,esq=s.esq)[lado]+(-1 if lado=='esq' else 1)*s.esp; g=dict(fundo=0,dir=90,esq=-90)[lado]
        with s.em(*((c,p0) if lado=='fundo' else (p0,c)),0,g):
            s.caixa(0,-e,prof/2,w+2*L,e,prof,mat,tex=chao,**k); s.caixa(0,h+.3,prof/2,w+2*L,e,prof,mat,-.2,**k); s.caixa(0,0,prof+e/2,w+2*L,h+.3,e,mat,tex=fim,**k)
            for i in (-1,1): s.caixa(i*(w/2+L+e/2),0,prof/2,e,h+.3,prof,mat,tex=par,**k)
    def fecha(s,frente=-1.4,mat='parede',tex_dir=None,tex_esq=None,tex_frente=None,vaos_dir=(),so=('dir','esq','frente')):
        """Completa o cômodo para a câmera poder virar: estica piso, teto e paredes até `frente` (atrás da câmera original) e cria
        as paredes que faltam. A pose original não vê nada disso, então a imagem aprovada não muda."""
        a0=.5; e=s.esp; k=dict(sombra=False)
        for n in ('piso','teto','parede_esq','parede_dir'):
            g=s.grupos.get(n)
            if not g: continue
            for p in list(g.pecas):
                if p.tipo!='caixa' or abs((p.c[2]-p.med[2])-a0)>e+.02: continue
                z1=p.c[2]-p.med[2]; q=Peca('caixa',(p.c[0],p.c[1],(frente+z1)/2),np.eye(3),(p.med[0],p.med[1],(z1-frente)/2),p.mat,p.tom,p.tex,p.grupo,False,None); s.junta(q); g.pecas.append(q)
        if 'dir' in so and 'parede_dir' not in s.grupos:
            with s.nome('parede_dir'),s.junto():
                a=frente
                for z0,y0,z1,y1 in sorted(vaos_dir):
                    for b,c,y,yy in ((a,z0,0,s.teto),(z0,z1,0,y0),(z0,z1,y1,s.teto)):
                        if c-b>1e-6 and yy-y>1e-6: s.caixa(s.dir+e/2,y,(b+c)/2,e,yy-y,c-b,mat,tex=tex_dir,**k)
                    a=z1
                s.caixa(s.dir+e/2,0,(a+s.fundo)/2,e,s.teto,s.fundo-a,mat,tex=tex_dir,**k)
        if 'esq' in so and 'parede_esq' not in s.grupos:
            with s.nome('parede_esq'): s.caixa(s.esq-e/2,0,(frente+s.fundo)/2,e,s.teto,s.fundo-frente,mat,tex=tex_esq,**k)
        if 'frente' in so:
            with s.nome('parede_frente'): s.caixa((s.esq+s.dir)/2,0,frente-e/2,s.dir-s.esq+2*e,s.teto,e,mat,tex=tex_frente,**k)
        s.livre=dict(x=(s.esq+.35,s.dir-.35),y=(.25,s.teto-.3),z=(frente+.3,s.fundo-.6))
    # paleta: cada sala guarda a sua, porque duas salas usam o mesmo nome de rampa com cores diferentes ----------------
    def guarda_paleta(s): s.paleta=(list(NOMES),PAL.copy())
    def ativa(s):
        global PAL
        if getattr(s,'paleta',None): NOMES[:]=s.paleta[0]; PAL=s.paleta[1]
    # imagem ------------------------------------------------------------------------------------------------------
    def _oclui(s,P,L,ate,quem,grupos=None):
        """Verdadeiro onde algo tapa o caminho de P na direção L até a distância dada."""
        o=np.zeros(len(P),bool)
        if not len(P): return o
        cl,C,Rc=grupos if grupos is not None else _nuvens(P)
        for p in quem:
            w=p.c-C; tc=w@L; rr=p.raio+Rc; m=(tc>-rr)&(tc<ate+rr)&((w*w).sum(-1)-tc*tc<rr*rr)
            if not m.any(): continue
            i=np.where(m[cl]&~o)[0]
            if not len(i): continue
            v=p.c-P[i]; t=v@L; i=i[(t>-p.raio)&(t<ate+p.raio)&((v*v).sum(-1)-t*t<p.raio**2)]
            if len(i): o[i]=p.hit(P[i],np.broadcast_to(L,(len(i),3)),eps=2e-3)[0]<ate
        return o
    def _oclui_recorte(s,P,L,ate,recs=None):
        o=np.zeros(len(P),bool)
        if abs(L[2])<1e-6: return o
        for r in (s.recortes if recs is None else recs):
            if not r['sombra']: continue
            e=r['e0']; h,w=r['m'].shape
            for dz in (-.07,0,.07):      # três fatias: o desenho é plano, a sombra não pode ser um risco
                t=(r['p'][2]+dz-P[:,2])/L[2]; Q=P+t[:,None]*L
                c=np.floor((Q[:,0]-r['p'][0])*e+r['ax']).astype(int); l=np.floor(r['ay']-(Q[:,1]-r['p'][1])*e).astype(int)
                ok=(t>.0)&(t<ate)&(c>=0)&(c<w)&(l>=0)&(l<h); o[ok]|=r['m'][l[ok],c[ok]]
        return o
    def _aplica(s,estado):
        """Aplica o estado (mover, girar, esconder, acender) nas peças. Devolve a função que desfaz."""
        s.luzes=np.ones(len(s.pontos)); s.luz=float(estado.get('luz',1.)); s.luz_sol=float(estado.get('sol',1.)); antes=[]; todos=[]
        def abre(n,v):
            if n in ('luz','sol'): return
            if not isinstance(v,dict):
                if n not in s.controles: raise KeyError(f'estado {n!r}: use um dict, ou crie S.controles[{n!r}]. Nomes desta sala: {sorted(s.grupos)}; controles: {sorted(s.controles)}')
                v=s.controles[n](v)
                if any(k in s.grupos for k in v): [abre(a,b) for a,b in v.items()]; return
            if n not in s.grupos: raise KeyError(f'{n!r} não existe nesta sala. Nomes: {sorted(s.grupos)}')
            todos.append((s.grupos[n],v))
        for n,v in estado.items(): abre(n,v)
        for g,v in todos:
            mexe=any(v.get(k) for k in ('x','y','z','giro','incl','tomba')); R=giro_m(v.get('giro',0),v.get('incl',0),v.get('tomba',0)); d=np.array([v.get('x',0),v.get('y',0),v.get('z',0)],float)
            pv=g.pivo
            if pv is None and g.pecas: pv=np.array([np.mean([p.c[0] for p in g.pecas]),min(p.c[1]-(p.med[1] if p.tipo=='caixa' else p.med[2]/2) for p in g.pecas),np.mean([p.c[2] for p in g.pecas])])
            elif pv is None and g.recortes: pv=g.recortes[0]['p']
            for p in g.pecas:
                antes.append((p,p.c,p.R,p.est,p.some,p.tom,p.sombra)); p.est={**p.est,**v}
                if mexe: p.c=pv+R@(p.c-pv)+d; p.R=R@p.R
                p.some=p.some or not v.get('visivel',True); p.tom=p.tom+v.get('tom',0.)
            for r in g.recortes:
                antes.append((r,r['p'],r.get('some'))); r['some']=r.get('some') or not v.get('visivel',True)
                if mexe: r['p']=pv+R@(r['p']-pv)+d
            if 'luz' in v:
                for i in g.pontos: s.luzes[i]*=v['luz']
        def desfaz():
            for a in reversed(antes):
                if len(a)==3: a[0]['p'],a[0]['some']=a[1:]
                else: a[0].c,a[0].R,a[0].est,a[0].some,a[0].tom,a[0].sombra=a[1:]
        return desfaz
    def pendentes(s):
        """(fios, peças, recortes) do que está pendurado no teto e tem luz: lustre, lâmpada, luminária. São achados pela forma, sem depender do nome:
        um fio fino e comprido no alto (peça, ou recorte de 1 px), o que encosta nele e uma luz ali perto. Cano e cabo de rede ficam de fora."""
        if getattr(s,'_pend',None) is None:
            def cx(p): c=p.cantos()@p.R0.T+p.c0; return c.min(0),c.max(0)
            alto=s.teto-.4 if s.teto<20 else 2.6; N=len(s.pecas); B=[(p.p.min(0),p.p.max(0)) if p.tipo=='cabo' else cx(p) for p in s.pecas]+[(np.asarray(r['p'],float),)*2 for r in s.recortes]
            fio=lambda i: (s.pecas[i].tipo=='cil' and max(s.pecas[i].med[:2])<=.02 or s.pecas[i].tipo=='cabo' and s.pecas[i].r<=.02 and len(s.pecas[i].p)==2) and B[i][1][1]-B[i][0][1]>.12 and B[i][0][1]>1.1 and B[i][1][1]>alto if i<N else s.recortes[i-N]['m'].mean()<.06 and B[i][0][1]>1.6
            fios=[i for i in range(len(B)) if fio(i)]; pode=[i for i in range(N) if B[i][0][1]>1.1 and np.linalg.norm(B[i][1]-B[i][0])<2.4]+[i for i in fios if i>=N]; todos=set(); ok=[]
            for f in fios:
                if f in todos: continue
                seg={f}; fila=[f]
                while fila:
                    a,b=B[fila.pop()]
                    for i in pode:
                        if i not in seg and (B[i][0]<b+.05).all() and (B[i][1]>a-.05).all(): seg.add(i); fila.append(i)
                for g in s.grupos.values():      # o que tem o mesmo nome vai junto: a rosca do teto não encosta no recorte do fio
                    k={i for i,p in enumerate(s.pecas) if any(p is q for q in g.pecas)}
                    if k&seg and all(p.raio<1.3 for p in g.pecas): seg|=k|{N+i for i,r in enumerate(s.recortes) if any(r is q for q in g.recortes)}
                a,b=np.min([B[i][0] for i in seg],0)-.4,np.max([B[i][1] for i in seg],0)+.4
                if any(i<N and s.pecas[i].mat in ACESAS for i in seg) or any((c>a).all() and (c<b).all() for c,*_ in s.pontos): todos|=seg; ok+=[f]
            s._pend=([i for i in fios if i in todos],sorted(i for i in todos if i<N),[s.recortes[i-N] for i in sorted(todos) if i>=N],N)
        return s._pend[:3]
    def mascara(s,g,pecas,recs=()):
        """Onde se veem, na geometria g, as peças (índices) e os recortes dados."""
        m=np.isin(g['I'].reshape(H,W),list(pecas)); ids={id(r['m']) for r in recs}
        for r in g['recs']:
            if id(r['m']) in ids:
                M=r['desenho'][1] if 'desenho' in r else r['m']; h,w=M.shape; a,b,c,d=max(r['y0'],0),min(r['y0']+h,H),max(r['x0'],0),min(r['x0']+w,W)
                if a<b and c<d: m[a:b,c:d]|=M[a-r['y0']:b-r['y0'],c-r['x0']:d-r['x0']]&(g['T'][a:b,c:d]>r['z']-.02)
        return m
    def apoio(s,x,z,de):
        """Altura da primeira superfície embaixo do ponto (x, de, z): tampo, bandeja ou chão. None se não há nada ali."""
        o,d=np.array([[x,de,z]],float),np.array([[0.,-1.,0.]]); t=min((float(p.hit(o,d)[0][0]) for p in s.pecas if not p.some and p.tipo!='cabo'),default=np.inf); return de-t if np.isfinite(t) else None
    def _raios(s,cam,W=W,H=H):
        """Fase 1: que peça cada pixel vê, numa tela de W x H. Devolve dirs, T, F, I."""
        yy,xx=np.mgrid[0:H,0:W]; loc=np.stack([(xx+.5-cam.cx)/cam.f,-(yy+.5-cam.hz)/cam.f,np.ones((H,W))],-1); R=cam.R; O=cam.O
        dirs=loc if not cam.giro and not cam.incl else loc@R.T
        T=np.full((H,W),np.inf); F=np.zeros((H,W),int); I=np.full((H,W),-1)
        for i,p in enumerate(s.pecas):
            if p.some: continue
            a,b,c,d=_caixa_tela(p,cam,O,R,W,H)
            if a>=b or c>=d: continue
            t,f=p.hit(O[None],dirs[a:b,c:d].reshape(-1,3)); t=t.reshape(b-a,d-c); f=f.reshape(b-a,d-c)
            if p.so: t=np.where(np.isin(f,[LADOS.index(x) for x in p.so]),t,np.inf)
            k=t<T[a:b,c:d]; T[a:b,c:d][k]=t[k]; F[a:b,c:d][k]=f[k]; I[a:b,c:d][k]=i
        return dirs.reshape(-1,3),T.ravel(),F.ravel(),I.ravel()
    def _face(s,p,k,dirs,O,R,f,P,F,u,v,n,w,h,fl):
        """Dados da textura de uma peça nos pixels k. px e py são sempre os da câmera ORIGINAL da sala: o que foi posto por
        pixel da tela fica preso ao mundo e acompanha a câmera e a peça."""
        f0=F[k]
        def viz(dx,dy):
            e=dirs[k]+(np.array([dx/f,-dy/f,0]) if R is None else R@np.array([dx/f,-dy/f,0])); den=(e*n).sum(-1); t=((P[k]-O)*n).sum(-1)/np.where(np.abs(den)<1e-6,1e-6,den); a,b,*_=p.coords(O+t[:,None]*e,f0); return np.abs(a-u),np.abs(b-v)
        (a,b),(c,d)=viz(1,0),viz(0,1); Q=P[k]
        if p.R is not p.R0 or p.c is not p.c0: Q=(Q-p.c)@p.R@p.R0.T+p.c0
        z=np.where(Q[:,2]>.05,Q[:,2],np.nan)
        with np.errstate(invalid='ignore'): px=np.nan_to_num(np.floor(s.cx+Q[:,0]*s.f/z+1e-7),nan=-9999).clip(-9999,9999).astype(int); py=np.nan_to_num(np.floor(s.hz-(Q[:,1]-s.olho)*s.f/z+1e-7),nan=-9999).clip(-9999,9999).astype(int)
        return dict(u=u,v=v,w=w,h=h,fu=np.maximum(a,c),fv=np.maximum(b,d),x=Q[:,0],y=Q[:,1],z=Q[:,2],face=np.array(LADOS)[f0] if p.tipo=='caixa' else np.array(['lado','lado','base','topo'])[f0],px_=px,py_=py,dentro=fl)
    def _projeto(s):
        """Os pontos de cada peça vistos da câmera original: ancoram as texturas que usam px/py (só na primeira vez)."""
        if s._proj is None:
            guarda=[(p,p.c,p.R,p.some,p.est) for p in s.pecas]
            for p in s.pecas: p.c,p.R,p.some,p.est=p.c0,p.R0,False,{}
            cam=s.cam0; O=cam.O; s._olho(O); dirs,T,F,I=s._raios(cam,*(formato.ORIGINAL if s._em_pe else (W,H))); P=O+np.where(np.isfinite(T),T,60.)[:,None]*dirs; s._proj={}
            for i in np.unique(I[I>=0]):
                p=s.pecas[i]
                if not p.tex: continue
                k=np.where(I==i)[0]; u,v,n,w,h=p.coords(P[k],F[k]); fl=((n*dirs[k]).sum(-1)>0); n[fl]*=-1; d=s._face(p,k,dirs,O,None,cam.f,P,F,u,v,n,w,h,fl); q=Face(**d,proj=np.ones(len(k),bool),est=p.est,r=np.zeros(len(k),int),dt=np.zeros(len(k)),dn=np.zeros(len(k),int),fixo=np.zeros(len(k))); p.tex(q); p.usa_px=q.usou
                if q.usou: s._proj[id(p)]=d
            for p,c,R,so,e in guarda: p.c,p.R,p.some,p.est=c,R,so,e
        return s._proj
    def _olho(s,O):
        for p in s.pecas:
            if hasattr(p,'olho'): p.olho=O
    def geometria(s,cam=None,estavel=True):
        """Fases 1 e 2: tudo que não depende de personagem nem da força das luzes. O resultado serve para muitos desenhos (ver compoe)."""
        cam=cam or s.abertura; O=cam.O; R=None if not cam.giro and not cam.incl else cam.R; igual=cam.tupla()==s.cam0.tupla()
        if not igual or formato.HORIZONTAL or any(p.c is not p.c0 or p.est for p in s.pecas): s._projeto()
        if 'luzes' not in s.__dict__: s._aplica({})      # um script que chama geometria direto, sem estado: a sala como ela é
        s._olho(O); gordas=[]
        if estavel:      # peça fina demais para um pixel pisca quando a câmera anda: engorda até 1 px
            for p in s.pecas:
                if p.tipo=='cabo': continue
                zc=((p.c-O)@cam.R)[2]
                if zc<.3: continue
                m=.5*zc/cam.f; q=tuple(max(a,m) for a in p.med) if p.tipo=='caixa' else (max(p.med[0],m) if p.med[0]>0 else 0,max(p.med[1],m) if p.med[1]>0 else 0,max(p.med[2],2*m))
                if q!=p.med: gordas.append((p,p.med)); p.med=q
        dirs,T,F,I=s._raios(cam); N=H*W
        P=O+np.where(np.isfinite(T),T,60.)[:,None]*dirs; tom=np.zeros(N); ram=np.zeros(N,int); fixo=np.full(N,np.nan); nor=np.zeros((N,3)); gid=np.full(N,-1); dtx=np.zeros(N); dnx=np.zeros(N,int); rgb=None; letras=[]
        ordem=np.argsort(I,kind='stable'); Io=I[ordem]; vis,ini=np.unique(Io,return_index=True); fim=np.append(ini[1:],N); acesas=[NOMES.index(a) for a in ACESAS if a in NOMES]
        for i,a,b in zip(vis,ini,fim):
            if i<0: continue
            p=s.pecas[i]; k=ordem[a:b]; u,v,n,w,h=p.coords(P[k],F[k])
            fl=((n*dirs[k]).sum(-1)>0); n[fl]*=-1; nor[k]=n; gid[k]=p.grupo*8+F[k]; ram[k]=NOMES.index(p.mat); tom[k]=p.tom
            if p.tex:
                d=s._face(p,k,dirs,O,R,cam.f,P,F,u,v,n,w,h,fl); m=len(k); proj=np.ones(m,bool)
                if s._proj is not None and id(p) in s._proj:      # os pontos do projeto vão junto, só para ancorar min, max e argmin
                    e=s._proj[id(p)]; d={c:np.concatenate([d[c],e[c]]) for c in d}; proj=np.zeros(len(d['u']),bool); proj[m:]=True
                L=len(d['u']); q=Face(**d,proj=proj,est=p.est,r=np.full(L,NOMES.index(p.mat)),dt=np.zeros(L),dn=np.zeros(L,int),fixo=np.full(L,np.nan),letras=[],tela=k); p.tex(q); letras+=q.letras; ram[k]=q.r[:m]; tom[k]+=q.dt[:m]; fixo[k]=q.fixo[:m]; dtx[k]=q.dt[:m]; dnx[k]=q.dn[:m]
                if q.rgb is not None: rgb=np.full((N,3),np.nan) if rgb is None else rgb; rgb[k]=q.rgb[:m]
            if p.est.get('cores'):      # troca de rampa: LED verde que fica vermelho
                g=ram[k].copy()
                for de,para in p.est['cores'].items():
                    if isinstance(para,str): ram[k[g==NOMES.index(de)]]=NOMES.index(para)
                    else: j=k[g==NOMES.index(de)]; ram[j]=NOMES.index(para[0]); fixo[j]=(np.array((0,)+CORTES)+.05)[para[1]]
            lz=p.est.get('luz',1.)*(s.luz if p.mat!='tela' else 1.)
            if lz<.5: j=k[np.isin(ram[k],acesas)]; ram[j]=NOMES.index('cinza'); fixo[j]=.25+.2*lz
        for p,m in gordas: p.med=m
        ok=I>=0; Q=P+nor*2e-3; quem=[p for p in s.pecas if p.sombra and not p.some]; k=np.where(ok)[0]
        cl=np.zeros(N,int); a,C,Rc=_nuvens(Q[k],(k//W//10)*max(40,W//10)+(k%W)//10+I[k]*2000); cl[k]=a
        # luz de cima e da esquerda, com sombra das peças
        nl=np.maximum(0,nor@s.chave); som=np.zeros(N,bool); kl=np.where(ok&(nl>0))[0]; som[kl]=s._oclui(Q[kl],s.chave,s.alcance,quem,(cl[kl],C,Rc))
        # contato: raios curtos em volta da normal; o mesmo leque em todo ponto, para o escuro cair em planos
        base=[(np.cos(a)*r,np.sin(a)*r,np.sqrt(1-r*r)) for r,n in ((.45,5),(.85,9)) for a in np.arange(n)/n*2*np.pi+r]; ao=np.zeros(N)
        def frente(e):
            t1=np.cross(e,np.where(np.abs(e[...,2:3])<.9,np.array([0,0,1.]),np.array([0,1.,0]))); t1/=np.linalg.norm(t1,axis=-1,keepdims=True); return t1,np.cross(e,t1)
        if estavel: pts=k; e=nor[k]; t1,t2=frente(e)
        else:      # como foi aprovado: um leque por normal arredondada (um ponto entre duas normais conta nas duas)
            pts,e=[],[]
            for g in np.unique(np.round(nor[ok],3),axis=0):
                j=np.where(ok&(np.abs(nor-g).max(-1)<6e-4))[0]
                if len(j)>=4: pts.append(j); e.append(np.repeat(g[None],len(j),0))
            pts=np.concatenate(pts); e=np.concatenate(e); t1,t2=frente(e)
        D=np.stack([a*t1+b*t2+c*e for a,b,c in base]); som_ao=np.zeros((len(base),len(pts)),bool); cp=cl[pts]; Qp=Q[pts]; ALC=.42
        for p in quem:
            m=((p.c-C)**2).sum(-1)<(p.raio+Rc+ALC)**2
            if not m.any(): continue
            i=np.where(m[cp])[0]
            if not len(i): continue
            l=np.abs((Qp[i]-p.c)@p.R); j=(l<p.meia+ALC+1e-6).all(-1); i=i[j]
            if len(i): som_ao[:,i]|=p.hit(Qp[i],D[:,i],eps=2e-3)[0]<ALC
        np.add.at(ao,pts,som_ao.sum(0).astype(float))
        cantos=[.05*((d>.004)&(d<.10))+.04*m*((d>.004)&(d<.34)) for d,m in ((P[:,0]-s.esq,0),(s.fundo-P[:,2],0),(P[:,1],0),(s.teto-P[:,1],1))]     # em degraus, para a borda sair limpa
        if s.livre and s.dir<90: cantos.append(.05*((s.dir-P[:,0]>.004)&(s.dir-P[:,0]<.10))) if estavel and not igual else None
        pontos=[]
        for c,fo,ra in s.pontos:
            v=c-P; d=np.linalg.norm(v,axis=-1); pontos.append(np.clip((nor*v).sum(-1)/np.maximum(d,.05)+.15,0,1)*np.clip(1-(d/ra)**2,0,1)**2)
        sol=None
        if s.sol:
            L=np.array(s.sol['dir'],float); L/=np.linalg.norm(L); t=(s.esq-P[:,0])/L[0]; X=P+t[:,None]*L; d=np.zeros(N,bool)
            for z0,y0,z1,y1 in s.sol['panos']: d|=(X[:,2]>z0)&(X[:,2]<z1)&(X[:,1]>y0)&(X[:,1]<y1)
            k=np.where(d&ok&(t>0)&(nor@L>0))[0]; k=k[~s._oclui(Q[k],L,9,quem)]; sol=(L,k)
        # tampo polido: o que ele espelha clareia ou escurece o tom, em planos
        reflexo=[]
        for i in np.unique(I[I>=0]):
            p=s.pecas[i]
            if not p.brilho: continue
            k=np.where((I==i)&(nor[:,1]>.9))[0]
            if not len(k): continue
            d=dirs[k]*np.array([1,-1,1]); tt=np.full(len(k),np.inf); lum=np.full(len(k),.95)
            for b in s.pecas:
                if b is p or b.raio<.09 or b.some: continue   # coisa miúda espelhada vira mancha
                t,f=b.hit(Q[k],d,eps=.01); m=t<tt
                if m.any(): *_,n,_,_=b.coords(Q[k][m]+t[m][:,None]*d[m],f[m]); c=PAL[NOMES.index(b.mat),3].mean(); lum[m]=1. if b.mat=='luz' else c*(s.amb+s.forca*np.maximum(0,n@s.chave))/.5
                tt=np.minimum(t,tt)
            reflexo.append((k,p.brilho*(np.round(lum*6)/6-.40)))
        # poça e piso molhado: a cor do que se reflete, um nível mais escura
        agua=np.zeros(N,bool); seca=np.zeros(N,bool)
        for i in np.unique(I[I>=0]):
            p=s.pecas[i]
            if not p.espelho: continue
            k=np.where((I==i)&(nor[:,1]>.9)&np.isnan(fixo))[0]
            if not len(k): continue
            agua[k]=True; d=dirs[k]*np.array([1,-1,1]); tt=np.full(len(k),np.inf); lv=np.full(len(k),p.espelho-1); rr=np.full(len(k),-1)
            for b in s.pecas:
                if b is p or b.some or b.raio<.12: continue
                t,f=b.hit(Q[k],d,eps=.02); mm=t<tt
                if mm.any(): *_,n,_,_=b.coords(Q[k][mm]+t[mm][:,None]*d[mm],f[mm]); rr[mm]=NOMES.index(b.mat); lv[mm]=np.digitize(s.amb+s.forca*np.maximum(0,n@s.chave)+b.tom,CORTES)-1
                tt=np.minimum(t,tt)
            a=rr>=0; seca[k[~a]]=True; ram[k[a]]=rr[a]; fixo[k[a]]=(np.array((0,)+CORTES)+.05)[np.clip(lv[a],0,5)]
        T2,G=T.reshape(H,W),gid.reshape(H,W)
        # contorno de 1 px: em cima e à esquerda mais claro, embaixo e à direita mais escuro
        def viz(dy,dx): return np.roll(T2,(dy,dx),(0,1)),np.roll(G,(dy,dx),(0,1))
        borda=np.zeros((H,W)); perto=T2*1.012+.02
        for (dy,dx),g in (((1,0),.15),((0,1),.11)):
            t,q=viz(dy,dx); borda=np.maximum(borda,np.where((q!=G)&((t>perto)|((q//8==G//8)&(q>=0))),g,0))
        for (dy,dx),g in (((-1,0),-.13),((0,-1),-.13)):
            t,q=viz(dy,dx); borda=np.where((q!=G)&(q//8!=G//8)&(t>perto)&(borda==0),g,borda)
        borda[0],borda[-1],borda[:,0],borda[:,-1]=0,0,0,0
        fx=fixo.reshape(H,W); chave=G*1000.+ram.reshape(H,W)*37.+np.round(dtx.reshape(H,W),2)*7.13+dnx.reshape(H,W)*1.77+np.round(borda,2)*3.31
        if estavel or s.limpa: chave=chave+np.nan_to_num(fx,nan=-1.)*5.77      # cor fixa separa: o filtro não apaga detalhe desenhado
        viz8=[(dy,dx,np.roll(chave,(dy,dx),(0,1))==chave) for dy in (-1,0,1) for dx in (-1,0,1) if dy or dx]
        return dict(cam=cam,letras=letras,estavel=estavel,P=P,Q=Q,nor=nor,ok=ok,T=T2,I=I,G=G,ram=ram.reshape(H,W),fixo=fx,dn=dnx.reshape(H,W),tom=tom,nl=nl,kl=kl,som=som,ao=.34*ao/len(base),cantos=cantos,pontos=pontos,sol=sol,reflexo=reflexo,borda=borda,viz8=viz8,rgb=rgb,agua=agua.reshape(H,W),so_ceu=seca.reshape(H,W),luzes=s.luzes.copy(),luz=s.luz,luz_sol=s.luz_sol,recs=[s._placa(r,cam) for r in s.recortes if not r.get('some')])
    def _placa(s,r,cam):
        """O recorte visto desta câmera: escala pela distância e canto em pixels."""
        if cam.tupla()==s.cam0.tupla() and abs(r['p'][2]*r['e0']-s.f)<1e-6 and r['e0']>0: X,Y=s.tela(*r['p']); return dict(r,z=r['p'][2],x0=int(round(X-r['ax'])),y0=int(round(Y-r['ay'])))
        X,Y,z=cam.ve(r['p'])
        if z<.25: return dict(r,z=z,x0=9999,y0=9999)
        e=cam.f/z/r['e0']; h=r['m'].shape[0]; passo=max(1/max(h,8),.02); n=round(e/passo) if abs(e-1)>.012 else 0
        if n==0: return dict(r,z=z,x0=int(round(X-r['ax'])),y0=int(round(Y-r['ay'])))
        if n not in r['cache']: r['cache'][n]=r['refaz'](n*passo) if r['refaz'] else (*reescala(r['img'],r['m'],n*passo),(r['ax']*n*passo,r['ay']*n*passo))
        i,m,(ax,ay)=r['cache'][n]; return dict(r,desenho=(i,m),z=z,x0=int(round(X-ax)),y0=int(round(Y-ay)))
    def _lanterna(s,g,q):
        """Quanto a lanterna q (um dos focos de compoe) soma ao tom de cada ponto."""
        P=g['P']; o=np.asarray(q['p'],float); e=np.asarray(q['alvo'],float)-o; e/=np.linalg.norm(e); u=P-o; d=np.maximum(np.linalg.norm(u,axis=-1),.05); co=(u@e)/d; a=np.cos(np.radians(q.get('ang',14))); w=np.where(co>a,1.,np.where(co>np.cos(np.radians(q.get('ang',14)*1.35)),.45,0.)); return q.get('forca',.5)*w*np.clip(-(g['nor']*u).sum(-1)/d*.8+.35,0,1)*np.clip(1-(d/q.get('raio',9.))**2,0,1)*g['ok']
    def compoe(s,g,atores=(),sem=(),focos=(),sombras=()):
        """Fase 3: luz final, sombra dos personagens, níveis, contorno e desenhos. Rápida: é o que muda em cada desenho.
        atores = dicts com img, m, ancora (col, lin), p (x, y, z do chão) e ppm (pixels por metro). focos = lanternas: dicts com p, alvo, ang (graus), forca, raio. sombras = silhuetas
        projetadas, de sombra_.pede. Deixa em g['prof'] a profundidade final e em g['tons'] o tom de cada ponto, com tudo somado, antes de virar cor (e em g['tons_sem_sombra'] sem as projetadas)."""
        cam=g['cam']; N=H*W; P,Q,ok=g['P'],g['Q'],g['ok']; yy,xx=np.mgrid[0:H,0:W]; recs=[r for r in g['recs'] if r['nome'] not in sem]; at=[]
        for a in atores:
            X,Y,z=cam.ve(a['p']); ax,ay=a['ancora']; at.append(dict(a,p=np.asarray(a['p'],float),z=z+a.get('dz',0.),x0=int(round(X-ax)),y0=int(round(Y-ay)),ax=ax,ay=ay,e0=a.get('ppm',cam.f/max(z,.1)),sombra=a.get('sombra',True),nome=a.get('nome','ator')))
        fazem=recs+at; rec=np.zeros(N,bool); kl=g['kl']; rec[kl]=s._oclui_recorte(Q[kl],s.chave,s.alcance,fazem); som=g['som']|(_blur(rec.reshape(H,W)*1.).ravel()>.5)     # tira pixels soltos da sombra dos desenhos
        v=g['luz']; amb=s.amb*(.45+.55*v) if v!=1 else s.amb; forca=s.forca*(.30+.70*v) if v!=1 else s.forca
        luz=amb+forca*g['nl']*np.where(som,.30,1); luz-=g['ao']
        for c in g['cantos'] if not s.limpa else (): luz-=c
        for (c,fo,ra),w,l in zip(s.pontos,g['pontos'],g['luzes']): luz+=fo*w*(l*v) if l*v!=1 else fo*w
        if g['sol'] and g['luz_sol']:
            L,k=g['sol']; k=k[~s._oclui_recorte(Q[k],L,9,fazem)]; luz[k]+=s.sol['forca']*g['luz_sol']
        lanternas=[(q['p'],s._lanterna(g,q)) for q in focos]
        for _,l in lanternas: luz+=l
        if s.luz_fraca:      # lâmpada e lanterna que chegam fracas a um ponto não o mudam: a borda delas seria uma curva grande numa parede lisa
            soma=sum((fo*w*(l*v) for (_,fo,_),w,l in zip(s.pontos,g['pontos'],g['luzes'])),np.zeros(N))+sum((l for _,l in lanternas),np.zeros(N)); luz=np.where((soma>0)&(soma<s.luz_fraca),luz-soma,luz)
        pes=[s.pe] if s.pe is not None and any(r['nome']=='pessoa' for r in recs) else []
        pes+=[a['p'] for a in at if a.get('elipse',True) and a['sombra']]
        for q in pes: chao=np.abs(P[:,1]-q[1])<.03; e=((P[:,0]-q[0]-.03)/.36)**2+((P[:,2]-q[2])/.17)**2; luz[chao&(e<1)]-=.20
        for k,b in g['reflexo']: luz[k]+=b
        if s.limpa:      # o que falta para a luz cheia ou para a sombra cheia, se for pouco, não muda o nível: é daí que vinha a mancha
            cheia=amb+forca*g['nl']*np.where(som,.30,1); luz=np.where(np.abs(luz-cheia)<=LIMPA,cheia,luz)
        if sombras: import sombra_; des=sombra_.escurece(s,g,g['tom']+luz,sombras,lanternas)
        tom=(g['tom']+luz).reshape(H,W); tom=tom+(g['borda'] if g['estavel'] or s.limpa else g['borda']+s.ruido*s.grao); fx=g['fixo']; tom=np.where(np.isnan(fx),tom,fx); g['tons_sem_sombra']=tom
        if sombras: d=des.reshape(H,W); tom=np.where(np.isnan(fx)|(d<=0),tom-d,np.maximum(tom-d,.05)); luz=luz-des
        g['tons']=tom; niv=np.digitize(tom,CORTES)
        # pixel órfão: na mesma face e na mesma textura, o ponto sozinho segue os vizinhos
        for _ in range(3):
            c=np.zeros((6,H,W),np.int8)
            for dy,dx,ig in g['viz8']:
                nv=np.roll(niv,(dy,dx),(0,1))
                for l in range(6): c[l]+=ig&(nv==l)
            seu=np.take_along_axis(c,niv[None],0)[0]; niv=np.where((seu<=3)&(c.max(0)>=4),c.argmax(0),niv)
        niv=np.clip(niv+g['dn'],0,5); img=PAL[g['ram'],niv]
        if g['rgb'] is not None: q=g['rgb'].reshape(H,W,3); k=~np.isnan(q[...,0]); img[k]=(q*np.array([.42,.62,.82,1.])[np.digitize(luz.reshape(H,W),(.16,.30,.42))][...,None])[k]
        if s.ceu is not None:
            fora=~ok.reshape(H,W); d0=s.cam0
            if fora.any(): ox=int(round(np.radians(cam.giro)*cam.f+d0.cx-cam.cx)); oy=int(round(-np.radians(cam.incl)*cam.f+d0.hz-cam.hz)); img[fora]=s.ceu(xx+ox,yy+oy)[fora]
            k=g['so_ceu']      # poça que só vê o céu
            if k.any(): h0=cam.hz+np.tan(np.radians(cam.incl))*cam.f; img[k]=s.ceu(xx+int(round(np.radians(cam.giro)*cam.f+d0.cx-cam.cx)),(d0.hz-(yy-h0)).astype(int))[k]*np.array([.80,.84,.90])
        prof=g['T'].copy()
        for a in sorted(at,key=lambda r:-r['z']):      # reflexo do personagem na poça
            if not g['agua'].any() or not a['sombra']: continue
            M=a['m'][:int(a['ay'])+1][::-1]; I=a['img'][:int(a['ay'])+1][::-1]; y0=a['y0']+int(a['ay']); h,w=M.shape; a0,b0,c0,d0=max(y0,0),min(y0+h,H),max(a['x0'],0),min(a['x0']+w,W)
            if a0>=b0 or c0>=d0: continue
            k=M[a0-y0:b0-y0,c0-a['x0']:d0-a['x0']]&g['agua'][a0:b0,c0:d0]; img[a0:b0,c0:d0][k]=I[a0-y0:b0-y0,c0-a['x0']:d0-a['x0']][k]*np.array([.62,.66,.74])
        for r in sorted(recs+at,key=lambda r:-r['z']):
            I,M=r['desenho'] if 'desenho' in r else (r['img'],r['m']); h,w=M.shape; y0,x0=r['y0'],r['x0']; a,b,c,d=max(y0,0),min(y0+h,H),max(x0,0),min(x0+w,W)
            if a>=b or c>=d or r['z']<.2: continue
            livre=prof[a:b,c:d]>r['z']-.02
            if r.get('apoio') is not None: livre|=(np.abs(P[:,1].reshape(H,W)[a:b,c:d]-r['apoio'])<.02)&(prof[a:b,c:d]==g['T'][a:b,c:d])      # com a câmera inclinada, a superfície em que ele está vem na frente da metade de baixo do desenho
            m=M[a-y0:b-y0,c-x0:d-x0]&livre; img[a:b,c:d][m]=I[a-y0:b-y0,c-x0:d-x0][m]; prof[a:b,c:d][m]=r['z']
        g['prof']=prof; return img
    def render(s,sem=(),cam=None,estado=None,atores=(),estavel=False):
        """Devolve a imagem (H, W, 3). Sem argumentos, na vertical, sai idêntica à aprovada. `sem` esconde recortes: sem=('pessoa',) dá a sala vazia.
        cam = Camera; estado = {nome: ...}; estavel=True liga o que evita piscar com a câmera andando (é como o estúdio usa)."""
        s.ativa(); desfaz=s._aplica(estado or {})
        try: return s.compoe(s.geometria(cam,estavel),atores,sem)
        finally: desfaz()
def _nuvens(P,chave=None):
    """Junta pontos vizinhos em grupos com centro e raio: descarta de uma vez quem está longe de uma peça."""
    if chave is None: q=np.floor(P/.6).astype(int); chave=q[:,0]*1000003+q[:,1]*10007+q[:,2]
    u,cl,n=np.unique(chave,return_inverse=True,return_counts=True); cl=cl.ravel(); C=np.stack([np.bincount(cl,P[:,i]) for i in range(3)],-1)/n[:,None]; r=np.zeros(len(n)); np.maximum.at(r,cl,((P-C[cl])**2).sum(-1)); return cl,C,np.sqrt(r)+1e-6
def _caixa_tela(p,cam,O,R,W=W,H=H):
    """Retângulo da tela (linhas a:b, colunas c:d) onde a peça pode aparecer."""
    q=(p.c+p.cantos()@p.R.T-O)@R; z=q[:,2]
    if z.max()<.02: return 0,0,0,0
    if z.min()<.05: return 0,H,0,W
    X=cam.cx+q[:,0]*cam.f/z; Y=cam.hz-q[:,1]*cam.f/z
    return max(0,int(np.floor(Y.min()))-1),min(H,int(np.ceil(Y.max()))+2),max(0,int(np.floor(X.min()))-1),min(W,int(np.ceil(X.max()))+2)
def dobra(img,m):
    """Dobra um desenho em pixels sem deixar blocos 2x2: a regra EPX arredonda as diagonais."""
    h,w=m.shape; k=(np.round(img*255).astype(np.int64)@np.array([65536,256,1])+1)*m; p=np.pad(k,1); C=p[1:-1,1:-1]; A,B,D,E=p[:-2,1:-1],p[1:-1,2:],p[1:-1,:-2],p[2:,1:-1]
    o=np.empty((h*2,w*2),np.int64); o[::2,::2]=np.where((D==A)&(D!=E)&(A!=B),A,C); o[::2,1::2]=np.where((A==B)&(A!=D)&(B!=E),B,C); o[1::2,::2]=np.where((E==D)&(E!=B)&(D!=A),D,C); o[1::2,1::2]=np.where((B==E)&(B!=A)&(E!=D),E,C)
    n=o>0; v=o-1; return np.stack([v>>16&255,v>>8&255,v&255],-1).astype(np.float32)/255*n[...,None],n
def reescala(img,m,e):
    """Muda o tamanho de um desenho em pixels sem misturar tamanhos de pixel: dobra com EPX e escolhe a cor que mais aparece."""
    h,w=m.shape; H2,W2=max(1,int(round(h*e))),max(1,int(round(w*e))); i,n=img,m
    while n.shape[0]<H2*2: i,n=dobra(i,n)
    a,b=n.shape; k=(np.round(i*255).astype(np.int64)@np.array([65536,256,1])+1)*n; S_=3; ys=np.clip(((np.arange(H2*S_)+.5)*a/(H2*S_)).astype(int),0,a-1); xs=np.clip(((np.arange(W2*S_)+.5)*b/(W2*S_)).astype(int),0,b-1)
    v=k[ys][:,xs].reshape(H2,S_,W2,S_).transpose(0,2,1,3).reshape(H2,W2,S_*S_); q=(v[...,None]==v[...,None,:]).sum(-1); f=np.take_along_axis(v,q.argmax(-1)[...,None],-1)[...,0]; n=f>0; f=f-1
    return np.stack([f>>16&255,f>>8&255,f&255],-1).astype(np.float32)/255*n[...,None],n
def salva(nome,img,zoom=ZOOM): write(nome,img,zoom)

# desenho à mão ---------------------------------------------------------------------------------------------------
class Tela:
    """Folha para recortes: polígonos e pixels em rampas, com o tom da esquerda para a direita, igual ao personagem."""
    def __init__(s,w,h,semente=3): s.w,s.h=w,h; s.img=np.zeros((h,w,3),np.float32); s.m=np.zeros((h,w),bool); n=_blur(np.random.default_rng(semente).random((h,w))); s.n=(n-n.mean())/n.std()
    def dentro(s,pts):
        y,x=np.mgrid[0:s.h,0:s.w]+.5; r=np.zeros((s.h,s.w),bool)
        for (x1,y1),(x2,y2) in zip(pts,pts[1:]+pts[:1]):
            if y1!=y2: r^=((y1>y)!=(y2>y))&(x<(x2-x1)*(y-y1)/(y2-y1)+x1)
        return r
    def poli(s,pts,mat,tom=0.,queda=.5):
        m=s.dentro([tuple(p) for p in pts]); xs=[p[0] for p in pts]; u=(np.arange(s.w)-min(xs))/max(max(xs)-min(xs),1); t=.70-queda*u[None]+tom+s.n*.05
        s.img[m]=PAL[NOMES.index(mat),np.digitize(t,CORTES)][m]; s.m|=m; return m
    def ponto(s,x,y,mat,n):
        x,y=int(x),int(y)
        if 0<=x<s.w and 0<=y<s.h: s.img[y,x]=PAL[NOMES.index(mat),n]; s.m[y,x]=True
    def linha(s,x0,y0,x1,y1,mat,n):
        k=int(max(abs(x1-x0),abs(y1-y0)))+1
        for i in range(k+1): s.ponto(x0+(x1-x0)*i/k,y0+(y1-y0)*i/k,mat,n)
def desenho(linhas,cores):
    """Desenho em texto: uma letra por pixel, '.' vazio. cores = {letra: (rampa, nível)}. Devolve (img, máscara)."""
    l=linhas.strip('\n').split('\n'); w=max(map(len,l)); t=Tela(w,len(l))
    for y,a in enumerate(l):
        for x,c in enumerate(a):
            if c not in ' .': t.ponto(x,y,*cores[c])
    return t.img,t.m
def cidade(cx,horiz,ceu,pred,janelas=('luz',2),semente=5,escala=1.):
    """Vista de cidade no infinito, para S.ceu: ceu = lista de (altura acima do horizonte em px, (rampa, nível)) de baixo para cima."""
    def f(xx,yy):
        xx=np.mod(xx+40,W+60)-40      # a cidade se repete: a câmera pode girar
        img=np.zeros(xx.shape+(3,),np.float32); a=horiz-yy; img[:]=PAL[NOMES.index(ceu[0][1][0]),ceu[0][1][1]]
        fr=np.sin(xx*.35)*1.2+np.sin(xx*.13+2)*2
        for h,(r,n) in ceu[1:]: img[a+fr*.5>h]=PAL[NOMES.index(r),n]
        for cam,(r,n,alt,larg) in enumerate(pred):
            x=-40
            while x<W+20:
                l=int(larg*(.7+.8*acaso(semente,cam,x))); t=int(alt*(.55+.75*acaso(semente,cam,x,'h'))); m=(xx>=x)&(xx<x+l)&(a<t); img[m]=PAL[NOMES.index(r),n]
                img[m&(xx==x)]=PAL[NOMES.index(r),min(5,n+1)]
                jan=m&(xx>x+0)&(xx<x+l-1)&((xx-x)%2==1)&(yy%3==1)&(a<t-1)&(acaso_v(xx,yy,semente+cam)>.62); img[jan]=PAL[NOMES.index(janelas[0]),janelas[1] if cam else 0]
                x+=l+int(2*acaso(semente,cam,x,'g'))
        return img
    return f

# o que já existe pronto; cada arquivo usa o que está acima, por isso entra no fim
from acervo.objetos.basicos import _folhas,cadeira,caneca,estante,janela_esq,luminaria,mesa,painel,planta,porta,tapete,vaso
