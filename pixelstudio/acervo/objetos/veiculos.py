"""Van, caminhão e carro, com rodas que giram."""
from motor import *
from moveis import fx,letreiro,tudo
FICHAS=[
 {'id': 'van', 'resumo': 'furgão com portas de trás que abrem', 'canal': 'livre', 'exemplo': {'args': [0, 4]}},
 {'id': 'caminhao', 'nome': 'caminhão', 'resumo': 'caminhão de baú', 'canal': 'livre', 'exemplo': {'args': [0, 4]}},
 {'id': 'carro', 'resumo': 'carro de passeio', 'canal': 'livre', 'exemplo': {'args': [0, 4]}},
]

def _roda(S,a,b,r,esp=.22):
    def t(q): d=np.hypot(q.u-r,q.v-r); f=(q.face=='topo')|(q.face=='base'); fx(q,f&(d<r*.58),'metal',4); fx(q,f&(d<r*.22),'metal',2); an=np.arctan2(q.v-r,q.u-r)+q.est.get('roda',0.); fx(q,f&(d<r*.5)&(d>r*.26)&(np.mod(an,1.571)<.35),'metal',2)
    p=S._põe('cil',a,r-esp/2,b,esp,(r,r,esp),'preto',.10,t,True,None,0,-90,0,arco=None,furo=0.,aberto=()); return p
def van(S,x,z,giro=0,mat='alvo',faixa='vermelho',texto=None,cor_texto=None,nome='van'):
    """Furgão de 4,2 m, comprido no eixo x, frente para +x com giro 0 (texto nas duas laterais). Anda com estado={nome: dict(x=metros,
    roda=metros/.33)}; portas de trás com estado={nome+'_porta': 0..1}."""
    W,Hh=1.8,2.1
    def lado(q):
        f=(q.face=='frente')|(q.face=='tras'); a=q.face=='frente'; u=np.where(a,q.u,3.1-q.u); q.pinta(f&(np.abs(q.v-.42)<.07),cor=(faixa,3)); q.pinta(f&((np.abs(u-1.35)<q.fu*.6)|(np.abs(u-2.35)<q.fu*.6))&(q.v>.1),nivel=-1); fx(q,f&(u>1.44)&(u<1.53)&(q.v>.62)&(q.v<.67),'preto',2); q.pinta(f&(np.hypot(u-.75,q.v+.02)<.40),cor=('preto',1))
        if texto: letreiro(q,f,texto,cor_texto or (faixa,3),min(.30,1.9/len(texto)),x=1.55,y=1.12)
    def cab(q):
        f=(q.face=='frente')|(q.face=='tras'); u=np.where(q.face=='frente',q.u,.92-q.u); v=f&(u>.12)&(u<.80)&(q.v>.74)&(q.v<1.40); d=q.face=='dir'; w_=d&q.ret(.12,.72,q.w-.12,1.45); fx(q,w_,'vidro',3); fx(q,w_&(np.mod(q.u-q.v*.5,1.2)<.18),'vidro',5); fx(q,v,'vidro',2); fx(q,v&(np.mod(u-q.v*.5,.6)<.12),'vidro',4); q.pinta(f&(np.abs(q.v-.42)<.07),cor=(faixa,3)); q.pinta(f&(u<q.fu),nivel=-1); q.pinta(f&(np.hypot(u-.25,q.v+.02)<.40),cor=('preto',1))
    with S.nome(nome,pivo=(x,0,z)),S.em(x,z,0,giro):
        with S.junto(): S.caixa(-.55,.30,0,3.1,Hh-.30,W,mat,.0,tex=lado); S.caixa(1.46,.30,0,.92,1.62,W,mat,.0,tex=cab)
        S.caixa(1.98,.30,0,.24,.60,W,mat,.05,tex=lambda q:(fx(q,(q.face=='dir')&(q.v>.32)&(q.v<.48)&((q.u<.32)|(q.u>q.w-.32)),'luz',4),fx(q,(q.face=='dir')&q.ret(.45,.16,q.w-.45,.40),'preto',2),q.pinta(((q.face=='frente')|(q.face=='tras'))&(np.abs(q.v-.42)<.07),cor=(faixa,3)))); S.caixa(2.12,.22,0,.10,.16,W+.02,'preto',.1); S.caixa(-2.12,.22,0,.08,.14,W+.02,'preto',.1)
        for a in (-1.35,1.25):
            for b in (-1,1): _roda(S,a,b*(W/2-.10),.33)
        S.caixa(-2.105,.34,0,.01,Hh-.42,W-.12,'preto',tex=lambda q:(fx(q,tudo(q),'preto',1),fx(q,(q.v<.5)&(q.u>.2)&(q.u<.8),'papelao',3),fx(q,(q.v<.8)&(q.u>.95)&(q.u<1.45),'papelao',2)),sombra=False)
        for s,n in ((-1,nome+'_porta_a'),(1,nome+'_porta_b')):
            with S.nome(n,pivo=(-2.11,0,s*W/2)): S.caixa(-2.125,.34,s*W/4,.03,Hh-.42,W/2-.03,mat,.05,tex=lambda q:fx(q,(q.face=='esq')&q.ret(.14,1.0,q.w-.14,1.45),'vidro',2))
    S.controles[nome+'_porta']=lambda v:{nome+'_porta_a':dict(giro=-105*v),nome+'_porta_b':dict(giro=105*v)}
