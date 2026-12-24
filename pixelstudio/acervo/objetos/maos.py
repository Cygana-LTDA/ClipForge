"""Mãos grandes, para pôr por cima da cena com Sobre: a que aponta, as três que apontam juntas, a que entrega o pão, a da pinça, a de criança,
a que segura uma borda e a que desenha com lápis. Vieram dos vídeos aprovados da Lotus, da Shiva e da AtomX, no mesmo traço.
    from acervo.objetos import maos
    v.plano(..., sobre=maos.tres_dedos(('cinza','verde','bege')))        três mãos em volta do rosto
    v.plano(..., sobre=Sobre(maos.mao_aponta('lotus'),pos=(60,210)))
As da Shiva (mao_pinca, mao_dedos, mao_borda) devolvem (img, m, ancora); num Sobre use [:2]. E é a escala: pixels do vídeo por pixel do desenho.
Na tela deitada a manga é mais comprida, para o braço sair pela borda: `comp` diz quanto."""
import numpy as np, formato
from math import cos,sin,pi
from functools import lru_cache
from efeitos import C,XX,YY
from formato import W,H
from motor import acaso_v,hexs
from gente_tela import Tela as TelaG,RAMPA,rampa as _rampa
FICHAS=[
 {'id':'desenho_mao_aponta','nome':'mão que aponta','resumo':'mão grande com o indicador esticado; sete mangas e peles à escolha','canal':'livre','codigo':'mao_aponta','exemplo':{'chama':['cinza']}},
 {'id':'desenho_mao_aponta_farinha','nome':'mão que aponta, com farinha','resumo':'a mesma mão que aponta, suja de farinha, virada para a esquerda','canal':'livre','codigo':'mao_aponta','exemplo':{'chama':['shiva',True,True]}},
 {'id':'desenho_tres_dedos','nome':'três dedos apontando','resumo':'três mãos que entram uma a uma e cercam um rosto, apontando','canal':'livre','codigo':'cena_tres_dedos','exemplo':{'chama':[]}},
 {'id':'desenho_mao_pao','nome':'mão com pão','resumo':'mão que oferece um pão; depois de meio segundo ele volta mordido','canal':'livre','codigo':'mao_pao','exemplo':{'chama':[0.2]}},
 {'id':'desenho_mao_pinca','nome':'mão com pinça','resumo':'mão de manga preta segurando uma pinça que abre e fecha','canal':'livre','codigo':'mao_pinca','exemplo':{'chama':[]}},
 {'id':'desenho_mao_dedos','nome':'mão em pinça de dedos','resumo':'mão de criança que vem da direita e pega algo com dois dedos','canal':'livre','codigo':'mao_dedos','exemplo':{'chama':[]}},
 {'id':'desenho_mao_borda','nome':'mão na borda','resumo':'mão que desce e segura a borda de uma bandeja ou de um pano','canal':'livre','codigo':'mao_borda','exemplo':{'chama':[]}},
 {'id':'desenho_lapis','nome':'lápis','resumo':'lápis vermelho inclinado, com a ponta para baixo','canal':'livre','codigo':'lapis','exemplo':{'chama':[]}},
 {'id':'desenho_mao_lapis','nome':'mão com lápis','resumo':'mão que escreve ou desenha com lápis, vista de cima','canal':'livre','codigo':'mao_lapis','exemplo':{'chama':[]}},
]
if 'listrado' not in RAMPA: _rampa('listrado','#1E2A4A','#36507E','#6282AE','#9AB4CC','#D2DEDC')      # a manga do menino
LADO=formato.escolhe(0,150)      # pixels a mais de manga na tela deitada
def _c(h): return hexs(h)[0]
class Folha:
    """Papel de desenhar com polígonos em pixels da tela."""
    def __init__(s,w,h): s.i=np.zeros((h,w,3),np.float32); s.m=np.zeros((h,w),bool); s.y,s.x=np.mgrid[0:h,0:w]+.5
    def poli(s,pts,cor):
        r=np.zeros(s.m.shape,bool)
        for (x1,y1),(x2,y2) in zip(pts,pts[1:]+pts[:1]):
            if y1!=y2: r^=((y1>s.y)!=(y2>s.y))&(s.x<(x2-x1)*(s.y-y1)/(y2-y1)+x1)
        return s.poe(r,cor)
    def poe(s,r,cor): s.i[r]=_c(cor); s.m|=r; return r
    def elipse(s,cx,cy,a,b,cor,dentro=None): r=((s.x-cx)/a)**2+((s.y-cy)/b)**2<1; r=r if dentro is None else r&dentro; return s.poe(r,cor)
    def contorno(s,cor):
        k=np.zeros_like(s.m); m=s.m; k[1:]|=m[:-1]; k[:-1]|=m[1:]; k[:,1:]|=m[:,:-1]; k[:,:-1]|=m[:,1:]
        s.poe(k&~m,cor); return s
    def fim(s): return s.i,s.m
