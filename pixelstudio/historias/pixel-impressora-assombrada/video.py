"""Pixel, «A impressora assombrada». python video.py planos | folha a b | quadro t | confere | final"""
import os,sys; AQUI=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQUI,os.path.dirname(os.path.dirname(AQUI))]      # a pasta da história e o estúdio
from estudio import *
import cartelas, rosto, ambientes, truques
from ambientes import noite,em_casa,GX,GZ,FLW,FLH
v=Video('pixel',nome='pixel-historia-v1')
E_=Efeito
def P(*a,**k): p=v.plano(*a,**k); p._ver=truques.VER; [setattr(q,'_ver',truques.VER) for q in p.quadros or []]; return p
def raio(*ts,base=.35,pico=2.4):
    """Relâmpago: quadros-chave de `sol` (as manchas de luz no chão); dois piscos."""
    L=[(0,base,'corta')]
    for t in ts: L+=[(t,pico,'corta'),(t+.09,base,'corta'),(t+.17,pico*.8,'corta'),(t+.26,pico*.45,'corta'),(t+.42,base,'corta')]
    return L
def ceu(*ts):
    L=[(0,0.,'corta')]
    for t in ts: L+=[(t,1.,'corta'),(t+.09,.0,'corta'),(t+.17,.8,'corta'),(t+.26,.4,'corta'),(t+.42,0.,'corta')]
    return E_('raio_ceu',v=L)
def central(**k): return {'sem_fone':dict(visivel=False),**k}
chuva=lambda f=.9:E_('chuva',forca=f,so_fora=True)
# 1. a impressora acorda: os olhos saem da fenda -----------------------------------------------------------------------
IMPC=dict(x=.60,y=1.10,z=[(0,3.72),(-.01,4.02)],hz=132)
P('escritorio',dur=1.8,camera=IMPC,estado=noite(relogio=dict(visivel=False),sai=[(0,.30),(.35,.36),(.42,.46),(.8,.50),(.9,.62),(1.25,.64),(1.35,.70)],folha_sai=dict(olhar=[(0,0.),(1.45,0.),(1.5,-1.,'corta')]),sol=raio(.55),imp_luz=dict(luz=1),fresta=dict(luz=1)),
  efeitos=[chuva(),ceu(.55)],textos=[Texto('17h40.|Escritório vazio.',90,46,'g',ini=.1,entra='letras')])
# 2. a porta abre: o zelador contra a luz do corredor
P('escritorio',falas=['pixel-f01'],antes=.65,folga=.15,camera=dict(giro=180,x=-.12,y=1.30,z=[(0,2.35),(-.01,2.05)],hz=150),estado=noite(porta=[(0,.30),(.4,.95,'sai')],piso=dict(porta=[(0,.30),(.4,.95,'sai')]),corredor_luz=dict(luz=[(0,0.),(.25,1.,'corta')]),sol=.5),
  atores=Ator('zelador',pos=[(.05,(-.38,-1.5)),(.95,(-.22,-.45))],visivel=[(0,False),(.2,True)],vista='frente',objeto='lanterna',acao=[(0,'andar_devagar'),(.95,'apontar')],de=None,para='frente',expressao='preocupado'),
  efeitos=[E_('luz_em',quem='zelador',de=(1,-.4),escuro=(.42,.36,.55),claro=(.95,.86,.78)),E_('contra',quem='zelador',cor='#F8CF72'),E_('ofusca',quem='zelador',v=[(0,0.),(.42,0.),(.5,.4),(.8,.45),(1.05,1.,'mola')])],legenda=dict(y=236))
# 3. rente ao chão: as folhas chegam ao sapato; a última é a dos olhos
def desliza(i,t,x0,z0,x1,z1,g=0): return {f'desl{i}':dict(y=.0 if i else .02,visivel=[(0,False),(max(t-.01,.001),True)] if t>0 else True,x=[(t,x0),(t+.36,x1,'sai')],z=[(t,z0),(t+.36,z1,'sai')],giro=[(t,180+g+80),(t+.36,180+g,'sai')])}
P('escritorio',dur=1.75,camera=dict(giro=180,x=.0,y=.40,z=[(0,2.62),(-.01,2.86)],hz=112),estado=noite(corredor_luz=dict(luz=1),porta=.95,piso=dict(porta=.95),luz=1.5,sol=.8,**desliza(1,0,1.0,2.1,.37,1.38,-25),**desliza(2,.25,-1.0,2.2,-.40,1.36,30),**desliza(3,.50,1.0,2.4,.47,1.90,18),**desliza(4,.75,-1.0,2.5,-.46,1.94,-15),**desliza(0,1.02,.15,3.0,.0,1.72,0)),
  atores=Ator('zelador',pos=(0,1.05),vista='frente',objeto='lanterna',acao='desviar_pes',y=[(0,0.),(1.45,0.),(1.58,.45,'sai'),(1.72,1.5,'entra')]),
  efeitos=[E_('luz_em',quem='zelador',de=(-1,-.3),escuro=(.55,.48,.66)),E_('contra',quem='zelador',cor='#F8CF72',forca=.6),E_('poeira',em=(0,.02,1.05),ini=1.5),E_('exclama',em=(90,70),ini=1.42)])
