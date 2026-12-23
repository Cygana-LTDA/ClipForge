"""Os móveis das cinco salas aprovadas."""
from motor import *
import numpy as np
from motor import Tela
FICHAS=[
 {'id': 'mesa', 'resumo': 'mesa simples de quatro pés', 'canal': 'livre', 'exemplo': {'args': [0, 3, 1.4, 0.7]}},
 {'id': 'cadeira', 'resumo': 'cadeira de quatro pés', 'canal': 'livre'},
 {'id': 'estante', 'resumo': 'estante de livros e caixas', 'canal': 'livre'},
 {'id': 'luminaria', 'nome': 'luminária', 'resumo': 'luminária de cúpula pendurada', 'canal': 'livre', 'exemplo': {'kw': {'teto': 2.95}}},
 {'id': 'janela_esq', 'nome': 'janela esquerda', 'resumo': 'caixilho de um vão da parede esquerda', 'canal': 'livre', 'exemplo': {'sem_imagem': True}},
 {'id': 'porta', 'resumo': 'porta na parede do fundo', 'canal': 'livre', 'exemplo': {'args': [0]}},
 {'id': 'painel', 'resumo': 'painel ou tela na parede do fundo', 'canal': 'livre', 'exemplo': {'args': [0, 1.2, 1.4, 0.8]}},
 {'id': 'tapete', 'resumo': 'tapete com filete', 'canal': 'livre', 'exemplo': {'args': [0, 3, 1.8, 1.2]}},
 {'id': 'vaso', 'resumo': 'vaso reto', 'canal': 'livre'},
 {'id': 'planta', 'resumo': 'planta de folhas compridas em vaso', 'canal': 'livre'},
 {'id': 'caneca', 'resumo': 'caneca', 'canal': 'livre', 'exemplo': {'args': [0, 0, 3]}},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'cadeira': {'args': [0, 3]}, 'estante': {'args': [0, 3]}, 'vaso': {'args': [0, 3]}, 'planta': {'args': [0, 3]},
 'janela_esq': {'args': [[2.2, 0.9, 3.8, 2.3]], 'sala': {'esq': -1.6, 'dir': 4, 'vaos_esq': [[2.2, 0.9, 3.8, 2.3]]}, 'camera': {'x': 0.6, 'z': 1.2, 'giro': -50}},
}

def mesa(S,x,z,w,d,h=.75,mat='preto',filete='vermelho',pe='preto',esp=.055,giro=0,tex=None,brilho=.45,tom=-.16):
    """Mesa reta: tampo com filete de cor na borda e dois pés de painel."""
    def t(q):
        b=q.face=='topo'; q.pinta(~b&(q.v<q.fv*1.0),filete)
        if tex: tex(q)
    with S.em(x,z,0,giro):
        S.caixa(0,h-esp,0,w,esp,d,mat,tom,tex=t).brilho=brilho
        for s in (-1,1): S.caixa(0,0,s*(d/2-.28),w*.62,.05,.07,pe); S.caixa(0,.05,s*(d/2-.28),w*.34,h-esp-.05,.09,pe)
def cadeira(S,x,z,giro=0,mat='cinza',metal='metal',alt=.96,tom=-.04):
    """Cadeira de reunião, virada para +z com giro 0 (de costas para a câmera)."""
    with S.em(x,z,0,giro):
        for a in (-.19,.19):
            for b in (-.18,.2): S.caixa(a,0,b,.035,.43,.035,metal,-.06)
        S.caixa(0,.42,.01,.46,.07,.45,mat,tom); S.caixa(-.17,.49,-.21,.03,.12,.03,metal); S.caixa(.17,.49,-.21,.03,.12,.03,metal)
        for a in (-.19,.19): S.caixa(a,.49,-.22,.04,alt-.66,.04,metal,-.06)
        S.caixa(0,.55,-.22,.42,.13,.045,mat,tom)
        with S.junto(): S.caixa(0,alt-.18,-.22,.46,.14,.05,mat,tom); S.caixa(0,alt-.04,-.22,.38,.035,.05,mat,tom)
