"""Paçoca, o gato caramelo: close de frente e deitado (dormindo). Mesma tela e mesma luz dos bustos."""
import numpy as np
from rosto_traco import Tela,hexs
P=hexs('#3E1F1E','#74402A','#A8642F','#CF8A40','#E6AE62'); C=hexs('#6E5250','#A98C74','#D6BE98','#EBDCB8','#F7EFD6'); PR=hexs('#120C10')[0]; VD=hexs('#2F5A34','#5C9A48','#8FC65A','#C6E08A')
EXPR={'neutro':(1.,.0,0),'feliz':(0.,0,0),'surpreso':(1.22,1.,-2),'desconfiado':(.5,-.5,2),'bravo':(.55,-.7,5),'cansado':(.4,0,2),'preocupado':(1.05,.6,3),'confiante':(.62,-.3,0)}
def gato(W,H,anc,expr,boca,olhar,piscar,cab,resp,espelho,extras):
    T=Tela(W,H,anc[0],anc[1],espelho); e=T.e; x=dict(extras); ab,pu,ore=EXPR.get(expr,EXPR['neutro']); oy=-34+cab[1]; ox=cab[0]
    def luz(m,r,cx,cy,rx,ry,aj=0.,cortes=(.06,.30,.56,.94)):
        c=T.tr([(cx,cy)])[0]; u=(T.xx-c[0])/rx; v=(T.yy-c[1])/ry; t=.50+.34*np.sqrt(np.clip(1-u*u*.7-v*v*.6,0,1))-.40*u-.16*v+aj; T.pinta(m,r[np.digitize(t,cortes)]); return m
    def risco(pts,l,m,n=1): T.traco(pts,P[n],l,m)
    # corpo gordinho e rabo
    T.f=lambda p:p-[0,resp]
    rb=T.fita([(34,96),(58,84),(66,60),(60,40),(66,30)],[13,13,12,11,8]); luz(rb,P,56,60,26,40,-.08)
    for y in(46,60,74): risco([(50,y),(62,y-3),(74,y-1)],4,rb)
    b=T.mask([(-24,-14),(-38,14),(-49,48),(-52,86),(-46,136),(50,136),(56,86),(52,46),(40,12),(24,-14)]); luz(b,P,2,60,54,80)
    pt=T.mask([(-14,-4),(-22,20),(-20,54),(-6,74),(8,72),(20,50),(20,18),(12,-4)]); luz(pt,C,0,36,26,46)
    for s in(-1,1):
        for y in(34,50,66): risco([(s*52,y),(s*42,y+3),(s*33,y+1)],[6,4.5,1],b)
    for a in(-17,15): m=T.mask([(a-10,70),(a-12,100),(a-11,136),(a+11,136),(a+12,100),(a+9,70)]); luz(m,P,a,100,18,60,.04); T.traco([(a+11.4,78),(a+12.4,104),(a+11.6,134)],P[1])
    T.f=lambda p:p+[ox,oy-resp]
    # orelhas
    for s in(-1,1):
        o=T.mask([(s*12,-24),(s*(28+ore*1.4),-52+ore*2.2),(s*(37+ore),-40+ore*2),(s*40,-10)]); luz(o,P,s*26,-30,24,30); i=T.mask([(s*19,-25),(s*(28+ore*1.4),-43+ore*2.2),(s*34,-18)]); T.pinta(i,hexs('#A85A54' if s*e<0 else '#7A3C40')[0],o)
    c=T.mask([(-20,-31),(0,-33),(20,-31),(35,-19),(43,0),(43,16),(33,28),(16,35),(0,36.5),(-16,35),(-33,28),(-43,16),(-43,0),(-35,-19)]); luz(c,P,0,0,50,42)
    for p,l in(([(0,-34),(0,-26),(0,-17)],[5,4,1]),([(-9,-34),(-8,-26),(-6,-19)],[4,3.4,1]),([(9,-34),(8,-26),(6,-19)],[4,3.4,1]),([(-44,2),(-36,4),(-30,3)],[4,3,1]),([(-43,12),(-35,12),(-29,9)],[4,3,1]),([(44,2),(36,4),(30,3)],[4,3,1]),([(43,12),(35,12),(29,9)],[4,3,1])): risco(p,l,c)
    fo=T.mask([(-4,2),(-9,10),(-20,14),(-22,24),(-13,33),(0,36.5),(13,33),(22,24),(20,14),(9,10),(4,2)]); luz(fo,C,-1,18,26,20,.02)
    T.pinta(T.mask([(-26,14),(-20,11.6),(-20,17),(-27,18)]),P[3],c&~fo)
    # olhos enormes
    if piscar: ab=ab*(.45 if piscar==1 else 0)
    for a in(-19,19):
        k=T.tr([(a,1)])[0]; cx,cy=k
        if ab<=0:
            s=-1 if expr=='feliz' else 1; T.traco([(a-9,1-s*1),(a-5,1+s*3.4),(a,1+s*4.6),(a+5,1+s*3.4),(a+9,1-s*1)],PR,2.); continue
        w,h=10.6,10.2*min(ab,1.15); xx=(T.xx-cx)/w; yy=(T.yy-cy)/h; m=xx**2+yy**2<1
        if ab<.8: m&=T.yy>cy-3.4-2*(ab>.55)+(0 if expr!='bravo' else (np.abs(T.xx-(cx+(8 if a*e<0 else -8)))<9)*1.5)
        borda=((T.xx-cx)/(w+1.6))**2+((T.yy-cy)/(h+1.6))**2<1; borda&=~m if ab>=.8 else (~m)&(T.yy>cy-6-2*(ab>.55)); T.pinta(borda,PR); T.pinta(m,VD[1]); T.pinta(m&(xx**2+(yy-.35)**2<.62),VD[2]); T.pinta(m&(xx**2+(yy-.62)**2<.22),VD[3]); T.pinta(m&(yy<-.55),VD[0])
        gx,gy=np.clip(olhar[0],-1,1)*3.6*e,np.clip(olhar[1],-1,1)*3; pw,ph=(6.6,7.6) if pu>=.5 else (4.6,6.8) if pu>-.1 else (2.4,6.6); T.pinta(m&(((T.xx-cx-gx)/pw)**2+((T.yy-cy-gy)/ph)**2<1),PR)
        i,j=int(cx+gx-pw*.55),int(cy+gy-min(ph*.6,h*.5)); br=hexs('#FBF7E6')[0]; q=np.zeros_like(m); q[j:j+3,i:i+3]=1; q[j+7:j+9,i+6:i+8]=1; T.pinta(q&m,br)
    # focinho
    if boca in(1,2,3):
        h={1:5,2:12,3:9}[boca]; m=T.mask([(-6 if boca!=3 else -4,20),(0,18.4),(6 if boca!=3 else 4,20),(5,20+h*.7),(0,20+h),(-5,20+h*.7)]); T.pinta(m,hexs('#3A1218')[0]); T.pinta(T.mask([(-4,20+h),(-2.6,20+h*.55),(2.6,20+h*.55),(4,20+h)]),hexs('#C8606A')[0],m)
        for s in(-1,1): T.pinta(T.mask([(s*4.6,19),(s*2.2,19),(s*3.4,23.4)],False),C[4],m)
    T.traco([(0,16),(0,19.4)],P[0]); T.traco([(-9,19.6),(-6,22.4),(-2.6,21.8),(0,19.4),(2.6,21.8),(6,22.4),(9,19.6)],P[0])
    T.pinta(T.mask([(-4.6,11.4),(0,10.6),(4.6,11.4),(2.4,15),(0,16.6),(-2.4,15)]),hexs('#B8545A')[0]); T.traco([(-3*e,12),(0,11.8)],hexs('#E49A92')[0])
    for s in(-1,1):
        for y0,y1 in((17,12),(20,20),(23,28)): T.traco([(s*14,y0),(s*32,(y0+y1)/2-1),(s*52,y1)],C[4] if s*e<0 else C[2])
        for q in((8,15),(11,18),(7.6,19)): T.ponto(s*q[0],q[1],C[1])
    return T.img,T.m
