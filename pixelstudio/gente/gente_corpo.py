"""Corpo articulado. O esqueleto é 3D e a roupa é desenhada em 2D (polígonos e tubos de gente_tela), então a mesma pose serve às quatro vistas.

Eixos do corpo: l = lado (positivo para o lado 'dir'), y = altura, f = frente. 'esq' e 'dir' são os lados vistos na vista de frente sem espelho
e continuam sendo os mesmos braços em qualquer vista. Unidade = 1 px da escala 1 (63 por metro).
"""
import numpy as np
from math import sin,cos,radians,degrees,hypot,acos,atan2,sqrt,pi
from gente_tela import Tela,RAMPA,hexs,X0,Y0
from gente_cabeca import desenha_cabeca,META
from gente_veste import ESTAMPA,CORTE,DE_FABRICA,no_corpo
CX,CHAO=44.5,128.
TETA={'frente':20.,'lado':82.,'3q_costas':140.,'costas':180.}
BRACO=(16.2,15.4); PERNA=(25.,24.2); PE=8.; TRONCO=35.; QUADRIL=57.
INK=hexs('#4A4A4C')[0]; VERM=RAMPA['red'][3]
# pose base: em pé, braços soltos -----------------------------------------------------------------------------------
BASE=dict(q=(0,0,0),gir=0.,inc=1.5,cur=0.,rol=0.,tor=0.,pe=(-7.2,0,0),pd=(6.6,0,-1.),pea=0.,pda=0.,abe=28.,abd=6.,je=0.,jd=0.,
 me=(-17.2,-37.5,2.5),md=(17.2,-37.5,2.5),Me=(-17,50,3),Md=(17,50,3),we=0.,wd=0.,ce=(-.55,-.1,-1.),cd=(.55,-.1,-1.),he='solta',hd='solta',ve=None,vd=None,fe=0,fd=0,qy=None,pol=(0.,1.),pole=None,pold=None,
 cab=(0,0),cabi=0.,cabv=0,vista_cab=None,esp_cab=None,mecha=0,omb=(0.,0.),olh=None,exp=None,bo=None,pi=None,pesc=0.,ordem=None,obj=None)
def _rx(v,a):
    """Inclina para a frente (y para f) em graus."""
    l,y,f=v; c,s=cos(radians(a)),sin(radians(a)); return np.array([l,y*c-f*s,y*s+f*c])
def _ry(v,a):
    """Gira em torno do eixo vertical: positivo leva a frente para o lado 'esq'."""
    l,y,f=v; c,s=cos(radians(a)),sin(radians(a)); return np.array([l*c-f*s,y,l*s+f*c])
def _rz(v,a):
    l,y,f=v; c,s=cos(radians(a)),sin(radians(a)); return np.array([l*c+y*s,-l*s+y*c,f])
def entre(a,b,u):
    """A direção no caminho de a para b, girando."""
    c=float(np.clip(a@b,-1,1)); g=acos(c); return b if g<1e-3 else (np.sin((1-u)*g)*a+np.sin(u*g)*b)/np.sin(g) if g<3.1 else (b if u>=.5 else a)
def ik(A,B,la,lb,polo):
    """Duas barras de A até B dobrando para o lado do polo. Devolve (junta, ponta) com a ponta no alcance."""
    A,B=np.asarray(A,float),np.asarray(B,float); d=B-A; n=np.linalg.norm(d); n=max(n,1e-6); e=d/n; mx=(la+lb)*.999; mn=abs(la-lb)+1.; m=min(max(n,mn),mx); B=A+e*m
    p=np.asarray(polo,float); p=p-e*(p@e); q=np.linalg.norm(p); p=p/q if q>1e-6 else np.array([0,0,1.])-e*e[2]
    c=(la*la+m*m-lb*lb)/(2*la*m); return A+e*la*c+p*la*sqrt(max(0,1-c*c)),B
class Esq:
    """Resolve a pose em pontos 3D e depois em pontos da tela."""
    def __init__(s,c,P,teta,esp):
        s.c=c; s.P=P; s.esp=-1. if esp else 1.; k=c.get('alt',1.); s.k=k; om=c.get('ombro',14.7); qd=5.7*c.get('quadril',1.)*c.get('larg',1.)**.5; s.teta=teta
        s.lt=PERNA[0]*k,PERNA[1]*k; s.lb=BRACO[0]*(k*.6+.4 if k>.7 else k),BRACO[1]*(k*.6+.4 if k>.7 else k); s.tr=TRONCO*(k*.8+.2 if k>.7 else k*1.02); s.pe_h=PE*(1 if k>.7 else .72)
        s.fp=(1. if k>.7 else .62)*(.93 if k<.9 else 1.)
        Q=np.array([P['q'][0],(s.lt[0]+s.lt[1]+s.pe_h)*.996+P['q'][1],P['q'][2]],float)
        if P['qy'] is not None: Q[1]=P['qy']
        s.Q=Q; g=P['gir']; s.g=g
        R0=lambda v,a=P['inc'],t=g: _ry(_rx(_rz(v,P['rol']),a),t)
        R1=lambda v: _ry(_rx(_rz(_ry(v,P['tor']),P['rol']),P['inc']+P['cur']),g)
        s.R0,s.R1=R0,R1; M=Q+R0((0,s.tr*.5,0)); N=M+R1((0,s.tr*.5,0)); s.M,s.N=M,N
        s.qe,s.qd=[Q+_ry(_rz((a*qd,0,0),P['rol']*.5),g) for a in(-1,1)]
        s.oe=N+R1((-om,-7.5*s.tr/TRONCO+P['omb'][0],0)); s.od=N+R1((om,-7.5*s.tr/TRONCO+P['omb'][1],0))
        s.br={}
        for L,sg,O in(('e',-1,s.oe),('d',1,s.od)):
            esc=(s.lb[0]+s.lb[1])/(BRACO[0]+BRACO[1]); mv=np.array(P['m'+L],float); base=np.array([sg*14.7,-7.5,0.]); mv=np.array([sg*om,-7.5*s.tr/TRONCO,0])+(mv-base)*esc
            alvo=(N+R1(mv))*(1-P['w'+L])+np.array(P['M'+L],float)*P['w'+L]
            v=alvo-O; sobe=max(0.,v[1]/(np.linalg.norm(v)+1e-6)); O2=O+np.array([-sg*1.5*sobe,3.5*sobe,0])
            if P.get('folga'): v=alvo-O2; n=np.linalg.norm(v); alvo=O2+v*min(1.,P['folga']*(s.lb[0]+s.lb[1])/max(n,1e-6))      # o cotovelo guarda uma dobra: a mão para antes do braço esticar
            C,H=ik(O2,alvo,*s.lb,R1(P['c'+L]))
            if P.get('rumos'): a,b=P['rumos'][L]; C=O2+R1(a)*s.lb[0]; H=C+R1(b)*s.lb[1]      # braço e antebraço dados pelo rumo no tronco: ver gente.passa
            s.br[L]=(O2,C,H)
        s.pn={}
        for L,sg,Qj in(('e',-1,s.qe),('d',1,s.qd)):
            p=np.array(P['p'+L],float); a=P['p'+L+'a']; out=P['ab'+L]*(-sg); dirf=_ry((0,0,1),out+g); fp=s.fp
            hh=s.pe_h
            if a>=0: piv=p+dirf*9*fp; T=piv+_rot(np.array([-9*fp,hh]),-a)@_B(dirf)
            else: piv=p-dirf*4*fp; T=piv+_rot(np.array([4*fp,hh]),-a)@_B(dirf)
            pl=P['pol'+L] or P['pol']; polo=_ry((sg*(.10+P['j'+L]),pl[0],pl[1]),g+out*.4); K,T2=ik(Qj,T,*s.lt,polo); s.pn[L]=(Qj,K,T2,T2-T+piv,a,dirf)
    def tela(s,p):
        t=radians(s.teta); l,y,f=p; x=l*cos(t)-f*sin(t); z=l*sin(t)+f*cos(t); k=.33*max(-.1,1-y/103.)
        return np.array([CX+s.esp*x,CHAO-y+z*k]),z
