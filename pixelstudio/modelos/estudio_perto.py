"""Põe o pixelstudio/ no caminho do Python: a variável PIXELSTUDIO ou a primeira pasta pixelstudio/ subindo a partir daqui."""
import os,sys
def _acha():
    p=os.environ.get('PIXELSTUDIO'); d=os.path.dirname(os.path.abspath(__file__))
    if p:
        if os.path.exists(os.path.join(p,'estudio.py')): return os.path.abspath(p)
        raise SystemExit(f'PIXELSTUDIO aponta para {p}, que não tem estudio.py')
    while True:
        c=os.path.join(d,'pixelstudio')
        if os.path.exists(os.path.join(c,'estudio.py')): return c
        if os.path.dirname(d)==d: raise SystemExit('não achei a pasta pixelstudio/; diga onde ela está na variável PIXELSTUDIO')
        d=os.path.dirname(d)
PIXELSTUDIO=_acha()
if PIXELSTUDIO not in sys.path: sys.path.insert(0,PIXELSTUDIO)
