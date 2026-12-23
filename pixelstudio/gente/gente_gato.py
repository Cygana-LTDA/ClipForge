"""O gato caramelo: esqueleto próprio, de lado (olha para a esquerda) e sentado de frente. 1 unidade = 1/63 m, como as pessoas."""
import numpy as np
from math import sin,cos,pi,radians
from gente_tela import RAMPA,hexs
OLHO,PUP,FOC,CREME=hexs('#8CCB52')[0],hexs('#14100E')[0],hexs('#D08872')[0],'creme'
def _cabeca(T,x,y,s,frente,piscar=False,boca=0,susto=False):
    P=lambda a,b:(x+s*a,y+b); r='pelegato'
    if frente:
        for d in(-1,1): T.poli([P(d*6.2,-3),P(d*6.6,-9.6),P(d*1.8,-6.2)],r,.02 if d<0 else .22); T.poli([P(d*5.2,-4.4),P(d*5.6,-7.6),P(d*3.2,-6)],'coral',.2)
        T.poli([P(-7.4,.6),P(-6.6,-3.8),P(-3.4,-6.3),P(3.4,-6.3),P(6.6,-3.8),P(7.4,.6),P(5.4,4.4),P(0,6),P(-5.4,4.4)],r,-.02,sombra=.14)
        for a in(-2.,0,2.): T.risca([P(a,-6),P(a*.8,-3.6)],RAMPA[r][1],novo=False)
        T.poli([P(-3.4,1.6),P(3.4,1.6),P(3.6,4.),P(0,5.6),P(-3.6,4.)],CREME,-.12)
        for d in(-1,1):
            c=np.array(P(d*3.4,-.6))
            if piscar: T.risca([c+[-1.6,.4],c+[1.6,.4]],RAMPA[r][0])
            else: T.poli([c+[-2.,-1.9],c+[2.,-1.9],c+[2.,1.9],c+[-2.,1.9]],CREME,-.3); T.poli([c+[-1.7,-1.7],c+[1.7,-1.7],c+[1.7,1.7],c+[-1.7,1.7]],'dino',-.35); T.poli([c+[-.5 if not susto else -1,-1.7],c+[.7 if not susto else 1,-1.7],c+[.7 if not susto else 1,1.6],c+[-.5 if not susto else -1,1.6]],'shoe',.3)
        T.poli([P(-1.,1.4),P(1.,1.4),P(0,2.7)],'coral',.05); T.risca([P(-1.6,4),P(0,3.2),P(1.6,4)],RAMPA[r][1],novo=False)
        for d in(-1,1): T.risca([P(d*5,2.6),P(d*9.4,2.)],RAMPA['white'][4]); T.risca([P(d*5,3.6),P(d*9.,4.6)],RAMPA['white'][3])
    else:
        T.poli([P(-.4,-4.6),P(-1.,-9.4),P(3.4,-5.6)],r,.12); T.poli([P(2.4,-4.8),P(4.4,-9.4),P(6,-3.6)],r,.0)
        T.poli([P(-7,1.6),P(-6.4,-1.2),P(-4.4,-4.2),P(-.6,-6),P(4,-5.4),P(6.8,-1.6),P(6.6,2.6),P(3.6,5),P(-2.6,5),P(-6.,3.8)],r,.0,sombra=.12); T.poli([P(-7,1.6),P(-3.4,1),P(-2.4,4.8),P(-6,3.8)],CREME,-.1)
        T.risca([P(0,-5.6),P(.4,-3.4)],RAMPA[r][1],novo=False); T.risca([P(2.4,-5.4),P(2.6,-3)],RAMPA[r][1],novo=False)
        c=np.array(P(-3.2,-1.2))
        if piscar: T.risca([c+[-1.2,.4],c+[1.2,.4]],RAMPA[r][0])
        else: T.poli([c+[-1.5,-1.6],c+[1.4,-1.6],c+[1.4,1.5],c+[-1.5,1.5]],'dino',-.35); T.poli([c+[-1.2*s-.2,-1.6],c+[-1.2*s+1.,-1.6],c+[-1.2*s+1.,1.5],c+[-1.2*s-.2,1.5]],'shoe',.3)
        T.px([tuple(np.floor(P(-7,1.2)))],FOC); T.risca([P(-6,3),P(-3.6,3.2)],RAMPA[r][1],novo=False); T.risca([P(-4,2.4),P(-8.6,3.4)],RAMPA['white'][4]); T.risca([P(-4,3),P(-8,5)],RAMPA['white'][3])
def _listras(T,m,cx,x,s,ang=0.):
    xs=np.arange(cx[1].start,cx[1].stop)[None]/T.E-46-x; yy=np.arange(cx[0].start,cx[0].stop)[:,None]; topo=np.where(m.any(0),m.argmax(0),999)[None]; k=m&((yy-cx[0].start-topo)<4.2*T.E)&(((xs*s+.25*(yy-cx[0].start-topo)/T.E)%5.)<1.25); T.img[cx][k]=RAMPA['pelegato'][1]
