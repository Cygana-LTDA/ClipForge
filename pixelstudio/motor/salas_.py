"""Os lugares, por nome. sala('pixel') devolve a Sala montada (a aprovada, sem o personagem, com as paredes que faltavam);
@ambiente('rua') registra um lugar novo. Cada lugar tem a sua paleta. Uso e limites de cada sala: README.md."""
import sys,importlib
import numpy as np, motor
from motor import *
import moveis
from moveis import *
from moveis import fx, letreiro
_BASE=(list(NOMES),motor.PAL.copy())
AMBIENTES={}; _FEITAS={}
def ambiente(nome):
    """Registra uma função sem argumentos que monta e devolve a Sala. Só roda na primeira vez que o lugar é usado, em cada processo."""
    def d(f): AMBIENTES[nome]=f; return f
    return d
def sala(nome):
    if nome not in _FEITAS:
        if nome not in AMBIENTES: raise KeyError(f'ambiente {nome!r} não existe; há {sorted(AMBIENTES)}')
        NOMES[:]=_BASE[0]; motor.PAL=_BASE[1].copy(); S=AMBIENTES[nome](); S.guarda_paleta(); S.nome_lugar=nome; _FEITAS[nome]=S
    S=_FEITAS[nome]; S.ativa(); return S
def _aprovada(nome):
    n='acervo.lugares.sala_'+nome; sys.modules.pop(n,None); m=importlib.import_module(n); S=m.S; S.recortes=[r for r in S.recortes if r['nome']!='pessoa']; S.pe=None
    if '_sombra' in S.grupos: S.pecas=[p for p in S.pecas if p not in S.grupos['_sombra'].pecas]
    moveis.rampas(); return S,m
def _liso(q): pass
# As cinco aprovadas. O que está fora do quadro original é novo e simples: serve para virar a câmera e fazer contraplano.
@ambiente('lotus')
def _():
    S,m=_aprovada('lotus')
    def lado(q): f=q.face=='esq'; m.fio(q,f,3)
    def tras(q): f=q.face=='tras'; m.relevo(q,q.x,[([(-.9,2.2),(.8,4.3),(2.5,2.2),(.8,.1)],.05)]); m.fio(q,f)
    S.fecha(frente=-1.4,tex_dir=lado,tex_frente=tras)
    moveis.porta_parede(S,3.2,4.9,90,nome='porta',mat='nogueira'); moveis.quadro(S,3.2,1.25,2.8,90,w=1.3,h=.8,mat='vermelho',moldura='preto')
    with S.nome('aparador'): moveis.gaveteiro(S,.4,-1.4,180,w=1.6,h=.8,col=3,lin=2,mat='nogueira')
    moveis.quadro(S,.4,1.3,-1.4,180,w=1.0,h=.7,mat='preto'); return S
@ambiente('pixel')
def _():
    S,m=_aprovada('pixel')
    def tras(q): m.parede(q,q.x,.10,q.face=='tras',.05)
    S.fecha(frente=-1.4,mat='rubro',tex_frente=tras); moveis.estante_caixas(S,-1.0,-1.2,180,w=1.2,cores=('cinza','vermelho','preto','alvo')); moveis.quadro(S,.8,1.2,-1.4,180,w=1.1,h=.8,mat='preto',moldura='alvo'); return S
@ambiente('atomx')
def _():
    S,m=_aprovada('atomx')
    def lado(q,face='dir'):
        f=q.face==face; q.pinta(f&(np.abs(q.y-1.05)<.02),nivel=-1); q.pinta(f&(q.y<.13),'forro',soma=-.02); q.pinta(f&(np.abs(q.y-.14)<q.fv*.6),nivel=1); q.pinta(f&(np.mod(q.z if face=='dir' else q.x,1.2)<q.fu),nivel=-1)
    for p in S.grupos['parede_esq'].pecas: p.tex=lado
    S.fecha(frente=-1.4,mat='concreto',tex_frente=lambda q:lado(q,'tras'))
    with S.nome('bancada'): moveis.mesa_escritorio(S,.2,-1.0,180,w=1.6,mat='aco'); moveis.monitor(S,.0,-1.05,giro=180,tela='grafico'); moveis.roteador(S,.6,-1.0,.74,180)
    with S.nome('armario'): moveis.gaveteiro(S,-2.0,2.2,-90,w=1.4,h=1.1,mat='aco')
    moveis.quadro(S,-2.0,1.5,2.2,-90,w=1.1,h=.7,mat='azulao',moldura='metal'); return S
@ambiente('shiva')
def _():
    S,m=_aprovada('shiva')
    def esq(q): f=q.face=='dir'; q.pinta(f,soma=.03); m.azulejo(q,q.z,q.fu,f)
    def tras(q): f=q.face=='tras'; q.pinta(f,soma=.03); m.azulejo(q,q.x,q.fu,f)
    S.fecha(frente=-1.4,tex_esq=esq,tex_frente=tras); moveis.porta_parede(S,-2.3,4.6,-90,mat='gaveta',nome='porta')
    with S.nome('estante'): moveis.estante_caixas(S,-.2,-1.2,180,w=1.4,cores=('gaveta','metal','preto','vermelho'),mat='tampo')
    return S
class SoDentro(Peca):
    """Parede curva que só existe para quem está dentro: de fora a câmera olha através dela."""
    def hit(s,o,d,longe=None,eps=1e-4):
        t,f=Peca.hit(s,o,d,longe,eps); k=np.isfinite(t)
        if k.any():
            D=np.broadcast_to(d,(*t.shape,3))[k]; P=np.broadcast_to(o,(*t.shape,3))[k]+t[k][:,None]*D; n=(P-s.c); n[:,1]=0; fora=(n*D).sum(-1)<0
            if fora.any(): i=np.where(k)[0][fora]; t2,f2=Peca.hit(s,P[fora]+D[fora]*1e-3,D[fora],None,1e-3); t[i]=t[i]+1e-3+t2; f[i]=f2
        return t,f
@ambiente('irisac')
def _():
    S,m=_aprovada('irisac')
    with S.em(*m.C):
        with S.nome('parede_frente'): p=S.cilindro(0,0,0,m.RP,m.TETO,'muro',aberto=('topo','base'),sombra=False,tex=m.parede,arco=(-55.2,55.2)); p.__class__=SoDentro
    a=np.radians(38)
    with S.nome('porta_vidro_grupo'): moveis.porta_vidro(S,m.C[0]+np.sin(a)*(m.RP-.12),m.C[1]-np.cos(a)*(m.RP-.12),180-38,w=1.1,h=2.2,mat='branco',nome='porta',fundo=('noite',2))
    S.livre=dict(x=(-2.,2.),y=(.3,3.8),z=(-1.4,6.)); return S
