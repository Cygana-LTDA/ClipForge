"""Floricultura de bairro, com vitrine, porta e a rua do outro lado. Lugares: floricultura (dia, bagunçada), floricultura_noite e
floricultura_arrumada (rosa, limpa). Controle: porta 0..1. Grupos: balcao, bagunca, cel0..2 (celulares tocando), lamp0, lamp1, carreteis, fita0..6, capacho,
toldo, poste. cores() cria as cores que os baldes e vasos de flores.py usam."""
import motor
from salas import *
from motor import cidade
from acervo.objetos import flores as D
from acervo.objetos.flores import balde,vaso_flor,fita,desenho_em
FICHAS=[
 {'id': 'floricultura', 'resumo': 'floricultura de dia, bagunçada, com celulares tocando', 'canal': 'livre'},
 {'id': 'floricultura_noite', 'resumo': 'a floricultura à noite, rua apagada', 'canal': 'livre'},
 {'id': 'floricultura_arrumada', 'resumo': 'a floricultura limpa, toda em rosa', 'canal': 'livre'},
]

def cores():
    rampa('salvia','#22302C','#3A5048','#587263','#7D9680','#A3B79A','#CBD6B8'); rampa('clara','#3A2820','#6B4C38','#9C7452','#C39A70','#DDBB8E','#F0D9B0')
    rampa('cremosa','#5A4C4A','#8C7A70','#B9A690','#D9C9AC','#EDE1C6','#FAF3E0'); rampa('rosado','#33122A','#66203F','#A02F4C','#DA4A61','#EA7580','#F6A9A2')
    rampa('lousa','#10181A','#1A2826','#263A35','#38504A','#577066','#8CA396'); rampa('agua','#0E2A30','#184248','#286264','#438682','#6FAEA2','#A8D2C0')
    rampa('cobre','#2A1016','#5A2620','#96492E','#C8703F','#E69C62','#F8CB96'); rampa('lona','#4A3C40','#83706A','#B9A48A','#D8C7A2','#EFE0C0','#FFF6E0')
    rampa('zinco','#2A3238','#48545A','#6E7C7E','#95A29E','#BAC4BA','#DEE2D2')
    rampa('noite','#0E1024','#161A36','#212549','#33325E','#4C4371','#6E5A80'); rampa('predio','#0B0C1A','#12132A','#1B1B38','#282546','#3A3254','#54466A')
def _petalas(q,m,cores,passo=.13,dens=.35,s=3,x0=0):
    i,j=np.floor(q.x/passo).astype(int),np.floor(q.z/passo).astype(int); a=motor.acaso_v(i,j,s); u=np.mod(q.x,passo)/passo-.25-.5*motor.acaso_v(i,j,s+1); v=np.mod(q.z,passo)/passo-.25-.5*motor.acaso_v(i,j,s+2); k=m&(a<dens)&((u/.24)**2+(v/.20)**2<1)
    for n,c in enumerate(cores): fx(q,k&(np.floor(a/dens*len(cores)).astype(int)==n),*c)
def floricultura(noite=False,arrumada=False):
    """noite apaga a rua e acende as luminárias; arrumada tira a bagunça e troca o verde pelo rosa."""
    S=Sala(cx=90,horiz=160,olho=1.6); S.deitada=dict(cx=240,hz=87,f=335); cores(); moveis.rampas(); rosa='rosado' if arrumada else 'salvia'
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
    S.caixa(-.02,2.62,3.45,2.7,.035,.035,'clara',.1,sombra=False)
    for a in(-1.2,1.16): S.caixa(a,2.62,3.45,.012,.75,.012,'nogueira',0,sombra=False)
    fitas=['rosa','creme','rosa','amarelo','rosa','creme','rosa'] if arrumada else ['folha','creme','rosa','lilas','creme','amarelo','folha']
    for i in range(7):
        x=-1.16+i*.375; L=(.62,.44,.30,.20,.28,.46,.66)[i]*(1 if arrumada else (1.15,.8,1.2,.9,1.,.7,1.1)[i]); 
        with S.nome(f'fita{i}'): S.cilindro(x,2.56,3.45,.075,.09,{'rosa':'rosado','creme':'lona','folha':'salvia','lilas':'azulao','amarelo':'ambar'}[fitas[i]],.08,incl=-90,sombra=False); fita(S,x+.03,2.60,3.40,L,fitas[i],i)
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
            S.caixa(-1.08,BH,3.2,.60,.10,.10,'papelao',.1,giro=8)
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
        balde(S,1.62,3.9,0,'rosa','rosa',r=.17,h=.34,mat='lona',larg=.6,alt=.5,n=18,raio=.066,folha='eucalipto',sem=9)
        balde(S,-1.85,4.35,0,'bola','rosa',r=.17,h=.34,mat='rosado',larg=.55,alt=.5,n=10,raio=.09,folha='eucalipto',sem=11)
    if not noite: S.lampada(-1.6,2.4,5.4,.18,4.)
    return S
@ambiente('floricultura')
def _(): return floricultura()
@ambiente('floricultura_noite')
def _(): return floricultura(noite=True)
@ambiente('floricultura_arrumada')
def _(): return floricultura(arrumada=True)
