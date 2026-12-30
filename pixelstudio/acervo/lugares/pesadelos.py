"""Três pesadelos de informática, em cinza e preto, para usar com Efeito('vermelho_e_preto') (acervo/efeitos/luz_vermelha.py).
    'pesadelo_telas'    estado=dict(acesas=0..1)      quantas telas já deram erro
    'pesadelo_cabos'    estado=dict(boca=0/1)         o monstro abre a boca
    'pesadelo_maca'     estado=dict(corre=metros)     as luzes do corredor passam; quem empurra usa acao='correr_maca'"""
from salas import *
from acervo.objetos.maquinas_do_medo import *
FICHAS=[
 {'id': 'pesadelo_telas', 'nome': 'pesadelo das telas', 'resumo': 'sala escura cercada de monitores com erro', 'canal': 'livre'},
 {'id': 'pesadelo_cabos', 'nome': 'pesadelo dos cabos', 'resumo': 'monstro de cabos com olhos, dentes e garras de plugue', 'canal': 'livre'},
 {'id': 'pesadelo_maca', 'nome': 'pesadelo da maca', 'resumo': 'corredor de hospital com o computador doente na maca', 'canal': 'livre'},
]

@ambiente('pesadelo_telas')
def _():
    S=Sala(cx=90,horiz=206,olho=1.05,limpa=True); S.deitada=dict(cx=240,hz=130,f=252); S.amb,S.forca=.30,.40; cores(); Z=4.5
    S.comodo(esq=-2.4,dir=2.4,fundo=Z,teto=6.,mat='pe_breu',mat_piso='pe_breu',mat_teto='pe_breu'); S.fecha(frente=-.8,mat='pe_breu')
    g=np.random.default_rng(4); y=0.; n=0
    while y<4.9:      # a parede de telas, em fiadas de alturas diferentes
        h=float(g.uniform(.40,.62)); x=-1.95+float(g.uniform(-.2,.1))
        while x<1.95:
            w=float(g.uniform(.50,.86)); d=float(g.uniform(0,.22)); S_=n*7+int(g.integers(0,6)); tela(S,x+w/2,y,Z-.14-d,w-.03,h-.02,S_,min(1.,.08+.14*np.hypot(x+w/2,(y-1.2)*.8)+float(g.uniform(0,.12))),giro=float(g.uniform(-7,7)),tomba=float(g.uniform(-3,3))); x+=w; n+=1
        y+=h
    for s in (-1,1):      # duas pilhas tortas que fecham os lados
        y=0.
        for i in range(8): h=.40+.05*(i%3); tela(S,s*(1.18-.035*i),y,3.05+.05*(i%2),.62-.03*(i%2),h-.02,i*5+(2 if s>0 else 0),.10+.10*i,giro=s*(24+4*(i%3)),tomba=s*(2+i*.8)); y+=h
    tela(S,-.62,.0,2.55,.46,.36,1,.2,giro=-18,incl=-24); tela(S,.74,.0,2.42,.50,.36,0,.3,giro=22,incl=-20)
    S.lampada(0,1.6,2.0,.42,3.2); S.lampada(0,3.8,3.4,.25,3.); S.controles['acesas']=lambda v:{'telas':dict(acesas=v)}; return S

