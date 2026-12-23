"""O corpo visto de cima (vista='cima'), para a câmera que olha o chão. O esqueleto é o mesmo das outras vistas, então toda ação serve;
só o tronco e a cabeça têm desenho próprio, porque as peças de frente e de lado não existem deste ponto de vista.

A direção para onde a pessoa olha é livre: girar=0 olha para baixo na tela, 90 para a esquerda, 180 para cima, -90 para a direita.
O desenho é feito para a câmera com incl perto de -60 e serve de -45 a -80.
"""
import numpy as np
from math import sin,cos,radians
from gente_tela import RAMPA,hexs,X0,Y0
from gente_corpo import Esq,CX,CHAO,_ry,_rx,braco,perna
from gente_cabeca import CABELO,META
FI=60.; _S,_C=sin(radians(FI)),cos(radians(FI))
class Cima(Esq):
    def tela(s,p):
        """Ponto do corpo na tela e quanto ele está perto da câmera."""
        t=radians(s.teta); l,y,f=p; x=l*cos(t)-f*sin(t); z=l*sin(t)+f*cos(t); return np.array([CX+s.esp*x,CHAO-y*_C+z*_S]),y*_S+z*_C
def _casco(T,E,pts,r,sh=0.,sombra=.14): T.casco([E.tela(p)[0] for p in pts],r,sh,sombra=sombra,anc=tuple(np.round(E.tela(E.M)[0]-(44,60))))
def tronco(T,E):
    c=E.c; k=c['kind']; om=c.get('ombro',14.7); lg=c.get('larg',1.); esc=1. if E.k>.7 else .74; top=c['top']; baixo=c.get('baixo'); h=E.tr
    alto=lambda l,y,f: E.N+E.R1(np.array([l,y,f],float)); pe=lambda l,y,f: E.Q+E.R0(np.array([l,y,f],float)); q=11.*lg*esc; p=6.6*lg*esc
    pano='white' if k=='open' else 'grey' if k=='vest' else top
    if k in ('vestido','capa','capinha','avental'):      # a barra acompanha os joelhos
        J=[E.pn[L][1] for L in 'ed']; b=[v+_ry((s*5*esc,-3*esc,f*4*esc),E.g) for v in J for s in(-1,1) for f in(-1,1)]; _casco(T,E,b+[pe(s*q,4,f*p) for s in(-1,1) for f in(-1,1)],top if k!='avental' else baixo,.10)
    else: _casco(T,E,[pe(s*q*.92,y,f*p*.9) for s in(-1,1) for f in(-1,1) for y in(-4,5)],c['pants'],.12)
    corpo=[pe(s*q,y,f*p) for s in(-1,1) for f in(-1,1) for y in(1,12)]+[alto(s*om*.98,-6*esc,f*4.4*esc) for s in(-1,1) for f in(-1,1)]+[alto(s*om*.55,-1.6*esc,f*5*esc) for s in(-1,1) for f in(-1,1)]+[alto(s*9*esc,-13*esc,f*7.6*esc) for s in(-1,1) for f in(-1,1)]
    _casco(T,E,corpo,pano,.0)
    frente=lambda l0,l1,y0,y1,r,sh=.0: _casco(T,E,[alto(l,y,8.1*esc if y<-9 else 5.6*esc) for l in(l0,l1) for y in(y0,y1)]+[alto(l,y1,4*esc) for l in(l0,l1)],r,sh,0) if _de_frente(E) else None
    if k=='open': frente(-4.4,4.4,-20,-2,'black',.02)
    if k in('vest','jacket'): frente(-3.6,3.6,-20,-2,'black' if k=='vest' else 'navy',.02)
    if baixo and k in('colete','avental','macacao','capa','vestido'):
        if k=='colete': _casco(T,E,[alto(s*l*esc,y*esc,f*5.2*esc) for s in(-1,1) for l,y in((5,-1.4),(11,-6),(11,-24)) for f in(-1,1)],baixo,.03,.10); frente(-2.2,2.2,-20,-2,top,-.08)
        else: frente(-7,7,-24,-9,baixo,.03)
        for s_ in((-1,1) if k in('avental','macacao') else ()): T.tubo([E.tela(alto(s_*6*esc,-9*esc,7.6*esc))[0],E.tela(alto(s_*6.4*esc,-.8*esc,0))[0],E.tela(alto(s_*4*esc,-9*esc,-6*esc))[0]],[(0,1.2),(2,1.2)],baixo,.0)
    if k=='suspensorio': [T.tubo([E.tela(alto(s_*5.4,-16,8))[0],E.tela(alto(s_*6.4,-.8,0))[0],E.tela(alto(s_*4,-14,-7))[0]],[(0,1.),(2,1.)],'shoe',-.05) for s_ in(-1,1)]
    # gola e pescoço
    r=[alto(5.6*esc*cos(a),-.4,5.2*esc*sin(a)) for a in np.linspace(0,6.283,12,False)]
    if k not in('hood','capa','capinha'): _casco(T,E,r,c['skin'],.24)
    else: _casco(T,E,[alto(9.4*esc*cos(a),-1.4,8.4*esc*sin(a)-2.) for a in np.linspace(0,6.283,14,False)],top,-.14)
