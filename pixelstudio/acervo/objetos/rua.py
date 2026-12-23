"""A rua: fachadas, postes, árvores, chão molhado."""
from motor import *
import motor
import fonte
from moveis import _escala,fx,letreiro,tudo
from acervo.objetos.luzes import luminaria_tubo
FICHAS=[
 {'id': 'poca', 'nome': 'poça', 'resumo': 'poça de água no chão', 'canal': 'livre'},
 {'id': 'poste', 'resumo': 'poste de rua, aceso ou apagado', 'canal': 'livre'},
 {'id': 'arvore', 'nome': 'árvore', 'resumo': 'árvore de copa redonda', 'canal': 'livre'},
 {'id': 'fachada', 'resumo': 'parede de prédio com vãos de verdade e placa', 'canal': 'livre', 'exemplo': {'args': [0, 4.6], 'kw': {'w': 3.4, 'h': 3.2, 'texto': 'LOJA', 'vaos': [[-1.2, 0.7, 0.2, 2.0], [0.5, 0, 1.3, 2.0]]}}},
 {'id': 'interior', 'resumo': 'miolo de loja atrás de uma vitrine', 'canal': 'livre', 'exemplo': {'args': [-1.4, 1.4, 3.2, 4.8]}},
 {'id': 'reflexos', 'resumo': 'riscos de reflexo de vidro', 'canal': 'livre', 'exemplo': {'args': [0, 0.6, 4.9, 1.4, 1.2]}},
 {'id': 'toldo', 'resumo': 'toldo listrado', 'canal': 'livre', 'exemplo': {'args': [0, 2.0, 4.98]}},
 {'id': 'banco_praca', 'nome': 'banco de praça', 'resumo': 'banco de praça', 'canal': 'livre'},
 {'id': 'guarda_corpo', 'resumo': 'guarda-corpo de metal', 'canal': 'livre', 'exemplo': {'args': [-1.2, 1.2, 3]}},
 {'id': 'caixa_dagua', 'nome': "caixa-d'água", 'resumo': "caixa-d'água", 'canal': 'livre'},
 {'id': 'antena', 'resumo': 'antena de telhado', 'canal': 'livre'},
 {'id': 'palete', 'resumo': 'palete com caixas', 'canal': 'livre'},
 {'id': 'exterior', 'resumo': 'chão, rua e céu para uma cena ao ar livre', 'canal': 'livre', 'exemplo': {'args': []}},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'poca': {'args': [0, 3]}, 'poste': {'args': [0, 3]}, 'arvore': {'args': [0, 3]}, 'banco_praca': {'args': [0, 3]}, 'caixa_dagua': {'args': [0, 3]},
 'antena': {'args': [0, 3]}, 'palete': {'args': [0, 3]},
}

def poca(S,x,z,rx=.7,rz=.4,semente=1):
    """Poça que espelha as peças, o céu e os personagens."""
    px,_,pz=S._pil[-1][1]+S._pil[-1][0]@np.array([x,0,z],float)
    def raio(X,Z): a=np.arctan2(Z-pz,X-px); return np.hypot((X-px)/rx,(Z-pz)/rz)/(.80+.10*np.sin(a*3+semente)+.07*np.sin(a*5+semente*2.))
    p=vazar(S.caixa(x,.002,z,2*rx,.006,2*rz,'chuva',.12,tex=lambda q:q.pinta(raio(q.x,q.z)>1-np.maximum(q.fv/rz,.03),cor=('chuva',4)),sombra=False),lambda P:raio(P[:,0],P[:,2])>1); p.espelho=3; return p
def poste(S,x,z,h=4.6,braco=.9,mat='aco',aceso=False):
    S.cilindro(x,0,z,.09,.35,mat,-.05); S.cilindro(x,.3,z,.05,h-.3,mat,0); S.caixa(x+braco/2,h-.06,z,abs(braco)+.05,.05,.05,mat); S.caixa(x+braco,h-.13,z,.36,.08,.16,mat,.1,tex=lambda q:fx(q,q.face=='base',*(('luz',5) if aceso else ('metal',3))))
    if aceso: S.lampada(x+braco,h-.3,z,.45,4.5)
