"""Lugares de «Plantão»: rua (chuva e sol), recepção (chuva e sol), laboratório com o paciente, quarto da lembrança,
dentro do computador e a bandeja vista de perto."""
from salas import *
import motor, pecas, logo
from acervo.lugares.recepcao import cartaz_raio
from acervo.lugares.rua_lojas import _agua
from acervo.objetos.computador import cores as ramps_historia, pc, xadrez
from acervo.objetos.recepcao import cadeira_espera, cores as ramps_casa

# o paciente -----------------------------------------------------------------------------------------------------------
PW,PH,PD=.46,.20,.42      # deitado: largura (é a altura da torre), altura e fundura
def manta_mesa(S,x,z,y,nome='manta'):
    """Manta xadrez que embrulha o computador deitado; estado={'manta': 0..1} abre em quatro abas sobre a mesa."""
    e=.012; W_,H_,D_=PW+.03,PH+.02,PD+.03; k=dict(sombra=False); pv=S._pil[-1][1]+S._pil[-1][0]@np.array([x,y,z],float)
    p=lambda a,b,c:(x+a,y+b,z+c)
    S_=S
    def aba(n,ang,larg,meio,fora):      # a aba do lado `ang`: um pedaço sobe pela lateral, outro deita por cima
        d,w=(D_/2,larg) if ang in(0,180) else (W_/2,larg); s=np.sin(np.radians(ang)); c=np.cos(np.radians(ang)); dx,dz=-s*d,-c*d
        dx,dz={0:(0,-D_/2),180:(0,D_/2),90:(-W_/2,0),-90:(W_/2,0)}[ang]
        with S.nome(n,pivo=p(dx,0,dz)):
            hor=ang in(0,180); S.caixa(x+dx,y,z+dz,larg if hor else e,H_,e if hor else larg,'manta',.03,tex=lambda q:xadrez(q),**k)
            with S.nome(n+'2',pivo=p(dx,H_,dz)):
                m=meio/2; S.caixa(x+dx+(0 if hor else np.sign(-dx)*m),y+H_-e/2+fora,z+dz+(np.sign(-dz)*m if hor else 0),larg if hor else meio,e,meio if hor else larg,'manta',.06,tex=lambda q:xadrez(q),**k)
    aba(nome+'_tr',180,W_+.02,.20,.000); aba(nome+'_e',90,D_+.02,.25,.010); aba(nome+'_d',-90,D_+.02,.25,.020); aba(nome+'_f',0,W_+.02,.22,.032)
    S.caixa(x,y-.004,z,W_+.06,.008,D_+.06,'manta',tex=lambda q:xadrez(q),**k)
    u=lambda v,a,b:float(np.clip((v-a)/(b-a),0,1))
    def mexe(v):
        f1,f2=u(v,.0,.34),u(v,.10,.46); l1,l2=u(v,.30,.70),u(v,.36,.80); r1,r2=u(v,.42,.84),u(v,.5,.92); b=u(v,.6,1.)
        return {nome+'_f2':dict(incl=-180*f2),nome+'_f':dict(incl=-90*f1),nome+'_d2':dict(tomba=-90*r2),nome+'_d':dict(tomba=-90*r1),nome+'_e2':dict(tomba=90*l2),nome+'_e':dict(tomba=90*l1),nome+'_tr2':dict(incl=90*b),nome+'_tr':dict(incl=90*b)}
    S.controles[nome]=mexe

# laboratório aprovado, com o paciente na bancada ------------------------------------------------------------------------------
BX,BZ,BY=-.70,3.30,.92
@ambiente('lab')
def _():
    import salas
    S,m=salas._aprovada('shiva'); ramps_historia()
    def esq(q): f=q.face=='dir'; q.pinta(f,soma=.03); m.azulejo(q,q.z,q.fu,f)
    def tras(q): f=q.face=='tras'; q.pinta(f,soma=.03); m.azulejo(q,q.x,q.fu,f)
    S.fecha(frente=-1.4,tex_esq=esq,tex_frente=tras); porta_parede(S,-2.3,4.6,-90,mat='gaveta',nome='porta')
    with S.nome('estante'): estante_caixas(S,-.2,-1.2,180,w=1.4,cores=('gaveta','metal','preto','vermelho'),mat='tampo')
    # do lado que a sala original não mostrava: uma cortina de hospital, um cartaz e um carrinho de peças
    quadro(S,-1.72,1.55,6.2,w=.62,h=.86,mat='papel',moldura='metal',tex=cartaz_raio)
    with S.nome('carrinho'),S.em(-1.85,5.4,0,0):
        for a in(-.22,.22):
            for b in(-.16,.16): S.caixa(a,.0,b,.03,.86,.03,'metal')
        for h in(.18,.50,.82): S.caixa(0,h,0,.50,.03,.38,'tampo',.03)
        frasco(S,-.12,.0,.85,'azul'); frasco(S,.02,.05,.85,'verde','preto'); S.caixa(.15,.53,0,.16,.14,.2,'vermelho'); S.caixa(-.1,.21,0,.24,.16,.24,'gaveta')
    with S.em(BX,BZ,0): pass
    with S.nome('leito'): pc(S,BX,BZ,BY+.012); manta_mesa(S,BX,BZ,BY+.012)
    with S.nome('fio'):
        cabo(S,[(BX+.02,BY+.06,BZ+.22),(BX+.40,BY+.03,BZ+.30),(BX+.62,BY+.03,BZ+.02),(BX+.66,BY-.05,BZ-.06),(BX+.68,.62,BZ-.08),(BX+.67,.42,BZ-.08)],.02,'preto',3)
        S.caixa(BX+.67,.33,BZ-.08,.055,.09,.045,'pc',.1); [S.caixa(BX+.67+a,.295,BZ-.08,.008,.04,.008,'metal',.2) for a in(-.015,.015)]
    with S.nome('bandeja_metal'),S.em(BX+.45,BZ-.12,BY):      # a bandeja da cirurgia
        S.caixa(0,0,0,.27,.012,.27,'metal',.10,tex=lambda q:(q.pinta(q.face=='topo',cor=('metal',4)),fx(q,(q.face=='topo')&(np.mod(q.u+q.v*.6,.16)<.03),'metal',5)))
        for a in(-1,1): S.caixa(a*.13,0,0,.012,.035,.27,'metal',.12); S.caixa(0,0,a*.13,.27,.035,.012,'metal',.12)
        for i,(a,b) in enumerate(((-.06,-.05),(.045,-.06),(-.055,.055))):
            with S.nome(f'band_bol{i+1}'): S.cilindro(a,.013,b,.036,.013,'biscoito',.05,tex=lambda q,i=i:[fx(q,(q.face=='topo')&(np.hypot(q.u-.036-.02*np.cos(j*2.4+i),q.v-.036-.02*np.sin(j*2.4+i))<.0048),'biscoito',1) for j in range(5)])
    S.livre=dict(x=(-2.1,1.5),y=(.25,4.4),z=(-1.2,5.6)); return S

