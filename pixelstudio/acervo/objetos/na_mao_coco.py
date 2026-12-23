"""Na mão: o coco verde fechado, com canudo ou cortado; no corpo inteiro e no close. Importar já registra: from acervo.objetos import na_mao_coco;
Ator('padeira', acao='segurar', objeto='coco_canudo'); Close('padeira', mao=dict(pose='segura', objeto='coco'))."""
import numpy as np
import rosto_mao
from gente_objetos import MAO
from gente_poses import SEGURA,um
from gente_veste import cola
from acervo.objetos.vestir import na_mao_close
from acervo.objetos.volume import peca
FICHAS=[
 {'id':'mao_coco','nome':'coco na mão','resumo':'coco verde fechado, na mão de um personagem','canal':'livre','codigo':'coco'},
 {'id':'mao_coco_canudo','nome':'coco com canudo na mão','resumo':'coco com canudo, na mão de um personagem','canal':'livre','codigo':'coco_canudo'},
 {'id':'mao_coco_aberto','nome':'coco aberto na mão','resumo':'coco cortado, com a polpa à vista, na mão de um personagem','canal':'livre','codigo':'coco_aberto'},
]
EXEMPLOS={}
def _coco_mao(T,E,nome,H,s,ex,f,lado,t,P):
    """O coco na mão: a mão fecha por cima dele, do lado de cá."""
    i,m,a,_=peca('coco',T.E,giro=20. if ex>0 else -200.,incl=14,canudo=nome=='coco_canudo',cortado=nome=='coco_aberto'); p=f(1.2,-5.4,3.5) if lado else f(0,0)+np.array([-ex*s*3.6,2.2]); cola(T,i,m,a,p)
for n in ('coco','coco_canudo','coco_aberto'): MAO[n]=_coco_mao; SEGURA[n]=(lambda:um('d',10.5,-17.5,16),'e')
@rosto_mao.objeto('coco')
def _cc(M): na_mao_close(M,'coco',3.5,(-7,-9),giro=20,incl=14)
@rosto_mao.objeto('coco_canudo')
def _cd(M): na_mao_close(M,'coco',3.5,(-7,-9),giro=20,incl=14,canudo=True)
