"""Lugares de «Com quem eu falo?»: a padaria (vazia, em obra, pronta, com pão), a rua (tarde e madrugada) e a sala da Lotus com as três pastas.
A padaria é UMA sala só, montada por padaria(estado): as paredes, o forno e as janelas nunca saem do lugar; mudam a cor, a luz e o que há dentro."""
from salas import *
import fonte
from acervo.lugares.padaria import JANELAS, banho
from acervo.lugares.salas_vestidas import PASTAS
from acervo.objetos.padaria import DIR, ESQ, FIXAS, FRENTE, FUNDO, TETO, assadeira, balcao_vidro, bolas, caixa_registradora, caixilho, cesto, fileira, lousa, mesa_massa, parede_frente, porta_loja, prateleiras, saco, tinge
PORTA=(.35,1.45,2.3); VITRINE=(-1.85,.75,.0,2.35)        # x0, x1, altura | x0, y0, x1, y1 na parede da frente

# peças ------------------------------------------------------------------------------------------------------------
def forno(S,x,z,w=1.75,d=1.1,h=2.1,vazia=False):
    """Forno de tijolo com boca em arco; z = parede das costas. estado={'forno': dict(fogo=0..1)}; a porta de ferro é 'porta_forno' (y sobe e desce)."""
    cx,cy,r=w/2,1.02,.40
    def t(q):
        f=q.face=='frente'; fi=np.floor(q.v/.11).astype(int); a=q.u+.11*np.mod(fi,2); s=acaso_v(np.floor(a/.22).astype(int),fi,3)
        lat=q.face!='topo'; q.pinta(lat&(s>.72),soma=.09); q.pinta(lat&(s<.18),soma=-.10); q.pinta(lat&(q.grade(q.v,q.fv,.11)|(np.mod(a,.22)<q.fu)),nivel=-1)
        dx,dy=q.u-cx,q.v-cy; b=f&(np.abs(dx)<r)&(dy>-.12)&((dy<0)|(dx*dx+dy*dy<r*r)); R=np.hypot(dx,np.maximum(dy,0)); arco=f&~b&(np.where(dy>=0,R,np.abs(dx))<r+.15)&(dy>-.12)
        an=np.where(dy>=0,np.arctan2(dy,dx),0.); q.pinta(arco,cor=('barro',4)); q.pinta(arco&((np.mod(an,.314)<q.fu/r)&(dy>=0)|(np.mod(dy,.13)<q.fv)&(dy<0)),cor=('barro',2)); q.pinta(arco&(np.where(dy>=0,R,np.abs(dx))<r+q.fu),cor=('barro',1))
        g=q.est.get('fogo',0. if vazia else .8); fx(q,b,'preto',0)
        if g>0:
            fx(q,b&(dy<.26*g),'brasa',0); fx(q,b&(dy<.13*g+.03*np.sin(dx*17)),'brasa',1); fx(q,b&(dy<.05*g+.05*np.sin(dx*23+q.est.get('chama',0.))),'brasa',2); fx(q,b&(dy<-.02+.04*np.sin(dx*31+1+q.est.get('chama',0.)*1.7)),'brasa',3)
        else: fx(q,b&(dy<-.05),'cinza',1)
        lj=f&(np.abs(dx)<r+.22)&(dy<=-.12)&(dy>-.21); q.pinta(lj,'azul_',soma=.10); fx(q,f&(np.abs(dx)<.30)&(q.v>.18)&(q.v<.58),'preto',1); q.pinta(f&(np.abs(np.hypot(0*dx,dy+.0)-9)<0),nivel=0)
        if not vazia:
            for i in range(3): fx(q,f&(np.abs(dx-(-.18+i*.18))<.075)&(q.v>.20)&(q.v<.20+.10+.02*i),'marrom',3-i%2); fx(q,f&(np.hypot(dx-(-.18+i*.18),q.v-.40)<.06),'tabua',3+i%2)
        elif True: q.pinta(f&(np.hypot(dx+.55,(q.v-1.55)*.7)<.13),nivel=-1)
    with S.em(x,z,0,0):
        with S.nome('forno'): S.caixa(0,0,-d/2,w,h,d,'barro',.02,tex=t); S.caixa(0,h,-d/2,w+.12,.09,d+.10,'azul_',.04); S.caixa(0,h+.09,-d*.42,.8,TETO-h-.09,.55,'barro',-.02,tex=lambda q:q.pinta((q.face!='topo')&(q.grade(q.v,q.fv,.11)|(np.mod(q.u+.11*np.mod(np.floor(q.v/.11),2),.22)<q.fu)),nivel=-1))
        if not vazia: S.lampada(0,1.0,-d-.25,.22,1.5)
