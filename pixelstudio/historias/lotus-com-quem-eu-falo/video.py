"""Lotus Squad, «Com quem eu falo?»: python video.py planos | folha | quadro 3.2 | previa | confere | final"""
import os,sys; AQUI=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQUI,os.path.dirname(os.path.dirname(AQUI))]      # a pasta da história e o estúdio
from estudio import *
import cartelas, ambientes, rosto
from figuras import *
v=Video('lotus',nome='lotus-historia-v1')
def forn(cor,nome,**k):
    """Fornecedor de camisa cinza (0), verde (1) ou bege (2). `cor` do Ator é tinta de luz; a da camisa vai no extra."""
    a=Ator('fornecedor',nome=nome,**k); a.extra['cor']=cor; return a
def orbita(c,r,a0,a1,fim='100%',ini=0.,n=14,curva=SUAVE['suave'],**k):
    """Câmera girando em volta de c=(x, z) à distância r, de a0 a a1 graus."""
    q=[(i/n,a0+(a1-a0)*curva(i/n)) for i in range(n+1)]; pc=lambda u:f'{u*100:.3f}%'; g=[(pc(u),np.radians(a)) for u,a in q]
    return dict(x=[(u,c[0]-r*np.sin(a),'linear') for u,a in g],z=[(u,c[1]-r*np.cos(a),'linear') for u,a in g],giro=[(u,np.degrees(a),'linear') for u,a in g],**k)
# O quadro do dedo: o mesmo enquadramento abre o vídeo, volta na dúvida do pão e fecha a história.
CENTRO=(0.,4.7); RAIO=4.55; A0,A1=-12,9
DEDO=dict(y=1.45,hz=190)
FIXA=orbita(CENTRO,RAIO,A0,A0,n=1,**DEDO)
PA,PB,PC,PD,PM=(-1.05,4.45),(1.02,4.40),(.45,5.0),(-.62,5.15),(-.10,4.5)      # esquerda, direita, fundo, fundo à esquerda, meio
AV=dict(roupa='avental',farinha=1.)
SEM=dict(visivel=False)

# 1. o rosto dela cercado de dedos: o mesmo close volta na dúvida do pão e no fim
def cerco(sala,quem,inis,farinha=False,close={},**k):
    return v.plano(sala,camera=dict(x=[(0,.20),('100%',.02)],z=[(0,.95),('100%',1.35)],y=1.6),close=Close('padeira',**{**dict(y=176),**close}),sobre=tres_dedos(quem,inis,farinha),**k)
VAIVEM=[(0,(-1,0)),(.40,(1,0)),(.78,(0,-1)),(1.15,(-1,0))]
cerco('padaria_vazia',('cinza','verde','bege'),(-9,.35,.72),falas=['lotus-f01#0-.45'],antes=.12,dur=1.33,legenda=dict(y=262),close=dict(expressao=[(0,'surpreso'),(.7,'preocupado')],olhar=VAIVEM,cabeca=[(0,(-3,0)),(.42,(3,0)),(.8,(0,-2))]))
v.plano('padaria_vazia',falas=['lotus-f01#.45-1'],antes=.0,folga=.12,camera=orbita(CENTRO,RAIO,A0,A1-6,**DEDO),legenda=dict(y=244),
  atores=[forn(0,'fornecedor',pos=PA,acao='apontar',t0=-9,espelho=True,olhar=(1,0)),
          forn(1,'verde',pos=PB,acao='apontar',t0=-9,objeto='prancheta',fala=False,olhar=(-1,0)),
          forn(2,'bege',pos=PC,acao='apontar',t0=-9,objeto='prancheta',fala=False,olhar=(-1,0)),
          Ator('padeira',pos=PM,expressao='preocupado',olhar=[(0,(1,0)),(.5,(-1,0)),(1.0,(1,0))],espelho=[(0,True),(.5,False),(1.,True)],acao=[(0,'em_pe'),(.5,'dar_de_ombros')])],
  baloes=[Balao('É COM ELE','fornecedor',ini=.0,dx=0,dy=-6,larg=60),Balao('É COM ELE','verde',ini=.22,dx=-2,dy=-6,larg=60),Balao('É COM ELE','bege',ini=.44,dy=-32,dx=-14,larg=60)])
