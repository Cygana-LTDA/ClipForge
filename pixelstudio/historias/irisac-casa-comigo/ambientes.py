"""Lugares do vídeo do IRISAC: floricultura (bagunçada, à noite e arrumada), terraço à noite, oficina do encanador e a sala com a placa."""
from salas import *
import salas, motor
import desenhos as D
from acervo.lugares.floricultura import cores as _rampas
from acervo.objetos.oficina import cano
def balde(S,x,z,y,tipo,cor,r=.125,h=.24,mat='zinco',larg=.40,alt=.38,n=13,raio=.060,folha='folha',sem=1,nome=None):
    """Balde de lata com flores."""
    S.cilindro(x,y,z,r*.78,h,mat,.02,r2=r,tex=lambda q:(q.pinta((q.face=='lado')&(np.abs(q.v-h*.80)<np.maximum(q.fv*.55,.006)),nivel=-1),q.pinta((q.face=='lado')&(q.v>h-np.maximum(q.fv,.012)),nivel=1)))
    e=salas.moveis._escala(S,x,y,z); f=lambda k:D.ramalhete(e*k,tipo,cor,larg,alt,n,raio,folha,sem); i,m,a=f(1.); S.recorte(i,m,x,y+h-.01,z-.001,a,refaz=f)
def vaso_flor(S,x,z,y,tipo,cor,r=.05,h=.16,mat='cremosa',larg=.22,alt=.20,n=7,raio=.05,sem=1):
    torno(S,x,y,z,[(0,r*.7),(h*.3,r),(h*.7,r*.8),(h,r*.6)],mat); e=salas.moveis._escala(S,x,y,z); f=lambda k:D.ramalhete(e*k,tipo,cor,larg,alt,n,raio,'folha',sem,.05); i,m,a=f(1.); S.recorte(i,m,x,y+h-.01,z-.001,a,refaz=f)
def _fita(e,L,cor,sem=0,larg=.06):
    F=D.Folha(int(.34*e)+4,int(L*e)+3); c=F.w/2; w=max(1.2,larg*e/2); v=F.Y/e; x=c+np.sin(v*9+sem*2)*.035*e*(v/L+.2); m=(np.abs(F.X-x)<w)&(F.Y<L*e); F.tom(m,cor,.62+.22*np.cos(v*9+sem*2)); 
    k=m&(F.Y>L*e-w*1.6)&(np.abs(F.X-x)<(F.Y-(L*e-w*1.6))*.7); F.m&=~k; return F.i,F.m,(c,0)
def fita(S,x,y,z,L,cor,sem=0,larg=.06):
    e=salas.moveis._escala(S,x,y,z); f=lambda k:_fita(e*k,L,cor,sem,larg); i,m,a=f(1.); S.recorte(i,m,x,y,z,a,sombra=False,refaz=f)
def desenho_em(S,fz,x,y,z,sombra=False):
    """Recorte feito por fz(escala em px por metro) -> (img, m, ancora)."""
    e=salas.moveis._escala(S,x,y,z); i,m,a=fz(e); S.recorte(i,m,x,y,z,a,sombra=sombra,refaz=lambda k:fz(e*k))
def _petalas(q,m,cores,passo=.13,dens=.35,s=3,x0=0):
    i,j=np.floor(q.x/passo).astype(int),np.floor(q.z/passo).astype(int); a=motor.acaso_v(i,j,s); u=np.mod(q.x,passo)/passo-.25-.5*motor.acaso_v(i,j,s+1); v=np.mod(q.z,passo)/passo-.25-.5*motor.acaso_v(i,j,s+2); k=m&(a<dens)&((u/.24)**2+(v/.20)**2<1)
    for n,c in enumerate(cores): fx(q,k&(np.floor(a/dens*len(cores)).astype(int)==n),*c)
