"""O que gente veste por cima da roupa: boia de patinho na cintura e óculos escuros. Importar já registra: from acervo.objetos import vestir.
    Ator('florista', acao='andar', boia=True, escuros=True)    em qualquer ação e vista; escuros=0..1 desce os óculos: 0 = nos olhos, 1 = na ponta do nariz
    Close('florista', escuros=[(0,0.),(.6,1.)])                no rosto grande; mao=dict(pose='segura', objeto='pato') põe a boia na mão
As ações de acervo/acoes/boia.py vestem, seguram e soltam a boia. Coisa nova de vestir: @veste e @no_close, em gente/gente_veste.py."""
import numpy as np
from math import sin,cos,radians
import gente,rosto_mao
from gente_corpo import _ry
from gente_tela import RAMPA,rampa
from gente_veste import cola,no_close,veste
from rosto_traco import hexs
from acervo.objetos.volume import _poe,peca
FICHAS=[
 {'id':'desenho_boia_vestida','nome':'boia na cintura','resumo':'pessoa de boia de patinho: boia=True em qualquer ação','canal':'livre','codigo':'de_boia'},
 {'id':'desenho_escuros','nome':'óculos escuros','resumo':'pessoa de óculos escuros que descem: escuros=0 a 1','canal':'livre','codigo':'de_escuros'},
]
EXEMPLOS={}
rampa('lente','#050F14','#0A2028','#143640','#2A5C64','#5E9C9C')
TAM_BOIA=.74      # a boia na cintura de gente: a do olho da Cygana tem 1
NA_CINTURA=7.     # altura dela, do quadril para cima
VESTIDA=(0.,NA_CINTURA,1.,TAM_BOIA,0.,0.)
def _boia(T,E,b,frente,so_cabeca=False):
    """Metade de trás ou da frente da boia. b = (lado, altura, frente) do meio dela a partir do quadril, tamanho, quanto a borda da frente sobe (graus) e giro da cabeça do pato."""
    l,y,f,tam,sobe,giro=b; p=E.tela(E.Q+_ry(np.array([l,y,f],float),E.g))[0]; te=radians(E.teta); a=-(E.teta+giro)*E.esp
    i,m,anc,z=peca('pato',T.E,giro=a,incl=13+sobe*cos(te),tomba=-sobe*sin(te)*E.esp,tam=round(tam,2)); k=(z>=0) if frente else (z<0)
    if so_cabeca: l=np.arange(len(m))[:,None]; k=k&(z>=25*tam*T.E*.55)&(l<anc[1]-2.4*tam*T.E)
    cola(T,i,m,anc,p,k)
@veste('boia',valor=lambda v,p:p if v is None else None if v is False else p or (VESTIDA if v is True else v),ordem=1)
def _boia_no_corpo(T,i,fase,b,P):
    """b = (lado, altura, frente, tamanho, sobe, giro), como em _boia. A metade de trás sai antes do corpo; P['pato_na_frente'] repete a cabeça do pato por cima dos braços."""
    if fase in ('atras','cabeca'): _boia(T,i['E'],b,fase=='cabeca')
    if fase=='frente' and P.get('pato_na_frente'): _boia(T,i['E'],b,True,True)
def _escuros(T,H,vista,esp,baixo):
    """Óculos escuros no corpo inteiro. baixo: 0 = nos olhos, 1 = na ponta do nariz."""
    q=lambda x,y:np.array([H[0]+esp*x,H[1]+y+3.4*baixo]); g=1 if T.E<1.3 else 2
    if vista=='frente':
        for a,b in ((-6.6,-2.),(.2,4.8)): T.poli([q(a,-10.6),q(b,-10.6),q(b,-8.4),q(b-1.,-6.8),q(a+1.,-6.8),q(a,-8.4)],'lente',-.22 if a<-1 else -.12); T.risca([q(a+.8,-8.),q(a+2.2,-9.6)],RAMPA['azulclaro'][3])
        T.risca([q(-2.,-9.8),q(.2,-9.8)],RAMPA['shoe'][1],g); T.risca([q(4.8,-9.8),q(6.4,-10.2-2.4*baixo)],RAMPA['shoe'][1],g)
    elif vista=='lado': T.poli([q(-9.6,-10.6),q(-5.4,-10.6),q(-5.6,-7.8),q(-6.8,-6.6),q(-9.,-7.)],'lente',-.2); T.risca([q(-5.4,-9.8),q(.6,-9.8-2.4*baixo)],RAMPA['shoe'][1],g); T.risca([q(-8.6,-8.),q(-7.4,-9.6)],RAMPA['azulclaro'][3])
    else: T.risca([q(-6.6,-10.2),q(-4.8,-9.8)],RAMPA['shoe'][1],g)