# 4. escondido atrás da mesa; depois por cima do ombro
P('escritorio',falas=['pixel-f02#1/2'],antes=.35,camera=dict(giro=180,x=[(0,.18),(-.01,-.02)],y=1.22,z=3.35,hz=150),estado=noite(esconderijo=dict(visivel=True),porta=.95,piso=dict(porta=.95),corredor_luz=dict(luz=1),luz=1.35,sol=.5),
  atores=Ator('zelador',pos=(-.05,1.36),acao='agachado_telefone',vista='frente',expressao='preocupado',y=[(0,-.50),(.35,-.02,'sai')],olhar=[(0,(0,0)),(.5,(1,0)),(1.0,(-1,0))]),efeitos=[E_('luz_em',quem='zelador',de=(1,.2),escuro=(.95,.84,.92),claro=(1.5,1.4,1.2),borda='#F0E6CE')],legenda=dict(y=228))
P('escritorio',falas=['pixel-f02#2/2'],folga=.15,camera=dict(x=[(0,-.55),(-.01,-.35)],y=1.12,z=1.15,giro=10,hz=140),estado=noite(sai=[(0,.3),(-.01,.95)],imp_luz=dict(luz=1),fresta=dict(luz=1),sol=.6,soltas=dict(visivel=True)),
  atores=Ator('zelador',pos=(-.62,2.95),acao='agachado_telefone',vista='3q_costas',espelho=True),efeitos=[chuva(),E_('luz_em',quem='zelador',de=(1,-.1),escuro=(.45,.40,.6),borda='#F6E7BE')],legenda=dict(y=228))
# 5. o olhar
P('escritorio',falas=['pixel-f03'],antes=.2,folga=.2,camera=dict(giro=-20,x=.4,z=2.4),estado=noite(relogio=dict(visivel=False),sol=.4),close=Close('zelador',vista=[(0,'frente')],expressao=[(0,'preocupado'),(1.3,'desconfiado')],olhar=[(0,(0,0)),(.5,(1,0)),(1.0,(2,0))],cabeca=[(0,(0,0)),(.6,(2,0)),(1.6,(3,1))]),
  efeitos=[E_('luz_em',quem='zelador',de=(1,.25),escuro=(.42,.36,.56),claro=(1.,.95,.86),borda='#FFF0C8',larg=2)],legenda=dict(y=204))
P('escritorio',dur=.92,camera=dict(x=[(0,.20),(-.01,.98)],y=1.02,z=4.45,hz=104,giro=[(0,10),(-.01,-9)]),estado=noite(sai=.72,imp_luz=dict(luz=1),fresta=dict(luz=1),folha_sai=dict(olhar=[(0,-1.),(-.01,1.)])),parado_ok=True)
# 6. a sala da Pixel
P('central',falas=['pixel-f04#1/2'],antes=.42,camera=dict(x=[(0,.80),(-.01,.50)],y=1.35,z=[(0,1.25),(-.01,1.35)],giro=-25,hz=136),estado=central(cadeira=dict(x=[(0,.30),(.3,0.,'sai')],giro=[(0,35),(.3,0.)])),
  atores=Ator('pixel',fone=True,pos=[(0,(.30,2.75)),(.35,(-.40,3.05)),(.42,(-.40,3.05)),(.43,(-.46,3.30))],acao=[(0,'andar'),(.42,'sentar'),(1.0,'digitar_sentado')],vista='3q_costas',espelho=[(0,False),(.35,True)],expressao='confiante'),legenda=dict(y=228))