def _floricultura(noite=False,arrumada=False):
    S=Sala(cx=90,horiz=160,olho=1.6); _rampas(); salas.moveis.rampas(); rosa='rosado' if arrumada else 'salvia'
    S.amb,S.forca=(.13,.22) if noite else (.30,.56); VIT=(-2.02,.92,.62,2.78); POR=(.98,0,1.88,2.28)
    def rodape(q,a,f):
        q.pinta(f&(q.y<1.02),'salvia',soma=.02); q.pinta(f&(q.y<1.02)&(np.mod(a,.22)<np.maximum(q.fu,.012)),nivel=-1); q.pinta(f&(np.abs(q.y-1.03)<np.maximum(q.fv*.8,.03)),cor=('cremosa',4 if not noite else 2)); q.pinta(f&(q.y<.10),'salvia',soma=-.16)
    def fundo(q): rodape(q,q.x,q.face=='frente')
    def lado(q): rodape(q,q.z,(q.face=='dir')|(q.face=='esq')); f=(q.face=='dir')|(q.face=='esq'); q.pinta(f&(q.y>1.06)&(np.mod(q.z,.62)<.05),nivel=1 if not noite else 0)
    def piso(q):
        f=q.face=='topo'; l=.42; i,j=np.floor((q.x+q.z)/l/1.414).astype(int),np.floor((q.x-q.z)/l/1.414).astype(int); q.pinta(f,'cremosa',soma=-.02); q.pinta(f&((i+j)%2==0),'salvia',soma=.10)
        if arrumada: return
        _petalas(q,f&(q.z<5.2),[('rosado',4),('rosado',3),('lona',5),('verde',4)],.15,.26,3)
    S.comodo(esq=-2.35,dir=2.15,fundo=6.4,teto=3.35,frente=.5,vaos_fundo=[VIT,POR],tex_fundo=fundo,tex_esq=lado,tex_dir=lado,tex_piso=piso,tex_teto=lambda q:(q.pinta(q.u>-9,'cremosa',soma=.02),q.pinta(np.mod(q.z,.9)<.13,'clara',soma=.10)),mat='cremosa',mat_piso='cremosa',mat_teto='cremosa')
    S.fecha(frente=-1.4,mat='cremosa',tex_dir=lado,tex_esq=lado); S.livre=dict(x=(-1.9,1.8),y=(.35,3.2),z=(-1.2,5.2))
    # rua ---------------------------------------------------------------------------------------------------------
    k=dict(sombra=False); S.caixa(0,-.12,10.2,16,.12,7.4,'calcada',-.02 if not noite else -.10,tex=lambda q:q.pinta(q.grade(q.x,q.fu,.7)|q.grade(q.z,q.fv,.7),nivel=-1),**k)
    casas=[(-5.2,3.0,3.5,'cremosa','salvia'),(-2.35,2.6,4.3,'rosado','cremosa'),(.25,2.5,3.3,'azulao','cremosa'),(2.75,2.4,4.0,'laranjinha','cremosa'),(5.2,2.5,3.4,'salvia','cremosa')]; rampa('laranjinha','#4A2A24','#8A5238','#C07E50','#DCA270','#ECC296','#F8E0BE')
    for x,w,h,mt,j in casas:
        def t(q,j=j,x=x):
            f=q.face=='frente'
            for a in (.22,.62): 
                for b in (.42,.74): g=f&q.ret(q.w*a,q.h*b,q.w*a+.42,q.h*b+.62); fx(q,g,*((('luz',3) if motor.acaso(x,a,b)>.45 else ('noite',1)) if noite else ('vidro',4))); q.pinta(f&q.moldura(q.w*a-.05,q.h*b-.05,q.w*a+.47,q.h*b+.67,.05),j,tom=.75 if not noite else .3)
            g=f&q.ret(q.w*.40,0,q.w*.40+.6,1.3); fx(q,g,j,2 if not noite else 1)
        S.caixa(x,0,13.4,w,h,.3,mt,.16 if not noite else -.02,tex=t,**k); S.caixa(x,h,13.3,w+.1,.16,.5,j,.1 if not noite else -.05,**k)
    rampa('copa',*(('#0E1A1E','#16282A','#22393A','#30504A','#44685A','#5E8468') if noite else ('#2E4A3A','#44684A','#5E8856','#7EA868','#A2C480','#C8DCA0'))); arvore(S,-1.55,10.4,alt=3.5,copa=.80,semente=4,mat='copa'); arvore(S,2.1,10.9,alt=3.2,copa=.75,semente=7,mat='copa')
    with S.nome('poste'): poste(S,.35,9.4,h=3.3,braco=.4,aceso=noite)
    if noite: S.ceu=cidade(S.cx,150,[(-99,('noite',4)),(20,('noite',3)),(44,('noite',2)),(70,('noite',1))],[('predio',3,40,9)])
    else: S.ceu=cidade(S.cx,150,[(-99,('ceu_dia',5)),(20,('ceu_dia',4)),(44,('ceu_dia',3)),(70,('ceu_dia',2))],[('ceu_dia',3,40,11)],janelas=('ceu_dia',2))
    listra=('rosado','lona')      # toldo da fachada visto de dentro
    with S.nome('toldo'): S.caixa(-.7,2.50,7.02,3.3,.24,.04,'lona',.10 if not noite else -.1,tex=lambda q:q.pinta(np.mod(q.u,.36)<.18,'rosado' if arrumada else 'salvia'),**k); S.caixa(-.7,2.72,6.9,3.3,.04,.5,'lona',.0,**k); S.caixa(1.43,2.40,7.02,1.0,.24,.04,'lona',.10 if not noite else -.1,tex=lambda q:q.pinta(np.mod(q.u,.36)<.18,'rosado' if arrumada else 'salvia'),**k)
    # caixilho da vitrine e porta
    v0,b0,v1,b1=VIT; mx=(v0+v1)/2; wd=v1-v0
    with S.junto():
        for i in range(4): S.caixa(v0+.03+i*(wd-.06)/3,b0,6.46,.06,b1-b0,.10,'salvia',-.1,**k)
        S.caixa(mx,b1-.06,6.46,wd,.06,.10,'salvia',-.1,**k); S.caixa(mx,2.22,6.46,wd,.05,.08,'salvia',-.1,**k); S.caixa(mx,b0,6.46,wd,.07,.10,'salvia',-.1,**k)
    S.caixa(mx,b0-.05,6.33,wd+.14,.06,.24,'clara',.06); reflexos(S,mx,b0+.05,6.50,wd-.1,1.45,passo=1.1,larg=.10,nivel=5 if not noite else 2)
    x0,_,x1,h=POR; px=(x0+x1)/2
    with S.nome('porta',pivo=(x0+.02,0,6.44)):
        def pt(q):
            f=(q.face=='frente')|(q.face=='tras'); q.pinta(f&q.moldura(.09,.09,q.w-.09,.62),nivel=-1)
        with S.junto():
            for a in(-1,1): S.caixa(px+a*.39,0,6.44,.12,2.24,.05,'clara',.04)
            for y,hh in((0,.75),(1.42,.09),(2.12,.12)): S.caixa(px,y,6.44,.66,hh,.05,'clara',.04,tex=pt if y==0 else None)
        S.caixa(px+.30,1.02,6.39,.05,.16,.05,'ambar',.1)
        S.caixa(px-.05,1.55,6.40,.34,.24,.02,'rosado' if arrumada else 'lona',.1,tex=lambda q:fx(q,(q.face=='frente')&(np.abs(q.v-q.h/2)<.03)&(np.abs(q.u-q.w/2)<.11),'lona' if arrumada else 'nogueira',5 if arrumada else 1))
    S.controles['porta']=lambda v:{'porta':dict(giro=-75*v)}
    quadro(S,px,2.50,6.4,w=1.02,h=.40,mat='lousa',moldura='clara',texto='FLORES',cor=('lona',5),alt=.17)
    # degraus de baldes ----------------------------------------------------------------------------------------------
    for n,(z,y) in enumerate(((6.12,.98),(5.72,.66),(5.32,.32))): S.caixa(-.72,0,z,2.75,y,.40,'clara',-.02,tex=lambda q:(q.pinta((q.face=='frente')&(q.v>q.h-np.maximum(q.fv,.03)),nivel=1),q.pinta((q.face=='frente')&(np.mod(q.u,.55)<q.fu),nivel=-1)))
    RO=['rosa','rosa','creme'] if arrumada else ['rosa','creme']
    F0=[('espiga','lilas',.42,.52,15,.05,'eucalipto'),('girassol','amarelo',.42,.46,8,.088,'folha'),('bola','ceu',.44,.40,8,.090,'folha'),('rosa',['rosa','rosa','creme'],.44,.46,13,.066,'eucalipto'),('margarida','creme',.42,.44,13,.060,'folha'),('espiga','rosa',.42,.54,15,.05,'folha')]
    F1=[('margarida','laranja',.42,.34,13,.060,'folha'),('rosa','creme',.42,.36,13,.066,'eucalipto'),('tulipa','rosa',.42,.36,11,.075,'folha'),('espiga','lilas',.38,.44,13,.05,'eucalipto'),('rosa','laranja',.42,.36,12,.066,'folha'),('bola','rosa',.44,.34,8,.088,'eucalipto')]
    F2=[('rosa','rosa',.44,.34,14,.068,'eucalipto'),('tulipa','amarelo',.42,.34,11,.075,'folha'),('margarida','creme',.44,.32,15,.058,'folha'),('bola','lilas',.44,.32,8,.090,'folha'),('rosa',['rosa','creme'],.44,.34,14,.068,'eucalipto'),('girassol','amarelo',.42,.34,8,.085,'folha')]
    if arrumada: F1[0]=('rosa','rosa',.42,.34,13,.066,'eucalipto'); F1[4]=('margarida','rosa',.42,.34,13,.060,'folha'); F2[2]=('tulipa','rosa',.42,.34,11,.075,'folha'); F0[2]=('bola','rosa',.44,.40,8,.090,'folha')
    for n,(z,y,L) in enumerate(((6.12,.98,F0),(5.72,.66,F1),(5.32,.32,F2))):
        for i,(tp,cr,lg,al,nf,rr,fo) in enumerate(L):
            x=-1.86+i*.455+(.0 if arrumada else .05*(D.ac(n,i,'x')-.5)); balde(S,x,z-.02,y,tp,cr,mat=('zinco','rosado','cremosa')[(i+n)%3] if arrumada else ('zinco','salvia','zinco','cremosa')[(i+n)%4],larg=lg,alt=al,n=nf,raio=rr,folha=fo,sem=n*7+i)
    # parede esquerda: prateleiras com vasos e rolos; direita: carretéis de fita -------------------------------------
    for y,cs in ((1.45,('rosado','cremosa','salvia','zinco')),(2.05,('cremosa','salvia','rosado','ambar'))):
        S.caixa(-2.22,y,4.35,.26,.04,1.9,'clara',.05)
        for i in range(4): zz=3.65+i*.46; torno(S,-2.2,y+.04,zz,[(0,.05),(.08,.09),(.17,.08),(.24,.045),(.27,.055)],cs[i],0)
    with S.nome('carreteis'):
        for j,y in enumerate((1.35,1.68,2.01,2.34)):
            S.caixa(2.04,y+.06,4.2,.03,.03,2.6,'clara',.05)
            for i in range(9): c=('rosado','lona','salvia','ambar','azulao','rosado','cremosa')[(i*3+j*2)%7]; S.cilindro(2.03,y-.03,3.05+i*.28,.10,.18,c,.06,incl=-90)
    # vara de fitas e buquês secos sobre o balcão ---------------------------------------------------------------------
    S.cilindro(-.02,2.60,3.45,.018,2.6,'clara',.1,tomba=90) if False else S.caixa(-.02,2.62,3.45,2.7,.035,.035,'clara',.1,sombra=False)
    for a in(-1.2,1.16): S.caixa(a,2.62,3.45,.012,.75,.012,'nogueira',0,sombra=False)
    cores=['rosa','creme','rosa','amarelo','rosa','creme','rosa'] if arrumada else ['folha','creme','rosa','lilas','creme','amarelo','folha']
    for i in range(7):
        x=-1.16+i*.375; L=(.62,.44,.30,.20,.28,.46,.66)[i]*(1 if arrumada else (1.15,.8,1.2,.9,1.,.7,1.1)[i]); 
        with S.nome(f'fita{i}'): S.cilindro(x,2.56,3.45,.075,.09,{'rosa':'rosado','creme':'lona','folha':'salvia','lilas':'azulao','amarelo':'ambar'}[cores[i]],.08,incl=-90,sombra=False); fita(S,x+.03,2.60,3.40,L,cores[i],i)
    for x,z,y in ((-1.0,4.7,2.50),(.95,4.5,2.55)):
        with S.nome('lamp'+('0' if x<0 else '1')): luminaria(S,x,z,y,r=.21,h=.18,mat='rosado' if arrumada else 'salvia',forca=.34 if noite else .16,raio=3.0,fio='nogueira')
    # balcão ------------------------------------------------------------------------------------------------------------
    BH=.95
    def frente(q):
        f=q.face=='frente'; q.pinta(f&(np.mod(q.u,.20)<np.maximum(q.fu,.010)),nivel=-1); q.pinta(f&(q.v>q.h-.05),nivel=-1); q.pinta(f&(q.v<.10),nivel=-1); fx(q,f&(np.abs(q.v-.13)<q.fv*.6),'cremosa',4 if not noite else 2)
    with S.nome('balcao'): S.caixa(-.05,0,3.10,2.70,BH-.05,.56,rosa,.02,tex=frente); S.caixa(-.05,BH-.05,3.08,2.84,.05,.70,'clara',.06,tex=lambda q:q.pinta((q.face=='topo')&(np.mod(q.z,.175)<q.fv),nivel=-1))
    if not arrumada:
        with S.nome('bagunca'):
            # papel desenrolado que cai pela frente, aparas, balde tombado, caixa
            S.cilindro(-1.12,BH+.055,3.16,.055,.62,'papelao',.08,tomba=90) if False else S.caixa(-1.08,BH,3.2,.60,.10,.10,'papelao',.1,giro=8)
            S.caixa(-1.06,.28,2.722,.50,BH-.28,.008,'papelao',.12,tex=lambda q:(q.pinta(np.mod(q.v,.16)<.02,nivel=-1),q.pinta(q.v<.03,nivel=1)))
            papeis(S,.98,3.18,BH,giro=-20,n=4)
            for i in range(9): S.caixa(-.55+i*.15+.05*D.ac(i),BH,2.86+.34*D.ac(i,2),.15,.012,.018,'verde',.15,giro=D.ac(i,3)*180)
            for i in range(10): S.caixa(-.9+i*.2+.08*D.ac(i,5),BH,2.80+.42*D.ac(i,6),.045,.012,.04,('rosado','lona')[i%2],.2,giro=D.ac(i,7)*90)
            if not noite: caixa_papelao(S,1.62,3.55,-14,.55,.42,.42,aberta=True)
            caixa_papelao(S,1.66,4.6,20,.48,.36,.40)
            with S.em(-.30,2.42,.13,24): S.cilindro(0,-.12,0,.105,.25,'zinco',.05,r2=.135,incl=-70,tomba=20)
            desenho_em(S,lambda e:D.ramalhete(e,'margarida','creme',.34,.24,8,.055,'folha',5,.05),-.12,.02,2.30)
        vaso_flor(S,-.98,2.98,BH,'tulipa','rosa',r=.07,h=.18,mat='zinco',larg=.34,alt=.24,n=6,raio=.062,sem=4)
        for i,(x,z) in enumerate(((-.40,2.92),(-.02,2.88),(.38,2.94))):
            with S.nome(f'cel{i}'): desenho_em(S,lambda e,c=('rosa','folha','ceu')[i]:(lambda p:(p[0],p[1],(p[1].shape[1]/2,p[1].shape[0])))(D.celular(c,True,e/63*.46)),x,BH,z)
    else:
        with S.nome('capacho'): tapete(S,-.05,2.1,1.7,.8,'rosado',filete='lona',tom=.05)
        vaso_flor(S,-1.16,3.05,BH,'rosa',['rosa','creme'],r=.08,h=.22,mat='lona',larg=.42,alt=.32,n=11,raio=.062,sem=4)
        for i,c in enumerate(('rosado','lona','salvia')): S.caixa(.86,BH+i*.085 if i<2 else BH+.17,3.22,.52,.08,.08,c,.08)
        S.cilindro(1.20,BH,2.98,.055,.13,'lona',.05); [S.caixa(1.185+i*.02,BH+.13,2.98,.012,.10,.012,('nogueira','rosado','metal')[i],.2,tomba=(i-1)*10) for i in range(3)]
        with S.nome('painel'):
            S.cilindro(-.05,BH,3.10,.11,.025,'lona',.08); S.caixa(-.05,BH+.02,3.12,.03,.10,.03,'metal',.1)
            desenho_em(S,lambda e:(lambda p:(p[0],p[1],(p[1].shape[1]/2,p[1].shape[0])))(D.painel_mini(max(8,int(.235*e)))),-.05,BH+.08,3.08)
        balde(S,1.62,3.9,0,'rosa','rosa',r=.17,h=.34,mat='lona',larg=.6,alt=.5,n=18,raio=.066,folha='eucalipto',sem=9)
        balde(S,-1.85,4.35,0,'bola','rosa',r=.17,h=.34,mat='rosado',larg=.55,alt=.5,n=10,raio=.09,folha='eucalipto',sem=11)
    if not noite: S.lampada(-1.6,2.4,5.4,.18,4.)
    return S
