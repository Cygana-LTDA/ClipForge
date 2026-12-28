"""Closes dos personagens (rosto de 60 a 75 px) na mesma grade 180x320 do corpo inteiro. Uso e limites: ROSTO.md.

Camadas, de trás para a frente: cabelo de trás, corpo, pescoço, cabeça, orelha, nariz, boca, barba, olhos,
sobrancelhas, óculos, cabelo da frente. Coordenadas da cabeça: (0,0) é o meio dos olhos, sobre o eixo do nariz.
"""
import os,sys
from functools import lru_cache
import numpy as np
from rosto_fala import boca_da_fala,bocas_da_fala,gesto,pisca,GESTOS,gesto_close
from rosto_traco import Tela,hexs,curva
from rosto_gente import GENTE,PELE,PANO,CABELO
from gente_veste import NO_CLOSE,_tem
import rosto_luz

W,H=180,272; ANC=(90,140)            # tela do busto e base do pescoço
K=3.7                                # um pixel do corpo inteiro vale K pixels aqui
QUADRO=12                            # desenhos por segundo

# si/so/sy: sobrancelha por dentro, por fora e toda (px, + desce); ab: abertura da pálpebra; inf: pálpebra de baixo sobe;
# c: cantos da boca (+ sobem); lb: largura; tor: canto direito sobe a mais; ang: graus; cab: cabeça (px); d: diferença entre as sobrancelhas
EXPR={
 'neutro':      dict(si=0,so=0,sy=0,ab=1.,inf=0,c=1.1,lb=19,tor=0,ang=0,cab=(0,0),d=0,olhar=(0,0),boch=0),
 'feliz':       dict(si=-.5,so=.5,sy=-1.5,ab=.86,inf=1.6,c=3.2,lb=24,tor=0,ang=-2.5,cab=(0,-1),d=0,olhar=(0,0),boch=1),
 'preocupado':  dict(si=-3.2,so=1.6,sy=-.5,ab=1.04,inf=0,c=-1.8,lb=16,tor=0,ang=3,cab=(0,1),d=0,olhar=(0,0),boch=0),
 'surpreso':    dict(si=-.5,so=.5,sy=-4.5,ab=1.3,inf=-.4,c=0,lb=11,tor=0,ang=0,cab=(0,-2),d=0,olhar=(0,0),boch=0),
 'bravo':       dict(si=3.,so=-1.5,sy=1.,ab=.74,inf=.8,c=-2.4,lb=18,tor=0,ang=0,cab=(0,2),d=0,olhar=(0,0),boch=0),
 'cansado':     dict(si=-1.,so=1.8,sy=.8,ab=.5,inf=0,c=-1.2,lb=17,tor=0,ang=4,cab=(0,3),d=0,olhar=(0,.35),boch=0),
 'confiante':   dict(si=.6,so=-.8,sy=-.2,ab=.84,inf=.9,c=1.4,lb=21,tor=1.8,ang=-3.5,cab=(0,-2),d=-2.2,olhar=(0,0),boch=.5),
 'segurando_riso': dict(si=-2.4,so=.4,sy=-1.4,ab=.62,inf=1.7,c=2.2,lb=15,tor=0,ang=1.5,cab=(0,1),d=0,olhar=(0,0),boch=1.4),
 'emocionado':  dict(si=-3.4,so=1.4,sy=-1.2,ab=1.02,inf=.5,c=1.8,lb=18,tor=0,ang=-3,cab=(0,-1),d=0,olhar=(0,-.3),boch=.6),
 'faroeste':    dict(si=2.2,so=.2,sy=1.6,ab=.36,inf=1.3,c=-1.2,lb=17,tor=1.4,ang=0,cab=(0,1),d=0,olhar=(0,0),boch=0),
 'culpado':     dict(si=-2.8,so=1.2,sy=-.6,ab=.88,inf=.3,c=-.6,lb=14,tor=1.6,ang=4,cab=(-1,2),d=0,olhar=(1,.3),boch=.5),
 'desconfiado': dict(si=1.2,so=0,sy=.6,ab=.6,inf=1.,c=-.6,lb=16,tor=-1.2,ang=3,cab=(1,0),d=-3.8,olhar=(.7,0),boch=0),
}
EXPRESSOES=(*EXPR,'rindo')
def expressoes():
    """As de agora: a história que põe a sua em EXPR a tem aqui; EXPRESSOES é só a lista da base."""
    return (*EXPR,'rindo')
#         abre  queixo larg  dentes língua
BOCAS={0:(0,0,0),1:(2.2,1.2,-1),2:(5.8,3.4,-1),3:(5.4,2.6,-9),4:(2.2,.8,-3)}

def _mix(a,b,k): return np.asarray(a)*(1-k)+np.asarray(b)*k