def _placa_img(px=140,simples=False):
    """Placa da casa em pixels 1:1: flor facetada oficial + LOTUS (branco) SQUAD (vermelho) + a linha da marca."""
    import marca_lotus as ml
    if simples:      # vista de longe (plano aberto): só cabem a flor e o nome
        s,m=ml.flor(24); w,h=76,44; I=np.zeros((h,w,3),np.float32)+hexs('#15161F')[0]; ml.borda(I,1); a=(w-24)//2; I[4:4+s.shape[0],a:a+24][m]=s[m]; ml.nome(I,w//2,h-13,'p'); return I
    s,m=ml.flor(46); w,h=140,102; I=np.zeros((h,w,3),np.float32)+hexs('#15161F')[0]; ml.borda(I,2); a=(w-46)//2; I[7:7+s.shape[0],a:a+46][m]=s[m]; ml.nome(I,w//2,52,'g'); ml.linha(I,w//2,75,'TECNOLOGIA'); ml.linha(I,w//2,86,'COM PROPÓSITO'); return I
def placa_casa(S,x=.05,y=2.24,z=5.55,w=1.42):
    """A placa pendurada por duas correntes onde estava a faixa. estado={'placa': dict(tomba=, y=), ...}; dict(longe=1) usa o desenho do plano aberto."""
    perto,longe=_placa_img(),_placa_img(simples=True); h=w*perto.shape[0]/perto.shape[1]; h2=w*longe.shape[0]/longe.shape[1]
    with S.nome('placa',pivo=(x,y+h,z)):
        with S.nome('placa_perto'): S.caixa(x,y,z,w,h,.05,'preto',.05,tex=lambda q:q.imagem(q.face=='frente',perto)); [S.caixa(x+a*w*.38,y+h,z,.02,TETO-y-h,.02,'metal',.1,sombra=False) for a in (-1,1)]
        with S.nome('placa_longe'): S.caixa(x,y+h-h2*1.36,z,w*1.36,h2*1.36,.05,'preto',.05,tex=lambda q:q.imagem(q.face=='frente',longe),sombra=False); [S.caixa(x+a*w*.38,y+h,z,.02,TETO-y-h,.02,'metal',.1,sombra=False) for a in (-1,1)]
    def mao_(q):
        a=q.u-.09; b=q.v-.07; f=q.face=='frente'; fx(q,f,'massa',5)
    with S.nome('marca_mao',pivo=(x+.50,y+.70,z-.035)):
        P=S.caixa(x+.50,y+.60,z-.035,.20,.22,.006,'massa',tex=mao_,sombra=False)
        def fora(p):
            a=p[:,0]-(x+.50); b=p[:,1]-(y+.60); m=(a/.058)**2+((b-.065)/.062)**2<1
            for i,(dx,top) in enumerate(((-.048,.165),(-.016,.195),(.016,.200),(.048,.180))): m|=(np.abs(a-dx-(b-.1)*dx*1.2)<.0125)&(b>.06)&(b<top)
            m|=(np.abs(b-.075-(a-.05)*.7)<.014)&(a>.04)&(a<.095); return ~m
        vazar(P,fora)
    S.controles['ver_placa']=lambda v:{'placa_perto':dict(visivel=v==1),'placa_longe':dict(visivel=v==2)}
def faixa(S,x=.05,y=2.30,z=5.55,w=3.0,h=.94):
    """«INAUGURA EM 15 DIAS» presa por dois cantos. estado={'faixa': dict(tomba=-..)} cai girando no canto direito."""
    def t(q):
        f=q.face=='frente'; letreiro(q,f,'INAUGURA',('friso',2) if 0 else ('vermelho',3),.40,y=h*.70,tam='g'); letreiro(q,f,'EM 15 DIAS',('preto',2),.40,y=h*.26,tam='g'); q.pinta(f&q.moldura(.05,.05,q.w-.05,q.h-.05,.02),cor=('vermelho',3)); q.pinta(f&(np.abs(np.mod(q.u+.1,.5)-.25)<q.fu*.5),soma=-.02)
    with S.nome('faixa',pivo=(x+w/2-.05,y+h,z)):
        S.caixa(x,y,z,w,h,.02,'papel',.14,tex=t)
    with S.nome('fita'): S.caixa(x-w/2+.06,y+h-.10,z-.015,.18,.12,.01,'compensado',.2,tomba=35,sombra=False)
    for a in (-1,1): S.caixa(x+a*(w/2-.08),y+h,z,.015,TETO-y-h,.015,'preto',.2,sombra=False)

