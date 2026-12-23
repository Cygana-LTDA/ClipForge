"""Cartaz de «procura-se» com um gato, em qualquer resolução (k = pixels por unidade), e uma folha de escritório.
O cartaz mede 126 x 176 unidades e se corta em 12 folhas de 42 x 44 (3 colunas x 4 linhas).
    cartaz(k, titulo, nome) -> img      folha_do_cartaz(col, lin, k, olhar) -> img      documento(k, titulo) -> img"""
import numpy as np,fonte
from functools import lru_cache
from rosto_traco import Tela as Traco,hexs
FICHAS=[
 {'id': 'desenho_cartaz', 'resumo': 'cartaz de «procura-se» com um gato; título e nome à escolha', 'canal': 'livre', 'exemplo': {'chama': []}, 'codigo': 'cartaz'},
 {'id': 'desenho_folha_do_cartaz', 'resumo': 'uma das 12 folhas em que o cartaz se corta', 'canal': 'livre', 'exemplo': {'chama': [1, 1]}, 'codigo': 'folha_do_cartaz'},
 {'id': 'desenho_documento', 'resumo': 'folha de escritório com título e linhas', 'canal': 'livre', 'exemplo': {'chama': []}, 'codigo': 'documento'},
]

FW,FH=42,44; CW,CH=FW*3,FH*4; OLHO_Y=FH+37.4; KG=.62     # a altura dos olhos deixa os dois dentro da folha (1, 1) e o focinho fora dela
PEL=hexs('#3E1F1E','#74402A','#A8642F','#CF8A40','#E6AE62'); CRE=hexs('#6E5250','#A98C74','#D6BE98','#EBDCB8','#F7EFD6'); PRE=hexs('#120C10')[0]; VER=hexs('#2F5A34','#5C9A48','#8FC65A','#C6E08A')
PAPEL,PAPEL2,OLIVA,OLIVA2,TIJOLO,TIJOLO2,AMAR=hexs('#F4E9CC','#E2D3AE','#9FAE72','#87985C','#B5302C','#8A1F24','#F6CF6A')
def gato_vetor(T,s,ox,oy,olhar=(0,0),susto=0.,corpo=True,boca=0):
    """Gato laranja de frente, s = pixels por unidade do desenho original, (ox, oy) = meio da cara na tela."""
    Z=lambda p:np.asarray(p,float)*s; T.ox,T.oy=ox,oy; M=lambda p,**k:T.mask(Z(p),**k)
    def luz(m,r,cx,cy,rx,ry,aj=0.,cortes=(.06,.30,.56,.94)):
        u=((T.xx-ox)/s-cx)/rx; v=((T.yy-oy)/s-cy)/ry; t=.50+.34*np.sqrt(np.clip(1-u*u*.7-v*v*.6,0,1))-.40*u-.16*v+aj; T.pinta(m,r[np.digitize(t,cortes)]); return m
    def risco(p,l,m,n=1): T.pinta(T.fita(Z(p),np.asarray(l,float)*s),PEL[n],m)
    if corpo:
        D=34; q=lambda p:[(a,b+D) for a,b in p]
        rb=T.fita(Z(q([(34,96),(58,84),(66,60),(60,40),(66,30)])),np.array([13,13,12,11,8])*s); luz(rb,PEL,56,60+D,26,40,-.08)
        for y in(46,60,74): risco(q([(50,y),(62,y-3),(74,y-1)]),4,rb)
        b=M(q([(-24,-14),(-38,14),(-49,48),(-52,86),(-46,136),(50,136),(56,86),(52,46),(40,12),(24,-14)])); luz(b,PEL,2,60+D,54,80)
        luz(M(q([(-14,-4),(-22,20),(-20,54),(-6,74),(8,72),(20,50),(20,18),(12,-4)])),CRE,0,36+D,26,46)
        for e in(-1,1):
            for y in(34,50,66): risco(q([(e*52,y),(e*42,y+3),(e*33,y+1)]),[6,4.5,1],b)
        for a in(-17,15): m=M(q([(a-10,70),(a-12,100),(a-11,136),(a+11,136),(a+12,100),(a+9,70)])); luz(m,PEL,a,100+D,18,60,.04); T.pinta(T.fita(Z(q([(a+11.4,78),(a+12.4,104),(a+11.6,134)])),max(1.05,1.1*s)),PEL[1],b)
    ore=susto
    for e in(-1,1):
        luz(M([(e*12,-24),(e*(28+ore*1.4),-52-ore*2.2),(e*(37+ore),-40-ore*2),(e*40,-10)]),PEL,e*26,-30,24,30); T.pinta(M([(e*19,-25),(e*(28+ore*1.4),-43-ore*2.2),(e*34,-18)]),hexs('#A85A54' if e<0 else '#7A3C40')[0])
    c=M([(-20,-31),(0,-33),(20,-31),(35,-19),(43,0),(43,16),(33,28),(16,35),(0,36.5),(-16,35),(-33,28),(-43,16),(-43,0),(-35,-19)]); luz(c,PEL,0,0,50,42)
    for p,l in(([(0,-34),(0,-26),(0,-17)],[5,4,1]),([(-9,-34),(-8,-26),(-6,-19)],[4,3.4,1]),([(9,-34),(8,-26),(6,-19)],[4,3.4,1]),([(-44,2),(-36,4),(-30,3)],[4,3,1]),([(-43,12),(-35,12),(-29,9)],[4,3,1]),([(44,2),(36,4),(30,3)],[4,3,1]),([(43,12),(35,12),(29,9)],[4,3,1])): risco(p,l,c)
    fo=M([(-4,2),(-9,10),(-20,14),(-22,24),(-13,33),(0,36.5),(13,33),(22,24),(20,14),(9,10),(4,2)]); luz(fo,CRE,-1,18,26,20,.02); T.pinta(M([(-26,14),(-20,11.6),(-20,17),(-27,18)]),PEL[3],c&~fo)
    for a in(-19,19):
        cx,cy=ox+a*s,oy+1*s; w,h=10.6*s,(10.2+susto)*s; xx=(T.xx-cx)/w; yy=(T.yy-cy)/h; m=xx**2+yy**2<1; g=max(1.6*s,1.)
        T.pinta(((T.xx-cx)/(w+g))**2+((T.yy-cy)/(h+g))**2<1,PRE); T.pinta(m,VER[1]); T.pinta(m&(xx**2+(yy-.35)**2<.62),VER[2]); T.pinta(m&(xx**2+(yy-.62)**2<.22),VER[3]); T.pinta(m&(yy<-.55),VER[0])
        gx,gy=olhar[0]*3.6*s,olhar[1]*3*s; pw,ph=6.0*s,7.4*s; T.pinta(m&(((T.xx-cx-gx)/pw)**2+((T.yy-cy-gy)/ph)**2<1),PRE)
        b1,b2=max(1.5,3*s),max(1.,2*s); x0,y0=np.floor(cx+gx-pw*.62),np.floor(cy+gy-ph*.62); br=hexs('#FBF7E6')[0]
        T.pinta(m&(T.xx>x0)&(T.xx<x0+b1)&(T.yy>y0)&(T.yy<y0+b1),br); x1,y1=np.floor(cx+gx+pw*.22),np.floor(cy+gy+ph*.3); T.pinta(m&(T.xx>x1)&(T.xx<x1+b2)&(T.yy>y1)&(T.yy<y1+b2),br)
    ln=lambda p,l,cor,n=False:T.pinta(T.fita(Z(p),max(1.05,l*s)),cor,novo=n)
    if boca: m=M([(-6,20),(0,18.4),(6,20),(5,28),(0,31),(-5,28)]); T.pinta(m,hexs('#3A1218')[0]); T.pinta(M([(-4,31),(-2.6,26),(2.6,26),(4,31)]),hexs('#C8606A')[0],m)
    ln([(0,16),(0,19.4)],1.,PEL[0]); ln([(-9,19.6),(-6,22.4),(-2.6,21.8),(0,19.4),(2.6,21.8),(6,22.4),(9,19.6)],1.,PEL[0])
    T.pinta(M([(-4.8,11.2),(0,10.4),(4.8,11.2),(2.4,15),(0,16.8),(-2.4,15)]),hexs('#B8545A')[0]); ln([(-3,12.2),(0,12)],.9,hexs('#E49A92')[0])
    for e in(-1,1):
        for y0,y1 in((17,12),(20,20),(23,28)): ln([(e*14,y0),(e*32,(y0+y1)/2-1),(e*52,y1)],.9,CRE[4] if e<0 else CRE[2])