def _de_frente(E): return E.tela(E.N+E.R1((0,-12,8.)))[1]>E.tela(E.N+E.R1((0,-12,-8.)))[1]
def cabeca(T,E,quem,c,P,piscar=False,expr='neutro',boca=0):
    """Uma esfera um pouco comprida, pintada ponto a ponto: o que é rosto, cabelo ou chapéu sai da direção de cada ponto na cabeça."""
    ergue=P.get('rosto_cima',0.)*float(np.clip((cos(radians(E.teta))-.3)/.25,0,1))      # de costas para o alto da tela não há rosto a mostrar
    esc=1. if E.k>.7 else .93; a=(P['inc']+P['cur'])*.55+P['cabv']*13+P['pesc']*.6-ERGUE*ergue; g=E.g; R=lambda v:_ry(_rx(v,a),g); meta=META[c.get('cabeca',quem)]
    C=E.N+E.R1((0,2,0))+_ry(_rx((0,12.6*esc,.8),(P['inc']+P['cur'])*.8+P['pesc']),g); t=radians(E.teta); X=np.array([cos(t),0,-sin(t)]); Zd=np.array([sin(t),0,cos(t)]); V=np.array([0,_S,0])+Zd*_C; U=np.array([0,_C,0])-Zd*_S      # direita, para a câmera e alto da tela, no corpo
    B=np.stack([R(v) for v in np.eye(3)]); r=np.array([9.1,11.2,10.2])*esc      # eixos da cabeça (lado, alto, frente) e raios
    (cx,cy),_=E.tela(C); k=T.E; h=int(15*k)+2; x0,y0=int((cx-X0)*k)-h,int((cy-Y0)*k)-h; j,i=np.mgrid[0:2*h+1,0:2*h+1]; u=((i+x0+.5)/k+X0-cx)*E.esp; v=-((j+y0+.5)/k+Y0-cy)
    A=B/r[:,None]; o=A@(X[:,None,None]*u+U[:,None,None]*v).reshape(3,-1); d=A@V; aa=d@d; bb=d@o; cc=(o*o).sum(0)-1; D=bb*bb-aa*cc; m=D>0; w=(-bb+np.sqrt(np.maximum(D,0)))/aa; n=(o+d[:,None]*w).reshape(3,*u.shape); m=m.reshape(u.shape); L,Y,F=n
    luz=(n[0]*(B@X)[0]*0)+0; N=np.tensordot(B.T/r,n*1.,axes=(1,0)); N/=np.maximum(np.linalg.norm(N,axis=0),1e-6); sx=np.tensordot(X,N,(0,0))*E.esp; sy=np.tensordot(U,N,(0,0)); sv=np.tensordot(V,N,(0,0)); luz=.50*sv-.42*sx+.30*sy
    S=RAMPA[c['skin']]; hc=CABELO[c['hair']]; pal=np.stack([hexs(hc[q])[0] for q in('h','H','y')]); img=np.zeros((*m.shape,3),np.float32); T4=lambda R_,cort:R_[np.digitize(luz,cort)]
    from rosto_gente import GENTE
    ro=GENTE.get(quem,{}); careca=ro.get('cabelo')=='careca'; pele=T4(np.stack([S[1],S[2],S[3]*.6+S[2]*.4,S[3],S[4]*.5+S[3]*.5]),(-.05,.16,.34,.72)); img[:]=pele
    risco=np.sin(np.arctan2(L+.12,F+.35)*9+3*np.hypot(L,F+.3)*2.2)>.55      # mechas que saem do redemoinho
    pelo=np.clip(np.digitize(luz+.10*risco,(.20,.56)),0,2); hair=(F<.42+.30*np.clip(Y,0,1))|(Y>.66); hair&=~((Y<-.35)&(F>-.35)); fio=pal[np.where(risco&(pelo>0),pelo-1,pelo)]
    if not careca: img[hair]=fio[hair]
    if ro.get('barba') and ro['barba'] not in('mosca',): b=(Y<-.38)&(F>.1)&~hair; img[b]=(pal[np.clip(np.digitize(luz,(.05,.4)),0,2)]*.92)[b]
    pano=c.get('lenco') or c.get('chapeu') or c.get('cap') or c.get('boneramp') or (c['top'] if c.get('bone') else None)
    if pano:
        q=RAMPA[pano]; p=T4(q,(-.02,.18,.36,.74)); z=(Y>.30-.12*F) if not c.get('cap') else (F<.55)|(Y>.5); img[z]=p[z]; costura=z&(np.abs(L)<.05)&(Y>.2); img[costura]=q[1]
    if P.get('capacete'): q=RAMPA['white']; z=Y>.12; img[z]=T4(q,(-.02,.18,.36,.74))[z]; z&=np.abs(L)<.12; img[z]=q[2]
    # orelhas e nariz por baixo e por cima da esfera; aba do boné
    def ponto(p): return E.tela(C+R(np.array(p,float)*r))
    for s_ in(-1,1):
        q,z=ponto((s_*1.05,-.05,0)); 
        if not (c.get('cap') or c.get('lenco')): T.casco([q+np.array([a_,b_])*esc for a_,b_ in((-1.6,-2),(1.6,-2),(1.8,1.2),(0,2.4),(-1.8,1.2))],c['skin'],.12 if s_*E.esp<0 else .3)
    vis=pano if (c.get('bone') or c.get('boneramp')) else None
    aba=[ponto(v)[0] for v in((-.8,.22,.62),(.8,.22,.62),(.72,.10,1.35),(.3,.06,1.62),(-.3,.06,1.62),(-.72,.10,1.35))] if vis else None
    atras=E.tela(C+R(np.array([0,.1,1.4])*r))[1]<E.tela(C)[1]
    if vis and atras: T.casco(aba,vis,.1)
    J,I=np.where(m); J2,I2=J+y0,I+x0; ok=(J2>=0)&(J2<T.h)&(I2>=0)&(I2<T.w); J,I,J2,I2=J[ok],I[ok],J2[ok],I2[ok]
    # sombra de contato da cabeça sobre os ombros
    z=np.zeros((T.h,T.w),bool); z[J2,I2]=True; q=np.zeros_like(z); a_=max(1,int(round(1.5*k))); q[a_:,:]|=z[:-a_]; q[:,a_:]|=z[:,:-a_]; q&=~z&T.m; T.t[q]-=.22; T._recolore((slice(0,T.h),slice(0,T.w)),q)
    T.img[J2,I2]=img[J,I]; T.m[J2,I2]=True; T.r[J2,I2]=-1
    if vis and not atras: T.casco(aba,vis,-.06,sombra=.2)
    esc_=hexs('#120C10')[0]
    if ergue>.5 and _ve(E,C,R,(0,-.05,1.)): _rosto(T,E,C,R,r,c,S,pal,ro,careca,piscar,expr,boca)
    elif _ve(E,C,R,(0,-.05,1.)):
        for s_ in(-1,1):
            q,z=ponto((s_*.40,.02,.92)); 
            if _ve(E,C,R,(s_*.40,.02,.92)): T.risca([q-np.array([.9,0]),q+np.array([.9,0])],esc_ if not piscar else S[1]); s2,_=ponto((s_*.42,.24,.90)); T.risca([s2-np.array([1.6,0]),s2+np.array([1.6,0])],pal[0] if not careca else pal[1])
        q,_=ponto((0,-.12,1.12)); T.casco([q+np.array([a_,b_]) for a_,b_ in((-1.3,-2.),(1.1,-2.),(1.7,1.),(0,1.9),(-1.6,1.))],c['skin'],-.04)
    if ro.get('oculos') and _ve(E,C,R,(0,.02,1.)): a_,_=ponto((-.78,.02,.70)); b_,_=ponto((0,.0,1.06)); c_,_=ponto((.78,.02,.70)); T.risca([a_,b_,c_],hexs('#CFC8B0')[0])
    if c.get('flor') and not c.get('sem_flor'): q,_=ponto((.62,.62,.35)); T.casco([q+np.array([a_,b_]) for a_,b_ in((-2.4,0),(0,-2.4),(2.4,0),(0,2.4))],'red',-.12)
    return np.array([cx,cy+10.])
