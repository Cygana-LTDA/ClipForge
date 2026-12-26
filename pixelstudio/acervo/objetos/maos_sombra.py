"""Teatro de sombras com as mãos: o cachorro e o passarinho, vistos de longe. De perto, em maos_de_perto.py.

Cada pose é uma lista de partes em centímetros (x para a direita, y para baixo, origem no meio do bicho). A mesma lista serve para `desenho` (a mão que a câmera vê) e para `mascara`
(a silhueta que Projeta põe na parede), então a sombra sai sempre da mão:

    from acervo.objetos import maos_sombra as ms
    late=lambda t:(ms.cachorro(ms.compasso(t)),(.18,.54))                       # partes, e onde a mão está (x, y em metros)
    v.plano('despensa',focos=[despensa.facho()],soltos=ms.na_parede('despensa',[(late,'moradora_malha')],luz=despensa.LANTERNA))

quem = qualquer pessoa do elenco: a pele e a cor da manga saem da ficha dela. rasgada=True deixa a ponta da manga em tiras."""
import numpy as np
from estudio import Solto
from rosto_traco import Tela
from gente_cores import RAMPA
from gente_elenco import ELENCO
from acervo.personagens import moradora      # a pessoa dos exemplos
from acervo.objetos.sombra_com_forma import Projeta
FICHAS=[
 {'id':'desenho_mao_cachorro','nome':'mãos em cachorro','resumo':'duas mãos juntas que fazem um cachorro de sombra; a boca abre, a orelha estica','canal':'livre','codigo':'mostra','exemplo':{'chama':['cachorro','moradora_malha',[1.0]]}},
 {'id':'desenho_mao_passarinho','nome':'mãos em passarinho, voando','resumo':'duas mãos presas pelos polegares que batem asas','canal':'livre','codigo':'mostra','exemplo':{'chama':['voando','zelador',[24.0]]}},
 {'id':'desenho_mao_passarinho_pousado','nome':'mãos em passarinho, pousado','resumo':'o passarinho de mãos com as asas fechadas; a cabeça inclina e bica','canal':'livre','codigo':'mostra','exemplo':{'chama':['pousado','zelador']}},
 {'id':'desenho_sombra_cachorro','nome':'sombra do cachorro','resumo':'a silhueta que as mãos em cachorro projetam','canal':'livre','codigo':'mostra_sombra','exemplo':{'chama':['cachorro',[1.0]]}},
 {'id':'desenho_sombra_passarinho','nome':'sombra do passarinho','resumo':'a silhueta que as mãos em passarinho projetam','canal':'livre','codigo':'mostra_sombra','exemplo':{'chama':['voando',[24.0]]}},
]
def cores_de(quem):
    """Pele, manga e punho, pela ficha de corpo da pessoa."""
    c=ELENCO[quem]; m=c.get('manga') or c['top']; return dict(pele=c['skin'],manga=m,punho=m)
def _gira(p,a,c): a=np.radians(a); p=np.asarray(p,float)-c; return np.stack([p[:,0]*np.cos(a)+p[:,1]*np.sin(a),-p[:,0]*np.sin(a)+p[:,1]*np.cos(a)],1)+c      # a > 0 sobe a ponta direita
def dedo(pts,larg,mat='pele',unha=False): return dict(k='fita',p=np.asarray(pts,float),l=larg,mat=mat,unha=unha)
def forma(pts,mat='pele',suave=True): return dict(k='forma',p=np.asarray(pts,float),mat=mat,suave=suave)
def furo(x,y,r): return dict(k='furo',p=np.array([(x+r*np.cos(a),y+r*.8*np.sin(a)) for a in np.linspace(0,2*np.pi,10,False)]))
def _manga(a,b,l0,l1,rasgada):
    """Punho e antebraço, de a (pulso) a b. rasgada: sem punho e com a ponta em tiras."""
    a,b=np.array(a,float),np.array(b,float); d=(b-a)/np.hypot(*(b-a)); l1=l0+(l1-l0)*1.6; b=a+d*86      # vai até sair do quadro
    n=np.array([-d[1],d[0]])
    eixo=(a,d,n,l0,l1); onda=lambda s,f:[a+d*q+n*s*((l0+(l1-l0)*q/86)+.55*np.sin(q/4.1+f)) for q in np.arange(6.,86.,2.5)]      # tecido solto: a borda faz barriga
    if not rasgada: return [dict(forma([a+n*l0*.94,a+d*3.+n*l0]+onda(1,0.)+[b+n*l1,b-n*l1]+onda(-1,2.)[::-1]+[a+d*3.-n*l0,a-n*l0*.94],'manga',False),eixo=eixo),forma([a+n*(l0-.9),a+d*4.4+n*(l0-.6),a+d*4.4-n*(l0-.6),a-n*(l0-.9)],'punho',False)]
    borda=[a+n*l0*u-d*v for u,v in((1,.2),(.72,1.5),(.5,.1),(.22,1.9),(-.05,.5),(-.3,1.3),(-.55,-.2),(-.8,1.1),(-1,0))]
    return [dict(forma(borda+onda(-1,1.)+[b-n*l1,b+n*l1]+onda(1,3.)[::-1],'manga',False),eixo=eixo)]

