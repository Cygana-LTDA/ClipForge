"""Põe a pasta do estúdio no caminho de importação, de onde quer que a peça seja chamada."""
import os,sys
A=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if A not in sys.path: sys.path.insert(0,A)