# sobrancelha: quanto a ponta de dentro e a de fora sobem; olho: aberto, meio ou fechado em arco; boca: as pontas (+ = sorriso) e quanto abre
FACE={'neutro':(0,0,1,0,0),'feliz':(.04,.04,1,.10,0),'preocupado':(.14,-.04,1,-.08,0),'surpreso':(.16,.16,2,0,2),'bravo':(-.10,.10,1,-.08,0),'cansado':(.05,-.05,.5,-.04,0),'confiante':(-.02,.06,1,.08,0),
 'desconfiado':(-.08,.08,.5,-.03,0),'rindo':(.08,.08,0,.13,2),'segurando_riso':(.06,.04,0,.07,0),'emocionado':(.14,0,1,.06,0),'faroeste':(-.08,.02,.5,-.03,0),'culpado':(.12,-.05,.5,-.06,0)}
ERGUE=44.      # graus que a cabeça vai para trás com rosto=1: o rosto fica de frente para a câmera que olha o chão
def _rosto(T,E,C,R,r,c,S,pal,ro,careca,piscar,expr,boca):
    """O rosto erguido para a câmera de cima: sobrancelha, olho com íris, nariz e boca, nas mesmas expressões das outras vistas."""
    ponto=lambda *p: E.tela(C+R(np.array(p,float)*r))[0]; escuro=hexs('#120C10')[0]; branco=hexs('#D8D0BC')[0]; iris=hexs(c.get('iris','#3A2218'))[0]; den,fora,olho,canto,abre=FACE[expr]; olho=0 if piscar else olho
    for s in(-1,1):
        x=.40*s
        if not _ve(E,C,R,(x*1.35,.0,.90),.42): continue
        T.risca([ponto(x-.20*s,.30+den,.90),ponto(x+.22*s,.30+fora,.86)],pal[0] if not careca else S[1])
        if olho==0: T.risca([ponto(x-.17*s,.03,.93),ponto(x,.09,.93),ponto(x+.17*s,.03,.90)],escuro); continue
        T.risca([ponto(x-.17*s,.10,.93),ponto(x+.19*s,.10,.90)],escuro); q=ponto(x,.0,.95)
        for k in range(1 if olho<1 else 2): T.risca([q+np.array([-1.5,k]),q+np.array([1.5,k])],branco); T.risca([q+np.array([-.4,k]),q+np.array([.4,k])],iris if k==0 else escuro)
        if olho==2: T.risca([q+np.array([-1.,2]),q+np.array([1.,2])],branco)
    q=ponto(0,-.18,1.10); T.casco([q+np.array([a,b]) for a,b in((-1.2,-2.4),(1.,-2.4),(1.6,.8),(0,1.6),(-1.5,.8))],c['skin'],-.04); T.risca([q+np.array([-1.2,1.6]),q+np.array([1.2,1.6])],S[1])
    y=-.52; h=max(abre,[0,1,2,3][min(int(boca),3)]); L=[ponto(-.30,y+canto,.80),ponto(0,y,.88),ponto(.30,y+canto,.80)]; T.risca(L,escuro if h else S[0])
    for k in range(1,h+1): T.risca([L[0]*.7+L[1]*.3+np.array([0,k]),L[2]*.7+L[1]*.3+np.array([0,k])],hexs('#5A1C20')[0] if k<h else S[1])