def arvore(S,x,z,alt=3.6,copa=1.1,semente=1,mat='verde'):
    S.cilindro(x,0,z,.09,alt-copa*1.2,'nogueira',.05,r2=.06)
    def f(e):
        L=copa*e; n=int(L*2.6)+4; t=Tela(n,n,semente); c=n/2; g=np.random.default_rng(semente); yy,xx=np.mgrid[0:n,0:n]+.5; PL=motor.PAL[NOMES.index(mat)]
        for cam,(k,b) in enumerate(((9,.26),(9,.42),(8,.56))):
            for i in range(k): a=g.uniform(0,6.283); d=g.uniform(.2,.75-.12*cam); px,py=c+np.cos(a)*d*L-cam*L*.06,c+np.sin(a)*d*L*.8-cam*L*.10; q=L*g.uniform(.30,.42); m=np.hypot(xx-px,(yy-py)*1.1)<q; s=((xx-px)*-.6+(yy-py)*-.8)/q; t.img[m]=PL[np.digitize(np.where(s>.35,b+.16,np.where(s<-.45,b-.16,b)),CORTES)][m]; t.m|=m
        return t.img,t.m,(c,n*.80)
    e=_escala(S,x,0,z); i,m,a=f(e); S.recorte(i,m,x,alt-copa*1.2,z,a,refaz=lambda k:f(e*k))
def fachada(S,x,z,w=5,h=4.5,mat='reboco',texto=None,cor=('vermelho',3),placa='preto',alt=.32,vaos=(),tijolo=False,esp=.3,y_placa=None):
    """Parede de prédio, com a face da rua em z. vaos = [(x0,y0,x1,y1)] em metros a partir do centro x: buracos de verdade. texto vira placa."""
    def t(q):
        f=q.face=='frente'
        if tijolo: fi=np.floor(q.y/.12); q.pinta(f&(q.grade(q.y,q.fv,.12)|(np.mod(q.x+.13*np.mod(fi,2),.26)<q.fu)),nivel=-1)
        else: q.pinta(f&(q.grade(q.y,q.fv,1.1,0,.6)),nivel=-1)
        q.pinta(f&(q.y<.35),cor=('cinza',2)); q.pinta(f&(np.abs(q.y-.36)<q.fv),cor=('cinza',4))
    a=x-w/2; k=dict(tex=t)
    with S.junto():
        for x0,y0,x1,y1 in sorted(vaos):
            x0+=x; x1+=x
            if x0-a>1e-6: S.caixa((a+x0)/2,0,z+esp/2,x0-a,h,esp,mat,**k)
            if y0>0: S.caixa((x0+x1)/2,0,z+esp/2,x1-x0,y0,esp,mat,**k)
            S.caixa((x0+x1)/2,y1,z+esp/2,x1-x0,h-y1,esp,mat,**k); a=x1
        if x+w/2-a>1e-6: S.caixa((a+x+w/2)/2,0,z+esp/2,x+w/2-a,h,esp,mat,**k)
    S.caixa(x,h,z+esp/2-.05,w+.1,.14,esp+.2,'cinza',.05)
    if texto: S.caixa(x,h-1.15 if y_placa is None else y_placa,z-.07,fonte.largura(texto)*alt/7+alt*1.4,alt*2.1,.14,placa,tex=lambda q:(letreiro(q,q.face=='frente',texto,cor,alt),q.pinta((q.face=='frente')&q.moldura(0,0,q.w,q.h,.03),nivel=1)))
def interior(S,x0,x1,z0,z1,h=2.7,mat='reboco',piso='cinza',luz=True):
    """Sala simples atrás de uma fachada, para o que se vê pelos vãos: fundo, lados, piso, teto e uma calha de luz."""
    x=(x0+x1)/2; z=(z0+z1)/2; k=dict(sombra=False); S.caixa(x,0,z1,x1-x0,h,.05,mat,-.05,**k); S.caixa(x,-.001,z,x1-x0,.004,z1-z0,piso,.05,**k); S.caixa(x,h,z,x1-x0,.05,z1-z0,mat,-.15,**k)
    for a in (x0,x1): S.caixa(a,0,z,.05,h,z1-z0,mat,-.10,**k)
    if luz: luminaria_tubo(S,x,z,h-.06)
def reflexos(S,x,y,z,w,h,giro=0,passo=1.2,larg=.14,inclina=.5,nivel=4):
    """Vidro transparente de vitrine ou janela: só as faixas de reflexo aparecem; o resto deixa ver o que há atrás."""
    R,d=S._pil[-1]; d0=d+R@np.array([x,y,z],float); u=R@giro_m(giro)@np.array([1.,0,0])
    with S.em(x,z,y,giro): p=S.caixa(0,0,0,w,h,.012,'vidro',tex=lambda q:fx(q,tudo(q),'vidro',nivel),sombra=False)
    return vazar(p,lambda P:np.mod((P-d0)@u+w/2-(P[:,1]-d0[1])*inclina,passo)>larg)