# cachorro -----------------------------------------------------------------------------------------------------------------
def cachorro(boca=0.,abre=0.,puxa=0.,rasgada=False):
    """O cachorro. boca 0..1 abre o mindinho. As palmas estão juntas, de lado, com as pontas para a esquerda. Focinho curto e rombudo, testa alta, orelhas curtas em pé:
    comprido e de orelha para trás ele lembrava burro. abre 0..1 desfaz o bicho; puxa 0..1 estica a orelha para o lado de quem puxa. No desfazer: as palmas se abrem como um livro e descem, o focinho some primeiro e as orelhas por último."""
    P=[]; u=float(abre); f=max(0.,1-u*1.7)      # f = quanto do focinho resta
    P+=_manga((11.6,11.),(20.6,27),5.8,7.6,rasgada); P+=[dedo([(4.6,2.6),(8.4,7.),(12.4,12.2)],[12.6,11.2,10.])]
    g=lambda p:_gira(p,-38*u,np.array([5.,3.]))
    P+=[dedo(g([(7.2,-4.4),(8.8,-7.),(10.2,-9.6)]),[5.6,4.5,1.9])]                                             # a orelha de lá
    j=np.array([1.4,3.4]); a=27*boca*f+34*u; P+=[dedo(_gira([(2.2,3.9),(-2.6,4.7),(-6.8,4.4)],a,j),[4.6,4.1,3.1],unha=True)]      # mindinho: a mandíbula
    P+=[forma([(-1.4,-5.2),(1.6,-7.),(5.4,-7.2),(9.6,-5.),(11.8,-.6),(11.6,4.4),(8.6,7.6),(4.,7.),(.2,5.2),(-2.2,2.6),(-2.8,-2.2)])]
    q=lambda p,k:_gira([(x*(f+(1-f)*.45) if x<0 else x,y) for x,y in p],k*u,j)
    P+=[dedo(q([(-1,1.7),(-4.8,2.1),(-8.4,1.9)],30),[4.0,3.8,3.2],unha=True),dedo(q([(-1,-.4),(-5.4,0.),(-9.9,-.3)],14),[4.2,4.1,3.8],unha=True),dedo(q([(.4,-3.6),(-2.8,-2.8),(-6.6,-2.2),(-9.4,-2.7)],-4),[4.6,3.8,3.6,3.7],unha=True)]
    P+=[dedo(g([(3.4,-4.6),(3.8-1.*puxa,-7.8),(5.-2.6*puxa,-11.-.7*puxa)]),[6.6,5.2,2.],unha=True)]                                      # a orelha de cá
    if u<.35: P+=[furo(-.7,-3.1,1.15)]
    return P
# passarinho ---------------------------------------------------------------------------------------------------------------
def _cabeca(P,c,lado,incl,bica=0.):
    """Os polegares enganchados: cabeça redonda e bico. incl gira a cabeça; lado -1 olha para a esquerda."""
    c=np.array(c,float)+np.array([1.5*lado,3.9])*bica; a=(incl-46*bica)*lado
    P+=[forma([(c[0]+2.45*np.cos(q),c[1]+2.25*np.sin(q)) for q in np.linspace(0,2*np.pi,10,False)]),dedo(_gira(np.array([(-lado*1.2,-.2),(lado*2.4,.1),(lado*5.9,.7)])+c,a,c),[3.9,2.9,1.1],unha=True)]      # um polegar dobrado sobre o outro: a junta é a cabeça, a ponta é o bico
