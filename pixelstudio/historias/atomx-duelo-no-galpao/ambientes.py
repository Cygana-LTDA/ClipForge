"""AtomX, «Duelo no galpão»: os lugares. galpao (chão, corredores e alto), cafe (canto do café) e patio (portão por fora)."""
from salas import *
import motor
from motor import Cabo,Camera,W,H,acaso,acaso_v,hexs
from acervo.lugares.galpao import APS, ROTA, SalaSol, ceu_poente
from acervo.objetos.galpao import CaboM, cacto, cores, empilhadeira, fila, palete_filme, plataforma, poly, ponto_wifi, porta_paletes, tex_caixa
XIS=(0.,5.)            # centro do X no chão (x, z)
MEIA=2.2               # meia largura do corredor principal
TETO=6.6; FUNDO=18.6; LADO=8.6; FRENTE=-6.
Y_CALHA=5.0

def cabo_vermelho(S,pts,r=.05):
    def t(q):
        for a,b,c in ((-9,-.55,('cabo',5)),(-.55,-.15,('vermelho',4)),(-.15,.25,('vermelho',3)),(.25,.6,('vermelho',2)),(.6,9,('cabo',4))): fx(q,(q.u>=a)&(q.u<b),*c)
    R,d=S._pil[-1]; return S.junta(CaboM(S,[d+R@np.array(p,float) for p in pts],r,tex=t))

# estantes ---------------------------------------------------------------------------------------------------------
def placa_balde(S,x,z,giro=0):
    """A placa «WI-FI: SÓ AQUI» num cabo de vassoura dentro de um balde de cimento, com seta para baixo."""
    with S.nome('placa_x',pivo=(x,0,z)),S.em(x,z,0,giro):
        S.cilindro(0,0,0,.13,.26,'aco',.06,r2=.17); S.cilindro(0,.25,0,.15,.02,'cimento',.1); S.cilindro(0,.25,.01,.02,.85,'compensado',.05)
        def t(q):
            f=q.face=='frente'; q.pinta(f,soma=.10); q.pinta(f&q.moldura(.02,.02,q.w-.02,q.h-.02,.015),nivel=-1); letreiro(q,f,'WI-FI:',('preto',0),.21,y=.73); letreiro(q,f,'SÓ AQUI',('preto',0),.21,y=.42)
            u=np.abs(q.u-q.w/2); fx(q,f&(((u<.028)&(q.v>.10)&(q.v<.19))|((q.v>.04)&(q.v<.115)&(u<(q.v-.035)*.95))),'preto',0)
        S.caixa(0,.98,-.02,1.26,.90,.03,'caixa_a',.12,tex=t)

