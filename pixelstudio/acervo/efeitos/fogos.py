"""Fogos no céu e sorriso de quem está longe. Importar já registra: from acervo.efeitos import fogos.
    Efeito('fogos', cores=(...), semente=3)      só onde a cena mostra o céu; o prédio e as pessoas ficam na frente
    Efeito('sorrisos', fora=(nomes), barba=(nomes))      para plano aberto, com expressao='neutro' no Ator; barba = quem tem barba, em que só os dentes aparecem"""
import numpy as np
from motor import H,W
from efeitos import EFEITOS
_h=lambda *c:np.array([[int(x[i:i+2],16) for i in (1,3,5)] for x in c],np.float32)/255
FICHAS=[
 {'id': 'fogos', 'nome': 'fogos de artifício', 'resumo': 'fogos de artifício só no céu da cena', 'canal': 'livre', 'exemplo': {'lugar': 'fachada_2027', 'camera': {'y': 1.5}}},
 {'id': 'sorrisos', 'nome': 'sorriso de longe', 'resumo': 'sorriso aberto para quem está longe da câmera, de frente', 'canal': 'livre'},
]

def e_fogos(img,t,d,pt,info,cores=('#FF8A80','#FFE9A0','#FFFFFF','#E23A40'),semente=3):
    """Fogos só no céu: abrem, param e caem. O prédio e as pessoas ficam na frente."""
    kx,ky=W/180,H/320; ceu=~np.isfinite(info['prof']); L=((12,60),(168,34),(60,14),(172,120),(8,136),(128,10),(166,72),(16,22),(174,170))
    def p(X,Y,c):
        if 0<=X<W and 0<=Y<H and ceu[Y,X]: img[Y,X]=c
    for k in range(18):
        u=t-(k*.30-.75)
        if not 0<=u<1.4: continue
        r=np.random.default_rng(semente*100+k); x,y=L[k%9]; x,y=x*kx,y*ky; R=r.uniform(24,36); c=_h(cores[k%len(cores)])[0]; e=1-(1-min(u/.6,1))**3
        for i in range(26):
            a=2*np.pi*(i+.5*(i%2))/26; q=R*(1. if i%2 else .60)
            for j in range(6):
                f=e-j*.055
                if f<=0 or u>.95+.03*(i%9) or (u>.7 and (i+j)%2): continue
                X,Y=int(x+np.cos(a)*q*f),int(y+np.sin(a)*q*f+9*u*u); p(X,Y,c*(1-.13*j)); j or p(X+1,Y,c)
    return img
def e_sorrisos(img,t,d,pt,info,fora=('irisac','cygana'),barba=('lotus','atomx','shiva','equipe_a_moletom','lotus_b')):
    """Sorriso aberto para quem está longe, de frente: o do estúdio some quando o corpo é reduzido. Ponha expressao='neutro' no Ator."""
    for q in info['atores']:
        n=q['nome']
        if n in fora or q.get('close') or q.get('cabeca') is None or q['vista']!='frente': continue
        X,Y,z=info['cam'].ve(q['p']); e=info['cam'].f/z/63.; x=int(round(X-q['ancora'][0]))+int(round(q['cabeca'][0]))-(n in barba); y=int(round(Y-q['ancora'][1]))+int(round(q['cabeca'][1]+6.2*e))
        if not(2<=x<W-4 and 1<=y<H-3): continue
        s=img[y-2,x-1]*np.array([.52,.36,.36]); img[y,x-1:x+2]=(.98,.95,.88)
        if n not in barba: img[y,x-2]=img[y,x+2]=s; img[y+1,x-1:x+2]=s
    return img
EFEITOS.update(fogos=e_fogos,sorrisos=e_sorrisos)
