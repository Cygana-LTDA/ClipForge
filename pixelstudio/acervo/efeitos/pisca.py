"""O olho de quem vê: a passagem que pisca entre dois planos e as pálpebras em volta da imagem. Importar já registra:
from acervo.efeitos import pisca; Plano(..., entra=('pisca', .4)). Pálpebra parada: sobre=[pisca.palpebras(lambda t: .6)] (0 = fechado, 1 = tela inteira)."""
import numpy as np, formato
from formato import W,H
from efeitos import TRANSICOES
from estudio import Sobre
FICHAS=[
 {'id':'transicao_pisca','nome':'piscada','resumo':'a pálpebra fecha sobre um plano e abre no outro','canal':'livre','codigo':'pisca'},
]
def amendoa(abre,cy=None,larg=None):
    """Máscara do que fica FORA do olho aberto: a amêndoa entre as duas pálpebras. abre: 0 = fechado, 1 = tela inteira."""
    # na horizontal a amêndoa estica com a tela, e o meio fica entre duas linhas: fechado, não sobra fio nenhum
    cy=formato.escolhe(160,(H-1)/2) if cy is None else cy; larg=formato.escolhe(135.,135.*W/180) if larg is None else larg
    y,x=np.mgrid[0:H,0:W]; u=np.clip(1-np.abs((x-(W-1)/2)/larg)**1.9,0,1); a=abre*formato.escolhe(255.,255.*H/320); return (y<cy-a*u)|(y>cy+a*u)
def pisca(A,B,u,cor,n,**k):
    """Pisca: a pálpebra fecha sobre um plano e abre no outro. Lisa e escura, sem desenho nenhum: não é o símbolo da marca."""
    abre=(1-u*2)**1.4 if u<.5 else (u*2-1)**1.4; o=(A if u<.5 else B).copy(); m=amendoa(abre*.95); o[m]=np.array([.030,.032,.045],np.float32); return o
TRANSICOES['pisca']=pisca
def palpebras(f):
    """As pálpebras paradas em volta da imagem: é o olho quem está vendo. f(t) = abertura; 0 fecha em preto total."""
    return Sobre(lambda t:palpebras_img(f(t)),(W//2,H//2))
def palpebras_img(abre=.5): m=amendoa(abre) if abre>.02 else np.ones((H,W),bool); return np.zeros((H,W,3),np.float32)+np.array([.030,.032,.045],np.float32),m
