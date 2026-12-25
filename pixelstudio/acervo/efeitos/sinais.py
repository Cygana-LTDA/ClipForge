"""Sinais desenhados sobre a cena: exclamação, coração, nota, gota, confete."""
import numpy as np
import fonte, formato
from motor import W
from motor import H
from motor import acaso
from efeitos import C,CREME,PRETO,XX,YY,cola,pontos,reta,texto
from efeitos import EFEITOS
from acervo.efeitos.clima import _na_mesma_densidade,_solto
FICHAS=[
 {'id': 'linhas', 'resumo': 'linhas de velocidade ou de espanto', 'canal': 'livre'},
 {'id': 'exclama', 'resumo': 'ponto de exclamação sobre a cabeça', 'canal': 'livre'},
 {'id': 'brilho', 'resumo': 'estrelinhas de brilho', 'canal': 'livre'},
 {'id': 'coracao', 'nome': 'coração', 'resumo': 'corações que sobem', 'canal': 'livre'},
 {'id': 'nota', 'resumo': 'notas de música que sobem', 'canal': 'livre'},
 {'id': 'zzz', 'resumo': 'zzz de sono', 'canal': 'livre'},
 {'id': 'gota', 'resumo': 'gota de suor', 'canal': 'livre'},
 {'id': 'confete', 'resumo': 'confete caindo', 'canal': 'livre'},
 {'id': 'onda', 'resumo': 'ondas de sinal que se abrem', 'canal': 'livre'},
 {'id': 'sinal', 'resumo': 'barrinhas de sinal, com ou sem conexão', 'canal': 'livre', 'exemplo': {'kw': {'v': 3}}},
]

def e_linhas(img,t,d,pt,info,n=None,livre=62,cor='#F3ECD6',lado=False):
    """Linhas de velocidade: para o centro (susto, zoom) ou, com lado=True, correndo na horizontal."""
    k=int(t*12); c=C(cor); x0,y0=(pt[0],pt[1]) if pt else formato.escolhe((90,140),(240,118))
    # o vão livre é em pé na tela em pé e deitado na deitada; as linhas vão até o canto mais longe
    ax,ay=formato.escolhe((1,1.5),(1.25,1)); q=formato.escolhe(190,np.hypot(max(x0,W-x0)/ax,max(y0,H-y0)/ay))
    if n is None: n=_na_mesma_densidade(30,W*H,180*320) if lado else formato.escolhe(30,45)      # em volta, conta a borda da tela; correndo, a área
    for i in range(n):
        if lado: y=_solto('l',k,i)*H; x=_solto('x',k,i)*W; reta(img,x,y,x+18+30*_solto('c',k,i),y,c)
        else: a=(i+acaso('a',k,i))/n*2*np.pi; r=livre*(1+.5*acaso('r',k,i)); reta(img,x0+np.cos(a)*r*ax,y0+np.sin(a)*r*ay,x0+np.cos(a)*q*ax,y0+np.sin(a)*q*ay,c)
    return img
def _sinal(texto,cor_,borda='#F3ECD6'):
    m=fonte.escreve(texto,'g'); l=np.where(m.any(1))[0]; m=m[l[0]:l[-1]+1]; k=fonte.contorna(m); return m,k
SINAIS={'!':'.aaaa.\naaaaaa\naaaaaa\naaaaaa\naaaaaa\n.aaaa.\n.aaaa.\n.aaaa.\n..aa..\n......\n.aaaa.\n.aaaa.\n.aaaa.','?':'.aaaaaa.\naaaaaaaa\naaa..aaa\naa...aaa\n....aaaa\n...aaaa.\n...aaa..\n...aaa..\n........\n...aaa..\n...aaa..\n...aaa..'}
def e_exclama(img,t,d,pt,info,texto='!',cor='#C9303A',dy=-7):
    """Sinal que pula em cima da cabeça: '!', '?', '!?' ou qualquer texto curto."""
    if all(c in SINAIS for c in texto):
        M=[np.array([[c=='a' for c in l] for l in SINAIS[q].split('\n')]) for q in texto]; h=max(map(len,M)); m=np.concatenate([np.pad(q,((h-len(q),0),(0,1))) for q in M],1); k=fonte.contorna(m)
    else: m,k=_sinal(texto,cor)
    s=int(round(5*np.exp(-t*7)*abs(np.cos(t*20)))) if t>.1 else 8; x0=int(round(pt[0]-m.shape[1]/2)); y0=int(round(pt[1]+dy-m.shape[0]))-s; b=fonte.contorna(k); cola(img,PRETO,b,x0-2,y0-2); cola(img,CREME,k,x0-1,y0-1); return cola(img,C(cor),m,x0,y0)
