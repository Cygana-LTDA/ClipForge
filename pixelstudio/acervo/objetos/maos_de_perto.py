"""O cachorro e o passarinho de mãos vistos de perto, e o braço que puxa uma porta.

As poses usam as mesmas partes de maos_sombra.py, em centímetros, para a mão do close ser a mesma que faz a sombra. O que muda é o desenho: aqui cada dedo tem volume, junta, unha e a
sombra que faz no dedo de trás. perto(partes, quem) devolve dict(img, m, ancora); quem = qualquer pessoa do elenco. Num plano sem lugar:

    from acervo.objetos import maos_de_perto as mp
    v.plano(None,dur=2.5,sobre=[Sobre(mp.na_tela(lambda t:(mp.cruza(t),'zelador',240,122)),pos=(240,135),frente=False)])"""
import numpy as np
from motor import H,W
from rosto_traco import Tela
from gente_cores import RAMPA
from acervo.objetos import maos_sombra as ms
from acervo.objetos.maos_sombra import dedo,forma,_gira,_manga
FICHAS=[
 {'id':'desenho_passarinho_de_perto','nome':'mãos em passarinho, de perto','resumo':'as duas mãos abertas, presas pelos polegares, em tamanho de close','canal':'livre','codigo':'mostra','exemplo':{'chama':['voando','zelador']}},
 {'id':'desenho_passarinho_pousado_de_perto','nome':'passarinho de mãos pousado, de perto','resumo':'as asas fechadas para trás e um polegar dobrado sobre o outro, em close','canal':'livre','codigo':'mostra','exemplo':{'chama':['pousado','zelador']}},
 {'id':'desenho_cachorro_de_perto','nome':'mãos em cachorro, de perto','resumo':'as palmas juntas, polegares em pé como orelhas, mindinho como boca, em close','canal':'livre','codigo':'mostra','exemplo':{'chama':['cachorro','moradora_malha']}},
 {'id':'desenho_polegares_prendem','nome':'polegares que se prendem','resumo':'gesto: as mãos chegam, erram o encaixe, tentam de novo e viram passarinho','canal':'livre','codigo':'gesto_cruza','exemplo':{'chama':['zelador']}},
 {'id':'desenho_maos_juntam','nome':'mãos que se juntam','resumo':'gesto: as mãos entram juntas, os polegares sobem e o cachorro abre a boca','canal':'livre','codigo':'gesto_junta','exemplo':{'chama':['moradora_malha']}},
 {'id':'desenho_braco_puxa','nome':'braço que puxa a porta','resumo':'braço que vem de perto da câmera e pega um puxador lá no fundo','canal':'livre','codigo':'mostra_braco','exemplo':{'chama':[134,150]}},
]
def _rola(m,dx,dy):
    r=np.zeros_like(m); dx,dy=int(round(dx)),int(round(dy)); h,w=m.shape
    r[max(dy,0):h+min(dy,0),max(dx,0):w+min(dx,0)]=m[max(-dy,0):h+min(-dy,0),max(-dx,0):w+min(-dx,0)]; return r