def _rabo(T,p,s,t,alto=1.,T0=1.6):
    a=np.array(p); w=sin(2*pi*t/T0); T.tubo([a,a+[s*8,-6*alto],a+[s*(9+3*w),-16*alto]],[(0,1.8),(1,1.7),(2,1.5)],'pelegato',.10,raio=6.); q=a+[s*(9+3*w),-16*alto]; T.tubo([q+[-.8*w*s,2.6],q],[(0,1.5),(1,1.4)],'pelegato',.45)
def desenha_gato(T,acao,t,x,espelho,piscar):
    """Ações: andar, correr, sentado, parado, deitado, dormindo, pular, caixa, susto. Âncora = chão embaixo do corpo (44,5; 128)."""
    s=-1 if espelho else 1; X,Y=44.5,128.; r='pelegato'; P=lambda a,b: np.array([X+s*a,Y-b]); B=lambda *q,**k: None
    def corpo(a,m,b,w=(7.4,8.4,7.6),sh=.0):
        J=[np.array(a),np.array(m),np.array(b)]; mk,cx=T.tubo(J,[(0,w[0]),(1,w[1]),(2,w[2])],r,sh,raio=8.,sombra=.1); _listras(T,mk,cx,X,s); return mk,cx
    def pata(q,p,frente,longe):
        j=(np.array(q)+np.array(p))/2+[s*(1.6 if not frente else -.8),0]; T.tubo([np.array(q),j,np.array(p)],[(0,3.6 if not frente else 2.6),(1,2.3),(2,1.9)],r,.30 if longe else .04,sombra=.06); T.tubo([np.array(p)+[s*.6,.2],np.array(p)+[-s*1.8,.2]],[(0,1.7),(1,1.6)],CREME,.25 if longe else -.05)
    if acao in('andar','correr','parado','em_pe'):
        cor=acao=='correr'; T_=.5 if cor else .8; p=(t/T_)%1 if acao in('andar','correr') else 0; D=11 if cor else 6.5; b=(1.4 if cor else .5)*sin(4*pi*p); mov=acao in('andar','correr')
        fases=[(.0,1,1),(.5,1,0),(.75 if not cor else .15,0,1),(.25 if not cor else .65,0,0)] # (fase, dianteira, longe)
        def ps(f):
            q=(p+f)%1.; 
            if q<.6: return D*(.5-q/.6),0.
            u=(q-.6)/.4; return -D*.5+D*u,3.4*sin(pi*u)
        for f,di,lo in fases:
            if lo: v,h=ps(f) if mov else (1.5,0); pata(P(-9 if di else 9,11+b),P((-9.5 if di else 10)-v,1.9+h),di,1)
        _rabo(T,P(13,14+b),s,t); corpo(P(-9,13.5+b),P(0,13.+.6*b),P(9.5,12.6-b*.4))
        T.tubo([P(-6,9.2+b),P(6,8.6)],[(0,3.),(1,3.)],CREME,.12)
        for f,di,lo in fases:
            if not lo: v,h=ps(f) if mov else (0,0); pata(P(-9 if di else 9,10.5+b),P((-9.5 if di else 10)-v,1.9+h),di,0)
        _cabeca(T,*P(-15,21+b+(.6 if sin(2*pi*t/3)>.3 else 0)),s,False,piscar)
    elif acao in('sentado','susto','falar','segurar'):
        su=acao=='susto'; b=.5*(sin(2*pi*t/3.)>0); w=sin(2*pi*t/2.2); a=P(9,3); T.tubo([a,P(15,2.6),P(13+1.5*w,8+3*abs(w))],[(0,2.),(1,1.9),(2,1.6)],r,.2,raio=5.); T.poli([P(-8.4,1),P(-8.6,8),P(-5.6,17+b),P(5.6,17+b),P(9.2,8),P(9.4,1),P(5,0),P(-5,0)],r,.0,sombra=.1)
        T.poli([P(-3.6,16),P(3.8,16),P(4.,6),P(0,3),P(-4,6)],CREME,-.02)
        for d in(-1,1): T.tubo([P(d*3,9),P(d*3,1.8)],[(0,2.5),(1,2.2)],r,.02 if d<0 else .2,sombra=.1); T.tubo([P(d*3-.8,1.6),P(d*3+.8,1.6)],[(0,1.8),(1,1.8)],CREME,-.05)
        for y in(7,11): T.risca([P(-8.6,y),P(-6.4,y+.8)],RAMPA[r][1],novo=False); T.risca([P(9.,y),P(6.8,y+.8)],RAMPA[r][1],novo=False)
        _cabeca(T,*P(0,22.5+b+(1.5 if su else 0)),s,True,piscar,susto=su)
    elif acao in('deitado','dormindo'):
        b=.7*(sin(2*pi*t/3.4)*.5+.5); T.tubo([P(12,3),P(4,1.9),P(-8,2.2)],[(0,2.2),(1,2.1),(2,1.7)],r,.22,raio=5.); mk,cx=T.poli([P(-11,1),P(-11.5,6),P(-6,11.5+b),P(3,13+b),P(11,10+b*.6),P(14,5),P(13,1),P(0,0)],r,.0,sombra=.08); _listras(T,mk,cx,X,s); T.tubo([P(13,2.2),P(4,1.6),P(-7,1.8)],[(0,2.1),(1,2.),(2,1.7)],r,.1,raio=4.,sombra=.14)
        dorme=acao=='dormindo'; _cabeca(T,*P(-11,7+(0 if dorme else 5)),s,dorme is False and False,piscar or dorme)
    elif acao=='pular':
        u=min(t/.75,1.); alt=30*4*u*(1-u)*x.get('salto',1.); av=0
        if u<.14: k=u/.14; h=-3.5*k; an=6; es=0.
        elif u>.9: k=(1-u)/.1; h=-3*(1-k); an=-6; es=.2
        else: h=alt; an=24*(1-2*u); es=1.
        c=P(av,12+h); d=np.array([-s*cos(radians(an)),-sin(radians(an))]); n=np.array([0,-1.]); f=c+d*10; q=c-d*10
        for lo in(1,0):
            pf=f+d*(8*es)+[0,(9-4*es)-lo] if es>.5 else np.array([f[0]-s*1-lo*s*1.4,Y-1.9]); pq=q-d*(10*es)+[0,(7-3*es)-lo] if es>.5 else np.array([q[0]+s*1.4+lo*s*1.4,Y-1.9])
            if lo: pata(f+[0,2],pf,1,1); pata(q+[0,2],pq,0,1); _rabo(T,q-d*4,s,t*2,.55); corpo(f,c+n*(1.2 if es else -1.),q)
            else: pata(f+[0,3],pf,1,0); pata(q+[0,3],pq,0,0)
        _cabeca(T,*(f+d*6+[0,-6.5]),s,False,False,susto=True)
    elif acao=='caixa':
        # caixa de papelão com o gato dentro: cabeça sobe e espia; treme=True só sacode a caixa
        w,h=17,20; tr=(1 if int(t*12)%2 else -1) if x.get('treme') else 0; X+=tr; sobe=x.get('sobe',1.)
        T.poli([P(-w,h),P(w,h),P(w-1,h+4),P(-w+1,h+4)],'papelao',.32)
        if sobe>0: 
            yy=h-4+12*sobe+.5*(sin(2*pi*t/3)>0); T.poli([P(-6.5,h-6),P(-5.5,yy-2),P(5.5,yy-2),P(6.5,h-6)],r,.02); _cabeca(T,*P(0,yy),s,True,piscar)
            if sobe>.8:
                pass
        T.poli([P(-w,0),P(-w,h),P(w,h),P(w,0)],'papelao',.02,sombra=.14); T.poli([P(-2.4,h),P(2.4,h),P(2.4,h-7),P(-2.4,h-7)],'creme',.1); T.poli([P(-w-6,h-5),P(-w,h),P(-w,h-2)],'papelao',-.1) ; T.poli([P(w+6,h-5),P(w,h),P(w,h-2)],'papelao',.25); T.risca([P(-w+4,6),P(-w+10,6)],RAMPA['terra'][1],novo=False); T.risca([P(-w+4,4),P(-w+8,4)],RAMPA['terra'][1],novo=False)
        if sobe>.8:
            for d in(-1,1): T.tubo([P(d*6,h+1),P(d*6,h-1.4)],[(0,2.),(1,1.9)],CREME,-.05,sombra=.2)
def gato_no_colo(T,E,m,t,P):
    """Gato no braço: corpo atravessado, cabeça para o lado 'esq' da pessoa, rabo pendurado."""
    from gente_corpo import _ry
    a,b=E.tela(m(-9,6,2))[0],E.tela(m(10,3,2))[0]; s=E.esp if abs(E.teta-90)>30 else E.esp; c=(a+b)/2
    if abs(a[0]-b[0])<9: a=c+[-8*s,-3.]; b=c+[7*s,2.]
    q=b+[1*s,1]; w=sin(2*pi*t/1.8); T.tubo([q,q+[3*s,8],q+[(3+2*w)*s,16]],[(0,2.),(1,1.8),(2,1.5)],'pelegato',.2,raio=5.); mk,cx=T.tubo([a+[2*s,1],(a+b)/2+[0,2.4],b],[(0,6.6),(1,7.8),(2,7.2)],'pelegato',.02,raio=7.,sombra=.16); _listras(T,mk,cx,c[0],s); _cabeca(T,a[0]-1*s,a[1]-6,s,True,bool(P.get('pi')))