def _letras(img,texto,cx,cy,alt,cor,sombra=None,larg=None,peso=.62):
    """Letra gorda para o cartaz: a grade de 5x7 com traço engrossado, em qualquer altura (alt em pixels)."""
    m=fonte.escreve(texto,'p'); l=np.where(m.any(1))[0]; m=m[l[0]:l[-1]+1]; c=np.where(m.any(0))[0]; m=m[:,c[0]:c[-1]+1]; h,w=m.shape; topo=h-7-(1 if h>9 else 0) if h>7 else 0; p=alt/7; pw=larg/w if larg else p
    H_,W_=int(round(h*p)),int(round(w*pw)); yy,xx=(np.arange(H_)+.5)/p,(np.arange(W_)+.5)/pw; a=m[np.clip(yy.astype(int),0,h-1)][:,np.clip(xx.astype(int),0,w-1)]
    x0,y0=int(round(cx-W_/2)),int(round(cy-alt/2-(h-7 if h==9 else 0 if h<=7 else h-8)*p))
    def poe(m_,dx,dy,co):
        H,W=img.shape[:2]; a0,b0,c0,d0=max(0,y0+dy),min(H,y0+dy+H_),max(0,x0+dx),min(W,x0+dx+W_)
        if a0<b0 and c0<d0: k=m_[a0-y0-dy:b0-y0-dy,c0-x0-dx:d0-x0-dx]; img[a0:b0,c0:d0][k]=co
    g=max(1,int(round(p*.32)))
    gorda=a.copy()
    for d in range(1,g+1): gorda[:,d:]|=a[:,:-d]
    if sombra is not None: q=max(1,int(round(p*.45))); poe(gorda,q,q,sombra)
    poe(gorda,0,0,cor)