# 2. a faixa cai atrás dela; os três vão embora
v.plano('padaria_vazia',falas=['lotus-f02'],antes=.12,folga=.12,camera=dict(x=.0,z=[(0,1.35),(-.01,2.1)],y=1.25,hz=200),legenda=dict(y=244),
  atores=[Ator('padeira',pos=(-.05,4.45),expressao=[(0,'preocupado'),(.7,'cansado')],acao=[(0,'em_pe'),(.6,'dar_de_ombros'),(1.9,'desanimar')],olhar=[(0,(0,0)),(.7,(0,-1))]),
          forn(1,'verde',pos=[(0,(1.0,5.0)),(1.6,(2.6,4.6))],objeto='prancheta',fala=False),forn(2,'bege',pos=[(0,(-.75,4.95)),(1.8,(-2.6,4.2))],objeto='prancheta',fala=False)],
  estado={'faixa':dict(tomba=[(0,0),(.45,0),(1.0,-62,'entra'),(1.25,-48,'sai'),(1.5,-57)]),'fita':dict(y=[(.4,0),(1.3,-1.9,'entra')])},
  efeitos=[Efeito('poeira',(-.9,1.3,5.5),ini=1.0)])
# 3. rua: ela anda depressa; a folha escapa, voa para a câmera e troca a cena
v.plano('rua_fria',dur=1.67,camera=dict(x=[(0,-3.0,'linear'),(1.67,-.2,'linear')],z=.25,y=1.05,hz=196),estado={'aviso':SEM},
  atores=[Ator('padeira',pos=[(0,(-3.35,3.45)),(1.67,(-.65,3.45))],objeto='pastas',expressao='bravo'),Ator('mae',pos=[(0,(2.0,4.05)),(1.67,(.25,4.05))])],
  sobre=[Sobre(folha_rua,(90,160),visivel=[(0,False),(.12,True)])])
# 4. três pastas batem na mesa
def cai(n,t): return dict(y=[(0,.9),(t-.17,.9),(t,0,'entra')],giro=[(t-.17,-14),(t,{'p_rede':-7,'p_caixa':6,'p_comp':-3}[n])],visivel=[(0,False),(t-.17,True)])
v.plano('lotus_mesa',falas=['lotus-f03#1/2'],antes=.05,dur=1.9,legenda=dict(y=230),camera=dict(x=1.05,y=[(0,2.5),(-.01,2.30)],z=3.12,incl=-62,cx=90,hz=162),
  estado={'pasta':SEM,'cadeira':SEM,'p_rede':cai('p_rede',.22),'p_caixa':cai('p_caixa',.70),'p_comp':cai('p_comp',1.18),'caneca':dict(x=-.3,y=[(0,0),(.22,.04),(.34,0),(.70,.04),(.82,0),(1.18,.05),(1.30,0)])},
  efeitos=[Efeito('tremor',ini=.22,fim=.42,px=3),Efeito('tremor',ini=.70,fim=.90,px=3),Efeito('tremor',ini=1.18,fim=1.42,px=4)])