# a sala -----------------------------------------------------------------------------------------------------------
CEU=dict(vazia=(['#5E6670','#747B82','#8A9094','#A0A4A4','#B4B5B0','#C6C4BA'],['#4E545E','#5E646C','#6E7378','#80848470'[:7],'#92948F','#A4A49A']),
 pronta=(['#241C40','#3E2A58','#6A3E66','#A85A62','#E08A58','#F8C070'],['#1A1530','#261C3C','#36284C','#4C355A','#6A4664','#8C5C68']),
 pao=(['#4F9AC0','#74B2CC','#9CCAD4','#C6DED6','#EDE8CC','#FBF0CC'],['#6A5A6A','#8A7278','#A88E88','#C4AA98','#DCC6AA','#F0DEBE']))
def padaria(estado):
    """estado: 'vazia', 'obra', 'pronta' ou 'pao'."""
    vz=estado=='vazia'; ob=estado=='obra'; pao=estado=='pao'; ms=estado=='massa'; tinge(estado); rampa('ceup',*CEU['vazia' if vz else 'pao' if pao or ob else 'pronta'][0]); rampa('prediop',*CEU['vazia' if vz else 'pao' if pao or ob else 'pronta'][1])
    S=Sala(cx=90,horiz=158,olho=1.55); S.amb,S.forca=(.27,.50) if vz else (.25,.50) if not pao else (.29,.54)
    def par(q):
        """Azulejo até 1,20 m, friso e reboco em cima: o mesmo desenho nas quatro paredes."""
        lado=(q.face=='dir')|(q.face=='esq'); f=lado|(q.face=='frente')|(q.face=='tras'); a=np.where(lado,q.z,q.x); z_=q.y<1.18; i,j=np.floor(a/.20).astype(int),np.floor(q.y/.20).astype(int); s=acaso_v(i,j,6)
        q.pinta(f&z_,'azul_'); q.pinta(f&z_&(s>.86),soma=.06); q.pinta(f&z_&(s<(.16 if vz else .06)),soma=-.10); q.pinta(f&z_&(q.grade(a,q.fu,.20)|q.grade(q.y,q.fv,.20)),nivel=-1)
        q.pinta(f&(q.y>=1.18)&(q.y<1.27),cor=('friso',3)); q.pinta(f&(np.abs(q.y-1.27)<q.fv*.6),cor=('friso',4)); q.pinta(f&(q.y<.10),cor=('friso',1))
        if vz:
            fal=f&z_&(((i==-4)&(j<3))|((i==-3)&(j==1))|((i==7)&(j>2))|((i==21)&(j<4))|((i==22)&(j<2))|((i==14)&(j==4))); q.pinta(fal,'gesso',soma=-.14); q.pinta(fal&(s>.5),soma=.05)
            for c,h,r1,r2,t in ((-.3,2.2,.55,.36,-.06),(1.6,2.7,.45,.5,.07),(3.4,2.0,.5,.4,-.07),(5.9,2.4,.4,.55,-.06),(4.6,2.8,.6,.25,.07),(-1.9,2.9,.4,.3,.07)): w=.12*np.sin(a*9+h)+.10*np.sin(q.y*11+c); q.pinta(f&(q.y>1.3)&(((a-c)/r1)**2+((q.y-h)/r2)**2+w<1),soma=t)
            cr=f&(q.y>1.3)&(np.abs(a-(.8+.10*np.sin(q.y*7)+.05*np.sin(q.y*19)))<q.fu*.6)&(q.y>2.1); q.pinta(cr,nivel=-1)
        else: q.pinta(f&(np.abs(q.y-2.95)<np.maximum(q.fv*.6,.014)),cor=('friso',3))
    def piso(q):
        f=q.face=='topo'; l=.42; i,j=np.floor(q.x/l).astype(int),np.floor(q.z/l).astype(int); e=(i+j)%2==0; s=acaso_v(i,j,1); q.pinta(f&e,'pisob'); q.pinta(f&(s>.8),soma=.05); q.pinta(f&(s<.15),soma=-.06); q.pinta(f&(q.grade(q.x,q.fu,l)|q.grade(q.z,q.fv,l)),nivel=-1)
        if vz: g=acaso_v(np.floor(q.x/.07).astype(int),np.floor(q.z/.07).astype(int),9); q.pinta(f&(g>.988),cor=('gesso',4)); q.pinta(f&(g<.012),nivel=-1)
    def teto(q): v=q.grade(q.z,q.fv,1.4,.16,.5); q.pinta(~v,cor=('forrop',1 if vz else 2)); q.pinta(~v&(np.mod(q.x,.32)<q.fu),cor=('forrop',0 if vz else 1)); q.pinta(v,cor=('forrop',2 if vz else 3)); q.pinta(q.grade(q.z,q.fv,1.4,0,.66),cor=('forrop',0))
    S.comodo(esq=ESQ,dir=DIR,fundo=FUNDO,teto=TETO,vaos_esq=JANELAS,tex_fundo=par,tex_esq=lambda q:(par(q),q.pinta((q.face!='dir'),'papel')),tex_dir=par,tex_piso=piso,tex_teto=teto,mat='gesso',mat_piso='pisoa',mat_teto='forrop')
    S.fecha(frente=FRENTE,mat='gesso',tex_dir=par,so=())
    parede_frente(S,FRENTE,vz,par,nova=pao)
    panos=[p for J in JANELAS for p in janela_esq(S,J,2,2,mat='marrom' if not vz else 'tabua')]
    S.sol=dict(dir=(-1,.62,-.18),panos=panos,forca=.40) if pao or ob else None
    S.ceu=cidade(S.cx,166,[(-99,('ceup',5)),(10,('ceup',4)),(26,('ceup',3)),(48,('ceup',2)),(80,('ceup',1)),(120,('ceup',0))],[('prediop',3,30,9),('prediop',1,18,7)],janelas=('luz',2) if estado=='pronta' else ('prediop',4))
    # rua que se vê pela porta e pela vitrine, atrás da câmera
    k=dict(sombra=False); S.caixa(0,-.16,FRENTE-3.2,14,.12,6,'calcada',.02 if not estado=='pronta' else -.12,tex=lambda q:q.pinta(q.grade(q.x,q.fu,.6)|q.grade(q.z,q.fv,.6),nivel=-1),**k)
    S.caixa(-1.5,-.2,FRENTE-6.2,16,3.6,.3,'prediop',.0,tex=lambda q:(q.pinta((q.face=='tras')&(np.mod(q.u,1.6)<.8)&(np.mod(q.v,1.5)>.6)&(np.mod(q.v,1.5)<1.25),nivel=1),q.pinta((q.face=='tras')&(np.mod(q.u,3.2)<q.fu*1.2),nivel=-1)),**k); arvore(S,-1.0,FRENTE-3.6,alt=3.2,copa=1.0)
    forno(S,-1.22,FUNDO,vazia=vz)
    if vz:
        balcao_vidro(S,1.22,5.35,sujo=True)
        faixa(S)
        for a in ((-1.75,2.55,12,.55,.42,.48,0.),(-1.72,2.6,-9,.46,.34,.40,.42),(-1.62,3.35,-20,.44,.30,.36,0.)): caixa_papelao(S,a[0],a[1],a[2],a[3],a[4],a[5],y=a[6],aberta=a[6]>0)
        caixa_papelao(S,1.05,5.30,8,.42,.30,.34,y=1.06); caixa_papelao(S,1.72,3.0,14,.50,.40,.44); caixa_papelao(S,1.80,2.35,-12,.42,.30,.38,aberta=True)
        for a in ((-1.75,4.75,0),(-1.30,4.95,20),(-1.78,5.25,-15)): saco(S,*a)
        saco(S,-1.55,5.0,8,.55,.9)
        with S.nome('escada'): escada(S,1.55,4.25,-25,h=1.7,degraus=5)
        for i,pts in enumerate((((2.19,2.35,3.4),(2.10,2.30,3.42),(2.04,1.95,3.5),(2.06,1.62,3.46),(1.98,1.50,3.4)),((2.19,2.35,3.45),(2.06,2.38,3.5),(1.94,2.10,3.62),(1.98,1.86,3.7)),((2.19,2.32,3.36),(2.08,2.05,3.25),(2.10,1.74,3.18),(2.02,1.66,3.12)))):
            with S.nome(f'fio{i}'): cabo(S,pts,.028,('vermelho','preto','azul')[i],(3,1,4)[i])
        S.caixa(2.19,2.24,3.41,.03,.20,.20,'preto',-.1,**k)
        for i,pts in enumerate((((.55,3.3,3.2),(.55,3.0,3.2),(.62,2.8,3.25),(.58,2.62,3.2)),((.48,3.3,3.2),(.44,3.05,3.2),(.36,2.92,3.15)))): cabo(S,pts,.024,'preto',1)
        S.cilindro(.58,2.50,3.2,.045,.09,'cinza',.1,sombra=False)
        S.cilindro(-.55,0,2.35,.14,.26,'metal',.05,r2=.16,tex=lambda q:q.pinta((q.face=='lado')&(q.v>.2),'papel')); S.caixa(.4,0,6.4,.9,.05,.6,'compensado',.05,giro=12); papeis(S,.75,2.6,0.,25,2)
    else:
        balcao_vidro(S,1.22,5.35,pao=pao); caixa_registradora(S,1.02,5.33); mesa_massa(S,-1.22,4.95); prateleiras(S,1.18,FUNDO,1.95,pao=pao); lousa(S)
        with S.nome('ap'): wifi_teto(S,.55,3.6,r=.15)
        for i,z in enumerate((1.3,2.9,4.5,6.1)):
            with S.nome(f'luz{i}'): luminaria(S,(-.60,.95,-1.12,1.30)[i],z,2.52,r=.20,h=.18,mat='friso',forca=.24,raio=2.6)
        S.controles['fila']=lambda v:{f'luz{i}':dict(luz=float(np.clip(v-i,0,1))) for i in range(4)}
        cesto(S,1.95,4.72,r=.18,h=.34); cesto(S,1.92,4.25,r=.15,h=.28)
        if pao: fileira(S,1.95,.22,4.72,.34,'baguete',semente=2); fileira(S,1.92,.18,4.25,.26,'baguete',semente=6)
        planta(S,-1.85,1.55,1.25,pote='marrom');
        with S.nome('mesinha'): mesa_redonda(S,1.62,2.35,r=.36,mat='tabua'); banco(S,1.28,1.85,h=.5,r=.17,mat='tabua')
        torno(S,1.62,.74,2.35,[(0,.05),(.10,.07),(.16,.03)],'friso',.05)
        # rede: canaleta e cabo da parede até o balcão
        cabo(S,((2.17,3.05,3.6),(2.17,3.05,5.3),(2.17,1.25,5.3)),.03,'papel',3);
        if ob:
            with S.nome('escada'): escada(S,1.45,3.9,20,h=1.3,degraus=4)
            caixa_papelao(S,-1.7,2.5,12,.5,.38,.44); caixa_papelao(S,-1.68,2.5,-8,.4,.28,.34,y=.38,aberta=True); caixa_ferramentas(S,.75,3.35,-20); gabinete(S,-1.42,4.80,.86,28,aberto=True); teclado(S,-1.0,4.75,.86,-6);  saco(S,-1.8,4.0); bobina(S,-.5,2.9,40,r=.2,larg=.2)
            with S.nome('cabo_novo'): cabo_marca(S,((2.16,2.6,2.6),(2.16,2.6,4.3),(2.16,1.9,4.3)),.07)
        # parede da rua, vista no contraplano
        relogio(S,.17,2.55,FRENTE,180,r=.19,hora=8. if pao else 5.83 if estado=='pronta' else 15.2,mat='marrom'); quadro(S,1.83,1.45,FRENTE,180,w=.5,h=.62,mat='papel',moldura='tabua',tex=lambda q:(fx(q,(q.face=='frente')&(((q.u-.25)/.16)**2+((q.v-.28)/.10)**2<1),'pao',3),fx(q,(q.face=='frente')&(((q.u-.22)/.10)**2+((q.v-.31)/.04)**2<1),'pao',4)))
        with S.nome('banco_janela'): S.caixa(-.95,.42,FRENTE+.26,1.7,.06,.40,'tabua',.05); [S.caixa(a,0,FRENTE+.26,.07,.42,.34,'marrom') for a in (-1.7,-.2)]
        for a,r in ((-1.62,.11),(-1.32,.09)): vaso_redondo(S,a,FRENTE+.02,.76,r,.2,'friso')
        prateleiras(S,-ESQ*0+1.83,FRENTE,.6,(1.05,),180) if 0 else None
        if pao: placa_casa(S)
        if ms: assadeira(S); bolas(S,((-1.72,4.80,.13),(-1.46,5.10,.085),(-1.42,4.72,.07)))
    S.livre=dict(x=(ESQ+.2,DIR-.2),y=(.2,TETO-.15),z=(FRENTE+.15,FUNDO-.4)); return S

