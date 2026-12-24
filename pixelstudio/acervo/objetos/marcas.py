"""Peças de marca que apareceram nos vídeos aprovados: a van da AtomX com o nome e a frase na lateral, a pasta de assunto da mesa da Lotus e a placa
pendurada da Lotus. Chame cores() antes, dentro do ambiente.
    van_atomx(S, 0, 4)                              portas de trás: estado={'van_porta': 0..1}; ela toda: estado={'van': dict(x=...)}
    pasta_assunto(S, 0, 3, .75, 'REDE')             estado={'p_rede': dict(giro=...)}
    placa_lotus(S, 0, 2.2, 4)                       sai com o nome; a flor facetada entra por simbolo=(img, m), porque o repositório não tem o vetor dela"""
import numpy as np, fonte, logo, moveis
from motor import hexs,rampa
from moveis import fx,letreiro
from acervo.objetos import galpao
from acervo.objetos.veiculos import _roda
FICHAS=[
 {'id':'van_atomx','nome':'van da AtomX','resumo':'van cinza da AtomX, com o nome e a frase da marca na lateral','canal':'atomx','cores':'marcas.cores','exemplo':{'args':[0,4]}},
 {'id':'pasta_assunto','nome':'pasta de assunto','resumo':'pasta de papelão colorida, deitada, com uma palavra na etiqueta','canal':'livre','cores':'marcas.cores','exemplo':{'args':[0,3,0.0,'REDE'],'camera':{'y':1.9,'incl':-32}}},
 {'id':'placa_lotus','nome':'placa da Lotus','resumo':'placa escura pendurada por correntes, com o nome e a linha da marca','canal':'lotus','cores':'marcas.cores','exemplo':{'args':[0,1.2,3],'kw':{'teto':2.0}}},
]
def cores():
    galpao.cores(); moveis.rampas(); rampa('van_c','#24242C','#3A3B45','#565860','#74767A','#97968F','#C9BFA6')
    if 'poente' not in moveis.NOMES: rampa('poente','#7A3A2E','#B05A34','#D98242','#EFA955','#F8CB78','#FFEBB4')
def van_atomx(S,x,z,frase='O X DA QUESTÃO',nome='van'):
    """Van cinza da equipe, de lado, com o nome escrito na lateral; as portas de trás ficam à esquerda. estado: van=dict(...), van_porta=0..1.
    O comprimento é o eixo x e a frente fica para +x. nome = como o estado a chama."""
    T1=logo.completo('atomx',44)
    def lado(q):
        f=(q.face=='frente'); q.pinta(f&(q.v<.16),nivel=-1); q.pinta(f&(np.abs(q.u-2.62)<q.fu*.6)&(q.v>.1),nivel=-1); q.pinta(f&(np.hypot(q.u-.75,q.v+.02)<.42),cor=('preto',1)); q.pinta(f&(np.abs(q.v-1.30)<q.fv*.6),nivel=1)
        moveis._mascara(q,f,T1,1.16/T1.shape[1],1.62,1.20,('fita',5)); letreiro(q,f,frase,('fita',4),.20,x=1.62,y=.60)
    def cab(q):
        f=(q.face=='frente')|(q.face=='tras'); u=np.where(q.face=='frente',q.u,.92-q.u); v=f&(u>.12)&(u<.80)&(q.v>.74)&(q.v<1.36); w=(q.face=='dir')&q.ret(.12,.72,q.w-.12,1.42); fx(q,w,'vidro',3); fx(q,v,'vidro',1); fx(q,v&(np.mod(u-q.v*.5,.6)<.10),'poente',3); q.pinta(f&(u<q.fu),nivel=-1); q.pinta(f&(np.hypot(u-.52,q.v+.02)<.42),cor=('preto',1)); fx(q,(q.face=='dir')&(q.v>.30)&(q.v<.44)&((q.u<.35)|(q.u>q.w-.35)),'luz',5); q.pinta(f&q.ret(.08,.55,.20,.60),cor=('preto',1))
    with S.nome(nome,pivo=(x,0,z)),S.em(x,z):
        with S.junto(): S.caixa(-.5,.28,0,3.1,1.72,1.75,'van_c',.08,tex=lado); S.caixa(1.51,.28,0,.92,1.55,1.72,'van_c',.08,tex=cab)
        S.caixa(2.12,.28,0,.55,.62,1.66,'van_c',.10,tex=lambda q:(fx(q,(q.face=='dir')&q.ret(.1,.25,.45,.45),'luz',5),fx(q,(q.face=='frente')&q.ret(q.w-.13,.30,q.w,.44),'luz',4))); S.caixa(2.38,.26,0,.12,.2,1.7,'preto',.1); S.caixa(0,.22,0,4.2,.10,1.6,'preto')
        for a in (-1.3,1.55): _roda(S,a,-.80,.33); _roda(S,a,.80,.33)
        for b in (-.5,.5): S.caixa(-.4,2.05,b,2.7,.05,.05,'viga',.1)
        S.caixa(-2.06,.45,0,.02,1.45,1.5,'preto',-.1)      # o escuro lá de dentro
        for lado_,b in ((1,-.86),(-1,.86)):
            with S.nome(nome+f'_p{0 if lado_>0 else 1}',pivo=(-2.07,0,b)): S.caixa(-2.08,.34,b+lado_*.43,.05,1.60,.85,'van_c',.05,tex=lambda q:(q.pinta(q.moldura(.06,.06,q.w-.06,q.h-.06),nivel=-1),fx(q,(q.face!='topo')&q.ret(.15,.95,q.w-.15,1.42),'vidro',1)))
        with S.nome(nome+'_escada'):
            for b in (-.28,.02): S.caixa(-.4,2.10,b,2.5,.06,.05,'ocre',.15)
            for a in np.arange(-1.5,.8,.32): S.caixa(a,2.10,-.13,.05,.05,.30,'ocre',.1)
    S.controles[nome+'_porta']=lambda v:{nome+'_p0':dict(giro=-105*v),nome+'_p1':dict(giro=105*v)}