P(quadros=[Plano('central',camera=dict(giro=180,x=-.45,y=1.25,z=[(0,5.35),(-.01,5.2)],f=320,hz=150),estado=central(placa=dict(visivel=False)),atores=Ator('pixel',fone=True,pos=(-.46,3.45),acao='digitar_sentado',vista='frente',expressao='confiante'),centro=150),
  Plano('escritorio',camera=dict(giro=180,x=-.02,y=1.22,z=3.35,hz=150),estado=noite(esconderijo=dict(visivel=True),porta=.95,piso=dict(porta=.95),corredor_luz=dict(luz=1),luz=1.35,sol=.5),atores=Ator('zelador',pos=(-.05,1.36),acao='agachado_telefone',vista='frente',expressao=[(0,'preocupado'),(1.,'neutro')],y=-.02),efeitos=[E_('luz_em',quem='zelador',de=(1,.2),escuro=(.95,.84,.92),claro=(1.5,1.4,1.2),borda='#F0E6CE')],centro=202)],divisao='h',falas=['pixel-f04#2/2'],folga=.2,legenda=dict(y=236))
# 7 e 8. a montagem, vista do alto
ordem=[(0,0),(2,3),(0,3),(2,0),(1,3),(0,2),(2,2),(1,0),(0,1),(2,1),(1,2),(1,1)]
tac=[-1,-1,-1,.22,.48,.72,.93,1.11,1.27,1.41,1.54,1.92]
def grade():
    e={}
    for (c,l),t in zip(ordem,tac):
        if t<0: e[f'g{c}{l}']=dict(visivel=True); continue
        s=1 if (c+l)%2 else -1; e[f'g{c}{l}']=dict(visivel=[(0,False),(max(t-.2,.001),True)],x=[(max(t-.2,.001),s*.75),(t,0.,'entra')],z=[(max(t-.2,.001),-.35),(t,0.,'entra')],y=[(max(t-.2,.001),.30),(t,0.,'entra')],giro=[(max(t-.2,.001),s*55),(t,0.,'entra')])
    return e
alto=[(0,1.95)]+[k for t,h in zip(tac[3:],np.linspace(2.02,2.72,9)) for k in ((t,h-.07,'linear'),(t+.10,h,'sai'))]+[(2.5,2.72),(-.01,2.95,'linear')]
P('escritorio',falas=['pixel-f05'],antes=2.4,folga=.35,camera=dict(x=GX,y=alto,z=[(0,1.75),(2.0,1.42)],incl=-64,hz=[(0,170),(2.0,186)]),estado=noite(teto=dict(visivel=False),teto_luz=dict(visivel=False),sol=1.2,luz=2.1,folha_sai=dict(visivel=False),**grade()),
  atores=Ator('zelador',pos=[(0,(-.72,3.6)),(1.5,(.75,4.02)),(1.95,(.15,4.02))],acao=[(0,'engatinhar'),(2.05,'agachado')],vista=[(0,'lado'),(2.05,'frente')],olhar=(0,2),expressao='surpreso'),
  efeitos=[E_('brilho',em=(GX,.02,GZ),ini=2.0)],legenda=dict(y=262))
# 9. Pixel de perto
P('central',falas=['pixel-f06'],folga=.12,estado=central(placa=dict(visivel=False)),legenda=dict(y=206),camera=dict(giro=180,x=.1,z=[(0,4.6),(-.01,4.2)]),close=Close('pixel',extras='fone',expressao=[(0,'neutro'),(.35,'confiante'),('pixel-f06.fim-.9','feliz')],olhar=[(0,(1,2)),(.3,(0,0))],cabeca=[(0,(0,3)),(.35,(0,0))]))
# 10. a casa: entra pela janela molhada
DZ=(-.12,3.48)
P('casa',falas=['pixel-f07#1/2'],antes=.35,camera=dict(x=[(0,-.05),(-.01,.0)],y=1.36,z=[(0,-1.15),(1.1,.75,'suave'),(-.01,1.0)],hz=[(0,150),(1.1,122)]),estado=em_casa(imp2=dict(x=lambda t:round(np.sin(t*21))*.012)),
  atores=Ator('dona_gato',pos=DZ,acao='digitar',expressao='preocupado',olhar=(0,1)),efeitos=[E_('chuva',forca=1.,fim=.62),chuva(.8),E_('vidro_molhado',v=[(0,1.),(.55,1.),(.85,0.)],fim=.85)],legenda=dict(y=236))