# galpão ---------------------------------------------------------------------------------------------------------------
def _casca(S,portao=True):
    """Chão, paredes, telhado com claraboia e o sol."""
    vao=1.8; alto=3.5
    def parede(q):
        f=(q.face=='frente')|(q.face=='tras')|(q.face=='esq')|(q.face=='dir'); a=np.where((q.face=='frente')|(q.face=='tras'),q.x,q.z); q.pinta(f&(np.mod(a,.36)<np.maximum(q.fu,.05)),nivel=-1); q.pinta(f&(q.y<1.1),'cimento',soma=-.03); q.pinta(f&(np.abs(q.y-1.1)<q.fv),nivel=1); q.pinta(f&(np.mod(q.y,2.2)<q.fv)&(q.y>1.3),nivel=-1)
    def fundo(q):
        parede(q); f=q.face=='frente'
        if not portao: return
        q.pinta(f&(np.abs(q.x)<vao+.22)&(np.abs(q.x)>vao)&(q.y<alto+.2),cor=('faixa',3)); k=f&(np.abs(q.x)<vao+.22)&(np.abs(q.x)>vao)&(q.y<alto)&(np.mod(q.y+q.x,.6)<.3); q.pinta(k,cor=('preto',1)); q.pinta(f&(np.abs(q.x)<vao+.22)&(q.y>alto)&(q.y<alto+.45),cor=('viga',3)); q.pinta(f&(np.abs(q.x)<vao+.22)&(np.abs(q.y-alto-.45)<q.fv),cor=('viga',5))
    def piso(q):
        f=q.face=='topo'; i,j=np.floor(q.x/2.2+.5).astype(int),np.floor(q.z/2.2).astype(int); q.pinta(f,soma=np.array([-.03,0,.0,.03])[(acaso_v(i,j,5)*4).astype(int)]); q.pinta(f&(q.grade(q.x+1.1,q.fu,2.2)|q.grade(q.z,q.fv,2.2)),nivel=-1)
        for a in (-1,1): m=f&(np.abs(q.x-a*(MEIA-.12))<.05)&((q.z<3.1)|(q.z>7.0)); q.pinta(m&(acaso_v(np.floor(q.z*5).astype(int),a,3)>.12),'faixa',soma=-.02)
        for zz in (3.1,7.0): q.pinta(f&(np.abs(q.z-zz)<.05)&(np.abs(q.x)>MEIA-.12)&(acaso_v(np.floor(q.x*5).astype(int),1,3)>.12),'faixa',soma=-.02)
        # manchas e riscos de pneu
        for (x,z,r) in ((1.5,6.3,.45),(-1.2,9.4,.6),(.9,1.2,.5),(-.6,13.,.7),(4.6,4.4,.5)): an=np.arctan2(q.z-z,q.x-x); q.pinta(f&(np.hypot(q.x-x,(q.z-z)*1.3)<r*(1+.22*np.sin(an*3+x)+.12*np.sin(an*5))),soma=-.055)
        for x0 in (-.72,.62): q.pinta(f&(np.abs(q.x-x0-.10*np.sin(q.z*.55))<.05)&(q.z>7.6)&(np.mod(q.z,1.7)<1.25),nivel=-1)
        v=q.est.get('xis',1.); dx,dz=q.x-XIS[0],q.z-XIS[1]; p,r=(dx+dz)*.7071,(dx-dz)*.7071
        if v>0: m=f&(((np.abs(p)<.075)&(np.abs(r)<.62))|((np.abs(r)<.075)&(np.abs(p)<.62))); q.pinta(m,'fita',soma=.02); q.pinta(m&(np.abs(p)<.075)&(np.abs(np.abs(r)-.075)<q.fu*.5),nivel=-1)
        elif q.est.get('marca',0): m=f&(((np.abs(p)<.075)&(np.abs(r)<.62))|((np.abs(r)<.075)&(np.abs(p)<.62))); q.pinta(m,soma=.05); q.pinta(m,nivel=0)
    def teto(q):
        f=q.face=='base'; q.pinta(f&(np.mod(q.x,.42)<np.maximum(q.fu,.05)),nivel=-1)
        for z0 in (0.2,5.6,11.0,15.4):      # claraboias
            m=f&(q.z>z0)&(q.z<z0+2.5)&(q.x>-4.0)&(q.x<-1.0); q.pinta(m,cor=('poente',5)); q.pinta(m&((np.mod(q.x+4.0,1.0)<np.maximum(q.fu,.06))|(np.mod(q.z-z0,1.25)<np.maximum(q.fv,.06))),cor=('viga',2))
    S.comodo(esq=-LADO,dir=LADO,fundo=FUNDO,teto=TETO,frente=FRENTE,vaos_fundo=[(-vao,0,vao,alto)] if portao else (),tex_esq=parede,tex_fundo=fundo,tex_piso=piso,tex_teto=teto,mat='chapa',mat_piso='cimento',mat_teto='telhado')
    with S.nome('parede_dir'): S.caixa(LADO+.11,0,(FRENTE+FUNDO)/2,.22,TETO,FUNDO-FRENTE,'chapa',tex=parede,sombra=False)
    with S.nome('parede_frente'): S.caixa(0,0,FRENTE-.11,2*LADO,TETO,.22,'chapa',tex=parede,sombra=False)
    for z in (-3.4,-.4,3.4,8.8,14.2,17.8): # treliças do telhado
        with S.nome('teto'):      # vai junto com o telhado: some nas tomadas do alto
            S.caixa(0,TETO-.16,z,2*LADO,.14,.16,'viga',.0,sombra=False); S.caixa(0,TETO-.72,z,2*LADO,.10,.12,'viga',.03,sombra=False)
            for i in range(-5,5): S.caixa(i*1.3+.65,TETO-.46,z,1.42,.05,.06,'viga',-.05,tomba=(1 if i%2 else -1)*23,sombra=False)
    S.livre=dict(x=(-LADO+.4,LADO-.4),y=(.08,13.),z=(FRENTE-5,FUNDO+9))
