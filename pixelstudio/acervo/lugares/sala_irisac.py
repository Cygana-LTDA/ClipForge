"""IRISAC: recepção redonda, à noite. Parede em curva, janela redonda, balcão rosa em arco à esquerda."""
import sys
from motor import *
from motor import Peca
import motor
FICHAS=[
 {'id': 'irisac', 'nome': 'IRISAC', 'resumo': 'recepção redonda, clara, com vista da noite', 'canal': 'irisac'},
]
rampa('muro','#17141F','#262131','#3A3346','#564C5F','#776A78','#988892'); rampa('muro2','#1E1A28','#302A3B','#483F52','#675B6C','#887985','#A6969B')
rampa('rosa','#33122A','#66203F','#A02F4C','#DA4A61','#EA7580','#F6A9A2')
rampa('piso','#17111A','#291D27','#3F2C32','#583E3B','#765446','#96705A')
rampa('la','#25202E','#3D3547','#5A4F62','#7C6F7E','#9C8E98','#BBADAF')
rampa('noite','#0E1024','#161A36','#212549','#33325E','#4C4371','#6E5A80'); rampa('predio','#0B0C1A','#12132A','#1B1B38','#282546','#3A3254','#54466A')
rampa('teto','#120F19','#1A1623','#231E2D','#2E2738','#3D3446','#4E4355')

# --- funções novas -----------------------------------------------------------------------------------------------
class Vazada(Peca):
    """Peça com um vão de forma livre: vao(P) é verdadeiro onde o ponto do mundo some."""
    def hit(s,o,d,longe=None,eps=1e-4):
        t,f=Peca.hit(s,o,d,longe,eps); k=np.isfinite(t); P=np.broadcast_to(o,d.shape)[k]+t[k][:,None]*d[k]; v=s.vao(P); i=np.where(k)[0][v]; t[i]=np.inf
        return t,f
def vazar(p,vao): p.__class__=Vazada; p.vao=vao; return p
def chapa(S,q,alvo,nx,ny,nz):
    """Soma que faz a luz de cima dar exatamente `alvo` numa superfície sem sombra; a sombra das peças continua."""
    return alvo-(S.amb+S.forca*np.maximum(0,nx*S.chave[0]+ny*S.chave[1]+nz*S.chave[2]))