# 5. o desabafo
v.plano('lotus_mesa',falas=['lotus-f03#2/2'],folga=.15,legenda=dict(y=230),camera=dict(x=[(0,1.35),(-.01,1.15)],z=1.2,giro=8),close=Close('padeira',expressao=[(0,'bravo'),(.7,'preocupado')],cabeca=[(0,(0,-3)),(.45,(0,3)),(1.4,(0,4))],y=[(0,174),(.45,182)]),estado={'pasta':SEM})
# 6. três pastas viram uma pilha
def junta(n,i): x,y,z=dict((a,b) for a,_,_,b in ambientes.PASTAS)[n]; return dict(x=[(.4,0),(1.0,1.06-x,'forte')],z=[(.4,0),(1.0,3.95-z,'forte')],y=[(1.2,0),(1.35,.10),(1.47,0,'entra')],giro=[(.4,(-7,6,-3)[i]),(1.0,(-2,2,0)[i]),(1.47,0)])
v.plano('lotus_mesa',falas=['lotus-f04'],antes=.02,folga=.02,legenda=dict(y=244),camera=dict(x=1.06,z=[(0,.55),(-.01,1.25)],y=[(0,1.75),(-.01,1.42)],incl=[(0,-2),(-.01,-6)],cx=90,hz=162),
  atores=[Ator('lotus',pos=(.24,4.0),vista='lado',espelho=True,acao='apoiar_mesa',expressao='confiante'),Ator('padeira',pos=(1.93,4.05),vista='lado',espelho=False,acao=[(0,'apoiar_mesa'),(1.55,'em_pe')],expressao=[(0,'preocupado'),(1.5,'surpreso')])],
  estado={'pasta':SEM,'cadeira':SEM,'cadeira2':SEM,'p_rede':junta('p_rede',0),'p_caixa':junta('p_caixa',1),'p_comp':junta('p_comp',2),'luz':[(0,.5),(1.42,.5),(1.52,1.)]},
  efeitos=[Efeito('brilho',(1.06,1.0,3.9),ini=1.47,raio=16),Efeito('tremor',ini=1.47,fim=1.6,px=1)])
# 7. a equipe sai da sombra
esc=lambda t0,t1:[(0,(.13,.13,.22)),(t0,(.13,.13,.22)),(t1,(1.,1.,1.))]
v.plano('lotus_mesa',falas=['lotus-f05'],antes=.02,folga=.02,legenda=dict(y=248),camera=dict(x=.86,z=[(0,.75),(-.01,-.35,'sai')],y=1.35,cx=90,hz=[(0,176),(-.01,182)]),
  atores=[Ator('lotus',pos=(.22,4.0),expressao='confiante',acao='em_pe'),Ator('padeira',pos=(.92,2.72),vista='costas',acao='sentado'),
          Ator('pixel',pos=[(0,(-1.3,4.8)),(.75,(-.48,4.6))],cor=esc(.25,.8),acao=[(0,'parado'),(.85,'mao_cintura')],expressao='confiante'),
          Ator('atomx',pos=[(.45,(3.1,4.5)),(1.25,(2.2,4.25))],cor=esc(.75,1.3),acao=[(0,'parado'),(1.35,'cruzar_bracos')],expressao='confiante'),
          Ator('shiva',pos=[(.9,(1.75,6.3)),(1.6,(1.62,5.6))],cor=esc(1.1,1.7),acao=[(0,'parado'),(1.7,'mao_queixo')],expressao='confiante')],
  estado={'pasta':SEM,'cadeira':dict(x=.42,z=-.92,giro=-66),'cadeira2':SEM,**{n:dict(x=1.06-b[0],z=3.95-b[2]) for n,_,_,b in ambientes.PASTAS},'luz':[(0,.4),(2.0,.8)],'luminaria':dict(luz=1.)})
# 8. passo de filme
an=lambda x,z:[(0,(x+2.1,z)),(1.92,(x,z))]
v.plano('rua_tarde',dur=1.75,camera=dict(x=[(0,-1.45,'linear'),(1.92,-3.55,'linear')],z=3.45,y=.5,giro=90,cx=90,hz=212),
  atores=[Ator('lotus',pos=an(.05,3.70),anda='andar_devagar',expressao='confiante'),Ator('pixel',pos=an(.2,2.80),anda='andar_devagar',expressao='confiante'),Ator('atomx',pos=an(.38,4.14),anda='andar_devagar',expressao='confiante'),Ator('shiva',pos=an(.42,3.26),anda='andar_devagar',expressao='confiante'),
          Ator('padeira',pos=[(0,(3.4,2.46)),(1.75,(-.10,2.46))],objeto='rolo_massa',expressao='feliz')],
  efeitos=[Efeito('particulas',n=22,cor='#F0B060',y0=60,y1=300)])