PELE=('#40242E','#824B46','#B0745F','#D3A184','#E6C2A0'); TAN=('#33202B','#643B34','#90583F','#B5805A','#CC9C72')
CLARA=('#3A2430','#74483F','#A06E55','#C49A78','#D9B592')
PMED=('#33202B','#6B4038','#9A6549','#C08C66','#D9AE86')
MANGA=dict(cinza=(('#5C5E68','#8A8D90','#B2B3AC'),PELE,18),verde=(('#2A3420','#4A5A32','#6E7C48'),PELE,18),bege=(('#8A7A62','#BCA886','#E2D4B4'),PELE,18),
    pixel=(('#77757C','#AFA99E','#DDD5C2'),PMED,18),atomx=(('#0F1118','#1D1F2A','#343643'),TAN,18),shiva=(('#101219','#1B1D27','#34363F'),CLARA,2),lotus=(('#0F1118','#1D1F2A','#343643'),CLARA,18))
@lru_cache(None)
def mao_aponta(quem,espelho=False,farinha=False,comp=None):
    """Mão grande apontando para a direita (espelho: esquerda). A ponta do dedo fica na coluna 128 (ou 2); a manga sai pelo outro lado.
    quem = a manga e a pele: cinza, verde, bege, pixel, atomx, shiva ou lotus. comp = pixels a mais de manga (na tela deitada, LADO)."""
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
    f.contorno('#17111A'); i,k=f.fim(); n=LADO if comp is None else comp
    if n: i,k=np.pad(i,((0,0),(n,0),(0,0)),'edge'),np.pad(k,((0,0),(n,0)),'edge')
    return (i[:,::-1],k[:,::-1]) if espelho else (i,k)
def tres_dedos(quem,inis=(-9,.35,.7),farinha=False):
    """Três mãos em volta do rosto: esquerda, direita e a de cima. quem = três nomes de MANGA; `inis`: quando cada uma entra (negativo = já está lá).
    Devolve a lista de Sobre: some com o que mais houver no plano. O rosto fica no meio da tela."""
    from estudio import Sobre
    L=formato.escolhe(((0,52,214),(1,130,232),(1,122,46)),((0,20,150),(1,460,178),(1,452,44))); r=[]
    for q,t0,(e,x,y) in zip(quem,inis,L):
        lado=1 if e else -1; fora=x+lado*formato.escolhe(150,230); p=[(t0,(fora,y+6)),(t0+.17,(x-lado*7,y),'sai'),(t0+.29,(x,y),'suave')]; b=max(t0+.29,0)
        for k in range(1,8): p.append((b+k*.33,(x-lado*(4 if k%2 else 0),y),'suave'))                                                    # o dedo insiste
        r.append(Sobre(mao_aponta(q,bool(e),farinha),p,visivel=[(-99,t0<0),(t0,True)] if t0>=0 else True))
    return r