def _larga(p): return float(np.mean(np.broadcast_to(p['l'],(len(p['p']),)))) if p['k']=='fita' else 9.
def perto(P,quem,k=11.,luz=(0.,1.),cm=(42,24),centro=(21,12),tinta=(1.03,.86,.64),fim=(.62,1.)):
    """Desenha uma pose. cm = largura e altura da folha; centro = onde a origem da pose cai nela; fim = brilho do alto e do pé da folha (de fábrica, a luz está embaixo)."""
    T=Tela(int(cm[0]*k),int(cm[1]*k),centro[0]*k,centro[1]*k); T.f=lambda p:p*k; T.z=k; C=ms.cores_de(quem); L=np.array(luz,float); L/=np.hypot(*L); vazio=np.zeros_like(T.m)
    creme=np.array([1.,.93,.80])
    for p in P:
        if p['k']=='furo': vazio|=T.mask(p['p'],True); continue
        m=T.fita(p['p'],p['l'])|ms._ponta(T,p)|(T.mask([(p['p'][0][0]+_larga(p)/2*np.cos(a),p['p'][0][1]+_larga(p)/2*np.sin(a)) for a in np.linspace(0,2*np.pi,10,False)]) if p.get('redonda') else False) if p['k']=='fita' else T.mask(p['p'],p.get('suave',True))
        if not m.any(): continue
        if 'risco' in p: T.img[m&T.m]*=np.array([.74,.62,.60]); continue
        S=RAMPA[C.get(p['mat'],p['mat'])]; w=(_larga(p) if 'grosso' not in p else p['grosso'])*k; b=T.m.copy(); antes=T.img.copy()
        v=1.
        if p.get('funde'): c=p['p'][0]*k+[T.ox,T.oy]; e=p['p'][1]-p['p'][0]; e=e/np.hypot(*e); r=np.broadcast_to(p['l'],(len(p['p']),))[0]*k*.5; v=np.clip(((T.xx-c[0])*e[0]+(T.yy-c[1])*e[1])/(r*1.5*p['funde']),0,1); v=np.round(v*9)/9
        o=(_rola(m,-L[0]*w*.16,-L[1]*w*.16)|_rola(m,w*.05,0)|_rola(m,-w*.05,0))&b&~m; o&=v>=.75; T.img[o]*=np.array([.66,.56,.60])      # a sombra que esta parte faz na de trás
        T.pinta(m,S[3])
        if p['mat']=='pele':
            T.pinta(m&~_rola(m,L[0]*w*.34,L[1]*w*.34),S[2]); T.pinta(m&~_rola(m,L[0]*w*.13,L[1]*w*.13),S[1]*.55+S[2]*.45); T.pinta(m&~_rola(m,-L[0]*w*.26,-L[1]*w*.26),S[4]); T.pinta(m&~_rola(m,-L[0]*w*.09,-L[1]*w*.09),S[4]*.55+creme*.45)
            if p['k']=='fita':
                q=p['p']; l=np.broadcast_to(p['l'],(len(q),))
                for i in p.get('juntas',range(1,len(q)-1)):      # a dobra de cada junta: dois riscos curtos em arco
                    d=q[min(i+1,len(q)-1)]-q[i-1]; d=d/np.hypot(*d); n=np.array([-d[1],d[0]])
                    for g,z in((-.18,.30),(.16,.36)): c=q[i]+d*g*l[i]; T.pinta(T.fita(np.array([c-n*l[i]*z,c+d*.10*l[i],c+n*l[i]*z]),[.12,.24,.12])&m,S[1]*.5+S[2]*.5)
                if p.get('unha'):
                    d=q[-1]-q[-2]; d=d/np.hypot(*d); n=np.array([-d[1],d[0]]); r=l[-1]; e=q[-1]+d*r*.28+n*r*p.get('vira',0.)
                    u=lambda a,z:T.mask([(e+d*r*x*a+n*r*y*z) for x,y in((-.95,-.22),(-.80,-.33),(0,-.36),(.26,-.20),(.30,0),(.26,.20),(0,.36),(-.80,.33),(-.95,.22),(-1.02,0))],True)
                    T.pinta(u(1.12,1.2)&m,S[2]); T.pinta(u(1.,1.)&m,S[4]*.35+np.array([1.,.86,.78])*.65); T.pinta(u(1.,1.)&~_rola(u(1.,1.),-L[0]*r*k*.12,-L[1]*r*k*.12)&m,creme)
        else:
            T.pinta(m&~_rola(m,L[0]*w*.5,L[1]*w*.5),S[2]); T.pinta(m&~_rola(m,L[0]*w*.16,L[1]*w*.16),S[1]); T.pinta(m&~_rola(m,-L[0]*w*.14,-L[1]*w*.14),S[4] if len(S)>4 else S[3])
            if 'eixo' in p:
                a,d,n,l0,l1=p['eixo']; c=S[1]*.6+S[2]*.4
                for q,s,z in((5,1,1.),(8.4,-1,1.3),(12.5,1,1.1),(16.5,-1,1.),(21,1,1.2),(26,-1,1.)):
                    e=l0+(l1-l0)*q/86; v=np.array([a+d*q+n*s*e,a+d*(q+1.2)+n*s*e*.4,a+d*(q+3.4)-n*s*e*.2]); T.pinta(T.fita(v,[z*.8,z*.6,.2])&m,c); T.pinta(T.fita(v+d*.7,[.5,.35,.12])&m,S[4] if len(S)>4 else S[3])
            if p['mat']=='punho': T.pinta(m&(np.floor((T.xx-T.yy)/(.55*k))%2==0),S[2])
        T.pinta(m&~_rola(m,0,1)|m&~_rola(m,1,0)|m&~_rola(m,-1,0),S[0]*.5+S[1]*.5)      # contorno, menos no lado aceso
        if L[1]<.5: T.pinta(m&~_rola(m,0,-1),S[0]*.5+S[1]*.5)
        if p.get('funde'):      # a base do dedo nasce da palma: sem corte nem contorno ali
            q=m&b&(v<1); T.img[q]=antes[q]*(1-v[q][:,None])+T.img[q]*v[q][:,None]
    m=T.m&~vazio; h=T.img.shape[0]; g=np.linspace(fim[0],fim[1],h); g=np.round(g*10)/10
    return dict(img=np.clip(T.img*np.array(tinta,np.float32)*g[:,None,None],0,1).astype(np.float32),m=m,ancora=(centro[0]*k,centro[1]*k))