def _rot(v,a): c,s=cos(radians(a)),sin(radians(a)); return np.array([v[0]*c-v[1]*s,v[0]*s+v[1]*c])
def _B(d): return np.array([d,[0,1,0]],float)
# mãos --------------------------------------------------------------------------------------------------------------
def mao(T,E,p2,p1,kind,pele,shade,ang=None,ini=-1.2,m=1.):
    """Mão a partir do pulso p2, na direção do antebraço (p1->p2) ou no ângulo de tela dado."""
    d=p2-p1; n=np.linalg.norm(d); d=d/n if n>1.5 else np.array([0,1.]); 
    if ang is not None: d=np.array([cos(radians(ang)),sin(radians(ang))])
    S=RAMPA[pele]; nrm=np.array([-d[1],d[0]]); q=lambda a,b: p2+d*a*m+nrm*b*m
    dedo=lambda pts,c=1: T.risca([tuple(v) for v in pts],S[c],novo=False)
    if kind=='solta':
        T.tubo([q(ini,0),q(5.4,0)],[(0,2.35*m),(.45,2.75*m),(1,2.05*m)],pele,shade-.02,sombra=.10); dedo([q(3.6,.9),q(6.6,.7)]); return q(5,0)
    if kind in('punho','segura'):
        T.tubo([q(-.6,0),q(3.0,0)],[(0,2.7*m),(1,2.9*m)],pele,shade-.04,sombra=.16); dedo([q(1.6,-1.2),q(5.2,-1.2)]); dedo([q(1.8,1.),q(5.4,1.)]); return q(2.6,0)
    if kind=='aponta':
        T.tubo([q(-.6,0),q(2.4,0)],[(0,2.6*m),(1,2.6*m)],pele,shade-.04,sombra=.14); T.tubo([q(2.6,-1.1),q(8.6,-1.1)],[(0,1.05*m),(1,.8*m)],pele,shade-.10); dedo([q(2.,.9),q(4.6,1.2)]); return q(7,0)
    if kind=='aberta':
        T.tubo([q(-.8,0),q(3.2,0)],[(0,2.4*m),(1,2.9*m)],pele,shade-.06,sombra=.12)
        for b,L_,o in((-2.1,7.0,-.7),(-.5,8.2,-.15),(1.1,7.8,.35),(2.4,6.4,.9)): T.tubo([q(3.0,b*.95),q(L_,b+o)],[(0,.80*m),(1,.66*m)],pele,shade-.04+.05*(b>0))
        T.tubo([q(.8,-2.2),q(3.6,-4.4)],[(0,.95*m),(1,.75*m)],pele,shade-.02); return q(4,0)
    if kind=='plana':
        T.tubo([q(-1,0),q(5.8,0)],[(0,2.2*m),(.5,2.5*m),(1,1.7*m)],pele,shade-.06,sombra=.14); dedo([q(4.,.2),q(6.8,.2)]); return q(4,0)
    if kind=='digita':
        T.tubo([q(-1,0),q(3.4,0)],[(0,2.3*m),(1,2.7*m)],pele,shade-.06,sombra=.12); b=q(3.6,0)
        for o in(-1.7,.1,1.8): T.tubo([b+nrm*o*m,b+nrm*o*m+np.array([d[0]*1.2,2.6])*m],[(0,.8*m),(1,.7*m)],pele,shade)
        return q(4,0)
def dedos_na_borda(T,E,y,f,pele):
    """Quatro dedos dobrados na borda de lá de uma coisa que a pessoa abraça, vista de lado: y e f = altura e distância à frente, em px do corpo."""
    k=E.fp; p=lambda a,b: E.tela(np.array([0.,y+b*k,f+a*k]))[0]      # a mão tem o tamanho da pessoa
    for i,(b,l) in enumerate(((3.4,3.6),(1.2,4.6),(-1.,4.4),(-3.2,3.2))): T.tubo([p(.9,b),p(-l,b-.5)],[(0,1.25*k),(1,.95*k)],pele,.02+.05*i,sombra=.16)
    return p(-2,0)
# braço ---------------------------------------------------------------------------------------------------------------
def braco(T,E,L,shade,parte='tudo'):
    f=CORTE.get(E.c['kind'],{}).get('braco'); return f(_braco,T,E,L,shade,parte) if f else _braco(T,E,L,shade,parte)
def _braco(T,E,L,shade,parte='tudo'):
    c=E.c; P=E.P; O,C,H=E.br[L]; (o2,zo),(c2,zc),(h2,zh)=map(E.tela,(O,C,H)); g=c.get('membro',1.); pele=c['skin']; top=c['manga'] if c.get('manga') else c['top']
    v1,v2=C-O,H-C; flex=degrees(acos(np.clip(v1@v2/(np.linalg.norm(v1)*np.linalg.norm(v2)),-1,1))); fx=min(1.,flex/95.); longa=c['sleeve']=='long'
    if c['kind']=='vest' : top='black'
    J=[o2,c2,h2]; an=(round(o2[0]-31),round(o2[1]-46)); esc=1. if E.k>.7 else .72
    pv,ph=c.get('tat'),[]
    if pv=='lotus' and L=='d': ph=[(1.05,.2,INK),(1.1,.45,INK),(1.05,.7,INK),(1.22,.25,INK),(1.3,.5,INK),(1.37,.75,INK),(1.22,.8,INK),(1.45,.3,INK),(1.55,.6,INK),(1.63,.45,INK)]
    if pv=='lotus_b' : ph=[(1.05+.09*i,.2+.6*((i*37)%10)/10,INK) for i in range(8)]
    if pv=='pixel' and L=='e': ph=[(1.05,.3,INK),(1.15,.5,INK),(1.2,.2,INK),(1.3,.55,INK),(1.42,.35,INK),(1.5,.6,INK)]
    faixa=[]
    if c.get('tat')=='lotus' and L=='d': faixa=[(1.9,2.,lambda U: np.where((np.abs(U-.5)<.2)[:,None],RAMPA['shoe'][1],hexs('#A9A595')[0]))]
    ab=dict(flex=fx,anc=an,sombra=.16)
    if longa:
        T.tubo(J,[(0,5.3*g*esc),(.5,5.0*g*esc),(1,4.4*g*esc),(1.5,4.0*g*esc),(2,3.25*g*esc)],top,shade,reto=(False,True),dobras=[(.62,.45,1.,2.,.22),(1.30,.1,.75,-1.6,.26),(1.72,.2,.9,1.4,.20)],faixa=[] ,**ab)
        if c.get('xadrez') and c['kind']=='suspensorio': _xadrez_tubo(T,J,g,c)
        hx=hy=0
    else:
        T.tubo(J,[(0,3.4*g*esc),(.8,3.2*g*esc),(1.0,3.2*g*esc),(1.25,3.35*g*esc),(1.6,2.8*g*esc),(2,2.2*g*esc)],pele,shade-.02,s0=.35,pontos=ph,faixa=faixa,reto=(True,False),dobras=[(1.35,.35,.8,1.5,.12)],**ab)
        fim=.78 if c['kind'] not in('avental',) else .98; tr=[]
        T.tubo(J,[(0,5.4*g*esc),(.4,5.2*g*esc),(.8,4.7*g*esc),(1.,4.5*g*esc)],top,shade,s1=fim,reto=(False,True),dobras=[(.55,.4,1.,1.8,.24)],anc=an,sombra=.16,
               faixa=[(fim-.055,fim,lambda U: np.where((U<.55)[:,None],RAMPA['red'][2],RAMPA['red'][1]))] if c['kind']=='polo' else [])
    if c.get('_mao'): c['_mao'](L,h2,c2,E)
    kind=P['h'+('e' if L=='e' else 'd')]; ang=P['v'+L]
    if ang is not None and E.esp<0: ang=180-ang
    s2=shade+(.0 if longa else .02); mm=g**.5*(1. if E.k>.7 else .72)
    pt=mao(T,E,h2,c2,kind,pele,s2,ang,ini=1.4 if longa else -1.2,m=mm)
    if longa: # punho por cima do pulso
        n=np.linalg.norm(h2-c2)
        if n>3: d=(h2-c2)/n; T.tubo([h2-d*2.6,h2+d*.6],[(0,3.3*g*esc),(1,3.35*g*esc)],top,shade-.05,reto=(True,True),anc=an)
    if c['top'] in ESTAMPA and top==c['top']+'_m': no_corpo(T,c['top'],top,o2+np.array([2 if L=='e' else 5,1]),E.esp,c['top'])
    return pt