@ambiente('galpao')
def _():
    cores(); S=SalaSol(cx=90,horiz=160,olho=1.5); S.amb,S.forca=.235,.50; S.alcance=3.2; S.luz_ator=(1.,.96,.90)
    _casca(S); S.ceu=ceu_poente(90,160,(0,16),16); S.sol=dict(dir=(-.3,.9,.25),panos=[],forca=.42)
    hx,hz_=XIS[0]-.36*TETO,XIS[1]+.30*TETO; S.sois=[dict(dir=(-.36,1.,.30),eixo=1,plano=TETO,ret=(hx-1.55,hz_-1.25,hx+1.55,hz_+1.25),ripas=((hx-.53,hx-.47),(hx+.47,hx+.53)),ate=6.),dict(dir=(.0,.24,1.),eixo=2,plano=FUNDO,ret=(-1.8,0.,1.8,3.5),chave='portao',ate=14.)]
    # portão de enrolar e o lado de fora
    with S.nome('portao_folha'): S.caixa(0,0,FUNDO+.11,3.6,3.5,.05,'chapa',.02,tex=lambda q:(q.pinta(np.mod(q.v,.22)<np.maximum(q.fv,.03),nivel=-1),q.pinta(q.v<.12,cor=('faixa',2))),sombra=False)
    S.controles['portao']=lambda v:{'portao_folha':dict(y=3.5*v)}
    S.caixa(0,-.06,FUNDO+13,40,.05,25.6,'terra',.10,tex=lambda q:q.pinta((q.face=='topo')&(acaso_v(np.floor(q.x*2).astype(int),np.floor(q.z).astype(int),2)>.8),soma=-.07),sombra=False)
    # estantes do corredor principal
    for i,z in enumerate((8.4,11.0,13.6,16.2)):
        porta_paletes(S,MEIA+.5,z,90,sem=10+i,leve=i>1,fim=i==0); porta_paletes(S,-MEIA-.5,z,-90,sem=20+i,leve=i>1,fim=i==3)
        if i==0: S.caixa(-MEIA-.95,0,7.1,.10,4.7,.10,'aco'); S.caixa(-MEIA-.05,0,7.1,.10,4.7,.10,'aco')
    for i,z in enumerate((1.7,-.9,-3.5)):
        porta_paletes(S,MEIA+.5,z,90,sem=30+i,leve=i>0,fim=i==0); porta_paletes(S,-MEIA-.5,z,-90,sem=40+i,leve=i>0)
        if i==0: S.caixa(-MEIA-.95,0,3.0,.10,4.7,.10,'aco'); S.caixa(-MEIA-.05,0,3.0,.10,4.7,.10,'aco')
    # segunda fila, vista pelo corredor que cruza
    for s in (-1,1):
        for i,z in enumerate((8.4,11.,13.6,1.7,-.9)): porta_paletes(S,s*(MEIA+3.4),z,90*s,sem=50+i+10*s,leve=True,fim=i in(0,3))
    # vida do corredor que cruza
    empilhadeira(S,5.6,5.9,180); palete_filme(S,-6.6,5.4,12,1.3); palete_filme(S,-7.7,4.2,-5,1.0,2); palete_filme(S,7.5,4.0,4,1.5,3)
    with S.nome('cone1'): S.caixa(-1.75,0,7.4,.36,.03,.36,'preto',.05); S.cilindro(-1.75,.03,7.4,.14,.52,'ocre',.12,r2=.03,tex=lambda q:q.pinta((q.v>.20)&(q.v<.33),'fita'))
    with S.nome('caixas_chao'): caixa_papelao(S,1.75,7.55,12,.6,.42,.5); caixa_papelao(S,1.8,7.6,-8,.44,.30,.38,y=.42)
    with S.nome('setor'): quadro(S,LADO,2.6,5.1,90,w=2.9,h=.95,mat='azulao',moldura='metal',texto='SETOR B',alt=.42,cor=('fita',5)); quadro(S,-LADO,2.6,5.1,-90,w=2.9,h=.95,mat='azulao',moldura='metal',texto='SETOR A',alt=.42,cor=('fita',5))
    for x,z,n in ((0.,2.2,'lum0'),(0.,11.2,'lum1'),(5.,5.1,'lum2'),(-5.,5.1,'lum3')):
        with S.nome(n),S.nome('lums'): S.cilindro(x,5.05,z,.008,TETO-5.05,'preto',sombra=False); S.cilindro(x,4.75,z,.30,.32,'aco',.02,r2=.08,aberto=('base',),sombra=False,tex=lambda q:q.pinta(q.dentro,'luz',tom=.6)); S.lampada(x,4.6,z,.12,4.5)
    placa_balde(S,.80,8.2,0)
    # calha, cabo e pontos de Wi-Fi
    with S.nome('calha'):
        poly(S,ROTA,Y_CALHA-.05,.36,.05,'aco',.08,tex=lambda q:(q.pinta((np.abs(q.u-q.w/2)>q.w/2-np.maximum(.035,q.fu)),nivel=1),q.pinta(((q.face=='topo')|(q.face=='base'))&(np.mod(q.v,.32)<.20)&(np.abs(q.u-q.w/2)<q.w/2-.05),cor=('viga',1))))
        for x,z in ((-1.5,16.4),(-1.5,13.),(1.3,9.2),(1.3,6.6),(-1.5,1.2),(-1.5,-2.6)): S.caixa(x,Y_CALHA,z,.03,.35,.03,'viga',.05,sombra=False)
    with S.nome('cabo'): cabo_vermelho(S,[(-1.5,Y_CALHA+.05,18.3)]+[(x,Y_CALHA+.05,z) for x,z in ROTA],.062)
    for i,(x,z) in enumerate(APS): ponto_wifi(S,x,z,Y_CALHA-.42,f'ap{i}')
    plataforma(S,.62,10.95,3.85)
    with S.nome('pilar'): S.caixa(-1.35,0,-1.55,.34,TETO,.34,'viga',.05,tex=lambda q:q.pinta((q.face!='topo')&(q.y<1.5)&(np.mod(q.y+q.u,.5)<.25),cor=('faixa',3)))
    # escadinha de estoque, com degraus
    with S.nome('escadinha',pivo=(1.35,0,8.3)),S.em(1.35,8.3,0,90):
        for i in range(3): S.caixa(0,.28+i*.28,-.25+i*.25,.62,.05,.26,'faixa',.05); [S.caixa(a,0,-.25+i*.25,.05,.28+i*.28,.05,'aco',.05) for a in (-.29,.29)]
        for a in (-.32,.32): S.caixa(a,.40,.0,.04,.10,1.12,'aco',.08,incl=-48); S.caixa(a,.84,.36,.04,.85,.04,'aco',.1)
        S.caixa(0,1.66,.36,.62,.04,.04,'aco',.1)
    return S

