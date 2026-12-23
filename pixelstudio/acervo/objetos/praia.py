"""Coisas de praia: coqueiro, moita, quiosque de coco, guarda-sol, espreguiçadeira, isopor, prancha, castelo de areia e o caminhão que despeja.
As cores mudam com a hora: cores('sol') ou cores('tarde'), uma vez, antes da primeira peça (o lugar `praia` já faz isso).
Boia, coco, chinelos, bolsa e placas de tábua estão em volume.py e avisos.py; a montanha de cocos, em cocos.py."""
import numpy as np
import motor
from motor import NOMES,Tela,acaso,acaso_v,rampa,vazar
from moveis import _roda,fx
from acervo.objetos.letras import letra_tela
FICHAS=[
 {'id':'coqueiro','resumo':'coqueiro com quatro desenhos de vento: o estado mostra um por vez','canal':'livre','cores':'praia.cores'},
 {'id':'moita','resumo':'capim de restinga','canal':'livre','cores':'praia.cores'},
 {'id':'quiosque','resumo':'quiosque redondo de palha, com visor e placa de texto livre','canal':'livre','cores':'praia.cores'},
 {'id':'guarda_sol','nome':'guarda-sol','resumo':'guarda-sol de gomos, fincado na areia','canal':'livre','cores':'praia.cores'},
 {'id':'espreguicadeira','nome':'espreguiçadeira','resumo':'cadeira de praia listrada, reclinada','canal':'livre','cores':'praia.cores'},
 {'id':'isopor','resumo':'caixa de isopor com tampa','canal':'livre','cores':'praia.cores'},
 {'id':'prancha','resumo':'prancha de surfe fincada na areia','canal':'livre','cores':'praia.cores'},
 {'id':'castelo','nome':'castelo de areia','resumo':'castelo de areia com bandeira, balde e pá','canal':'livre','cores':'praia.cores'},
 {'id':'basculante','nome':'caminhão basculante','resumo':'caminhão de caçamba erguida, despejando para a direita','canal':'livre','cores':'praia.cores'},
]
EXEMPLOS={
 'coqueiro':{'args':[0,4.8],'kw':{'alt':3.4}},
 'moita':{'args':[0,3]},
 'quiosque':{'args':[0,4.5],'kw':{'visor':'COCO 1,00','placa':'COCO|GELADO'}},
 'guarda_sol':{'args':[0,4]},
 'espreguicadeira':{'args':[0,3],'kw':{'giro':-24}},
 'isopor':{'args':[0,3]},
 'prancha':{'args':[0,3]},
 'castelo':{'args':[0,3]},
 'basculante':{'args':[0,5]},
}
k0=dict(sombra=False)
TEMPO={
 'sol':dict(amb=.36,forca=.56,chave=(-.62,.66,-.42),costa=9.6,luz=None,
  areia=('#8C6858','#B78C68','#D8B07E','#ECCF9C','#F7E4BA','#FFF5DA'),molhada=('#6E5650','#8E7160','#A98C74','#C2A68A','#D6C0A4','#ECDDC4'),mar=('#1D6C86','#2A8A9C','#47AAB0','#78C8C0','#B2E4D6','#F6FCF2'),
  ceu=('#4A9AC4','#6CB6D2','#93CEDC','#BCE1E2','#DBEFE4','#F2F8EA'),nuvem=('#8FB6C8','#B4D0D8','#D3E3E2','#EAF1E8','#F8FAF0','#FFFFFA'),morro=('#3E7C82','#57969A','#74ACAC','#93C0BA','#B4D4C8','#D6E8D8'),
  verde=('#17382F','#22573D','#3A7D48','#62A352','#9BC463','#D6E48E'),palha=('#5A4030','#85623F','#AD8650','#CDA866','#E3C788','#F6E6B6'),tinta=('#12444C','#1B6068','#2A8084','#4FA19C','#86C2B4','#C8E6D2'),pau=('#2E2226','#4E3A34','#745646','#987458','#BA9670','#DCBE92'),pano=('#7A7078','#A69A98','#CBBFB2','#E6DBC6','#F6EEDA','#FFFBEE'),milho=('#6A4A20','#9C722A','#CC9C3A','#E8BE56','#F6DA84','#FFF0B8')),
 'tarde':dict(amb=.40,forca=.52,chave=(-.14,.42,.88),costa=6.7,luz=(1.,.93,.84),
  areia=('#6E4E58','#97705F','#C39A74','#E6BF8C','#F6DAA8','#FFEFCA'),molhada=('#5C4856','#7C6266','#A08474','#C8A886','#E8CC9E','#FFE8BC'),mar=('#4B7486','#6A9296','#97B0A4','#CDC8A6','#F4DCA8','#FFF4D2'),
  ceu=('#8E88A8','#B498A6','#D8AC9E','#F0C294','#FAD89C','#FFECB8'),nuvem=('#B08C9C','#CDA29C','#E6BC9E','#F6D4A6','#FFE8BE','#FFF6DC'),morro=('#6C6880','#847A8C','#A08E94','#BCA49C','#D4B8A2','#E8CCA8'),
  verde=('#22303A','#2F4644','#4A6248','#72804E','#A89C5A','#E4CC80'),palha=('#4A3438','#6E4E44','#98704E','#C0945E','#E2BA78','#FCE0A2'),tinta=('#1C3E4C','#28545C','#3C6E70','#648C84','#A0B096','#E0D8AA'),pau=('#2C2028','#48343A','#6A4E48','#8E6C56','#B8926A','#E6C08A'),pano=('#6E6270','#94848A','#B8A69C','#D8C6AE','#F2E0BE','#FFF4D6'),milho=('#5E4030','#8C6434','#BC8C40','#DCB056','#F2D07C','#FFECB0'))}