def _xadrez_tubo(T,J,g,c): pass
def shade_x(E,p):
    """Quanto mais à direita da tela, mais na sombra (o mesmo que o desenho aprovado: -0,02 à esquerda, 0,34 à direita)."""
    x,z=E.tela(p); return float(np.clip(.16+(x[0]-CX-(E.tela(E.N)[0][0]-CX))*.0125,-.02,.34)) 
# pernas e pés ----------------------------------------------------------------------------------------------------------
def perna(T,E,L,shade):
    f=CORTE.get(E.c['kind'],{}).get('perna'); return f(_perna,T,E,L,shade) if f else _perna(T,E,L,shade)
def _perna(T,E,L,shade):
    c=E.c; g=c.get('membro',1.)**.8; Q,K,A,piv,a,dirf=E.pn[L]; pts=[E.tela(p)[0] for p in(Q,K,A)]; esc=1. if E.k>.7 else .74
    v1,v2=K-Q,A-K; flex=degrees(acos(np.clip(v1@v2/(np.linalg.norm(v1)*np.linalg.norm(v2)),-1,1))); fx=min(1.,flex/100.); an=(round(pts[1][0]-39),round(pts[1][1]-97))
    pe(T,E,L,shade*.5)
    nua=c['kind']=='vestido'; r=c['pants'] if not nua else c['skin']
    if nua: w=[(0,5.6),(.7,4.6),(1,3.9),(1.35,4.0),(1.8,2.9),(2,2.7)]; db=[]
    else: w=[(0,6.7),(.5,6.2),(1,5.5),(1.3,5.2),(1.75,4.5),(2.06,4.5)]; db=[(.90,.15,.7,2.,.24),(1.02,.2,.85,-1.2,.20),(1.72,.1,.7,1.2,.24),(1.86,.05,.8,.6,.22),(.25,.4,.8,-3.,.2)]
    if c['kind'] in('macacao','moletom'): w=[(s,v*1.08) for s,v in w]
    if c['shoe']=='petroleo': db=db[:2]
    m,cx=T.tubo(pts,[(s,v*g*esc) for s,v in w],r,shade,reto=(False,False) if nua else (False,True),dobras=db,flex=fx,anc=an,sombra=.10,raio=5.,s1=2.)
    if c.get('xadrez') and c['kind']=='moletom': _quadros(T,m,cx,an,c['xadrez'])
    if c['shoe']=='petroleo':
        T.tubo(pts,[(1.3,4.6*esc*1.05),(2,4.4*esc)],'petroleo',shade*.6,s0=1.42,reto=(True,True),anc=an,sombra=.1)
def _quadros(T,m,cx,an,cor):
    """Xadrez fino que acompanha a peça (linhas de 1 px na grade da peça)."""
    yy=np.arange(cx[0].start,cx[0].stop)[:,None]-int(an[1]*T.E); xx=np.arange(cx[1].start,cx[1].stop)[None]-int(an[0]*T.E); p=int(round(5*T.E)) if T.E>1.2 else 5
    v=m&(xx%p==0); h=m&(yy%p==0); T.img[cx][v|h]=T.img[cx][v|h]*.70+hexs(cor)[0]*.30*np.clip(T.img[cx][v|h].mean(-1,keepdims=True)*2.2,.3,1.)
def pe(T,E,L,shade):
    c=E.c; Q,K,A,piv,a,dirf=E.pn[L]; f=E.fp*c.get('membro',1.)**.4; lat=np.array([dirf[2],0,-dirf[0]]); up=np.array([0,1.,0]); s0=9*E.fp if a>=0 else -4*E.fp; pontos=[]
    def P(al,la,al_h):
        v=_rot(np.array([al*f-s0,al_h*f]),-a); return E.tela(piv+dirf*v[0]+up*max(v[1],-1.)+lat*la*f)[0]
    r=c['shoe']; alto=(8.6 if r in('shoe','brown','petroleo') else 7.4) if E.k>.7 else 12.
    for al,la,h in((-4.2,-3.4,alto),(-4.2,3.4,alto),(3.8,-3.2,alto),(3.8,3.2,alto),(-4.6,-3.2,0),(-4.6,3.2,0),(9,-3.7,0),(9,3.7,0),(12.2,-2.2,.0),(12.2,2.2,.0),(11.2,-2.2,3.),(11.2,2.2,3.),(5.4,-2.8,6.),(5.4,2.8,6.)): pontos.append(P(al,la,h))
    if c.get('meia') and L=='e': r='white'
    elif c.get('meia'): r='coral'
    if c['kind']=='vestido' and r=='red':  # sapatilha: pé à mostra
        T.casco(pontos,c['skin'],shade); pontos=[P(al,la,h) for al,la,h in((-4.4,-3.2,0),(-4.4,3.2,0),(-4.4,-3,3.4),(-4.4,3,3.4),(12.2,-2,0),(12.2,2,0),(10,-3,3.),(10,3,3.),(9,3.6,0),(9,-3.6,0))]
    sola=RAMPA['shoe'][0] if r not in('sneak','white') else RAMPA['red'][2] if c.get('tat')=='pixel' else RAMPA['sneak'][1]
    T.casco(pontos,r,shade,sola=sola if a<24 else None,sombra=.12,anc=(round(E.tela(A)[0][0]-37),0))
# tronco --------------------------------------------------------------------------------------------------------------
class Curva:
    """Leva o desenho do tronco em repouso (coordenadas do aprovado) para a espinha da pose."""
    def __init__(s,E,modo):
        c=E.c; a,_=E.tela(E.Q); m,_=E.tela(E.M); n,_=E.tela(E.N); s.a,s.m,s.n=a,m,n; s.lg=c.get('larg',1.); s.cint=c.get('cintura',0.); s.tr=E.tr; s.modo=modo; s.esp=E.esp
        s.ox=np.zeros(2); od,oe=E.tela(E.od)[0],E.tela(E.oe)[0]
        if modo!='lado':
            v=(od-oe); v=v/max(np.linalg.norm(v),1e-6)*(1 if modo=='frente' else -1); s.v1=v*np.array([1,.8]); s.v1/=np.linalg.norm(s.v1)
            qd,qe=E.tela(E.qd)[0],E.tela(E.qe)[0]; w=(qd-qe)*(1 if modo=='frente' else -1); s.v0=w/max(np.linalg.norm(w),1e-6)
            # vista de lado da pose girada: não deixa o eixo virar do avesso
            if s.v1[0]*s.esp<.5: s.v1=np.array([s.esp,0.])
            if s.v0[0]*s.esp<.5: s.v0=np.array([s.esp,0.])
    def __call__(s,x,y):
        k=(74-y)/35.; q=min(max(k,0.),1.); a,m,n=s.a,s.m,s.n
        # quadrática que passa por a, m, n; fora do intervalo segue reta
        c2=2*m-(a+n)/2; p=(1-q)**2*a+2*q*(1-q)*c2+q*q*n; tg=2*(1-q)*(c2-a)+2*q*(n-c2); L=np.linalg.norm(tg); L=max(L,1e-6)
        if k<0: p=p+(k*35.)*tg/L
        elif k>1: p=p+(k-1)*35.*tg/L
        dx=(x-CX)*s.lg*(1-s.cint*np.exp(-((y-61)/6.5)**2))
        if s.modo=='lado': e=np.array([-tg[1],tg[0]])/L*(1 if s.esp>0 else -1); return tuple(p+e*dx)
        e=s.v0*(1-q)+s.v1*q; e=e/max(np.linalg.norm(e),1e-6)*1.; return tuple(p+e*dx)