class Cabeca:
    """Um desenho da cabeça sobre a Tela, com a transformação de cada camada."""
    def __init__(s,T,q,E,cab,cabelo,boca,olhar,piscar,rest,resp,extras=(),sobr=(0,0)):
        s.T,s.q,s.g,s.E=T,q,GENTE[q],E; s.cab,s.cabelo=cab,cabelo; s.boca,s.olhar,s.piscar,s.rest=boca,olhar,piscar,rest
        r=PELE[s.g['pele']]; s.S=np.stack([r[0],r[1],r[2],r[3]*.65+r[4]*.35,r[4]*.8+.2*hexs('#F3E3C4')[0]])
        s.lab=_mix(s.S[2],hexs(s.g.get('labio','#9A3E36'))[0],.5); s.ab,s.qx,s.dl=BOCAS[boca]
        if rest and E.get('nome')=='surpreso': s.ab,s.qx=3.6,2.
        s.x=dict(extras); s.sobr_x=sobr; s.org=(-3,-43+resp+(7 if s.g.get('crianca') else 0)); s.k=1.; s.dq=True; s.dc=(0,0); s.cam(1)
        s.pal=hexs(*CABELO[s.g['cabelo']]); s.bar=hexs(*CABELO[s.g.get('barba_cor',s.g['cabelo'])])
    def cam(s,k,queixo=False,cabelo=False):
        """Escolhe a camada: k>1 anda mais que o crânio (dá volume ao virar a cabeça)."""
        c=s.cabelo if cabelo else s.cab; ox=s.org[0]+round(c[0]*k); oy=s.org[1]+round(c[1]*k)
        a=np.radians(s.E['ang']); ca,sa=np.cos(a),np.sin(a); py=40; q=s.qx if queixo else 0
        def f(p):
            y=p[:,1]
            if q: y=y+q*np.clip((y-18)/12,0,1)
            x=p[:,0]; v=s.x.get('vento',0) if cabelo else 0
            if v: x=x+v*.20*np.clip(-y-6,0,60)+v*1.6*np.sin(y*.35+v*9); y=y-v*.10*np.clip(-y-6,0,60)
            return np.stack([ox+x*ca-(y-py)*sa,oy+py+x*sa+(y-py)*ca],1)*s.T.z
        s.T.f=f; s.T.u=1.
    suf=''
    def tom(s,m,cx,cy,rx,ry,cortes=(-.34,-.06,.22,.985),pal=None,aj=0.):
        """Luz de uma forma arredondada, vinda do alto à esquerda da tela, em planos limpos; com luz_de='baixo', de baixo."""
        if rosto_luz.de_baixo(s): return rosto_luz.tom(s,m,cx,cy,rx,ry,pal)
        c=s.T.tr([(cx,cy)])[0]; u=(s.T.xx-c[0])/rx/s.T.z; v=(s.T.yy-c[1])/ry/s.T.z; z=np.sqrt(np.clip(1-u*u*.8-v*v*.6,0,1))
        t=.62*z-.60*u-.22*v+aj; pal=s.S if pal is None else pal; s.T.pinta(m,pal[np.digitize(t,cortes)]); return m

    # ---- cabeça de frente
    def cranio(s):
        T,g=s.T,s.g; s.cam(1,True); a=g.get('larg',0); q=g.get('queixo',36); j=g.get('maxilar',0)
        topo=[(-14,-40),(4,-43),(20,-39)] if g['cabelo']=='careca' else [(-14,-34),(4,-36),(20,-34)]
        pts=[(-26-a,-22),(-27.5-a,-8),(-28-a,4),(-26-a,15),(-21.5-j,24),(-13-j*.6,31.5),(-6,q),(5,q),(14+j*.6,32),(24+j,24),(30+a,13),(32+a,0),(31+a,-22)]+topo[::-1]
        s.cara=T.mask(pts); s.tom(s.cara,0,-3,37,46)
    def orelhas(s):
        T,S=s.T,s.S; s.cam(.8); a=s.g.get('larg',0); e=T.e
        # orelha de lá, só a borda
        m=T.mask([(-26-a,-6),(-31-a,-8),(-32.5-a,-3),(-31-a,4),(-27-a,9)]); T.pinta(m&~s.cara,S[2 if e>0 else 1])
        m=T.mask([(29+a,-6),(33+a,-10),(38+a,-9),(39.5+a,-3),(37.5+a,4),(35+a,10),(31+a,12),(29+a,8)])
        T.pinta(m,S[1 if e>0 else 3]); T.pinta(T.mask([(32+a,-5),(35.5+a,-6.5),(37+a,-2),(34.5+a,3),(33.5+a,6),(32+a,3)]),S[0 if e>0 else 2],m)
        if s.g.get('brinco'): T.pinta(T.mask([(32.4+a,9.5),(34.6+a,9.5),(34.6+a,12.5),(32.4+a,12.5)],False),hexs('#DDD5BC')[0]); T.ponto(34+a,12,hexs('#8A877C')[0])
    def nariz(s):
        if rosto_luz.de_baixo(s): return rosto_luz.nariz(s)
        T,S=s.T,s.S; s.cam(1.4); c=s.cara; e=T.e; w=s.g.get('nariz',0)
        # sombra sempre do lado direito da tela
        if w>-2: T.pinta(T.mask([(e*2,-6),(e*4,-3),(e*3.5,4),(e*(5+w),10),(e*(7+w),13.5),(e*3,15),(e*2.4,8),(e*1.6,0)]),S[2],c)
        T.pinta(T.mask([(-6-w,13),(-3,15),(0,16.2),(3,15),(6+w,13),(5+w,16),(1,17.4),(-4-w,16)]),S[1],c)
        T.traco([(-e*.6,-1 if w>-2 else 6),(-e*.8,5 if w>-2 else 8),(-e*1.2,9)],S[4],None,c)
        T.pinta(T.mask([(-2.6,9.6),(.6,9.6),(1,12.4),(-2.4,12.6)]),S[4],c)
        T.pinta(T.mask([(e*(5+w),10.5),(e*(7.6+w),12),(e*(7+w),15),(e*(4.4+w),14)]),S[1],c)
    def bochecha(s):
        T,E=s.T,s.E; s.cam(1.15); y=11-E['boch']*1.5; r=_mix(s.S[3],hexs('#C2503F')[0],.26)
        for x,l in((-18,5.),(18,5.)): m=T.mask([(x-l,y),(x-l*.5,y-2),(x+l*.6,y-2),(x+l,y),(x+l*.5,y+2),(x-l*.6,y+2)])&s.cara; ig=lambda n:np.abs(T.img-s.S[n]).sum(2)<1e-3; k,o=m&ig(3),m&ig(2); T.pinta(k,r); T.pinta(o,_mix(s.S[2],hexs('#A83A30')[0],.24))
        g=s.g
        if g.get('sardas'):
            for x,yy in((-22,7),(-19,9),(-16,7),(-13,9.4),(-20,12),(-15,12.4),(-5,8),(-1,6.4),(3,8),(11,9),(14,7),(17,9.4),(20,7.4),(15,12),(20,12)): T.ponto(x,yy,_mix(s.S[2],s.S[3],.35),s.cara)
        if g.get('sombra_barba'):
            m=T.mask([(-26,12),(-18,18),(-10,17),(0,18),(9,17),(18,18),(28,12),(24,25),(14,32.5),(5,37),(-6,37),(-13,32),(-22,25)])&s.cara
            for n in(1,2,3): T.pinta(m&(np.abs(T.img-s.S[n]).sum(2)<1e-3),_mix(s.S[n],hexs('#3A3440')[0],.16))
        if g.get('rugas'):
            for d,x0 in((-1,-14),(1,13)):
                T.traco([(x0+d*9.4,-1),(x0+d*12,-2.6)],s.S[2],None,s.cara); T.traco([(x0+d*9.4,1.4),(x0+d*12,2.4)],s.S[2],None,s.cara); T.traco([(x0-4,5.6),(x0,6.8),(x0+4,5.8)],s.S[2],None,s.cara)
            if g['rugas']>=1:
                T.traco([(-10,-18),(-2,-19),(8,-18)],s.S[2],None,s.cara)
                for d in(-1,1): T.traco([(d*9-1,13),(d*12-1,17),(d*13-1,20.4)],s.S[2],None,s.cara)
        if E['boch']>.4 and not g.get('crianca'):   # ruga do sorriso
            for d in(-1,1): T.traco([(d*11.5-1,14.5),(d*14-1,18.5),(d*14.2-1,21.5)],s.S[2],None,s.cara)
        if E.get('nome')=='cansado':
            for x in(-14,12.5): T.traco([(x-4,6.2),(x,7.4),(x+4,6.2)],s.S[2],None,s.cara)

    # ---- boca
    def boca_(s):
        T,S,E=s.T,s.S,s.E; s.cam(1.2); b=s.boca; ab=s.ab; c=E['c']+s.g.get('riso',0)*(E['nome'] in('neutro','confiante')); cy=22.5; cx=-1; lb=max(8,(E['lb']+s.dl)*(.78 if s.g.get('crianca') else 1)); tor=E['tor']
        if b==3: lb=max(9,min(lb,11)); c*=.3
        if b in(1,2): c=max(c,-1.2)
        L=(cx-lb/2,cy-c+(-tor*.3)); R=(cx+lb/2,cy-c-tor); esc=hexs('#2A1216')[0]; dente=hexs('#E6DCC2')[0]; lin=hexs('#A8444A')[0]
        sorri=s.rest and (E['nome']=='feliz' or s.g.get('dentes') and E['nome'] in('neutro','confiante')) or E.get('nome')=='rindo'
        if sorri and b in(0,1,2):
            ab=max(ab,4.6); c=min(c,2.7); lb=min(lb,22); L=(cx-lb/2,cy-c); R=(cx+lb/2,cy-c-tor); cima=[L,(cx-lb*.25,cy-.6),(cx,cy-.2),(cx+lb*.25,cy-.6),R]; baixo=[(cx+lb*.34,cy+ab*.55),(cx,cy+ab+.8),(cx-lb*.34,cy+ab*.55)]
            T.pinta(T.fita([(cx-lb*.3,cy+ab*.8+1),(cx,cy+ab+2),(cx+lb*.3,cy+ab*.8+1)],2.4),s.lab)
            m=T.mask(cima+baixo); s.mb=m|T.fita([(cx-lb*.3,cy+ab*.8+1),(cx,cy+ab+2),(cx+lb*.3,cy+ab*.8+1)],2.4)|T.fita(cima,1.6); T.pinta(m,dente if b<2 else esc)
            if b==2:
                T.pinta(T.mask([(cx-lb*.5,cy-4),(cx+lb*.5,cy-4),(cx+lb*.4,cy+3),(cx-lb*.4,cy+3)],False),dente,m); T.pinta(T.mask([(cx-6,cy+ab+2),(cx-3,cy+ab-2),(cx+3,cy+ab-2),(cx+6,cy+ab+2)]),lin,m)
            else: T.pinta(m&~np.roll(m,-1,0),_mix(dente,esc,.35))
            T.traco(cima,_mix(S[0],esc,.6)); return
        if ab<1:
            meio=.35*c if c>0 else .15*c; fem=s.g.get('fem',0)
            p=[L,(cx-lb*.28,cy+meio*.6),(cx,cy+meio*.3-.2),(cx+lb*.28,cy+meio*.6),R]; m=T.linha(p); xc=T.tr([(cx,cy)])[0][0]; dx=np.abs(T.xx-xc)/T.z; d=lambda n:np.roll(m,int(round(n*T.z)),0) if T.z<1.3 else np.logical_or.reduce([np.roll(m,int(np.sign(n))*k,0) for k in range(int((abs(n)-.6)*T.z),int(abs(n)*T.z)+1)])
            cima=d(-1)&(dx<lb*(.36+.04*fem))|d(-2)&(dx<lb*(.2+.07*fem))&(dx>1); bx=d(1)&(dx<lb*.34)|d(2)&(dx<lb*(.24+.05*fem))
            if fem: bx|=d(3)&(dx<lb*.17)
            if E['nome']=='segurando_riso': cima=np.zeros_like(cima); bx=d(1)&(dx<lb*.2)
            T.pinta(cima,_mix(s.lab,S[1],.2)); T.pinta(bx,_mix(s.lab,S[3],.35)); T.pinta(d(4)&(dx<lb*.2),S[2]); T.pinta(m,_mix(S[0],esc,.5)); s.mb=m|cima|bx
            if c>1.5 or tor>1:
                T.ponto(R[0]+1,R[1]-1,S[1]); 
                if tor<=1: T.ponto(L[0]-1,L[1]-1,S[1])
            return
        if b==4:   # F/V: dentes de cima no lábio de baixo
            T.pinta(T.fita([(cx-lb*.4,cy+2.6),(cx,cy+3.2),(cx+lb*.4,cy+2.6)],[1.5,3,1.5]),_mix(s.lab,S[3],.3))
            T.pinta(T.fita([(cx-lb*.36,cy-1.8),(cx,cy-2.2),(cx+lb*.36,cy-1.8)],[1,2.2,1]),s.lab)
            m=T.mask([(cx-lb*.42,cy-.8),(cx+lb*.42,cy-.8),(cx+lb*.34,cy+1.6),(cx-lb*.34,cy+1.6)],False); T.pinta(m,dente); l=T.linha([L,(cx,cy-1),R]); T.pinta(l,_mix(S[0],esc,.6)); s.mb=m|l|T.fita([(cx-lb*.4,cy+2.6),(cx,cy+3.2),(cx+lb*.4,cy+2.6)],[1.5,3,1.5])|T.fita([(cx-lb*.36,cy-1.8),(cx,cy-2.2),(cx+lb*.36,cy-1.8)],[1,2.2,1]); return
        fundo=cy+ab-(1 if b==3 else 0)
        if b==3: m0=T.mask([(cx-lb/2-.8,cy+1.4),(cx-2,cy-3.2),(cx+2,cy-3.2),(cx+lb/2+.8,cy+1.4),(cx+2.4,fundo+2.6),(cx-2.4,fundo+2.6)]); m=T.mask([(cx-lb/2+.9,cy+1.4),(cx-1.6,cy-1.8),(cx+1.6,cy-1.8),(cx+lb/2-.9,cy+1.4),(cx+1.8,fundo+.6),(cx-1.8,fundo+.6)])
        else:
            cima=[L,(cx-lb*.24,cy-1.2),(cx,cy-.8),(cx+lb*.24,cy-1.2),R]; bx=[(cx+lb*.36,cy+ab*.55),(cx+lb*.12,fundo),(cx-lb*.12,fundo),(cx-lb*.36,cy+ab*.55)]
            m=T.mask(cima+bx); m0=T.mask([(L[0]-.5,L[1]),(cx-lb*.24,cy-3),(cx,cy-2.4),(cx+lb*.24,cy-3),(R[0]+.5,R[1]),(cx+lb*.38,cy+ab*.6+1),(cx+lb*.14,fundo+2.2),(cx-lb*.14,fundo+2.2),(cx-lb*.38,cy+ab*.6+1)])
        T.pinta(m0,s.lab); yb=T.tr([(cx,cy+ab*.5)])[0][1]; T.pinta(m0&(T.yy>yb),_mix(s.lab,S[3],.3)); T.pinta(m,esc)
        T.pinta(T.mask([(cx-lb*.4,cy-4),(cx+lb*.4,cy-4),(cx+lb*.34,cy+(1.4 if b==2 else .6)),(cx-lb*.34,cy+(1.4 if b==2 else .6))],False),dente,m) if b!=3 else None
        if b==2: T.pinta(T.mask([(cx-5,fundo+1),(cx-3,fundo-2),(cx+3,fundo-2),(cx+5,fundo+1)]),lin,m)
        s.mb=m0

    # ---- barba
    def pelos(s,m,pal,pontos,larg=2.4):
        """Mechas curtas: (x,y,dx,dy,nível)."""
        for x,y,dx,dy,n in pontos: s.T.pinta(s.T.fita([(x,y),(x+dx*.5+.3,y+dy*.5),(x+dx,y+dy)],[larg*.6,larg,.4]),pal[n],m,False)
    def barba(s):
        g=s.g; T=s.T; tipo=g.get('barba')
        if not tipo: return
        P=s.bar; s.cam(1.1,True); q=g.get('queixo',36); a=g.get('larg',0);
        livre=~s.mb
        so=(max(-2.2,s.E['c'])-.3)*.75 if s.boca!=3 else 0   # as pontas do bigode seguem os cantos da boca
        big=lambda y=18.6,w=11,h=3.4: T.mask([(-1,y-.8),(-5,y-1.6),(-w,y+.4-so*.6),(-w-2,y+h-so),(-w+2,y+h-.6-so*.7),(-5,y+1.8),(-1,y+1.4),(3,y+1.8),(w-4,y+h-.6-so*.7),(w,y+h-so),(w-2,y+.4-so*.6),(3,y-1.6)])
        if tipo=='loira':
            m=big(18.8,10,3.6)&livre; T.pinta(m,P[2]); s.pelos(m,P,[(-1,18.6,-5,1.6,3),(-5,18.6,-5,2.4,3),(-3,20,-5,1,1),(1,18.8,5,1.4,1),(5,19.,4,2.4,1)],1.6)
            m=T.mask([(-10,29.5),(-5,28.6),(-1,29.6),(4,28.6),(9,29.5),(10,33),(6,q+2.4),(0,q+4.4),(-5,q+3),(-10,33.4)])&livre; T.pinta(m,P[2])
            s.pelos(m,P,[(-9,29.5,2,6,3),(-6,29,1.6,7,3),(-3,30,1,7,3),(-7.5,31,2.5,6,1),(1,30,0,8,1),(4,29,-1.5,8,1),(7,30,-2,6,1),(9,30,-2,5,0)],1.8)
            m=T.mask([(-2.5,27.6),(.5,27.6),(1,30),(-3,30)])&livre; T.pinta(m,P[1])
        if tipo in('bigode','bigodao'):
            g2=tipo=='bigodao'; w,h,yb=(18,11.,17) if g2 else (13.5,7.,17.4); sp=max(-2.,s.E['c'])*.5 if s.boca!=3 else 0
            p=[(-1,yb-1),(-6,yb-2.4),(-w*.75,yb),(-w,yb+h*.6-sp),(-w-1.5,yb+h-sp),(-w*.7,yb+h*.98-sp*.5),(-6,yb+h*.62),(-1,yb+h*.52),(4,yb+h*.62),(w*.7-2,yb+h*.98-sp*.5),(w-.5,yb+h-sp),(w-2,yb+h*.6-sp),(w*.75-2,yb),(4,yb-2.4)]
            if s.x.get('bigode')=='caido':      # as pontas passam dos cantos da boca e descem com a tristeza, e o meio abre: não se confunde com um sorriso claro
                w,h=max(w,15.),max(h,8.6); c_=min(0.,s.E['c'])*1.3; sobe=max(0.,s.E['c'])*.55 if s.boca!=3 else 0; b_=yb+h+2.6-c_-sobe
                p=[(-1.6,yb-.6),(-6,yb-2.2),(-w*.8,yb+1.2),(-w-1.2,yb+h*.62-c_*.6),(-w-2.4,b_),(-w+1.6,b_-.4),(-w*.62,yb+h*.72),(-5.6,yb+h*.5),(-1.6,yb+h*.36),(1.,yb+h*.36),(4.6,yb+h*.5),(w*.62-1.4,yb+h*.72),(w-3.6,b_-.4),(w+.4,b_),(w-.8,yb+h*.62-c_*.6),(w*.8-1.4,yb+1.2),(4.4,yb-2.2),(1.,yb-.6)]
            m=T.mask(p); T.pinta(m,P[2]); x=T.tr([(5,0)])[0][0]; T.pinta(m&(T.xx>x),P[1]); T.pinta(m&~np.roll(m,-1,0),P[1]); T.pinta(m&(T.xx>x)&~np.roll(m,-1,0),P[0])
            s.pelos(m,P,[(-3,yb-1,-5,h*.7,3),(-7,yb-1,-5,h*.8,3),(-11,yb,-4,h*.8,3),(-5,yb+1,-7,h*.8,1),(1,yb-1,5,h*.7,1 if not g2 else 2),(5,yb-1,5,h*.8,1 if not g2 else 2),(9,yb,4,h*.8,1)],1.4)
            if s.x.get('bigode')=='caido': T.pinta(T.mask([(-1.6,yb-1.4),(1.,yb-1.4),(.2,yb+h*.4),(-.8,yb+h*.4)],False),P[0],m)
        if tipo=='mosca':
            m=T.mask([(-6,29.4),(4,29.4),(5.4,33),(3,q+1.6),(-4,q+1.6),(-7,33)]); T.pinta(m,P[1]); s.pelos(m,P,[(-5,29.5,1,5,2),(-2,29.5,.5,6,2),(3,30,-.5,6,0)],1.6)
        if tipo=='fina':
            m=big(19,9.5,2.6)&livre; T.pinta(m,P[1]); s.pelos(m,P,[(-2,19,-5,1,2),(2,19.4,5,1.4,0)],1.4)
            m=T.mask([(-6,30),(-1,29),(4,30),(6,33.6),(3,q+2.4),(-3,q+2.4),(-8,33.6)]); T.pinta(m,P[1]); s.pelos(m,P,[(-5,30,1,5,2),(-2,30,.5,6,2),(3,31,-.5,5,0)],1.6)
        if tipo in('cheia','cavanhaque'):
            if tipo=='cheia':
                m=T.mask([(-28-a,2),(-24.5-a,3),(-23,12),(-16,18.4),(-8,17.4),(-1,17.6),(7,17.4),(17,18.4),(25,12),(27+a,1),(32.5+a,0),(31+a,14),(25.5,26),(15.5,35),(6,q+4),(-6,q+4),(-14.5,34),(-23.5,25.5),(-28-a,14)])
            else:
                m=T.mask([(-1,17.2),(-7,16.8),(-14.5,20),(-17,26),(-13.5,33.5),(-6,q+3),(5,q+3),(13.5,33.5),(16.5,26),(13.5,20),(6,16.8)])
            m&=livre
            oco=T.mask([(-13,22.5),(-9.6,22.6),(-8,26),(-9.6,28.6),(-13,27)])|T.mask([(12,22.5),(8,22.6),(6.6,26),(8,28.6),(12,27)]) if tipo=='cheia' else T.mask([(-12.4,22.6),(-8,20.4),(-1,20.8),(7,20.4),(11.4,22.6),(11.4,27),(6,29.4),(-1,28.6),(-7,29.4),(-12.4,27)]); m=m if tipo=='cheia' else m&~oco
            m0=m; T.pinta(m,P[1]); cx=T.tr([(0,20)])[0][0]; T.pinta(m&(T.xx>cx+13),P[0])
            s.pelos(m,P,[(-26,8,2,7,2),(-24,15,3,7,2),(-20,20,3,7,2),(-16,25,3,7,2),(-11,29,3,6,2),(-5,31,1.5,6,2),(-10,18.4,-4,3,2),(-4,18,-6,1.6,2),(1,31.5,0,6,2),(6,30,-1.4,6,0),(11,28,-2,7,0),(3,18.4,6,1.8,0),(-19,27,2,4,0),(-13,33,3,3,0)] if tipo=='cheia' else [(-4,18,-6,2,2),(-13,22,0,6,2),(-10,29,3,5,2),(-5,31,1.5,6,2),(0,31.5,0,6,2),(5,30,-1,6,0),(12,22,1,6,0),(3,18.4,6,2,0)],1.8)
        if tipo=='longa':
            fim=q+20
            m=T.mask([(-28,3),(-25,4),(-22,13),(-14,17.4),(-6,16.4),(-1,17),(5,16.4),(16,17.4),(25,13),(28.5,2),(32,1),(31,16),(27,28),(21,38),(16,44),(11,fim-4),(7,fim-1),(4,fim+3),(0,fim-1),(-4,fim-4),(-10,46),(-16,40),(-22,31),(-26.5,20),(-28,12)])&livre
            T.pinta(m,P[2]); cx=T.tr([(0,20)])[0][0]; T.pinta(m&T.mask([(13,14),(34,0),(34,30),(20,46),(8,60),(6,50),(12,36)]),P[1])
            L=[(-25,8,3,9,3),(-23,17,4,10,3),(-18,20,3,11,1),(-17,25,4,12,3),(-12,24,2,12,1),(-11,29,3,13,3),(-6,32,2,14,3),(-13,37,4,9,1),(-3,33,1,12,1),(0,34,1,14,3),(4,32,0,14,1),(-5,46,3,8,1),(1,46,1,9,2),(8,30,-1,13,2),(12,27,-2,13,0),(17,22,-2,13,2),(21,20,-2,12,0),(26,8,-1,12,0),(9,44,-3,9,0),(15,36,-3,9,0),(-9,17.4,-7,4,3),(-3,17.6,-8,2.6,3),(3,17.6,8,2.6,1),(8,18,8,4,1),(-5,19.4,-6,3,1)]
            s.pelos(m,P,L,2.6)

    # ---- olhos
    def olhos_grandes(s):
        """Olho do super close: as mesmas medidas, com pálpebra, íris em três tons e brilho."""
        T,S,E,g=s.T,s.S,s.E,s.g; s.cam(1.25); z=T.z; iris=hexs(g['iris'])[0]; cil=_mix(S[0],hexs('#0C070B')[0],.62); br=hexs('#D2C8B2')[0]; brs=hexs('#A2979A')[0]; pr=hexs('#0B0709')[0]
        gx=np.clip(s.olhar[0]+E['olhar'][0],-1,1)*T.e; gy=np.clip(s.olhar[1]+E['olhar'][1],-1,1)
        for lado,x0,hw in((-1,-14,6.),(1,13,6.4)):
            ab=E['ab']*.86*g.get('olho',1.)*(1-.18*min(0,gy)-.22*max(0,gy))*(1,.45,0)[s.piscar]; al=3.7*ab; bx=2.1-E['inf']*.85; f=lado
            cima=[(x0-f*hw,.7),(x0-f*hw*.62,-al*.78),(x0,-al),(x0+f*hw*.6,-al*.72),(x0+f*hw,-.1)]; baixo=[(x0+f*hw*.6,bx*.78),(x0,bx),(x0-f*hw*.6,bx*.8)]
            if ab<=0: T.pinta(T.fita([(x0-f*hw,.6),(x0-f*2,1.9),(x0+f*3,1.7),(x0+f*(hw+1.2),-.1)],[.5,1.1,1.1,.4]),cil); T.pinta(T.fita([(x0-hw*.7,-2.4),(x0,-3.2),(x0+hw*.7,-2.4)],[.3,.7,.3]),S[2]); continue
            if E['ab']>.55 and not g.get('liso'): T.pinta(T.fita([(x0-f*hw*.7,-al-1.6),(x0,-al-2.7),(x0+f*hw*.8,-al-1.4)],[.3,.8,.3]),S[2])
            T.pinta(T.fita([(x0-hw*.75,bx+.5),(x0,bx+1.3),(x0+hw*.75,bx+.5)],[.3,.9,.3]),S[2]); m=T.mask(cima+baixo); T.pinta(m,br); c=T.tr([(x0,0)])[0]; T.pinta(m&(T.xx>c[0]+hw*z*.45),brs); T.pinta(m&~np.roll(m,int(z*.9),0),brs)
            cx,cy=c[0]+gx*2.9*z,c[1]+(gy*1.5-.5)*z; d=np.hypot(T.xx-cx,T.yy-cy)/z; T.pinta(m&(d<3.05),iris*.5); T.pinta(m&(d<2.6),iris); T.pinta(m&(d<2.6)&(T.yy>cy+.8*z),_mix(iris,br,.22)); T.pinta(m&(d<2.7)&(T.yy<cy-1.3*z),iris*.55); T.pinta(m&(d<1.25),pr)
            q=(np.abs(T.xx-(cx-1.3*z))<.55*z)&(np.abs(T.yy-(cy-1.1*z*min(1,ab)))<.55*z); T.pinta(q&m,hexs('#F6F0DE')[0]); T.pinta(T.fita([(x0-f*hw,.8),(x0-f*hw*.62,-al*.78-.4),(x0,-al-.45),(x0+f*hw*.6,-al*.72-.5),(x0+f*(hw+1.2),-.7)],[.4,1.1,1.5,1.5,.5]),cil)
            if g.get('fem'): T.pinta(T.fita([(x0+f*hw*.7,-al*.6-.6),(x0+f*(hw+2.2),-2.4)],[1.,.3]),cil)
    def olhos(s):
        if s.T.z>1.3: return s.olhos_grandes()
        T,S,E,g=s.T,s.S,s.E,s.g; s.cam(1.25); iris=hexs(g['iris'])[0]; cil=_mix(S[0],hexs('#0C070B')[0],.62); br=hexs('#D2C8B2')[0]; brs=hexs('#A2979A')[0]
        gx=np.clip(s.olhar[0]+E['olhar'][0],-1,1)*T.e; gy=np.clip(s.olhar[1]+E['olhar'][1],-1,1)
        s.olho=[]
        for lado,x0,hw in((-1,-14,5.5),(1,13,6.)):
            c=T.tr([(x0,0)])[0]; cx=int(np.floor(c[0])); cy=int(np.floor(c[1])); s.olho.append((cx,cy))
            ab=E['ab']*.82*g.get('olho',1.)*(1+.18*min(0,gy)*-1-.22*max(0,gy)); ab*=(1,.45,0)[s.piscar]; fora=lado*T.e
            cols=range(-int(round(hw)),int(round(hw))+1); ix=round(gx*3); iy=round(gy*1.6)
            def pt(i,j,cor):
                x,y=cx+i,cy+j
                if 0<=x<T.w and 0<=y<T.h: T.img[y,x]=cor
            # concha do olho
            for i in cols:
                u=abs(i)/(hw+.6); cu=1-u**2.4; cd=1-u**2.8; cu=1 if abs(i)<=2 else cu; yu=int(np.floor(-3.4*ab*cu+(0 if ab else 1.4*cu)+.5)); yl=int(round((1.9-E['inf'])*cd)) if ab else 0
                if ab==0:
                    pt(i,yu+1,cil); pt(i,yu,S[2]) if abs(i)<hw-1 else None; continue
                for j in range(yu,max(yl,yu)+1):
                    d2=(i-ix+.5)**2+(j-iy+.5)**2; cor=br if (i<=hw*.5) else brs
                    if j==yu: cor=brs
                    if d2<=(9. if not s.g.get('crianca') else 12.):
                        cor=iris if d2<=4.6 else iris*.6
                        if j<=iy-2 or (j==yu): cor=iris*.5
                        elif j>=iy+1 and d2<=4.6: cor=_mix(iris,br,.14)
                        if i-ix in(-1,0) and -2<=j-iy<=0: cor=hexs('#0B0709')[0]
                    pt(i,j,cor)
                pt(i,yu-1,cil)
                if i*fora>-1 and abs(i)<hw and ab>.4: pt(i,yu-2,_mix(cil,S[1],.45))
                if abs(i)<=hw-3 and E['ab']>.55 and not g.get('liso'): pt(i,yu-4 if ab>.6 else yu-3,S[2])
                if abs(i)<hw-1: pt(i,max(yl,yu)+1,S[2])
            if g.get('fem') and s.piscar<2: pt(int(fora*(round(hw)+1)),-2,cil); pt(int(fora*(round(hw)+2)),-3 if ab>.4 else -2,cil)
            if ab:
                pt(int(fora*(round(hw)+1)),-1 if ab>.4 else 0,cil)
                yu0=int(np.floor(-3.4*ab+.5)); hy=max(yu0,iy-2)
                if ab>.4: pt(ix-2,min(hy+1,iy-1),hexs('#EDE5D0')[0])
    def sobrancelhas(s):
        T,E,g=s.T,s.E,s.g; s.cam(1.2); esp=g.get('sob',3.2)
        P=s.cor_sob()
        for lado,x0 in((-1,-14),(1,13)):
            d=E['d'] if lado>0 else (-E['d']*.35 if E['d'] else 0); tt=g.get('teto'); y=-8.4+g.get('sob_y',0)+E['sy']+d+s.sobr_x[(lado>0)]; y=max(y,tt) if tt is not None else y
            I,O=(x0-lado*7,y+E['si']),(x0+lado*8,y+E['so']+1.2); M=(x0+lado*1.5,y-1.6+(E['si']+E['so'])*.4)
            m=T.fita([I,M,O],[esp*1.05,esp*1.1,1.]); T.pinta(m,P[1]); k=m&~np.roll(m,1,0); T.pinta(k,P[2]) if lado*T.e<0 else None
    def cor_sob(s): return hexs(*s.g['sob_cor']) if 'sob_cor' in s.g else s.bar if s.g['cabelo']=='careca' else s.pal
    def oculos(s): s.oculos_da_ficha(); s.vestes(0)
    def vestes(s,lado):
        """O que se veste por cima do rosto sem ser da ficha (gente_veste.py)."""
        for n,f in NO_CLOSE.items():
            if _tem(s.x.get(n)): f[lado](s,s.x[n])
    def oculos_da_ficha(s):
        T,g=s.T,s.g; o=g.get('oculos')
        if not o: return
        s.cam(1.25); a=g.get('larg',0)
        if o=='aviador':
            ar=hexs('#2A2022')[0]; le=hexs('#7A3F3C')[0]
            for x0,d,l in((-14,-1,.95),(13,1,1.)):
                p=[(x0-d*9*l,-6.4),(x0,-7),(x0+d*10*l,-6.4),(x0+d*11*l,0),(x0+d*8*l,8.4),(x0+d*2,10.6),(x0-d*5*l,7.8),(x0-d*9.4*l,0)]
                m=T.mask(p); T.img[m]=_mix(T.img[m],le,.72); b=m&~(np.roll(m,1,0)&np.roll(m,-1,0)&np.roll(m,1,1)&np.roll(m,-1,1));
                T.pinta(b,ar); T.pinta(m&~np.roll(m,1,0),ar); T.pinta(np.roll(m&~np.roll(m,1,0),1,0),ar); T.pinta(m&~np.roll(m,T.e*d*-1,1),ar); T.pinta(m&~np.roll(m,-T.e*d,1),ar)
                c=T.tr([(x0-T.e*4,-1.4)])[0]; i,j=int(c[0]),int(c[1])
                for n in range(3): T.img[j+2-n,i+n]=hexs('#B9786C')[0]
            T.traco([(-5,-4),(0,-5),(4,-4)],ar,1.8); T.traco([(-5,-1),(0,-1.8),(4,-1)],ar)
            T.traco([(22.5,-3.4),(30+a,-4.4),(34+a,-3)],ar,2.2); T.traco([(-23.4,-3.4),(-27-a,-3.4)],ar,2.)
        if o=='redondo':
            ar=hexs(g.get('aro','#CFC8B0'))[0]; so=ar*.7
            for x0,l in((-14,9.2),(13,9.8)):
                th=np.linspace(0,2*np.pi,20,False); T.pinta(T.linha(np.stack([x0+l*np.cos(np.r_[th,0]),1+9.4*np.sin(np.r_[th,0])],1)),ar)
                T.traco([(x0+l*np.cos(t),1+9.4*np.sin(t)) for t in np.linspace(.2,1.9,8)],so)
            T.traco([(-4.8,-1),(-.6,-2.6),(3.2,-1)],ar); T.traco([(22.8,-1),(30,-2.6),(34,-2)],so); T.traco([(-23.2,-1),(-27.5,-1.4)],ar)

    # ---- cabelo
    def mecha(s,p,larg,n,m=None):
        """Mecha chata: um tom, 1 px de sombra na borda de baixo e um fio de luz no meio; n: tom na rampa."""
        T,P=s.T,s.pal; p=np.asarray(p,float); l=[larg*.7,larg*1.1,larg*.9,.4] if len(p)==4 else [larg*.7,larg,.4]; n=int(np.clip(n,1,3)); f=T.fita(p,l)
        if m is not None: f&=m
        T.pinta(f,P[n]); T.pinta(f&~np.roll(np.roll(f,-1,0),-1,1),P[n-1])
        c=curva(p,False); k=len(c); d=np.gradient(c,axis=0); d/=np.maximum(np.hypot(*d.T),1e-6)[:,None]; o=np.stack([d[:,1],-d[:,0]],1); o*=np.where(o@[-.8,-.6]<0,-1,1)[:,None]
        for x,i,j in ((.24,.12,.62),) if larg<7 else ((.30,.10,.55),(-.02,.35,.85)):
            q=(c+o*larg*x)[int(k*i):int(k*j)]
            if len(q)>2: T.pinta(T.linha(q,False),P[n+1 if x>0 else n-1],f)
    def tapa(s,sil):
        """Fecha frestas entre mechas: fundo não aparece dentro do cabelo."""
        T=s.T; m=T.mask(sil) if not isinstance(sil,np.ndarray) else sil; f=~T.m; y0=T.tr([(0,-8)])[0][1]
        c=T.m; cima=np.maximum.accumulate(c,0); esq=np.maximum.accumulate(c,1); dir_=np.maximum.accumulate(c[:,::-1],1)[:,::-1]; g=f&cima&esq&dir_&(T.yy<y0)
        d=lambda a:a|np.roll(a,1,0)|np.roll(a,-1,0)|np.roll(a,1,1)|np.roll(a,-1,1); e=~d(d(d(~d(d(d(T.m))))))   # fechamento de 3 px
        T.pinta(g&e,s.pal[1])
    def cachos(s,sil,passo,r,sem):
        """Cabelo crespo: tufos chatos, com sombra em meia-lua embaixo e um risco de luz em cima."""
        T,P=s.T,s.pal; g=np.random.default_rng(sem); T.pinta(sil,P[1]); c0=T.tr([(2,-30)])[0]
        for j,y in enumerate(np.arange(-56,30,passo)):
            for x in np.arange(-48+(j%2)*passo/2,52,passo):
                x1,y1=x+g.uniform(-.35,.35)*passo,y+g.uniform(-.35,.35)*passo; R=r*g.uniform(.75,1.25)*T.z; v,v2=g.random(2); c=T.tr([(x1,y1)])[0]; i,k=int(c[0]),int(c[1])
                if not(0<=i<T.w and 0<=k<T.h and sil[k,i]): continue
                u=((c[0]-c0[0])/36+(c[1]-c0[1])/70)/T.z+(v-.5)*.7; n=2 if u<.12 else 1
                f=(T.xx-c[0])**2+((T.yy-c[1])*1.12)**2<R*R; T.pinta(f,P[n]); T.pinta(f&~np.roll(np.roll(f,-1,0),-1,1),P[n-1])
                if u<-.12 and v2<.8 or u<.35 and v2<.3:
                    th=np.linspace(np.pi*(1.02+.1*v),np.pi*(1.5+.25*v),7); T.pinta(_arco(T,c,R-1.3,th),P[n+1],f)
    def base(s): pass
    suf=''
    def cabelo_tras(s):
        f=s.g.get('tras'+s.suf)
        if f: s.cam(.7,cabelo=True); f(s)
    def cabelo_frente(s):
        f=s.g.get('frente'+s.suf)
        if f: s.cam(1.,cabelo=True); f(s)
    # ---- acessórios e gotas (extras)
    def acessorios(s):
        T,x,S=s.T,s.x,s.S; e=T.e
        if s.g.get('argola'):
            s.cam(.7)
            for a in((-29.6,35) if s.suf=='' else (1,)): th=np.linspace(0,2*np.pi,14); T.pinta(T.linha(np.stack([a+4*np.cos(th),(17 if s.suf=='' else 26)+5*np.sin(th)],1)),hexs('#E0B13C')[0]); T.ponto(a+3,20 if s.suf=='' else 29,hexs('#9C6726')[0])
        if ('flor' in x or s.g.get('extra_fixo')=='flor') and x.get('flor',1) is not False and s.suf=='':
            from rosto_elenco import flor; s.cam(1,cabelo=True); f=x.get('flor',0); flor(s,dy=0 if f is True else f)
        if 'fone' in x:
            pr=hexs('#111219','#292B36','#403C40'); br=hexs('#9A9189','#C2B89E','#DAD0B0','#EFE7CB'); ve=hexs('#56111A','#8A1B23','#B02C2A','#C9493A'); s.cam(1)
            if s.suf=='':
                T.traco([(-34,-6),(-34,-26),(-22,-42),(3,-48.4),(28,-42),(40,-26),(40,-6)],br[1],4.4); T.traco([(-35,-8),(-35,-26),(-23,-43),(3,-49.6)],br[3],1.6); T.traco([(24,-43),(40.6,-26),(41,-8)],br[0],1.8)
                for a,n in((-33,1),(40,0)): T.pinta(T.mask([(a-6,-9),(a+4,-10),(a+6,0),(a+4,10),(a-6,9),(a-7,0)]),ve[n+1]); T.pinta(T.mask([(a-6,-9),(a-1,-9.6),(a-1,9.6),(a-6,9),(a-7,0)]),ve[n+2 if n else 0] if a<0 else ve[0])
                T.traco([(-34,9),(-33,20),(-24,28),(-14,28)],pr[1],1.8); T.pinta(T.mask([(-17,25.6),(-10,25.6),(-9,28),(-10,30.4),(-17,30.4)]),pr[0]); T.ponto(-15,26.6,pr[2])
            else:
                T.traco([(4,-8),(2,-28),(0,-47)],br[1],4.4); T.traco([(2.4,-8),(.4,-28),(-1.4,-47)],br[3],1.4); T.pinta(T.mask([(-5,-8),(4,-11),(12,-7),(13,2),(8,10),(-1,11),(-6,3)]),ve[2]); T.pinta(T.mask([(-2,-5),(4,-7),(8,-3),(8,3),(4,7),(-1,6)]),ve[1]); T.traco([(-3,8),(-10,20),(-20,26)],pr[1],1.8); T.pinta(T.mask([(-25,23.6),(-19,23.6),(-18,26),(-19,28.6),(-25,28.6)]),pr[0])
        if 'lupa' in x:   # lupa de cabeça: x['lupa']='baixa' ou 'alta'
            pr=hexs('#111219','#1B1D27','#292B36','#403C40'); me=hexs('#5C5B60','#9C9682','#C2BA9E'); vi=hexs('#A9C2C4')[0]; s.cam(1.15); lado=s.suf!=''; alta=x['lupa']=='alta'
            if not lado:
                T.traco([(-28,-20),(-14,-24.6),(3,-26),(20,-24.6),(33,-19)],pr[1],5.4); T.traco([(-28,-22),(-14,-26.6),(3,-28)],pr[3],1.2); dy=-22 if alta else 0
                T.traco([(-26,-20),(-27,-8+dy),(-22,-7+dy)],me[0],1.8); T.traco([(31,-19),(30,-8+dy),(24,-7+dy)],me[0],1.8)
                for a in(-13.6,12.8):
                    m=T.mask([(a-10.4,-8+dy),(a+10.4,-8+dy),(a+11,1+dy),(a+8,9.6+dy),(a-8,9.6+dy),(a-11,1+dy)]); b=m&~(np.roll(m,2,0)&np.roll(m,-2,0)&np.roll(m,2,1)&np.roll(m,-2,1)); T.img[m]=_mix(T.img[m],vi,.34 if not alta else .5); T.pinta(b,pr[1]); T.pinta(m&~np.roll(m,1,0),pr[3])
                    c=T.tr([(a-4*e,-3+dy)])[0]
                    for n in range(5): T.img[int(c[1])+4-n,int(c[0])+n]=hexs('#EFE7CB')[0]
                T.traco([(-3.4,-2+dy),(2.4,-2+dy)],pr[1],2.4)
            else:
                T.traco([(-27,-20),(-8,-23),(12,-21),(26,-14)],pr[1],5.4); T.traco([(-26,-22),(-8,-25),(12,-23)],pr[3],1.2); p=[(-34,-7),(-29,-8),(-28,8),(-33,7)] if not alta else [(-40,-33),(-26,-31),(-26,-27),(-41,-28)]; T.traco([(-18,-20),(-29,-9 if not alta else -29)],me[0],1.8); T.pinta(T.mask(p,False),pr[1]); T.pinta(T.mask([(-32.6,-5.4),(-30.6,-5.8),(-30,6),(-31.8,5.4)] if not alta else [(-38,-31.6),(-28,-30),(-28,-28.6),(-39,-29.6)],False),vi)
        if 'suor' in x:   # posição 0..1 descendo pela têmpora
            s.cam(1.1); y0=-18 if s.g.get('teto') is None else -5; y=y0+(16-y0)*float(x['suor']); a=-24 if s.suf=='' else -14; ag=hexs('#7FA6B4','#B9D4D6','#EFF4EA'); T.pinta(T.mask([(a,y-4),(a+2,y),(a+1.4,y+2.4),(a-1.4,y+2.4),(a-2,y)]),ag[1]); T.ponto(a+1,y+1.4,ag[0]); T.ponto(a-1,y,ag[2])
        if 'lagrima' in x or s.E['nome']=='emocionado':   # brilho no olho e uma gota que desce
            ag=hexs('#7FA6B4','#B9D4D6','#EFF4EA'); f=float(x.get('lagrima',-1)); s.cam(1.25)
            for a in((-14,13) if s.suf=='' else (-22,)):
                yo=2 if s.E['inf']<1 else 1
                for i in(-3,-2,-1,0,1,2): T.ponto(a+i,yo,ag[1 if i%2 else 2],T.m)
            if f>=0:
                a=-17.5 if s.suf=='' else -20; y=4+22*f; T.traco([(a,3),(a-.6,max(3.5,y-1))],_mix(ag[1],S[4],.5)); T.pinta(T.mask([(a-.6,y-3),(a+1.4,y),(a+.8,y+2.2),(a-1.8,y+2.2),(a-2.4,y)]),ag[1]); T.ponto(a-1.4,y,ag[2]); T.ponto(a+.6,y+1.4,ag[0])
        if 'farinha' in x:
            s.cam(1.2); fa=hexs('#EFE7CB')[0]
            for a,b,l in((-19,9,3.4),(-9,5,1.6),(16,-13,3.),(9,15,1.8),(-20,-14,2.2)): m=T.mask([(a-l,b),(a,b-l*.6),(a+l,b),(a,b+l*.7)]); T.pinta(m,_mix(fa,s.S[3],.25),s.cara)
        if 'farelo' in x:
            s.cam(1.1,True); g=np.random.default_rng(6)
            for a,b in zip(g.uniform(-9,8,11),g.uniform(25,42,11)): T.ponto(a-(18 if s.suf else 0),b,hexs('#D9B257' if a<1 else '#B8842E')[0],T.m); T.ponto(a+1-(18 if s.suf else 0),b,hexs('#9C6726')[0],T.m) if a<2 else None
    def tudo(s):
        s.cranio(); s.orelhas(); s.bochecha(); s.nariz(); s.boca_(); s.barba(); s.olhos(); s.sobrancelhas(); s.cabelo_frente(); s.oculos(); s.acessorios()