# 9. obra: a câmera corre, todo mundo trabalha, ela espia
v.plano('padaria_obra',falas=['lotus-f06'],antes=.72,folga=.08,legenda=dict(y=244),camera=dict(x=[(0,-1.25,'linear'),(-.01,1.0,'linear')],z=1.05,giro=[(0,-4),(-.01,9)],y=1.35,hz=182),
  atores=[Ator('shiva',pos=(-1.35,5.5),acao='digitar',altura=.9,expressao='confiante',lupa='baixa'),Ator('atomx',pos=(1.45,3.62),vista='costas',acao='na_escada',objeto='chave_fenda',alto=True),
          Ator('padeira',pos=[(0,(-.82,5.45)),(.35,(-.82,5.45)),(.85,(-.05,4.6)),(1.35,(.72,3.75))],expressao='preocupado',acao=[(0,'em_pe')],espelho=[(0,False),(.35,None),(1.35,True)],olhar=(1,0)),
          Ator('lotus',pos=[(.45,(.85,4.7)),(2.17,(-.95,4.6))],objeto='caixa')],
  textos=Texto('FALTAM 5 DIAS',90,46,'g',fundo='#111219',ini=0,entra='corta'),efeitos=[Efeito('faisca',(1.75,2.0,3.9),ini=.6,fim=1.6)])
# 10. um sabe do outro
v.plano('padaria_obra',falas=['lotus-f07'],antes=.02,folga=.1,legenda=dict(y=244),camera=dict(x=.42,z=[(0,1.35),(-.01,1.85)],y=1.35,hz=182),
  atores=[Ator('lotus',pos=(-.38,4.4),acao=[(0,'estender'),(1.0,'em_pe')],vista=[(0,'lado'),(1.05,'frente')],espelho=[(0,True),(1.05,False)],objeto=[(0,'caneta'),(.55,None)],expressao='confiante'),Ator('atomx',pos=(.34,4.4),vista='lado',espelho=False,acao=[(0,'em_pe'),(.25,'estender'),(1.1,'segurar')],objeto=[(0,None),(.55,'caneta')],expressao=[(0,'neutro'),(1.,'feliz')]),
          Ator('pixel',pos=(1.42,5.95),acao=[(0,'digitar'),(1.55,'vibrar')],altura=1.0,expressao=[(0,'neutro'),(1.5,'feliz')])],
  estado={'escada':SEM,'caixa':dict(tela=[(0,'off'),(1.4,'certo')])},efeitos=[Efeito('brilho',(1.02,1.45,5.2),ini=1.4,raio=16),Efeito('onda',(1.02,1.6,5.2),ini=1.4,fim=2.1)])
# 11. as luzes acendem
v.plano('padaria_pronta',falas=['lotus-f08'],antes=.02,folga=.08,legenda=dict(y=250),camera=dict(x=0,z=-.35,y=[(0,1.05),(-.01,1.95)],incl=[(0,3),(-.01,-3)],hz=182),
  atores=[Ator('pixel',pos=(-1.12,4.15),acao=[(0,'em_pe'),(.5,'cruzar_bracos')],expressao='feliz'),Ator('lotus',pos=(-.52,3.85),acao=[(0,'em_pe'),(2.2,'cruzar_bracos')],expressao='feliz'),Ator('atomx',pos=(.62,3.85),acao=[(0,'em_pe'),(.9,'cruzar_bracos')],expressao='feliz'),Ator('shiva',pos=(1.17,4.15),acao=[(0,'em_pe'),(1.3,'cruzar_bracos')],expressao='feliz'),
          Ator('padeira',pos=(.05,4.25),acao=[(0,'em_pe'),(1.1,'palmas')],expressao=[(0,'surpreso'),(1.1,'feliz')],olhar=(0,-1))],
  estado={'fila':[(0,0),(.25,1,'corta'),(.62,2,'corta'),(1.,3,'corta'),(1.4,4,'corta')],'luz':[(0,.3),(.25,.5,'corta'),(.62,.68,'corta'),(1.,.84,'corta'),(1.4,1.,'corta')],'caixa':dict(tela='certo')},textos=Texto('FALTAM 10|MINUTOS',90,46,'g',fundo='#111219',ini=0,entra='corta'))
