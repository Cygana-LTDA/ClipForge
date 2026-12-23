"""O que cerca o plano inteiro."""
import numpy as np
from motor import W
from motor import H
from motor import acaso_v
from efeitos import C,PRETO,XX,YY
from efeitos import MOLDURAS
FICHAS=[
 {'id': 'moldura_lembranca', 'nome': 'moldura de lembrança', 'resumo': 'borda de lembrança em volta do plano', 'canal': 'livre', 'codigo': 'lembranca'},
 {'id': 'moldura_cinema', 'resumo': 'faixas de cinema em cima e embaixo', 'canal': 'livre', 'codigo': 'cinema'},
]

def lembranca(img,t):
    """Quadro de lembrança: borda clara de blocos com canto redondo e cor puxada para o quente."""
    o=np.clip(img*np.array([1.06,.98,.86])+np.array([.05,.03,.02]),0,1); b=np.minimum(np.minimum(XX,W-1-XX),np.minimum(YY,H-1-YY)); s=(acaso_v(XX//4,YY//4,int(t*4))*4).astype(int); q=np.minimum(XX,W-1-XX)+np.minimum(YY,H-1-YY)
    k=(b<5+(s>1)*4)|(q<18+(s>2)*4); o[k]=C('#F7F0D8'); o[(b<9+(s>2)*4)&~k]=C('#E8DDBC'); return o.astype(np.float32)
def cinema(img,t,h=34): img=img.copy(); img[:h]=PRETO; img[-h:]=PRETO; return img

MOLDURAS.update(lembranca=lembranca,cinema=cinema)