def _ve(E,C,R,p,m=.05): n=R(np.array(p,float)); t=radians(E.teta); return n[1]*_S+(n[0]*sin(t)+n[2]*cos(t))*_C>m
def monta_cima(T,quem,c,P,espelho,piscar,expr,objetos=None,boca=0):
    T.lima=True; E=Cima(c,P,P['teta'],espelho); info=dict(E=E,V=None,maos={},vista='cima',espelho=espelho,T=T); ob=objetos or (lambda *a:None); ob('fundo',info)
    z=lambda p:E.tela(p)[1]; meio=z(E.M); L=sorted('ed',key=lambda L:z(E.pn[L][1]))
    baixos=[L_ for L_ in 'ed' if .5*z(E.br[L_][1])+.5*z(E.br[L_][2])<meio-6]
    def poe(L_): x=E.tela(E.br[L_][0])[0][0]; info['maos'][L_]=braco(T,E,L_,float(np.clip(.14+(x-CX)*.011,-.02,.32)))
    for i,L_ in enumerate(L): 
        if z(E.pn[L_][1])<=z(E.Q)+9: perna(T,E,L_,.22 if i==0 else .08)
    for L_ in baixos: poe(L_)
    ob('atras',info); tronco(T,E); ob('corpo',info)
    for L_ in L:
        if z(E.pn[L_][1])>z(E.Q)+9: perna(T,E,L_,.05)      # sentado: as coxas passam por cima do quadril
    alto=[L_ for L_ in 'ed' if L_ not in baixos]; cab=z(E.N+E.R1((0,14,0)))
    for L_ in sorted(alto,key=lambda q:z(E.br[q][2])):
        if z(E.br[L_][2])<cab: poe(L_)
    info['cabeca']=cabeca(T,E,quem,c,P,piscar,expr,boca); ob('cabeca',info)
    for L_ in alto:
        if L_ not in info['maos']: poe(L_)
    ob('frente',info); return info