@ambiente('floricultura')
def _(): return _floricultura()
@ambiente('floricultura_noite')
def _(): return _floricultura(noite=True)
@ambiente('floricultura_arrumada')
def _(): return _floricultura(arrumada=True)

# terraço ------------------------------------------------------------------------------------------------------------------
@ambiente('terraco')
def _():
    S=Sala(cx=90,horiz=166,olho=1.55); _rampas(); salas.moveis.rampas(); S.amb,S.forca=.19,.24; k=dict(sombra=False); S.alcance=4.
    rampa('deque','#16101C','#2A1C2A','#432E38','#624646','#86645A','#AC8A74'); rampa('toalha','#3E3450','#6E5E78','#A48E98','#CDB6AE','#EAD8C4','#FCF2DC')
    def piso(q): i=np.floor(q.x/.17).astype(int); q.pinta(q.u>-99,soma=np.array([-.06,0,0,.05])[(motor.acaso_v(i,np.floor((q.z+motor.acaso_v(i)*2)/1.6).astype(int))*4).astype(int)]); q.pinta(q.grade(q.x,q.fu,.17),nivel=-1); q.pinta(np.mod(q.z+motor.acaso_v(i)*2,1.6)<q.fv,nivel=-1)
    S.caixa(0,-.1,2.6,12,.1,9.0,'deque',.10,tex=piso,**k); S.caixa(0,-.1,7.12,12,.42,.16,'predio',.1,**k)
    # guarda-corpo com vidro e jardineiras
    guarda_corpo(S,-5,5,7.0,h=1.08,mat='metal',passo=1.0,y=.2)
    for i,(x,tp,cr) in enumerate(((-2.1,'bola','rosa'),(-1.25,'margarida','creme'),(1.35,'rosa',['rosa','creme']),(2.2,'espiga','lilas'))):
        S.caixa(x,0,6.55,.72,.38,.34,'cremosa',-.04,tex=lambda q:q.pinta((q.face=='frente')&q.moldura(.04,.05,q.w-.04,q.h-.05),nivel=-1)); desenho_em(S,lambda e,tp=tp,cr=cr,i=i:D.ramalhete(e,tp,cr,.80,.42,20,.062,'eucalipto',20+i,.06),x,.36,6.45)
    planta(S,-1.72,4.15,1.5,pote='cremosa',r=.20,h=.40,semente=3); planta_redonda(S,2.0,5.4,alt=1.35,r=.22,h=.40,fr=.11,vaso='rosado')
    # cidade
    cid=cidade(S.cx,172,[(-99,('noite',5)),(12,('noite',4)),(34,('noite',3)),(62,('noite',2)),(96,('noite',1)),(128,('noite',0))],[('predio',5,54,10),('predio',3,38,13),('predio',1,20,15)],janelas=('luz',2),semente=8)
    est=[(int(motor.acaso('e',i)*240),int(motor.acaso('f',i)*92)) for i in range(26)]
    def ceu(xx,yy):
        i=cid(xx,yy); x_=np.mod(xx+40,240)
        for a,b in est: i[(x_==a)&(yy==b)]=motor.PAL[NOMES.index('noite')][5]
        d=np.hypot(xx-138,yy-52); P=motor.PAL[NOMES.index('luz')]; i[d<9.5]=motor.PAL[NOMES.index('noite')][3]; i[d<7.6]=P[4]; i[(d<7.6)&(np.hypot(xx-135,yy-49.5)>7.4)]=P[1]; i[(np.hypot(xx-136,yy-50)<1.5)|(np.hypot(xx-140,yy-54.5)<1.2)]=P[3]; return i
    S.ceu=ceu
    # varal de lâmpadas: três barrigas; lamp0..29 na ordem em que acendem
    for x,z in ((-2.3,6.7),(2.45,6.7),(-2.45,3.2),(2.5,3.4)): S.cilindro(x,0,z,.035,3.45,'metal',-.05)
    FIOS=[((-2.3,3.4,6.7),(2.45,3.4,6.7),.62,10),((-2.45,3.42,3.2),(2.45,3.4,6.7),.50,10),((-2.3,3.4,6.7),(2.5,3.42,3.4),.55,10)]; n=0
    for a,b,s_,q in FIOS:
        a,b=np.array(a),np.array(b); pt=lambda u:a+(b-a)*u-np.array([0,s_*4*u*(1-u),0]); cabo(S,[tuple(pt(u)) for u in np.linspace(0,1,13)],.018,'preto',3)
        for i in range(q):
            x,y,z=pt((i+.5)/q)
            with S.nome(f'lamp{n}'):
                S.cilindro(x,y-.05,z,.022,.05,'preto',.1,**k); S.cilindro(x,y-.155,z,.030,.105,'luz',r2=.045,tex=lambda q:(q.pinta(q.u>-9,cor=('luz',5)),q.pinta((q.face=='lado')&(q.v<.03),cor=('luz',3))),**k)
                if i%3==1: S.lampada(x,y-.2,z,.20,2.7)
            n+=1
    def mesa(x,z,r,nome):
        with S.nome(nome):
            S.cilindro(x,.03,z,.05,.35,'preto'); S.cilindro(x,.30,z,r+.05,.44,'toalha',.02,r2=r,tex=lambda q:(q.pinta((q.face=='lado')&(np.mod(q.u,.17)<.055),nivel=-1),q.pinta((q.face=='lado')&(q.v<.03),nivel=1)))
            S.cilindro(x-.02,.74,z,.045,.025,'ambar',.1); S.cilindro(x-.02,.765,z,.030,.09,'toalha',.3); S.cilindro(x-.02,.86,z,.013,.05,'luz',sombra=False,r2=.004,tex=lambda q:q.pinta(q.u>-9,cor=('luz',4))); S.lampada(x-.02,1.0,z-.05,.30,1.5)
            for a in(-1,1): S.cilindro(x+a*.20,.74,z-.10,.028,.008,'vidro',.2); S.cilindro(x+a*.20,.75,z-.10,.006,.07,'vidro',.3); S.cilindro(x+a*.20,.82,z-.10,.016,.09,'vidro',.25,r2=.034); S.cilindro(x+a*.22,.742,z+.06,.085,.012,'toalha',.25)
    def cadeira_t(x,z,g):
        with S.em(x,z,0,g):
            for a in(-.18,.18):
                for b in(-.17,.17): S.caixa(a,0,b,.03,.44,.03,'nogueira',.08)
            S.caixa(0,.44,0,.42,.05,.40,'rosado',-.02)
            for a in(-.18,.18): S.caixa(a,.49,.18,.03,.46,.03,'nogueira',.08)
            for y in(.62,.76,.90): S.caixa(0,y,.18,.38,.05,.02,'nogueira',.12)
    mesa(.98,5.15,.40,'mesa1'); cadeira_t(.34,5.25,-80); cadeira_t(1.62,5.3,75)
    mesa(1.17,2.55,.42,'mesa2'); cadeira_t(1.17,3.22,0)
    S.livre=dict(x=(-2.2,2.4),y=(.3,4.2),z=(-1.5,5.)); return S