# rua -------------------------------------------------------------------------------------------------------------------
LOJA=4.0
def rua(sol=False):
    S=Sala(cx=90,horiz=150,olho=.95); ramps_casa(); ramps_historia(); S.alcance=5.
    if sol: S.amb,S.forca=.33,.58; rampa('lajota','#4A4652','#6E6870','#98908E','#BEB4A6','#DCD2BD','#F2EAD3'); rampa('nuvem','#6FA3C4','#86B6D0','#A6CCDA','#CBE0DE','#E9EEDF','#FBF6E4')
    else: S.amb,S.forca=.29,.40; rampa('lajota','#23283A','#343B4E','#4C5566','#69737F','#89929A','#ACB3B5'); rampa('nuvem','#55606E','#6C7886','#8592A0','#9FAAB2','#B6BEC1','#CDD2CF')
    vit=[(-7.35,-5.75),(-3.95,-1.45),(-.65,.65),(2.35,4.05)]
    def piso(q):
        t=q.face=='topo'; i,j=np.floor(q.x/.55).astype(int),np.floor(q.z/.55).astype(int); n=np.array([2,3,3,3,2] if not sol else [3,4,4,4,3])[(acaso_v(i,j,2)*5).astype(int)]
        g=_agua(q.x,q.z); seco=g<(.12 if not sol else 1.35)
        for k in range(2,5): fx(q,t&seco&(n==k),'lajota',k)
        ju=(q.grade(q.x,q.fu,.55)|q.grade(q.z,q.fv,.55))&(q.z<9); q.pinta(t&seco&ju,cor=('lajota',1 if not sol else 2)); bo=t&~seco&(g<(.12 if not sol else 1.35)+.14); fx(q,bo,'lajota',1 if not sol else 2)
        if not sol:      # a luz quente das vitrines escorre no chão molhado
            for a,b in vit:
                m=t&~seco&~bo&(q.x>a-.1)&(q.x<b+.1)&(q.z>2.2); h=acaso_v(np.floor(q.z/.09).astype(int),np.floor(q.x/.5).astype(int),5); fx(q,m&(h>.35+.12*np.maximum(0,5-q.z)),'luz' if a<2 else 'nuvem',2 if a<2 else 5); fx(q,m&(h>.80),'luz' if a<2 else 'nuvem',4 if a<2 else 5)
    S.caixa(0,-.12,5.3,22,.12,8.0,'lajota',-.02,tex=piso,sombra=False).espelho=3
    def asf(q): t=q.face=='topo'; g=_agua(q.x*.8,q.z*1.4); fx(q,t&(g<.9),'asfalto',2 if not sol else 3); fx(q,t&(g<.9)&(acaso_v(np.floor(q.x/.05).astype(int),np.floor(q.z/.08).astype(int),3)>.93),'asfalto',3 if not sol else 4)
    S.caixa(0,-.24,-1.0,22,.12,4.4,'asfalto',tex=asf,sombra=False).espelho=2; S.caixa(0,-.12,1.25,22,.125,.16,'cinza',.12,sombra=False)
    Z=5.6
    def andar(x,w,y,mat='vidro'):      # janelas de cima
        for a in np.linspace(x-w/2+.55,x+w/2-.55,max(2,int(w/1.1))): S.caixa(a,y,Z-.02,.62,.9,.05,'papel',-.1,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.05,.06,q.w-.05,q.h-.05),mat,2),fx(q,(q.face=='frente')&q.ret(.05,.06,q.w-.05,q.h-.05)&(np.mod(q.u-q.v*.6,.5)<.10),mat,4),q.pinta((q.face=='frente')&(np.abs(q.u-q.w/2)<.02),'papel'))); S.caixa(a,y-.06,Z-.06,.74,.06,.14,'papel',-.05)
    # padaria
    fachada(S,-6.2,Z,3.5,4.3,mat='tijolo',texto='PADARIA',cor=('luz',4),placa='nogueira',alt=.26,vaos=[(-1.35,.75,.45,2.2),(.75,0,1.55,2.2)],tijolo=True,y_placa=2.62); interior(S,-7.9,-4.5,Z+.3,Z+1.9,2.6,mat='creme'); reflexos(S,-6.65,.75,Z+.2,1.8,1.45); toldo(S,-6.65,2.72,Z,w=2.1,cor='vermelho'); andar(-6.2,3.5,3.1)
    with S.em(-6.7,Z+.75,0): S.caixa(0,0,0,1.6,.85,.4,'nogueira',.05); [S.cilindro(-.6+.24*i,.85,-.02,.09,.10,'papelao',.15) for i in range(6)]
    porta_parede(S,-5.05,Z+.12,0,w=.8,h=2.1,mat='vermelho',nome='porta_p',tex=lambda q:fx(q,(q.face=='frente')&q.ret(.14,1.0,q.w-.14,1.9),'luz',3))
    # livraria
    rampa('folhagem','#122024','#1D3438','#2B4C4C','#3E6860','#5A8474','#84A88E'); fachada(S,-2.7,Z,3.5,5.0,mat='folhagem',texto='LIVROS',cor=('papel',4),placa='folhagem',alt=.26,vaos=[(-1.3,.5,1.3,2.35)],y_placa=2.62); interior(S,-4.4,-1.0,Z+.3,Z+1.8,2.6,mat='creme'); reflexos(S,-2.7,.5,Z+.2,2.6,1.85)
    estante_caixas(S,-3.3,Z+1.5,w=1.2,h=1.9,cores=('vermelho','azulao','verde','mostarda' if 'mostarda' in NOMES else 'ambar'),mat='nogueira'); estante_caixas(S,-2.0,Z+1.5,w=1.2,h=1.9,semente=4,cores=('azulao','ambar','vermelho','papel'),mat='nogueira'); andar(-2.7,3.5,3.4)
    # café
    fachada(S,.55,Z,2.9,3.5,mat='azulao',texto='CAFÉ',cor=('luz',4),placa='azulao',alt=.28,vaos=[(-1.2,.75,.1,2.25),(.45,0,1.2,2.15)],y_placa=2.55); interior(S,-.85,1.95,Z+.3,Z+1.8,2.5,mat='tijolo'); reflexos(S,0,.75,Z+.2,1.3,1.5)
    with S.nome('cafe_luz'): [S.cilindro(a,1.75,Z+.8,.13,.13,'vermelho',r2=.04,sombra=False,tex=lambda q:fx(q,q.v<.04,'luz',5)) for a in(-.35,.25)]
    porta_parede(S,1.375,Z+.12,0,w=.75,h=2.05,mat='nogueira',nome='porta_c',tex=lambda q:fx(q,(q.face=='frente')&q.ret(.12,.9,q.w-.12,1.85),'luz',2)); S.caixa(.0,0,Z-.35,.5,.70,.04,'nogueira',incl=12,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.04,.06,q.w-.04,q.h-.05),'preto',2),[fx(q,(q.face=='frente')&q.ret(.09,.2+.1*k,q.w-.12,.225+.1*k),'papel',3) for k in range(4)]))
    # Shiva Labs
    fachada(S,LOJA,Z,3.8,4.7,mat='casa',vaos=[(-1.65,.45,.05,2.3),(.35,0,1.65,2.3)]); interior(S,LOJA-1.9,LOJA+1.9,Z+.3,Z+2.6,2.7,mat='casa',piso='casa2'); reflexos(S,LOJA-.8,.45,Z+.2,1.7,1.85)
    m=logo.completo('shiva',112); u=5.1/252      # letra inteira na câmera z=.5, a dos dois planos da fachada
    S.caixa(LOJA,2.60,Z-.04,2.9,1.96,.10,'preto',tex=lambda q:(q.pinta((q.face=='frente')&q.moldura(0,0,q.w,q.h,.03),'metal'),moveis._mascara(q,q.face=='frente',m,u,None,1.17,('papel',5)),letreiro(q,q.face=='frente','CUIDADO DOS DEUSES',('papel',4),7*u,y=.13))); porta_vidro(S,LOJA+1.0,Z+.15,w=1.3,h=2.25,nome='entrada',fundo=('nuvem',3)); S.caixa(LOJA,2.42,Z-.28,3.4,.07,.62,'preto',.12)
    with S.em(LOJA-.9,Z+2.3,0): [S.caixa(-.5+.45*i,.40,0,.40,.05,.38,'tampo') or S.caixa(-.5+.45*i,.52,.18,.40,.36,.04,'tampo') for i in range(3)]
    balcao(S,LOJA+1.0,Z+2.2,w=1.2,mat='gaveta',faixa='preto'); relogio(S,LOJA-.8,1.9,Z+2.58,r=.2)
    for a in(-1.75,.18): vaso(S,LOJA+a,Z-.32,.17,.34,'preto'); planta_redonda(S,LOJA+a,Z-.32,alt=1.05,r=.17,h=.34,vaso='preto')
    # frente: o que passa rápido entre a câmera e a corrida
    for a in(-3.75,1.75): poste(S,a,2.05,h=4.4,aceso=not sol)
    arvore(S,-7.6,4.1); arvore(S,7.2,4.2,semente=3); banco_praca(S,-3.1,5.1); S.cilindro(-.9,0,2.15,.17,.62,'verde',.1); S.cilindro(-.9,.62,2.15,.18,.06,'verde',.2)
    with S.em(-8.6,2.6): S.caixa(0,0,0,.8,.36,.32,'nogueira',.05); planta_redonda(S,-.2,0,.12,alt=.8,r=.14,h=.24,fr=.09); planta_redonda(S,.22,0,.12,alt=.72,r=.14,h=.24,fr=.09)
    from motor import cidade; S.ceu=cidade(S.cx,152,[(-99,('nuvem',4)),(30,('nuvem',3)),(75,('nuvem',2)),(110,('nuvem',1))],[('nuvem',1 if not sol else 2,70,11),('nuvem',0 if not sol else 1,46,9)],janelas=('nuvem',2)); S.livre=dict(x=(-7,7),y=(.12,5),z=(-2.8,5)); return S
