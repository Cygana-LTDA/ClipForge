"""O nome com que os lugares sempre foram importados: from salas import *. O código está em motor/salas_.py; este arquivo existe para o
`ambientes.py` de uma história rodar sozinho, antes de alguém importar o estúdio."""
import sys,estudio,salas_
sys.modules[__name__]=salas_      # o mesmo módulo com os dois nomes: a lista de lugares é uma só