def estante(S,x,z,w=.75,h=2.05,d=.34,niveis=5,mat='nogueira',itens=None,giro=0):
    """Estante aberta. itens[nível] = lista de (largura, altura, rampa, tom, tipo) da esquerda para a direita;
    tipo: 'pasta' (lombada com etiqueta), 'livro', 'caixa', 'vao'. Nível 0 é o de baixo."""
    e=.035
    with S.em(x,z,0,giro):
        with S.junto():
            for a in (-1,1): S.caixa(a*(w/2-e/2),0,0,e,h,d,mat)
            S.caixa(0,0,d/2-.01,w-2*e,h,.02,mat,-.22)
            for i in range(niveis+1): S.caixa(0,.06+i*(h-.06-e)/niveis,0,w-2*e,e,d,mat)
        passo=(h-.06-e)/niveis
        for i,l in enumerate(itens or []):
            a=-w/2+e+.01; y=.06+e+i*passo
            for lw,lh,m,tm,tipo in l:
                if tipo!='vao':
                    def t(q,tipo=tipo):
                        f=q.face=='frente'
                        if tipo=='pasta': q.pinta(f&q.ret(q.fu,q.h*.52,q.w-q.fu,q.h*.80),'papel',soma=.05); q.pinta(f&q.fioh(q.h*.2)&(np.abs(q.u-q.w/2)<q.fu*.6),'preto')
                        if tipo=='livro': q.pinta(f&q.fioh(q.h*.78),soma=.22)
                        if tipo=='caixa': q.pinta(f&q.ret(q.w*.3,q.h*.45,q.w*.7,q.h*.45+q.fv*2),'papel')
                    S.caixa(a+lw/2,y,-.02-(.02 if tipo=='caixa' else 0),lw-.004,min(lh,passo-e-.02),d*.72,m,tm,tex=t)
                a+=lw
def luminaria(S,x,z,y=2.5,r=.24,h=.22,mat='vermelho',teto=None,forca=.35,raio=2.4,fio='preto'):
    """Pendente em cone, aceso, com fio até o teto. y é a altura da boca."""
    teto=teto or S.teto
    S.cilindro(x,y+h+.06,z,.008,teto-y-h-.06,fio,sombra=False,tex=None); S.cilindro(x,y+h,z,.045,.07,'metal'); S.cilindro(x,teto-.04,z,.07,.04,fio)
    S.cilindro(x,y,z,r,h,mat,r2=.06,aberto=('base',),sombra=False,tex=lambda q:(q.pinta(q.dentro,'luz',tom=.75),q.pinta(~q.dentro,soma=.10),q.pinta(~q.dentro&(q.v<q.fv),soma=.2)))
    S.lampada(x,y-.05,z,forca,raio)
def janela_esq(S,vao,colunas=2,linhas=1,mat='preto',e=.05,rec=.10):
    """Caixilho da janela na parede esquerda, dentro do vão (z0,y0,z1,y1), com peitoril. Devolve os panos para S.sol."""
    z0,y0,z1,y1=vao; x=S.esq-rec; zm,ym=(z0+z1)/2,(y0+y1)/2; k=dict(sombra=False)
    with S.junto():
        S.caixa(x,y0,zm,e,e,z1-z0,mat,.1,**k); S.caixa(x,y1-e,zm,e,e,z1-z0,mat,.1,**k)
        for i in range(colunas+1): S.caixa(x,y0,z0+e/2+i*(z1-z0-e)/colunas,e,y1-y0,e,mat,.1,**k)
        for i in range(1,linhas): S.caixa(x,y0+i*(y1-y0)/linhas-e/2,zm,e,e,z1-z0,mat,.1,**k)
    S.caixa(S.esq+.03,y0-.05,zm,.18,.05,z1-z0+.12,'papel',-.12,**k)
    return [(z0+e+i*(z1-z0)/colunas,y0+e+j*(y1-y0)/linhas,z0+(i+1)*(z1-z0)/colunas-e,y0+(j+1)*(y1-y0)/linhas-e) for i in range(colunas) for j in range(linhas)]
def porta(S,x,w=.86,h=2.1,mat='nogueira',batente='cinza',z=None,tex=None,nome='porta',vao=False):
    """Porta na parede do fundo. Com vao=True (e o mesmo vão em S.comodo(vaos_fundo=[(x-w/2,0,x+w/2,h)])) ela abre: estado={'porta': 0..1};
    valor negativo abre para fora."""
    z=z or S.fundo
    def t(q): q.pinta(q.moldura(.1,.95,q.w-.1,q.h-.12),nivel=-1); q.pinta(q.moldura(.1,.12,q.w-.1,.85),nivel=-1); tex and tex(q)
    with S.junto():
        for a in (-1,1): S.caixa(x+a*(w/2+.04),0,z-.03,.08,h+.08,.06,batente)
        S.caixa(x,h,z-.03,w,.08,.06,batente)
    if vao: S.corredor('fundo',x-w/2,x+w/2,h)
    with S.nome(nome,pivo=(x-w/2,0,z-.012)): S.caixa(x,0,z-.012,w,h,.024,mat,tex=t); S.caixa(x+w/2-.1,1.0,z-.05,.11,.03,.04,'metal',.2)
    S.controles[nome]=lambda v:{nome:dict(giro=80*v)}