# canto do café --------------------------------------------------------------------------------------------------------
@ambiente('cafe')
def _():
    cores(); S=SalaSol(cx=90,horiz=160,olho=1.5); S.amb,S.forca=.24,.50; S.luz_ator=(1.,.96,.90)
    def par(q):
        f=(q.face=='frente')|(q.face=='tras')|(q.face=='esq')|(q.face=='dir'); a=np.where((q.face=='frente')|(q.face=='tras'),q.x,q.z); b=f&(q.y<1.25); q.pinta(b,'compensado',soma=-.06); q.pinta(b&(np.mod(a,.30)<np.maximum(q.fu,.012)),nivel=-1); q.pinta(f&(np.abs(q.y-1.27)<.04),'ocre',soma=.1); q.pinta(f&(q.y>1.31)&(np.mod(a,.36)<np.maximum(q.fu,.05)),nivel=-1)
    def piso(q): f=q.face=='topo'; q.pinta(f&(q.grade(q.x+.6,q.fu,1.2)|q.grade(q.z,q.fv,1.2)),nivel=-1); i,j=np.floor(q.x/1.2+.5).astype(int),np.floor(q.z/1.2).astype(int); q.pinta(f,soma=np.array([-.03,0,.0,.03])[(acaso_v(i,j,5)*4).astype(int)])
    S.comodo(esq=-3.4,dir=5.,fundo=8.,teto=4.4,frente=-2.5,tex_esq=par,tex_fundo=par,tex_piso=piso,tex_teto=lambda q:q.pinta(np.mod(q.x,.42)<np.maximum(q.fu,.05),nivel=-1),mat='chapa',mat_piso='cimento',mat_teto='telhado')
    with S.nome('parede_dir'): S.caixa(5.11,0,2.75,.22,4.4,10.5,'chapa',tex=par,sombra=False)
    with S.nome('parede_frente'): S.caixa(.8,0,-2.61,8.4,4.4,.22,'chapa',tex=par,sombra=False)
    S.livre=dict(x=(-3.,4.6),y=(.1,4.2),z=(-2.2,7.4))
    for z in (2.,5.2): S.caixa(.8,4.1,z,8.4,.14,.16,'viga',sombra=False)
    # janela larga com o poente pintado e o sol que ela joga na mesa
    def vidro(q,f):
        q.pinta(f,cor=('poente',4)); q.pinta(f&(q.v>q.h*.45+.03*np.sin(q.u*7)),cor=('poente',3)); q.pinta(f&(q.v>q.h*.78+.03*np.sin(q.u*5)),cor=('poente',2)); d=np.hypot(q.u-q.w*.62,q.v-q.h*.36); q.pinta(f&(d<.24),cor=('poente',5)); q.pinta(f&(q.v<.14+.05*np.sin(q.u*4)),cor=('poente',1)); k=f&(q.u>q.w*.16)&(q.u<q.w*.22)&(q.v<.52); k|=f&(q.u>q.w*.08)&(q.u<q.w*.16)&(np.abs(q.v-.28)<.035); k|=f&(q.u>q.w*.08)&(q.u<q.w*.115)&(q.v>.28)&(q.v<.42); q.pinta(k,cor=('poente',0)); q.pinta(f&((np.mod(q.u,q.w/3)<np.maximum(.04,q.fu))|(np.abs(q.v-q.h*.6)<np.maximum(.02,q.fv*.6))|q.moldura(0,0,q.w,q.h,.05)),cor=('viga',1))
    janela(S,.55,1.55,8.,w=2.3,h=1.35,vidro=vidro,mat='viga')
    S.sol=dict(dir=(-.3,.9,.25),panos=[],forca=.42); hx,hz_=XIS[0]-.36*4.4,XIS[1]+.30*4.4; S.sois=[dict(dir=(-.36,1.,.30),eixo=1,plano=4.4,ret=(hx-1.25,hz_-1.0,hx+1.25,hz_+1.0),ripas=((hx-.03,hx+.03),),ate=4.)]
    # a mesa é uma bobina de cabo em pé
    with S.nome('mesa'):
        def dis(q): c=(q.face=='topo'); d=np.hypot(q.u-.62,q.v-.62); q.pinta(c&(np.mod(q.v,.2)<q.fv),nivel=-1); fx(q,c&(d<.07),'preto',0); q.pinta((q.face=='lado')&(np.mod(q.u,.2)<q.fu),nivel=-1)
        S.cilindro(0,.0,XIS[1],.52,.06,'compensado',.04); S.cilindro(0,.06,XIS[1],.27,.62,'compensado',-.02,tex=lambda q:q.pinta((q.face=='lado')&(np.mod(q.u,.17)<q.fu),nivel=-1)); S.cilindro(0,.68,XIS[1],.62,.07,'compensado',.08,tex=dis)
    with S.nome('prato'): S.cilindro(0,.75,XIS[1]-.12,.13,.015,'fita',.06,r2=.17,tex=lambda q:q.pinta((q.face=='topo')&(np.abs(np.hypot(q.u-.17,q.v-.17)-.12)<q.fu*.6),nivel=-1)); [S.caixa(.05+.05*a,.768,XIS[1]-.16+.03*a,.012,.008,.012,'ocre',.2) for a in (-3,-2,1.2)]
    with S.nome('pao'): torno(S,0,.765,XIS[1]-.12,[(0,.060),(.025,.086),(.065,.086),(.095,.062),(.112,.016)],'pao_q' if 'pao_q' in NOMES else 'faixa',.12)
    # apoio: bancada com cafeteira, garrafa, canecas; geladeira, mural, relógio, estante com caixas
    with S.nome('bancada'): gaveteiro(S,-2.25,8.,w=1.9,h=.92,d=.6,col=3,lin=2,mat='aco'); S.caixa(-2.25,.92,7.7,2.0,.05,.7,'compensado',.05)
    S.caixa(-2.75,.97,7.7,.34,.44,.32,'preto',.08,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.07,.06,.27,.24),'poente',1),fx(q,(q.face=='frente')&q.ret(.24,.34,.29,.38),'led',4))); torno(S,-2.2,.97,7.65,[(0,.09),(.26,.09),(.32,.05),(.36,.05)],'azulao',.05)
    for i,m in enumerate(('fita','caixa_d','fita')): S.cilindro(-1.9+i*.15,.97,7.6+.03*i,.045,.10,m,.05)
    prateleira(S,-2.3,1.85,8.,w=1.5,d=.26,mat='compensado',itens=((.16,.24,'caixa_a',.1),(.05,0,'',0),(.12,.20,'azulao',.05),(.13,.26,'fita',-.05),(.06,0,'',0),(.22,.16,'caixa_d',.05),(.05,0,'',0),(.18,.24,'ocre',.05)))
    with S.nome('relogio'): relogio(S,-.95,2.55,8.,r=.24,hora=17.4)
    with S.nome('geladeira'): S.caixa(2.75,0,7.6,.72,1.72,.70,'caixa_c',.12,tex=lambda q:(q.pinta((q.face=='frente')&(np.abs(q.v-1.16)<q.fv),nivel=-2),fx(q,(q.face=='frente')&q.ret(.06,.8,.10,1.08),'preto',2),fx(q,(q.face=='frente')&q.ret(.30,1.34,.42,1.48),'fita',4),fx(q,(q.face=='frente')&q.ret(.46,.86,.56,.98),'ocre',4)))
    S.caixa(2.75,1.72,7.6,.5,.3,.45,'caixa_a',.05,tex=tex_caixa(3))
    quadro(S,-3.4,1.35,5.6,-90,w=1.7,h=1.05,mat='caixa_b',moldura='compensado',tex=lambda q:[fx(q,(q.face=='frente')&q.ret(a,b,a+.22,b+.26),m,n) for a,b,m,n in ((.12,.6,'fita',4),(.45,.52,'faixa',4),(.8,.62,'fita',3),(1.2,.5,'caixa_d',4),(.25,.18,'fita',3),(.7,.16,'poente',4),(1.15,.14,'fita',4))])
    porta_paletes(S,4.5,5.4,90,sem=71,fim=True); porta_paletes(S,4.5,2.8,90,sem=72,leve=True); palete_filme(S,-2.7,3.0,8,1.1)
    banco(S,-1.9,6.7,h=.6,mat='azulao'); banco(S,1.7,7.1,h=.6,mat='azulao'); planta(S,1.95,7.75,alt=.0+1.35,pote='ocre',semente=4)
    lampada_pendente(S,0.,5.,3.0,teto=4.4,forca=.10,raio=2.6)
    return S