def voando(asa=20.,asa2=None,lado=1,incl=0.,rasgada=False):
    """O passarinho no ar. asa: graus das pontas acima da horizontal; asa2, a da esquerda. lado -1 olha para a esquerda; incl gira a cabeça. Bater asas é trocar asa de um desenho para o outro."""
    asa2=asa if asa2 is None else asa2; P=[]
    P+=_manga((-5.2,10.6),(-14.5,24),5.,6.6,rasgada)+_manga((.2,11.2),(-3.,26),5.,6.6,rasgada); P+=[dedo([(-1.6,3),(-3,7),(-5.4,12)],[5.4,4.6,4.6]),dedo([(1.2,3),(.8,7),(-.4,12.6)],[5.4,4.6,4.6])]
    for s,w in((-1,asa2),(1,asa)):
        G=lambda p:_gira(np.asarray(p,float)*[s,1],w*s,np.array([s*1.2,2.]))
        for (x,y),L,g,l in(((5.4,3.2),6.2,-24,2.5),((6.4,1.8),8.6,-12,2.8),((6.8,.4),10.,-1,2.9),((6.,-1.),9.8,9,2.9)): r=np.radians(g); P+=[dedo(G([(x-1.4,y),(x+L*.5*np.cos(r),y-L*.5*np.sin(r)-.5),(x+L*np.cos(r),y-L*np.sin(r)+.3)]),[l+.5,l+.2,l*.62],unha=True)]
        P+=[forma(G([(-.6,-1.4),(3,-2.4),(6.4,-2.2),(8,.4),(7,3.8),(3.4,5.4),(-.6,5.)]))]
    P+=[dedo([(.2,2.4),(lado*.6,-2),(lado*1.2,-5.6)],[5.,4.4,3.4])]; _cabeca(P,(lado*1.5,-6.8),lado,incl); return P
def pousado(cauda=0.,incl=0.,bica=0.,rasgada=False):
    """O passarinho pousado. cauda 0 = asas fechadas; 1 = ainda erguidas, acabando de pousar. incl inclina a cabeça; bica 0..1 estica o bico para a frente, para bicar."""
    P=[]; P+=_manga((-8.6,11.4),(-18.6,25),4.2,5.4,rasgada)+_manga((-9.4,9.8),(-21,22.6),4.4,5.8,rasgada); P+=[dedo([(-2.4,2.6),(-6,6.4),(-10.4,11)],[6.,4.8,4.6])]
    c=np.array([-1.,.6]); a=-58*cauda
    for (x0,y0),(x1,y1),l in(((-1.4,3.),(-11.6,6.2),2.0),((-1.8,2.),(-13.8,4.8),2.3),((-1.4,.6),(-14.4,2.9),2.4),((-.6,-.8),(-12.8,1.3),2.4)): P+=[dedo(_gira([(x0,y0),((x0+x1)/2,(y0+y1)/2-1.5),(x1,y1)],a,c),[l+1.1,l+.6,l*.6],unha=True)]
    P+=[forma([(2.6,-4.4),(4.8,-1.8),(4.9,1.6),(3.,4.6),(-.4,5.8),(-3.8,4.6),(-5,1.4),(-3.4,-1.8),(-.4,-4.)])]
    P+=[dict(dedo([(.8,-1.),(2.,-4.4),(3.1+1.5*bica,-6.6+3.2*bica)],[5.6,4.4,3.4]),funde=1.3)]; _cabeca(P,(3.4,-7.4),1,incl,bica); return P

# desenhar -----------------------------------------------------------------------------------------------------------------
CAIXA=(-76,-28,76,92)      # cm: o que cabe em volta da origem
def _tela(k,esc):
    x0,y0,x1,y1=CAIXA; T=Tela(int((x1-x0)*k),int((y1-y0)*k),-x0*k,-y0*k); e=k*esc; T.f=lambda p:p*e; T.z=e; return T
def _mask(T,p): return T.fita(p['p'],p['l']) if p['k']=='fita' else T.mask(p['p'],p.get('suave',True))
def _ponta(T,p):      # a ponta redonda do dedo
    e,l=p['p'][-1],np.broadcast_to(p['l'],(len(p['p']),))[-1]/2; return T.mask([(e[0]+l*np.cos(a),e[1]+l*np.sin(a)) for a in np.linspace(0,2*np.pi,8,False)])
def mascara(P,k=4.,esc=1.):
    """A silhueta: máscara, coluna e linha da origem, pixels por cm."""
    T=_tela(k,esc); m=np.zeros_like(T.m); f=np.zeros_like(m)
    for p in P:
        if p['k']=='furo': f|=_mask(T,p); continue
        m|=_mask(T,p)
        if p['k']=='fita': m|=_ponta(T,p)
    return dict(m=m&~f,ancora=(-CAIXA[0]*k,-CAIXA[1]*k),k=k)
