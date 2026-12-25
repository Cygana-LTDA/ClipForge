"""Lugares do vídeo da Pixel: 'escritorio' (cliente, à noite), 'casa' (dona do gato), 'central' (a sala aprovada, vestida para o contraplano)."""
import numpy as np
from salas import *
from cartaz import cartaz,folha_do_cartaz,obrigada,FW,FH
from motor import cidade,janela_esq,Vazada
from acervo.lugares.casa import em_casa
from acervo.objetos.casa import arranhador, caixa_do_gato
from acervo.objetos.escritorio import mesa_dupla
FLW=.45; FLH=FLW*FH/FW                       # a folha: 45 x 47 cm (impressora de formato grande)
GX,GZ=.10,2.95                               # centro da grade das 12 folhas no chão do escritório
IMP=(.62,5.62)                               # a impressora grande
def _k(q,m): return float(np.clip(round(FLW/FW/max(float(np.median(q.fu[m])),1e-5)*4)/4,.5,3.5)) if m.any() else 1.
def papel_impresso(S,x,y,z,arte,incl=0,giro=0,frente=False,w=FLW,h=FLH):
    """Folha com arte vetorial: escolhe sozinha a resolução que dá um pixel de desenho por pixel de tela. arte(k, est) -> img."""
    def t(q):
        m=q.face==('frente' if frente else 'topo'); q.pinta(~m,cor=('papel',3))
        if m.any(): q.imagem(m,arte(_k(q,m)*w/FLW if w!=FLW else _k(q,m),q.est))
    if frente: return S.caixa(x,y,z,w,h,.012,'papel',tex=t,sombra=False)
    return S.caixa(x,y,z,w,.006,h,'papel',tex=t,incl=incl,giro=giro,sombra=False)
def arte_folha(c,l):
    def f(k,est):
        if est.get('arte')=='obrigada': return obrigada(k)
        return folha_do_cartaz(*(est.get('folha') or (c,l)),k,round(est.get('olhar',0.)*4)/4)
    return f
RAMPA_TRAY=57.
def copiadora(S,x,z,giro=0):
    """Impressora grande de escritório: a fenda é a boca, a folha escorrega na rampa da frente. Estados: 'folha_sai' dict(s=0..1) pelo
    controle 'sai'; 'tampa' (aceso) dict(luz); 'imp_luz' dict(luz); 'visor' dict(luz)."""
    W_,D=.70,.62
    with S.em(x,z,0,giro):
        with S.junto(): S.caixa(0,.06,.04,W_,.50,D-.08,'plast',.0,tex=lambda q:[q.pinta((q.face=='frente')&q.moldura(.03,.03+i*.155,q.w-.03,.165+i*.155),nivel=-1) or fx(q,(q.face=='frente')&q.ret(q.w*.38,.115+i*.155,q.w*.62,.135+i*.155),'preto',2) for i in range(3)])
        S.caixa(0,0,.04,W_-.08,.06,D-.16,'preto')
        S.caixa(0,.56,.02,W_,.36,D-.04,'plast',.03,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.07,.20,q.w-.07,.31),'preto',0),fx(q,(q.face=='frente')&q.ret(.07,.30,q.w-.07,.31),*(('luz',4) if q.est.get('boca',0)>.5 else ('preto',1)))))       # a fenda
        S.caixa(0,.92,0,W_+.02,.07,D,'plast',.05)
        with S.nome('fresta'): S.caixa(0,.99,0,W_-.06,.022,D-.05,'luz',tex=lambda q:fx(q,tudo(q),*(('luz',4) if q.est.get('luz',0)>.5 else ('preto',1))),sombra=False)
        with S.nome('tampa',pivo=(0,1.012,D/2-.04)): S.caixa(-.03,1.012,.02,W_-.10,.17,D-.06,'plast',.06,tex=lambda q:q.pinta((q.face=='frente')&(np.abs(q.v-.03)<q.fv*.6),nivel=-1))
        # painel com visor âmbar e dois botões
        with S.nome('visor'): S.caixa(.20,.965,-D/2-.04,.27,.03,.15,'preto',.12,incl=-38,tex=lambda q:(fx(q,(q.face=='topo')&q.ret(.03,.04,.16,.125),*(('ambar',4) if q.est.get('luz',1)>.5 else ('preto',2))),fx(q,(q.face=='topo')&q.ret(.05,.075,.13,.09)&(q.est.get('luz',1)>.5),'ambar',1),fx(q,(q.face=='topo')&q.ret(.19,.08,.22,.11),'led',3 if q.est.get('luz',1)>.5 else 0),fx(q,(q.face=='topo')&q.ret(.19,.04,.22,.065),'vermelho',3)))
        # rampa de saída com beirada
        a=np.radians(RAMPA_TRAY); L=.56; c0=(.86-np.sin(a)*L/2,-D/2+.03-np.cos(a)*L/2)
        S.caixa(0,c0[0]-.028,c0[1]+.01,W_-.12,.02,L,'preto',.10,incl=-RAMPA_TRAY); S.caixa(0,.86-np.sin(a)*L-.01,-D/2+.02-np.cos(a)*L,W_-.12,.07,.03,'preto',.16)
        for s in (-1,1): S.caixa(s*(W_/2-.045),c0[0]-.01,c0[1]+.01,.03,.05,L,'plast',-.02,incl=-RAMPA_TRAY)
        lim=L-.03; ps=FLH/2+.02
        with S.nome('folha_sai'): papel_impresso(S,0,.86-np.sin(a)*ps,-D/2+.02-np.cos(a)*ps,arte_folha(1,1),incl=-RAMPA_TRAY)
        with S.nome('folha_antes'): papel_impresso(S,.012,.86-np.sin(a)*(ps+.012)-.004,-D/2+.026-np.cos(a)*(ps+.012),arte_folha(2,1),incl=-RAMPA_TRAY,giro=0)
        with S.nome('imp_luz'): S.lampada(0,1.0,-D/2-.42,.62,1.5); S.lampada(0,1.25,.0,.45,1.7)
    S.controles['sai']=lambda v:{'folha_sai':dict(y=(1-v)*np.sin(a)*(FLH+.05),z=(1-v)*np.cos(a)*(FLH+.05))}