# pátio de carga ---------------------------------------------------------------------------------------------------------
@ambiente('patio')
def _():
    cores(); rampa('van_c','#24242C','#3A3B45','#565860','#74767A','#97968F','#C9BFA6'); S=SalaSol(cx=90,horiz=172,olho=1.55); S.amb,S.forca=.27,.52; S.alcance=7.; S.luz_ator=(1.02,.93,.82)
    S.ceu=ceu_poente(90,172,(56,37),19)
    def chao(q):
        f=q.face=='topo'; q.pinta(f,soma=np.array([-.03,0,0,.03])[(acaso_v(np.floor(q.x/1.3+q.z*.2).astype(int),np.floor(q.z/.9).astype(int),2)*4).astype(int)]); q.pinta(f&(acaso_v(np.floor(q.x*9).astype(int),np.floor(q.z*9).astype(int),4)>.985)&(q.z<9),nivel=-1)
        for c in (3.0,4.7): q.pinta(f&(np.abs(q.z-c-.12*np.sin(q.x*.7))<.10)&(np.mod(q.x+q.z,.34)<.2),nivel=-1)
    S.caixa(0,-.12,16,70,.12,44,'terra',-.06,tex=chao,sombra=False)
    # o galpão por fora, com o portão aberto mostrando o corredor
    def chapa(q):
        f=q.face=='frente'; q.pinta(f&(np.mod(q.x,.42)<np.maximum(q.fu,.06)),nivel=-1); q.pinta(f&(q.y<.7),'cimento',soma=.02); q.pinta(f&(np.abs(q.y-.7)<q.fv),nivel=1)
        q.pinta(f&(np.abs(np.abs(q.x+2.4)-2.0)<.12)&(q.y<3.7),cor=('faixa',3)); q.pinta(f&(np.abs(np.abs(q.x+2.4)-2.0)<.12)&(q.y<3.7)&(np.mod(q.y+q.x,.6)<.3),cor=('preto',1))
    Z=8.6
    with S.junto():
        for a,b,c,d in ((-12,-4.3,0,5.2),(-.5,1.5,0,5.2),(-4.3,-.5,3.6,5.2)): S.caixa((a+b)/2,c,Z+.15,b-a,d-c,.3,'chapa',.02,tex=chapa,sombra=False)
    S.caixa(-5.2,5.2,Z+3,14.0,.16,7,'telhado',.08); S.caixa(-2.4,3.75,Z-.5,4.6,.08,1.1,'viga',.05); [S.caixa(x,4.0,Z-.35,.04,.55,.04,'viga',incl=50,sombra=False) for x in (-4.4,-.4)]
    S.caixa(-2.4,-.01,Z+5,3.8,.03,10,'cimento',-.10,sombra=False); S.caixa(-2.4,0,Z+9.4,9,5,.1,'preto',-.05,sombra=False); S.caixa(-2.4,3.9,Z+5,7.6,.1,10,'telhado',-.1,sombra=False)
    for s in (-1,1):
        for i in range(2): porta_paletes(S,-2.4+s*2.4,Z+2.+i*2.6,90*s,sem=80+i+5*s,leve=True,h=3.6)
    with S.nome('cartaz'): quadro(S,-6.4,2.2,Z,w=2.9,h=1.2,mat='azulao',moldura='metal',texto='CARGA E|DESCARGA',alt=.32)
    # caminhão que sai, van da equipe, cacto, cerca, barris, poste
    caminhao(S,-3.4,6.9,180,mat='ocre',bau='plast',faixa='azulao')
    van_atomx(S,.55,4.6)
    cacto(S,2.05,2.6,alt=1.45)
    for x in np.arange(2.2,20,1.5): S.caixa(x,0,10.5,.12,1.1,.12,'compensado',-.05)
    for y in (.45,.85): S.caixa(10.6,y,10.45,18,.10,.05,'compensado',.02)
    poste(S,3.3,9.4,h=6.0,braco=-1.0); palete(S,4.4,7.7,6,caixas=3); S.cilindro(5.4,0,7.9,.3,.9,'aco',.05,tex=lambda q:q.pinta((q.face=='lado')&(np.mod(q.v,.3)<np.maximum(q.fv,.02)),nivel=-1))
    S.livre=dict(x=(-6,6),y=(.2,6),z=(-7,7.5)); return S