def _arco(T,c,r,th):
    m=np.zeros((T.h,T.w),bool)
    for t in np.linspace(th[0],th[-1],int(r*3)+2):
        i,j=int(c[0]+r*np.cos(t)),int(c[1]+r*np.sin(t))
        if 0<=i<T.w and 0<=j<T.h: m[j,i]=True
    return m

# ---- corpo
class Corpo:
    def __init__(s,T,q,resp,sem=()):
        s.T,s.q,s.g=T,q,GENTE[q]; s.sem,s.mangas,s.xadrez,s.barra=sem,{},False,None; s.S=PELE[s.g['pele']]
        def f(p):
            kx,ky=s.g.get('corpo',(1,1)); x=(p[:,0]-44)*K; x=np.where(np.abs(x)<22,x*(1-(1-kx)*.45),np.sign(x)*(22*(1-(1-kx)*.45)+(np.abs(x)-22)*(kx*1.0 if kx<1 else kx))); y=(p[:,1]-39)*K; y=np.where(y>0,y*ky+np.maximum(0,y-95)*(1-ky)*4,y); return np.stack([x,y-resp*np.clip(1-y/90,0,1)],1)*T.z
        T.f=f; T.u=K
    def pano(s,pts,cor,sombra=0.,dobras=(),clara=0.,suave=True,cortes=(.12,.36,.66,.92),onda=1.):
        """Peça de roupa: faixas de luz da esquerda para a direita da tela, mais dobras."""
        T=s.T; m=T.mask(pts,suave); r=PANO[cor] if isinstance(cor,str) else cor
        an=m.any(1); xl=np.where(an,m.argmax(1),0).astype(float); xr=np.where(an,T.w-m[:,::-1].argmax(1),1).astype(float)
        for v in(xl,xr):   # borda serrilhada não pode serrilhar o plano de luz
            v[:]=np.convolve(np.pad(v,4,'edge'),np.ones(9)/9,'valid')
        yo=T.yy-T.oy; onda=onda*min(1.,(np.median((xr-xl)[an]) if an.any() else 0)/46.)**2; t=.86-.68*((T.xx-xl[:,None]+onda*(3.2*np.sin(yo/15.+1)+1.6*np.sin(yo/6.3))+onda*yo*.05)/np.maximum(xr-xl,1)[:,None])-sombra+clara
        for d in dobras:
            l=1.6*np.sin(np.linspace(.25,2.9,len(d)))+.5; b=T.fita(np.array(d,float),l/1.); t=t-.32*b; t=t+.16*(T.fita(np.array(d,float)-[T.e*.34,.36],l*.8)&~b)
        T.pinta(m,r[np.digitize(t,cortes)]); return m
    def pesco(s,larg=5.,y=43):
        """Pescoço com a sombra do queixo."""
        T=s.T; m=T.mask([(44-larg,30),(44+larg,30),(44+larg,36),(44+larg+1.2,39.5),(44+larg+2,y),(44-larg-2,y),(44-larg-1,39.5),(44-larg,36)],True)
        S=s.S; cx=T.tr([(44,39)])[0][0]; T.pinta(m,S[2]); T.pinta(m&(T.xx<cx-4),_mix(S[2],S[3],.6)); T.pinta(m&(T.xx>cx+7),S[1]); s.mp=m
        T.pinta(T.mask([(37,33),(51,33),(51,38),(48,40.2),(44,40.8),(40,39.4),(38,37)]),S[1],m); T.pinta(T.mask([(47,33),(52,33),(52,41),(49.5,40),(47,37)]),S[0],m)