@ambiente('escritorio')
def _():
    S=Sala(cx=90,horiz=150); moveis.rampas(); S.amb,S.forca=.205,.10; S.alcance=1.6
    rampa('parede','#1B1626','#2A2136','#3A2E46','#4C3C55','#625066','#7D6A78'); rampa('carpete','#15111D','#211A2B','#2E2438','#3D3147','#504158','#69576B')
    rampa('forroe','#0D0B13','#15111C','#1E1826','#291F31','#372B3F','#4A3C50'); rampa('movel','#1C1822','#2D2532','#443843','#625259','#857270','#A9958A')
    rampa('plast','#1E1A26','#302937','#484050','#6A6068','#948983','#C3B7A6'); rampa('biombo','#1A1420','#2A1F2C','#40303C','#59424A','#765A5A','#987A70')
    rampa('noitec','#120E1C','#1C1529','#2A1E37','#3D2A47','#573A54','#7C5564'); rampa('caix','#14101A','#1F1926','#2C2432','#3C3240','#524552','#6E5E68')
    V=[(.95,.92,2.35,2.35),(2.75,.92,4.15,2.35),(4.55,.92,5.75,2.35)]; VF=(-2.25,.92,-.62,2.35)
    def par(q,a,f):
        q.pinta(f&(q.y<.10),'preto',soma=.05); q.pinta(f&q._fio(q.y,q.fv,.11,.01),nivel=1); q.pinta(f&(np.abs(q.y-2.60)<np.maximum(q.fv*.6,.012)),nivel=-1)
    def esq(q): par(q,q.z,q.face=='dir'); q.pinta(q.face!='dir',cor=('caix',4))
    def fundo(q): par(q,q.x,q.face=='frente'); q.pinta(q.face!='frente',cor=('caix',4))
    def dir_(q): par(q,q.z,q.face=='esq')
    def tras(q): par(q,q.x,q.face=='tras')
    def piso(q):
        f=q.face=='topo'; l=.5; i,j=np.floor((q.x-.10)/l).astype(int),np.floor((q.z+.05)/l).astype(int); q.pinta(f,soma=np.array([-.03,.0,.0,.035])[(acaso_v(i,j,5)*4).astype(int)]); q.pinta(f&(q.grade(q.x,q.fu,l,0,.10)|q.grade(q.z,q.fv,l,0,-.05)),nivel=-1)
        a=q.est.get('porta',0.)
        if a>.05: d=q.z+1.6; q.pinta(f&(d<3.0)&(q.x>.15-1.0*min(a,1)-.18*d)&(q.x<.15+.10*d),nivel=1); q.pinta(f&(d<1.9)&(q.x>.15-1.0*min(a,1)-.10*d)&(q.x<.15+.04*d),nivel=1)
    def teto(q): g=q.grade(q.x,q.fu,.62,0,.31)|q.grade(q.z,q.fv,.62); q.pinta(g,nivel=1)
    S.comodo(esq=-2.7,dir=2.7,fundo=6.2,teto=2.85,vaos_esq=V,vaos_fundo=[VF],tex_esq=esq,tex_fundo=fundo,tex_dir=dir_,tex_piso=piso,tex_teto=teto,mat='parede',mat_piso='carpete',mat_teto='forroe')
    S.fecha(frente=-1.6,mat='parede',tex_dir=dir_,tex_esq=esq,tex_frente=tras)
    P=[]
    for v in V: P+=janela_esq(S,v,2,1,mat='caix')
    S.sol=dict(dir=(-1,.78,-.30),panos=P,forca=.42)
    x0,y0,x1,y1=VF
    with S.junto():
        for a in (x0+.025,(x0+x1)/2,x1-.025): S.caixa(a,y0,6.29,.05,y1-y0,.05,'caix',.1,sombra=False)
        for b in (y0,y1-.05): S.caixa((x0+x1)/2,b,6.29,x1-x0,.05,.05,'caix',.1,sombra=False)
    S.caixa((x0+x1)/2,y0-.05,6.16,x1-x0+.14,.05,.18,'movel',.05)
    S.ceu=cidade(S.cx,170,[(-99,('noitec',4)),(10,('noitec',4)),(24,('noitec',3)),(48,('noitec',2)),(84,('noitec',1))],[('noitec',2,58,15),('noitec',1,40,12),('noitec',0,24,17)],janelas=('ambar',3))
    # luzes do teto (apagadas quase o vídeo todo)
    for i,(a,b) in enumerate(((0,1.6),(0,4.2))):
        with S.nome('teto_luz'): S.caixa(a,2.79,b,1.24,.06,.40,'forroe',.1,sombra=False,tex=lambda q:fx(q,(q.face=='base')&q.ret(.05,.05,q.w-.05,q.h-.05),*(('luz',5) if q.est.get('luz',0)>.5 else ('caix',2)))); S.lampada(a,2.5,b,.36,4.6)
    for n,(a,b,g,s) in dict(mesa1=(1.98,1.25,90,3),mesa2=(1.98,3.45,90,8),mesa3=(-1.98,1.75,-90,5),mesa4=(-1.98,4.1,-90,12)).items(): mesa_dupla(S,a,b,g,s,n)
    with S.nome('impressora'): copiadora(S,*IMP)
    with S.nome('esconderijo'):      # só no plano 4: a mesa que tapa o zelador, vista por trás
        mesa_escritorio(S,.05,2.0,180,w=1.62,d=.62,mat='movel',gaveta=0); S.caixa(.05,.06,2.24,1.56,.66,.03,'biombo',.06); monitor(S,.58,1.98,.74,16,tela='off'); papeis(S,-.52,2.05,.74,12); S.cilindro(-.18,.74,2.12,.04,.095,'vermelho',.05); S.caixa(-.70,.74,1.92,.07,.26,.18,'vermelho',.02); S.caixa(-.62,.74,1.92,.07,.23,.18,'ambar',-.12)
    with S.nome('relogio'): relogio(S,-.34,1.98,6.2,r=.20,hora=17.667,mat='caix')
    with S.nome('cartaz_parede'): papel_impresso(S,1.88,.95,6.185,lambda k,e:cartaz(k),frente=True,w=.98,h=.98*FH*4/FW/3)
    with S.nome('fita'): [S.caixa(1.88+a*.45,.93+b*1.33,6.175,.12,.05,.008,'papel',.05,tomba=a*b*35,sombra=False) for a in (-1,1) for b in (0,1)]
    planta_redonda(S,-.28,5.75,alt=1.05,r=.17,h=.30,fr=.085,mat='verde',vaso='caix')
    # parede da porta (contraplano)
    porta_parede(S,-.35,-1.6,180,w=1.0,h=2.15,mat='movel',batente='caix',nome='porta',fora=('ambar',4))
    def corr(q):
        f=q.face=='frente'; v=q.v/q.h; a=np.abs(q.u-q.w/2)/q.w; fx(q,tudo(q),'ambar',3); fx(q,f&(v<.17)&(a<.5-v*.85),'ambar',2); m=f&(a<.355)&(v>=.17)&(v<.88); fx(q,m,'ambar',4); fx(q,f&(v>=.88)&(a<.5-(1-v)*1.2),'ambar',5); fx(q,m&(a<.14)&(v<.62),'ambar',2); fx(q,m&(a<.12)&(v<.61),'ambar',3)
    with S.em(-.35,-1.6,0,180): S.caixa(0,0,-.010,1.0,2.15,.004,'preto',tex=corr,sombra=False); extintor(S,-1.25,-1.5); quadro(S,1.35,1.20,-1.6,180,w=1.2,h=.8,mat='biombo',moldura='caix',tex=lambda q:[fx(q,(q.face=='frente')&q.ret(.12+i*.26,.16+.3*(i%2),.32+i*.26,.42+.3*(i%2)),*c) for i,c in enumerate((('papel',3),('ambar',3),('papel',4),('vermelho',3)))])
    with S.nome('corredor_luz'): S.lampada(-.35,1.6,-1.2,.55,2.6)
    with S.nome('interruptor'): S.caixa(1.02,1.12,.62,.09,.13,.02,'papel',.1)
    with S.nome('bebedouro'): bebedouro(S,-2.35,-.9,-90)
    lixeira(S,1.20,5.70,r=.13)
    # folhas: a grade de 12 (g00..g23), as soltas de enfeite e as que deslizam
    for l in range(4):
        for c in range(3):
            with S.nome(f'g{c}{l}'): papel_impresso(S,GX+(c-1)*(FLW+.006),.006+.0004*(l*3+c),GZ+(1.5-l)*(FLH+.006),arte_folha(c,l))
    with S.nome('soltas'):
        for i,(a,b,g,c,l) in enumerate(((.55,4.75,14,0,1),(.05,4.95,-32,2,2),(1.05,4.55,40,1,3),(-.35,4.45,68,1,2),(.45,4.25,-12,1,1),(-.85,5.05,20,2,0),(.95,5.0,-60,0,2),(-.65,3.75,-25,0,3),(.98,3.72,24,2,1),(.18,3.62,80,1,0),(-1.15,3.2,10,2,3),(-.25,2.9,-48,0,0),(.72,2.95,-8,1,1),(-.75,2.3,35,2,2),(.35,2.1,60,0,1))): papel_impresso(S,a,.004+i*.0012,b,arte_folha(c,l),giro=g)
    for i,(c,l) in enumerate(((1,1),(0,2),(2,1),(1,0),(1,2))):
        with S.nome(f'desl{i}'): papel_impresso(S,0,.024+i*.002,0,arte_folha(c,l),giro=(8,-14,22,-30,12)[i])
    S.livre=dict(x=(-2.4,2.4),y=(.08,3.6),z=(-1.4,5.5)); S.luz_ator=(.62,.55,.72); return S