# poses de perto ---------------------------------------------------------------------------------------------------------------
def _d(*a,**k): f=k.pop('funde',0); return dict(dedo(*a,**k),funde=f)
def polegares(modo=1.,sep=0.):
    """Um polegar passa por cima do outro e os dois se prendem: é a cabeça do passarinho. modo 0 = erraram, as pontas se cruzam sem prender."""
    d=lambda L,s:[(x+s*sep,y) for x,y in L]
    if modo<.5: return [_d(d([(-3.6,2.2),(-2.4,-2.2),(-1.8,-6.8)],-1),[3.,2.7,2.3],unha=True,funde=1.2),_d(d([(3.4,2.4),(3.4,-1.8),(4.,-6.2)],1),[3.,2.7,2.3],unha=True,funde=1.2)]
    return [_d(d([(3.6,3.),(2.2,-.8),(-.4,-4.2),(-2.9,-5.6)],1),[3.1,2.9,2.7,2.2],unha=True,funde=1.2),_d(d([(-3.6,3.),(-2.2,-.6),(.4,-4.6),(3.6,-7.2)],-1),[3.1,2.9,2.7,2.2],unha=True,funde=1.2)]
def voando(asa=16.,asa2=12.,modo=1.,sep=0.,rasgada=False):
    """As duas mãos abertas, palmas para quem olha, presas pelos polegares."""
    P=[]
    for s,w in((1,asa),(-1,asa2)):
        A=np.array([s*((0. if modo>=.5 else 1.8)+sep),0.]); G=lambda p:_gira(np.asarray(p,float)*[s,1],w*s,np.array([s*1.2,2.]))+A
        P+=_manga(tuple(G([(3.4,11.2)])[0]),(s*14.5,34.),3.7,4.8,rasgada)
        P+=[dict(dedo(G([(4.2,3.4),(3.6,8.2),(3.4,14.2)]),[7.8,5.9,5.2]),juntas=())]
        P+=[dict(forma(G([(.2,-1.2),(2.2,-3.2),(5.4,-3.9),(8.4,-3.),(9.2,-.6),(9.,2.6),(8.,5.2),(6.6,7.8),(3.6,9.),(1.,7.4),(-.2,3.6)])),grosso=5.)]
        for (x0,y0),L,a,l in(((7.4,4.3),6.8,-22,2.15),((8.2,2.2),8.8,-9,2.5),((8.2,-.1),9.6,3,2.6),((7.2,-2.2),8.8,16,2.5)):
            r=np.radians(a); D=np.array([np.cos(r),-np.sin(r)]); p0=np.array([x0,y0]); N=np.array([D[1],-D[0]])*.5; P+=[dict(dedo(G([p0-D*1.6,p0+D*L*.36+N*.4,p0+D*L*.70+N*.4,p0+D*L]),[l*1.06,l*1.08,l*.98,l*.78]),juntas=(1,2),funde=1.)]
        P+=[dict(dedo(G([(6.6,-2.2),(5.6,.4),(7.8,2.6)]),[.1,.34,.1]),risco=1),dict(dedo(G([(3.2,-1.6),(3.9,2.4),(2.6,6.)]),[.1,.36,.1]),risco=1)]      # as linhas da palma
    return P+polegares(modo,sep)