def cena_tres_dedos(quem=('cinza','verde','bege'),farinha=False,t=3.):
    """O instante t das três mãos, numa folha do tamanho da tela: para olhar, ou para usar como um desenho só."""
    F=Folha(W,H)
    for s in tres_dedos(quem,farinha=farinha):
        i,m=s.fazer; P=[p for p in s.pos if p[0]<=t]; x,y=(P or s.pos)[-1][1]; h,w=m.shape; x0,y0=int(round(x-w/2)),int(round(y-h/2)); a,b,c,d=max(y0,0),min(y0+h,H),max(x0,0),min(x0+w,W)
        if a<b and c<d: k=m[a-y0:b-y0,c-x0:d-x0]; F.i[a:b,c:d][k]=i[a-y0:b-y0,c-x0:d-x0][k]; F.m[a:b,c:d]|=k
    return F.fim()
def _pao(f,cx,cy,a,b,mordida=0):
    e=f.elipse(cx,cy,a,b,'#BC752B'); f.elipse(cx-a*.10,cy-b*.16,a*.88,b*.78,'#DDA046',e); f.elipse(cx-a*.22,cy-b*.36,a*.55,b*.40,'#F2C878',e); f.poe(e&(f.y>cy+b*.62),'#874A1C')
    for k in (-.45,0,.45): q=np.abs((f.x-cx-k*a)*.9+(f.y-cy+b*.25)*.75); f.poe(e&(q<1.3)&(np.abs(f.y-cy+b*.25)<b*.42),'#FCEAB6')
    if mordida:
        for dx,dy,r in ((-a*.95,-b*.35,a*.30),(-a*.70,-b*.85,a*.28),(-a*1.0,b*.25,a*.24)): k=((f.x-cx-dx)**2+(f.y-cy-dy)**2)<r*r; q=e&(((f.x-cx-dx)**2+(f.y-cy-dy)**2)<(r+2.4)**2); f.poe(q&~k,'#FCEAB6'); f.m&=~(k&e); e=e&~k
    return e
def mao_pao(t):
    """A mão sobe com o pão; depois de 0,5 s ele volta mordido. 74x270 px, com a manga saindo por baixo."""
    f=Folha(74,270); mor=t>.5; _pao(f,34,22,27,16,mor)
    f.poli([(24,34),(50,30),(58,44),(56,60),(30,60),(22,48)],PELE[3])                                   # palma por baixo
    for i,x in enumerate((20,28,36,44)): f.poli([(x,20+i*0),(x+7,19),(x+8,38),(x+1,40)],PELE[3]); f.poe(f.m&(np.abs(f.x-x-7.5)<.6)&(f.y>20)&(f.y<38),PELE[1]); f.poe((np.abs(f.x-x-3)<2)&(np.abs(f.y-22)<1.2),PELE[4])
    f.poli([(30,56),(57,54),(70,270),(26,270)],'#8A8D90'); f.poli([(30,56),(40,55),(42,270),(26,270)],'#B2B3AC'); f.poe(f.m&(f.y>55)&(f.y<60),'#5C5E68')
    return f.contorno('#1A141C').fim()
def _sai(T): i,m,a,o=T.recorta((0,0)); return i,m,a
def _larga(E,ate):
    """A folha de desenho, mais larga quando o braço passa da largura comum dela."""
    T=TelaG(E); n=int(round((ate+14)*E))-int(round((T.xs[-1])*E))
    if n>0:
        w=T.w+n; T.xs=(np.arange(w)+.5)/E+(T.xs[0]-.5/E); T.w=w; T.img=np.zeros((T.h,w,3),np.float32); T.m=np.zeros((T.h,w),bool); T.t=np.zeros((T.h,w),np.float32); T.r=np.full((T.h,w),-1,np.int16)
    return T