# oficina do encanador --------------------------------------------------------------------------------------------------------
@ambiente('oficina')
def _():
    S=Sala(cx=90,horiz=160,olho=1.58); _rampas(); salas.moveis.rampas(); S.amb,S.forca=.24,.44; k=dict(sombra=False)
    rampa('chaom','#1A1418','#2E2228','#4A3836','#6A5248','#8C705E','#AE927A')
    def par(q,a,f):
        q.pinta(f&(q.y<1.75),'agua',soma=.02); l=.155; j=np.floor(q.y/l); g=f&(q.y<1.75)&(q.grade(q.y,q.fv,l)|(np.mod(a+.155*np.mod(j,2),.31)<q.fu)); q.pinta(g,nivel=-1); q.pinta(f&(q.y<1.75)&(motor.acaso_v(np.floor((a+.155*np.mod(j,2))/.31).astype(int),j.astype(int),4)>.86),soma=.10); q.pinta(f&(np.abs(q.y-1.78)<.035),'cobre',tom=.6); q.pinta(f&(q.y<.12),'agua',soma=-.2)
    def piso(q): q.pinta(q.grade(q.x,q.fu,.5)|q.grade(q.z,q.fv,.5),nivel=-1); q.pinta((motor.acaso_v(np.floor(q.x/.5).astype(int),np.floor(q.z/.5).astype(int),2)>.7),soma=.05)
    S.comodo(esq=-1.9,dir=1.95,fundo=5.3,teto=3.2,tex_fundo=lambda q:par(q,q.x,q.face=='frente'),tex_esq=lambda q:par(q,q.z,q.face=='dir'),tex_dir=lambda q:par(q,q.z,q.face=='esq'),tex_piso=piso,mat='zinco',mat_piso='chaom',mat_teto='lousa',tex_teto=lambda q:q.pinta(np.mod(q.z,.8)<.10,nivel=1))
    S.fecha(frente=-1.4,mat='zinco'); S.livre=dict(x=(-1.6,1.6),y=(.3,3.),z=(-1.2,4.4)); z=5.18
    for pts,l,m in (([(-1.9,2.72,z),(-.62,2.72,z),(-.62,2.05,z),(.30,2.05,z),(.30,2.72,z),(1.95,2.72,z)],.105,'cobre'),([(-1.52,3.2,z-.06),(-1.52,2.28,z-.06),(-1.06,2.28,z-.06),(-1.06,1.30,z-.06),(-.30,1.30,z-.06),(-.30,.0,z-.06)],.09,'cobre'),([(.92,3.2,z-.10),(.92,2.36,z-.10),(1.44,2.36,z-.10),(1.44,1.35,z-.10)],.085,'cobre'),([(.02,3.2,z-.12),(.02,1.72,z-.12),(.62,1.72,z-.12),(.62,1.36,z-.12)],.07,'zinco'),([(-1.80,1.95,3.3),(-1.80,1.95,5.1)],.09,'cobre'),([(1.86,2.3,2.6),(1.86,2.3,5.1)],.09,'cobre')): cano(S,pts,l,m)
    # registros e manômetro
    for x,y,zz,c in((-1.06,1.80,z-.16,'rosado'),(.30,2.40,z-.10,'azulao'),(1.44,1.85,z-.2,'rosado')):
        def roda(q,r=.13): d=np.hypot(q.u-r,q.v-r); a=np.arctan2(q.v-r,q.u-r); f=q.face=='topo'; q.pinta(f&(d<r*.72)&(d>r*.30)&(np.mod(a,np.pi/2)>.42),cor=('lousa',1)); q.pinta(f&(d<r*.25),cor=('ambar',4))
        S.cilindro(x,y,zz,.13,.05,c,.12,incl=-90,tex=roda)
    def man(q,r=.17): d=np.hypot(q.u-r,q.v-r); f=q.face=='topo'; fx(q,f&(d<r*.8),'papel',5); fx(q,f&(np.abs(d-r*.62)<.012)&(q.v>r),'rosado',3); fx(q,f&q.risco(r,r,r+.07,r+.08),'preto',1)
    S.cilindro(-.30,2.05,z-.05,.17,.07,'ambar',.05,incl=-90,tex=man)
    # pia velha com torneira que pinga
    with S.nome('pia'):
        S.caixa(1.12,.62,4.92,.92,.30,.52,'cremosa',.05,tex=lambda q:(fx(q,(q.face=='topo')&q.ret(.07,.07,q.w-.07,q.h-.12),'agua',1),q.pinta((q.face=='frente')&(q.v<.05),nivel=-1),q.pinta((q.face=='frente')&(np.abs(q.u-q.w*.7-.04*np.sin(q.v*20))<.012)&(q.v>.08),'cobre',tom=.5))); S.caixa(1.12,.92,5.14,.92,.36,.08,'cremosa',.03)
        S.cilindro(1.12,.0,4.98,.05,.62,'cobre',.1); S.caixa(.80,0,4.8,.05,.62,.05,'zinco'); S.caixa(1.45,0,4.8,.05,.62,.05,'zinco')
        S.caixa(1.12,1.16,4.98,.05,.05,.26,'ambar',.15); S.caixa(1.12,1.08,4.86,.05,.10,.05,'ambar',.1); [S.cilindro(1.12+a*.17,1.16,5.04,.045,.05,'rosado' if a>0 else 'azulao',.1) for a in(-1,1)]
    # bancada à esquerda, com torno, canos cortados e caixa de ferramentas
    with S.nome('bancada'):
        S.caixa(-1.30,.80,4.35,1.15,.09,1.5,'clara',.0,tex=lambda q:q.pinta((q.face=='topo')&(np.mod(q.x,.23)<q.fu),nivel=-1)); [S.caixa(-1.30+a*.5,0,4.35+b*.65,.10,.80,.10,'clara',-.08) for a in(-1,1) for b in(-1,1)]; S.caixa(-1.30,.22,4.35,1.05,.05,1.4,'clara',-.1)
        caixa_ferramentas(S,-1.38,4.75,12,.89,'rosado'); [S.cilindro(-1.05+i*.13,.89,4.95-.05*i,.045,.28+.1*i,'cobre',.05*i) for i in range(3)]
        S.caixa(-.88,.89,3.86,.16,.12,.14,'azulao',.05); S.caixa(-.88,1.01,3.80,.20,.08,.06,'azulao',.12); S.caixa(-.88,1.01,3.92,.20,.08,.06,'azulao',.05); S.caixa(-.88,.94,3.72,.03,.03,.18,'metal',.2)
        caixa_papelao(S,-1.45,4.4,8,.40,.26,.36,y=.27); balde(S,-1.02,4.7,.27,'bola','ceu',larg=.01,alt=.01,n=1,raio=.001) if False else S.cilindro(-1.02,.27,4.3,.10,.26,'zinco',.05,r2=.13)
    # painel de ferramentas na parede
    def fer(q):
        f=q.face=='frente'
        for i,(h_,c) in enumerate(((.34,'metal'),(.28,'metal'),(.36,'rosado'),(.24,'metal'),(.30,'azulao'))): x=.10+i*.135; q.pinta(f&(np.abs(q.u-x)<.018)&(q.v>.42-h_)&(q.v<.42),cor=(c,4)); q.pinta(f&(np.hypot(q.u-x,q.v-.42)<.038),cor=(c,3)); q.pinta(f&(np.hypot(q.u-x,q.v-.445)<.018),cor=('lousa',1))
    with S.nome('ferramentas'): S.caixa(-.70+.0,.0,5.29,.01,.01,.01,'lousa'); quadro(S,1.42,1.95,5.3,w=.01,h=.01) if False else None
    S.caixa(-1.42,1.42,5.26,.74,.52,.05,'clara',-.12,tex=fer)
    prateleira(S,.62,2.92,5.3,w=.0001) if False else None
    with S.em(1.95,3.9,1.3,90): S.caixa(0,0,-.12,1.5,.04,.24,'clara',.05); [S.cilindro(-.6+i*.24,.04,-.12,.075,.16+.05*(i%2),('cobre','zinco','azulao','cobre','rosado','zinco')[i],.05) for i in range(6)]
    caixa_papelao(S,1.55,3.6,-16,.52,.40,.42,aberta=True); [S.cilindro(1.46+i*.08,.10,3.6+.05*i,.035,.75+.12*i,'cobre',.05*i,tomba=-8+i*5) for i in range(3)]
    S.cilindro(-.45,0,2.35,.15,.30,'azulao',.08,r2=.19); S.cilindro(-.45,.29,2.35,.17,.01,'agua',.2)
    with S.nome('lamp'): luminaria(S,.10,3.5,2.42,r=.27,h=.20,mat='agua',forca=.40,raio=3.2)
    S.lampada(-1.2,2.0,4.6,.20,2.2); return S

# sala do IRISAC com a placa e o convite ------------------------------------------------------------------------------------------
@ambiente('irisac_placa')
def _():
    S=salas.AMBIENTES['irisac'](); x,z=.40,6.22
    placa_marca(S,x,1.90,z,'irisac',0,larg=1.5,mat='rosado',cor=('papel',5),moldura='papel')
    with S.nome('convite'):
        def conv(e): i,m=D.convite(max(12,int(.60*e)),max(9,int(.44*e))); return i,m,(m.shape[1]/2,m.shape[0]/2)
        desenho_em(S,conv,x-.72,1.51,z-.12)
    return S