def desenha_tronco(T,E,vista,V,frente_aberta=True):
    """Roupa do tronco por vista. Coordenadas em repouso, como em e2.py. Corte registrado em gente_veste.corte se desenha sozinho."""
    c=E.c; k=c['kind']; top=c['top']
    if k in CORTE:
        CORTE[k]['tronco'](T,E,vista,V)
        if top in ESTAMPA: no_corpo(T,top,top,V(44.5,41),E.esp)
        return
    if k not in DE_FABRICA: raise ValueError(f'não conheço o corte de roupa kind={k!r}. Há {sorted((*DE_FABRICA,*CORTE))}; um novo se registra com gente_veste.corte(nome, tronco)')
    S=RAMPA[c['skin']]; N=lambda pts:[V(*p) for p in pts]; an=np.round(np.array(V(44.5,56))-np.array([44.5,56]))
    def part(pts,r,sh=0.,folds=(),lift=0.,sombra=0.): return T.poli(N(pts),r,sh,[N(f) for f in folds],lift,anc=tuple(an),sombra=sombra)
    def px(pts,cor,fio=None):
        # ponto do repouso levado pela curva; o arredondamento é o mesmo da peça
        T.px([tuple(np.floor(np.array(V(x+.5,y+.5))+1e-6)) for x,y in pts],cor,None if fio is None else N([(x+.5,y+.5) for x,y in fio]))
    def fio(pts,cor): T.risca(N(pts),cor,novo=False)
    d=dict(part=part,px=px,fio=fio,c=c,k=k,top=top,S=S,T=T,E=E,V=V)
    {'frente':tronco_frente,'lado':tronco_lado}.get(vista,tronco_costas)(vista=vista,**d)
    if top in ESTAMPA: no_corpo(T,top,top,V(44.5,41),E.esp)