def toldo(S,x,y,z,w=2.2,d=.9,cor='vermelho',outra='papel'):
    """Toldo listrado preso na fachada (z = face da parede)."""
    S.caixa(x,y-.16,z-d/2+.02,w,.04,d*1.06,cor,.05,incl=-20,tex=lambda q:q.pinta(np.mod(q.u,.4)<.2,outra)); S.caixa(x,y-.42,z-d+.03,w,.16,.03,cor,.05,tex=lambda q:q.pinta(np.mod(q.u,.4)<.2,outra))
def banco_praca(S,x,z,giro=0):
    with S.em(x,z,0,giro):
        for a in (-.6,.6): S.caixa(a,0,0,.06,.42,.36,'aco')
        for i in range(3): S.caixa(0,.42,-.14+i*.13,1.5,.04,.11,'madeira',.1)
        for i in range(2): S.caixa(0,.52+i*.13,.22,1.5,.10,.03,'madeira',.05)
def guarda_corpo(S,x0,x1,z,h=1.05,mat='metal',passo=.5,y=0.):
    S.caixa((x0+x1)/2,y+h,z,abs(x1-x0),.05,.05,mat,.05); S.caixa((x0+x1)/2,y+h*.5,z,abs(x1-x0),.03,.03,mat)
    for i in range(int(abs(x1-x0)/passo)+1): S.caixa(min(x0,x1)+i*passo,y,z,.04,h,.04,mat)
def caixa_dagua(S,x,z,r=.7,h=1.0,y=.4): S.cilindro(x,y,z,r*.9,h,'azulao',.12,r2=r,tex=lambda q:q.pinta((q.face=='lado')&(np.mod(q.v,.25)<q.fv),nivel=-1)); S.cilindro(x,y+h,z,r*1.04,.16,'azulao',.2,r2=r*.6); S.caixa(x,0,z,1.2,y,1.2,'cinza')
def antena(S,x,z,h=2.6,mat='metal'):
    S.cilindro(x,0,z,.03,h,mat,.05)
    for i in range(4): S.caixa(x,h-.15-i*.22,z,.7-i*.08,.03,.03,mat,.1)
def palete(S,x,z,giro=0,caixas=3):
    with S.em(x,z,0,giro):
        for a in (-.45,0,.45): S.caixa(a,0,0,.1,.1,.95,'compensado',-.08)
        for i in range(5): S.caixa(0,.1,-.42+i*.21,1.1,.03,.14,'compensado',.05)
        for i in range(caixas): S.caixa((i%2-.5)*.54,.13+(i//2)*.42,.02*(i%3-1),.50,.40,.55,'papelao',.03*(i%2),tex=lambda q:(q.pinta((q.face!='topo')&(np.abs(q.v-.2)<.03),cor=('papelao',5)),q.pinta((q.face=='topo')&(np.abs(q.u-q.w/2)<.03),cor=('papelao',5))))
def exterior(S,chao='calcada',ladrilho=.6,larg=16,longe=30,rua=None,rampa_ceu='ceu_dia',cidade_=True):
    """Chão de fora e céu. chao = rampa; rua=(z0, z1) abre uma faixa de asfalto com meio-fio. A sombra alcança mais longe."""
    def t(q): q.pinta(np.array([-.05,0,0,.03])[(acaso_v(np.floor(q.x/ladrilho).astype(int),np.floor(q.z/ladrilho).astype(int),2)*4).astype(int)]!=0,soma=.02); q.pinta((q.grade(q.x,q.fu,ladrilho)|q.grade(q.z,q.fv,ladrilho))&(q.z<14),nivel=-1)
    k=dict(sombra=False); S.alcance=7.
    def ped(z0,z1): S.caixa(0,-.12,(z0+z1)/2,larg,.12,z1-z0,chao,-.04,tex=t if ladrilho else None,**k)
    if rua: ped(-3,rua[0]); ped(rua[1],longe); S.caixa(0,-.24,sum(rua)/2,larg,.12,rua[1]-rua[0],'asfalto',.0,tex=lambda q:q.pinta((np.abs(q.z-sum(rua)/2)<.06)&(np.mod(q.x,2.)<1.1),cor=('papel',3)),**k); [S.caixa(0,-.12,z,larg,.125,.14,'cinza',.12,**k) for z in (rua[0]-.07,rua[1]+.07)]
    else: ped(-3,longe)
    S.ceu=cidade(S.cx,int(S.hz)+4,[(-99,(rampa_ceu,5)),(12,(rampa_ceu,4)),(34,(rampa_ceu,3)),(66,(rampa_ceu,2)),(104,(rampa_ceu,1))],[('vidro',4,34,9),('vidro',3,22,7)] if cidade_ else [],janelas=('vidro',3)); S.livre=dict(x=(-6,6),y=(.2,6),z=(-2.5,longe))