def cachorro(boca=1.,polegar=0.,rasgada=False):
    """As duas palmas juntas, vistas de lado. A mão de lá aparece por trás, um dedo para cima; os dois polegares em pé são as orelhas; o mindinho sozinho é a boca. polegar 1..0: ainda deitado, subindo."""
    v=lambda L,c:_gira(L,-62*polegar,np.array(c))
    j=np.array([1.4,3.4]); a=27*boca; P=_manga((11.6,11.),(20.6,27),5.,6.,rasgada)
    P+=[dict(dedo([(4.6,2.6),(8.4,7.),(12.4,12.2)],[12.,10.6,9.4]),juntas=())]
    P+=[dedo(v([(6.8,-3.4),(8.6,-7.),(10.4,-10.2)],(6.8,-3.4)),[4.,3.2,2.2],unha=True)]                                                         # o polegar de lá
    P+=[dedo(_gira([(1.4,4.6),(-3.,5.7),(-6.4,5.5)],a,j),[3.,2.7,2.3])]                                                           # o mindinho de lá, uma nesga
    P+=[dedo([(.2,-4.6),(-3.4,-3.9),(-7.,-3.4),(-9.,-3.5)],[3.4,3.1,2.9,2.4])]                                                    # e o indicador de lá
    P+=[dedo(_gira([(2.4,3.7),(-2.4,4.6),(-4.8,4.6),(-6.9,4.3)],a,j),[3.6,3.2,3.,2.5],unha=True)]
    P+=[forma([(-1.6,-5.2),(1.6,-7.),(5.4,-7.2),(9.6,-5.),(11.8,-.6),(11.6,4.4),(8.6,7.6),(4.,7.),(.2,5.2),(-2.2,2.6),(-2.8,-2.2)])]
    P+=[dict(dedo([(1.,1.9),(-4.2,2.2),(-6.4,2.1),(-8.5,1.9)],[3.2,3.1,2.9,2.4],unha=True),juntas=(1,2),funde=1.6),dict(dedo([(1.,-.5),(-4.8,-.1),(-7.4,-.1),(-10.,-.3)],[3.3,3.2,3.,2.5],unha=True),juntas=(1,2),funde=1.6),dict(dedo([(1.6,-3.2),(-3.8,-2.6),(-6.8,-2.4),(-9.4,-2.7)],[3.4,3.2,3.,2.5],unha=True),juntas=(1,2),funde=1.6)]
    P+=[ms.furo(-.9,-3.9,.75)]      # o vão entre o indicador e o polegar: é o olho da sombra
    P+=[dedo(v([(4.4,-2.6),(3.6,-6.2),(4.6,-9.),(5.6,-11.4)],(4.4,-2.6)),[4.6,3.8,3.2,2.3],unha=True)]; P[-1]['funde']=1.4                               # o polegar de cá
    return P
def pousado(dy=0.,rasgada=False):
    """O passarinho pousado, de perto: as asas são os quatro dedos fechados para trás; um polegar dobrado sobre o outro faz a cabeça e o bico."""
    P=[p for p in ms.pousado(.45,0.,0.,rasgada)[:-3]]
    P+=[_d([(.2,-.6),(1.4,-4.6),(2.6,-8.)],[4.6,3.7,2.6],unha=True,funde=1.3),_d([(1.8,.4),(2.8,-3.8),(4.8,-7.),(7.6,-7.2),(10.2,-5.+dy)],[5.,3.9,3.4,3.1,2.4],unha=True,funde=1.3)]; P[-1]['juntas']=(2,3); return P