BOLA=(0.,2.62,4.35,1.02)
@ambiente('pesadelo_cabos')
def _():
    S=Sala(cx=90,horiz=214,olho=1.05,limpa=True); S.deitada=dict(cx=240,hz=130,f=252); S.amb,S.forca=.30,.44; cores(); Z=5.6
    def fundo(q): f=q.face=='frente'; q.pinta(f&(np.mod(q.x,.9)<q.fu*1.5),nivel=1); q.pinta(f&(np.mod(q.y,.16)<.02)&(np.mod(q.x,.9)>.12)&(np.mod(q.x,.9)<.78),nivel=1); fx(q,f&(acaso_v(np.floor(q.x/.09).astype(int),np.floor(q.y/.16).astype(int),3)>.93)&(np.mod(q.y,.16)>.07)&(np.mod(q.y,.16)<.11)&(np.mod(q.x,.09)<.04),'pe_claro',4)
    S.comodo(esq=-2.6,dir=2.6,fundo=Z,teto=6.4,mat='pe_breu',mat_piso='pe_breu',mat_teto='pe_breu',tex_fundo=fundo); S.fecha(frente=-.8,mat='pe_breu')
    X,Y,ZB,R=BOLA; g=np.random.default_rng(11)
    S.cilindro(X,Y-.05,ZB+.05,R*.93,.10,'pe_breu',.0,incl=-90,sombra=False)      # miolo escuro, para não vazar o fundo
    for k in range(36):      # voltas em torno da bola, como novelo
        a=g.normal(size=3); a/=np.linalg.norm(a); b=np.cross(a,[.3,1.,.2]); b/=np.linalg.norm(b); c=np.cross(a,b); r=R*float(g.uniform(.86,1.03)); t=np.linspace(0,2*np.pi,19); P=[(X+r*(b[0]*np.cos(u)+c[0]*np.sin(u)),Y+r*(b[1]*np.cos(u)+c[1]*np.sin(u)),ZB+.45*r*(b[2]*np.cos(u)+c[2]*np.sin(u))) for u in t]; fio(S,P,float(g.uniform(.075,.125)),k)
    for k in range(9):      # pontas soltas, como cabelo em pé
        a=np.pi*(.12+.76*k/8)+float(g.uniform(-.08,.08)); l=float(g.uniform(.45,.95)); p0=(X+R*.85*np.cos(a),Y+R*.85*np.sin(a),ZB); p1=(X+(R+l*.55)*np.cos(a)+.10,Y+(R+l*.55)*np.sin(a),ZB-.05); p2=(X+(R+l)*np.cos(a+.18),Y+(R+l)*np.sin(a+.18),ZB-.10); fio(S,curva([p0,p1,p2],4),.055,k); conector(S,p2[0],p2[1]-.05,p2[2],tomba=float(np.degrees(a+.18)-90),e=.62)
    zf=ZB-.62      # a cara, na frente da bola
    def olho(q,s): f=q.face=='topo'; a,b=(q.x-X-s*.37)*s,q.y-Y-.10; o=f&(np.hypot(a,b)<.215)&(b<.045+a*.55); q.pinta(f&~o,cor=('pe_breu',0)); fx(q,o,'pe_claro',5); fx(q,o&(np.hypot(a+.05,b+.06)<.062),'pe_breu',0)
    for s in (-1,1):
        with S.nome('olhos'): S.cilindro(X+s*.37,Y+.10-.03,zf,.27,.06,'pe_breu',incl=-90,tex=lambda q,s=s:olho(q,s),sombra=False)
    for nome,al,larg in (('boca_aberta',.27,.60),('boca_fechada',.12,.52)):      # em colunas, para seguir a curva da boca
        with S.nome(nome):
            for i in range(-9,10):
                a=i/9.5*larg; h=al*np.sqrt(1-(i/9.5)**2)+.05; c=Y-.56-a*a*.60
                def dente(q,i=i,h=h,al=al): f=q.face=='frente'; q.pinta(f,cor=('pe_breu',0)); k=min(h*.62,.17); d=f&(((q.v>.03)&(q.v<k))|((q.v<2*h-.03)&(q.v>2*h-k-.03))); fx(q,d&(i%3!=0),'pe_claro',5); fx(q,d&(i%3!=0)&(np.mod(q.u,.032)<.010),'pe_claro',2)
                S.caixa(X+a,c-h,zf-.02,larg/9.5+.004,2*h,.05,'pe_breu',tex=dente,sombra=False)
    T=[[(-.7,2.2,4.2),(-1.55,1.9,3.8),(-1.35,.7,3.3),(-.80,.12,2.9)],[(.7,2.2,4.2),(1.6,2.1,3.8),(1.35,.9,3.2),(.80,.14,2.8)],[(-.8,2.9,4.1),(-1.75,3.5,3.6),(-1.35,2.7,2.9),(-.86,2.12,2.7)],[(.8,2.9,4.1),(1.75,3.6,3.6),(1.36,2.9,2.9),(.90,2.34,2.7)],[(-.3,1.7,4.1),(-.9,.9,4.1),(-.6,.10,3.9),(.1,.06,3.75),(.75,.10,3.9)],[(.3,1.7,4.1),(.95,1.0,4.2),(1.5,.3,4.2),(2.1,.10,4.0)]]
    for i,p in enumerate(T): fio(S,curva(p),.15 if i<4 else .12,i*2+(i>1),f'braco{i}',True)
    conector(S,-.72,.04,2.86,giro=20,tomba=-60,e=1.25); conector(S,.72,.05,2.78,giro=-20,tomba=60,e=1.25); conector(S,-.80,1.86,2.66,tomba=-150,e=1.3); conector(S,.84,2.08,2.66,tomba=150,e=1.3)
    S.lampada(0,1.5,2.2,.42,3.); S.lampada(0,3.0,3.0,.34,2.6); S.controles['boca']=lambda v:{'boca_aberta':dict(visivel=bool(v)),'boca_fechada':dict(visivel=not v)}; return S

