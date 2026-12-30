"""Peças dos pesadelos de informática: monitor com erro, cabo de monstro, plugue que vira garra e o computador na maca. O lugar em que elas nasceram está em acervo/lugares/pesadelos.py.
São cinza e preto de propósito: o vermelho vem de Efeito('vermelho_e_preto'). Chame cores() antes de usar em outra sala; curva(pontos) alisa o caminho de um cabo."""
from salas import *
FICHAS=[
 {'id': 'tela_de_erro', 'resumo': 'monitor de moldura grossa com X, triângulo, ERRO, 404, carinha triste ou chuvisco', 'canal': 'livre', 'codigo': 'tela', 'cores': 'maquinas_do_medo.cores'},
 {'id': 'cabo_de_monstro', 'resumo': 'cabo grosso e brilhante por uma curva, para tentáculo', 'canal': 'livre', 'codigo': 'fio', 'cores': 'maquinas_do_medo.cores'},
 {'id': 'plugue_garra', 'resumo': 'plugue de rede com os contatos à mostra, a garra do monstro de cabos', 'canal': 'livre', 'codigo': 'conector', 'cores': 'maquinas_do_medo.cores'},
 {'id': 'maca_do_computador', 'resumo': 'computador doente na maca, com lençol, curativo e soro', 'canal': 'livre', 'codigo': 'maca', 'cores': 'maquinas_do_medo.cores'},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'tela_de_erro': {'args': [0, 0.6, 3, 0.8, 0.55, 2, 0.0]},
 'cabo_de_monstro': {'args': [[[-0.7, 0.2, 3], [-0.3, 0.9, 3], [0.3, 0.5, 3], [0.7, 1.2, 3]], 0.09, 0]},
 'plugue_garra': {'args': [0, 0.6, 3]},
 'maca_do_computador': {'args': []},
}

def erro(q,f,k,w,h,on):
    """O que aparece em cada tela: X, triângulo, ERRO, 404, carinha triste ou chuvisco."""
    if not on: q.pinta(f,cor=('pe_breu',1)); return
    p=float(np.median(q.fv)); a,b=q.u-w/2,q.v-h/2; r=min(w,h)*.34; tipo=k%6
    def fundo(n): fx(q,f,'pe_claro',n) if n else fx(q,f,'pe_cinza',2); fx(q,f&(np.mod(np.floor(q.v/p),3)==0),*(('pe_claro',n-1) if n else ('pe_cinza',1)))
    if tipo==0: fundo(0); fx(q,f&((np.abs(a-b)<r*.32)|(np.abs(a+b)<r*.32))&(np.maximum(np.abs(a),np.abs(b))<r),'pe_claro',5)
    elif tipo==1: fundo(0); t=f&(b>-r)&(b<r)&(np.abs(a)<(r-b)*.62); fx(q,t,'pe_claro',5); fx(q,t&(np.abs(a)<max(r*.12,p*.6))&(b<r*.35)&(b>-r*.42),'pe_breu',0); fx(q,t&(np.abs(a)<max(r*.12,p*.6))&(b<-r*.58)&(b>-r*.84),'pe_breu',0)
    elif tipo==2: fundo(4); letreiro(q,f,'ERRO',('pe_breu',0),max(p*7,min(w*.24,h*.4)))
    elif tipo==3: fundo(0); letreiro(q,f,'404',('pe_claro',5),max(p*7,min(w*.30,h*.45)))
    elif tipo==4:
        fundo(2); fx(q,f&(np.abs(np.abs(a)-r*.55)<r*.16)&(np.abs(b-r*.45)<r*.22),'pe_breu',0); d=np.hypot(a,b+r*.95); fx(q,f&(np.abs(d-r*.62)<max(r*.13,p*.6))&(b>-r*.8),'pe_breu',0)
    else: n=acaso_v(np.floor(q.u/p/2).astype(int),np.floor(q.v/p).astype(int),k); fx(q,f,'pe_cinza',1); fx(q,f&(n>.55),'pe_claro',0); fx(q,f&(n>.90),'pe_claro',3)
def tela(S,x,y,z,w,h,k,ordem,**g):
    """Monitor com moldura grossa. ordem 0..1: quando ele acende."""
    e=.035
    def t(q):
        f=q.face=='frente'; v=f&q.ret(e,e*1.5,w-e,h-e); q.pinta(f&~v,nivel=1); on=q.est.get('acesas',1.)>=ordem
        if v.any(): erro(q,v,k,w,h,on)
    with S.nome('telas'): S.caixa(x,y,z,w,h,.16,'pe_breu',.06,tex=t,**g)
def curva(pts,n=7):
    """Passa liso por todos os pontos."""
    p=np.array(pts,float); q=np.vstack([2*p[0]-p[1],p,2*p[-1]-p[-2]]); R=[]
    for i in range(1,len(q)-2):
        for u in np.linspace(0,1,n,endpoint=False): a,b,c,d=q[i-1:i+3]; R.append(.5*(2*b+(c-a)*u+(2*a-5*b+4*c-d)*u*u+(3*b-a-3*c+d)*u**3))
    return [tuple(v) for v in R]+[tuple(p[-1])]