# 12. a fila na madrugada
v.plano('rua_alva',dur=1.42,camera=dict(x=[(0,3.2),(-.01,2.95)],z=[(0,-.25),(-.01,-.05)],giro=-20,y=1.5,hz=186),estado={'poste':SEM},
  atores=[Ator('crianca',pos=(1.42,4.05),vista='costas',acao=[(0,'em_pe'),(.35,'comemorar')]),Ator('mae',pos=(1.86,3.95),vista='lado',acao='em_pe'),Ator('zelador',pos=(2.36,3.85),vista='lado',acao=[(0,'em_pe'),(.5,'olhar_em_volta')]),forn(0,'fornecedor',pos=(2.84,3.7),vista='lado',acao='mao_cintura')])
# 13. e o pão?
v.plano('padaria_pronta',falas=['lotus-f09#0-.4'],antes=.2,dur=1.5,legenda=dict(y=244),camera=dict(x=[(0,.30),(.4,.30),(-.01,1.2)],z=[(0,2.6),(.4,2.6),(-.01,3.6)],y=[(0,1.45),(-.01,1.95)],hz=[(0,176),(-.01,168)]),
  atores=[Ator('padeira',pos=(.10,5.55),acao='apontar',espelho=True,expressao='feliz',olhar=(1,0))],estado={'caixa':dict(tela='certo')})
cerco('padaria_pronta',('pixel','atomx','shiva'),(.95,1.25,1.55),falas=['lotus-f09#.4-1'],folga=.2,dur=2.2,legenda=dict(y=262),close=dict(expressao=[(0,'feliz'),(.25,'surpreso'),(1.3,'preocupado')],cabeca=[(0,(3,0)),(.3,(0,-1)),(1.0,(-3,0)),(1.3,(3,0)),(1.65,(0,-2))],olhar=[(0,(1,0)),(.45,(0,0)),(1.0,(-1,0)),(1.3,(1,0)),(1.6,(0,-1)),(1.95,(-1,0))]))
# 14. o dedo volta, agora na equipe
v.plano('padaria_pronta',dur=1.0,camera=FIXA,estado={'caixa':dict(tela='certo')},
  atores=[Ator('pixel',pos=PA,espelho=True,acao='apontar',t0=-9,olhar=(1,0),expressao='desconfiado'),Ator('atomx',pos=PB,acao='apontar',t0=-9,olhar=(-1,0),expressao='desconfiado'),Ator('shiva',pos=PC,acao='apontar',t0=-9,olhar=[(0,(-1,0)),(.5,(1,0))],expressao='desconfiado'),
          Ator('padeira',pos=PM,acao='dar_de_ombros',expressao='preocupado',olhar=[(0,(-1,0)),(.5,(1,0))],espelho=[(0,False),(.5,True)])])
# 15. aí é com todo mundo
v.plano('padaria_pronta',falas=['lotus-f10'],antes=.40,folga=.02,legenda=dict(y=250),camera=dict(x=-.42,z=[(0,1.6),(-.01,2.0)],y=1.35,hz=180),
  atores=[Ator('pixel',pos=(-.98,4.5),espelho=True,acao=[(0,'apontar'),(.62,'em_pe')],t0=-9,expressao=[(0,'desconfiado'),(.6,'surpreso'),(1.5,'feliz')],olhar=(1,0)),Ator('lotus',pos=[(0,(.75,4.4)),(.36,(.14,4.4))],acao=[(0,'parado'),(.2,'estender'),(.85,'em_pe'),(1.75,'mao_cintura')],vista=[(0,'lado'),(.9,'frente')],espelho=False,roupa=[(0,None),(1.4,'avental')],expressao='confiante'),
          Ator('shiva',pos=(-.40,5.75),acao=[(0,'em_pe'),(1.6,'sim')],expressao=[(0,'desconfiado'),(1.2,'feliz')])],efeitos=[Efeito('fumaca',(.14,1.25,4.2),ini=1.32,fim=1.7)])
