"""Shiva Labs: «Como funciona um HD?». python video.py planos | folha t0 t1 | quadro t | confere | final
Doze planos que parecem um só. Quem desenha é filme_hd.quadro; aqui ficam os tempos e a porta do estúdio."""
import hashlib, os, sys; AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [AQUI, os.path.dirname(os.path.dirname(AQUI))]      # a pasta da história e o estúdio
from estudio import *
import efeitos, filme_hd
from acervo.efeitos import encaixe, explica
from acervo.objetos import fio_de_cabelo, hd_aberto
from acervo.tecnicas import forma_livre
# o lugar `hd` não é a sala do plano: sem esta soma o cache não veria mudança no modelo
VERSAO = hashlib.sha1(b''.join(open(m.__file__, 'rb').read() for m in (filme_hd, hd_aberto, fio_de_cabelo, forma_livre, explica, encaixe))).hexdigest()
def e_filme(img, t, d, pt, info, inicio=0., versao=''): return filme_hd.quadro(int(round((inicio + t) * 12))).astype(np.float32)
efeitos.EFEITOS['filme_hd'] = e_filme
v = Video('shiva', nome='shiva-hd-por-dentro', falas=[], alvo=(28, 28))
ini = 0.
for dur in (1.25, 2.75, 4, 4, 4, 2, 2, 2, 2, 1, 1, 2):
    v.plano(None, dur=dur, efeitos=[Efeito('filme_hd', inicio=ini, versao=VERSAO)]); ini += dur
if __name__ == '__main__': v.main()