def _sombra_chao(T): pass

def _tela(espelho,perto):
    if perto<=1.: return Tela(W,H,ANC[0],ANC[1],espelho)
    d=round(2*perto); T=Tela(W+40,400,110+(d if not espelho else -d),round(142+43*perto),espelho); T.z=perto; return T
# cada desenho destes tem o tamanho da tela (1,7 MB na horizontal): o limite é o que um vídeo longo pode ocupar em cada processo
@lru_cache(maxsize=32)
def _corpo(q,vista,resp,espelho,traje,perto,sem=(),baixo=False):
    T=_tela(espelho,perto); c=Corpo(T,q,resp,sem); GENTE[q]['roupa'+traje](c,vista)
    if baixo: rosto_luz.pescoco(c)
    return T.img,T.m
def _traje(q,extras): return next(('_'+k for k,_ in extras if 'roupa_'+k in GENTE[q]),'')
def mangas(q,vista,traje=''):
    """{'dir', 'esq'}: (cor, manga comprida?, xadrez?, rampa do friso da manga ou None) de cada braço que a roupa desenha."""
    c=Corpo(_tela(False,1.),q,0,('dir','esq')); GENTE[q]['roupa'+traje](c,vista); return {k:(*v,c.xadrez,c.barra) for k,v in c.mangas.items()}