MEIO=(.07,.225,.395,.565,.74,.92)
def degraus(q,m,k,r1,r2,base):
    """12 degraus de cor com duas rampas intercaladas: k = índice 0..11; base = soma que zera a luz."""
    k=np.clip(k,0,11).astype(int); a=m&(k%2==0); b=m&(k%2==1); al=np.array(MEIO)[k//2]; q.pinta(a,r1); q.pinta(b,r2); q.pinta(m,soma=al+base)
def torno(S,x,y,z,perfil,mat,tom=0.,tex=None,sombra=True):
    """Peça de torno: perfil = [(altura, raio), ...] de baixo para cima."""
    with S.junto():
        for (a,r0),(b,r1) in zip(perfil,perfil[1:]): S.cilindro(x,y+a,z,r0,b-a,mat,tom,tex,r2=r1,sombra=sombra)
def anel_luz(S,x,y,z,r=.6,l=.08,h=.06,teto=None):
    """Luminária em anel, acesa por baixo, com três fios."""
    teto=teto or S.teto
    with S.junto():
        S.cilindro(x,y,z,r,h,'branco',-.1,furo=r-l,sombra=False,tex=lambda q:[q.pinta(q.face=='base',cor=('luz',5)),q.pinta(q.face=='lado',cor=('branco',3)),q.pinta((q.face=='lado')&(q.x>x+r*.45),cor=('branco',2))])
        S.cilindro(x,y,z,r-l,h,'luz',aberto=('topo','base'),sombra=False,tex=lambda q:q.pinta(q.face=='lado',cor=('luz',3)))
    S.cilindro(x,teto-.05,z,.15,.05,'muro',.12,sombra=False)
    for a in (75,195,315): fio(S,(x+np.sin(np.radians(a))*(r-l/2),y+h,z-np.cos(np.radians(a))*(r-l/2)),(x,teto-.05,z),'muro',4 if a==315 else 3)
def fio(S,A,B,mat,n):
    """Cabo reto de 1 px, sem falhas, entre dois pontos do mundo."""
    (a,b),(c,d)=S.tela(*A),S.tela(*B); x0,y0=min(a,c),min(b,d); t=Tela(int(abs(a-c))+3,int(abs(b-d))+3); t.linha(a-x0+.5,b-y0+.5,c-x0+.5,d-y0+.5,mat,n)
    S.recorte(t.img,t.m,*A,(a-x0,b-y0),sombra=False)
def poltrona(S,x,z,giro=0,r=.42,alt=.76,mat='branco',almofada='la',tom=-.06):
    """Poltrona redonda de concha; com giro 0 a abertura olha para a câmera."""
    A=112; b=.17; e=.075
    with S.em(x,z,0,giro+180):
        S.cilindro(0,0,0,r*.60,.03,'metal',-.1); S.cilindro(0,.03,0,.045,b,'metal',-.1)
        with S.junto(): S.cilindro(0,b,0,r*.62,.08,mat,tom-.1,r2=r*.86); S.cilindro(0,b+.08,0,r*.86,.10,mat,tom,r2=r)
        S.cilindro(0,b+.18,0,r-e-.005,.11,almofada,.04)
        with S.junto():
            S.cilindro(0,b+.18,0,r,alt-b-.18,mat,tom,arco=(-A,A),furo=r-e,aberto=('base',)); S.cilindro(0,b+.18,0,r-e,alt-b-.18,mat,tom-.05,arco=(-A,A),aberto=('topo','base'))
            for s in (-1,1): a=np.radians(s*A); S.cilindro(np.sin(a)*(r-e/2),b+.18,-np.cos(a)*(r-e/2),e/2,alt-b-.18,mat,tom)
def vaso_redondo(S,x,y,z,r=.2,h=.34,mat='branco'):
    torno(S,x,y,z,[(0,r*.55),(h*.12,r*.80),(h*.30,r*.97),(h*.5,r),(h*.70,r*.93),(h*.88,r*.76),(h*.93,r*.72)],mat,-.04); S.cilindro(x,y+h*.93,z,r*.78,h*.07,mat,.10); S.cilindro(x,y+h-.004,z,r*.62,.01,'nogueira',-.2)
LEQUE=[(-78,.80,0),(74,.82,0),(-30,1.0,0),(22,1.06,0),(-54,.98,0),(50,.98,0),(-4,.92,1),(-64,.60,1),(62,.58,1),(-34,.70,1),(34,.72,1),(6,.62,2),(-20,.42,2),(24,.36,2)]
def planta_redonda(S,x,z,y0=0.,alt=1.2,r=.2,h=.34,fr=.10,larg=1.,leque=LEQUE,mat='verde'):
    """Planta de folhas redondas em vaso bojudo, desenhada na escala da distância.
    leque = (ângulo do talo, comprimento 0..1, camada: 0 atrás, 2 na frente); larg abre ou fecha o leque."""
    vaso_redondo(S,x,y0,z,r,h); e=S.f/z; L=(alt-h)*e; m0=int(L*1.1+fr*e)+3; t=Tela(2*m0+1,m0+int(fr*e)+3); cx,cy=m0+.5,m0+.5
    yy,xx=np.mgrid[0:t.h,0:t.w]+.5; R=max(2.5,fr*e)
    for cam in (0,1,2):
        F=[(np.radians(a*larg),c*L) for a,c,k in leque if k==cam]
        for a,c in F:
            for j in range(60): v=j/59; b=a*(.45+.55*v); t.ponto(cx+np.sin(b)*c*v,cy-np.cos(b)*c*v,mat,(1,2,3)[cam])
        for a,c in F:
            px,py=cx+np.sin(a)*c,cy-np.cos(a)*c; dx,dy=xx-px,yy-py; b=a*1.15; u=dx*np.sin(b)-dy*np.cos(b); v=dx*np.cos(b)+dy*np.sin(b); q=R*(.92+.06*cam)
            d=np.hypot(u,v/.80)/q; m=d<1; luz=(-dx*.7-dy)/q; base=(.40,.50,.58)[cam]-.08*(a>.5)
            n=np.digitize(np.where(luz>.42,base+.17,np.where(luz<-.55,base-.17,base)),CORTES)
            if R>4: n=np.where((np.abs(v)<.55)&(u<q*.45),np.maximum(n-1,0),n)
            f=(np.hypot(dx-1,dy-1)/q<1.02)&~m&t.m; t.img[f]=PAL_(mat)[1 if cam else 0]; t.img[m]=PAL_(mat)[n][m]; t.m|=m
    S.recorte(t.img,t.m,x,y0+h+.01,z-.001,(cx,cy))
def PAL_(n): return motor.PAL[NOMES.index(n)]

# --- cômodo ------------------------------------------------------------------------------------------------------
S=Sala(cx=80); S.amb=.27; C=(0.,4.0); RP=2.6; TETO=4.2; S.esq,S.fundo,S.teto=-99.,99.,99.
PX,PZ=.30,4.0                                   # personagem
AJ=36.; JR=.62; JY=1.84; ja=np.radians(AJ); JC=np.array([C[0]+np.sin(ja)*RP,JY,C[1]+np.cos(ja)*RP]); JE=np.array([np.sin(ja),0,np.cos(ja)])
HALO=(np.degrees(np.arctan2(.45,2.6)),1.70)     # centro do halo: ângulo na parede e altura
def parede(q):
    nx,nz=-(q.x-C[0])/RP,-(q.z-C[1])/RP; an=np.degrees(np.arctan2(q.x-C[0],q.z-C[1])); a=np.radians(an-HALO[0])*RP; d=np.hypot(a,(q.y-HALO[1])*.92)
    k=np.full(len(d),1); 
    for i,r in enumerate((2.30,2.02,1.76,1.52,1.30,1.09,.89,.70)): k[d<r]=2+i
    dx=np.radians(an+14.5)*RP; dy=q.y-2.62; d2=np.hypot(dx,dy*np.where(dy>0,1.5,1.0))
    for i,r in enumerate((1.05,.82,.60)): k=np.where(d2<r,np.maximum(k,4+i),k)
    base=-(S.amb+S.forca*np.maximum(0,nx*S.chave[0]+nz*S.chave[2])); degraus(q,np.ones(len(d),bool),k,'muro','muro2',base)
    q.pinta(q.y>TETO-.09,cor=('teto',0)); q.pinta(q.y<.10,'teto',soma=-.08); q.pinta(q._fio(q.y,q.fv,.11,.01),nivel=1)
with S.em(*C): vazar(S.cilindro(0,0,0,RP,TETO,'muro',aberto=('topo','base'),sombra=False,tex=parede,arco=(-125,125),giro=180),lambda P:(lambda e:np.linalg.norm(e-(e@JE)[:,None]*JE,axis=1)<JR)(P-JC))
def piso(q):
    """Tábuas em anéis: a junta de cada anel e a de topo têm 1 px; longe, só os anéis, para não virar ruído."""
    x,z=q.x-C[0],q.z-C[1]; r=np.hypot(x,z); l=.30; i=np.floor(r/l).astype(int); n=np.maximum(5,np.round(2*np.pi*(i+.5)*l/1.15)); an=np.arctan2(x,z)/(2*np.pi)+.5+acaso_v(i,7); j=np.floor(an*n).astype(int)
    lum=np.where(np.hypot(q.x-.1,(q.z-3.74))<1.75,.07,0.)
    q.pinta(np.ones(len(r),bool),soma=-.13+lum+np.array([-.07,0,0,0,.07])[(acaso_v(i,j)*5).astype(int)]*(q.z<5.0)); perto=q.z<4.9
    junta=np.where(perto,np.mod(r,l),np.mod(r,2*l)); q.pinta(junta<np.maximum(q.fu*np.abs(x),q.fv*np.abs(z))/np.maximum(r,.01),nivel=-1); q.pinta(perto&(np.mod(an*n,1)<np.maximum(q.fu*np.abs(z),q.fv*np.abs(x))/np.maximum(r,.2)**2*n/(2*np.pi)),nivel=-1)
S.caixa(0,-.1,3.6,9,.1,8,'piso',sombra=False,tex=piso)
def teto(q):
    d=np.hypot(q.x-C[0],q.z-C[1]); q.pinta(d<9,cor=('teto',1)); q.pinta(d<2.05,cor=('teto',0)); q.pinta(d<1.97,cor=('teto',2)); q.pinta(d<1.25,cor=('teto',1)); q.pinta(d<1.19,cor=('teto',3))
S.caixa(0,TETO,3.6,9,.1,8,'teto',sombra=False,tex=teto)
# janela redonda
with S.em(JC[0],JC[2],JC[1],AJ):
    with S.junto():
        S.cilindro(0,-.08,-.06,JR+.06,.16,'branco',-.06,furo=JR-.02,incl=-90,aberto=('base',),sombra=False,tex=lambda q:[q.pinta(q.face=='topo',cor=('branco',4)),q.pinta(q.face!='topo',cor=('branco',2)),q.pinta((q.face!='topo')&(q.y>JY),cor=('branco',5))])
        S.cilindro(0,-.17,.03,JR-.02,.34,'branco',-.14,incl=-90,aberto=('topo','base'),sombra=False)
    with S.junto(): S.caixa(.0,-JR,.18,.045,2*JR,.04,'branco',sombra=False,tex=lambda q:q.pinta(q.u>=0,cor=('branco',3))); S.caixa(0,-.12,.18,2*JR,.045,.04,'branco',sombra=False,tex=lambda q:q.pinta(q.u>=0,cor=('branco',3)))
_cid=cidade(S.cx,176,[(-99,('noite',4)),(10,('noite',3)),(20,('noite',2)),(32,('noite',1)),(60,('noite',0))],[('predio',4,26,7),('predio',2,17,6),('predio',1,8,9)])
def ceu(xx,yy):
    i=_cid(xx,yy); c=np.isclose(i,PAL_('noite')[1]).all(-1)|np.isclose(i,PAL_('noite')[0]).all(-1)|np.isclose(i,PAL_('noite')[2]).all(-1)
    for x,y in ((134,146),(139,142),(131,150),(147,140),(158,151)): i[(xx==x)&(yy==y)&c]=PAL_('noite')[5]
    d=np.hypot(xx-152.5,yy-146.5); i[d<4.6]=PAL_('noite')[3]; i[d<3.6]=PAL_('luz')[4]; i[(d<3.6)&(xx-152.5+yy-146.5>2.4)]=PAL_('luz')[2]; return i
S.ceu=ceu

# --- móveis ------------------------------------------------------------------------------------------------------
with S.nome('tapete'):
    S.cilindro(.10,0,3.74,.94,.012,'la',.0,tex=lambda q:[q.pinta(q.face=='topo',soma=-.12),q.pinta((q.face=='topo')&(np.abs(np.hypot(q.x-.10,q.z-3.74)-.81)<.022),'rosa'),q.pinta((q.face=='topo')&(np.hypot(q.x-.10,q.z-3.74)>.835),nivel=-1),q.pinta((q.face=='topo')&(np.abs(np.hypot(q.x-.10,q.z-3.74)-.70)<.56*np.maximum(q.fu*np.abs(q.x-.10),q.fv*np.abs(q.z-3.74))/.70),nivel=1)])
BX,BZ,BR=-.80,5.30,1.12; ARC=(-72,92); NG=60; ALT=.90
def gomos(q):
    """Frente em gomos: um tom por gomo, junta escura e filete claro de 1 px, sombra do tampo em cima."""
    an=np.degrees(np.arctan2(q.x-BX,BZ-q.z)); g=360/NG; m=np.mod(an,g); c=np.radians(np.floor(an/g)*g+g/2); fa=np.degrees(q.fu/BR)
    luz=S.amb+S.forca*np.maximum(0,np.sin(c)*S.chave[0]-np.cos(c)*S.chave[2]); n=np.digitize(luz,(.28,.375,.655))+1
    for k in range(6): q.pinta(n==k,cor=('rosa',k))
    q.pinta(q.v>ALT-.075,nivel=-1); q.pinta(m<fa,nivel=-1); q.pinta((m>=fa)&(m<2*fa)&(fa<g/3.5)&(q.v<ALT-.075),nivel=1)
    q.pinta(q.v<q.fv*1.01,nivel=-1); q.pinta(q.dentro,cor=('preto',1))
def tampo(q):
    an=np.degrees(np.arctan2(q.x-BX,BZ-q.z)); f=q.face=='topo'; q.pinta(f,cor=('branco',4)); q.pinta(f&(np.hypot(q.x+.95,(q.z-4.55)*1.3)<.62),cor=('branco',5)); q.pinta(~f,cor=('branco',3)); q.pinta(~f&(an>38),cor=('branco',2))
    for x,z,a in SOBRE: q.pinta(f&(((q.x-x-a*.45)/a)**2+((q.z-z+.01)/(a*.75))**2<1),cor=('branco',2))
SOBRE=[]
with S.nome('balcao'),S.em(BX,BZ):
    S.cilindro(0,0,0,BR-.08,.09,'preto',arco=ARC,aberto=('topo','base'))
    S.cilindro(0,.09,0,BR,ALT,'rosa',arco=ARC,aberto=('topo','base'),tex=gomos)
    with S.junto(): S.cilindro(0,.99,0,BR+.06,.055,'branco',arco=ARC,furo=BR-.34,tex=tampo); S.cilindro(0,.99,0,BR-.34,.055,'branco',-.1,arco=ARC,aberto=('topo','base'))
def noarco(a,r): a=np.radians(a); return BX+np.sin(a)*r,BZ-np.cos(a)*r
with S.nome('sino'):
    X,Z=noarco(-5,BR-.12); SOBRE.append((X,Z,.12))
    S.recorte(*desenho('''
.....aa.....
.....cb.....
...ddeeff...
..ddeeeefff.
.dgeeeeefff.
.deeeeeffff.
aaabbbbbbccc
.bbbbbcccccc
''',dict(a=('metal',5),b=('metal',4),c=('metal',2),d=('rosa',4),e=('rosa',3),f=('rosa',2),g=('rosa',5))),X,1.045,Z,(6,8))
with S.nome('interfone'):
    X,Z=noarco(21,BR-.14); SOBRE.append((X,Z,.20))
    S.recorte(*desenho('''
.aaaaaaaaaaaaaaaaaaaaa.
abbbbbbbbbbbbbbbbbbbbbc
abbpqbbbpqbbbpqbbbvvbbc
abpqqrbpqqrbpqqrbvvwwbc
abpqqrbpqqrbpqqrbvvwwbc
abbqrbbbqrbbbqrbbbwwbbc
abbbbbbbbbbbbbbbbbbbbbc
.ccccccccccccccccccccc.
...ddd...........ddd...
''',dict(a=('branco',5),b=('branco',4),c=('branco',2),d=('metal',2),p=('rosa',4),q=('rosa',3),r=('rosa',2),v=('branco',2),w=('branco',1))),X,1.045,Z,(11,9))
with S.nome('planta_balcao'):
    X,Z=noarco(-25,BR-.15); SOBRE.append((X,Z,.12))
    planta_redonda(S,X,Z,y0=1.045,alt=.40,r=.085,h=.14,fr=.05,larg=.8,leque=LEQUE[2:4]+LEQUE[7:12])
with S.nome('poltrona'):
    poltrona(S,1.40,5.10,20,alt=.74)
    S.recorte(*desenho('''
.aa......aa.
.aaaaaaaaab.
..aaabbbbbb.
..aabbbbbbc.
..abbbbbbbc.
..abbbbbbcc.
..bbbbbbccc.
.bbbbcccccdd
.cc.ccccc.dd
''',dict(a=('rosa',4),b=('rosa',3),c=('rosa',2),d=('rosa',1))),1.36,.45,5.02,(6,9),sombra=False)
with S.nome('planta'): planta_redonda(S,1.06,3.08,alt=.80,r=.175,h=.29,fr=.088,larg=.92)
# relógio
ra=np.radians(-26); S.em
with S.nome('relogio'):
    with S.em(C[0]+np.sin(ra)*(RP-.04),C[1]+np.cos(ra)*(RP-.04),2.28,-26):
        S.cilindro(0,-.03,0,.25,.06,'branco',.0,incl=-90,tex=lambda q:[q.pinta((q.face=='topo')&(np.hypot(q.u-.25,q.v-.25)<.20),'branco',tom=.9),q.pinta((q.face=='topo')&(q.risco(.25,.25,.25,.40)),cor=('preto',1)),q.pinta((q.face=='topo')&q.risco(.25,.25,.35,.19),cor=('rosa',2))])
with S.nome('anel'): anel_luz(S,-.72,2.62,5.2,r=.62,teto=TETO)
S.personagem('irisac',PX,PZ)
if __name__=='__main__': salva(sys.argv[1],S.render(sem=('pessoa',) if 'vazia' in sys.argv else ()))      # python -m acervo.lugares.sala_irisac saida.png [vazia]