APAGADO={'teto_luz':dict(luz=0),'imp_luz':dict(luz=0),'fresta':dict(luz=0),'corredor_luz':dict(luz=0),'cartaz_parede':dict(visivel=False),'fita':dict(visivel=False),'sol':.35,**{f'g{c}{l}':dict(visivel=False) for c in range(3) for l in range(4)},**{f'desl{i}':dict(visivel=False) for i in range(5)},'soltas':dict(visivel=False),'folha_antes':dict(visivel=False),'esconderijo':dict(visivel=False)}
def noite(**k):
    """Estado do escritório apagado, com as mudanças pedidas."""
    e={a:(dict(b) if isinstance(b,dict) else b) for a,b in APAGADO.items()}
    for a,b in k.items(): e[a]=dict(e[a],**b) if isinstance(b,dict) and isinstance(e.get(a),dict) else b
    return e

# a casa da dona do gato -------------------------------------------------------------------------------------------
MESA=(.10,2.90)                               # a mesa de trabalho; ela fica atrás, em z = 3,45
PX,CXX=.02,.72                                # x da impressora pequena e da caixa
def tela_lista(q,f):
    """A lista de impressoras no notebook dela: duas linhas. est: linha = 0 (ESCRITÓRIO) a 1 (CASA), certo = 1 mostra o visto."""
    if not f.any(): return
    est=q.est; t=telas.Quadro(q,f,.012); W_,H_=t.larg,t.alt; B=lambda x,y,w,h,c:t.ret(x,y,w,h,c)
    if W_<60: t.fundo(('ardosia',1)); B(2,2,W_-4,max(1,H_//8),('vermelho',3)); B(3,H_//3,W_-6,max(1,H_//5),('papel',3)); B(3,H_*2//3,W_-6,max(1,H_//5),('papel',3)); return
    def esc(s,x,y,c,tam='p'):
        m=fonte.escreve(s,tam); l,k=(t.l-y).astype(int),(t.c-x).astype(int); g=(l>=0)&(l<m.shape[0])&(k>=0)&(k<m.shape[1])&t.m; g[g]=m[l[g],k[g]]; t.pinta(g,c)
    t.fundo(('papel',4)); B(0,0,W_,17,('vermelho',3)); B(0,17,W_,1,('vermelho',1)); esc('IMPRESSORAS',7,2,('alvo',5)); [B(W_-10-i*7,6,4,4,('vermelho',5 if i else 4)) for i in range(3)]
    lin=est.get('linha',0.); hl=(H_-24)//2; y0=21
    for i,nome in enumerate(('ESCRITÓRIO','CASA')): B(4,y0+i*hl+1,W_-8,hl-4,('papel',3))
    ys=int(round(y0+lin*hl)); B(3,ys,W_-6,hl-2,('vermelho',2)); B(4,ys+1,W_-8,hl-4,('vermelho',3))
    for i,nome in enumerate(('ESCRITÓRIO','CASA')):
        y=y0+i*hl; em=abs(lin-i)<.5; c=('alvo',5) if em else ('preto',2); m=y+hl//2
        ic=('.xxxxxx.\n.x.xx.x.\n.xxxxxx.\n.x.xx.x.\n.xxxxxx.\n.x.xx.x.\n.xxxxxx.\n.xx..xx.\n.xx..xx.' if i==0 else '....x....\n...xxx...\n..xxxxx..\n.xxxxxxx.\nxxxxxxxxx\n.xxxxxxx.\n.xx...xx.\n.xx...xx.\n.xx...xx.'); ic='\n'.join(''.join(k*2 for k in r) for r in ic.split('\n') for _ in (0,1)); t.desenho(9,m-10,ic,{'x':c}); esc(nome,33,m-11,c,'g' if W_>110 else 'p')
        if em and est.get('certo',0)>.5: t.desenho(W_-24,m-6,'...........xx\n..........xxx\n.........xxx.\nxx......xxx..\nxxx....xxx...\n.xxx..xxx....\n..xxxxxx.....\n...xxxx......\n....xx.......',{'x':('alvo',5)})
def notebook_dela(S,x,z,y=.74,giro=180,w=.42,h=.29):
    with S.em(x,z,y,giro):
        S.caixa(0,0,-.13,w,.02,.28,'metal',.1,tex=lambda q:(q.pinta((q.face=='topo')&q.ret(.03,.11,q.w-.03,q.h-.03),cor=('preto',2)),q.pinta((q.face=='topo')&q.ret(.03,.11,q.w-.03,q.h-.03)&((np.mod(q.v,.034)<q.fv)|(np.mod(q.u+.008*np.floor(q.v/.034),.034)<q.fu)),cor=('preto',4)),fx(q,(q.face=='topo')&q.ret(q.w*.36,.02,q.w*.64,.09),'metal',2)))
        S.caixa(0,.02,.02,w,h,.016,'metal',.08,tex=lambda q:(fx(q,q.face=='frente','preto',1),tela_lista(q,q.face=='frente'),[fx(q,(q.face=='tras')&(np.hypot(q.u-q.w/2+a,q.v-q.h/2+b)<r),*c) for a,b,r,c in ((0,.012,.032,('amar',3)),(-.034,-.022,.013,('amar',3)),(-.012,-.036,.013,('amar',3)),(.012,-.036,.013,('amar',3)),(.034,-.022,.013,('amar',3)))]),incl=-14)
def impressorinha(S,x,z,y=.74):
    """Impressora de casa. Estados: 'imp2' (dict x, tomba...) o conjunto; 'led2' dict(luz); 'papel2' pelo controle 'sai2' 0..1 (o cartaz sobe por cima)."""
    with S.nome('imp2',pivo=(x,y,z)),S.em(x,z,y):
        with S.junto(): S.caixa(0,.012,0,.50,.17,.36,'alvo',-.02,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.07,.035,q.w-.07,.085),'preto',1),fx(q,(q.face=='frente')&q.ret(.09,.035,q.w-.09,.045),'papel',3))); S.caixa(0,.182,.02,.46,.06,.30,'alvo',.04)
        for a in (-1,1): S.caixa(a*.2,0,-.12,.05,.014,.05,'preto')
        with S.nome('led2'): S.caixa(.165,.135,-.182,.075,.028,.008,'preto',tex=lambda q:fx(q,(q.face=='frente'),*(('led',4) if q.est.get('luz',0)>.5 else ('vermelho',2))),sombra=False); S.caixa(-.17,.135,-.182,.07,.028,.008,'ardosia',tex=lambda q:fx(q,(q.face=='frente'),*(('luz',4) if q.est.get('luz',0)>.5 else ('preto',2))),sombra=False)
        S.caixa(0,.238,.03,.36,.012,.05,'preto',.05)
        with S.nome('papel2'): papel_impresso(S,0,-.135,.03,lambda k,e:cartaz(k),frente=True,w=.27,h=.27*FH*4/FW/3)
    S.controles['sai2']=lambda v:{'papel2':dict(y=.40*v,visivel=v>.01)}
