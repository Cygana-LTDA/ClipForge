"""O formato da pasta em que o comando foi chamado, para os comandos que não recebem um video.py (acervo.py e imagens.py): dentro de uma história horizontal, eles desenham deitado."""
import os,sys
def formato():
    """Chame antes de importar o estúdio: o formato é decidido na primeira importação (motor/formato.py), pelo projeto.json de quem está em argv. A variável PIXELSTUDIO_FORMATO continua ganhando."""
    d=os.getcwd()
    while not os.path.isfile(a:=os.path.join(d,'projeto.json')):
        if os.path.dirname(d)==d: return
        d=os.path.dirname(d)
    antes=sys.argv[0]; sys.argv[0]=a
    try: import estudio      # noqa: F401
    finally: sys.argv[0]=antes
