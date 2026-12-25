"""Desenhos do vídeo do IRISAC em pixels: flores, buquês, cartões, mãos em close, balões e o painel redondo.
Tudo na grade 180x320. Cada função devolve (img, m) ou desenha numa Folha."""
import numpy as np, fonte
from functools import lru_cache
from acervo.objetos.conversas import CLIENTES as FLORES, LINHAS, disco, icone, painel_mini
from acervo.objetos.flores import Folha, R_, ac, anel, buque, celular, chave, convite, coracao, dedos_atras, flor, folha_, hx, largo, mao_lado, polegar, ramalhete, verso
TINTA=hx('#26232B')[0]

# buquês e cartões grandes ----------------------------------------------------------------------------------------------
@lru_cache(None)
def etiqueta(tipo,w=52):
    """Etiqueta pendurada no laço: coração + AMOR ou chave inglesa + ENCANADOR. Âncora = furo."""
    t,r=('MEU AMOR','rosa') if tipo=='amor' else ('ENCANADOR','azul'); lw=fonte.largura(t); W=max(w,lw+12); F=Folha(W+4,46); F.poli([(9,3),(W-9,3),(W-1,12),(W-1,42),(1,42),(1,12)],'papel',.80,borda=1); F.ret(W/2-1.5,6,W/2+1.5,9,('miolo',1))
    if tipo=='amor': coracao(F,W/2,19,9)
    else:
        G=Folha(30,30); chave(G,15,15,25,48); F.cola(*G.par(),W/2-15,4)
    F.letra(t,W/2,31,(r,2)); return F.i,F.m,(W/2,7)
@lru_cache(None)
def cartao(tipo,w=94,h=62,dobrado=False):
    """Cartão legível. tipo 'casa' ou 'pia'. w>=136 usa a letra grande em tudo."""
    F=Folha(w+3,h+3); F.ret(2,2,w+3,h+3,('miolo',0)); F.ret(0,0,w,h,('papel',4)); r='rosa' if tipo=='casa' else 'azul'
    m=(F.X<w)&(F.Y<h); f=(np.minimum(np.minimum(F.X,w-F.X),np.minimum(F.Y,h-F.Y))); F.i[m&(f>2.9)&(f<4.1)]=R_[r][3 if tipo=='casa' else 4]; F.i[m&((F.X>w-1)|(F.Y>h-1))]=R_['papel'][2]
    G=w>=130
    if tipo=='casa':
        if G: F.letra('CASA',w*.40,h*.20,TINTA,'g',True); F.letra('COMIGO?',w/2,h*.56,('rosa',3),'g',True); anel(F,w*.79,h*.33,10.5)
        else: F.letra('CASA',w*.38,13,TINTA,'g',True); F.letra('COMIGO?',w/2,36,('rosa',3),'g'); anel(F,w*.80,22,6.5)
    else:
        if G: F.letra('VALEU POR',w/2,h*.12,TINTA,'g'); F.letra('DESENTUPIR',w/2,h*.38,('azul',3),'g'); F.letra('A PIA!',w*.38,h*.66,TINTA,'g',True); K=Folha(34,34); chave(K,17,17,30,48); F.cola(*K.par(),w*.78-17,h*.74-17)
        else: F.letra('VALEU',w*.41,10,TINTA,'g',True); F.letra('POR DESENTUPIR',w/2,32,('azul',3),'p'); F.letra('A PIA!',w/2,45,('azul',3),'p',True); K=Folha(18,18); chave(K,9,9,13,48); F.cola(*K.par(),w*.89-9,7)
    return F.i,F.m

# balões e painel ----------------------------------------------------------------------------------------------------------
@lru_cache(None)
def balao(j,R=17,cor=False):
    """Balão de conversa redondo com a flor e o cartão do cliente j dentro. cor=True: contorno rosa cheio (o pedido dele)."""
    n=int(R*2+10); F=Folha(n,n); c=n/2; tipo,r,ic=FLORES[j%5]; b=lambda q:(np.hypot(F.X-c,F.Y-c)<q)
    rab=lambda q:np.maximum(np.abs((F.X-(c-R*.62))-(F.Y-(c+R*.80))*-.5)-(q+1.5),(F.Y-(c+R*1.12+q)))<0; tail=(F.Y>c+R*.5)&rab(1.6)&(F.X<c)
    F.cor(b(R+1.6)|tail,('rosa',3 if cor else 4)); F.cor(b(R),('papel',5 if cor else 4)); F.tom(b(R)&~(np.hypot(F.X-c+1.5,F.Y-c+1.5)<R),'papel',.58)
    q=R/17; flor(F,c-R*.34,c-R*.10,R*.40,tipo,r,0,False); F.ret(c+R*.10,c-R*.32,c+R*.80,c+R*.36,('papel',3)); F.ret(c+R*.10+1,c-R*.32+1,c+R*.80-1,c+R*.36-1,('papel',5)); 
    if R>=14: icone(F,c+R*.45,c+R*.02,ic)
    else: F.elipse(c+R*.45,c+R*.02,1.8,1.8,0,'rosa' if ic=='casa' else 'azul' if ic=='pia' else 'laranja',.6)
    return F.i,F.m
def painel(cheias=4,acesa=False,t=0.,R=74):
    """O painel com uma fila por cliente: flor, cartão e a conversa dele em barrinhas. acesa = realça a linha das rosas."""
    F=Folha(R*2+8,R*2+8); F.cola(*disco(R),0,0); c=F.w/2; e=R/74
    for j,dy in LINHAS[:cheias]:
        y=c+dy*e; hw=min(56,np.sqrt(max((R-12)**2-(abs(dy)*e+11*e)**2,1))); x0=c-hw; x1=c+hw; on=acesa is not False and j==int(acesa); F.ret(x0,y-11.5*e,x1,y+11.5*e,('rosa',3) if on else ('noite',3),5); F.ret(x0+1,y-10.5*e,x1-1,y+10.5*e,('papel',4) if on else ('noite',2),4)
        tipo,r,ic=FLORES[j]; flor(F,x0+13*e,y,8.2*e,tipo,r,0,False); F.ret(x0+25*e,y-7*e,x0+42*e,y+7*e,('papel',3)); F.ret(x0+26*e,y-6*e,x0+41*e,y+6*e,('papel',5)); icone(F,x0+33.5*e,y,ic)
        for k in range(2): L=(x1-x0-54*e)*(.95,.6)[(k+j)%2]; F.ret(x0+48*e,y-5*e+k*6*e,x0+48*e+L,y-2*e+k*6*e,(('rosa',3),('rosa',5))[k] if on else (('noite',5),('noite',4))[k],1)
    return F.par()