CORPO=[(40,38.5),(48,38.5),(57,41),(60,48),(59,60),(57.5,74),(32,74),(31.5,60),(30,48),(33,41)]
DOBRAS=[[(36,58),(41,62)],[(34,66),(40,69)],[(52,56),(56,60)],[(50,68),(56,66)],[(44,71),(50,72)]]
def tronco_frente(part,px,fio,c,k,top,S,T,E,V,vista):
    body=CORPO; f0=DOBRAS; red=RAMPA['red']; pele=c['skin']
    if k in('polo','tee'):
        part(body,top,.04,f0)
        if k=='polo':
            part([(39,37),(44.5,46),(41,48),(36,40)],top,-.18); part([(49,37),(44.5,46),(48,48),(52,40)],top,-.02); part([(41,37.5),(48,37.5),(44.6,45)],pele,.16)
            fio([(36,41),(41,48),(44,45)],red[3]); fio([(52,41),(48,48),(45,45)],red[3]); px([(44,y) for y in range(46,52)],RAMPA[top][0],[(44,46),(44,51)])
            px([(43,41),(44,41),(45,41),(44,40),(43,39),(45,39)],hexs('#3F4C50')[0]); px([(41,42),(42,44),(43,47),(44,50),(46,44),(45,47)],hexs('#B5923F')[0],[(41,42),(43,47),(44,50),(45,47),(46,44)]); px([(44,51)],hexs('#E0C268')[0])
            px([(51,50),(52,49),(53,50),(52,50),(50,51),(54,51),(51,51),(52,51),(53,51)],red[3])
        else:
            part([(40,37),(48,37),(47,41),(44,42.5),(41,41)],pele,.12)
            fl=[(44,51),(44,52),(43,53),(44,53),(45,53),(41,54),(43,54),(44,54),(45,54),(47,54),(41,55),(42,55),(43,55),(44,55),(45,55),(46,55),(47,55),(42,56),(43,56),(44,56),(45,56),(46,56),(43,57),(44,57),(45,57)]
            px([q for q in fl if q[0]<45],red[3]); px([q for q in fl if q[0]>=45],red[2])
    elif k=='open':
        part(body,'black',.0,[[(42,58),(47,60)],[(42,66),(46,64)]]); part([(40,37),(48,37),(47,42),(44,44),(41,42)],pele,.10)
        part([(40,38),(37,40),(40,56),(39.5,77),(31.5,77),(31.5,60),(30,48),(33,41)],'white',.02,[[(33,60),(37,63)],[(34,69),(38,68)],[(38,44),(39,52)]]); part([(48,38),(51,40),(48.5,56),(49,77),(58,77),(59,60),(60,48),(57,41)],'white',.18,[[(52,57),(57,60)],[(51,68),(56,66)],[(49,46),(48,55)]])
        part([(39,37),(36,40),(38,48),(41,43)],'white',-.1); part([(49,37),(52,40),(50,48),(47,43)],'white',.05); px([(54,52),(54,53),(54,54)],red[3]); px([(53,52),(53,53),(53,54)],red[2]); px([(42,45),(43,46),(44,47),(45,46),(46,45)],hexs('#6E6A68')[0])
    elif k=='vest':
        part(body,'black',0,[]); part([(41,37.5),(48,37.5),(44.6,44)],pele,.14); part([(39,37),(44,46),(40,47),(36,40)],'black',-.22); part([(49,37),(45,46),(49,47),(52,40)],'black',-.05)
        part([(36,40),(41,49),(43,56),(43,75),(31.5,75),(31.5,60),(31,48),(33.5,42)],'grey',-.06,[[(33,70),(41,70)]]); part([(52,40),(48,49),(46,56),(46,75),(58,75),(59,60),(59,48),(56,42)],'grey',.12,[[(48,70),(56,70)]])
    elif k=='hood':
        part([(33,41),(37,34),(44,38),(51,34),(56,41),(50,46),(39,46)],top,.22); part(body,top,.03,f0); part([(34,41),(38,36),(40,42),(44.5,47),(48,42),(51,36),(55,41),(49,50),(44.5,52),(39,50)],top,-.16); part([(41,38),(48,38),(47,42),(44.5,45),(42,42)],'black',.35)
        part([(37,61),(52,61),(55,71),(34,71)],top,-.12); px([(x,61) for x in range(37,52)],RAMPA[top][0],[(37,61),(51,61)]); px([(x,71) for x in range(34,55)],RAMPA[top][0],[(34,71),(54,71)]); px([(41,y) for y in range(48,58)],hexs('#B8AE96')[0],[(41,48),(41,57)]); px([(47,y) for y in range(48,56)],hexs('#8E8674')[0],[(47,48),(47,55)])
    elif k=='jacket':
        part(body,'navy',.02,[]); part([(41,37.5),(48,37.5),(44.6,45)],pele,.10); part([(40,37),(44.5,47),(41,48),(37,40)],'navy',-.2); part([(49,37),(44.5,47),(48,48),(51,40)],'navy',-.02); px([(44,y) for y in range(48,74)],RAMPA['navy'][0],[(44,48),(44,73)])
        _paleto(part,px,top,hexs('#C24A5C')[0])
    elif k=='camisa':
        part(body,top,.03,f0); part([(41,37.5),(48,37.5),(44.6,44)],pele,.12); part([(39,37),(44,45),(40,46.5),(36,40)],top,-.18); part([(49,37),(45,45),(49,46.5),(52,40)],top,-.02); fio([(44.5,46),(44.5,74)],RAMPA[top][1]); part([(49,50),(55,49.5),(55,56),(49.5,56)],top,-.04,[[(49,50),(55,50)]])
    elif k=='colete':
        b=c['baixo']; part(body,top,.02,[]); part([(41,37.5),(48,37.5),(44.6,43)],pele,.12)
        if c['sleeve']=='long': part([(39,37),(44,45),(40,46.5),(36,40)],top,-.18); part([(49,37),(45,45),(49,46.5),(52,40)],top,-.02); fio([(44.5,46),(44.5,60)],RAMPA[top][1])
        part([(36,39.5),(41.5,56),(43.6,60),(43.6,75.5),(31.5,75.5),(31.5,60),(31,48),(33.5,41.5)],b,-.06,[[(33.5,66),(40,66)],[(34,70),(39,69)]]); part([(52,39.5),(47.5,56),(45.4,60),(45.4,75.5),(58,75.5),(59,60),(59,48),(56,41.5)],b,.12,[[(49,66),(56,66)]]); px([(44,62),(44,66),(44,70)],RAMPA['metal'][3])
    elif k=='suspensorio':
        m,cx=part(body,top,.02,f0); 
        from gente_corpo import _quadros; _quadros(T,m,cx,(0,0),'#D0A878')
        part([(41,37.5),(48,37.5),(44.6,44)],pele,.12); part([(39,37),(44,45),(40,46.5),(36,40)],top,-.18); part([(49,37),(45,45),(49,46.5),(52,40)],top,-.02); fio([(44.5,46),(44.5,74)],RAMPA[top][0])
        part([(36.5,40),(38.5,39.4),(40.5,74),(38,74)],'shoe',-.10); part([(52.5,40),(50.5,39.4),(48.7,74),(51.2,74)],'shoe',.0)
    elif k=='moletom':
        corpo=[(40,38.5),(48,38.5),(58,41),(61,48),(61,62),(59.5,79),(30,79),(29,62),(29,48),(32,41)]; part(corpo,top,.02,[[(35,58),(41,62)],[(33,68),(39,71)],[(52,58),(57,62)],[(49,70),(56,68)]]); part([(40,37),(48.5,37),(47.5,41),(44.5,42.5),(41,41)],pele,.12); fio([(40,39),(42,42.5),(46.5,42.5),(49,39)],RAMPA[top][1])
        part([(30.3,75.5),(59.3,75.5),(59,79.5),(30.5,79.5)],top,.14); part([(38,63),(51,63),(54,73),(35,73)],top,-.07); fio([(38,63),(51,63)],RAMPA[top][1])
    elif k=='capa':
        part(body,c['baixo'],.0,[]); part([(41,37.5),(48,37.5),(44.6,43)],pele,.12)
        for y in range(46,74,4): fio([(39,y),(50,y)],hexs(c['listra'])[0])
        part([(39.5,37.5),(36,40),(40.5,58),(39.5,86),(29,86),(30.5,62),(29.5,48),(32.5,41)],top,-.04,[[(33,58),(37,62)],[(32,70),(37,69)],[(33,78),(36,80)]]); part([(49,37.5),(52.5,40),(48,58),(49.5,86),(60.5,86),(59.5,62),(60.5,48),(57.5,41)],top,.14,[[(52,58),(57,62)],[(51,72),(57,70)]])
        part([(38.5,35.5),(33,40),(37,49),(41,44)],top,-.16); part([(50,35.5),(55.5,40),(52,49),(47.6,44)],top,.0); px([(39,60),(39,66),(39,72)],RAMPA['metal'][2])
    elif k=='capinha':
        corpo=[(40,38),(49,38),(58,43),(62,56),(65,80),(24,80),(27,56),(31,43)]; part(corpo,top,.02,[[(33,56),(39,60)],[(31,68),(38,71)],[(52,58),(58,62)],[(48,72),(57,70)]]); fio([(44.5,42),(44.5,79)],RAMPA[top][1]); px([(43,48),(43,57),(43,66)],RAMPA['dino'][1]); part([(48,62),(57,62),(57,70),(49,70)],top,-.08); fio([(48,62),(57,62)],RAMPA[top][1])
    elif k=='avental':
        a=c['baixo']; part(body,top,.02,f0); part([(41,37.5),(48,37.5),(44.6,43)],pele,.12); part([(39,37),(44,45),(40,46.5),(36,40)],top,-.18); part([(49,37),(45,45),(49,46.5),(52,40)],top,-.02)
        fio([(37,39),(38.5,50)],RAMPA[a][3]); fio([(51.5,39),(50.5,50)],RAMPA[a][2]); fio([(36.6,39),(38.1,50)],RAMPA[a][3])
        part([(37.5,49),(51.5,49),(53,60),(57.6,63),(58,88),(31.6,88),(31.6,63),(36,60)],a,-.02,[[(36,82),(39,86)],[(51,80),(54,86)]],sombra=.14)
        part([(35.5,68),(43.5,68),(43.5,77),(35.5,77)],a,-.12); part([(46,68),(54.5,68),(54.5,77),(46,77)],a,.02); fio([(35.5,68),(43.5,68)],RAMPA[a][0]); fio([(46,68),(54.5,68)],RAMPA[a][0]); fio([(31.6,63.5),(36,63.5)],RAMPA[a][1]); part([(41,52),(48,52),(48,58),(41,58)],a,-.07); px([(43,51),(46,51)],RAMPA['metal'][4])
        if c.get('paleto'): _paleto(part,px,'jacket',None)
    elif k=='vestido':
        larg=1.; part(body,top,.02,f0)
        if c.get('baixo'):
            a=c['baixo']; part([(40,37.5),(49,37.5),(47.5,43),(44.5,45),(41.5,43)],pele,.12); part([(38.5,37.5),(40.5,37.5),(44.5,45),(41,47.5),(36,41)],top,-.16); part([(48.5,37.5),(50.5,37.5),(53,41),(48,47.5),(44.5,45)],top,.0)
        else:
            part([(38.5,38),(50.5,38),(48.5,44),(44.5,47),(40.5,44)],pele,.10); fio([(38.5,39),(40.5,44.5),(44.5,47.5),(48.5,44.5),(50.5,39)],RAMPA[top][1]); fio([(33,64),(57,64)],RAMPA[top][1])
    elif k=='macacao':
        a=c['baixo']; part([(40,38.5),(48,38.5),(57,41),(60,48),(61.2,60),(59.6,74),(30,74),(28.8,60),(30,48),(33,41)],top,.02,f0); part([(40,37),(48.5,37),(47.5,41),(44.5,42.5),(41,41)],pele,.12)
        part([(36,50),(52.5,50),(54,60),(60.6,63),(58.2,77),(31.2,77),(29,63),(34.5,60)],a,.0,[[(33,68),(38,71)],[(52,69),(57,67)]],sombra=.12); part([(35,40.5),(37.8,39.5),(39,51),(36,51)],a,-.12); part([(53.5,40.5),(50.8,39.5),(50,51),(53,51)],a,.02)
        part([(40.5,53),(48.5,53),(48.5,60),(40.5,60)],a,-.14); fio([(40.5,53),(48.5,53)],RAMPA[a][0]); px([(37,51),(51,51)],RAMPA['ambar'][3])
    if c.get('gravata'): part([(40.5,42),(44.5,44),(48.5,42),(48.5,47.5),(44.5,45.8),(40.5,47.5)],'red',-.10); px([(44,44)],RAMPA['red'][1])
def _paleto(part,px,top,lapela):
    part([(38,38),(41,56),(40.5,77),(31,77),(31,60),(30,48),(33,41)],top,-.04,[[(33,60),(38,63)],[(34,69),(39,68)]]); part([(51,38),(47.5,56),(48,77),(58.5,77),(59.5,60),(60,48),(57,41)],top,.14,[[(52,57),(57,60)]])
    part([(38,36),(34,41),(37,49),(41,45)],top,-.3); part([(50,36),(54,41),(51,49),(48,45)],top,-.08)
    if lapela is not None: px([(54,51),(55,51),(54,52),(55,52)],lapela)
