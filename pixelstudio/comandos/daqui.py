"""O formato da pasta em que o comando foi chamado, para os comandos que não recebem um video.py (acervo.py e imagens.py): dentro de uma história horizontal, eles desenham deitado."""
import os,sys
def com_numpy():
    """Sai com o que fazer quando este Python não tem o NumPy: é o do sistema, e o do projeto está na .venv da raiz."""
    import importlib.util
    if importlib.util.find_spec('numpy'): return
    d=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); L=[os.path.join('.venv','Scripts','python.exe'),os.path.join('.venv','bin','python')]
    while not (a:=next((os.path.join(d,q) for q in L if os.path.isfile(os.path.join(d,q))),None)) and os.path.dirname(d)!=d: d=os.path.dirname(d)
    sys.exit(f'falta o NumPy neste Python ({sys.executable}). Rode o mesmo comando com o do projeto: '+(a or '.venv na raiz do repositório (README.md, instalação)'))
def formato():
    """Chame antes de importar o estúdio: o formato é decidido na primeira importação (motor/formato.py), pelo projeto.json de quem está em argv. A variável PIXELSTUDIO_FORMATO continua ganhando."""
    d=os.getcwd()
    while not os.path.isfile(a:=os.path.join(d,'projeto.json')):
        if os.path.dirname(d)==d: return
        d=os.path.dirname(d)
    antes=sys.argv[0]; sys.argv[0]=a
    try: import estudio      # noqa: F401
    finally: sys.argv[0]=antes