def pasta_assunto(S,x,z,y=.752,texto='REDE',cor='vermelho',giro=0,nome=None):
    """Pasta deitada, de 60 x 36 cm, com a etiqueta legível de cima. nome no estado: 'p_' e as quatro primeiras letras do texto, se não disser."""
    def t(q):
        f=q.face=='topo'; q.pinta(f&q.moldura(0,0,q.w,q.h,.008),nivel=1); m=f&q.ret(.02,.09,q.w-.02,.21); fx(q,m,'papel',5); letreiro(q,m,texto,('preto',1),.0615,x=.30,y=.15); q.pinta((q.face!='topo')&(q.v>q.h*.35)&(q.v<q.h*.8),'papel',soma=.1); q.pinta(f&q.ret(.36,.25,.46,.33),nivel=1)
    with S.nome(nome or 'p_'+texto.lower()[:4],pivo=(x,y,z)),S.em(x,z,y,giro): S.caixa(0,0,0,.60,.036,.36,cor,.02,tex=t); S.caixa(-.12,.018,.19,.12,.012,.05,cor,.05)
def _placa(simbolo,linhas):
    w=140; topo=8 if simbolo is None else 7+simbolo[1].shape[0]+4; h=topo+24+11*len(linhas)+3; I=np.zeros((h,w,3),np.float32)+hexs('#15161F')[0]; c=hexs('#C9303A')[0]; I[:2]=I[-2:]=c; I[:,:2]=I[:,-2:]=c
    def poe(q,x,y,cor): a,b=q.shape; I[y:y+a,x:x+b][q]=hexs(cor)[0]
    if simbolo is not None: i,k=simbolo; a=(w-k.shape[1])//2; I[7:7+k.shape[0],a:a+k.shape[1]][k]=i[k]
    a,b=fonte.escreve('LOTUS','g'),fonte.escreve('SQUAD','g'); x=(w-a.shape[1]-7-b.shape[1])//2; poe(a,x,topo-5,'#F6F1E4'); poe(b,x+a.shape[1]+7,topo-5,'#E0383F')
    for n,l in enumerate(linhas): q=fonte.escreve(l,'p'); poe(q,(w-q.shape[1])//2,topo+18+11*n,'#C8C0AE')
    return I
def placa_lotus(S,x,y,z,w=1.42,teto=3.3,simbolo=None,linhas=('TECNOLOGIA','COM PROPÓSITO'),nome='placa'):
    """A placa da casa, pendurada por duas correntes até `teto`. simbolo = (img, m) da flor com uns 46 pixels de largura; sem ele, só o nome.
    A marca de mão na massa que um dia ficou nela é pao_de_perto.marca_de_mao(S, x+.5, y+.6, z-.035). estado={'placa': dict(tomba=, y=)}."""
    I=_placa(simbolo,linhas); h=w*I.shape[0]/I.shape[1]
    with S.nome(nome,pivo=(x,y+h,z)): S.caixa(x,y,z,w,h,.05,'preto',.05,tex=lambda q:q.imagem(q.face=='frente',I)); [S.caixa(x+a*w*.38,y+h,z,.02,max(teto-y-h,.05),.02,'metal',.1,sombra=False) for a in (-1,1)]