# de lado, olhando para a esquerda: x menor = frente
LADO=[(41,38),(48.5,37),(53,42),(54,51),(52.4,62),(53,74.5),(36,74.5),(35.2,63),(34.6,52),(37,43)]
def tronco_lado(part,px,fio,c,k,top,S,T,E,V,vista):
    red=RAMPA['red']; pele=c['skin']; body=LADO; f0=[[(40,60),(46,63)],[(39,67),(45,70)],[(47,70),(52,68)]]
    if k in('polo','tee'):
        part(body,top,.05,f0)
        if k=='polo': part([(40,36.5),(48.5,35.5),(50,40),(42,43),(38.5,42)],top,-.14); fio([(38.5,42),(42.5,43.4),(50,40.5)],red[3])
        else: part([(41,36.5),(48,36),(48.5,39),(41,40)],pele,.14)
    elif k=='open': part(body,'black',.0); part([(41.5,37),(48.5,36),(53,42),(54,51),(52.6,62),(53.3,77.5),(39.5,77.5),(39.6,62),(39,50),(39.6,42)],'white',.08,[[(42,60),(48,63)],[(42,69),(49,71)]]); part([(40,36),(48.5,35),(50,40),(41,44)],'white',-.06)
    elif k=='vest': part(body,'black',.0); part([(41.5,40),(47,39),(51.5,42),(53.2,51),(52.2,62),(52.8,75),(37.6,75),(37.4,62),(37.4,52),(39.4,46)],'grey',.04,[[(39,70),(51,70)]]); part([(40,36.5),(48.5,35.5),(49.5,40),(41,44)],'black',-.18)
    elif k=='hood': part(body,top,.04,f0); part([(40,37),(46,34),(53,35),(57,41),(55,48),(48,49),(41,46),(38.4,42)],top,-.10,[[(45,46),(54,42)]]); part([(35.6,61),(44,61),(46.5,71),(36,71)],top,-.10); fio([(44,61),(46.5,71)],RAMPA[top][0]); px([(39,y) for y in range(47,55)],hexs('#B8AE96')[0],[(39,47),(39,54)])
    elif k=='jacket': part(body,'navy',.0); _paleto_lado(part,top)
    elif k=='camisa': part(body,top,.05,f0); part([(40,36.5),(48.5,35.5),(50,40),(41.5,43.5),(39,42)],top,-.12)
    elif k=='colete':
        b=c['baixo']; part(body,top,.03); part([(41.5,39.5),(47,38.5),(51.5,42),(53.2,51),(52.4,62),(53,75.5),(36.6,75.5),(36.4,62),(37,54),(39.6,46)],b,.04,[[(39,67),(46,67)],[(45,71),(51,69)]])
        if c['sleeve']=='long': part([(40,36.5),(48.5,35.5),(49.5,40),(41,43)],top,-.12)
        else: part([(41,36.5),(48,36),(48.5,39),(41,40)],pele,.14)
    elif k=='suspensorio':
        m,cx=part(body,top,.05,f0); _quadros(T,m,cx,(0,0),'#D0A878'); part([(40,36.5),(48.5,35.5),(49.5,40),(41,43)],top,-.12); part([(42.6,40),(44.8,40),(41,74),(38.6,74)],'shoe',-.05); part([(46.5,39),(48.6,40),(51,74),(48.8,74)],'shoe',.05)
    elif k=='moletom': part([(41,38),(48.5,37),(54,42),(56,52),(55,64),(55.5,79),(34,79),(33,64),(33.4,52),(37,43)],top,.04,[[(39,60),(46,63)],[(38,68),(45,71)],[(47,72),(53,69)]]); part([(41,36.5),(48,36),(48.5,39),(41,40)],pele,.14); part([(34,75.5),(55.4,75.5),(55.2,79.5),(34.2,79.5)],top,.14)
    elif k=='capa':
        part(body,c['baixo'],.0)
        for y in range(46,74,4): fio([(34,y),(40,y)],hexs(c['listra'])[0])
        part([(41.5,37),(48.5,36),(54,42),(56,52),(56.5,66),(59,87),(37,87),(38,66),(37.4,52),(39.6,43)],top,.04,[[(42,58),(49,62)],[(41,70),(48,74)],[(50,80),(55,76)]]); part([(39.5,35.5),(46,33),(53,35),(56,41),(52,46),(41,45)],top,-.10,[[(45,44),(53,40)]])
    elif k=='capinha': part([(40,38),(49,38),(56,46),(60,60),(64,80),(28,80),(30,60),(34,46)],top,.04,[[(38,58),(45,62)],[(35,69),(43,72)],[(48,72),(56,68)]])
    elif k=='avental':
        a=c['baixo']; part(body,top,.05,f0); part([(40,36.5),(48.5,35.5),(49.5,40),(41,43)],top,-.12); part([(37.6,49),(41,49),(42,60),(47,63),(47,88),(33.6,88),(34.4,62),(34.2,54)],a,-.02,[[(38,80),(41,86)]],sombra=.12); fio([(40.5,49),(43,40)],RAMPA[a][3]); fio([(46.5,64),(52.6,64.5)],RAMPA[a][3]); part([(38,68),(45,68),(45,77),(38,77)],a,-.1); fio([(38,68),(45,68)],RAMPA[a][0])
        if c.get('paleto'): _paleto_lado(part,'jacket')
    elif k=='vestido':
        part(body,top,.05,f0); part([(41,36.5),(48.5,36),(49,39.5),(41,41)],pele if not c.get('baixo') else top,.10 if not c.get('baixo') else -.12)
        if c.get('baixo'): part([(34.2,60),(43,60),(44,75),(35.6,75)],c['baixo'],.0,sombra=.12)
        fio([(35,63),(52.5,63)],RAMPA[top][1] if not c.get('baixo') else RAMPA['white'][3])
    elif k=='macacao':
        a=c['baixo']; part([(41,38),(48.5,37),(53,42),(54.4,51),(54,62),(54.4,74.5),(33,74.5),(30.6,64),(31.6,55),(36,44)],top,.05,f0[:1]); part([(41,36.5),(48,36),(48.5,39),(41,40)],pele,.14); part([(33.6,51),(38,50),(40,60),(46,63),(54,63),(54.4,77),(33,77),(30.4,65)],a,.02,[[(38,68),(44,71)]],sombra=.1); part([(41.6,39.6),(44,39),(39.6,52),(37,51)],a,-.08); part([(46.6,39),(48.6,39.6),(53,64),(50.4,64)],a,.04)
    if c.get('gravata'): part([(37,41.5),(40,42.5),(41,46),(37.5,46.5)],'red',-.08)