@ambiente('rua')
def _(): return rua(False)
@ambiente('rua_sol')
def _(): return rua(True)

def placa_casa(S,x,y,z):
    """A placa de dentro: símbolo oficial e o nome em letra de pixel inteira (o logotipo completo se parte neste tamanho)."""
    u=5.5/252      # um pixel da parede do fundo vista da câmera normal
    def t(q): f=q.face=='frente'; q.pinta(~f,'metal'); q.pinta(f&q.moldura(0,0,q.w,q.h,.03),'metal'); simbolo_marca(q,f,'shiva',('papel',5),u*13,.24,.24,px=13); letreiro(q,f,'SHIVA LABS',('papel',5),u*7,x=1.02,y=.24)
    with S.em(x,z,y+.10): S.caixa(0,0,-.03,1.78,.48,.06,'preto',tex=t)
# recepção --------------------------------------------------------------------------------------------------------------
CADEIRAS=(-1.95,-1.37,-.79,-.21); ZC=5.02; PORTA=1.22
def recepcao(sol=False):
    S=Sala(cx=90,horiz=158,olho=1.45); ramps_casa(); ramps_historia(); S.amb,S.forca=(.34,.50) if sol else (.31,.50); ESQ,DIR,F,T=-2.45,2.35,5.5,3.05; FR=-1.5
    rampa('nuvem',*(('#6FA3C4','#86B6D0','#A6CCDA','#CBE0DE','#E9EEDF','#FBF6E4') if sol else ('#55606E','#6C7886','#8592A0','#9FAAB2','#B6BEC1','#CDD2CF'))); rampa('lajota',*(('#4A4652','#6E6870','#98908E','#BEB4A6','#DCD2BD','#F2EAD3') if sol else ('#23283A','#343B4E','#4C5566','#69737F','#89929A','#ACB3B5')))
    def par(q,a,f,lado):
        q.pinta(lado,soma=.06); b=lado&(q.y<1.10); q.pinta(b,'casa2'); q.pinta(b&q.grade(a,f,.30),nivel=-1); q.pinta(lado&q._fio(q.y,q.fv,1.12,.045),cor=('preto',3)); q.pinta(lado&q._fio(q.y,q.fv,1.165,.01),cor=('casa',5)); q.pinta(lado&(q.y<.10),cor=('preto',2))
        q.pinta(lado&(q.y>T-.42)&(q.y<T-.42+np.maximum(q.fv,.02)),nivel=-1)
    def piso(q):
        t=q.face=='topo'; i,j=np.floor(q.x/.5).astype(int),np.floor(q.z/.5).astype(int); q.pinta(t,soma=.04+.05*((i+j)%2)); q.pinta(t&((i+j)%2==0)&(q.z>-1.5),nivel=-1); q.pinta(t&(q.grade(q.x,q.fu,.5)|q.grade(q.z,q.fv,.5)),nivel=-1)
        g=(np.abs(q.x-PORTA+.0)<.045)&(q.z>1.2)|(np.abs(q.z-1.2)<.045)&(q.x>.35)&(q.x<PORTA+.045)|(np.abs(q.x-.35)<.045)&(q.z<1.2); q.pinta(t&g,cor=('vermelho',3))      # a linha de hospital que leva ao laboratório
    k=dict(sombra=False); S.esq,S.dir,S.fundo,S.teto,S.esp=ESQ,DIR,F,T,.2; L=DIR-ESQ; M=(DIR+ESQ)/2; P=F-FR
    S.caixa(M,0,F+.1,L+.4,T,.2,'casa',tex=lambda q:par(q,q.x,q.fu,q.face=='frente'),**k)
    with S.nome('parede_esq'): S.caixa(ESQ-.1,0,(F+FR)/2,.2,T,P,'casa',tex=lambda q:par(q,q.z,q.fu,q.face=='dir'),**k)
    with S.nome('parede_dir'): S.caixa(DIR+.1,0,(F+FR)/2,.2,T,P,'casa',.10,tex=lambda q:par(q,q.z,q.fu,q.face=='esq'),**k)
    S.caixa(M,-.1,(F+FR)/2,L+.4,.1,P+.4,'piso_casa',tex=piso,**k); S.caixa(M,T,(F+FR)/2,L+.4,.1,P+.4,'casa',tex=lambda q:(q.pinta(q.face=='base',cor=('casa',3)),q.pinta((q.face=='base')&(q.grade(q.x,q.fu,.8)|q.grade(q.z,q.fv,.8)),cor=('casa',2))),**k)
    # frente envidraçada: vitrine, porta de correr e a rua lá fora
    with S.junto():
        for a,b,y0,y1 in((ESQ-.2,-2.05,0,T),(-2.05,-.60,0,.55),(-2.05,-.60,2.35,T),(-.60,-.35,0,T),(-.35,1.05,2.35,T),(1.05,DIR+.2,0,T)): S.caixa((a+b)/2,y0,FR-.1,b-a,y1-y0,.2,'casa',tex=lambda q:par(q,q.x,q.fu,q.face=='tras'),**k)
    porta_vidro(S,.35,FR-.05,180,w=1.38,h=2.27,nome='entrada',fundo=('nuvem',4)); reflexos(S,-1.325,.55,FR-.05,1.45,1.8,180)
    for a in(-2.05,-1.325,-.60): S.caixa(a,.55,FR-.05,.05,1.8,.07,'preto',.1)
    for a in(.55,2.30): S.caixa(-1.325,a,FR-.05,1.45,.05,.07,'preto',.1)
    with S.nome('aviso'): quadro(S,1.68,1.35,FR,180,w=1.0,h=.40,mat='preto',moldura='metal',texto='ABERTO',cor=('led',4),alt=.17)
    S.caixa(0,-.14,FR-3.2,14,.12,6.0,'lajota',tex=lambda q:(q.pinta((q.face=='topo')&(q.grade(q.x,q.fu,.55)|q.grade(q.z,q.fv,.55)),nivel=-1)),**k).espelho=3 if not sol else 0; S.caixa(0,-.14,FR-9.4,14,.10,6.4,'asfalto',.05,**k)
    with S.em(0,FR-9.0,0,180):
        fachada(S,-2.2,0,4.2,4.2,mat='tijolo',vaos=[],tijolo=True); fachada(S,2.4,0,4.6,3.4,mat='azulao',vaos=[])
        for a,m in((-3.1,'luz'),(-1.5,'luz'),(1.3,'luz'),(3.1,'luz')): S.caixa(a,.8,-.03,1.1,1.3,.06,'papel',tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.07,.07,q.w-.07,q.h-.07),'luz' if not sol else 'vidro',2 if not sol else 4),q.pinta((q.face=='frente')&(np.abs(q.u-q.w/2)<.03),'papel')))
        toldo(S,-2.3,2.6,0,w=3.2)
    poste(S,1.8,FR-2.6,h=4.,aceso=not sol); arvore(S,-3.0,FR-3.2,alt=3.2)
    # parede do fundo
    with S.nome('cadeiras'):
        S.caixa((CADEIRAS[0]+CADEIRAS[-1])/2,.30,ZC+.05,2.2,.05,.06,'metal'); [S.caixa(a,0,ZC+.05,.05,.30,.05,'metal') or S.caixa(a,0,ZC+.03,.07,.025,.44,'metal') for a in(-1.75,-.41)]
        for a in CADEIRAS: cadeira_espera(S,a,ZC)
    placa_casa(S,-1.08,1.60,F)
    with S.nome('relogio'): relogio(S,.24,2.12,F,r=.21,hora=4.5)
    bebedouro(S,.30,5.25)
    with S.nome('visor'):
        def vis(q): f=q.face=='frente'; d=np.hypot(q.u-q.w/2,q.v-1.52); fx(q,f&(d<.215),'metal',3); fx(q,f&(d<.18),'luz' if q.est.get('aceso',1) else 'casa2',4 if q.est.get('aceso',1) else 2); fx(q,f&(d<.18)&(q.v<1.44)&(np.abs(q.u-q.w/2)<.10),'casa',2); fx(q,f&(d<.18)&(np.mod(q.u-q.v*.6,.22)<.035),'papel',5); fx(q,f&q.ret(.10,.10,q.w-.10,.32),'metal',3)
        porta_parede(S,PORTA,F,0,w=.92,h=2.12,mat='gaveta',batente='preto',nome='porta',tex=vis,fora=('casa',4))
    quadro(S,PORTA,2.30,F,w=.86,h=.28,mat='preto',moldura='metal',texto='LAB',cor=('luz',4),alt=.153)
    # esquerda: planta, cartaz e revistas; direita: balcão com computador, sineta e prateleira
    n=len(S.pecas)      # a luz vem de fora da parede esquerda: quadro pendurado nela jogaria sombra no meio do piso
    quadro(S,ESQ,1.42,4.1,-90,w=.7,h=.95,mat='papel',tex=cartaz_raio); quadro(S,ESQ,1.45,2.6,-90,w=.9,h=.7,mat='azul',moldura='metal',tex=lambda q:(fx(q,(q.face=='frente')&(np.abs(q.v-.35-.16*np.exp(-((np.mod(q.u,.45)-.22)/.03)**2)+.1*np.exp(-((np.mod(q.u,.45)-.29)/.03)**2))<np.maximum(q.fv*.8,.014))&(q.u>.06)&(q.u<q.w-.06),'led',4)))
    for p in S.pecas[n:]: p.sombra=False
    with S.nome('planta'): vaso(S,-2.08,3.55,.20,.40,'preto'); planta_redonda(S,-2.08,3.55,alt=1.5,r=.2,h=.4,fr=.13,vaso='preto')
    with S.nome('balcao'):
        balcao(S,2.0,2.7,90,w=2.0,h=1.02,d=.62,mat='gaveta',tampo='tampo',faixa='preto'); monitor(S,2.05,2.35,1.02,-60,w=.5,h=.32,tela='ligada'); S.cilindro(1.86,1.02,3.1,.05,.02,'metal',.1); S.cilindro(1.86,1.04,3.1,.045,.04,'ambar',.1,r2=.012); papeis(S,1.95,3.42,1.02,80); vaso_redondo(S,1.95,1.95,1.02,.09,.13,'preto'); planta_redonda(S,1.95,1.95,1.02,alt=.42,r=.09,h=.13,fr=.05,vaso='preto')
    prateleira(S,DIR,1.75,2.7,90,w=1.3,mat='tampo')
    with S.nome('porta_guarda'): S.cilindro(-.05,0,FR+.42,.13,.48,'metal',.05,aberto=('topo',)); [S.caixa(-.05+a,.1,FR+.42+b,.03,.72,.03,c,tomba=g) for a,b,c,g in((-.03,.02,'vermelho',8),(.04,-.02,'azulao',-9),(.0,.04,'preto',3))]
    tapete(S,.35,FR+.55,1.3,.75,'preto','metal',.06)
    n=len(S.pecas)
    for a in(1.2,3.8): luminaria_tubo(S,-.1,a,w=2.2,forca=.10,raio=3.)
    for p in S.pecas[n:]: p.sombra=False      # a sombra dos tubos caía no meio do piso, sem dono
    if sol: S.sol=dict(dir=(-1,.62,-.55),panos=[(1.2,1.4,2.1,2.9),(2.25,1.4,3.15,2.9),(3.9,1.4,4.7,2.9)],forca=.20)
    from motor import cidade; S.ceu=cidade(S.cx,160,[(-99,('nuvem',4)),(30,('nuvem',3)),(80,('nuvem',2))],[('nuvem',1,60,11)],janelas=('nuvem',2)); S.livre=dict(x=(-2.1,2.1),y=(.25,2.8),z=(-1.2,5.)); return S
