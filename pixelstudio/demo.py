"""Demonstração do estúdio: 14 s com quase tudo que ele faz. python demo.py folha | final | confere"""
from estudio import *
import exemplo_ambiente      # registra o lugar 'calcada'
v=Video('pixel',nome='demo',falas=[
    dict(id='d1',quem='pixel',texto='Achei o problema: era só um cabo solto.',dur_s=2.6),
    dict(id='d2',quem='atomx',texto='E eu já deixei a rede pronta.',dur_s=2.0)])
# 1. travelling: a câmera corre de lado junto com quem anda; no fim ele se vira e leva um susto
v.plano('pixel',dur=3.4,atores=Ator('pixel',pos=[(0,(-1.35,2.75)),(2.1,(.4,2.75))],acao=[(0,'parado'),(2.5,'susto')],expressao=[(0,'neutro'),(2.5,'surpreso')]),
        camera=dict(x=[(0,-1.0),(2.3,.25)],z=[(0,-.3),(2.3,.25)],giro=[(0,-8),(2.3,4)]),
        efeitos=Efeito('exclama','pixel',ini=2.55),estado={'notebook':dict(tela='erro')})
# 2. rosto grande falando
v.plano('pixel',falas=['d1'],close=Close('pixel',expressao=[(0,'surpreso'),(.7,'confiante')],cabeca=[(0,(0,2)),(.4,(0,0))]),
        camera=dict(z=[(0,1.2),(-.01,1.5)]),estado={'notebook':dict(tela='certo')})
# 3. giro na sala da AtomX, com a legenda mais baixa
v.plano('atomx',falas=['d2'],folga=.5,entra='chicote',atores=Ator('atomx',pos=(-.15,3.7),acao=[(0,'parado'),('d2.fim','cruzar_bracos')]),
        camera=dict(giro=[(0,-16),(-.01,12)],x=[(0,.5),(-.01,-.5)]),estado={'rack1':dict(cores={'led':[(0,'vermelho'),(1.2,'verde')]})},legenda=dict(y=276))
# 4. rua: a van passa na frente e revela a loja; a porta abre e ele sai com a caixa
v.plano('calcada',dur=3.6,entra='blocos',atores=Ator('pixel',pos=[(.7,(1.25,6.9)),(3.4,(-.1,2.9))],objeto='caixa'),
        camera=dict(z=[(0,-.6),(-.01,.5)],y=[(0,2.2),(-.01,1.5)],giro=[(0,10),(-.01,-3)]),
        estado={'porta':[(.3,0),(.9,1)],'van':dict(x=[(0,-1.),(1.1,-9.5,'entra')])},efeitos=Efeito('chuva',forca=.6))
# 5. fecho
v.plano(cartao_final('pixel',dur=2.2,linha='Assistência técnica',entra=('iris',.6)))
if __name__=='__main__': v.main()
