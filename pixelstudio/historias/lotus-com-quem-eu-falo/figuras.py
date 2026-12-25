"""Desenhos em pixels só deste vídeo: folha que voa, mão com pão, grão de gergelim, mão na assadeira, boca do forno por dentro."""
import numpy as np
from motor import hexs,desenho,acaso_v
from functools import lru_cache
from acervo.objetos.maos import CLARA, Folha, MANGA, mao_pao
W,H=180,320
def folha_rua(t):
    """A folha escapa das pastas, gira no ar, chega à lente e vira o corte (t = segundos do plano). Traço sempre de 1 pixel."""
    f=Folha(W,H); T=(.12,.45,.85,1.15,1.38,1.60); g=lambda *v:float(np.interp(t,T,v)); x,y,w=g(84,112,128,104,92,90),g(236,150,92,96,140,160),g(12,19,27,46,96,300); h=w*1.36; a=np.cos((t-.12)*7.2*min(1,1.6-t*.45)) if t<1.3 else -1.; a=np.sign(a)*max(abs(a),.16); b=g(.1,-.5,.35,-.35,.18,0)+.12*np.sin(t*8)
    e1=np.array([np.cos(b)*a,np.sin(b)*.8*a])*w/2; e2=np.array([-np.sin(b)*.7,np.cos(b)])*h/2; p=lambda u,q:tuple(np.array([x,y])+e1*u+e2*q)
    f.poli([p(-1,-1),p(1,-1),p(1,1),p(-1,1)],'#EFE7CB' if a<0 else '#C2B89E')
    if abs(a)>.3:
        k_=np.sign(a)
        for k,l in enumerate((.70,.45,.62,.35,.66,.52)): v=-.72+k*.27; d=max(.6/(h/2),.035); f.poli([p(k_*u,q) for u,q in ((-.72,v-d),(-.72+1.44*l/.70,v-d),(-.72+1.44*l/.70,v+d),(-.72,v+d))],'#9A9189' if a<0 else '#8E8478')
    return f.contorno('#45404A').fim()
def gergelim(t):
    """Detalhe: pãozinho cru enorme e a pinça que solta UM grão. A mão entra pela direita, na manga preta da Shiva."""
    f=Folha(180,230); f.y=f.y-80      # 80 linhas de folga em cima, para a mão que desce não sair cortada
    for x0,x1,x2,x3,c in ((54,61,60,67,'#C9C2AD'),(119,126,113,120,'#8F8A80')): f.poli([(x0,-2 if x0<90 else 2),(x1,2 if x0<90 else -2),(x3,54),(x2,54)],c)      # alças e peito do avental
    f.poli([(56,52),(124,52),(132,110),(48,110)],'#B8B19E'); f.poli([(96,52),(124,52),(132,110),(100,110)],'#8F8A80'); f.poli([(56,52),(124,52),(124,55),(56,55)],'#DAD3BE'); f.contorno('#15121C')
    f.poe(f.y>98,'#A1632D'); f.poe((f.y>98)&(f.y<101),'#E6B469'); f.poe((f.y>101)&(np.mod(f.x+f.y*.3,46)<1),'#77431F'); f.poe((f.y>104)&(((f.x-86)/80)**2+((f.y-116)/11)**2+.10*np.sin(f.x*.5)<1),'#F5EACC')
    e=(((f.x-86)/60)**2+((f.y-84)/np.where(f.y<84,30,26))**2<1); f.poe(e,'#CDB797'); f.elipse(80,78,54,24,'#E6D6B4',e); f.elipse(72,70,40,14,'#F5EACC',e); f.elipse(62,65,20,6,'#FFFAE8',e); f.poe(e&(f.y>103),'#A38A74')
    for k in (-26,26): q=np.abs((f.x-86-k)-(f.y-74)*-.5)<2.2; f.poe(e&q&(np.abs(f.y-74)<11),'#A38A74'); f.poe(e&(np.abs((f.x-88.4-k)-(f.y-74)*-.5)<1)&(np.abs(f.y-74)<11),'#FFFAE8')
    for i in range(26): x,y=acaso_v(i,1)*110+31,acaso_v(i,2)*30+66; f.poe(e&(np.abs(f.x-x)<1)&(np.abs(f.y-y)<1),'#FFFAE8')
    d=min(1.,t/.5); s=max(0.,(t-.82)/.4); y=10+32*(1-(1-d)**2)-14*min(s,1)**2; ab=0 if t<.62 else 4; x=86+130*min(s,1)**2+100*(1-d)**2
    f.poli([(x+34,y-34),(x+64,y-44),(400,y-22),(400,y+16),(x+58,y-6)],'#1B1D27'); f.poli([(x+38,y-34),(x+64,y-43),(400,y-21),(400,y-14)],'#34363F')
    for k,c1,c2 in ((-1,'#C2BA9E','#EDE6CF'),(1,'#7F7C76','#C2BA9E')):
        f.poli([(x+k*ab-1.5,y+6),(x+k*ab+1.5,y+6),(x+34+k*5,y-34),(x+28+k*5,y-34)],c1); f.poli([(x+k*ab-1.5,y+6),(x+k*ab-.3,y+6),(x+30+k*5,y-34),(x+28+k*5,y-34)],c2)
    f.poli([(x+16,y-28),(x+26,y-40),(x+44,y-44),(x+58,y-36),(x+56,y-10),(x+40,y-12),(x+28,y-14)],CLARA[3]); f.poli([(x+12,y-18),(x+34,y-26),(x+38,y-18),(x+16,y-10)],CLARA[4]); f.poli([(x+16,y-10),(x+38,y-18),(x+40,y-10),(x+22,y-4)],CLARA[2]); f.poli([(x+16,y-10),(x+37,y-18),(x+37,y-16.5),(x+17,y-8.5)],CLARA[1])
    x=86 if t>.5 else x; gy=y+7 if t<.62 else min(56.,49+(t-.62)*60); g=((f.x-x)/3.2)**2+((f.y-gy)/4.6)**2; f.poe(g<1.7,'#6A4A2A'); f.poe(g<1,'#EFC272'); f.poe((g<1)&(f.x<x)&(f.y<gy),'#FCEAB6')
    if .74<t<1.15:
        r=8+(t-.74)*34
        for a in np.arange(8)*np.pi/4+.2: u=(f.x-x)*np.cos(a)+(f.y-gy)*np.sin(a); f.poe((np.abs((f.x-x)*np.sin(a)-(f.y-gy)*np.cos(a))<1)&(u>r)&(u<r+6),'#C9493A')
    return f.fim()
