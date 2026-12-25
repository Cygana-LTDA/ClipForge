"""Atalho: python comandos/folha.py video.py [t0 t1] [n=24] [passo=1] [zoom=2]  |  python comandos/folha.py video.py confere
O formato da tela é o do projeto.json da pasta do vídeo (motor/formato.py)."""
import sys,os
A=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # o estúdio
if __name__=='__main__' or A not in sys.path: sys.path.insert(0,A)      # rodado direto, comandos/ é a primeira do caminho e `import acervo` acharia o comando
import estudio
from render_ import carrega,main
if __name__=='__main__': v=carrega(os.path.abspath(sys.argv[1])); main(v,sys.argv[2:] if len(sys.argv)>2 and not sys.argv[2][0].isdigit() else ['folha']+sys.argv[2:])