# a rua ------------------------------------------------------------------------------------------------------------
Z0=4.6; 
def rua(hora,fria=False):
    """hora: 'tarde' (quente) ou 'alva' (azul-arroxeada, janela acesa). Fachadas em z=4,6; calçada de 2,2 a 4,6; asfalto na frente."""
    alva=hora=='alva'; tinge('pronta'); rampa('creme',*FIXO['creme']); rampa('verdao','#12211E','#1E3A32','#2F5A48','#4A7C5E','#74A078','#A8C49A'); rampa('lilas','#2E2436','#523E56','#7C6076','#A08492','#C2A8AC','#E0CCC4'); rampa('marrom',*FIXAS['marrom'])
    S=Sala(cx=90,horiz=176,olho=1.5); S.amb,S.forca=(.30,.52) if not alva else (.20,.26)
    rampa('ceur',*(('#6A4A6E','#A8606A','#DC8A5E','#F2B46C','#F9D690','#FDEDBE') if not alva else ('#141430','#23214A','#3C3264','#64487A','#A0647E','#DC9478')))
    exterior(S,rua=(-2.4,2.2),larg=44,longe=24,cidade_=False); S.alcance=5.
    S.ceu=cidade(90,180,[(-99,('ceur',5)),(14,('ceur',4)),(40,('ceur',3)),(74,('ceur',2)),(112,('ceur',1)),(150,('ceur',0))],[('lilas',2 if not alva else 1,40,11),('lilas',1 if not alva else 0,24,8)],janelas=('luz',2) if alva else ('lilas',3))
    vx0,vy0,vx1,vy1=VITRINE; px0,px1,ph=PORTA; e=.3
    fachada(S,0,Z0,4.8,4.7,mat='creme',vaos=[VITRINE,(px0,0,px1,ph)])
    # vizinhos: cada um com a sua cor, altura e porta
    fachada(S,-4.55,Z0,4.3,5.6,mat='tijolo',tijolo=True); fachada(S,4.5,Z0+.0,4.2,5.2,mat='verdao'); fachada(S,8.7,Z0,4.2,4.4,mat='lilas'); fachada(S,13.4,Z0,5.2,6.0,mat='tijolo',tijolo=True); fachada(S,-9.0,Z0,4.6,4.6,mat='creme')
    k=dict(sombra=False)
    def grade_(q): q.pinta((q.face=='frente')&(np.mod(q.v,.11)<q.fv),nivel=-1); q.pinta((q.face=='frente')&(np.mod(q.v,.11)>.075),nivel=1)
    S.caixa(-4.7,.02,Z0-.03,2.3,2.4,.06,'metal',tex=grade_); S.caixa(-4.7,2.42,Z0-.10,2.5,.26,.2,'aco'); letra=lambda s,c,a:(lambda q:(letreiro(q,q.face=='frente',s,c,a),q.pinta((q.face=='frente')&q.moldura(0,0,q.w,q.h,.03),nivel=1)))
    S.caixa(-4.7,2.86,Z0-.06,2.0,.44,.12,'preto',tex=letra('CHAVEIRO',('ambar',4),.24)); S.caixa(4.1,2.75,Z0-.06,1.9,.46,.12,'papel',tex=letra('FLORES',('verdao',2),.26))
    vid=lambda q,f:(fx(q,f,'vidro',2 if not alva else 0),fx(q,f&(np.mod(q.u-q.v*.55,1.1)<.16),'vidro',4 if not alva else 1))
    janela(S,3.75,.75,Z0,w=1.6,h=1.5,mat='verdao',vidro=vid); porta_parede(S,5.55,Z0,w=.95,mat='verdao',nome='porta_flor'); janela(S,8.2,.8,Z0,w=2.0,h=1.5,mat='lilas',vidro=vid); porta_parede(S,9.9,Z0,w=.95,mat='marrom',nome='porta_9'); janela(S,13.0,.8,Z0,w=2.4,h=1.5,mat='marrom',vidro=vid)
    toldo(S,3.75,2.62,Z0,w=2.0,cor='verdao',outra='papel') if 0 else None
    acesa=lambda q,f:(fx(q,f,'luz',2),fx(q,f&(q.v<.35),'luz',1),fx(q,f&(np.abs(q.u-q.w*.5)<.22),'luz',3))
    for i,(x,y) in enumerate(((-1.5,3.35),(0.,3.35),(1.5,3.35),(-5.5,3.75),(-3.7,3.75),(3.6,3.7),(5.4,3.7),(8.0,3.1),(12.4,3.8),(14.2,3.8),(-8.2,3.3))): janela(S,x,y,Z0,w=.8,h=.95,colunas=2,linhas=2,mat='marrom' if i<3 else 'papel',vidro=acesa if alva and i in (3,6) else vid)
    for x in (4.35,4.75,5.0): caixa_papelao(S,x,Z0-.35,0,.30,.26,.28,etiqueta=False) if 0 else (S.cilindro(x-.9,0,Z0-.38,.13,.26,'metal',r2=.16),planta_redonda(S,x-.9,Z0-.38,.0,.72,.12,.26,.07,.9,mat='verdao',vaso='metal'))
    # a padaria: letreiro, toldo listrado creme e marrom, vitrine e porta de verdade
    S.caixa(0,2.80,Z0-.07,2.5,.46,.14,'marrom',tex=letra('PADARIA',('luz',4),.30)); toldo(S,-.2,2.92,Z0-.0,w=3.9,d=.95,cor='marrom',outra='papel') if 0 else None
    toldo(S,-.92,2.82,Z0,w=2.15,d=.85,cor='marrom',outra='papel'); toldo(S,.90,2.82,Z0,w=1.35,d=.85,cor='marrom',outra='papel')
    caixilho(S,Z0+.11); porta_loja(S,px0,px1,ph,Z0+.11); reflexos(S,(vx0+vx1)/2,vy0,Z0+.06,vx1-vx0,vy1-vy0,0,1.1,.12)
    # o miolo, com as mesmas peças da sala
    if fria:      # antes da obra: vitrine apagada, com papel de jornal colado por dentro
        S.caixa(0,0,Z0+1.5,4.6,TETO,.05,'metal',-.30,**k); S.caixa(0,-.001,Z0+.9,4.6,.006,1.2,'metal',-.2,**k)
        for x,y,w,h,g in ((-1.45,.62,.62,.86,2),(-.86,.70,.56,.74,-3),(-.32,.60,.52,.92,1),(-1.20,1.44,.70,.52,-2),(-.45,1.50,.60,.46,3)): S.caixa(x,y,Z0+.24,w,h,.01,'papel',-.10,incl=0,tex=lambda q:(fx(q,(q.face=='frente')&(np.mod(q.v,.11)<np.maximum(q.fv*.7,.022))&(q.u>.05)&(q.u<q.w-.06),'papel',2),fx(q,(q.face=='frente')&(q.v>q.h-.14)&(q.v<q.h-.06)&(q.u>.05)&(q.u<q.w*.7),'preto',2)),**k)
    else:
        for a in (ESQ,DIR): S.caixa(a,0,Z0+4.6,.05,TETO,8.6,'gesso',-.02,**k)
        S.caixa(0,0,Z0+e+5.2,4.6,TETO,.05,'gesso',.16 if alva else .02,tex=lambda q:(q.pinta(q.v<1.18,'azul_'),q.pinta((q.v<1.18)&(q.grade(q.u,q.fu,.2)|q.grade(q.v,q.fv,.2)),nivel=-1),q.pinta((q.v>=1.18)&(q.v<1.27),cor=('friso',3))),**k); S.caixa(0,-.001,Z0+3.,4.6,.006,5.6,'pisoa',.1,tex=lambda q:(q.pinta((np.floor(q.x/.42)+np.floor(q.z/.42))%2==0,'pisob')),**k); S.caixa(0,TETO,Z0+3.,4.6,.05,5.6,'forrop',.05,**k)
        balcao_vidro(S,1.0,Z0+3.6); prateleiras(S,1.0,Z0+e+5.17,1.9)
        with S.em(-1.15,Z0+e+5.1): S.caixa(0,0,-.35,1.6,2.1,.7,'barro',.05,tex=lambda q:(q.pinta((q.grade(q.v,q.fv,.11)|(np.mod(q.u+.11*np.mod(np.floor(q.v/.11),2),.22)<q.fu)),nivel=-1),fx(q,(q.face=='frente')&(np.hypot(q.u-.8,np.maximum(q.v-1.02,0))<.4)&(q.v>.9),'preto',0),fx(q,(q.face=='frente')&(np.abs(q.u-.8)<.37)&(q.v>.9)&(q.v<1.10+.04*np.sin(q.u*30)),'brasa',2),fx(q,(q.face=='frente')&(np.abs(q.u-.8)<.34)&(q.v>.9)&(q.v<1.0+.04*np.sin(q.u*43)),'brasa',4)))
        for i,(x,z) in enumerate(((-.7,Z0+1.6),(.7,Z0+3.0))):
            with S.nome(f'luz{i}'): luminaria(S,x,z,2.35,r=.2,h=.18,mat='friso',teto=TETO,forca=.55 if alva else .25,raio=4.)
    if alva: S.lampada(-.95,1.6,Z0-.5,.42,2.6); S.lampada(.9,1.6,Z0-.5,.34,2.2)      # a luz da vitrine cai na calçada
    # calçada: poste, árvores, banco, lixeira, bicicletário
    with S.nome('poste'): poste(S,2.75,2.75,h=4.4,braco=-.8,aceso=alva)
    arvore(S,-2.95,2.75,alt=3.9,copa=1.15,semente=2); arvore(S,6.6,2.75,alt=3.7,copa=1.1,semente=4); arvore(S,-7.6,2.75,alt=3.8,copa=1.1,semente=5); arvore(S,11.2,2.75,alt=3.8,copa=1.1,semente=6)
    for x in (-2.95,6.6,-7.6,11.2): S.caixa(x,.0,2.75,.62,.05,.62,'marrom',-.05,**k)
    banco_praca(S,-5.2,3.9); S.cilindro(2.1,0,Z0-.35,.16,.62,'aco',.05,r2=.18)
    for x,m in ((-2.05,'friso'),(1.85,'friso')): planta_redonda(S,x,Z0-.32,0.,.95,.17,.34,.09,.9,mat='verdao',vaso=m)
    with S.nome('carro'): carro(S,9.,-.9,180,mat='friso',nome='carro1')
    # outro lado da rua: fecha o quadro quando a câmera olha ao longo da calçada
    for i,(x,w,h,m) in enumerate(((2,5,4.6,'lilas'),(7.2,5,5.6,'creme'),(12.4,5,4.8,'tijolo'),(17.6,5,6.2,'lilas'),(-3.2,5,5.2,'creme'),(-8.4,5,4.4,'verdao'))): S.caixa(x,0,-6.4,w,h,.3,m,-.04,tex=lambda q:(fx(q,(q.face=='tras')&(np.mod(q.u-.4,1.5)<.8)&(np.mod(q.v-.9,1.7)<1.05)&(q.v>.9),'vidro',2 if not alva else 0),q.pinta((q.face=='tras')&(q.v<.35),nivel=-1)),**k)
    S.caixa(0,-.12,-4.6,44,.12,4.,'calcada',**k); S.caixa(22,0,Z0+1,.3,7,16,'lilas',-.1,**k)
    ext=['reboco','calcada','asfalto','tijolo','verdao','lilas','creme','verde','metal','aco','papel','marrom','cinza','preto','madeira','vidro','azulao','nogueira']
    if alva: banho(ext,(.50,.50,.78),(.02,.015,.07)); S.luz_ator=(.66,.64,.92)
    else: banho(ext,(1.07,.94,.80),(.02,.0,.0)); banho(['calcada'],(1.04,.95,.90)); S.luz_ator=(1.05,.97,.88)
    S.livre=dict(x=(-9,14),y=(.15,6),z=(-5.5,Z0-.2)); return S
