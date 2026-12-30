"""A fábrica de colchões vista pelo vidro do escritório da dona, pela câmera do celular dela, e a mesma fábrica em cada mês.
    estado: 'mes' dict(txt='DEZ') no placar; 'janelas' dict(tempo='dia'|'temporal'|'noite', raio=0/1); 'carro', 'nobreak', 'empilhadeira' e 'cadeira' dict(x=); 'rede' e 'nobreak' dict(ligado=0/1); 'pilhao' dict(tomba=graus).
    Efeitos dela em acervo/efeitos/fabrica_em_apuros.py. Os desenhos planos (boleto, envelopes, lista de gastos) em acervo/objetos/desenhos_da_fabrica.py."""
import numpy as np
from salas import *
from motor import acaso_v
from acervo.objetos.moveis_da_fabrica import *
from acervo.objetos.moveis_da_fabrica import LADO,FUNDO,TETO
FICHAS=[
 {'id': 'fabrica', 'resumo': 'fábrica de colchões atrás do vidro do escritório, com o servidor num colchão de rodinhas', 'canal': 'livre', 'nome': 'fábrica de colchões'},
 {'id': 'fabrica_jan', 'resumo': 'a fábrica com o nobreak gigante; temporal pelo estado', 'canal': 'livre', 'nome': 'fábrica em janeiro'},
 {'id': 'fabrica_abr', 'resumo': 'a fábrica com armário de rede, empilhadeira e colchões no chão', 'canal': 'livre', 'nome': 'fábrica em abril'},
 {'id': 'fabrica_jun', 'resumo': 'a fábrica com bandeirinhas de São João e a mesa do funcionário', 'canal': 'livre', 'nome': 'fábrica em junho'},
 {'id': 'fabrica_nov', 'resumo': 'a fábrica com o colchão de surfe, para a onda de mensagens', 'canal': 'livre', 'nome': 'fábrica em novembro'},
 {'id': 'fabrica_pilha', 'resumo': 'a fábrica com a pilha gigante que tomba', 'canal': 'livre', 'nome': 'fábrica com a pilha'},
 {'id': 'fabrica_fim', 'resumo': 'a fábrica com todos os colchões caídos', 'canal': 'livre', 'nome': 'fábrica depois da queda'},
]
def base(tempo='dia',extra=None,pilhas=True):
    """A fábrica e o canto do escritório; extra(S) põe as coisas do mês. pilhas=False tira as duas pilhas da frente."""
    S=Sala(cx=90,horiz=97,olho=1.12,limpa=True); S.deitada=dict(cx=240,hz=122,f=252); S.amb,S.forca=.42,.40; cores()
    def parede(q):
        a=np.where((q.face=='dir')|(q.face=='esq'),q.z,q.x); f=(q.face!='topo')&(q.face!='base'); q.pinta(f&(q.y<1.25),'fb_barra',soma=.03); q.pinta(f&(np.abs(q.y-1.25)<np.maximum(q.fv,.03)),'fb_pano',soma=.05); q.pinta(f&(np.mod(a,1.7)<np.maximum(q.fu,.05))&(q.y>1.25),nivel=-1)
    def piso(q):
        f=q.face=='topo'; i,j=np.floor(q.x/1.5).astype(int),np.floor(q.z/1.5).astype(int); q.pinta(f,soma=np.array([-.025,0,0,.025])[(acaso_v(i,j,5)*4).astype(int)]); q.pinta(f&(q.grade(q.x,q.fu,1.5)|q.grade(q.z,q.fv,1.5)),nivel=-1)
        for zz in (4.55,7.05): q.pinta(f&(np.abs(q.z-zz)<.05),'fb_vermelho',soma=.05)
    S.comodo(esq=-LADO,dir=LADO,fundo=FUNDO,teto=TETO,mat='fb_parede',mat_piso='fb_piso',mat_teto='fb_parede',tex_fundo=parede,tex_esq=parede,tex_dir=parede,tex_piso=piso); S.fecha(frente=-1.2,mat='fb_parede')
    for z in (4.2,7.2,10.2): S.caixa(0,TETO-.30,z,2*LADO,.22,.18,'fb_barra',.02,sombra=False)
    with S.nome('janelas'): [janelao(S,x,2.35) for x in (-3.0,3.55)]
    placar_do_mes(S,1.32,2.98)
    bordadeira(S,.35,10.6); rolos_de_tecido(S,-3.6,11.6); rolos_de_tecido(S,4.0,11.6)
    pilha(S,-2.45,8.3,8,semente=1); pilha(S,2.75,8.3,7,semente=2); pilha(S,-4.0,9.6,6,semente=4)
    if pilhas: pilha(S,2.35,4.0,3,semente=3); pilha(S,-2.6,3.7,2,semente=5)
    for x,z in ((-1.55,7.4),(1.55,7.4),(0,10.)): campanula(S,x,z)
    if extra: extra(S)
    vidro_do_escritorio(S); canto_do_escritorio(S); return S
@ambiente('fabrica')
def _(): return base(extra=carro_do_servidor)
@ambiente('fabrica_jan')
def _(): return base(extra=lambda S:(nobreak_gigante(S)))
def _abr(S):
    armario_de_rede(S); empilhadeira_menta(S)
    for i,c in enumerate(('fb_azul','fb_rosa','fb_menta')): colchao(S,-.24+i*1.06,0,4.75,1.02,.95,.22,c)
@ambiente('fabrica_abr')
def _(): return base(extra=_abr,pilhas=False)
@ambiente('fabrica_jun')
def _(): return base(extra=lambda S:(boleto_no_chao(S),bandeirinhas(S),posto_do_funcionario(S),pilha(S,1.55,5.0,4,w=1.15,d=.95,semente=2)),pilhas=False)
@ambiente('fabrica_nov')
def _(): return base(extra=prancha,pilhas=False)
@ambiente('fabrica_pilha')
def _(): return base(extra=pilhao,pilhas=False)
@ambiente('fabrica_fim')
def _(): return base(extra=desabou,pilhas=False)