def caminhao(S,x,z,giro=0,mat='azulao',bau='alvo',faixa=None,texto=None,nome='caminhao'):
    """Caminhão de baú, 6 m, frente para +x."""
    def b(q):
        f=(q.face=='frente')|(q.face=='tras'); q.pinta(f&(np.mod(q.u,.7)<q.fu),nivel=-1)
        if faixa: q.pinta(f&(np.abs(q.v-.4)<.10),cor=(faixa,3))
        if texto: letreiro(q,f,texto,(faixa or 'vermelho',3),.38,y=1.35)
    def c(q): f=(q.face=='frente')|(q.face=='tras'); u=np.where(q.face=='frente',q.u,1.5-q.u); v=f&(u>.35)&(u<1.2)&(q.v>1.05)&(q.v<1.7); fx(q,v,'vidro',2); fx(q,v&(np.mod(u-q.v*.5,.6)<.12),'vidro',4); fx(q,(q.face=='dir')&q.ret(.15,1.05,q.w-.15,1.75),'vidro',3); fx(q,(q.face=='dir')&(q.v>.25)&(q.v<.42)&((q.u<.4)|(q.u>q.w-.4)),'luz',4); q.pinta(f&(np.abs(u-.28)<q.fu*.6),nivel=-1)
    with S.nome(nome,pivo=(x,0,z)),S.em(x,z,0,giro):
        S.caixa(-.85,.75,0,4.3,2.3,2.1,bau,tex=b); S.caixa(-.3,.55,0,5.4,.2,1.0,'preto',.05); S.caixa(2.15,.45,0,1.5,1.95,2.0,mat,tex=c); S.caixa(2.93,.35,0,.12,.25,2.0,'preto',.1)
        for a in (-2.2,-1.3,2.15):
            for d in (-1,1): _roda(S,a,d*.92,.42,.26)
def carro(S,x,z,giro=0,mat='azulao',nome='carro'):
    def corpo(q):
        f=(q.face=='frente')|(q.face=='tras'); q.pinta(f&((np.abs(q.u-1.35)<q.fu*.6)|(np.abs(q.u-2.35)<q.fu*.6)),nivel=-1)
        for c in (.75,3.15): q.pinta(f&(np.hypot(q.u-c,q.v-.03)<.38),cor=('preto',1))
        fx(q,(q.face=='dir')&(q.v>.25)&(q.v<.40)&((q.u<.35)|(q.u>q.w-.35)),'luz',4); fx(q,(q.face=='esq')&(q.v>.25)&(q.v<.40)&((q.u<.35)|(q.u>q.w-.35)),'vermelho',3)
    def vid(q): f=q.face!='topo'; m=f&(q.v>.05)&(q.v<q.h-.06); fx(q,m,'vidro',2); fx(q,m&(np.mod(q.u-q.v*.5,.7)<.1),'vidro',4); q.pinta(((q.face=='frente')|(q.face=='tras'))&(np.abs(q.u-q.w*.5)<.04),mat,tom=.5)
    with S.nome(nome,pivo=(x,0,z)),S.em(x,z,0,giro):
        with S.junto(): S.caixa(0,.28,0,3.9,.50,1.66,mat,.02,tex=corpo); S.caixa(-.15,.78,0,2.0,.48,1.45,mat,.05,tex=vid)
        for a in (-1.2,1.2):
            for b in (-1,1): _roda(S,a,b*.74,.31,.20)