P('casa',falas=['pixel-f07#2/2'],folga=.15,camera=dict(x=[(0,.42),(-.01,.30)],y=1.30,z=1.35,giro=-3,hz=112),estado=em_casa(imp2=dict(tomba=lambda t:round(np.sin(t*19))*4.,x=lambda t:round(np.cos(t*19))*.02),caixa=dict(x=[(0,0),(1.05,0),(1.10,.014,'corta'),(1.18,-.014,'corta'),(1.27,.014,'corta'),(1.35,0,'corta')],tomba=[(1.05,0),(1.10,2.,'corta'),(1.18,-2.,'corta'),(1.35,0,'corta')])),
  atores=Ator('dona_gato',pos=(.02,3.42),acao='apoiar_mesa',expressao='preocupado',olhar=(0,1)),efeitos=[chuva(.8)],legenda=dict(y=236))
# 11 e 12. o telefonema, em tela dividida: ela com o dedo parado no ar
P('central',falas=['pixel-f08#1/2'],antes=.25,camera=dict(x=[(0,.10),(-.01,.32)],z=[(0,.8),(-.01,.95)],giro=[(0,2),(-.01,-6)],cx=84,hz=128),estado=central(),atores=Ator('pixel',pos=(.05,3.25),acao='telefone',vista='frente',expressao='feliz'),legenda=dict(y=236))
P(quadros=[Plano('central',camera=dict(x=.05,z=1.3,giro=0,hz=128),estado=central(placa=dict(visivel=False)),atores=Ator('pixel',pos=(.05,3.25),acao='telefone',vista='frente',expressao='feliz'),centro=50),
  Plano('casa',camera=dict(x=.1,y=1.35,z=1.5,hz=122),estado=em_casa(),atores=Ator('dona_gato',pos=(.10,3.42),acao='apontar',para='frente',expressao=[(0,'preocupado'),(.7,'surpreso')]),efeitos=[E_('exclama','dona_gato',ini=.7)],centro=88)],divisao='diag',falas=['pixel-f08#2/2'],folga=.1,legenda=dict(y=236))
# 13. o dedo: olha para ele, esconde a mão; o sim com a cabeça
P('casa',falas=['pixel-f09#0-.4'],antes=.3,camera=dict(x=-.15,y=1.35,z=[(0,1.75),(-.01,1.6)],hz=122),estado=em_casa(),atores=Ator('dona_gato',pos=(-.32,3.42),acao=[(0,'apontar'),(.75,'esconder_mao')],para='frente',expressao=[(0,'surpreso'),(.75,'preocupado')],olhar=[(0,(0,0)),(.35,(-1,2))]),legenda=dict(y=236))
P('casa',falas=['pixel-f09#.4-1'],folga=.5,camera=dict(x=.3,z=[(0,1.9),(-.01,1.5)],hz=135),estado=em_casa(),close=Close('dona_gato',expressao=[(0,'culpado')],olhar=[(0,(-1,2)),(.5,(0,0))],**rosto.gesto_close('acenar',ini=1.25)),legenda=dict(y=206))
# 14. a lista
P('casa',falas=['pixel-f10#0-.62'],camera=dict(x=-.6,y=1.02,z=3.60,giro=180,incl=-12,hz=[(0,172),(1.0,172),(1.25,146)]),estado=em_casa(notebook=dict(linha=[(0,0.),(1.0,0.),(1.18,1.,'forte')],certo=[(0,0.),(1.35,1.,'corta')])),legenda=dict(y=236))
P('casa',falas=['pixel-f10#.62-1'],folga=.3,camera=dict(giro=180,x=[(0,-.72),(-.01,-.60)],y=1.52,z=4.75,f=200,hz=132),estado=em_casa(notebook=dict(linha=1.,certo=1.)),
  atores=Ator('dona_gato',pos=(-.36,3.42),acao='digitar',vista='costas'),efeitos=[chuva(.8)],legenda=dict(y=236))
# 15. a impressora acorda, a caixa treme
trem=[(0,0.),(.7,0.)]+[(.75+i*.085,(.02,-.02)[i%2],'corta') for i in range(6)]+[(1.27,0.,'corta')]
P('casa',dur=1.75,camera=dict(x=[(0,.16),(-.01,.42)],y=.98,z=1.5,hz=138),estado=em_casa(led2=dict(luz=[(0,0.),(.25,1.,'corta'),(.33,0.,'corta'),(.42,1.,'corta')]),sai2=[(.6,0.),(-.01,.30)],caixa=dict(x=trem,tomba=[(q[0],q[1]*120,"corta") for q in trem]),abas=[(0,0.),(1.3,0.),(1.45,.25),(1.6,.12)]),
  atores=Ator('dona_gato',pos=(-.12,3.45),acao='parado',expressao='surpreso',olhar=[(0,(0,2)),(.8,(1,2))]),baloes=Balao('miau?',(.72,1.15,2.8),ini=1.25,tipo='fala'),efeitos=[chuva(.8)])