def _paleto_lado(part,top): part([(41.5,37),(48.5,36),(53.6,42),(54.8,51),(53.2,62),(54,77.5),(38.8,77.5),(39,62),(38.4,50),(39.6,43)],top,.06,[[(42,60),(48,63)],[(42,69),(49,71)]]); part([(39.6,36),(48.5,34.6),(50.5,40),(41,46.5),(38.6,43)],top,-.14)
def tronco_costas(part,px,fio,c,k,top,S,T,E,V,vista):
    red=RAMPA['red']; pele=c['skin']; body=CORPO; f0=[[(35,56),(41,58)],[(36,66),(42,69)],[(50,66),(56,63)],[(47,71),(53,72)],[(49,55),(55,53)]]; col=[(38,40.5),(38.5,36),(50.5,36),(51,40.5),(44.5,42.5)]
    if k=='polo': part(body,top,.04,f0); part(col,top,-.12); fio([(38,41),(44.5,43),(51,41)],red[3])
    elif k=='tee': part(body,top,.04,f0); part([(40,36.5),(49,36.5),(48.5,39),(44.5,40),(40.5,39)],pele,.16)
    elif k=='open': part([(40,38.5),(48,38.5),(57,41),(60,48),(59,60),(58.5,77),(31.5,77),(31.5,60),(30,48),(33,41)],'white',.08,f0); part(col,'white',-.04); fio([(33,46),(57,46)],RAMPA['white'][1])
    elif k=='vest': part(body,'black',.0); part([(37,40),(51.5,40),(56,43),(58.6,50),(58.6,61),(57.8,75),(31.7,75),(31.2,61),(31,50),(33.5,43)],'grey',.04,[[(44.5,48),(44.5,72)],[(36,68),(41,68)],[(48,68),(53,68)]]); part(col,'black',-.14)
    elif k=='hood': part(body,top,.04,f0); part([(34,41),(37,35),(52,35),(55,41),(53,50),(48,55),(41,55),(36,50)],top,-.10,[[(38,42),(44.5,50),(51,42)],[(40,48),(44.5,53)]])
    elif k=='jacket' or c.get('paleto'): part([(40,38.5),(48,38.5),(57,41),(60,48),(59.5,60),(58.8,77),(31,77),(31,60),(30,48),(33,41)],top if k=='jacket' else 'jacket',.04,f0+[[(44.5,64),(44.5,77)]]); part([(37,41),(38,35),(51,35),(52,41),(44.5,43.5)],top if k=='jacket' else 'jacket',-.16)
    elif k=='camisa': part(body,top,.05,f0); part(col,top,-.10); fio([(32,47),(57.5,47)],RAMPA[top][1])
    elif k=='colete':
        b=c['baixo']; part(body,top,.03); part([(37,39.5),(51.5,39.5),(56,42),(58.6,50),(58.8,61),(58,75.5),(31.5,75.5),(31,61),(31,50),(33.5,42)],b,.05,[[(36,58),(42,61)],[(47,68),(54,66)]])
        if c['sleeve']=='long': part(col,top,-.12)
        else: part([(40,36.5),(49,36.5),(48.5,39),(44.5,40),(40.5,39)],pele,.16)
        fio([(33,52),(56.5,52)],hexs('#C6C4B4')[0])
    elif k=='suspensorio': m,cx=part(body,top,.05,f0); _quadros(T,m,cx,(0,0),'#D0A878'); part(col,top,-.10); part([(36.5,40),(38.8,39.6),(45.6,60),(50.8,74),(48.4,74),(43.4,60)],'shoe',-.05); part([(52.5,40),(50.2,39.6),(43.4,60),(38.2,74),(40.6,74),(45.6,60)],'shoe',-.05)
    elif k=='moletom': part([(40,38.5),(48,38.5),(58,41),(61,48),(61,62),(59.5,79),(30,79),(29,62),(29,48),(32,41)],top,.04,f0); part([(39.5,36.5),(49.5,36.5),(49,39.5),(44.5,41),(40,39.5)],top,-.10); part([(30.3,75.5),(59.3,75.5),(59,79.5),(30.5,79.5)],top,.14)
    elif k=='capa': part([(40,38.5),(48,38.5),(57,41),(60.5,48),(60,62),(62.5,87),(27.5,87),(29.5,62),(29.5,48),(33,41)],top,.04,f0+[[(38,74),(36,84)],[(50,76),(52,85)]]); part([(35,41),(38,34.5),(51,34.5),(54,41),(51,48),(38,48)],top,-.10,[[(39,42),(44.5,46),(50,42)]])
    elif k=='capinha':
        part([(40,38),(49,38),(58,43),(62,56),(65,80),(24,80),(27,56),(31,43)],top,.04,f0)
        for y in(44,52,60,68): part([(42,y+5),(44.5,y),(47,y+5)],'dino',.0)
    elif k=='avental': a=c['baixo']; part(body,top,.05,f0); part(col,top,-.10); fio([(38,40),(44.5,50)],RAMPA[a][3]); fio([(51,40),(44.5,50)],RAMPA[a][3]); fio([(32,63.5),(58.5,63.5)],RAMPA[a][3]); part([(42,62),(47,62),(46.5,66),(42.5,66)],a,-.1); fio([(43,66),(41.5,73)],RAMPA[a][3]); fio([(46,66),(47.5,72)],RAMPA[a][2]); part([(31.5,64),(36,64),(35,88),(31,88)],a,.0); part([(53,64),(58.4,64),(58.6,88),(54.5,88)],a,.12)
    elif k=='vestido':
        part(body,top,.05,f0)
        if c.get('baixo'): a=c['baixo']; part(col,top,-.1); fio([(36,41),(55,60)],RAMPA[a][3]); fio([(53,41),(34,60)],RAMPA[a][3]); fio([(32,62.5),(58,62.5)],RAMPA[a][3]); part([(41,60.5),(48,60.5),(47,65),(42,65)],a,-.06); fio([(43,65),(41,74)],RAMPA[a][3]); fio([(46,65),(48,73)],RAMPA[a][2])
        else: part([(39.5,37),(49.5,37),(48,42),(44.5,44),(41,42)],pele,.14); fio([(44.5,45),(44.5,64)],RAMPA[top][1]); fio([(33,64),(57,64)],RAMPA[top][1])
    elif k=='macacao': a=c['baixo']; part([(40,38.5),(48,38.5),(57,41),(60,48),(61,60),(59.6,74),(30,74),(29,60),(30,48),(33,41)],top,.04,f0); part([(40,36.5),(49,36.5),(48.5,39),(44.5,40),(40.5,39)],pele,.16); part([(41,54),(48,54),(52,62),(60.6,64),(58.4,77),(31,77),(29,64),(37,62)],a,.03,[[(36,69),(41,71)]]); part([(35.5,40.5),(38.3,39.5),(46,55),(43,56)],a,-.08); part([(53.5,40.5),(50.7,39.5),(43,55),(46,56)],a,.0)
def saia(T,E,V,vista):
    """Vestido até o joelho e barra da capa: une quadril e joelhos, por isso acompanha sentar, andar e agachar."""
    c=E.c; top=c['top']; Q=E.tela(E.Q)[0]; J=[E.tela(E.pn[L][1])[0] for L in'ed']; lg=c.get('larg',1.)*c.get('quadril',1.); meia=(12.6 if vista!='lado' else 9.2)*lg; cima=np.array(V(44.5,63))
    k=[Q+(j-Q)*.98 for j in J]; k.sort(key=lambda p:p[0]); ab=6.3*lg; e=[(cima[0]-meia*.93,cima[1]),(cima[0]+meia*.93,cima[1])]
    dn=max(k[0][1],k[1][1]); vert=(dn-Q[1])/max(np.linalg.norm(k[0]-Q),1)
    # em pé a barra cai reta; sentado ela vai até os joelhos
    a,b=k[0],k[1]; pts=[e[0],(min(e[0][0]-1.4,a[0]-ab),max((a[1]+cima[1])/2,Q[1]-5)),(a[0]-ab-.6,a[1]+1.5),((a[0]+b[0])/2,max(a[1],b[1])+3),(b[0]+ab+.6,b[1]+1.5),(max(e[1][0]+1.4,b[0]+ab),max((b[1]+cima[1])/2,Q[1]-5)),e[1]]
    fd=[[(Q[0]-5*lg,Q[1]+3),(a[0]-1,a[1]-3)],[(Q[0]+4*lg,Q[1]+4),(b[0]+1,b[1]-4)],[(Q[0],Q[1]+8),((a[0]+b[0])/2-.5,max(a[1],b[1]))]]; an=(round(Q[0]-44.5),round(Q[1]-72))
    m,cx=T.poli(pts,top,.05,fd,anc=an,sombra=.12)
    if c.get('baixo') and vista!='costas' and vista!='3q_costas':
        w=c['baixo']; s=E.esp
        if vista=='lado': x0=min if s>0 else max; f=(k[0] if s>0 else k[1]); lado=cima[0]-s*meia*.9; pts=[(lado,cima[1]-1),(cima[0]+s*1.,cima[1]-1),((f[0]+Q[0])/2+s*3,f[1]-3),(f[0]-s*(ab+.4),f[1]-2.5),(lado-s*1.,(cima[1]+f[1])/2)]
        else: pts=[(cima[0]-8.4*lg,cima[1]-1),(cima[0]+8.4*lg,cima[1]-1),(b[0]+2.6*lg,b[1]-2.5),((a[0]+b[0])/2,max(a[1],b[1])-1.),(a[0]-3.4*lg,a[1]-2.5)]
        T.poli(pts,w,-.02,[fd[2]],anc=an,sombra=.10)
    # cós: cobre o encontro com o tronco
