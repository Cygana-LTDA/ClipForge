"""As salas das marcas vestidas para uma história, e a bandeja vista de perto: a central da Pixel com as outras paredes, o laboratório da Shiva com o
paciente na bancada, a sala do IRISAC com a placa e a mesa da Lotus com as três pastas. A sala aprovada de cada marca não muda.
    from acervo.lugares import salas_vestidas; v.plano('shiva_paciente', estado={'manta':1.,'notebook':dict(visivel=False),'bandeja':dict(visivel=False)})"""
import numpy as np, moveis
from salas import *
from acervo.objetos import computador,consultorio,flores,marcas
from acervo.objetos.computador import pc,manta_mesa
FICHAS=[
 {'id':'pixel_central','nome':'central da Pixel completa','resumo':'a sala da Pixel com placa, mapa e gaveteiro nas outras paredes, para contraplano','canal':'pixel','exemplo':{'camera':{'x':0.35,'y':1.8,'z':3.4,'giro':180}}},
 {'id':'shiva_paciente','nome':'laboratório com paciente','resumo':'a sala da Shiva com o computador na manta, bandeja, carrinho e cartaz','canal':'shiva','exemplo':{'camera':{'x':-0.55,'z':0.9},'estado':{'manta':1.0,'notebook':{'visivel':False},'bandeja':{'visivel':False}}}},
 {'id':'irisac_placa','nome':'IRISAC com placa','resumo':'a sala do IRISAC com a placa da marca e o convite na parede','canal':'irisac'},
 {'id':'lotus_pastas','nome':'mesa da Lotus com pastas','resumo':'a sala da Lotus com três pastas de assunto na mesa','canal':'lotus','exemplo':{'camera':{'x':1.05,'z':0.9}}},
 {'id':'bandeja_de_perto','nome':'bandeja vista de cima','resumo':'bandeja de metal com três bolachas, vista de cima, sobre piso xadrez','canal':'livre','exemplo':{'camera':{'y':1.55,'z':0.12,'incl':-46}}},
]
@ambiente('pixel_central')
def _():
    """O fone do painel fica tampado até alguém pendurar: estado={'sem_fone': dict(visivel=False)} o mostra."""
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
BX,BZ,BY=-.70,3.30,.92      # onde o paciente está na bancada
@ambiente('shiva_paciente')
def _():
    """A manta abre com estado={'manta': 0..1}; a tampa, a ventoinha e as bolachas são de computador.pc ('pc_tampa', 'pc_vent', 'pc_bol1'); as da bandeja, 'band_bol1' a 3."""
    S=AMBIENTES['shiva'](); S.deitada=dict(S.deitada,hz=77); moveis.rampas(); computador.cores(); consultorio.cores()
    consultorio.cartaz_raio_x(S,-1.72,1.55,6.2); consultorio.carrinho_pecas(S,-1.85,5.4)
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
@ambiente('irisac_placa')
def _():
    """O convite pregado some com estado={'convite': dict(visivel=False)}."""
    S=AMBIENTES['irisac'](); S.deitada=dict(S.deitada,hz=97); moveis.rampas(); x,z=.40,6.22; moveis.placa_marca(S,x,1.90,z,'irisac',0,larg=1.5,mat='rosado',cor=('papel',5),moldura='papel')
    with S.nome('convite'):
        def conv(e): i,m=flores.convite(max(12,int(.60*e)),max(9,int(.44*e))); return i,m,(m.shape[1]/2,m.shape[0]/2)
        flores.desenho_em(S,conv,x-.72,1.51,z-.12)
    return S
PASTAS=(('p_rede','REDE','vermelho',(1.02,.752,4.34)),('p_caixa','CAIXA','ambar',(1.12,.790,4.03)),('p_comp','COMPUTADOR','azulao',(1.00,.828,3.72)))
@ambiente('lotus_pastas')
def _():
    """Cada pasta anda sozinha: estado={'p_rede':..., 'p_caixa':..., 'p_comp':...}. Outras palavras: marcas.pasta_assunto."""
    S=AMBIENTES['lotus'](); [rampa(n,*moveis.FIXO[n]) for n in('ambar','azulao')]; moveis.rampas()
    for n,texto,cor,(x,y,z) in PASTAS: marcas.pasta_assunto(S,x,z,y,texto,cor,nome=n)
    return S
@ambiente('bandeja_de_perto')
def _():
    """Para olhar de cima: camera=dict(y=1.55, z=.12, incl=-46)."""
    S=Sala(cx=90,horiz=150,olho=1.0); S.deitada=dict(cx=240,hz=112,f=335); moveis.rampas(); consultorio.cores(); S.amb,S.forca=.31,.52
    rampa('piso_casa','#3A3641','#5E5963','#86818A','#A9A5A4','#C6C2B9','#DEDACE')
    def piso(q): t=q.face=='topo'; i,j=np.floor(q.x/.5).astype(int),np.floor(q.z/.5).astype(int); fx(q,t,'piso_casa',2); fx(q,t&((i+j)%2==0),'piso_casa',1); fx(q,t&(np.abs(q.x-.1)<.05),'vermelho',2)
    S.caixa(0,-.1,0,12,.1,12,'piso_casa',tex=piso,sombra=False); consultorio.bandeja_metal(S,0,1.02,.62,nome='band'); S.livre=dict(x=(-2,2),y=(.2,3),z=(-2,3)); return S
