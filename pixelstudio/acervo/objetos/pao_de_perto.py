"""A padaria vista de perto: a pinça que põe um grão de gergelim, a boca do forno por dentro e a marca de mão na massa.
    from acervo.objetos import pao_de_perto
    v.plano(None, dur=1.5, sobre=Sobre(pao_de_perto.boca_forno,(formato.CX,formato.CY)))"""
import numpy as np, formato
from motor import acaso_v
from moveis import fx,vazar
from formato import W,H
from acervo.objetos.maos import Folha,CLARA
FICHAS=[
 {'id':'desenho_gergelim','nome':'grão de gergelim','resumo':'pão cru enorme e uma pinça que solta um único grão','canal':'livre','codigo':'gergelim','exemplo':{'chama':[0.9]}},
 {'id':'desenho_boca_forno','nome':'boca do forno','resumo':'de dentro do forno a lenha: arco de tijolos e brasa; no fim a porta desce','canal':'livre','codigo':'boca_forno','exemplo':{'chama':[0.6]}},
 {'id':'marca_de_mao','nome':'marca de mão','resumo':'marca de mão em massa ou farinha, para pregar numa placa ou parede','canal':'livre','cores':'padaria.tinge','exemplo':{'args':[0,1.2,3]}},
]
def gergelim(t,larg=None):
    """Detalhe: pãozinho cru enorme e a pinça que solta UM grão. A mão entra pela direita, na manga preta. larg = largura do desenho (a da tela); 230 px de altura."""
    larg=larg or W; f=Folha(larg,230); f.y=f.y-80; f.x=f.x-(larg-180)/2      # 80 linhas de folga em cima, para a mão que desce não sair cortada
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
def boca_forno(t):
    """A câmera está dentro do forno: arco de tijolos em volta, brasa no chão; de 0,95 s em diante a porta de ferro desce. Tela inteira."""
    f=Folha(W,H); cx,cy,r,chao,sobe=formato.escolhe((90,150,74,232,0),(240,122,92,196,42)); dx,dy=f.x-cx,f.y-cy; R=np.hypot(dx,np.minimum(dy,0)); d=np.where(dy<0,R,np.abs(dx)); buraco=(d<r)&(f.y<chao)
    an=np.arctan2(-np.minimum(dy,0),dx); anel=np.floor((d-r)/15).astype(int); passo=np.where(dy<0,np.floor(an*(r+anel*15)/22+.5*(anel%2)),np.floor((f.y+7*(anel%2))/20)).astype(int); s=acaso_v(anel,passo,3); junta=(np.mod(d-r,15)<1.2)|np.where(dy<0,np.mod(an*(r+anel*15)/22+.5*(anel%2),1)<.07,np.mod(f.y+7*(anel%2),20)<1.2)
    luz=np.clip(1.05-(d-r)/70+.10*np.sin(t*9),0,1)*np.where(f.y>150,1.1,.85)
    for lim,cor in ((-9,'#2A0F14'),(.42,'#5E2424'),(.72,'#8C3C2C'),(.94,'#B25A3A')): f.poe(~buraco&(luz+s*.16-.08>lim),cor)
    f.poe(~buraco&junta,'#33121A'); f.poe(~buraco&(f.y>=chao),'#3A1D1B')
    for a,cor,k in ((250,'#8A2210',7),(262,'#D04A14',9),(276,'#F08A24',8),(294,'#FCC850',6)): f.poe(f.y>a-sobe+k*np.sin(f.x*.13+t*7+a)+4*np.sin(f.x*.31-t*11),cor)
    p=np.clip((t-.95)/.28,0,1)**2; f.poe((f.y<p*(H+10))&(f.y>=0)&(p>0),'#14121A'); f.poe((np.abs(f.y-p*(H+10)+4)<4)&(p>0),'#3C3B45')
    return f.fim()
def marca_de_mao(S,x,y,z,mat='massa',nivel=5,alt=.22,nome='marca_mao'):
    """A marca de uma mão aberta, recortada; (x, y) = base da palma, z = a face em que ela fica. estado={'marca_mao': dict(visivel=...)}."""
    k=alt/.22
    with S.nome(nome,pivo=(x,y+.10*k,z)):
        P=S.caixa(x,y,z,.20*k,.22*k,.006,mat,tex=lambda q:fx(q,q.face=='frente',mat,nivel),sombra=False)
        def fora(p):
            a=(p[:,0]-x)/k; b=(p[:,1]-y)/k; m=(a/.058)**2+((b-.065)/.062)**2<1
            for dx,top in ((-.048,.165),(-.016,.195),(.016,.200),(.048,.180)): m|=(np.abs(a-dx-(b-.1)*dx*1.2)<.0125)&(b>.06)&(b<top)
            m|=(np.abs(b-.075-(a-.05)*.7)<.014)&(a>.04)&(a<.095); return ~m
        vazar(P,fora)