@ambiente('recepcao')
def _(): return recepcao(False)
@ambiente('recepcao_sol')
def _(): return recepcao(True)

# quarto da lembrança ------------------------------------------------------------------------------------------------------
@ambiente('quarto')
def _():
    S=Sala(cx=90,horiz=150,olho=.62); ramps_historia(); S.amb,S.forca=.24,.44
    rampa('pessego','#4A2A30','#7C4A44','#AE7258','#D29A70','#E8BE8E','#F6DEB2'); rampa('assoalho','#2E1A20','#4E2E2A','#744634','#966044','#B47E58','#D2A076'); rampa('roupa','#3A2E4A','#5E4E70','#8A7896','#B4A4B4','#D6CCCC','#F0EAE0')
    E_,D_,F_,T_=-1.9,1.9,4.2,2.6
    def pap(q,a,f,l): q.pinta(l&(np.mod(a,.30)<.15),soma=.09); q.pinta(l&(q.y<.13),cor=('papel',3)); q.pinta(l&q._fio(q.y,q.fv,.14,.01),cor=('papel',5)); s=np.hypot(np.mod(a+.15*np.mod(np.floor(q.y/.4),2),.30)-.15,np.mod(q.y,.4)-.2); fx(q,l&(s<np.maximum(.018,f*.8))&(q.y>.2),'pessego',5)
    def tab(q): t=q.face=='topo'; i=np.floor(q.z/.16).astype(int); q.pinta(t,soma=.05*(acaso_v(i,1,2)-.5)*2); q.pinta(t&(q.grade(q.z,q.fv,.16)|(np.mod(q.x+acaso_v(i,3)*1.7,1.7)<q.fu)),nivel=-1)
    S.comodo(E_,D_,F_,T_,frente=-.8,tex_esq=lambda q:pap(q,q.z,q.fu,q.face=='dir'),tex_fundo=lambda q:pap(q,q.x,q.fu,q.face=='frente'),tex_dir=lambda q:pap(q,q.z,q.fu,q.face=='esq'),tex_piso=tab,mat='pessego',mat_piso='assoalho',mat_teto='pessego')
    # tapete redondo, em anéis
    S.cilindro(-.15,0,2.75,1.15,.014,'roupa',tex=lambda q:[fx(q,(q.face=='topo')&(np.hypot(q.u-1.15,q.v-1.15)<r),c,n) for r,c,n in((1.15,'azulao',3),(1.02,'roupa',4),(.80,'vermelho',4),(.66,'roupa',4),(.40,'ambar',3),(.2,'roupa',5))],sombra=False)
    pc(S,.66,2.86,.014,giro=62,em_pe=True); cabo(S,[(.80,.10,3.05),(1.05,.02,3.3),(1.3,.02,3.9),(1.35,.3,4.18)],.018,'preto',2)
    mesa_escritorio(S,1.15,3.75,0,w=1.3,d=.6,h=.72,mat='madeira',gaveta=1); monitor(S,1.05,3.8,.72,0,w=.56,h=.36,tela='off'); teclado(S,1.05,3.56,.72); [S.cilindro(1.52+.02*i,.72,3.62,.012,.16+.02*i,c,.1) for i,c in enumerate(('vermelho','ambar','azulao'))]; S.cilindro(1.54,.72,3.62,.045,.09,'azulao',.1)
    # cama com a mesma manta xadrez que embrulha o paciente
    S.caixa(-1.45,0,3.55,.95,.24,1.4,'madeira',.02); S.caixa(-1.45,.24,3.55,.90,.16,1.36,'roupa',.05); S.caixa(-1.42,.27,3.35,1.0,.17,.95,'manta',.05,tex=lambda q:xadrez(q)); S.caixa(-1.45,.40,4.0,.6,.12,.3,'papel',.08); S.caixa(-1.45,0,4.17,.98,.86,.06,'madeira',.05)
    # abajur aceso numa mesinha, janela com lua, desenhos na parede, prateleira
    S.caixa(-.72,0,3.98,.38,.46,.34,'madeira',.06,tex=lambda q:(q.pinta((q.face=='frente')&q.fioh(q.h*.5),nivel=-1),fx(q,(q.face=='frente')&(np.hypot(q.u-q.w/2,np.abs(q.v-q.h/2)-.11)<.018),'ambar',3)))
    S.cilindro(-.72,.46,3.98,.06,.03,'vermelho',.1); S.cilindro(-.72,.49,3.98,.018,.14,'vermelho',.1); S.cilindro(-.72,.62,3.98,.15,.20,'luz',r2=.09,sombra=False,tex=lambda q:(fx(q,np.ones(len(q.u),bool),'luz',3),fx(q,q.v<.10,'luz',4))); S.lampada(-.72,.75,3.75,.42,2.2)
    def noite(q,f): fx(q,f,'azulao',1); fx(q,f&(q.v<.35),'azulao',2); fx(q,f&(np.hypot(q.u-.62,q.v-.62)<.10)&(np.hypot(q.u-.57,q.v-.66)>.09),'luz',5); i,j=np.floor(q.u/.05).astype(int),np.floor(q.v/.05).astype(int); fx(q,f&(acaso_v(i,j,4)>.93),'luz',4)
    janela(S,.05,1.22,F_,w=.9,h=.85,mat='papel',vidro=noite); [S.caixa(.05+a*.56,1.02,F_-.09,.24,1.2,.07,'vermelho',.05,tex=lambda q:q.pinta(np.mod(q.u,.08)<.035,nivel=-1)) for a in(-1,1)]; S.caixa(.05,2.18,F_-.09,1.5,.04,.05,'madeira')
    def rab(k):
        def t(q):
            f=q.face=='frente'
            if k==0: fx(q,f&(np.hypot(q.u-.10,q.v-.24)<.05),'ambar',3); fx(q,f&q.ret(.16,.05,.30,.17),'vermelho',3); fx(q,f&(q.v>.17)&(q.v<.17+(.08-np.abs(q.u-.23))),'azulao',3); fx(q,f&(q.v<.05)&(q.v>.03),'verde',4)
            else: fx(q,f&q.ret(.08,.08,.22,.18),'dino',3); fx(q,f&q.ret(.18,.16,.28,.24),'dino',3); fx(q,f&q.ret(.09,.04,.12,.09),'dino',2); fx(q,f&q.ret(.18,.04,.21,.09),'dino',2); fx(q,f&(np.hypot(q.u-.25,q.v-.21)<.012),'preto',0)
        return t
    quadro(S,1.0,1.42,F_,w=.36,h=.30,mat='papel',moldura='papel',tex=rab(0)); quadro(S,1.48,1.36,F_,w=.36,h=.30,mat='papel',moldura='papel',tex=rab(1))
    # brinquedos espalhados, em camadas
    for a,b,h,c in((-.95,3.35,0,'vermelho'),(-.80,3.33,0,'azulao'),(-.88,3.34,.13,'ambar')): S.caixa(a,h,b,.13,.13,.13,c,.05,giro=10,tex=lambda q:q.pinta((q.face=='frente')&q.moldura(.02,.02,q.w-.02,q.h-.02),nivel=1))
    torno(S,1.28,0.,2.35,[(0,.03),(.02,.08),(.07,.12),(.13,.13),(.19,.115),(.24,.07),(.26,.02)],'vermelho',.05)
    with S.em(-.98,2.12,0,-24): S.caixa(0,.035,0,.26,.06,.13,'azulao',.05); S.caixa(-.02,.095,0,.13,.05,.11,'vidro',.05); [S._põe('cil',a,.0,b,.03,(.035,.035,.03),'preto',.1,None,True,None,0,-90,0,arco=None,furo=0.,aberto=()) for a in(-.08,.08) for b in(-.07,.07)]
    for a,b,c,g in((.62,2.2,'vermelho',20),(.74,2.12,'ambar',-35),(.50,2.08,'verde',70)): S.caixa(a,0,b,.15,.018,.018,c,.15,giro=g)
    S.livre=dict(x=(-1.6,1.6),y=(.1,2.3),z=(-.6,3.6)); return S