ambiente('rua_tarde')(lambda:rua('tarde')); ambiente('rua_fria')(lambda:rua('tarde',True)); ambiente('rua_alva')(lambda:rua('alva'))
for _e in ('vazia','obra','pronta','massa','pao'):
    ambiente('padaria_'+_e)((lambda e:lambda:padaria(e))(_e))

# a mesa da Lotus com as três pastas -------------------------------------------------------------------------------
@ambiente('lotus_mesa')
def _():
    S=AMBIENTES['lotus'](); rampa('ambar',*FIXO['ambar']); rampa('azulao',*FIXO['azulao'])
    for n,txt,cor,(x,y,z) in PASTAS:
        def t(q,txt=txt,cor=cor):
            f=q.face=='topo'; q.pinta(f&q.moldura(0,0,q.w,q.h,.008),nivel=1); m=f&q.ret(.02,.09,q.w-.02,.21); fx(q,m,'papel',5); letreiro(q,m,txt,('preto',1),.0615,x=.30,y=.15); q.pinta((q.face!='topo')&(q.v>q.h*.35)&(q.v<q.h*.8),'papel',soma=.1); q.pinta(f&q.ret(.36,.25,.46,.33),nivel=1)
        with S.nome(n): S.caixa(x,y,z,.60,.036,.36,cor,.02,tex=t); S.caixa(x-.12,y+.018,z+.19,.12,.012,.05,cor,.05)
    return S