def cos_cinto(T,E,V,vista):
    c=E.c; N=lambda pts:[V(*p) for p in pts]; x0,x1=(33,57) if vista!='lado' else (36.6,53)
    if c['kind'] in('polo','tee','camisa','colete','suspensorio') and c['kind']!='colete':
        T.poli(N([(x0,73.8),(x1,73.8),(x1,76),(x0,76)]),'shoe',.10)
        if vista=='frente': T.px([tuple(np.floor(np.array(V(x+.5,y+.5))+1e-6)) for x in(43,44,45) for y in(74,75)],hexs('#8A8069')[0],N([(43.5,75),(45.5,75)]))
    if c.get('chaves') and vista!='costas':
        p=np.array(V(34 if vista=='frente' else 46,77)); T.risca([p,p+[0,3]],RAMPA['metal'][3]); T.risca([p+[1,1],p+[1.5,5]],RAMPA['ambar'][3]); T.risca([p+[-1,2],p+[-1.5,5]],RAMPA['metal'][4])
    ci=c.get('cinto')
    if ci and not E.P.get('sacou'):
        x=(57 if vista=='frente' else 47 if vista=='lado' else 32) if ci=='leitor' else (56 if vista=='frente' else 46 if vista=='lado' else 33)
        if ci=='leitor': T.poli(N([(x-2.4,72),(x+2.4,72),(x+2,80),(x-1.6,80)]),'metal',.1,sombra=.15); T.poli(N([(x-1.6,69),(x+1,69),(x+1,73),(x-1.6,73)]),'ambar',-.05)
        else: T.poli(N([(x-3.4,72),(x+3.,72),(x+3.,82),(x-3.4,82)]),'black',-.08,sombra=.15); T.risca(N([(x-2.4,73.5),(x+1.8,73.5)]),RAMPA['slate'][4])
    if c.get('chave') and vista!='frente': p=np.array(V(50 if vista=='lado' else 52,76)); T.risca([p,p+[0,-6]],RAMPA['metal'][3],2)
# montagem ------------------------------------------------------------------------------------------------------------
def monta_pessoa(T,quem,c,P,vista,espelho,boca,olhar,piscar,expr,objetos=None):
    """Desenha a pessoa inteira na ordem de profundidade. objetos(fase, info) desenha o que ela carrega, entre as camadas."""
    T.lima=True; teta=P.get('teta') or TETA[vista]; E=Esq(c,P,teta,espelho); modo='lado' if vista=='lado' else 'frente' if vista=='frente' else 'costas'; V=Curva(E,modo)
    # ombros largos com o tronco girado aproximam a vista do perfil
    (N2,zN)=E.tela(E.N); info=dict(E=E,V=V,maos={},vista=vista,espelho=espelho,T=T); ob=objetos or (lambda *a:None)
    br={}
    for L in'ed':
        O,C,H=E.br[L]; zc,zh=E.tela(C)[1],E.tela(H)[1]; m=.4*zc+.6*zh-E.tela(E.M)[1]; f=P['f'+L]
        if vista=='lado': fr=E.tela(O)[1]>E.tela(E.N)[1]
        elif modo=='costas': fr=m>(5. if f==0 else 0)
        else: fr=m>(3.4 if L=='d' else 1.)
        if f and vista!='lado': fr=f>0 if modo=='frente' else f<0   # de costas, o que está à frente do peito fica escondido
        br[L]=dict(fr=fr,z=m,sh=shade_x(E,O) if vista!='lado' else (.05 if fr else .30),cab=f==2)
    ordem=sorted('ed',key=lambda L:E.tela(E.pn[L][1])[1]+.6*E.tela(E.pn[L][2])[1]*(1 if vista!='lado' else 0)+(20*E.tela(E.pn[L][0])[1] if vista=='lado' else 0))
    def bracos(cond):
        for L in sorted('ed',key=lambda L:br[L]['z']):
            if L in info.get('pula',()): info['maos'][L]=E.tela(E.br[L][2])[0]; continue
            if cond(br[L]): info['maos'][L]=braco(T,E,L,br[L]['sh'])
    ob('fundo',info)
    bracos(lambda b:not b['fr'])
    ob('atras',info)
    for i,L in enumerate(ordem):
        q=E.tela(E.pn[L][0])[0]
        sh=(.24 if (q[0]-E.tela(E.Q)[0][0])>1 else 0.) if vista!='lado' else (.28 if i==0 else .03)
        perna(T,E,L,sh)
    # quadril: une as coxas
    qa,qb=E.tela(E.qe)[0],E.tela(E.qd)[0]; g=c.get('membro',1.)**.8*(1 if E.k>.7 else .74); lg=c.get('larg',1.)
    pant=c['pants'] if c['kind']!='vestido' else c['top']; up=np.array(V(44.5,72)); mid=(qa+qb)/2
    if vista!='lado': T.tubo([mid+(up-mid)*.9,mid+np.array([0,1.5])],[(0,11.6*lg),(1,9.*lg)],pant,.08,anc=(round(mid[0]-44),0))
    else: T.tubo([up,mid+np.array([0,.5])],[(0,7.6*lg),(1,7.6*lg)],pant,.06,anc=(round(mid[0]-44),0))
    # pescoço
    pc=np.array(P['cab'],float); cab3=E.N+E.R1((0,0,0)); kk=E.k<=.7; cabeca_x=N2[0]; hx,hy=0.,0.
    if vista=='lado': hx=.9*E.esp
    # a cabeça acompanha o topo da espinha, com metade da inclinação
    a1=P['inc']+P['cur']; up3=_ry(_rx((0,6,1.2 if vista=='lado' else 0),a1*.8+P['pesc']),E.g); topo,_=E.tela(E.N+up3); H=topo+np.array([hx+pc[0]*E.esp,(3. if E.k>.7 else 5.)-pc[1]]) # H = pé da cabeça (linha 36 no repouso)
    def cabeca():
        vc=P['vista_cab'] or vista; ec=espelho if P['esp_cab'] is None else (P['esp_cab']!=espelho)
        ang=P['cabi']*E.esp
        ol=olhar; desenha_cabeca(T,c.get('cabeca',quem),c,H[0],H[1],vc,boca,ol,piscar,expr,P['cabv'],int(round(P['mecha']))*(1 if E.esp>0 else -1),ang,ec)
    n0=np.array(V(44.5,41)); w=5.4 if not kk else 4.4; w=w*(c.get('membro',1.)**.6)
    def pescoco(): T.tubo([H+np.array([0.4*E.esp*(vista=='lado'),-3.]),n0+np.array([0,1.])],[(0,w*.92),(1,w)],c['skin'],.26)
    pescoco()
    desenha_tronco(T,E,vista if vista in('frente','lado') else 'costas',V)
    if c['kind']=='vestido': saia(T,E,V,vista)
    cos_cinto(T,E,V,vista)
    if vista=='lado' or c['kind'] in('tee','vestido','moletom'):
        pass
    if modo=='costas':  # nuca por cima da gola
        T.tubo([H+np.array([0,-3.]),n0+np.array([0,-3.2])],[(0,w*.85),(1,w*.9)],c['skin'],.22)
    elif vista=='lado': T.tubo([H+np.array([0.8*E.esp,-3.]),n0+np.array([0,-3.4])],[(0,w*.80),(1,w*.82)],c['skin'],.26)
    ob('corpo',info)
    baixo=modo=='costas'
    if baixo: bracos(lambda b:b['fr'] and not b['cab'])
    info['cabeca']=H
    if not baixo:
        bracos(lambda b:b['fr'] and not b['cab'] and vista!='lado'); cabeca(); bracos(lambda b:b['fr'] and not b['cab'] and vista=='lado')
    else: cabeca()
    ob('cabeca',info)
    bracos(lambda b:b['fr'] and b['cab'])
    ob('frente',info)
    return info