@ambiente('casa')
def _():
    S=Sala(cx=90,horiz=150,olho=1.42); moveis.rampas(); S.amb,S.forca=.30,.26; S.alcance=1.4
    rampa('parede','#3A3230','#5B4D43','#7F6C57','#A48C6C','#C4AB84','#DEC9A0'); rampa('tetoc','#2E2829','#473C38','#665748','#85725B','#A38E70','#BFA986')
    rampa('taco','#241817','#3E2822','#5C3C2D','#7B533A','#9A6D4A','#B88A60'); rampa('olivac','#1D2016','#323722','#4B5230','#687044','#8A915C','#AFB37C'); rampa('corda','#4A3626','#6E5238','#94724C','#B79465','#D3B584','#E8D2A6')
    rampa('noitec','#141321','#1E1B2E','#2C263D','#41334D','#5C4458','#80606A'); rampa('amar','#4A3018','#8A5F1E','#C0902C','#E4B848','#F4D67C','#FBEBB0'); rampa('caix','#3A2A24','#5C4232','#80604A','#A5805E','#C6A47C','#E0C6A0')
    ESQ,DIR,FU,TE=-2.3,2.3,5.3,2.65; VF=(-1.85,1.0,-.35,2.2); J=(-.52,.92,.52,2.12)
    def par(q,a,f): q.pinta(f&(q.y<.13),cor=('alvo',2)); q.pinta(f&q._fio(q.y,q.fv,.14,.01),cor=('alvo',4)); q.pinta(f,soma=.05); q.pinta(f&(q.y<.86)&(q.y>.15),'olivac',soma=.06); q.pinta(f&(q.y<.86)&(q.y>.15)&(np.mod(a,.22)<q.fu),nivel=-1); q.pinta(f&(np.abs(q.y-.88)<.025),cor=('caix',4))
    def fundo(q): par(q,q.x,q.face=='frente'); q.pinta(q.face!='frente',cor=('caix',4))
    def esq(q): par(q,q.z,q.face=='dir')
    def dir_(q): par(q,q.z,q.face=='esq')
    def piso(q):
        f=q.face=='topo'; l=.16; i=np.floor(q.x/l).astype(int); q.pinta(f,soma=np.array([-.08,-.03,0,0,.03,.06])[(acaso_v(i,np.floor((q.z+acaso_v(i)*2)/1.1).astype(int))*6).astype(int)]); q.pinta(f&(q.grade(q.x,q.fu,l)|(np.mod(q.z+acaso_v(i)*2,1.1)<q.fv)),nivel=-1)
    S.comodo(esq=ESQ,dir=DIR,fundo=FU,teto=TE,frente=0.,vaos_fundo=[VF],tex_fundo=fundo,tex_esq=esq,tex_dir=dir_,tex_piso=piso,mat='parede',mat_piso='taco',mat_teto='tetoc')
    # parede da frente com a janela por onde a câmera entra
    with S.nome('parede_janela'),S.junto():
        k=dict(sombra=False,tex=lambda q:(q.pinta(q.face=='frente',cor=('noitec',2)),q.pinta((q.face=='frente')&(np.mod(q.y,.12)<q.fv),cor=('noitec',1)),par(q,q.x,q.face=='tras'),q.pinta((q.face!='frente')&(q.face!='tras'),cor=('caix',3))))
        S.caixa((ESQ-.2+J[0])/2,0,-.08,J[0]-ESQ+.2,TE,.16,'parede',**k); S.caixa((DIR+.2+J[2])/2,0,-.08,DIR+.2-J[2],TE,.16,'parede',**k); S.caixa(0,0,-.08,J[2]-J[0],J[1],.16,'parede',**k); S.caixa(0,J[3],-.08,J[2]-J[0],TE-J[3],.16,'parede',**k)
    with S.nome('caixilho'),S.junto():
        for a in (J[0]+.03,J[2]-.03): S.caixa(a,J[1],-.09,.06,J[3]-J[1],.08,'caix',.1,sombra=False)
        for b in (J[1],J[3]-.06): S.caixa(0,b,-.09,J[2]-J[0],.06,.08,'caix',.1,sombra=False)
    S.caixa(0,J[1]-.05,-.12,J[2]-J[0]+.16,.05,.24,'caix',.05,sombra=False)
    x0,y0,x1,y1=VF
    with S.junto():
        for a in (x0+.03,(x0+x1)/2,x1-.03): S.caixa(a,y0,FU+.08,.06,y1-y0,.05,'caix',.1,sombra=False)
        for b in (y0,(y0+y1)/2,y1-.05): S.caixa((x0+x1)/2,b,FU+.08,x1-x0,.05,.05,'caix',.1,sombra=False)
    S.caixa((x0+x1)/2,y0-.05,FU-.05,x1-x0+.16,.05,.2,'caix',.08)
    for a,b in ((x0-.10,.26),(x1+.10,.26)): S.caixa(a,.72,FU-.07,b,1.72,.07,'olivac',.02,tex=lambda q:q.pinta((q.face=='frente')&(np.mod(q.u,.085)<.03),nivel=-1))      # cortinas
    S.caixa((x0+x1)/2,2.44,FU-.07,x1-x0+.75,.035,.035,'caix',.0)
    S.ceu=cidade(S.cx,160,[(-99,('noitec',4)),(12,('noitec',4)),(26,('noitec',3)),(50,('noitec',2)),(80,('noitec',1))],[('noitec',2,36,18),('noitec',1,22,14)],janelas=('ambar',3),semente=9)
    with S.nome('tapete'): tapete(S,.1,3.1,2.9,2.5,'olivac',filete='caix',tom=.02,borda=.10)
    with S.nome('sofa'):
        sofa(S,-1.32,4.55,0,w=1.55,mat='olivac'); S.caixa(-1.72,.46,4.42,.34,.30,.12,'amar',.02,incl=-14,giro=8)
        S.caixa(-1.02,.455,4.36,.52,.05,.42,'amar',.10,giro=-12); S.caixa(-1.0,.50,4.44,.30,.035,.26,'amar',.18,giro=10)      # a capa de chuva
        S.cilindro(-1.34,.50,4.22,.045,.20,'preto',.1,incl=-90,giro=60); S.cilindro(-1.30,.50,4.13,.07,.05,'vermelho',.12,incl=-90,giro=60)      # a lanterna
    with S.nome('mesa'): mesa_escritorio(S,*MESA,0,w=2.0,d=.66,mat='caix',gaveta=0)
    with S.nome('notebook'): notebook_dela(S,-.60,2.93)
    with S.nome('mouse'): S.caixa(-.27,.74,3.05,.07,.03,.11,'alvo',.1); S.caixa(-.27,.74,3.05,.17,.004,.19,'olivac',.0)
    S.cilindro(-.80,.74,2.70,.030,.15,'preto',.12); S.cilindro(-.80,.89,2.70,.032,.06,'vermelho',.12,r2=.05); impressorinha(S,PX,2.88); caixa_do_gato(S,CXX,2.88)
    with S.nome('abajur'): luminaria_pe(S,1.62,4.70,h=1.62,forca=.34,raio=3.2)
    with S.nome('luz_mesa'): S.lampada(.2,2.35,2.2,.20,3.4)
    with S.nome('arranhador'): arranhador(S,1.62,3.72)
    with S.nome('foto'): S.caixa(.42,1.42,FU-.02,.50,.56,.04,'caix',.1,tex=lambda q:q.pinta((q.face=='frente')&q.moldura(.0,.0,q.w,q.h,.03),nivel=1)); papel_impresso(S,.42,1.46,FU-.045,lambda k,e:cartaz(k)[int(40*k):int(136*k),int(22*k):int(104*k)],frente=True,w=.42,h=.48)
    prateleira(S,1.18,1.72,FU,w=.62,mat='caix',itens=((.05,.24,'vermelho',.0),(.06,.20,'olivac',.05),(.05,.26,'papel',-.05),(.07,.22,'amar',.0),(.03,0,'',0),(.12,.12,'papelao',.1),(.05,.23,'olivac',-.02))); prateleira(S,1.18,1.32,FU,w=.62,mat='caix',itens=((.14,.14,'papel',0),(.05,0,'',0),(.06,.22,'ardosia',.1),(.05,.25,'amar',.0),(.06,.21,'vermelho',.05)))
    planta(S,-2.02,3.55,1.25,pote='corda',semente=4); S.cilindro(1.08,0,2.15,.11,.055,'vermelho',.08,r2=.13); S.cilindro(1.08,.05,2.15,.09,.01,'papelao',-.05); S.cilindro(1.38,0,2.05,.10,.05,'ardosia',.1,r2=.12)
    planta_redonda(S,-1.25,1.55,alt=.95,r=.17,h=.30,fr=.085,vaso='corda')
    # parede da janela, por dentro (contraplano)
    for a in (-.72,.72): S.caixa(a,.55,.07,.34,1.75,.06,'olivac',.02,tex=lambda q:q.pinta((q.face=='tras')&(np.mod(q.u,.085)<.03),nivel=-1))
    quadro(S,-1.55,1.25,.0,180,w=.55,h=.7,mat='olivac',moldura='caix',tex=lambda q:fx(q,(q.face=='frente')&(np.hypot(q.u-.27,q.v-.34)<.15),'amar',3)); gaveteiro(S,1.45,.02,180,w=1.0,h=.8,col=2,lin=3,mat='caix')
    S.livre=dict(x=(-2.,2.),y=(.2,2.5),z=(-2.2,4.9)); S.luz_ator=(.97,.92,.86); return S