# dentro do computador: dez vezes maior, a torre em pé vista de dentro para a frestinha --------------------------------------------
FR_X,FR_Y=.98,1.12
@ambiente('dentro')
def _():
    S=Sala(cx=90,horiz=150,olho=1.15); ramps_historia(); S.amb,S.forca=.17,.24; Z=4.5
    rampa('chapa','#12131C','#1E212E','#2E3342','#444B5A','#636B78','#8C9298'); rampa('assoalho','#2E1A20','#4E2E2A','#744634','#966044','#B47E58','#D2A076'); rampa('pessego','#4A2A30','#7C4A44','#AE7258','#D29A70','#E8BE8E','#F6DEB2')
    k=dict(sombra=False); E_,D_=-1.75,1.75
    def piso(q):
        t=q.face=='topo'; q.pinta(t&(q.grade(q.x,q.fu,.7)),nivel=-1); r=np.hypot(np.mod(q.x+.35,.7)-.35,np.mod(q.z,1.2)-.6); fx(q,t&(r<.06),'chapa',4); fx(q,t&(r<.06)&(np.abs(q.x-np.floor(q.x/.7+.5)*.7)<.015),'chapa',1)
        d=(q.z>2.0)&(np.abs(q.x)<FR_X*(1-(Z-q.z)*.10)); fx(q,t&d&(q.z>2.9),'pessego',2); fx(q,t&d&(q.z>3.7),'pessego',3)      # a luz do quarto entra pelo chão
    S.caixa(0,-.1,2.4,4,.1,4.4,'chapa',tex=piso,**k)
    def placa(q):
        f=q.face=='dir'; fx(q,f,'placa_mae',1); fx(q,f&(np.mod(q.y,.22)<np.maximum(q.fv,.03))&(acaso_v(np.floor(q.y/.22).astype(int),np.floor(q.z/.6).astype(int),2)>.35),'placa_mae',3); fx(q,f&(np.mod(q.z,.31)<np.maximum(q.fu,.03))&(acaso_v(np.floor(q.z/.31).astype(int),np.floor(q.y/.5).astype(int),5)>.5),'placa_mae',2)
    S.caixa(E_-.05,0,2.4,.1,3.4,4.4,'placa_mae',tex=placa,**k)
    for y,z,w,h,m in((.5,3.3,.8,.5,'preto'),(1.5,3.6,.5,.5,'chapa'),(1.6,2.6,.7,.4,'preto'),(.35,2.2,.5,.6,'preto')): S.caixa(E_+.06,y,z,.12,h,w,m,.1,tex=lambda q:(fx(q,(q.face=='dir')&q.ret(.08,q.h*.45,q.w*.6,q.h*.45+.04),'papel',2),fx(q,(q.face=='dir')&(np.hypot(q.u-.08,q.v-q.h+.08)<.03),'papel',3)))
    for i in range(4): S._põe('cil',E_+.14,.12+.0*i,2.75+.28*i,.24,(.09,.09,.24),'azulao',.1,lambda q:fx(q,q.face=='topo','metal',4),True,None,0,0,-90,arco=None,furo=0.,aberto=())
    S.caixa(D_+.05,0,2.4,.1,3.4,4.4,'chapa',.12,tex=lambda q:fx(q,(q.face=='esq')&(np.hypot(np.mod(q.z,.3)-.15,np.mod(q.y+.15*np.mod(np.floor(q.z/.3),2),.3)-.15)<.07)&(q.y>.9)&(q.y<2.6),'chapa',0),**k); S.caixa(0,3.2,2.4,4,.1,4.4,'chapa',-.1,**k)
    # a frente, por dentro: grade em cima com luz passando e a abertura rente ao chão
    def fr(q): f=q.face=='frente'; q.pinta(f&q.moldura(0,0,q.w,q.h,.04),nivel=1)
    with S.junto():
        S.caixa(-(FR_X+1.8)/2,0,Z,1.8-FR_X,3.3,.10,'chapa',.02,tex=fr,**k); S.caixa((FR_X+1.8)/2,0,Z,1.8-FR_X,3.3,.10,'chapa',.02,tex=fr,**k)
        S.caixa(0,FR_Y,Z,2*FR_X,3.3-FR_Y,.10,'chapa',.02,tex=lambda q:[fx(q,(q.face=='frente')&q.ret(.35,.55+.24*i,q.w-.35,.64+.24*i),'pessego',3 if i%2 else 4) for i in range(5)],**k)
    for a in(-FR_X-.03,FR_X+.03): S.caixa(a,0,Z-.06,.07,FR_Y+.06,.06,'chapa',.25,**k)
    S.caixa(0,FR_Y,Z-.06,2*FR_X+.13,.07,.06,'chapa',.25,**k)
    # lá fora: assoalho e parede quentes, fora de foco
    S.caixa(0,-.11,7.5,10,.10,5.9,'assoalho',.18,tex=lambda q:q.pinta((q.face=='topo')&q.grade(q.x,q.fu,1.2),nivel=-1),**k); S.caixa(0,0,10.4,12,5,.1,'pessego',.12,tex=lambda q:q.pinta(np.mod(q.x,1.6)<.8,soma=.1),**k); S.lampada(0,1.2,5.4,.55,3.6); S.lampada(0,.7,3.9,.22,2.4)
    # fios que pendem e poeira
    cabo(S,[(-1.2,3.2,3.4),(-1.1,2.3,3.3),(-.6,1.95,3.2),(.1,2.2,3.3),(.5,3.2,3.4)],.09,'vermelho',3); cabo(S,[(.7,3.2,2.9),(.9,2.1,2.9),(1.35,1.6,3.1),(1.6,1.0,3.3),(1.66,.0,3.4)],.08,'ambar',2); cabo(S,[(-1.6,3.2,2.6),(-1.3,2.6,2.6),(-1.2,3.2,2.5)],.08,'azulao',3)
    for i,(a,b) in enumerate(((-1.02,3.52),(-.48,3.72),(-.74,3.12))):
        with S.nome(f'bol{i+1}'): S.cilindro(a,0,b,.30,.11,'biscoito',.12,giro=i*40,tex=lambda q,i=i:([fx(q,(q.face=='topo')&(np.hypot(q.u-.30-.18*np.cos(j*2.4+i),q.v-.30-.18*np.sin(j*2.4+i))<.040),'biscoito',1) for j in range(6)],q.pinta((q.face=='lado')&(q.v<.03),nivel=-1)))
    for a,b,r in((1.1,3.9,.10),(1.25,3.75,.07),(-1.4,2.6,.09)): S.cilindro(a,0,b,r,r*.7,'metal',-.05,r2=r*.5)
    S.livre=dict(x=(-1.4,1.4),y=(.2,2.9),z=(-.5,3)); return S

