"""Cabos, rede e técnica."""
from motor import *
from moveis import fx,tudo
FICHAS=[
 {'id': 'cabo', 'resumo': 'cabo por uma lista de pontos', 'canal': 'livre', 'exemplo': {'args': [[[-0.6, 0.05, 3], [0, 0.05, 2.8], [0.2, 0.6, 3], [0.6, 0.6, 3]]]}},
 {'id': 'cabo_marca', 'resumo': 'cabo de rede grosso, vermelho com borda clara', 'canal': 'atomx', 'exemplo': {'args': [[[-0.6, 0.1, 3], [0.1, 0.1, 3], [0.1, 0.8, 3], [0.7, 0.8, 3]]]}},
 {'id': 'rack', 'resumo': 'armário de rede com luzes (vira alarme pelo estado)', 'canal': 'livre'},
 {'id': 'bobina', 'resumo': 'bobina de cabo no chão', 'canal': 'livre'},
 {'id': 'escada', 'resumo': 'escada de abrir', 'canal': 'livre'},
 {'id': 'caixa_ferramentas', 'resumo': 'caixa de ferramentas', 'canal': 'livre'},
 {'id': 'multimetro', 'nome': 'multímetro', 'resumo': 'medidor elétrico de bancada', 'canal': 'livre'},
 {'id': 'frasco', 'resumo': 'frasco de líquido colorido', 'canal': 'livre'},
 {'id': 'roteador', 'resumo': 'roteador com antenas e luz', 'canal': 'livre'},
 {'id': 'wifi_teto', 'nome': 'Wi-Fi de teto', 'resumo': 'ponto de Wi-Fi redondo no teto', 'canal': 'livre', 'exemplo': {'kw': {'teto': 2.4}}},
 {'id': 'cone', 'resumo': 'cone de obra', 'canal': 'livre'},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'rack': {'args': [0, 3]}, 'bobina': {'args': [0, 3]}, 'escada': {'args': [0, 3]}, 'caixa_ferramentas': {'args': [0, 3]}, 'multimetro': {'args': [0, 3]},
 'frasco': {'args': [0, 3]}, 'roteador': {'args': [0, 3]}, 'cone': {'args': [0, 3]},
}

def cabo(S,pts,larg=.03,mat='preto',nivel=None,tex=None,sombra=False):
    """Cabo por uma linha quebrada de pontos (x, y, z). nivel fixa a cor; larg em metros no meio do caminho.
    Com nome, cresce ao longo do caminho: estado={'cabo': dict(v=0..1)}."""
    p=[S._pil[-1][1]+S._pil[-1][0]@np.array(q,float) for q in pts]; z=max(.3,np.mean([abs(q[2]) for q in p]))
    return S.junta(Cabo(S,p,larg/2/z,mat,tex=tex or ((lambda q:fx(q,tudo(q),mat,nivel)) if nivel is not None else None),sombra=sombra))
def cabo_marca(S,pts,larg=.09,miolo='vermelho',borda=('cabo',5)):
    """O cabo da AtomX: miolo vermelho em três tons com contorno claro. Faça as curvas com cotovelos de 45 graus."""
    def t(q):
        for a,b,c in ((-9,-.6,borda),(-.6,-.2,(miolo,4)),(-.2,.2,(miolo,3)),(.2,.6,(miolo,2)),(.6,9,(borda[0],borda[1]-1))): fx(q,(q.u>=a)&(q.u<b),*c)
    return cabo(S,pts,larg,tex=t)
def rack(S,x,z,giro=0,w=.62,h=2.05,d=.9,semente=1,led='led'):
    """Rack com LEDs. estado={'rack': dict(cores={'led':'vermelho'})} põe em alarme; dict(luz=0) apaga."""
    n=int((h-.12)/.075); tip=[('sw','srv','srv','pat','disco','srv','cego')[int(acaso(semente,i)*7)] for i in range(n)]
    def t(q):
        f=q.face=='frente'; q.pinta(f,cor=('rack',1)); q.pinta(f&q.moldura(0,0,q.w,q.h,.03),cor=('rack',4)); e=(q.face=='esq')|(q.face=='dir'); q.pinta(e&q.moldura(.06,.06,q.w-.06,q.h-.06),nivel=-1); q.pinta(e&(np.abs(q.v-q.h*.52)<q.fv),nivel=-1)
        i=np.floor((q.v-.06)/.075).astype(int); v=(q.v-.06)-i*.075; u=(q.u-.07)/(q.w-.14); m=f&(u>0)&(u<1)&(i>=0)&(i<n)
        for k in range(n):
            a=m&(i==k)
            if not a.any(): continue
            ty=tip[k]; c=np.floor(u*18).astype(int); g=acaso_v(c,k,semente); fx(q,a,'rack',{'cego':1,'pat':2,'sw':2,'srv':3,'disco':2}[ty]); fx(q,a&(v>.075-np.maximum(q.fv,.012)),'rack',4 if ty!='cego' else 2); o=a&(v>.018)&(v<.05)
            if ty=='pat': fx(q,o&(c%2==1),'cabo',4); fx(q,o&(c%4==1),'cabo',2)
            if ty=='sw': fx(q,o&(c%2==0)&(c<14),led,3); fx(q,o&(c%2==0)&(c<14)&(g<.3),led,1); fx(q,o&(c==16),led,4)
            if ty=='srv': fx(q,o&(c%4!=0)&(c<13),'rack',1); fx(q,o&(c==16),led,3)
            if ty=='disco': fx(q,o&(c%3!=0),'rack',4); fx(q,o&(c%3==1)&(v<.03),led,3)
    with S.em(x,z,0,giro): return S.caixa(0,0,d/2,w,h,d,'rack',tex=t)
