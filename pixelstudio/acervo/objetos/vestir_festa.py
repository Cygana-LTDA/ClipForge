"""O que se veste na festa de fim de ano. Importar já registra: from acervo.objetos import vestir_festa.
    Ator('shiva', escuros_quadrados=1, lente=1)              óculos escuros por cima dos de grau; lente = a lupa dourada por cima dos dois
    Close('shiva', escuros_quadrados=1, lente=0..1)          a lente desce do alto até o olho
    Ator('cygana', acessorio='chapeu_festa')                 ou 'chapeu_caindo', de lado, na hora do susto
Óculos escuros que descem pelo nariz são os de vestir.py (escuros=)."""
import numpy as np
import gente
from gente_tela import RAMPA,hexs
from gente_objetos import bola
from gente_veste import veste,no_close
from acervo.personagens import cygana as CY
from acervo.objetos.na_mao_fim_de_ano import P2
FICHAS=[
 {'id': 'desenho_escuros_quadrados', 'nome': 'óculos escuros quadrados', 'resumo': 'óculos escuros grandes e retos: escuros_quadrados=1 em qualquer ação', 'canal': 'livre', 'codigo': 'de_escuros_quadrados', 'exemplo': {'chama': []}},
 {'id': 'desenho_lente', 'nome': 'lente por cima dos óculos', 'resumo': 'lupa dourada por cima dos óculos: lente=0 a 1, desce no close', 'canal': 'livre', 'codigo': 'de_lente', 'exemplo': {'chama': []}},
 {'id': 'desenho_chapeu_festa', 'nome': 'chapéu de festa', 'resumo': "chapéu de cone com pompom na Cygana: acessorio='chapeu_festa' ou 'chapeu_caindo'", 'canal': 'cygana', 'codigo': 'olho_chapeu', 'exemplo': {'chama': []}},
]

@veste('escuros_quadrados',ordem=5)
def _escuros(T,i,fase,v,P):
    if fase!='frente' or i.get('cabeca') is None or not v: return
    H=i['cabeca']; E=i['E']; q=lambda x,y:np.array([H[0]+E.esp*x,H[1]+y]); te=E.teta
    if te<50: T.poli([q(-8,-12),q(6.6,-12),q(6.4,-8.2),q(1.6,-7.4),q(-.4,-10),q(-2.4,-7.4),q(-7.6,-8.2)],'black',.0); T.px(P2(q(-6,-11),q(2,-11)),RAMPA['white'][2])
    elif te<110: T.poli([q(-9,-12),q(-3.4,-12),q(-3.8,-7.8),q(-8.6,-8)],'black',.0); T.risca([q(-4,-11.4),q(3,-10.6)],RAMPA['black'][1])
@veste('lente',ordem=6)
def _lente(T,i,fase,v,P):
    if fase!='frente' or i.get('cabeca') is None or not v: return
    H=i['cabeca']; E=i['E']; q=lambda x,y:np.array([H[0]+E.esp*x,H[1]+y])
    if E.teta<110: bola(T,q(3.4,-9.8),3.7,'it_ouro',-.1); bola(T,q(3.4,-9.8),2.4,'it_gelo',-.2,sombra=0); T.risca([q(5.6,-7.6),q(8.6,-3.4)],RAMPA['it_ouro'][2],1 if T.E<1.3 else 2)
_PR=hexs('#07070B','#14151D','#2A2C38','#5A5E70','#C8CEDC'); _OU=hexs('#5A3A16','#8E6420','#C8962E','#EAC254','#FBE69A'); _VI=hexs('#24465A','#4E8296','#8EC0CC','#D2EEF0','#FFFFFF')
def _oval(T,x,y,rx,ry,cor,n=24): th=np.linspace(0,2*np.pi,n,False); T.pinta(T.mask(np.stack([x+rx*np.cos(th),y+ry*np.sin(th)],1)),cor)
@no_close('escuros_quadrados')
def _escuros_close(s,v):
    if not v: return
    T=s.T; s.cam(1.05); y=22*(1-float(v))*-1
    for a in (-1,1): x=2.+a*13.4; p=[(x-10.8,y-6.4),(x+10.8,y-6.4),(x+10.,y+4.6),(x+5,y+8.2),(x-5,y+8.2),(x-10,y+4.6)]; T.pinta(T.mask(p),_PR[1]); T.pinta(T.mask([(x-9.2,y-4.8),(x+9.2,y-4.8),(x+8.4,y+3.8),(x+4,y+6.6),(x-4,y+6.6),(x-8.4,y+3.8)]),_PR[0]); T.traco([(x-6,y+2),(x-1,y-3.4)],_PR[3],1.8); T.traco([(x-2.6,y+3),(x+1.4,y-1.6)],_PR[2],1.2)
    T.traco([(-9.4,y-6),(13.4,y-6)],_PR[2],2.4); T.traco([(-9,y-4.6),(-25,y-6)],_PR[1],2.); T.traco([(26,y-5.4),(33,y-6)],_PR[1],2.)
@no_close('lente')
def _lente_close(s,v):
    if not v: return
    T=s.T; s.cam(1.15); x,y=15.6,-40*(1-float(v)); T.traco([(x+9,y+9),(x+20,y+24)],_OU[1],5.); T.traco([(x+8.6,y+8),(x+19,y+22)],_OU[3],2.)
    _oval(T,x,y,14.2,14.2,_OU[1]); _oval(T,x-.6,y-.6,13.2,13.2,_OU[3]); _oval(T,x,y,11.2,11.2,_OU[1]); _oval(T,x,y,10.2,10.2,_VI[1]); _oval(T,x-1,y-1,8.4,8.4,_VI[2]); T.traco([(x-6,y+1),(x-3.6,y-4.4),(x+1,y-6.4)],_VI[4],2.); T.traco([(x+2,y+6),(x+5.4,y+2)],_VI[3],1.4)

# Cygana: chapéu de festa --------------------------------------------------------------------------------------------------------------
@CY.acessorio('chapeu_festa',onde=(0.,8.5,0.),raio=26.,gira=1.)
@CY.acessorio('chapeu_caindo',onde=(30.,2.,8.),raio=26.,gira=1.)
def _chapeu(P,cheio=False):
    x,y,z=P.T; r=np.hypot(x,z); h=22.; R=10.5*(1-np.clip(y,0,h)/h); c=np.maximum(np.maximum((r-R)*.9,-y),y-h); b=np.linalg.norm(P-np.array([0,h+.8,0]),axis=1)-3.
    if not cheio: return np.minimum(c,b)
    k=np.mod(y+np.arctan2(z,x)*2.2,7.)<3.2; return CY.Junta(len(P)).poe(c,np.where(k,CY.NOME['faixa'],CY.NOME['lona']),1).poe(b,'lona',2).sai(True)

# uma figura de cada, para a biblioteca
def _pessoa(**k): d=gente.desenha('zelador','frente','parado',.4,**k); return d['img'],d['m']
def de_escuros_quadrados(): return _pessoa(escuros_quadrados=1)
def de_lente(): return _pessoa(escuros_quadrados=1,lente=1)
def olho_chapeu(): d=gente.desenha('cygana',acao='parado',t=.4,escala=1.5,acessorio='chapeu_festa'); return d['img'],d['m']
