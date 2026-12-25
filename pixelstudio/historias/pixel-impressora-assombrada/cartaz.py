"""O cartaz do Paçoca: desenho vetorial em qualquer resolução (k = pixels por unidade), com o mesmo desenho do gato de rosto_gato.py.
O cartaz inteiro mede 126 x 176 unidades e se corta em 12 folhas de 42 x 44 (3 colunas x 4 linhas).
    cartaz(k) -> img            folha_do_cartaz(col, lin, k, olhar) -> img           obrigada(k) -> img"""
import numpy as np, fonte
from functools import lru_cache
from rosto_traco import Tela as Traco,hexs
from acervo.objetos.cartaz import AMAR, OLIVA, OLIVA2, PAPEL, PAPEL2, PEL, TIJOLO, TIJOLO2, VER, _letras, gato_vetor, patinha
FW,FH=42,44; CW,CH=FW*3,FH*4; OLHO_Y=FH+37.4; KG=.62     # a altura dos olhos deixa os dois dentro da folha (1, 1) e o focinho fora dela
@lru_cache(maxsize=48)
def cartaz(k=1.,ox=0.,oy=0.):
    W,H=int(round(CW*k)),int(round(CH*k)); T=Traco(W,H,W/2,H/2); T.img[:]=PAPEL; yy,xx=T.yy/k,T.xx/k; a=np.arctan2(yy-OLHO_Y-8,xx-CW/2)
    d=np.hypot(xx-CW/2,yy-OLHO_Y-8); T.img[(np.mod(a/np.pi*12,2)<1)]=PAPEL2; T.img[d<57]=OLIVA; T.img[(d<57)&(d>53)]=OLIVA2; T.m[:]=True
    for x,y,r in((12,FH+12,4.2),(CW-13,FH+20,4.2),(11,FH*2+30,4.2),(CW-11,FH*3-4,3.6)): patinha(T.img,x*k,y*k,r*k,hexs('#C9A66A')[0])
    gato_vetor(T,KG*k,(CW/2+ox)*k,(OLHO_Y+oy)*k)
    I=T.img; b0,b1=int(round(33*k)),int(round((CH-38)*k)); I[:b0]=TIJOLO; I[b0:b0+max(1,int(round(1.6*k)))]=TIJOLO2; I[b1:]=TIJOLO; I[b1-max(1,int(round(1.6*k))):b1]=TIJOLO2
    _letras(I,'PROCURA-SE',CW/2*k,17.5*k,17*k,PAPEL,TIJOLO2,larg=108*k); _letras(I,'PAÇOCA',CW/2*k,(CH-18.5)*k,21*k,AMAR,TIJOLO2,larg=100*k)
    g=max(1,int(round(1.4*k))); I[:g]=I[-g:]=PAPEL; I[:,:g]=I[:,-g:]=PAPEL; I.setflags(write=False); return I
@lru_cache(maxsize=400)
def folha_do_cartaz(c,l,k=1.,olhar=0.,borda=True):
    """Uma das 12 folhas. olhar de -1 a 1 vira as pupilas (só a folha dos olhos)."""
    w,h=int(round(FW*k)),int(round(FH*k))
    if olhar and (c,l)==(1,1): T=Traco(int(round(CW*k)),int(round(CH*k)),0,0); T.img[:]=cartaz(k); gato_vetor(T,KG*k,CW/2*k,OLHO_Y*k,olhar=(olhar,0.),corpo=False); I=T.img
    else: I=cartaz(k)
    x,y=int(round(c*FW*k)),int(round(l*FH*k)); I=I[y:y+h,x:x+w].copy(); return I
@lru_cache(maxsize=24)
def obrigada(k=1.):
    w,h=int(round(FW*k)),int(round(FH*k)); I=np.zeros((h,w,3),np.float32)+PAPEL; _letras(I,'OBRIGADA!',w/2,h*.76,h*.13,TIJOLO,None,larg=w*.86); patinha(I,w*.5,h*.36,w*.145,PEL[1]); return I