# 16. todo mundo na massa
PO=('#CDB797','#F5EACC','#FFFAE8')
v.plano('padaria_massa',dur=2.17,camera=dict(x=[(0,-1.35),(-.01,-.40)],z=[(0,1.8),(-.01,1.3)],y=1.6,incl=-4,hz=176,giro=[(0,4),(-.01,-3)]),
  atores=[Ator('lotus',pos=(-1.72,5.42),acao='sovar',expressao='confiante',altura=.86,**AV),Ator('padeira',pos=(-1.20,5.46),acao='sovar',t0=.4,altura=.86,expressao='feliz'),Ator('atomx',pos=(-.70,5.42),acao='digitar',objeto='trena',expressao='neutro',altura=.95,**AV),
          Ator('shiva',pos=(-.06,4.95),vista='lado',acao='encostar_ouvido',objeto='pinca',expressao='confiante',lupa='baixa',**AV),Ator('pixel',pos=[(0,(1.35,4.5)),(1.2,(.27,4.5))],objeto='assadeira',expressao='feliz',**AV)],
  efeitos=[Efeito('poeira',(-1.75,1.0,4.6),ini=.45,forca=.7,cores=PO),Efeito('poeira',(-1.2,1.0,4.6),ini=1.1,forca=.8,cores=PO),Efeito('poeira',(-1.75,1.0,4.6),ini=1.6,forca=.7,cores=PO),Efeito('particulas',n=40,cor='#FFFAE8',y0=60,y1=230)])
# 17. um grão
v.plano('padaria_massa',dur=1.42,camera=dict(x=[(0,-.75),(-.01,-.5)],z=2.6),close=Close('shiva',expressao=[(0,'neutro'),(.95,'confiante')],y=150,olhar=(0,1),cabeca=[(0,(0,1)),(.6,(0,4)),(1.1,(0,2))],extras={'lupa':'baixa'}),sobre=[Sobre(gergelim,(90,206))])
# 18. grade perfeita
v.plano('padaria_massa',dur=1.33,camera=dict(x=-1.0,y=[(0,2.02),(-.01,1.90)],z=4.24,incl=-62,cx=90,hz=150),estado={'trena':dict(x=[(0,1.2),(.75,1.2),(1.0,0,'sai')]),**{f'pz{i}':dict(visivel=[(0,False),(.05+(i-5)*.12,True)] if i>=5 else True,y=[(.05+(i-5)*.12,.14),(.12+(i-5)*.12,0,'entra')] if i>=5 else 0) for i in range(12)}},sobre=[Sobre(mao_aponta('atomx',True,True),[(.62,(250,222)),(.92,(146,222),'sai'),(1.33,(116,222))])])
# 18b. de dentro do forno
v.plano('padaria_massa',dur=1.25,camera=dict(x=-1.0,z=5.4,giro=180,y=1.2,hz=165),atores=[Ator('padeira',pos=[(0,(-1.25,3.3)),(.5,(-1.2,3.75))],vista='frente',expressao='feliz',objeto='assadeira',acao='segurar'),Ator('pixel',pos=(-.62,2.7),expressao='feliz',acao='vibrar',**AV),Ator('shiva',pos=(-1.78,2.2),expressao='feliz',acao='palmas',**AV)],sobre=[Sobre(boca_forno,(90,160))])
# 19. a porta abre
v.plano('padaria_pao',dur=1.92,camera=dict(x=[(0,.35),(-.01,.42)],z=[(0,3.3),(-.01,2.5)],giro=180,y=1.35,hz=182),
  atores=[Ator('padeira',pos=(-.02,.35),vista='costas',acao=[(0,'em_pe'),(.5,'acenar')]),Ator('crianca',pos=[(.4,(.9,-2.7)),(1.5,(1.35,-.4))],expressao='feliz'),Ator('mae',pos=[(.7,(.9,-3.0)),(2.1,(.72,-.9))],expressao='feliz'),Ator('zelador',pos=[(1.1,(.9,-3.2)),(2.25,(1.0,-1.7))],expressao='feliz'),forn(0,'fornecedor',pos=[(1.5,(.9,-3.4)),(2.25,(.9,-2.5))]),
          ],
  estado={'porta':[(.25,0),(.6,1.,'sai')],'aviso':dict(oito=1),'sino':dict(tomba=[(.3,0),(.45,25),(.6,-25),(.75,18),(.9,-10),(1.05,0)])},efeitos=[Efeito('clarao',ini=.3,fim=.65,forca=.35),Efeito('nota',(.9,2.2,-2.2),ini=.35)])