# os gestos inteiros -------------------------------------------------------------------------------------------------------------
def _e(t,a,b): u=float(np.clip((t-a)/(b-a),0,1)); return u*u*(3-2*u)
def cruza(t,rasgada=False):
    """As mãos chegam, os polegares se cruzam errado, separam, tentam de novo e prendem. As asas acertam a altura e batem uma vez."""
    if t<1.35:
        sep=7.5*(1-_e(t,0,.42))-.9*_e(t,.42,.6)+(4.2+.9)*_e(t,1.,1.3); k=int(t*12); treme=(0,1.5,0,-1.5)[k//2%4] if .5<t<1. else 0; return voando(8+treme,20-treme,0,sep,rasgada)
    u=_e(t,1.4,1.75); w=_e(t,1.8,2.); bate=(0,10,16,6,-8,-2,2,0)[min(7,max(0,int((t-1.95)*12)))] if t>=1.95 else 0
    return voando(8+10*w+bate,20-7*w+bate,1,3.3*(1-u),rasgada)
def junta(t):
    """O cachorro se forma sem erro. As mãos entram já juntas, os polegares sobem, e o mindinho começa o compasso de um segundo (maos_sombra.compasso). Devolve as partes e o quanto a mão ainda está fora do lugar, em cm."""
    e=1-_e(t,0,.42); return cachorro(0. if t<1. else 1. if int(t*12+1e-6)%12<6 else 0.,1-_e(t,.33,.67)),(20*e,13*e)
def braco_puxa(x,y,quem='moradora_malha',ombro=(470,-70),tinta=(1.02,.90,.72)):
    """O braço que vem de perto da câmera, do alto à direita, e pega um puxador lá no fundo: grosso no ombro, pequeno na mão. Para tela horizontal inteira (480x270).
    (x, y) = a coluna e a linha do puxador; ombro = de onde o braço vem. Mude x com a porta e a mão a puxa."""
    K=4.; h=np.array([x,y])/K; o=np.array(ombro,float)/K; d=(o-h)/np.hypot(*(o-h)); n=np.array([-d[1],d[0]]); g=lambda u,w:tuple(h+d*u+n*w)
    onda=lambda s:[g(q,s*(2.0+q*.115+.35*np.sin(q/3.6+s))) for q in np.arange(9.,160.,3.)]
    P=[dict(dedo([g(2.6,0),g(6.,0),g(10.,0)],[3.4,3.1,3.6]),juntas=()),dict(forma(onda(1)+onda(-1)[::-1],'manga',False),grosso=9.,eixo=(np.array(g(9,0)),d,n,3.4,14.)),dict(forma([g(8.4,1.7),g(11.,2.2),g(11.,-2.2),g(8.4,-1.7)],'punho',False),grosso=3.)]
    P+=[dict(forma([(h[0]-1.4,h[1]-2.9),(h[0]+2.,h[1]-3.),(h[0]+3.8,h[1]-.6),(h[0]+3.4,h[1]+2.6),(h[0]+.6,h[1]+3.2),(h[0]-1.3,h[1]+2.7)]),grosso=4.)]
    for i,w in enumerate((-2.1,-.7,.7,2.)): P+=[dict(dedo([(h[0]+1.6,h[1]+w),(h[0]-.4,h[1]+w),(h[0]-1.6,h[1]+w+.1)],[1.5,1.5,1.3]),juntas=(1,),funde=.8)]
    P+=[dict(dedo([(h[0]+2.4,h[1]-2.),(h[0]+.4,h[1]-3.3),(h[0]-1.6,h[1]-3.4)],[1.8,1.6,1.3]),juntas=(),funde=.8)]
    return perto(P,quem,K,luz=(-.5,.9),cm=(130,70),centro=(0,0),tinta=tinta,fim=(1.,.92))
# na tela -------------------------------------------------------------------------------------------------------------------------
def cola(I,d,x,y):
    """Põe um desenho dict(img, m, ancora) na imagem, com a âncora em (x, y)."""
    a,m=d['img'],d['m']; x0=int(round(x-d['ancora'][0])); y0=int(round(y-d['ancora'][1])); h,w=m.shape; l0,l1,c0,c1=max(y0,0),min(y0+h,I.shape[0]),max(x0,0),min(x0+w,I.shape[1])
    if l0<l1 and c0<c1: k=m[l0-y0:l1-y0,c0-x0:c1-x0]; I[l0:l1,c0:c1][k]=a[l0-y0:l1-y0,c0-x0:c1-x0][k]
    return I
def fundo_quente(cx=.5,forte=1.):
    """Escuro com um clarão quente que sobe do pé do quadro: o fundo de um plano só de mãos. cx = onde ele fica, de 0 a 1."""
    yy,xx=np.mgrid[0:H,0:W]; q=np.hypot((xx-W*cx)/300,(yy-H-30)/230); I=np.zeros((H,W,3),np.float32); I[:]=(.055,.045,.075)
    for a,c in((1.,(.10,.075,.09)),(.78,(.17,.115,.10)),(.56,(.29,.19,.13)),(.36,(.46,.31,.18))): I[q<a]=np.array(c)*forte+np.array((.055,.045,.075))*(1-forte)
    return I,np.ones((H,W),bool)
def na_tela(f,k=10.,cx=.5,cm=(48,32),centro=(24,12)):
    """Tela cheia com o fundo e as mãos: f(t) -> (partes, quem, x, y), com x, y em pixels da tela."""
    def fazer(t): I,m=fundo_quente(cx); P,quem,x,y=f(t); return cola(I,perto(P,quem,k,cm=cm,centro=centro),x,y),m
    return fazer
def _so(d): return d['img'],d['m']
def mostra(pose,quem,args=()): return _so(perto(globals()[pose](*args),quem,8.,cm=(56,40),centro=(28,16)))
def gesto_cruza(quem): return lambda t:_so(perto(cruza(t),quem,8.,cm=(56,40),centro=(28,16)))
def gesto_junta(quem): return lambda t:_so(perto(junta(t)[0],quem,8.,cm=(56,40),centro=(28,16)))
def mostra_braco(x,y,quem='moradora_malha'): return _so(braco_puxa(x,y,quem))