def cores(hora='sol'):
    """As cores da praia: 'sol' (dia claro) ou 'tarde' (dourada)."""
    for n in ('areia','molhada','mar','ceu','nuvem','morro','verde','palha','tinta','pau','pano','milho'): rampa('pr_'+n,*TEMPO[hora][n])
def nuvem(w,h,sem):
    """Nuvem de base reta, com barriga em sombra e topo claro. w e h em pixels."""
    n=np.zeros((h+2,w+2),bool); yy,xx=np.mgrid[0:h+2,0:w+2]+.5; im=np.zeros((h+2,w+2,3),np.float32); P=motor.PAL[NOMES.index('pr_nuvem')]; B=[]
    m=max(5,w//9)
    for i in range(m):
        u=(i+.5)/m; r=h*(.20+.34*np.sin(np.pi*u)**.8*(.72+.5*acaso(sem,i,'r'))); B.append((1+w*(.08+.84*u),h-r*.9-(h-2.2*r)*.62*np.sin(np.pi*u)*acaso(sem,i,'y'),r))
    for x,y,r in B: n|=(np.hypot(xx-x,yy-y)<r)
    n|=(yy>h*.80)&(np.abs(xx-w/2-1)<w*.44); n&=yy<h+.6; nv=np.full(n.shape,3)
    for x,y,r in sorted(B,key=lambda b:b[1]): d=np.hypot(xx-x,yy-y); k=d<r; s_=((xx-x)*-.45+(yy-y)*-.89)/r; nv[k]=np.where(s_>.30,5,np.where(s_>-.28,4,3))[k]
    nv[yy>h*.74]=np.minimum(nv,3)[yy>h*.74]; nv[yy>h*.90]=2
    im[n]=P[nv][n]; return im,n
def _folha_palma(t,x0,y0,L,a,cai,cam,esp=1.,mat='pr_verde'):
    """Uma folha de coqueiro: a nervura em arco e os folíolos pendurados nela."""
    N=max(10,int(L*1.75)); xs,ys=[],[]
    for i in range(N+1): u=i/N; xs.append(x0+np.cos(a)*L*u*(1-.10*u*u)); ys.append(y0-np.sin(a)*L*u+cai*L*u*u)
    lado=1 if np.cos(a)>=0 else -1; base=(1,2,3)[cam]
    for baixo in (1,0):
        for i in range(1,N):
            u=i/N; l=L*(.30 if baixo else .20)*np.sin(np.pi*min(1,u**.62*.94+.05))*esp*(1 if i%6>1 else .80)
            tx,ty=xs[i]-xs[i-1],ys[i]-ys[i-1]; n=max(np.hypot(tx,ty),1e-6); tx,ty=tx/n,ty/n
            nx,ny=(-ty*lado,tx*lado); vx,vy=(tx*.62+nx*.62,ty*.62+ny*.62+.55) if baixo else (tx*.78-nx*.50,ty*.78-ny*.50+.10); q=max(np.hypot(vx,vy),1e-6); vx,vy=vx/q,vy/q
            nv=(base-1 if i%7==0 else base) if baixo else (base+1-(1 if i%7==0 else 0))
            for k in range(int(l)+1): t.ponto(xs[i]+vx*k,ys[i]+vy*k+k*k*.012*baixo,mat,max(0,nv-(1 if baixo and k>l*.72 and l>5 else 0)))
    for i in range(N): t.ponto(xs[i],ys[i],mat,min(5,base+2 if cam else base+1)); (t.ponto(xs[i],ys[i]+1,mat,base) if L>60 and i<N*.6 else None)
FOLHAS=[(2.90,1.0,.52,0),(.25,1.0,.50,0),(1.95,.86,.34,0),(1.15,.90,.40,0),(3.35,.92,.34,1),(-.20,.90,.30,1),(2.45,1.04,.62,1),(.72,1.06,.64,1),(1.58,.70,.26,1),(3.75,.62,.18,2),(-.62,.62,.16,2),(2.72,.80,.66,2),(.46,.82,.68,2)]
def _coqueiro(e,fase,alt,curva,comp,sem,cocos=True):
    L=alt*e; F=comp*e; w=int(abs(curva)*e+2*F*1.18)+10; h=int(L+F*.95)+8; t=Tela(w,h); xb=(F*1.18+5)+(abs(curva)*e if curva<0 else 0); yb=h-2; xt,yt=xb+curva*e,yb-L; n=int(L)
    for j in range(n+1):
        u=j/max(n,1); x=xb+(xt-xb)*(1.55*u*u-.55*u*u*u); y=yb-j; g=max(1.,e*(.105-.045*u+.075*max(0,1-u*9)))
        a,b=int(round(x-g)),int(round(x+g)); anel=(j%max(3,int(.13*e)))==0
        for c in range(a,b+1): v=(c-a)/max(b-a,1); t.ponto(c,y,'pr_pau',max(0,(4 if v<.30 else 3 if v<.70 else 2)-(1 if anel else 0)))
    for i,(a,l,cai,cam) in sorted(enumerate(FOLHAS),key=lambda q:q[1][3]):
        s_=np.sin(fase*np.pi/2+i*.9); _folha_palma(t,xt,yt,F*l*(.94+.12*acaso(sem,i)),a+.045*s_,cai+.030*s_,cam)
        if cam==1 and cocos and i==8:
            for dx,dy in ((-.13,.10),(.10,.14),(-.01,.20)):
                r=max(1.6,.105*e); yy,xx=np.mgrid[0:t.h,0:t.w]+.5; d=np.hypot(xx-xt-dx*e,yy-yt-dy*e); m=d<r; P=motor.PAL[NOMES.index('pr_verde')]; t.img[m]=P[2]; k=m&(np.hypot(xx-xt-dx*e+r*.3,yy-yt-dy*e+r*.35)<r*.62); t.img[k]=P[4]; t.m|=m
    return t.img,t.m,(xb,yb)
def coqueiro(S,x,z,alt=4.6,curva=.7,comp=1.7,sem=1,grupo='coq'):
    """Coqueiro com quatro desenhos de vento: o estado vida mostra um por vez."""
    e=S.f/z
    for k in range(4):
        with S.nome(f'{grupo}{k}'): i,m,a=_coqueiro(e,k,alt,curva,comp,sem); S.recorte(i,m,x,0,z,a,sombra=k==0,refaz=lambda q,k=k:_coqueiro(e*q,k,alt,curva,comp,sem))
def _moita(e,larg,alt,sem):
    """Capim de restinga: tufos de lâminas curvas."""
    w,h=int(larg*e)+8,int(alt*e*1.15)+4; t=Tela(w,h); n=int(larg*e*.75)
    for i in range(n):
        u=acaso(sem,i); x=4+u*(w-8); l=alt*e*(.45+.6*acaso(sem,i,'l'))*(.55+.45*np.sin(np.pi*u)); d=(acaso(sem,i,'d')*2-1)*.55+(u-.5)*.7; nv=(1,2,3,4)[int(i/n*4)]; b=e*(.02+.11*(1-i/n)+.05*acaso(sem,i,'b'))
        for k in range(int(l)+1): v=k/max(l,1); t.ponto(x+d*l*v*v,h-2-b-l*v*(1-.12*v*abs(d)),'pr_verde',nv if v<.8 else min(5,nv+1))
    return t.img,t.m,(w/2,h-2)
def moita(S,x,z,larg=1.2,alt=.5,sem=1): e=S.f/z; i,m,a=_moita(e,larg,alt,sem); S.recorte(i,m,x,0,z,a,refaz=lambda q:_moita(e*q,larg,alt,sem))
QB=1.02      # altura do balcão
def quiosque(S,x,z,visor='COCO 1,00',placa='COCO|GELADO'):
    """Quiosque redondo de palha. Grupos: visor dict(texto=), placa dict(texto='A|B'), cocos_quiosque, quiosque."""
    R=1.02
    with S.nome('quiosque'),S.em(x,z):
        def ripas(q): an=np.degrees(np.arctan2(q.x-x,-(q.z-z))); i=np.floor(an/11.).astype(int); q.pinta(np.mod(an,11.)<np.degrees(np.maximum(q.fu,.008)/R),nivel=-1); q.pinta(acaso_v(i,3)>.72,nivel=-1); q.pinta((q.v<.10),nivel=-1); q.pinta((q.v>.80)&(q.v<.80+np.maximum(q.fv,.02)),nivel=1)
        for a in (-128,-48,48,128): r=np.radians(a); S.cilindro(np.sin(r)*(R-.10),0,-np.cos(r)*(R-.10),.05,2.62,'pr_pau',.06,tex=lambda q:q.pinta((q.face=='lado')&(np.mod(q.v,.42)<np.maximum(q.fv,.02)),nivel=-1))
        S.cilindro(0,0,0,R,QB-.07,'pr_tinta',.05,arco=(-118,118),aberto=('topo','base'),tex=ripas)
        with S.junto(): S.cilindro(0,QB-.07,0,R+.09,.07,'pr_pau',.12,arco=(-122,122),furo=R-.30); S.cilindro(0,QB-.07,0,R-.30,.07,'pr_pau',-.05,arco=(-122,122),aberto=('topo','base'))
        S.cilindro(0,0,0,R-.12,1.55,'pr_tinta',-.20,arco=(118,180),aberto=('topo','base'),tex=lambda q:q.pinta(q.u>-9,cor=('pr_tinta',1))); S.cilindro(0,0,0,R-.12,1.55,'pr_tinta',-.20,arco=(-180,-118),aberto=('topo','base'),tex=lambda q:q.pinta(q.u>-9,cor=('pr_tinta',1)))
        # palha em duas saias, com a barra desfiada
        def palha(q,s=1):
            an=np.arctan2(q.x-x,-(q.z-z)); i=np.floor(an*34).astype(int); b=acaso_v(i,s); q.pinta(~q.dentro&(b>.70),nivel=-1); q.pinta(~q.dentro&(b<.16),nivel=1); v=q.v/q.h; q.pinta(~q.dentro&(np.abs(np.mod(v+.10*b,.34)-.02)<np.maximum(q.fv/q.h*.6,.02)),nivel=-1); q.pinta(q.dentro,cor=('pr_palha',0))
        for y0,h,r0,r1,s in ((2.42,.74,1.52,.74,1),(2.98,.86,.96,.05,2)):
            p=S.cilindro(0,y0,0,r0,h,'pr_palha',.05,r2=r1,aberto=('base','topo'),tex=lambda q,s=s:palha(q,s)); vazar(p,lambda P,y0=y0,s=s:P[:,1]<y0+.15*acaso_v(np.floor(np.arctan2(P[:,0]-x,-(P[:,2]-z))*26).astype(int),s+5))
        S.cilindro(0,3.80,0,.10,.16,'pr_palha',.0,r2=.03)
        # dentro: isopor, garrafas, canudos, pano
        S.caixa(-.42,.0,.35,.62,1.12,.44,'pr_pano',-.10); S.caixa(.38,1.10,.72,.80,.04,.22,'pr_pau',.05)
        for i in range(5): S.cilindro(.08+i*.15,1.14,.72,.045,.24+.05*(i%2),('pr_tinta','pr_milho','pr_pano','pr_tinta','pr_milho')[i],.05,r2=.025)
        S.cilindro(.58,QB,-.74,.045,.13,'pr_pano',.06); [S.caixa(.565+i*.014,QB+.12,-.74,.010,.13,.010,('pr_tinta','pr_milho','pr_pano')[i],.25,tomba=(i-1)*11,**k0) for i in range(3)]
        S.caixa(-.08,QB,-.86,.42,.022,.24,'pr_pau',.20)      # tábua de cortar coco
    with S.nome('cocos_quiosque'):
        for dx,dy,dz in ((-.62,1.92,-.86),(-.50,1.80,-.90),(-.70,1.76,-.84),(-.57,1.66,-.88)): _coco_verde(S,x+dx,dy,z+dz)
        S.caixa(x-.60,2.0,z-.86,.012,.50,.012,'pr_pau',.1,**k0)
    def tela_(q):
        f=q.face=='frente'; fx(q,f,'preto',0); fx(q,f&q.moldura(0,0,q.w,q.h,.03),'pr_tinta',2); letra_tela(q,f,[q.est.get('texto',visor)],('ambar',4),1.13,.24)
    with S.nome('visor'): S.caixa(x-.08,2.06,z-R-.05,1.22,.31,.07,'preto',tex=tela_,**k0); [S.caixa(x-.08+a*.50,2.36,z-R-.03,.02,.16,.02,'pr_pau',**k0) for a in (-1,1)]
    def tabua(q):
        f=q.face=='frente'; fx(q,f,'pr_pano',4); fx(q,f&(np.abs(q.v-q.h/2)<np.maximum(q.fv*.6,.01)),'pr_pano',3); fx(q,f&q.moldura(0,0,q.w,q.h,.03),'pr_tinta',2); letra_tela(q,f,q.est.get('texto',placa).split('|'),('pr_tinta',1),1.12,.48)
    with S.nome('placa'): S.caixa(x-.09,2.47,z-1.36,1.22,.58,.05,'pr_pano',tex=tabua,incl=0,**k0); [S.caixa(x-.09+a*.48,2.40,z-1.33,.05,.76,.04,'pr_pau',.1,**k0) for a in (-1,1)]
def _coco_verde(S,x,y,z,r=.105):
    S.cilindro(x,y-r,z,r*.62,r*.55,'pr_verde',.02,r2=r); S.cilindro(x,y-r*.45,z,r,r*.75,'pr_verde',.10); S.cilindro(x,y+r*.30,z,r,r*.55,'pr_verde',.16,r2=r*.45); S.cilindro(x,y+r*.85,z,r*.16,r*.2,'pr_pau',.1)
def guarda_sol(S,x,z,h=2.35,r=1.20,tomba=9,cores=('pr_tinta','pr_pano'),gomos=10):
    with S.nome('guarda_sol'),S.em(x,z,0,0,0,tomba):
        S.cilindro(0,-.1,0,.028,h+.02,'pr_pano',.0)
        def lona(q):
            an=q.u/np.maximum(q.w,1e-6)*gomos; m=np.floor(an).astype(int)%2==0; q.pinta(m,cores[0]); q.pinta(~m,cores[1]); q.pinta(np.mod(an,1)<np.maximum(q.fu/np.maximum(q.w,1e-6)*gomos,.03),nivel=-1); q.pinta(q.dentro,nivel=-1)
        with S.junto(): S.cilindro(0,h-.42,0,r,.26,cores[0],.08,r2=r*.62,aberto=('base','topo'),tex=lona); S.cilindro(0,h-.16,0,r*.62,.18,cores[0],.12,r2=.03,aberto=('base',),tex=lona)
        p=S.cilindro(0,h-.56,0,r,.14,cores[0],-.02,aberto=('base','topo'),tex=lona,**k0); R_,t_=S._pil[-1]; vazar(p,lambda P:(lambda l:l[:,1]<h-.42-.13*np.abs(np.sin((np.arctan2(l[:,0],-l[:,2])+np.pi)/(2*np.pi)*gomos*np.pi)))((P-t_)@R_))
        S.cilindro(0,h+.01,0,.035,.08,cores[1],.1)
def espreguicadeira(S,x,z,giro=0):
    with S.nome('cadeira'),S.em(x,z,0,giro):
        for a in (-.27,.27): S.caixa(a,.24,-.30,.045,.045,1.15,'pr_pau',.10); S.caixa(a,0,-.78,.045,.26,.045,'pr_pau',.05); S.caixa(a,0,.18,.045,.26,.045,'pr_pau',.05); S.caixa(a,.27,.42,.045,.72,.045,'pr_pau',.10,incl=34)
        listra=lambda q:q.pinta(np.mod(q.u,.17)<.075,'pr_tinta'); S.caixa(0,.27,-.30,.50,.025,1.05,'pr_pano',.02,tex=listra); S.caixa(0,.29,.40,.50,.70,.025,'pr_pano',.04,incl=34,tex=listra)
def castelo(S,x,z):
    with S.nome('castelo'),S.em(x,z,0,-18):
        S.caixa(0,0,0,.52,.16,.42,'pr_areia',-.10)
        for a,b,h in ((-.20,-.15,.30),(.20,-.15,.26),(.20,.15,.32),(-.20,.15,.28),(0,.02,.46)): S.cilindro(a,.02,b,.075,h,'pr_areia',-.12,r2=.062); S.cilindro(a,.02+h,b,.085,.045,'pr_areia',-.06)
        S.caixa(0,0,-.215,.09,.12,.012,'pr_areia',-.4,**k0); S.caixa(0,.52,.02,.010,.20,.010,'pr_pau',.0,**k0); S.caixa(.055,.65,.02,.10,.065,.008,'pr_tinta',.1,**k0)
    S.cilindro(x+.46,0,z-.16,.075,.15,'pr_milho',.05,r2=.10,aberto=('topo',)); S.caixa(x+.42,.02,z-.42,.05,.02,.26,'pr_tinta',.12,giro=38)
def prancha(S,x,z,tomba=-9):
    """Prancha fincada na areia."""
    def f(e):
        h,w=int(1.95*e),int(.50*e)+4; t=Tela(w,h+2); yy,xx=np.mgrid[0:h+2,0:w]+.5; v=yy/h; b=(w/2-2)*np.clip(np.sin(np.pi*np.clip(v*.80+.06,0,1))**.62,0,1); m=(np.abs(xx-w/2)<b)&(yy<h); P=motor.PAL[NOMES.index('pr_pano')]; Q=motor.PAL[NOMES.index('pr_tinta')]; Y=motor.PAL[NOMES.index('pr_milho')]
        t.img[m]=P[4]; k=m&((xx-w/2)>b*.45); t.img[k]=P[3]; k=m&(np.abs(v-.40)<.07); t.img[k]=Q[3]; k=m&(np.abs(v-.51)<.022); t.img[k]=Y[3]; k=m&(np.abs(xx-w/2)<.6); t.img[k]=P[2]; k=m&((xx-w/2)<-b+1.3); t.img[k]=P[5]; t.m|=m; return t.img,t.m,(w/2,h-1)
    e=S.f/z; i,m,a=f(e)
    with S.nome('prancha'): S.recorte(i,m,x,-.10,z,a,refaz=lambda q:f(e*q))
def isopor(S,x,z,giro=10):
    with S.nome('isopor'): S.caixa(x,0,z,.46,.30,.32,'pr_pano',.0,giro=giro); S.caixa(x,.30,z,.50,.06,.36,'pr_tinta',.10,giro=giro); S.caixa(x,.36,z,.20,.03,.04,'pr_pano',.0,giro=giro)
def basculante(S,x,z,k=.62):
    """Caminhão de caçamba erguida, despejando para a direita."""
    with S.nome('basculante'),S.em(x,z,0,0):
        S.caixa(.2*k,.62*k,0,5.0*k,.22*k,1.2*k,'pr_pau',-.2)
        def cab(q): f=q.face=='frente'; fx(q,f&(q.u>.18*k)&(q.u<.95*k)&(q.v>1.05*k)&(q.v<1.75*k),'pr_ceu',4)
        S.caixa(-1.85*k,.62*k,0,1.35*k,2.05*k,2.0*k,'pr_milho',.0,tex=cab); S.caixa(-2.5*k,.5*k,0,.16*k,.35*k,1.9*k,'pr_pau',.1)
        for a in (-1.9,.9,1.9): _roda(S,a*k,-.95*k,.46*k,.28*k)
    with S.nome('cacamba'),S.em(x+.55*k,z,1.15*k,0,0,24):
        S.caixa(0,0,0,3.5*k,1.25*k,2.0*k,'pr_tinta',.05,tex=lambda q:q.pinta((q.face=='frente')&(np.mod(q.u,.55*k)<np.maximum(q.fu,.05)),nivel=-1))