@lru_cache(None)
def mao_aponta(quem,espelho=False,farinha=False):
    """Mão grande apontando para a direita (espelho: esquerda). A ponta do dedo fica na coluna 128 (ou 2); a manga sai pelo outro lado."""
    m,p,ante=MANGA[quem]; f=Folha(130,52); x=54
    f.poli([(x-ante-4,15),(x+4,13),(x+4,37),(x-ante-4,40)],p[3]); f.poli([(x-ante-4,31),(x+4,30),(x+4,37),(x-ante-4,40)],p[2]); f.poli([(x-ante-4,15),(x+4,13),(x+4,16),(x-ante-4,18)],p[4])   # antebraço
    f.poli([(x,12),(x+14,8),(x+30,9),(x+34,20),(x+31,40),(x+12,43),(x,37)],p[3]); f.poli([(x+2,12),(x+14,8),(x+30,9),(x+30,12),(x+4,15)],p[4])                                        # palma
    f.poli([(x+26,9),(x+66,11),(x+72,13),(x+74,16),(x+72,19),(x+66,20.5),(x+28,21)],p[3]); f.poli([(x+26,9),(x+66,11),(x+72,13),(x+71,14),(x+28,12.5)],p[4]); f.poli([(x+28,18.5),(x+68,18),(x+72,18.5),(x+66,20.5),(x+28,21)],p[2])   # indicador
    f.poe((f.x>x+67)&(f.x<x+72)&(f.y>12.5)&(f.y<15.5),'#F3DCC4'); f.poe(f.m&(np.abs(f.x-x-49)<.6)&(f.y>12)&(f.y<17),p[2])                                                         # unha e junta
    for i,(a,b) in enumerate(((21,29),(28,36),(35,42))): r=36-i*3; f.poli([(x+17,a),(x+r-3,a),(x+r,a+2.5),(x+r,b-2),(x+r-3,b),(x+17,b)],p[3]); f.poe(f.m&(f.x>x+17)&(f.x<x+r-1)&(np.abs(f.y-b+.5)<.8),p[1]); f.poe((f.x>x+20)&(f.x<x+r-3)&(np.abs(f.y-a-1.5)<.8),p[4])   # dedos dobrados
    f.poli([(x+6,17),(x+18,17),(x+32,21),(x+35,24),(x+32,27),(x+20,26),(x+8,30)],p[3]); f.poli([(x+8,17),(x+18,17),(x+32,21),(x+33,22.5),(x+18,19.5)],p[4]); f.poli([(x+10,29),(x+20,26),(x+32,27),(x+31,28.2),(x+20,27.6),(x+12,31)],p[1])   # polegar
    c=x-ante; f.poli([(0,6),(c,10),(c+1,42),(0,48)],m[1]); f.poli([(0,6),(c,10),(c,17),(0,15)],m[2]); f.poli([(0,36),(c+1,33),(c+1,42),(0,48)],m[0]); f.poe(f.m&(f.x>c-4)&(f.x<c-2.8)&(f.y>9)&(f.y<43),m[0])
    if farinha:
        for i in range(46): a,b=acaso_v(i,7)*(118-c)+c-6,acaso_v(i,8)*34+8; f.poe(f.m&(np.abs(f.x-a)<1.1)&(np.abs(f.y-b)<1.1),'#FFFAE8' if i%3 else '#E6D6B4')
    f.contorno('#17111A'); i,k=f.fim(); return (i[:,::-1],k[:,::-1]) if espelho else (i,k)
