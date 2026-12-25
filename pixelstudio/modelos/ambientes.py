"""Lugares, peças e gestos só desta história. O que servir a outros vídeos vai para pixelstudio/acervo/, com a ficha ao lado.
Olhar os lugares: python ambientes.py saida.png"""
import sys,estudio_perto                                       # acha o pixelstudio/ sozinho
from salas import *
# from acervo.lugares import padaria                           # traz os lugares e móveis de um assunto do acervo
@ambiente('{{nome}}_sala')                                     # exemplo: troque pelo seu lugar
def _():
    S=Sala(cx=90,horiz=150,limpa=True); {{deitada}}S.amb,S.forca=.30,.45             # luz geral e luz de cima; noite: .16 e .30
    rampa('{{nome}}_parede','#3A3140','#54475A','#6E5F73','#8A7A8C','#A696A5','#C2B4BE')      # do escuro para o claro
    S.comodo(esq=-2.2,dir=2.2,fundo=5,teto=2.9,mat='{{nome}}_parede')
    janela(S,-.9,1.0,4.98); estante(S,1.5,4.7); mesa(S,.9,3.7,1.1,.6); planta(S,-1.7,4.4)
    with S.nome('lampada'): lampada_pendente(S,.2,3.4,y=2.0,teto=2.9)      # com nome, o plano mexe nela: estado={'lampada': dict(luz=0)}
    return S
if __name__=='__main__':
    S=sala('{{nome}}_sala'); salva(sys.argv[1],np.hstack([S.render(estavel=True),S.render(cam=S.abertura.mais(giro=-14,z=.5),estavel=True)]),2)