# 16. o salto
P('casa',falas=['pixel-f11'],antes=.9,folga=.3,camera=dict(x=[(0,.42),(.12,.42),(.95,-.20,'suave')],y=[(0,.98),(.5,1.40),(.95,1.32)],z=[(0,1.5),(.95,1.5),(1.2,1.5),(-.01,1.72,'suave')],hz=[(0,138),(.45,186),(.95,138)]),estado=em_casa(led2=dict(luz=1),sai2=[(0,.30),(1.3,1.)],abas=[(0,.1),(.12,1.,'sai')],caixa=dict(tomba=[(0,0.),(.1,6.),(.3,0.)])),
  atores=[Ator('dona_gato',pos=[(0,(-.12,3.45)),(.35,(-.46,3.42))],anda='parado',acao=[(0,'susto'),(.35,'bracos_alto'),(.86,'segurar')],objeto=[(0,None),(.90,'gato')],vista='frente',expressao=[(0,'surpreso'),(.92,'feliz')]),
          Ator('gato',pos=[(0,(.74,3.0)),(.12,(.70,3.0)),(.92,(-.40,3.2))],acao='pular',vista='lado',espelho=False,y=[(0,.75),(.12,.95),(.5,1.58,'sai'),(.92,1.12,'entra')],visivel=[(0,True),(.90,False)],sombra=False)],
  efeitos=[E_('linhas',ini=.1,fim=.8),E_('coracao','dona_gato',ini=1.0),chuva(.8)],legenda=dict(y=236))
# 17. pequenos detalhes
P('central',falas=['pixel-f12'],antes=.95,folga=.35,camera=dict(x=[(0,.30),(-.01,.42)],z=[(0,1.9),(-.01,1.75)],giro=-6,hz=162),estado=dict(sem_fone=dict(visivel=[(0,True),(.55,False)])),atores=Ator('pixel',pos=(.38,4.9),acao=[(0,'levantar_objeto'),(.95,'segurar')],vista=[(0,'3q_costas'),(.95,'frente')],objeto=[(0,'fone'),(.55,None),(.95,'prancheta')],expressao='feliz'),
  textos=[Texto('PIXEL',90,32,'g',ini=.08),Texto('Pequenos detalhes,|grandes soluções',90,60,'g',ini=.2)],legenda=dict(y=250))
# 18. de novo, não
P('escritorio',falas=['pixel-f13'],antes=.78,folga=.15,camera=dict(x=[(0,.58),(-.01,.46)],y=1.45,z=1.3,giro=3,hz=136),estado=noite(relogio=dict(visivel=False),luz=[(0,2.4,'corta'),(.32,1.,'corta')],teto_luz=dict(luz=[(0,1.,'corta'),(.32,0.,'corta')]),cartaz_parede=dict(visivel=True),fita=dict(visivel=True),folha_sai=dict(visivel=False),imp_luz=dict(luz=[(0,0.),(.52,1.,'corta')]),fresta=dict(luz=[(0,0.),(.52,1.,'corta')])),
  atores=Ator('zelador',pos=[(0,(.32,3.5)),(.3,(.27,3.15))],acao=[(0,'andar'),(.12,'pegar'),(.45,'parado'),(.6,'susto'),(1.6,'facepalm')],vista='frente',expressao='cansado'),efeitos=[chuva(),E_('luz_em',quem='zelador',de=(.7,-.3),escuro=(1.,.90,1.05),claro=(1.5,1.4,1.2),borda='#FFE9B0',ini=.52)],legenda=dict(y=236))
# 19. obrigada
P('escritorio',dur=1.9,camera=dict(IMPC),estado=noite(relogio=dict(visivel=False),sai=[(0,.30),(.35,.42),(.42,.58),(.8,.74),(.9,1.)],folha_sai=dict(arte='obrigada'),sol=raio(1.3),imp_luz=dict(luz=1),fresta=dict(luz=1)),efeitos=[chuva(),ceu(1.3),E_('coracao',em=(.60,1.0,5.2),ini=1.2)])
if __name__=='__main__': v.main()