def tres_dedos(quem,inis=(-9,.35,.7),farinha=False):
    """Três mãos em volta do rosto, no mesmo desenho nas três vezes da piada: esquerda, direita e a de cima. `inis`: quando cada uma entra."""
    from estudio import Sobre
    L=((0,52,214),(1,130,232),(1,122,46)); r=[]
    for q,t0,(e,x,y) in zip(quem,inis,L):
        lado=1 if e else -1; fora=x+lado*150; p=[(t0,(fora,y+6)),(t0+.17,(x-lado*7,y),'sai'),(t0+.29,(x,y),'suave')]; b=max(t0+.29,0)
        for k in range(1,8): p.append((b+k*.33,(x-lado*(4 if k%2 else 0),y),'suave'))                                                    # o dedo insiste
        r.append(Sobre(mao_aponta(q,bool(e),farinha),p,visivel=[(-99,t0<0),(t0,True)] if t0>=0 else True))
    return r
def boca_forno(t):
    """A câmera está dentro do forno: arco de tijolos em volta, brasa no chão; no fim a porta de ferro desce."""
    f=Folha(W,H); cx,cy,r=90,150,74; dx,dy=f.x-cx,f.y-cy; R=np.hypot(dx,np.minimum(dy,0)); d=np.where(dy<0,R,np.abs(dx)); buraco=(d<r)&(f.y<232)
    an=np.arctan2(-np.minimum(dy,0),dx); anel=np.floor((d-r)/15).astype(int); passo=np.where(dy<0,np.floor(an*(r+anel*15)/22+.5*(anel%2)),np.floor((f.y+7*(anel%2))/20)).astype(int); s=acaso_v(anel,passo,3); junta=(np.mod(d-r,15)<1.2)|np.where(dy<0,np.mod(an*(r+anel*15)/22+.5*(anel%2),1)<.07,np.mod(f.y+7*(anel%2),20)<1.2)
    luz=np.clip(1.05-(d-r)/70+.10*np.sin(t*9),0,1)*np.where(f.y>150,1.1,.85)
    for lim,cor in ((-9,'#2A0F14'),(.42,'#5E2424'),(.72,'#8C3C2C'),(.94,'#B25A3A')): f.poe(~buraco&(luz+s*.16-.08>lim),cor)
    f.poe(~buraco&junta,'#33121A'); f.poe(~buraco&(f.y>=232),'#3A1D1B')
    for a,cor,k in ((250,'#8A2210',7),(262,'#D04A14',9),(276,'#F08A24',8),(294,'#FCC850',6)): f.poe(f.y>a+k*np.sin(f.x*.13+t*7+a)+4*np.sin(f.x*.31-t*11),cor)
    p=np.clip((t-.95)/.28,0,1)**2; f.poe((f.y<p*330)&(f.y>=0)&(p>0),'#14121A'); f.poe((np.abs(f.y-p*330+4)<4)&(p>0),'#3C3B45')
    return f.fim()