def _manga(T,pts,larg,r='black'): T.tubo(pts,[(0,larg),(1,larg*.92)] if len(pts)==2 else [(0,larg*1.15),(1,larg),(2,larg*.9)],r,-.05,dobras=[(.4,.1,.9,2.,.22),(.75,.2,1.,-1.5,.2)],raio=9.)
@lru_cache(64)
def mao_pinca(E=1.,fecha=1.,pele='fair',manga='black',comp=78):
    """Mão de cima, à direita, segurando a pinça. Âncora (0, 0) = ponta da pinça. comp = até onde vai o braço."""
    T=_larga(E,comp) if comp>78 else TelaG(E); a=2.4*(1-fecha); S=RAMPA[pele]
    _manga(T,[(comp,-29+(comp-47)*11/31),(47,-29)],12.,manga)
    T.poli([(30,-34),(44,-40),(50,-30),(46,-20),(32,-21)],pele,.0,[[(36,-25),(45,-24)]],sombra=.12)                      # costas da mão
    T.tubo([(33,-23),(25,-19),(20,-19.5)],[(0,3.4),(1,3.),(2,2.4)],pele,.10,sombra=.1)                               # dedo de baixo
    for o,c in((a,1),(-a*.6,3)): T.risca([(0+o,0-abs(o)*.2),(9+o*.8,-9),(22+o*.3,-21.5),(33,-31)],RAMPA['metal'][c],2 if E>=1 else 1)
    T.tubo([(35,-33),(26,-29),(20,-22.5)],[(0,3.6),(1,3.1),(2,2.5)],pele,-.10,sombra=.14)                              # indicador
    T.risca([(21,-24.5),(18.8,-21.6)],S[4]); T.risca([(33,-36),(27,-32)],S[1]); return _sai(T)
@lru_cache(64)
def mao_dedos(E=1.,pele='escura',manga='listrado',abre=0.,comp=62):
    """Mão de criança que vem da direita, em pinça de dedos. Âncora (0, 0) = entre os dedos. comp = até onde vai o braço."""
    T=_larga(E,comp) if comp>62 else TelaG(E); S=RAMPA[pele]; _manga(T,[(comp,3+(comp-30)*7/32),(30,3)],11.,manga); T.tubo([(33,3.5),(28,3)],[(0,11.6),(1,11.2)],'mostarda' if manga=='listrado' else manga,.0)
    T.poli([(10,-6),(22,-10),(30,-6),(30,8),(20,11),(11,8)],pele,.02,sombra=.14)
    for y,x in((9,8),(6.2,6)): T.tubo([(20,y),(x+4,y+1)],[(0,3.2),(1,2.7)],pele,.16,sombra=.1)
    T.tubo([(18,5),(9,6.4),(1.5,3.+abre*3)],[(0,3.6),(1,3.2),(2,2.6)],pele,.10,sombra=.12)
    T.tubo([(19,-5),(9,-7.5),(1.5,-3.2-abre*3)],[(0,3.8),(1,3.3),(2,2.6)],pele,-.08,sombra=.14); T.risca([(3,-5.6-abre*3),(.6,-3.6-abre*3)],S[4]); return _sai(T)
@lru_cache(64)
def mao_borda(E=1.,pele='fair',manga='black',vira=False):
    """Mão que segura a borda de uma bandeja: vem de cima, polegar por cima. Âncora (0, 0) = ponta do polegar."""
    T=TelaG(E); s=-1 if vira else 1; n=lambda P:[(s*x,y) for x,y in P]
    _manga(T,n([(-34,-52),(-22,-20)]),13.,manga); T.poli(n([(-30,-20),(-14,-22),(-8,-8),(-12,6),(-24,6),(-31,-6)]),pele,.06,[n([(-24,-2),(-14,-4)])],sombra=.14)
    T.tubo(n([(-16,-12),(-8,-7),(0,-1)]),[(0,4.6),(1,3.8),(2,2.8)],pele,-.08,sombra=.14); T.risca(n([(-3,-4),(0,-2.6)]),RAMPA[pele][4]); return _sai(T)