@ambiente('so_pc')
def _():
    """Só o computador deitado, sem lugar nenhum: dele sai o recorte usado na frente dos closes (video.figura_pc)."""
    S=Sala(cx=90,horiz=150,olho=.5); ramps_historia(); S.amb,S.forca=.31,.52; pc(S,0,1.2,0); S.livre=None; return S

# a bandeja de perto, sobre o piso da recepção -------------------------------------------------------------------------------
@ambiente('bandeja')
def _():
    S=Sala(cx=90,horiz=150,olho=1.0); ramps_casa(); ramps_historia(); S.amb,S.forca=.31,.52
    def piso(q): t=q.face=='topo'; i,j=np.floor(q.x/.5).astype(int),np.floor(q.z/.5).astype(int); fx(q,t,'piso_casa',2); fx(q,t&((i+j)%2==0),'piso_casa',1); fx(q,t&(np.abs(q.x-.1)<.05),'vermelho',2)
    S.caixa(0,-.1,0,12,.1,12,'piso_casa',tex=piso,sombra=False)
    with S.nome('band'),S.em(0,.62,1.02):
        S.caixa(0,0,0,.50,.014,.34,'metal',.10,tex=lambda q:(q.pinta(q.face=='topo',cor=('metal',4)),fx(q,(q.face=='topo')&(np.mod(q.u+q.v*.7,.26)<.035),'metal',5),fx(q,(q.face=='topo')&(np.mod(q.u+q.v*.7-.05,.26)<.010),'metal',5)))
        with S.junto():
            for a in(-1,1): S.caixa(a*.25,0,0,.014,.036,.34,'metal',.14); S.caixa(0,0,a*.17,.514,.036,.014,'metal',.14)
        for i,(a,b) in enumerate(((-.155,-.03),(-.055,.045),(-.045,-.075))):
            S.cilindro(a,.015,b,.046,.016,'biscoito',.06,tex=lambda q,i=i:([fx(q,(q.face=='topo')&(np.hypot(q.u-.046-.027*np.cos(j*2.4+i),q.v-.046-.027*np.sin(j*2.4+i))<.0065),'biscoito',1) for j in range(6)]))
    S.livre=dict(x=(-2,2),y=(.2,3),z=(-2,3)); return S