def van_atomx(S,x,z):
    """Van cinza da equipe, de lado, com o nome escrito na lateral; as portas de trás ficam à esquerda. estado: van=dict(...), van_porta=0..1."""
    T1=motor_logo(44)
    def lado(q):
        f=(q.face=='frente'); q.pinta(f&(q.v<.16),nivel=-1); q.pinta(f&((np.abs(q.u-2.62)<q.fu*.6)|(np.abs(q.u-1.75)<q.fu*.6)&(q.v>9))&(q.v>.1),nivel=-1); q.pinta(f&(np.hypot(q.u-.75,q.v+.02)<.42),cor=('preto',1)); q.pinta(f&(np.abs(q.v-1.30)<q.fv*.6),nivel=1)
        moveis._mascara(q,f,T1,1.16/T1.shape[1],1.62,1.20,('fita',5)); letreiro(q,f,'O X DA QUESTÃO',('fita',4),.20,x=1.62,y=.60)
    def cab(q):
        f=(q.face=='frente')|(q.face=='tras'); u=np.where(q.face=='frente',q.u,.92-q.u); v=f&(u>.12)&(u<.80)&(q.v>.74)&(q.v<1.36); w=(q.face=='dir')&q.ret(.12,.72,q.w-.12,1.42); fx(q,w,'vidro',3); fx(q,v,'vidro',1); fx(q,v&(np.mod(u-q.v*.5,.6)<.10),'poente',3); q.pinta(f&(u<q.fu),nivel=-1); q.pinta(f&(np.hypot(u-.52,q.v+.02)<.42),cor=('preto',1)); fx(q,(q.face=='dir')&(q.v>.30)&(q.v<.44)&((q.u<.35)|(q.u>q.w-.35)),'luz',5); q.pinta(f&q.ret(.08,.55,.20,.60),cor=('preto',1))
    with S.nome('van',pivo=(x,0,z)),S.em(x,z):
        with S.junto(): S.caixa(-.5,.28,0,3.1,1.72,1.75,'van_c',.08,tex=lado); S.caixa(1.51,.28,0,.92,1.55,1.72,'van_c',.08,tex=cab)
        S.caixa(2.12,.28,0,.55,.62,1.66,'van_c',.10,tex=lambda q:(fx(q,(q.face=='dir')&q.ret(.1,.25,.45,.45),'luz',5),fx(q,(q.face=='frente')&q.ret(q.w-.13,.30,q.w,.44),'luz',4))); S.caixa(2.38,.26,0,.12,.2,1.7,'preto',.1); S.caixa(0,.22,0,4.2,.10,1.6,'preto')
        for a in (-1.3,1.55): moveis._roda(S,a,-.80,.33); moveis._roda(S,a,.80,.33)
        for b in (-.5,.5): S.caixa(-.4,2.05,b,2.7,.05,.05,'viga',.1)
        S.caixa(-2.06,.45,0,.02,1.45,1.5,'preto',-.1)      # o escuro lá de dentro
        for lado_,b in ((1,-.86),(-1,.86)):
            with S.nome(f'van_p{0 if lado_>0 else 1}',pivo=(-2.07,0,b)): S.caixa(-2.08,.34,b+lado_*.43,.05,1.60,.85,'van_c',.05,tex=lambda q:(q.pinta(q.moldura(.06,.06,q.w-.06,q.h-.06),nivel=-1),fx(q,(q.face!='topo')&q.ret(.15,.95,q.w-.15,1.42),'vidro',1)))
        with S.nome('escada_teto'):
            for b in (-.28,.02): S.caixa(-.4,2.10,b,2.5,.06,.05,'ocre',.15)
            for a in np.arange(-1.5,.8,.32): S.caixa(a,2.10,-.13,.05,.05,.30,'ocre',.1)
    S.controles['van_porta']=lambda v:{'van_p0':dict(giro=-105*v),'van_p1':dict(giro=105*v)}
def motor_logo(px):
    import logo; return logo.completo('atomx',px)

VISTAS={'galpao':[({},{}),(dict(giro=90,x=-3.6,z=5,y=1.),{}),(dict(giro=-90,x=3.,z=5.2),{}),(dict(y=.35,z=2.6,hz=130),{'portao':1.}),(dict(y=5.9,z=2.,incl=-34),{'portao':.0}),(dict(y=6.2,x=0,z=16.,giro=180,incl=-32),{})],
 'cafe':[({},{}),(dict(giro=25,x=-1.6,z=1.),{}),(dict(giro=-28,x=1.6,z=1.),{}),(dict(giro=90,x=-3.,z=5.),{})],'patio':[(dict(z=-1.6),{}),(dict(z=-4.2),{'caminhao':dict(x=-4.)}),(dict(giro=-14,z=-1.5,x=.2),{'van_porta':1.}),(dict(z=0,x=1.6,y=.7,giro=8),{})]}