# a central da Pixel: a sala aprovada com a parede de trás e a da esquerda vestidas -----------------------------------------------
@ambiente('central')
def _():
    S=AMBIENTES['pixel'](); 
    with S.nome('placa'): moveis.placa_marca(S,.55,2.10,-1.4,'pixel',180,larg=1.7,mat='preto',cor=('alvo',5),escala_px=96)
    with S.nome('mapa'): moveis.quadro(S,-1.9,1.35,2.6,-90,w=1.5,h=.95,mat='preto',moldura='alvo',tex=lambda q:[fx(q,(q.face=='frente')&q.ret(.14+(i%4)*.33,.16+(i//4)*.38,.36+(i%4)*.33,.42+(i//4)*.38),*(('vermelho',3) if i in (0,1,4,5,6) else ('metal',2))) for i in range(8)])
    with S.nome('prateleira_esq'): moveis.prateleira(S,-1.9,1.35,4.45,-90,w=.9,mat='alvo')
    with S.nome('gaveteiro'): moveis.gaveteiro(S,-1.9,3.55,-90,w=1.3,h=.80,col=3,lin=3,mat='alvo')
    moveis.caixa_papelao(S,-1.66,3.2,-90,w=.36,h=.26,d=.28,y=.80,etiqueta=True); S.caixa(-1.66,.80,3.85,.24,.20,.30,'vermelho',.05); S.caixa(-1.66,1.0,3.85,.20,.14,.24,'preto',.12)
    for p in S.grupos['parede_esq'].pecas: p.tex=lambda q:(q.pinta(q.face=='dir',soma=.12),q.pinta((q.face=='dir')&(q.grade(q.z,q.fu,.9,0,.2)|q.grade(q.y,q.fv,.9)),nivel=-1),q.pinta((q.face=='dir')&(q.y<.10),'cinza',soma=-.12))
    moveis.lixeira(S,.45,4.55,r=.12,mat='preto')
    with S.nome('sem_fone'): S.caixa(-.03,1.76,5.52,.36,.34,.012,'preto',tex=lambda q:fx(q,(q.face=='frente')&~((np.mod(q.px,4)==1)&(np.mod(q.py,4)==2)),'preto',1),sombra=False)      # tapa o fone do painel até ele pendurar
    return S