def desenho(P,quem,k=1.72,esc=1.):
    """A mão vista pela câmera, acesa de baixo: clara embaixo, escura em cima, com um risco entre os dedos. -> img, m, ancora"""
    T=_tela(k,esc); C=cores_de(quem); luz=np.array([1.04,.86,.64],np.float32); f=np.zeros_like(T.m)
    for p in P:
        if p['k']=='furo': f|=_mask(T,p); continue
        m=_mask(T,p)|(_ponta(T,p) if p['k']=='fita' else False)
        if not m.any(): continue
        S=RAMPA[C[p['mat']]]; m1=m&~np.roll(m,1,0); b1=m&~np.roll(m,-1,0); b2=m&~np.roll(m,-2,0)
        if p['mat']=='pele':
            T.pinta(m,S[3]); T.pinta(m&~np.roll(m,int(round(1.3*k)),0),S[2]); T.pinta(b2,S[4]); T.pinta(m1|(m&~np.roll(m,-1,1)&~b2),S[1])
            if p.get('unha'):      # é a unha que diz que aquilo é um dedo
                e,d=p['p'][-1],p['p'][-1]-p['p'][-2]; d=d/np.hypot(*d); T.pinta(T.fita(np.array([e-d*1.2,e+d*.9]),[2.2,1.7])&m,S[4]*.35+np.array([1.,.90,.84])*.65); g=e-d*5.2; o=np.array([-d[1],d[0]]); T.pinta(T.fita(np.array([g-o*1.1,g+o*.9]),[.7,.7])&m,S[1])      # e a dobra da junta
        else:
            y=T.yy; l=np.where(m)[0]; T.pinta(m,S[2]); T.pinta(m&~np.roll(m,-int(3*k),0),S[3]); T.pinta(m&~np.roll(m,int(2*k),0),S[1])
            if 'eixo' in p:      # dobras em arco, de um lado e do outro, sem intervalo igual
                a,d,n,l0,l1=p['eixo']; c=S[1]*.55+S[2]*.45
                for q,s,w in((9,1,1.1),(15,-1,1.3),(24,1,1.),(30,-1,.9),(41,1,1.3),(52,-1,1.),(62,1,1.1)):
                    e=l0+(l1-l0)*q/86; v=[a+d*q+n*s*e,a+d*(q+1.6)+n*s*e*.45,a+d*(q+4.4)-n*s*e*.15]; T.pinta(T.fita(np.array(v),[w,w*.8,.3])&m,c); T.pinta(T.fita(np.array(v)+d*1.,[.7,.5,.2])&m,S[3])
            if p['mat']=='punho': T.pinta(m&(np.floor(T.xx-T.yy)%3==0),S[1])
    m=T.m&~f; h=T.oy; g=np.clip(.70+.30*(T.yy-(h-8*k))/(16*k),.6,1.); g=np.round(g*8)/8; return (np.clip(T.img*luz*g[...,None],0,1).astype(np.float32),m,(-CAIXA[0]*k,-CAIXA[1]*k))
# no vídeo -------------------------------------------------------------------------------------------------------------------
def compasso(t,seg=1.): return 1. if int(t*12/seg+1e-6)%12<6 else 0.      # metade do tempo aberta, metade fechada, em 12 desenhos por ciclo
def solto(f,quem,z=1.95,k=1.72,esc=1.):
    """As mãos no lugar: f(t) -> (partes, (x, y)). z = a distância delas; k = pixels por cm nessa distância (foco da câmera/z/100)."""
    def fazer(t): im,m,_=desenho(f(t)[0],quem,k,esc); return im,m
    return Solto(fazer,lambda t:(*f(t)[1],z),escala=63/(100*k),sombra=False,ancora=(-CAIXA[0]*k,-CAIXA[1]*k),nome='maos_'+quem)
def projetada(f,nome,luz,lugar,alvo=.2,z=1.95,esc=1.):
    """A sombra das mesmas mãos. alvo = o tom dela; esc > 1 deixa a sombra maior do que a mão faria."""
    return Projeta(nome,lambda t:dict(mascara(f(t)[0],4.,esc),k=400.),pos=lambda t:(*f(t)[1],z),luz=luz,alvo=alvo,lugar=lugar)
def na_parede(lugar,L,luz,z=1.95,k=1.72,alvo=.2):
    """Sombras e mãos de L=[(f, quem), ...], na ordem certa: primeiro todas as sombras."""
    return [projetada(f,f'maos_{n}',luz,lugar,alvo,z) for n,(f,_) in enumerate(L)]+[solto(f,q,z,k) for f,q in L]
def _recorta(m,k,cm=20): o=np.zeros_like(m); y,x=int(-CAIXA[1]*k),int(-CAIXA[0]*k); q=np.s_[max(0,int(y-cm*k)):int(y+cm*k),int(x-cm*k):int(x+cm*k)]; o[q]=m[q]; return o      # só em volta da mão: a manga vai até sair do quadro
def mostra(pose,quem,args=()): im,m,_=desenho(globals()[pose](*args),quem,2.6); return im,_recorta(m,2.6)
def mostra_sombra(pose,args=()): m=_recorta(mascara(globals()[pose](*args),2.6)['m'],2.6); return np.zeros((*m.shape,3),np.float32)+np.array((.10,.08,.12),np.float32),m
