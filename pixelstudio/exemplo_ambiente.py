"""Um lugar novo que não é sala: a calçada de uma loja, de dia. Copie este arquivo para a pasta do seu vídeo como ambientes.py.
Olhar: python exemplo_ambiente.py saida.png"""
import sys,os
from salas import *
@ambiente('calcada')                                         # o nome que o Plano usa: Plano('calcada', ...)
def _():
    S=Sala(cx=90,horiz=165,olho=1.6)                         # câmera padrão do lugar; cx, horiz = ponto de fuga na tela
    S.amb,S.forca=.33,.56                                    # luz geral e luz de cima à esquerda (dia claro: .33; noite: .16 e .30)
    exterior(S,rua=(1.0,2.6),chao='calcada')                 # chão, rua com meio-fio, céu e prédios ao longe
    fachada(S,0,6.2,7,4.4,mat='reboco',texto='ASSISTÊNCIA',vaos=[(-1.9,.8,.2,2.4),(.8,0,1.7,2.2)])     # parede com vitrine e porta de verdade
    interior(S,-2.4,2.4,6.5,8.6)                             # o que se vê pelos vãos: uma sala simples atrás da parede
    estante_caixas(S,1.3,8.5,w=.9,h=1.9); balcao(S,-.8,7.8,w=1.5)
    reflexos(S,-.85,.8,6.45,2.1,1.6)                         # vidro da vitrine: só os reflexos, o resto é buraco
    porta_vidro(S,1.25,6.4,w=.9,h=2.2,nome='porta')          # abre com estado={'porta': [(0,0),(1,1)]}
    toldo(S,-.85,2.9,6.2,w=2.4); poste(S,2.1,3.2); arvore(S,-2.6,4.2)
    banco_praca(S,-1.2,5.6)
    van(S,3.4,1.8,0,texto='PIXEL')                           # anda com estado={'van': dict(x=[(0,0),(2,-6)])}
    return S
if __name__=='__main__':
    S=sala('calcada'); salva(sys.argv[1],np.hstack([S.render(estavel=True),S.render(cam=S.cam0.mais(giro=-18,z=.6),estavel=True),S.render(cam=S.cam0.mais(x=1,z=-1,y=.6),estado=dict(van=dict(x=-2.5)),estavel=True)]),2)
