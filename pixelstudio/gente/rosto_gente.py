"""Quem é cada um nos closes: pele, cabelo, traços e roupa. Coordenadas da roupa: as do corpo inteiro (e2.py)."""
import numpy as np
from rosto_traco import hexs
from gente_cores import PELE,PANO,FIO_CLOSE as CABELO      # a mesma tabela do corpo

# c.sem: os braços que quem gesticula já desenhou (rosto_mao.py); c.mangas guarda a cor e o corte de cada um, que o braço erguido repete
def _braco_dir(c,cor,manga=None,pele=True):
    c.mangas['dir']=(cor,manga=='longa')
    if 'dir' in c.sem: return
    p=c.pano
    if manga=='longa': p([(53,43),(56,41.6),(60,42.6),(64,46.4),(65.4,51),(66.5,62),(66,80),(60,80),(59,62),(57,52)],cor,.34,[[(60,58),(63,57.4),(65.6,56)],[(60,62),(63,62),(66,61)],[(60.6,71),(63,70.6),(65.6,69)]]); return
    p([(59,54),(65,54),(66,64),(64.8,80),(60.2,80),(59.5,66)],c.S,.34)
    p([(53,43),(56,41.6),(60,42.6),(64,46.4),(65.6,51),(66,57.4),(62,58.2),(57.6,57.4)],cor,.34,[[(60,50.6),(63,50.2),(65.4,49)],[(59.6,54.6),(62,54.4),(64,53.4)]])
def _braco_esq(c,cor,manga=None):
    c.mangas['esq']=(cor,manga=='longa')
    if 'esq' in c.sem: return
    p=c.pano
    if manga=='longa': p([(31.4,42),(34,41.8),(37,44),(35,52),(32,62),(30,80),(23,80),(22.6,62),(23.8,52),(27,45)],cor,-.02,[[(24,56),(27,58),(30.6,59)],[(23.4,62),(27,63.4),(31,63)],[(24,71),(27,72),(30,71.6)]]); return
    p([(24.4,54),(31.4,55),(30.6,66),(29,80),(24.6,80),(23.4,66)],c.S,-.04)
    p([(31.4,42),(34,41.8),(37,44),(34.4,52),(32.4,58),(28,58.6),(23.2,57),(24,51),(27,45)],cor,-.02,[[(26,50.6),(29,52),(32.4,52.4)],[(24.6,54.6),(27.6,55.8),(30,55.8)]])
TRONCO=[(39,38.6),(49,38.6),(56,41),(60,47),(59.4,60),(58,76),(31.4,76),(30.8,60),(30,47),(34,41)]
DOBRAS=[[(35.6,57),(38.6,60),(42,61.6)],[(33.4,65),(37,68),(41,69.4)],[(52,55),(54.6,58),(57,60)],[(50,68),(53.6,67.6),(57,65.6)],[(37,48),(39,51),(42,52.6)]]
RED=PANO['red']

def _lado_corpo(*a,**k):
    def f(c):
        import rosto_lado as L; L.corpo(c,*a,**k)
    return f
def _x_polo(c):
    T=c.T; c.barra=RED
    if 'dir' not in c.sem: T.pinta(T.mask([(41.4,57),(48,58.6),(54.2,57.2),(54.1,58.3),(48,59.8),(41.6,58.2)]),RED[2])
    T.traco([(38.6,41.6),(40,44.8),(43.6,47),(49,44.2),(54.2,39.4)],RED[3],.42)
    T.traco([(41,44.6),(39,48),(37.8,51)],hexs('#B5923F')[0],.3); T.forma([(37.2,51),(38.4,51),(38.2,54),(37.4,54)],hexs('#B5923F')[0])
def _x_aberta(c): c.T.traco([(41.4,41),(38.8,46),(37.4,54),(37.4,62),(38.4,76)],PANO['white'][4],.4)
def _x_jaqueta(c): c.pano([(39.4,38),(41.4,36.8),(47,38.6),(52.6,34),(55,39.4),(49,45),(43,49),(39.6,49.6),(38.4,44)],'jacket',-.2); c.pano([(39.6,38.2),(41.2,37),(44,38.4),(42.4,42),(39.6,45),(38.6,41)],'navy',-.1)
def _x_moletom(c):
    T=c.T; c.pano([(38.6,41),(41,38.6),(46,41),(51,34),(55.6,37),(56,43),(49,47.4),(42,49),(38,46)],'black',-.16,[[(41,44),(45,45.4),(50,43)]]); T.traco([(38.8,47),(38,52),(38.2,58)],hexs('#C8BEA4')[0],.56)
def _x_lotus(c):
    T=c.T
    for p,n in (([(34.6,54),(35.6,51),(37.2,54.6),(36.4,57.4),(34.8,57)],3),([(37,54.6),(38.6,53.4),(38.4,56.4),(36.4,57.4)],2)): T.forma(p,RED[n])
def _x_colete(c): c.pano([(38.8,46),(42,43),(43.4,50),(42.6,60),(43.4,76),(38.4,76),(37.4,62),(37.4,54)],'grey',-.02); c.pano([(50,43),(53,41),(56,43.6),(58,52),(56.6,64),(55.6,76),(52,76),(53.4,60),(54.4,51),(53,45)],'grey',.2); c.T.traco([(38.8,46),(37.4,54),(37.4,62),(38.4,76)],PANO['grey'][4],.3)
LADO=dict(polo=_lado_corpo('black',gola='black',extra=_x_polo),camiseta=_lado_corpo('black',extra=_x_lotus),aberta=_lado_corpo('white',gola='white',dentro='black',extra=_x_aberta),
 colete=_lado_corpo('black',gola='black',extra=_x_colete),moletom=_lado_corpo('black','longa',cap=True,extra=_x_moletom),jaqueta=_lado_corpo('jacket','longa',dentro='navy',extra=_x_jaqueta))
def _perfil(nome):
    def f(s):
        import rosto_lado as L; getattr(L,nome)(s)
    return f

GENTE={}      # quem é cada um nos closes; cada arquivo de acervo/personagens põe os seus (gente_elenco.registra)