@ambiente('pesadelo_maca')
def _():
    S=Sala(cx=90,horiz=182,olho=1.45,limpa=True); S.deitada=dict(cx=240,hz=100,f=335); S.amb,S.forca=.32,.40; cores(); Z=9.
    def lado(q): q.pinta((q.y>.86)&(q.y<.98),nivel=1); q.pinta(q.y<.12,nivel=1); c=np.mod(q.z+q.est.get('corre',0.),2.4); q.pinta((c<.95)&(q.y<2.1),nivel=1); q.pinta((np.abs(c-.475)<.02)&(q.y<2.1),nivel=-1)
    def teto(q): fx(q,tudo(q),'pe_breu',1); c=np.mod(q.z+q.est.get('corre',0.),1.5); fx(q,(np.abs(q.x)<.42)&(c<.62),'pe_claro',5); q.pinta((np.abs(q.x)<.50)&(np.abs(q.x)>=.42)&(c<.62),nivel=1)
    def piso(q): c=np.floor(q.x/.45)+np.floor((q.z+q.est.get('corre',0.))/.45); q.pinta(np.mod(c,2)<.5,nivel=1)
    def fundo(q):
        f=q.face=='frente'; p=f&(np.abs(q.x)<1.0)&(q.y<2.25); q.pinta(p,'pe_cinza'); q.pinta(p&(np.abs(q.x)<.02),nivel=-1); fx(q,p&(np.abs(np.abs(q.x)-.48)<.20)&(np.abs(q.y-1.62)<.24),'pe_claro',5); q.pinta(f&(np.abs(q.x)<1.06)&(np.abs(q.x)>=1.0)&(q.y<2.31),'pe_claro')
    S.comodo(esq=-1.45,dir=1.45,fundo=Z,teto=2.9,mat='pe_breu',mat_piso='pe_breu',mat_teto='pe_breu',tex_fundo=fundo,tex_esq=lado,tex_dir=lado,tex_piso=piso,tex_teto=teto); S.fecha(frente=-.8,mat='pe_breu')
    S.caixa(0,2.32,5.4,1.30,.46,.10,'pe_breu',.1,tex=lambda q:(fx(q,(q.face=='frente'),'pe_claro',5),letreiro(q,q.face=='frente','UTI',('pe_breu',0),.30)),sombra=False)
    maca(S); S.lampada(0,1.9,2.5,.46,2.6); S.lampada(0,2.4,6.,.30,3.)
    S.controles['corre']=lambda v:{k:dict(corre=v) for k in ('parede_esq','parede_dir','piso','teto')}; return S