def bobina(S,x,z,giro=30,r=.27,larg=.24,cor='cabo',disco='compensado',y=0.):
    with S.em(x,z,y+r,giro):
        def dis(q): c=q.face=='topo'; d=np.hypot(q.u-r,q.v-r); fx(q,c&(d>r-q.fv*1.1),disco,4); fx(q,c&(np.abs(d-r*.46)<q.fv*.6),disco,2); fx(q,c&(d<r*.17),'preto',0)
        with S.junto():
            for s in (-1,1): S.cilindro(0,-.0125,s*larg/2,r,.025,disco,-.06,incl=-90,tex=dis)
        S.cilindro(0,-larg/2+.02,0,r*.80,larg-.04,cor,.10,incl=-90,tex=lambda q:q.pinta(np.mod(q.v,.06)<.03,nivel=-1))
def escada(S,x,z,giro=0,h=1.12,degraus=3):
    with S.em(x,z,0,giro):
        a=11; c=h/np.cos(np.radians(a)); av=h*np.tan(np.radians(a))/2; k=dict(sombra=False)
        for s in (-1,1): S.caixa(s*.17,h/2-c/2,av,.035,c,.03,'metal',-.12,incl=-a,**k); S.caixa(s*.20,h/2-c/2,-av,.04,c,.05,'metal',.06,incl=a,**k)
        for i in range(1,degraus+1): S.caixa(0,h*i/(degraus+1),-2*av*(1-i/(degraus+1)),.36,.035,.12,'metal',.02,**k)
        S.caixa(0,h,0,.46,.04,.2,'vermelho',.05)
def caixa_ferramentas(S,x,z,giro=0,y=0.,mat='azulao'):
    with S.em(x,z,y,giro):
        S.caixa(0,0,0,.44,.17,.22,mat,.02,tex=lambda q:q.pinta((q.face=='frente')&(q.ret(.08,q.h-.05,.12,q.h)|q.ret(q.w-.12,q.h-.05,q.w-.08,q.h)),cor=('metal',4))); S.caixa(0,.17,0,.45,.05,.23,mat,.14)
        for s in (-1,1): S.caixa(s*.09,.22,0,.025,.05,.03,'metal')
        S.caixa(0,.27,0,.22,.028,.035,'metal',.1)
def multimetro(S,x,z,y=0.,giro=0):
    def t(q): f=q.face=='frente'; fx(q,f,'ambar',3); fx(q,f&q.ret(.018,.115,q.w-.018,.165),'vidro',4); fx(q,f&(np.hypot(q.u-q.w/2,q.v-.07)<.025),'preto',2); fx(q,f&(np.abs(q.u-q.w/2)<q.fu*.6)&(q.v>.07)&(q.v<.095),'papel',5)
    with S.em(x,z,y,giro): S.caixa(0,0,0,.10,.18,.045,'ambar',tex=t)
def frasco(S,x,z,y=0.,liq='azul',tampa='vermelho',r=.04,h=.14,mat='alvo'):
    S.cilindro(x,y,z,r,h,mat,.05,tex=lambda q:q.pinta((q.face=='lado')&(q.v>h*.25)&(q.v<h*.62),liq)); S.cilindro(x,y+h,z,r*.55,.05,tampa,.05)
def roteador(S,x,z,y=0.,giro=0):
    with S.em(x,z,y,giro):
        S.caixa(0,0,0,.26,.05,.16,'preto',.1,tex=lambda q:[fx(q,(q.face=='frente')&(np.abs(q.u-.05-i*.035)<.007)&(q.v>.02)&(q.v<.035),'led',3) for i in range(4)])
        for a in (-1,1): S.caixa(a*.10,.05,.06,.018,.17,.018,'preto',.1)
def wifi_teto(S,x,z,teto=None,r=.17):
    """Ponto de Wi-Fi redondo no teto, com luz. Com nome: estado={'ap1': dict(luz=0)} apaga."""
    teto=S.teto if teto is None else teto; S.cilindro(x,teto-.05,z,r,.05,'alvo',.1,r2=r*1.1,sombra=False,tex=lambda q:(fx(q,q.face=='base','alvo',3),fx(q,(q.face=='base')&(np.hypot(q.u-r*1.1,q.v-r*1.1)<np.maximum(r*.35,q.fu)),'led',3)))
def cone(S,x,z,h=.5): S.caixa(x,0,z,.34,.03,.34,'preto',.05); S.cilindro(x,.03,z,.13,h,'vermelho',.12,r2=.03,tex=lambda q:q.pinta((q.v>h*.38)&(q.v<h*.62),'papel'))