@veste('escuros',valor=lambda v,p:p if v is None or v is False else 0. if v is True else float(v),ordem=0)
def _escuros_no_corpo(T,i,fase,e,P):
    if fase=='cabeca': _escuros(T,i['cabeca'],P.get('vista_cab') or i['vista'],-1 if i['espelho'] else 1,e)
# no close ------------------------------------------------------------------------------------------------------------------------------
_LENTE=hexs('#081A20','#12323A','#1E4C54','#7CC4C4','#D8F4EC'); _ARO=hexs('#15161E','#3A3E4C')
def _lente(T,p,luz):
    m=T.mask(p); T.m|=m; T.img[m]=_LENTE[1]; l=np.where(m)[0]; y0,y1=l.min(),l.max(); T.pinta(m&(T.yy<y0+(y1-y0)*.34),_LENTE[0]); T.pinta(m&(T.yy>y0+(y1-y0)*.76),_LENTE[2])
    for a,b in luz: T.traco([a,b],_LENTE[3],1.8,m)
    T.pinta(m&~(np.roll(m,1,0)&np.roll(m,-1,0)&np.roll(m,1,1)&np.roll(m,-1,1)),_ARO[0]); T.pinta(m&~np.roll(m,2,0),_ARO[0])
def _escuros_f(s,b):
    b=float(b); T=s.T; a=s.g.get('larg',0); s.cam(1.25); y=11.5*b
    for x0,d,l in ((-14,-1,.95),(13,1,1.)): _lente(T,[(x0-d*9*l,-7+y),(x0+d*11*l,-7.4+y),(x0+d*11*l,-1+y),(x0+d*8.4*l,6.6+y),(x0+d*3,8.6+y),(x0-d*5*l,7+y),(x0-d*9*l,0+y)],[((x0-4,4+y),(x0+2,-3+y)),((x0-1,5+y),(x0+4,-1+y))])
    T.traco([(-5.6,-4+y),(0,-5+y),(4.6,-4+y)],_ARO[0],2.2); T.traco([(23.4,-4.6+y),(30+a,-4.8+y*.35),(34+a,-3.4)],_ARO[0],2.4); T.traco([(-24.2,-4.6+y),(-27-a,-4.6+y*.5)],_ARO[0],2.2)
def _escuros_l(s,b):
    b=float(b); T=s.T; s.cam(1); y=10.*b; x=-1.6*b
    _lente(T,[(-31+x,-7+y),(-20.6+x,-7+y),(-19.6+x,-1+y),(-22.4+x,7+y),(-26+x,8.6+y),(-29.4+x,5+y),(-31.2+x,-1+y)],[((-28+x,3+y),(-24.6+x,-3+y))]); T.traco([(-20.6+x,-4.6+y),(-8,-4.6+y*.45),(1,-4.4)],_ARO[0],2.4)
no_close('escuros',lado=_escuros_l)(_escuros_f)
def na_mao_close(M,nome,esc,p,**k):
    """Uma peça de volume.py na mão do close; p = onde fica o meio dela, nas medidas da mão."""
    T=M.T; E=esc*T.z; i,m,a,z=peca(nome,round(E*10)/10,**k); c=T.tr([p])[0]; x,y=int(round(c[0]-a[0])),int(round(c[1]-a[1])); I,Q=np.zeros_like(T.img),np.zeros_like(T.m); _poe(I,Q,i,m,x,y); T.img[Q]=I[Q]; T.m|=Q
@rosto_mao.objeto('pato')
def _cp(M): na_mao_close(M,'pato',4.1,(26,12),giro=-38,incl=16,tam=TAM_BOIA)
# uma figura de cada, para a biblioteca
def _pessoa(**k): d=gente.desenha('zelador','frente','parado',.4,**k); return d['img'],d['m']
def de_boia(): return _pessoa(boia=True)
def de_escuros(): return _pessoa(escuros=0.)
