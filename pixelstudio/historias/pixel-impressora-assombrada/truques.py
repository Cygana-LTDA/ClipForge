"""Efeitos e desenhos só deste vídeo: luz recortada nos personagens, clarão da lanterna, vidro molhado."""
import hashlib
import numpy as np, efeitos
from efeitos import EFEITOS,XX,YY,C,W,H
from motor import acaso
from acervo.efeitos.extras import contra, luz_em, mao_de, ofusca, raio_ceu
VER=hashlib.sha1(open(__file__,'rb').read()).hexdigest()[:10]          # entra na chave do cache: os efeitos são achados por nome
def facho(img,t,d,pt,info,quem=None,para=(60,250),abre=17,forca=.26,mao='dir',cor='#FDEFC6',v=1.,**_):
    p=mao_de(quem,info,mao)
    if p is None or v<.05: return img
    a=np.arctan2(para[1]-p[1],para[0]-p[0]); an=np.degrees(np.abs(np.angle(np.exp(1j*(np.arctan2(YY-p[1],XX-p[0])-a))))); r=np.hypot(XX-p[0],YY-p[1]); L=np.hypot(para[0]-p[0],para[1]-p[1])
    for g in(abre,abre*.55): m=(an<g)&(r<L)&(r>4); img[m]=img[m]+(C(cor)-img[m])*forca*.5*v*np.where(r[m]<L*.6,1.,.6)[:,None]
    return img
def vidro_molhado(img,t,d,pt,info,v=1.,n=70,corre=9,**_):
    """Gotas no vidro da frente: paradas (entortam o que está atrás) e escorrendo. v de 1 a 0 faz sumir quando a câmera atravessa."""
    o=img.copy(); esp=1+(1-v)*1.6
    for i in range(int(n)):
        x=90+(acaso('gx',i)*200-100)*esp; y=160+(acaso('gy',i)*340-170)*esp; r=(1.2+2.6*acaso('gr',i)**2)*esp
        if i<corre: y=(acaso('gy',i)*320+t*(50+70*acaso('gv',i)))%340-10; r=2.6*esp
        if acaso('gs',i)>v+.15: continue
        a,b,c,e=max(0,int(y-r-1)),min(H,int(y+r+2)),max(0,int(x-r-1)),min(W,int(x+r+2))
        if i<corre and v>.4: k=int(16*esp); ya=np.arange(max(0,int(y)-k),max(0,min(H,int(y)))); xa=int(x)+((ya//7)%2); q=(xa>=0)&(xa<W); o[ya[q],xa[q]]=o[ya[q],xa[q]]*.72+C('#D3DAD8')*.28
        if a>=b or c>=e: continue
        yy,xx=YY[a:b,c:e],XX[a:b,c:e]; m=((xx+.5-x)/r)**2+((yy+.5-y)/(r*1.15))**2<1; src=img[np.clip((2*y-yy).astype(int)+int(5*esp),0,H-1),np.clip((2*x-xx).astype(int),0,W-1)]; s=o[a:b,c:e]; s[m]=(src*.82+C('#D3DAD8')*.12)[m]
        lu=m&((xx+.5-x)+(yy+.5-y)<-r*.7); s[lu]=C('#F3ECD6'); so=m&((xx+.5-x)+(yy+.5-y)>r*.95); s[so]=s[so]*.7
    return o
def sombra_de_cima(img,t,d,pt,info,v=.5,r=120,em=(90,150),cor='#0F0B16',**_):
    """Vinheta em degraus: o chão some no escuro em volta da lanterna."""
    q=np.hypot((XX-em[0]),(YY-em[1])*.72); c=C(cor)
    for a,f in((1.,.30),(1.22,.35),(1.5,.4)): m=q>r*a; img[m]=img[m]+(c-img[m])*f*v*2
    return img
for f in(luz_em,contra,ofusca,facho,raio_ceu,vidro_molhado,sombra_de_cima): EFEITOS[f.__name__]=f