@lru_cache(maxsize=128)
def _busto(q,vista,boca,olhar,piscar,expr,cab,cabelo,resp,espelho,falando,extras,sobr,giro,perto,sem=()):
    if q=='gato':
        import rosto_gato as RG; i,m=RG.gato(W,H,ANC,expr,boca,olhar,piscar,cab,resp//2,espelho,extras); i.setflags(write=False); m.setflags(write=False); return i,m,ANC
    T=_tela(espelho,perto); E=dict(EXPR['feliz' if expr=='rindo' else expr],nome=expr); E['ang']=E['ang']+giro; cb=(cab[0]+E['cab'][0],cab[1]+E['cab'][1]); cc=(cabelo[0]+E['cab'][0],cabelo[1]+E['cab'][1])
    if vista=='lado': from rosto_lado import Perfil as C
    else: C=Cabeca
    h=C(T,q,E,cb,cc,boca,olhar,piscar,boca==0 and not falando,-(resp>1),extras,sobr)
    h.base(); h.cabelo_tras(); bi,bm=_corpo(q,vista,min(resp,1),espelho,_traje(q,extras),perto,sem,rosto_luz.de_baixo(h)); T.img[bm]=bi[bm]; T.m|=bm
    h.tudo(); T.img.setflags(write=False); T.m.setflags(write=False); return T.img,T.m,(T.ox,T.oy)

@lru_cache(maxsize=128)
def _com_mao(k,maos):
    import rosto_mao; L=rosto_mao.lados(maos)
    if not L: return (*_busto(*k),())
    i,m,anc=_busto(*k,L if k[1]=='frente' else tuple(l for l in L if l=='dir')); e=EXPR['feliz' if k[5]=='rindo' else k[5]]['cab']; i,m,anc,C=rosto_mao.poe(i,m,anc,k[-1],k[0],maos,k[1],(k[6][0]+e[0],k[6][1]+e[1]),k[9],min(k[8],1),_traje(k[0],k[11])); i.setflags(write=False); m.setflags(write=False); return i,m,anc,C
def busto(quem,vista='frente',boca=0,olhar=(0,0),piscar=0,expressao='neutro',cabeca=(0,0),t=0.,espelho=False,cabelo=None,falando=False,extras=(),sobrancelha=(0,0),giro=0,perto=1.,mao=None,bigode=None,luz_de='esq',**_):
    """Close do personagem -> dict(img, m, ancora, maos). As matrizes vêm do cache: copie antes de alterar.
    luz_de='baixo' ou 'dir': de onde vem a luz (rosto_luz.py); sem isso, do alto à esquerda.
    mao='queixo' (ou dict, ou lista deles: rosto_mao.py) põe a mão na frente; `maos` são as caixas (x0, y0, x1, y1) delas em img e `rosto`, a do rosto sem as mãos.
    Quem tem desenho próprio e registrou o seu close (gente_elenco.registra_proprio) responde por si."""
    proprio=gente_elenco.PROPRIOS.get(quem,{}).get('close')
    rosto_luz.confere(quem,luz_de,bool(proprio) or quem=='gato')
    if luz_de=='dir': return rosto_luz.vira(busto(quem,vista,boca,olhar,piscar,expressao,cabeca,t,not espelho,cabelo,falando,extras,sobrancelha,giro,perto,mao,bigode,**_))
    if proprio: return proprio(vista=vista,boca=boca,olhar=olhar,piscar=piscar,expressao=expressao,cabeca=cabeca,t=t,espelho=espelho,giro=giro,perto=perto,mao=mao,**_)
    r=(t%3.6)/3.6; resp=0 if r<.42 else 1 if r<.5 or r>.92 else 2
    cb=(int(round(cabeca[0])),int(round(cabeca[1]))); cl=cb if cabelo is None else (int(round(cabelo[0])),int(round(cabelo[1])))
    x=dict(extras) if isinstance(extras,dict) else {k:True for k in ([extras] if isinstance(extras,str) else extras)}; x.update({n:_[n] for n in NO_CLOSE if n in _}); x=tuple(sorted((k,round(v,2) if isinstance(v,float) else v) for k,v in x.items()))
    if luz_de=='baixo' or dict(x).get('luz_de_baixo'): x=tuple(sorted({**{k:v for k,v in x if k!='luz_de_baixo'},'luz_de':'baixo'}.items(),key=lambda q:q[0]))      # o extra é o nome antigo da mesma coisa
    if bigode not in (None,'caido'): raise ValueError(f"bigode={bigode!r}: use 'caido' ou None")
    if bigode: x=tuple(sorted({**dict(x),'bigode':bigode}.items()))
    ol=(round(float(olhar[0])*3)/3,round(float(olhar[1])*2)/2)
    k=(quem,vista,int(boca),ol,int(piscar),expressao,cb,cl,resp,bool(espelho),bool(falando),x,tuple(int(round(v)) for v in sobrancelha),int(round(giro)),1. if vista=='lado' else round(float(perto)*20)/20); i,m,anc=_busto(*k); r=dict(img=i,m=m,ancora=anc,maos=())
    if mao:
        if quem=='gato': raise ValueError('mao: o close do gato não tem mão')
        import rosto_mao; l,c=np.where(m); n=l.min()+int(70*k[-1]); c=c[l<n]; r['rosto']=(int(c.min()),int(l.min()),int(c.max()),int(n)); r['img'],r['m'],r['ancora'],r['maos']=_com_mao(k,rosto_mao.normaliza(mao)); d=int(round(r['ancora'][0]-anc[0])); r['rosto']=(r['rosto'][0]+d,r['rosto'][1],r['rosto'][2]+d,r['rosto'][3])
    return r

def falar(quem,texto,t,dur,palavras=None,**k):
    """Close falando: boca no ritmo do texto, cabeça viva, piscada. Os argumentos de busto passam direto e mandam mais."""
    f=0<=t<dur; a=dict(boca=boca_da_fala(texto,t,dur,palavras),falando=f,piscar=pisca(t,quem),t=t); a.update(gesto('falar',t) if f else {}); a.update(k); return busto(quem,**a)
import gente_elenco   # registra o elenco em GENTE; fica no fim porque as peças de perfil usam Cabeca
