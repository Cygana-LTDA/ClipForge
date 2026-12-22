"""Oficina de encanador: canos de cobre, pia velha, bancada com torno e ferramentas na parede. Lugar: oficina.
Peça solta: cano(S, pontos, larg, mat), com cotovelo e luva nas juntas. Grupos: pia, bancada, ferramentas, lamp."""
from . import _raiz
import motor
from salas import *
from .floricultura import cores
def cano(S,pts,larg=.09,mat='cobre'):
    """Cano com cotovelos: três tons, luva clara nas juntas."""
    def t(q):
        for a,b,c in((-9,-.72,1),(-.72,-.35,4),(-.35,-.05,5),(-.05,.45,3),(.45,.78,2),(.78,9,1)): fx(q,(q.u>=a)&(q.u<b),mat,c)
    p=cabo(S,pts,larg,tex=t)
    for x,y,z in pts[1:-1]: S.cilindro(x,y-larg*.62,z-.01,larg*.72,larg*1.24,mat,.16,sombra=False)
    return p
@ambiente('oficina')
def _():
    S=Sala(cx=90,horiz=160,olho=1.58); cores(); moveis.rampas(); S.amb,S.forca=.24,.44; k=dict(sombra=False)
    rampa('chaom','#1A1418','#2E2228','#4A3836','#6A5248','#8C705E','#AE927A')
    def par(q,a,f):
        q.pinta(f&(q.y<1.75),'agua',soma=.02); l=.155; j=np.floor(q.y/l); g=f&(q.y<1.75)&(q.grade(q.y,q.fv,l)|(np.mod(a+.155*np.mod(j,2),.31)<q.fu)); q.pinta(g,nivel=-1); q.pinta(f&(q.y<1.75)&(motor.acaso_v(np.floor((a+.155*np.mod(j,2))/.31).astype(int),j.astype(int),4)>.86),soma=.10); q.pinta(f&(np.abs(q.y-1.78)<.035),'cobre',tom=.6); q.pinta(f&(q.y<.12),'agua',soma=-.2)
    def piso(q): q.pinta(q.grade(q.x,q.fu,.5)|q.grade(q.z,q.fv,.5),nivel=-1); q.pinta((motor.acaso_v(np.floor(q.x/.5).astype(int),np.floor(q.z/.5).astype(int),2)>.7),soma=.05)
    S.comodo(esq=-1.9,dir=1.95,fundo=5.3,teto=3.2,tex_fundo=lambda q:par(q,q.x,q.face=='frente'),tex_esq=lambda q:par(q,q.z,q.face=='dir'),tex_dir=lambda q:par(q,q.z,q.face=='esq'),tex_piso=piso,mat='zinco',mat_piso='chaom',mat_teto='lousa',tex_teto=lambda q:q.pinta(np.mod(q.z,.8)<.10,nivel=1))
    S.fecha(frente=-1.4,mat='zinco'); S.livre=dict(x=(-1.6,1.6),y=(.3,3.),z=(-1.2,4.4)); z=5.18
    for pts,l,m in (([(-1.9,2.72,z),(-.62,2.72,z),(-.62,2.05,z),(.30,2.05,z),(.30,2.72,z),(1.95,2.72,z)],.105,'cobre'),([(-1.52,3.2,z-.06),(-1.52,2.28,z-.06),(-1.06,2.28,z-.06),(-1.06,1.30,z-.06),(-.30,1.30,z-.06),(-.30,.0,z-.06)],.09,'cobre'),([(.92,3.2,z-.10),(.92,2.36,z-.10),(1.44,2.36,z-.10),(1.44,1.35,z-.10)],.085,'cobre'),([(.02,3.2,z-.12),(.02,1.72,z-.12),(.62,1.72,z-.12),(.62,1.36,z-.12)],.07,'zinco'),([(-1.80,1.95,3.3),(-1.80,1.95,5.1)],.09,'cobre'),([(1.86,2.3,2.6),(1.86,2.3,5.1)],.09,'cobre')): cano(S,pts,l,m)
    # registros e manômetro
    for x,y,zz,c in((-1.06,1.80,z-.16,'rosado'),(.30,2.40,z-.10,'azulao'),(1.44,1.85,z-.2,'rosado')):
        def roda(q,r=.13): d=np.hypot(q.u-r,q.v-r); a=np.arctan2(q.v-r,q.u-r); f=q.face=='topo'; q.pinta(f&(d<r*.72)&(d>r*.30)&(np.mod(a,np.pi/2)>.42),cor=('lousa',1)); q.pinta(f&(d<r*.25),cor=('ambar',4))
        S.cilindro(x,y,zz,.13,.05,c,.12,incl=-90,tex=roda)
    def man(q,r=.17): d=np.hypot(q.u-r,q.v-r); f=q.face=='topo'; fx(q,f&(d<r*.8),'papel',5); fx(q,f&(np.abs(d-r*.62)<.012)&(q.v>r),'rosado',3); fx(q,f&q.risco(r,r,r+.07,r+.08),'preto',1)
    S.cilindro(-.30,2.05,z-.05,.17,.07,'ambar',.05,incl=-90,tex=man)
    # pia velha com torneira que pinga
    with S.nome('pia'):
        S.caixa(1.12,.62,4.92,.92,.30,.52,'cremosa',.05,tex=lambda q:(fx(q,(q.face=='topo')&q.ret(.07,.07,q.w-.07,q.h-.12),'agua',1),q.pinta((q.face=='frente')&(q.v<.05),nivel=-1),q.pinta((q.face=='frente')&(np.abs(q.u-q.w*.7-.04*np.sin(q.v*20))<.012)&(q.v>.08),'cobre',tom=.5))); S.caixa(1.12,.92,5.14,.92,.36,.08,'cremosa',.03)
        S.cilindro(1.12,.0,4.98,.05,.62,'cobre',.1); S.caixa(.80,0,4.8,.05,.62,.05,'zinco'); S.caixa(1.45,0,4.8,.05,.62,.05,'zinco')
        S.caixa(1.12,1.16,4.98,.05,.05,.26,'ambar',.15); S.caixa(1.12,1.08,4.86,.05,.10,.05,'ambar',.1); [S.cilindro(1.12+a*.17,1.16,5.04,.045,.05,'rosado' if a>0 else 'azulao',.1) for a in(-1,1)]
    # bancada à esquerda, com torno, canos cortados e caixa de ferramentas
    with S.nome('bancada'):
        S.caixa(-1.30,.80,4.35,1.15,.09,1.5,'clara',.0,tex=lambda q:q.pinta((q.face=='topo')&(np.mod(q.x,.23)<q.fu),nivel=-1)); [S.caixa(-1.30+a*.5,0,4.35+b*.65,.10,.80,.10,'clara',-.08) for a in(-1,1) for b in(-1,1)]; S.caixa(-1.30,.22,4.35,1.05,.05,1.4,'clara',-.1)
        caixa_ferramentas(S,-1.38,4.75,12,.89,'rosado'); [S.cilindro(-1.05+i*.13,.89,4.95-.05*i,.045,.28+.1*i,'cobre',.05*i) for i in range(3)]
        S.caixa(-.88,.89,3.86,.16,.12,.14,'azulao',.05); S.caixa(-.88,1.01,3.80,.20,.08,.06,'azulao',.12); S.caixa(-.88,1.01,3.92,.20,.08,.06,'azulao',.05); S.caixa(-.88,.94,3.72,.03,.03,.18,'metal',.2)
        caixa_papelao(S,-1.45,4.4,8,.40,.26,.36,y=.27); S.cilindro(-1.02,.27,4.3,.10,.26,'zinco',.05,r2=.13)
    # painel de ferramentas na parede
    def fer(q):
        f=q.face=='frente'
        for i,(h_,c) in enumerate(((.34,'metal'),(.28,'metal'),(.36,'rosado'),(.24,'metal'),(.30,'azulao'))): x=.10+i*.135; q.pinta(f&(np.abs(q.u-x)<.018)&(q.v>.42-h_)&(q.v<.42),cor=(c,4)); q.pinta(f&(np.hypot(q.u-x,q.v-.42)<.038),cor=(c,3)); q.pinta(f&(np.hypot(q.u-x,q.v-.445)<.018),cor=('lousa',1))
    with S.nome('ferramentas'): S.caixa(-.70+.0,.0,5.29,.01,.01,.01,'lousa')
    S.caixa(-1.42,1.42,5.26,.74,.52,.05,'clara',-.12,tex=fer)
    with S.em(1.95,3.9,1.3,90): S.caixa(0,0,-.12,1.5,.04,.24,'clara',.05); [S.cilindro(-.6+i*.24,.04,-.12,.075,.16+.05*(i%2),('cobre','zinco','azulao','cobre','rosado','zinco')[i],.05) for i in range(6)]
    caixa_papelao(S,1.55,3.6,-16,.52,.40,.42,aberta=True); [S.cilindro(1.46+i*.08,.10,3.6+.05*i,.035,.75+.12*i,'cobre',.05*i,tomba=-8+i*5) for i in range(3)]
    S.cilindro(-.45,0,2.35,.15,.30,'azulao',.08,r2=.19); S.cilindro(-.45,.29,2.35,.17,.01,'agua',.2)
    with S.nome('lamp'): luminaria(S,.10,3.5,2.42,r=.27,h=.20,mat='agua',forca=.40,raio=3.2)
    S.lampada(-1.2,2.0,4.6,.20,2.2); return S