ESTRELA='..a..\n..a..\naabaa\n..a..\n..a..'; ESTP='.a.\naba\n.a.'
def e_brilho(img,t,d,pt,info,n=4,raio=12,cor='#FDEFC6'):
    for i in range(n):
        k=int(t*3+i*.7); u=(t*3+i*.7)%1; x=pt[0]+(acaso('bx',i,k)*2-1)*raio; y=pt[1]+(acaso('by',i,k)*2-1)*raio
        for l in (ESTP if u<.25 or u>.7 else ESTRELA,): L=l.split('\n'); h=len(L)//2; [pontos(img,x+a-h,y+b-h,C(cor)) for b,q in enumerate(L) for a,c in enumerate(q) if c!='.']
    return img
CORACAO='.aa.aa.\nabaaaaa\naaaaaaa\n.aaaaa.\n..aaa..\n...a...'
def _sobem(img,t,pt,des,cores,n,raio,vel):
    for i in range(n):
        a=t-i*.28
        if a<0 or a>1.4: continue
        x=pt[0]+(acaso('h',i)*2-1)*raio+np.sin(a*5+i)*2; y=pt[1]-a*vel
        for b,l in enumerate(des.split('\n')): [pontos(img,x+c-3,y+b-3,C(cores[ch])) for c,ch in enumerate(l) if ch!='.']
    return img
def e_coracao(img,t,d,pt,info,n=5,raio=10,vel=22): return _sobem(img,t%2.6,pt,CORACAO,{'a':'#DA4A61','b':'#F6A9A2'},n,raio,vel)
def e_nota(img,t,d,pt,info,n=4,raio=12,vel=18): return _sobem(img,t%2.2,pt,'..aaa\n..a.a\n..a.a\naaa.a\naa.aa\n...aa',{'a':'#F3ECD6'},n,raio,vel)
def e_zzz(img,t,d,pt,info): 
    for i in range(3): u=(t*.6+i/3)%1; m=fonte.escreve('z' if u<.5 else 'Z'); cola(img,CREME,m,int(pt[0]+4+u*14),int(pt[1]-10-u*26))
    return img
def e_gota(img,t,d,pt,info,lado=1):
    u=(t*1.6)%1; x=pt[0]+lado*11; y=pt[1]+6+u*12
    for b,l in enumerate('.a.\n.a.\naba\naba\n.a.'.split('\n')): [pontos(img,x+c,y+b,C({'a':'#94B2BE','b':'#DCE8E0'}[ch])) for c,ch in enumerate(l) if ch!='.']
    return img
def e_confete(img,t,d,pt,info,n=None,cores=('#DA4A61','#F3ECD6','#E6A53A','#6189A6','#5E744A')):
    # cai de cima, na mesma faixa de alturas nos dois formatos: os papéis por área dependem só da largura
    for i in range(_na_mesma_densidade(90,W,180) if n is None else n):
        v=60+90*_solto('v',i); x=int(_solto('x',i)*W+np.sin(t*4+i)*4); y=int(-10-_solto('y',i)*90+v*t); w,h=((3,1),(2,2),(1,3),(2,2))[int(t*8+i)%4]; cola(img,C(cores[i%len(cores)]),np.ones((h,w),bool),x,y)
    return img
def e_onda(img,t,d,pt,info,cor='#5ED07E',n=3):
    """Arcos de sinal saindo do ponto."""
    q=np.hypot(XX-pt[0],YY-pt[1]); a=np.degrees(np.arctan2(pt[1]-YY,XX-pt[0]))
    for i in range(1+int(t*5)%(n+1)): img[(np.abs(q-4-i*4)<.75)&(np.abs(a-90)<48)]=C(cor)
    return img
def e_sinal(img,t,d,pt,info,v=0,dy=-6,cor='#5ED07E',sem='#5C5B60'):
    """Barrinhas de sinal: v = quantas acesas (0 a 4); 0 mostra um x vermelho."""
    v=int(round(v)); x0=int(round(pt[0]))-8; y0=int(round(pt[1]+dy)); m=np.ones((13,18),bool); m[[0,0,-1,-1],[0,-1,0,-1]]=False; cola(img,PRETO,m,x0-1,y0-12)
    for i in range(4): h=3+i*2; cola(img,C(cor if i<v else sem),np.ones((h,3),bool),x0+1+i*4,y0-1-h)
    if v==0:
        for k in range(5): pontos(img,[x0+1+k,x0+5-k],[y0-10+k,y0-10+k],C('#DE7A55'))
    return img

EFEITOS.update(linhas=e_linhas,exclama=e_exclama,brilho=e_brilho,coracao=e_coracao,nota=e_nota,zzz=e_zzz,gota=e_gota,confete=e_confete,onda=e_onda,sinal=e_sinal)