def painel(S,x,y,w,h,mat='preto',moldura='metal',tex=None,parede='fundo',z=None,esp=.05):
    """Quadro ou painel na parede do fundo (x = centro) ou na esquerda (x vale o z do centro). tex pinta o miolo."""
    b=.035
    def t(q):
        f=q.face==('frente' if parede=='fundo' else 'dir'); q.pinta(~f,moldura); q.pinta(f&q.moldura(0,0,q.w,q.h,b),moldura); tex and tex(q)
    if parede=='fundo': S.caixa(x,y,(z or S.fundo)-esp/2,w,h,esp,mat,tex=t)
    else: S.caixa(S.esq+esp/2,y,x,esp,h,w,mat,tex=t)
def tapete(S,x,z,w,d,mat='cinza',filete='vermelho',tom=0.,borda=.12,giro=0,tex=None):
    def t(q):
        f=q.face=='topo'; q.pinta(f&q.moldura(borda,borda,q.w-borda,q.h-borda,.03),filete); tex and tex(q)
    S.caixa(x,0,z,w,.012,d,mat,tom,tex=t,giro=giro)
def vaso(S,x,z,r=.17,h=.34,mat='papel'):
    S.cilindro(x,0,z,r*.74,h,mat,r2=r); S.cilindro(x,h-.02,z,r+.015,.05,mat,.08); S.cilindro(x,h+.02,z,r-.02,.012,'nogueira',-.2)
def planta(S,x,z,alt=1.5,mat='verde',pote='papel',r=.17,h=.34,folhas=11,semente=1,larg=.66):
    """Planta de folhas compridas em vaso: vaso sólido + folhas desenhadas à mão, na escala da distância."""
    def faz(e): return _folhas(e,alt,h,mat,folhas,semente,larg)
    vaso(S,x,z,r,h,pote); e=S.f/z; i,m,a=faz(e); S.recorte(i,m,x,h+.02,z-.001,a,refaz=lambda q:faz(e*q))
def _folhas(e,alt,h,mat,folhas,semente,larg):
    w,hh=int(larg*2.2*e),int((alt-h)*e)+4; t=Tela(w,hh+6,semente); t.n*=.2; g=np.random.default_rng(semente); cx=w/2; L=[]
    for i in range(folhas):
        lado=i/(folhas-1)*2-1; L.append((lado*1.0+g.uniform(-.07,.07),hh*(1-.30*abs(lado))*g.uniform(.80,1.0) if i%2 else hh*(.70-.12*abs(lado))*g.uniform(.9,1.05)))
    for n,i in enumerate(sorted(range(folhas),key=lambda i:(i%2==0)*10-abs(L[i][0]))):
        a,c=L[i]; lg=max(1.7,e*(.050 if i%2 else .058)); pts=[]; x0,y0=cx+a*e*.05,hh; an=a*.45
        for k in range(13): pts.append((x0,y0)); x0+=np.sin(an)*c/12; y0-=np.cos(an)*c/12; an+=a*(.02+.017*k)
        esq,dr=[],[]
        for k,(px,py) in enumerate(pts):
            u=k/12; q=pts[min(k+1,12)]; b=pts[max(k-1,0)]; vx,vy=q[0]-b[0],q[1]-b[1]; m=np.hypot(vx,vy)+1e-6; l=lg*(.22+.78*np.sin(np.pi*min(1,max(0,(u-.12)/.88))**.8)) if u<1 else 0
            esq.append((px+vy/m*l,py-vx/m*l)); dr.append((px-vy/m*l,py+vx/m*l))
        esc=(.02 if i%2==0 else -.14)-.09*(a>.1)+g.uniform(-.03,.03); t.poli(esq+pts[::-1],mat,esc+.16,.10); t.poli(dr+pts[::-1],mat,esc-.08,.10)
    return t.img,t.m,(cx,hh)
def caneca(S,x,y,z,mat='branco'):
    S.cilindro(x,y,z,.045,.10,mat); S.caixa(x+.062,y+.025,z,.03,.055,.012,mat,-.2)
