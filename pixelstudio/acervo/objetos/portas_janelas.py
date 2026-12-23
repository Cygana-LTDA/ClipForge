"""Portas e janelas que abrem."""
from motor import *
from moveis import fx,letreiro,tudo
FICHAS=[
 {'id': 'porta_parede', 'resumo': 'porta que abre, em qualquer parede', 'canal': 'livre', 'exemplo': {'args': [0, 4.98]}},
 {'id': 'porta_vidro', 'resumo': 'porta de vidro que abre', 'canal': 'livre', 'exemplo': {'args': [0, 4.9]}},
 {'id': 'janela', 'resumo': 'janela com céu ou o vidro que você desenhar', 'canal': 'livre', 'exemplo': {'args': [0, 1.0, 4.98]}},
 {'id': 'janela_redonda', 'resumo': 'janela redonda', 'canal': 'livre', 'exemplo': {'args': [0, 1.5, 4.98]}},
]

def porta_parede(S,x,z,giro=0,w=.9,h=2.1,mat='nogueira',batente='cinza',nome='porta',texto=None,tex=None,fora=None):
    """Porta em qualquer parede (z = face da parede), com fundo escuro pintado: abre com estado={nome: 0..1} (negativo abre para o outro
    lado), sem precisar de vão. fora=(rampa, nível) troca o escuro por uma cor, por exemplo o céu."""
    def t(q):
        f=(q.face=='frente')|(q.face=='tras'); q.pinta(f&q.moldura(.1,.95,q.w-.1,q.h-.12),nivel=-1); q.pinta(f&q.moldura(.1,.12,q.w-.1,.85),nivel=-1); tex and tex(q)
        if texto: letreiro(q,q.face=='frente',texto,('papel',5),.09,y=1.6)
    def buraco(q):
        f=q.face=='frente'; v=q.v/q.h; a=np.abs(q.u-q.w/2)/q.w; fx(q,tudo(q),*(fora or ('preto',1)))
        if not fora: fx(q,f&(v<.16)&(a<.5-v*.9),'cinza',1); fx(q,f&(v>=.16)&(a<.36)&(v<.9),'cinza',0)
    with S.em(x,z,0,giro):
        with S.junto():
            for a in (-1,1): S.caixa(a*(w/2+.04),0,-.03,.08,h+.08,.06,batente)
            S.caixa(0,h,-.03,w,.08,.06,batente)
        S.caixa(0,0,-.003,w,h,.006,'preto',tex=buraco,sombra=False)
        with S.nome(nome,pivo=(-w/2,0,-.02)): S.caixa(0,0,-.02,w,h,.024,mat,tex=t); S.caixa(w/2-.1,1.0,-.05,.11,.03,.04,'metal',.2)
    S.controles[nome]=lambda v:{nome:dict(giro=80*v)}
def porta_vidro(S,x,z,giro=0,w=1.6,h=2.2,mat='preto',nome='porta_vidro',fundo=('vidro',3)):
    """Porta de correr de vidro, duas folhas: estado={nome: 0..1}. Aberta mostra o que há atrás (faça um vão)."""
    def t(q): f=(q.face=='frente')|(q.face=='tras'); fx(q,f,*fundo); k=np.mod(q.u-q.v*.55,.9); fx(q,f&(k<.16),fundo[0],fundo[1]+1); fx(q,f&(k>.22)&(k<.27),fundo[0],fundo[1]+1); q.pinta(f&q.moldura(0,0,q.w,q.h,.05),mat,tom=.4); q.pinta(~f,mat)
    with S.em(x,z,0,giro):
        with S.junto(): S.caixa(0,h,0,w+.16,.12,.12,mat); [S.caixa(a*(w/2+.04),0,0,.08,h,.12,mat) for a in (-1,1)]
        for a,n in ((-1,nome+'_e'),(1,nome+'_d')):
            with S.nome(n): S.caixa(a*w/4,0,a*.02,w/2,h,.03,'vidro',tex=t); S.caixa(a*.07,.95,-.05,.03,.35,.03,'metal',.2)
    r=S._pil[-1][0]@giro_m(giro)@np.array([1,0,0]); S.controles[nome]=lambda v:{nome+'_e':dict(x=-r[0]*w*.46*v,z=-r[2]*w*.46*v),nome+'_d':dict(x=r[0]*w*.46*v,z=r[2]*w*.46*v)}
def janela(S,x,y,z,giro=0,w=1.2,h=1.2,colunas=2,linhas=2,mat='preto',vidro=None,cores=(('ceu_dia',4),('ceu_dia',3),('ceu_dia',2),('ceu_dia',1))):
    """Janela de encostar na parede, sem vão: o vidro é pintado (faixas de céu de baixo para cima, em `cores`; ou vidro(q, f)).
    Para ver o céu de verdade, com chuva, use janela_esq e os vãos do cômodo."""
    def t(q):
        f=q.face=='frente'
        if vidro: return vidro(q,f)
        for i,c in enumerate(cores): fx(q,f&(q.v>(0,.35,.62,.85)[i]*q.h),*c)
        q.pinta(f&(np.mod(q.u-q.v*.55,1.1)<.12),nivel=1)
    with S.em(x,z,y,giro):
        S.caixa(0,0,-.01,w,h,.02,'vidro',tex=t,sombra=False)
        with S.junto():
            for i in range(colunas+1): S.caixa(-w/2+i*w/colunas,-.03,-.04,.05,h+.06,.05,mat,.1)
            for i in range(linhas+1): S.caixa(0,i*h/linhas-.025,-.04,w,.05,.05,mat,.1)
        S.caixa(0,-.09,-.08,w+.14,.05,.16,'papel',-.1)
def janela_redonda(S,x,y,z,giro=0,r=.6,mat='branco',vidro=None):
    """De encostar na parede, com vidro pintado (noite com luzes)."""
    def t(q):
        c=q.face=='topo'
        if vidro: return vidro(q,c)
        fx(q,c,'azul',1); fx(q,c&(q.v<r*.9),'azul',0); i,j=np.floor(q.u/.05).astype(int),np.floor(q.v/.05).astype(int); fx(q,c&(q.v<r*.85)&(acaso_v(i,j,4)>.8),'luz',2); fx(q,c&(np.hypot(q.u-r*1.4,q.v-r*1.45)<r*.13),'luz',4)
    with S.em(x,z,y,giro):
        S.cilindro(0,-.01,-.02,r,.02,'azul',incl=-90,tex=t,sombra=False); S.cilindro(0,-.05,-.05,r+.07,.10,mat,.05,incl=-90,arco=(-180,180),furo=r-.01,aberto=('base',),sombra=False)
        with S.junto(): S.caixa(0,-r,-.05,.045,2*r,.03,mat,sombra=False); S.caixa(0,-.022,-.05,2*r,.045,.03,mat,sombra=False)
