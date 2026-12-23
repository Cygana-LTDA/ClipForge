"""{{nome}} ({{canal}}).
python video.py planos | quadros | folha | quadro 3.2 | previa | confere | final        (sem nada: folha; opções no README do pixelstudio)"""
import os,estudio_perto
from estudio import *
from voz import falas_atual
import ambientes                                               # registra os lugares desta história
PASTA=os.path.dirname(os.path.abspath(__file__))
# falas_atual: a versão mais nova das falas; depois de `voz.py medir` o vídeo já usa o tempo da voz.
# alvo=(35,50) faz `planos` e `confere` avisarem quando a duração sai do pedido.
v=Video('{{canal}}',nome='{{nome}}',falas=falas_atual(PASTA,'{{nome}}'),estilo={{estilo}},alvo=None)

# Exemplo de quatro planos, só para mostrar as chamadas: apague e escreva os do roteiro. `comandos/esqueleto.py` tira o rascunho das tabelas dele.
# Abertura, passagens (`entra=`; sem nada, corta seco) e final são os da história; o cartão é um final possível.
v.plano('{{nome}}_sala',falas=['{{nome}}-f01'],atores=Ator('zelador',pos=(-.35,3.3),acao='olhar_em_volta',expressao='preocupado'),
        camera=dict(z=[(0,0.),(-.01,.35)]),estado={'lampada':dict(luz=0)},efeitos=Efeito('escuro','zelador',r=80))
v.plano('{{nome}}_sala',falas=['{{nome}}-f02'],atores=[Ator('florista',pos=(.45,3.3),acao='apontar',expressao='confiante'),Ator('zelador',pos=(-.55,3.5),expressao='surpreso')],
        camera=dict(x=[(0,-.1),(-.01,.15)]))
v.plano('{{nome}}_sala',dur=1.4,close=Close('zelador',expressao=[(0,'surpreso'),(.5,'feliz')],cabeca=[(0,(0,0)),(.5,(0,2)),(.8,(0,0))]))
v.plano(cartao_final('{{canal}}',nome='{{titulo}}',dur=2.,linha='Feito à mão, em pixels',entra=('iris',.5)))
if __name__=='__main__': v.main()
