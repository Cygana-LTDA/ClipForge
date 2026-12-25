"""Como um plano vira o outro."""
import numpy as np, formato
from motor import W
from motor import H
from motor import acaso_v
from efeitos import CREME,PRETO,XX,YY
from efeitos import TRANSICOES
FICHAS=[
 {'id': 'transicao_corte', 'nome': 'transição: corte', 'resumo': 'corte seco', 'canal': 'livre', 'codigo': 'corte'},
 {'id': 'transicao_chicote', 'nome': 'transição: chicote', 'resumo': 'a câmera chicoteia de um plano ao outro', 'canal': 'livre', 'codigo': 'chicote'},
 {'id': 'transicao_iris', 'nome': 'transição: íris', 'resumo': 'círculo que fecha e abre', 'canal': 'livre', 'codigo': 'iris'},
 {'id': 'transicao_porta', 'nome': 'transição: porta', 'resumo': 'duas folhas que se fecham e abrem', 'canal': 'livre', 'codigo': 'porta'},
 {'id': 'transicao_blocos', 'nome': 'transição: blocos', 'resumo': 'troca em blocos de pixel', 'canal': 'livre', 'codigo': 'blocos'},
 {'id': 'transicao_linha', 'nome': 'transição: linha', 'resumo': 'uma linha varre a tela', 'canal': 'livre', 'codigo': 'linha'},
 {'id': 'transicao_empurra', 'nome': 'transição: empurrão', 'resumo': 'um plano empurra o outro', 'canal': 'livre', 'codigo': 'empurra'},
 {'id': 'transicao_escurece', 'nome': 'transição: escurecer', 'resumo': 'escurece e volta', 'canal': 'livre', 'codigo': 'escurece'},
 {'id': 'transicao_clarao', 'nome': 'transição: clarão', 'resumo': 'clareia e volta', 'canal': 'livre', 'codigo': 'clarao'},
 {'id': 'transicao_fusao', 'nome': 'transição: fusão', 'resumo': 'um plano se dissolve no outro, em grãos de pixel', 'canal': 'livre', 'codigo': 'fusao'},
]

def t_corte(A,B,u,cor,n,**k): return A if u<.5 else B
def t_chicote(A,B,u,cor,n,dir=1,**k):
    """A câmera chicoteia para o lado: as duas cenas correm juntas e viram riscos."""
    e=4*u**3 if u<.5 else 1-(2-2*u)**3/2; v=(12*u*u if u<.5 else 3*(2-2*u)**2)/3; fita=np.concatenate([A,B] if dir>0 else [B,A],1); x=int(round((e if dir>0 else 1-e)*W)); L=max(1,int(v*46))
    c=np.arange(W)[None]+x; j=(acaso_v(np.arange(H)//2,7)*L).astype(int)[:,None]; c=(c+j)//L*L-j+L//2; return fita[np.arange(H)[:,None],np.clip(c,0,2*W-1)]
def t_iris(A,B,u,cor,n,em=None,fundo=PRETO,**k):
    em=formato.escolhe((90,150),(240,126)) if em is None else em; v=1-2*u if u<.5 else 2*u-1; r=v**1.3*np.hypot(max(em[0],W-em[0]),max(em[1],H-em[1])); d=np.hypot(XX-em[0],YY-em[1]); o=(A if u<.5 else B).copy(); o[d>=r]=fundo; o[(d>=r)&(d<r+3)]=cor if r>0 else fundo; return o
def t_porta(A,B,u,cor,n,**k):
    v=min(1,2.3*u) if u<.5 else min(1,2.3*(1-u)); w=int(round((1-(1-v)**2)*W/2)); o=(A if u<.5 else B).copy(); esc=cor*.62
    for m,b in ((XX<w,w-1),(XX>=W-w,W-w)): o[m]=cor; o[m&(np.abs(XX-b)<2)]=esc; o[m&(np.abs(np.abs(XX-b)-9)<1)]=esc
    if w>4: o[(np.abs(YY-H//2)<9)&((np.abs(XX-(w-6))<2)|(np.abs(XX-(W-w+5))<2))]=CREME
    return o
def t_blocos(A,B,u,cor,n,lado=15,semente=1,**k):
    b=acaso_v(XX//lado,YY//lado,semente)*.55+((XX//lado)/(W/lado)*.5+(YY//lado)/(H/lado)*.5)*.45; o=A.copy(); q=b*.86+.02; k_=u>q; o[k_]=B[k_]; f=k_&(u<q+.12); o[f]=cor; f2=f&((XX%lado==0)|(YY%lado==0)); o[f2]=cor*.7; return o
def t_linha(A,B,u,cor,n,larg=5,**k):
    """A linha da marca varre a tela na diagonal e revela a cena nova."""
    # na tela deitada a sobra dos lados é só a que a inclinação pede: com a da vertical, a linha passaria um terço do tempo fora da tela
    e=u*u*(3-2*u); p=XX+(YY-H/2)*.35; s=formato.escolhe(W*.35,H*.175+7); x=-s-larg+(formato.escolhe(W*1.7,W+2*s)+2*larg)*e; o=np.where((p<x)[...,None],B,A); o[np.abs(p-x)<larg]=cor; o[(np.abs(p-x)>=larg)&(np.abs(p-x)<larg+1)]=CREME; return o
def t_empurra(A,B,u,cor,n,dir='cima',**k):
    e=u*u*(3-2*u); d=int(round(e*(H if dir in('cima','baixo') else W))); 
    if dir=='cima': return np.concatenate([A,B],0)[d:d+H]
    if dir=='baixo': return np.concatenate([B,A],0)[H-d:2*H-d]
    return np.concatenate([A,B],1)[:,d:d+W] if dir=='esquerda' else np.concatenate([B,A],1)[:,W-d:2*W-d]
def t_escurece(A,B,u,cor,n,**k): v=abs(2*u-1); return (A if u<.5 else B)*(np.ceil(v*4)/4)
def t_clarao(A,B,u,cor,n,**k): v=1-abs(2*u-1); o=(A if u<.5 else B); return o+(CREME-o)*(np.round(v*4)/4)
def t_fusao(A,B,u,cor,n,lado=1,**k):
    """Dissolve sem misturar cores: cada pixel troca na sua vez, em ordem regular (matriz de Bayer 4x4). lado = tamanho do grão."""
    M=np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]]); return np.where((u>(M[YY.astype(int)//lado%4,XX.astype(int)//lado%4]+.5)/16)[...,None],B,A)

TRANSICOES.update(corte=t_corte,chicote=t_chicote,iris=t_iris,porta=t_porta,blocos=t_blocos,linha=t_linha,empurra=t_empurra,escurece=t_escurece,clarao=t_clarao,fusao=t_fusao)
