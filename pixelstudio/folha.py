"""Atalho: python folha.py video.py [t0 t1] [n=24] [passo=1] [zoom=2]  |  python folha.py video.py confere"""
import sys,os
from render_ import carrega,main
if __name__=='__main__': v=carrega(os.path.abspath(sys.argv[1])); main(v,sys.argv[2:] if len(sys.argv)>2 and not sys.argv[2][0].isdigit() else ['folha']+sys.argv[2:])