# 20. a placa da casa
v.plano('padaria_pao',dur=1.92,parado_ok=True,camera=dict(x=.05,z=2.95,y=2.05,hz=185),estado={'ver_placa':1,'placa':dict(tomba=[(0,-7),(.1,-7),(.6,0,'mola')]),'marca_mao':dict(visivel=[(0,False),(.72,True)])},
  atores=[Ator('lotus',pos=(.30,5.25),y=.18,vista=[(0,'costas'),(.78,'frente')],acao=[(0,'bracos_alto'),(.78,'mao_cintura')],expressao='feliz',**AV)])
# 21. quem fez esse pão?
v.plano('padaria_pao',falas=['lotus-f11'],antes=.55,folga=.02,legenda=dict(y=244),camera=dict(x=[(0,.75),(-.01,1.0)],z=[(0,1.4),(-.01,1.8)],giro=10),estado={'placa':SEM,'marca_mao':SEM},close=Close('fornecedor',y=176,expressao=[(0,'feliz'),(.5,'surpreso')],olhar=[(0,(0,1)),(.6,(0,0))],cabeca=[(0,(0,2)),(.25,(0,4)),(.6,(0,-1))]),sobre=[Sobre(mao_pao,[(0,(112,322)),(.22,(100,266)),(.45,(100,266)),(.75,(134,306))])])
# 22. foi ele!
cerco('padaria_pao',('lotus','atomx','shiva'),(-9,.25,.5),True,falas=['lotus-f12'],antes=.02,dur=1.17,estado={'placa':SEM,'marca_mao':SEM},legenda=dict(y=262),close=dict(expressao='feliz',olhar=[(0,(-1,0)),(.3,(1,0)),(.6,(0,-1)),(.9,(0,0))],cabeca=[(0,(-3,0)),(.3,(3,0)),(.6,(0,-2))]))
v.plano('padaria_pao',dur=2.0,camera=orbita(CENTRO,RAIO,A1-4,A0,**DEDO),estado={'ver_placa':2,'marca_mao':SEM},
  atores=[Ator('lotus',pos=PA,espelho=True,acao='apontar',t0=-9,olhar=(1,0),expressao='feliz',**AV),Ator('atomx',pos=PB,acao='apontar',t0=-9,olhar=(-1,0),expressao='feliz',**AV),Ator('shiva',pos=PC,acao='apontar',t0=-9,olhar=(-1,0),expressao='feliz',**AV),Ator('pixel',pos=PD,acao=[(0,'morder'),(1.2,'dar_de_ombros')],objeto=[(0,'pao'),(1.2,None)],expressao=[(0,'feliz'),(1.1,'surpreso')],**AV),
          Ator('padeira',pos=PM,acao=[(0,'em_pe'),(.5,'palmas')],expressao='feliz')],
  baloes=[Balao('FOI ELE','lotus',ini=.0,fim=.85,dx=-3,dy=-4,larg=60),Balao('FOI ELE','atomx',ini=.15,fim=.95,dx=3,dy=-4,larg=60)])
if __name__=='__main__': v.main()