def patinha(img,cx,cy,r,cor):
    """Marca de pata, r = raio da almofada em pixels."""
    H,W=img.shape[:2]; yy,xx=np.mgrid[0:H,0:W]+.5; m=((xx-cx)/r)**2+((yy-cy-r*.25)/(r*.82))**2<1; m|=(((np.abs(xx-cx)-r*.5)/(r*.55))**2+((yy-cy-r*.7)/(r*.45))**2<1)
    for a,b,q in((-1.15,-.55,.42),(-.42,-1.15,.46),(.42,-1.15,.46),(1.15,-.55,.42)): m|=((xx-cx-a*r)/(q*r))**2+((yy-cy-b*r)/(q*1.25*r))**2<1
    img[m]=cor
@lru_cache(maxsize=48)
def cartaz(k=1.,titulo='PROCURA-SE',nome='GATINHO'):
    """O cartaz inteiro, com k pixels por unidade. titulo em cima, nome embaixo."""
    W,H=int(round(CW*k)),int(round(CH*k)); T=Traco(W,H,W/2,H/2); T.img[:]=PAPEL; yy,xx=T.yy/k,T.xx/k; a=np.arctan2(yy-OLHO_Y-8,xx-CW/2)
    d=np.hypot(xx-CW/2,yy-OLHO_Y-8); T.img[(np.mod(a/np.pi*12,2)<1)]=PAPEL2; T.img[d<57]=OLIVA; T.img[(d<57)&(d>53)]=OLIVA2; T.m[:]=True
    for x,y,r in((12,FH+12,4.2),(CW-13,FH+20,4.2),(11,FH*2+30,4.2),(CW-11,FH*3-4,3.6)): patinha(T.img,x*k,y*k,r*k,hexs('#C9A66A')[0])
    gato_vetor(T,KG*k,CW/2*k,OLHO_Y*k)
    I=T.img; b0,b1=int(round(33*k)),int(round((CH-38)*k)); I[:b0]=TIJOLO; I[b0:b0+max(1,int(round(1.6*k)))]=TIJOLO2; I[b1:]=TIJOLO; I[b1-max(1,int(round(1.6*k))):b1]=TIJOLO2
    _letras(I,titulo,CW/2*k,17.5*k,17*k,PAPEL,TIJOLO2,larg=108*k); _letras(I,nome,CW/2*k,(CH-18.5)*k,21*k,AMAR,TIJOLO2,larg=100*k)
    g=max(1,int(round(1.4*k))); I[:g]=I[-g:]=PAPEL; I[:,:g]=I[:,-g:]=PAPEL; I.setflags(write=False); return I
@lru_cache(maxsize=400)
def folha_do_cartaz(c,l,k=1.,olhar=0.,titulo='PROCURA-SE',nome='GATINHO'):
    """Uma das 12 folhas. olhar de -1 a 1 vira as pupilas (só a folha dos olhos)."""
    w,h=int(round(FW*k)),int(round(FH*k))
    if olhar and (c,l)==(1,1): T=Traco(int(round(CW*k)),int(round(CH*k)),0,0); T.img[:]=cartaz(k,titulo,nome); gato_vetor(T,KG*k,CW/2*k,OLHO_Y*k,olhar=(olhar,0.),corpo=False); I=T.img
    else: I=cartaz(k,titulo,nome)
    x,y=int(round(c*FW*k)),int(round(l*FH*k)); I=I[y:y+h,x:x+w].copy(); return I
@lru_cache(maxsize=24)
def documento(k=1.,titulo='AVISO',semente=0):
    """Folha de escritório (42 x 44 unidades): título e linhas de texto que não se leem."""
    w,h=int(round(FW*k)),int(round(FH*k)); I=np.zeros((h,w,3),np.float32)+PAPEL; _letras(I,titulo,w/2,h*.16,h*.13,TIJOLO,None)
    for i in range(6): y=int(h*(.34+i*.095)); I[y:y+max(1,int(k*.9)),int(w*.12):int(w*(.12+.74*(.55+.45*((i*7+semente*3)%5)/4)))]=hexs('#8C8578')[0]
    return I