LAPIS='''
...........................ss.
..........................sbbs
.........................sbbbs
........................svbbs.
.......................svVvs..
......................svVvs...
.....................svVvs....
....................svVvs.....
...................svVvs......
..................svVvs.......
.................svVvs........
................svVvs.........
...............svVvs..........
..............svVvs...........
.............svVvs............
............smmvs.............
...........smmms..............
..........smmms...............
.........sppms................
........spps..................
.......rrs....................
......rr......................
'''
def _lapis(img,x,y,m=None):
    CO={'s':'#2A1418','b':'#E47A7E','v':'#8A1B23','V':'#C9493A','m':'#DFBD8C','p':'#A87A50','r':'#B02C2A'}
    L=LAPIS.strip('\n').split('\n'); h=len(L)
    for j,l in enumerate(L):
        for i,c in enumerate(l):
            X,Y=int(x)+i-6,int(y)+j-h+1
            if c!='.' and 0<=X<img.shape[1] and 0<=Y<img.shape[0]:
                img[Y,X]=C(CO[c])
                if m is not None: m[Y,X]=True
def lapis():
    """(img, m) do lápis sozinho; a ponta fica no canto de baixo, à esquerda."""
    L=LAPIS.strip('\n').split('\n'); i=np.zeros((len(L),len(L[0]),3),np.float32); m=np.zeros(i.shape[:2],bool); _lapis(i,6,len(L)-1,m); return i,m
def mao_lapis(x=None,y=None,lapis_=True):
    """Mão morena segurando o lápis, de cima, numa folha do tamanho da tela: (img, m); a ponta fica em (x, y) e o braço sai pela direita."""
    x=formato.escolhe(60,180) if x is None else int(x); y=formato.escolhe(150,110) if y is None else int(y); img=np.zeros((H,W,3),np.float32); M=np.zeros((H,W),bool)
    P=[C(h) for h in ('#33202B','#643B34','#90583F','#B5805A','#CC9C72')]; X=XX-x+3; Y=YY-y+3
    def el(cx,cy,rx,ry,an): c,s=np.cos(an),np.sin(an); u,v=(X-cx)*c+(Y-cy)*s,-(X-cx)*s+(Y-cy)*c; return (u/rx)**2+(v/ry)**2
    def forma(L,base):
        q=np.min([el(*e) for e in L],0); img[q<1.0]=P[0]; M[q<1.]=True; k=np.min([el(e[0],e[1],e[2]-1.3,e[3]-1.3,e[4]) for e in L],0)<1; img[k]=P[base]; return k
    a=(X>30)&(Y>-6+(X-30)*.55)&(Y<30+(X-30)*.86); img[a]=P[0]; M|=a; b=(X>30)&(Y>-4.5+(X-30)*.55)&(Y<28.5+(X-30)*.86); img[b]=P[3]; img[b&(Y>16+(X-30)*.76)]=P[2]; img[b&(Y>24+(X-30)*.83)]=P[1]; img[b&(Y<2+(X-30)*.57)]=P[4]      # antebraço nu
    k=forma([(34,12,20,14,.55),(24,6,13,9,.5)],3); img[k&(Y>14+(X-30)*.45)]=P[2]; img[k&(Y<0+(X-26)*.55)]=P[4]
    if lapis_: _lapis(img,x,y,M)
    for e in ((16,1,9,4.4,-.55),(20,9,10,4.4,-.15),(24,16,9.5,4.4,.15)): k=forma([e],3); img[k&(el(e[0]-1,e[1]-1.8,e[2]-3,1.6,e[4])<1)]=P[4]; img[k&(el(e[0]+1,e[1]+2.4,e[2]-2,1.6,e[4])<1)]=P[2]
    return img,M