def fio(S,pts,r,k,nome=None,sombra=False):
    """Cabo redondo, com brilho de um lado e marcas de tempos em tempos."""
    def t(q): q.pinta(q.u<-.35,nivel=1); q.pinta(q.u>.45,nivel=-1); q.pinta(np.mod(q.v+k*.13,.62)<.035,nivel=-2)
    m=('pe_cinza','pe_breu','pe_claro','pe_cinza')[k%4]
    if nome:
        with S.nome(nome): return cabo(S,pts,r,m,tex=t,sombra=sombra)
    return cabo(S,pts,r,m,tex=t,sombra=sombra)
def conector(S,x,y,z,giro=0,tomba=0,incl=0,e=1.):
    """A garra: um plugue de rede com os contatos à mostra."""
    def t(q): a=q.face=='frente'; f=(a&(q.v>q.h*.50))|(q.face=='topo'); q.pinta(f&(np.mod(q.u,.030*e)<.014*e),cor=('pe_claro',5)); q.pinta((q.face=='frente')&(q.v<q.h*.16),nivel=-2)
    with S.junto(): S.caixa(x,y,z,.20*e,.24*e,.15*e,'pe_claro',.0,tex=t,giro=giro,tomba=tomba,incl=incl); S.caixa(x,y+.05*e,z-.09*e,.07*e,.16*e,.03*e,'pe_claro',.14,giro=giro,tomba=tomba,incl=incl,sombra=False)
MACA=(-.16,3.0,24)      # x, z e giro
def maca(S):
    x,z,g=MACA
    with S.nome('maca'),S.em(x,z,0,g):
        for a in (-1,1):
            for b in (-1,1): S.caixa(a*.26,.10,b*.62,.035,.52,.035,'pe_cinza',.10); S.cilindro(a*.26,.0,b*.62,.055,.05,'pe_breu',.10,incl=0)
            S.caixa(a*.33,.80,0,.025,.03,1.30,'pe_claro',.10,sombra=False); [S.caixa(a*.33,.66,c,.02,.15,.02,'pe_claro',.0,sombra=False) for c in (-.6,0,.6)]
        S.caixa(0,.28,0,.50,.03,1.20,'pe_cinza',.04); S.caixa(0,.60,0,.62,.10,1.50,'pe_claro',.02)
        S.caixa(0,.70,-.38,.64,.13,.78,'pe_claro',.10,tex=lambda q:q.pinta(np.mod(q.u+.3*q.v,.19)<.02,nivel=-1)); S.caixa(0,.52,-.775,.60,.24,.03,'pe_claro',.06,tex=lambda q:q.pinta((q.face=='frente')&(np.mod(q.u,.15)<.02),nivel=-1),sombra=False)      # lençol
        S.caixa(0,.70,.52,.50,.12,.34,'pe_claro',.16)      # travesseiro
        def cara(q):
            f=q.face=='frente'; v=f&q.ret(.035,.05,q.w-.035,q.h-.035); fx(q,v,'pe_claro',1); fx(q,v&(np.mod(np.floor(q.v/q.fv),3)==0),'pe_claro',0); a,b=q.u-q.w/2,q.v-q.h/2
            for s in (-1,1): c,d=a-s*.125,b-.055; fx(q,v&((np.abs(c-d)<.020)|(np.abs(c+d)<.020))&(np.maximum(np.abs(c),np.abs(d))<.052),'pe_claro',5)
            fx(q,v&(np.abs(np.hypot(a,b+.155)-.085)<.016)&(b>-.125),'pe_claro',5)
        S.caixa(0,.80,.10,.60,.46,.10,'pe_cinza',.10,tex=cara,incl=14)      # o monitor, com olhos em X
        S.caixa(-.20,1.20,.17,.17,.07,.012,'pe_claro',.2,tomba=32,incl=14,sombra=False)      # curativo
        S.cilindro(-.37,.62,.45,.014,1.25,'pe_claro',.12,sombra=False); S.caixa(-.37,1.85,.45,.24,.02,.02,'pe_claro',.12,sombra=False); S.caixa(-.46,1.56,.45,.15,.26,.06,'pe_claro',.16,tex=lambda q:(q.pinta(q.v<q.h*.55,nivel=-2),fx(q,(q.face=='frente')&((np.abs(q.u-q.w/2)<.012)&(np.abs(q.v-.15)<.045)|(np.abs(q.v-.15)<.012)&(np.abs(q.u-q.w/2)<.045)),'pe_breu',0)),sombra=False)      # soro
        cabo(S,curva([(-.46,1.56,.44),(-.50,1.25,.40),(-.40,1.02,.30),(-.27,.98,.20)],4),.018,'pe_claro')

def cores():
    rampa('pe_breu','#050506','#0B0B0D','#121216','#1B1B20','#26262C','#34343C'); rampa('pe_cinza','#101014','#24242A','#3C3C44','#585862','#7A7A84','#A2A2AC'); rampa('pe_claro','#3A3A40','#5E5E66','#86868E','#ACACB4','#D0D0D6','#F4F4F8')
