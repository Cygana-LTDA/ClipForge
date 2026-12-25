"""AtomX, «Duelo no galpão». python video.py planos | folha | quadro 3.2 | previa | confere | final"""
import os,sys; AQUI=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQUI,os.path.dirname(os.path.dirname(AQUI))]      # a pasta da história e o estúdio
from estudio import *
import ambientes, desenhos as D
from ambientes import ROTA,APS,XIS
COD=D.COD; A_,B_,X_='estoquista_a','estoquista_b','atomx'
v=Video('atomx',nome='atomx-historia-v1')
def gal(**k):
    """Estado do galpão antes da obra: sem plataforma, sem cabo e sem pontos de Wi-Fi."""
    e=dict(plataforma=dict(visivel=False),cabo=dict(visivel=False),pilar=dict(visivel=False),escadinha=dict(visivel=False),**{f'ap{i}':dict(visivel=False,luz=0) for i in range(4)}); e.update(k); return e
def feito(**k):
    """Depois da obra: cabo na calha e os quatro pontos acesos."""
    return gal(**{**dict(cabo=dict(v=1.),**{f'ap{i}':dict(luz=1) for i in range(4)}),**k})
LUZ=Efeito('claraboia',cod=COD); LUZC=Efeito('claraboia',teto=4.4,meia=(1.25,1.0),cod=COD)
def P(*a,**k): k.setdefault('nome',COD); return v.plano(*a,**k)
FORAS=(.17,.14,.20)      # silhueta contra o sol
OLHO_A=dict(expressao='faroeste',olhar=(.6,0),perto=2.3); OLHO_B=dict(expressao='faroeste',olhar=(-.6,0),perto=2.3)
SEM=dict(visivel=False)

# 1. o X, as botas, a bola de plástico-bolha
P('galpao',dur=1.6,camera=dict(x=0,y=.72,z=[(0,2.95),(-.01,3.3)],hz=78),estado=gal(),efeitos=[LUZ,Efeito('bolha',x=(1.0,-1.6),z=(5.75,5.75),r=.19,ini=.45,fim=1.9,cod=COD)],
  atores=[Ator(A_,pos=[(0,(-.76,5.02)),(.42,(-.50,5.02))],vista='lado',espelho=True,acao=[(0,'andar_devagar'),(.45,'duelo')]),Ator(B_,pos=[(0,(.90,5.0)),(.70,(.53,5.0))],vista='lado',espelho=False,acao=[(0,'andar_devagar'),(.75,'duelo')])])
# 2 e 3. os olhos
P('galpao',falas=['atomx-f01#1/2'],antes=.12,camera=dict(x=.4,z=1.),estado=gal(),moldura='faixa_fecha',legenda=dict(y=206),close=Close(A_,x=[(0,96),(-.01,90)],y=[(0,229),(-.01,224)],fundo=1,**OLHO_A))
P('galpao',falas=['atomx-f01#2/2'],folga=.15,camera=dict(x=-.6,z=1.),estado=gal(),moldura='faixa',legenda=dict(y=206),close=Close(B_,x=[(0,86),(-.01,92)],y=[(0,229),(-.01,224)],fundo=1,extras={'suor':[(0,0.),(-.1,1.)]},**OLHO_B))
# 4. por entre as pernas dela, rente ao chão; depois ele, de perto, sem pose
P('galpao',falas=['atomx-f02#0-.4'],antes=.12,camera=dict(x=[(0,-2.62),(-.01,-2.48)],y=.24,z=5.05,giro=90,hz=212),estado=gal(),efeitos=[LUZ],legenda=dict(y=240),
  atores=[Ator(A_,pos=(-1.75,5.05),vista='costas',acao='duelo'),Ator(B_,pos=(1.75,5.05),vista='frente',acao='duelo',expressao='bravo')])
P('galpao',falas=['atomx-f02#.4-1'],folga=.12,camera=dict(x=[(0,-.05),(-.01,.25)],y=1.45,z=5.0,giro=90,hz=128),estado=gal(setor=SEM),efeitos=[LUZ],legenda=dict(y=226),
  atores=[Ator(B_,pos=(1.75,5.),vista='frente',objeto='tablet',acao=[(0,'segurar'),('atomx-f02.fim-.95','desanimar')],expressao=[(0,'bravo'),('atomx-f02.fim-.95','cansado')],olhar=(-.2,1))])
# 5. montagem: mãos e olhos, cada vez mais rápido
def maos(q,esp,x0,dur,y=.74,**k): P('galpao',dur=dur,camera=dict(x=x0,y=y,z=4.18,hz=150),estado=gal(),atores=[Ator(q,pos=(0,5.),vista='lado',espelho=esp,acao='duelo',t0=-.9)],**k)
def olhos(q,dur,y=224,**k): a=q==A_; P('galpao',dur=dur,camera=dict(x=.4 if a else -.6,z=1.),estado=gal(),moldura='faixa',close=Close(q,x=90 if a else 92,y=y,**(OLHO_A if a else OLHO_B),**k))
maos(A_,True,.08,.5); olhos(B_,.42,extras={'suor':.6}); maos(B_,False,-.08,.34,.84); olhos(A_,.33); olhos(B_,.17,218); olhos(A_,.17,218)
# 6. saque e corrida
P('galpao',dur=1.5,camera=dict(z=[(0,.5),(.45,.5),(1.3,1.5)],y=.7,hz=196,treme=[(0,0),(1.25,0),(1.3,2.)]),estado=gal(),efeitos=[LUZ,Efeito('linhas',lado=True,ini=.5,fim=1.15,n=9,cor='#C4A64C'),Efeito('poeira',(0,.02,4.8),ini=1.22,forca=1.6)],
  atores=[Ator(A_,pos=[(0,(-1.32,5.)),(.5,(-1.32,5.)),(1.25,(-.24,5.0))],vista='lado',espelho=True,objeto=[(0,'nenhum'),(.08,'leitor')],acao=[(0,'duelo'),(.08,'sacar'),(.5,'correr')],expressao='bravo'),
          Ator(B_,pos=[(0,(1.32,5.05)),(.5,(1.32,5.05)),(1.25,(.24,5.05))],vista='lado',espelho=False,objeto=[(0,'nenhum'),(.08,'tablet')],acao=[(0,'duelo'),(.08,'sacar'),(.5,'correr')],expressao='bravo')])
# 7. espremidos no X; atrás deles o portão abre
P('galpao',falas=['atomx-f03'],antes=.62,folga=.33,camera=dict(z=[(0,1.95),(-.72,1.95),(-.01,2.3)],x=0,y=1.42,hz=158,treme=[(0,1.5),(.3,0)]),estado=gal(portao=[(0,0.),('atomx-f03.fim+.05',0.),(-.01,.55)]),efeitos=[LUZ,Efeito('sinal',(-.22,2.25,5.),v=[(0,0),(.25,1),(.4,2),(.55,1),(.65,0)]),Efeito('sinal',(.42,2.42,5.),ini=0.,v=[(0,0),(.3,1),(.55,0)])],legenda=dict(y=236),
  atores=[Ator(A_,pos=(-.21,4.95),vista=[(0,'frente'),(-.45,'3q_costas')],espelho=[(0,False),(-.45,True)],acao=[(0,'bracos_alto')],objeto='leitor',expressao=[(0,'preocupado'),(.95,'cansado')],olhar=[(0,(0,-1)),(1.0,(.8,0))]),
          Ator(B_,pos=(.24,5.08),vista=[(0,'frente'),(-.55,'3q_costas')],espelho=False,acao=[(0,'bracos_alto')],objeto='tablet',expressao=[(0,'bravo'),(.8,'cansado')],olhar=[(0,(0,-1)),(1.7,(-.6,0))])])
# 8. o forasteiro: entra de perfil contra o sol e vira
P('galpao',dur=1.75,camera=dict(z=[(0,12.0),(-.01,12.5)],y=.38,x=0,hz=222),estado=gal(portao=[(0,.55),(.6,1.)],placa_x=SEM,luz=.7),efeitos=[Efeito('poeira_luz',z=(13.5,18),cod=COD)],
  atores=[Ator(X_,pos=[(0,(1.45,19.1)),(1.1,(.12,19.1))],vista=[(0,'lado'),(1.2,'frente')],espelho=False,anda='andar',acao=[(0,'parado'),(1.2,'segurar')],objeto='escada',objeto2='maleta',cor=FORAS)])
# 9. das botas ao rosto
P('galpao',falas=['atomx-f04'],antes=.25,folga=.12,camera=dict(x=[(0,.0),(1.2,.10)],z=[(0,8.6),(1.3,7.72,'linear')],y=[(0,.30),(.2,.30),(1.3,1.52)],hz=[(0,225),(.2,225),(1.3,122)]),estado=gal(portao=1.,placa_x=SEM),efeitos=[Efeito('poeira_luz',z=(9.7,17),cod=COD)],legenda=dict(y=232),
  atores=[Ator(X_,pos=[(0,(0,10.25)),(1.25,(0,9.4))],vista='frente',anda='andar_devagar',objeto='escada',objeto2='maleta',cor=[(0,(.30,.26,.32)),(1.2,(.94,.88,.84))])])
# 10. por cima do ombro: mãos ao alto
P('galpao',falas=['atomx-f05'],antes=.12,folga=.42,camera=dict(x=[(0,.62),(-.01,.50)],z=9.15,y=1.72,giro=180,hz=150),estado=gal(portao=1.,placa_x=SEM),legenda=dict(y=238),
  atores=[Ator(X_,pos=(.98,7.75),vista='costas',objeto='escada',objeto2='maleta',acao='segurar'),Ator(A_,pos=(.0,5.0),vista='frente',objeto='leitor',acao=[(0,'bracos_alto'),('atomx-f05.fim-.1','segurar')],expressao=[(0,'surpreso'),('atomx-f05.fim','preocupado')],olhar=[(0,(0,0)),('atomx-f05.fim+.25',(-.9,.4))]),
          Ator(B_,pos=(-.52,5.1),vista='frente',objeto='tablet',acao=[(0,'bracos_alto'),('atomx-f05.fim+.12','segurar')],expressao=[(0,'surpreso'),('atomx-f05.fim','cansado')],olhar=[(0,(0,0)),('atomx-f05.fim+.25',(.9,.4))])])
# 11. a medição, em fila
def fila(z0,ini=0.,vel=.92): return lambda t:(1.02,z0-vel*max(0,t-ini))
P('galpao',falas=['atomx-f06'],antes=.1,folga=.12,camera=dict(x=-2.05,y=1.32,giro=90,hz=172,z=lambda t:4.13-.92*max(0,t-.08)),estado=gal(pilar=dict()),legenda=dict(y=234),
  efeitos=[Efeito('sinal',X_,v=[(0,3),(.9,2),(1.8,1),(2.6,0)],dy=-8)],
  atores=[Ator(X_,pos=fila(3.55),vista='lado',espelho=True,anda='andar',objeto='medidor',expressao='confiante'),Ator(A_,pos=fila(4.20,.08),vista='lado',espelho=True,anda='andar',objeto='leitor',expressao='desconfiado'),Ator(B_,pos=fila(4.84,.16),vista='lado',espelho=True,anda='andar',objeto='tablet',expressao='desconfiado')])
# 12. a planta na sala da AtomX
P('atomx',dur=.75,camera=dict(x=[(0,-.45),(-.01,-.5)],y=1.75,z=[(0,2.5),(-.01,3.6)],hz=160),estado=dict(escada=SEM,carretel=SEM),atores=[Ator(X_,pos=(.12,5.7),vista='costas',acao='apontar',para='cima',objeto='caneta',espelho=False,t0=-.6)])
P(None,dur=1.6,parado_ok=True,legenda=False,sobre=[Sobre(lambda t:D.planta(t+.12,1.62,ROTA,APS,.10,.93),(90,160))])
# 13. o cabo cresce pela calha
CABO=[(-1.5,18.3)]+ROTA; _L=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(np.array(CABO),axis=0).T))])
def ponta(u): d=u*_L[-1]; i=min(int(np.searchsorted(_L,d,'right'))-1,len(CABO)-2); k=(d-_L[i])/(_L[i+1]-_L[i]); return tuple(np.array(CABO[i])+(np.array(CABO[i+1])-CABO[i])*k)
def cresce(t): return .16+.52*(min(t,2.05)/2.05)
def segue(t):
    q=[ponta(min(1,cresce(max(0,t+d)))) for d in (-.45,-.3,-.15,0,.15,.3,.45)]; return np.mean([p[0] for p in q]),np.mean([p[1] for p in q])
sobe=lambda t:min(1,t/2.0)**1.2
ALTO=dict(teto=SEM,lums=SEM,placa_x=SEM)
P('galpao',dur=2.1,camera=dict(x=lambda t:segue(t)[0]*.75,z=lambda t:segue(t)[1]-.4-2.6*sobe(t),y=lambda t:9.6-2.1*sobe(t),incl=lambda t:-84+44*sobe(t),hz=150),estado=feito(**ALTO,plataforma=dict(),cabo=dict(v=cresce),luz=.85,**{f'ap{i}':dict(luz=0) for i in range(4)}),
  textos=[Texto('DIAS DEPOIS',90,246,'g',ini=.08,fim=1.6,fundo='#111219',entra='corta')],
  atores=[Ator(X_,pos=(.62,11.0),y=3.85,vista='frente',acao='digitar',altura=1.12,capacete=True,arnes=True,sombra=False)])
# 14. do alto, os pontos acendem
def acende(i): return dict(luz=[(.12+.32*i,0.),(.18+.32*i,1.)])
P('galpao',dur=1.85,camera=dict(x=0,z=[(0,-1.2),(1.6,-4.2)],y=[(0,7.4),(1.6,9.8)],incl=[(0,-36),(1.6,-39)],hz=140),estado=feito(**ALTO,luz=[(0,.55),(.2,.6),(1.4,.95)],**{f'ap{i}':acende(i) for i in range(4)}),
  efeitos=[Efeito('onda_ap',p=(x,4.7,z),raio=4.2,ini=.12+.32*i,fim=1.1+.32*i,cod=COD) for i,(x,z) in enumerate(APS)])
# 15. pegou lá no fundo
P('galpao',falas=['atomx-f07'],antes=.42,folga=.05,camera=dict(x=.55,y=1.5,z=[(0,4.3),(.3,4.3),(.75,3.1)],giro=[(0,10),(.3,10),(.75,-54)],hz=165),estado=feito(escadinha=dict(),placa_x=SEM),efeitos=[Efeito('sinal',(1.45,2.95,8.3),v=4,fim=.55),Efeito('sinal',A_,v=4,ini=.62,dy=-4)],legenda=dict(y=236),
  atores=[Ator(B_,pos=(1.38,8.28),y=.86,vista='frente',acao='levantar_objeto',t0=-1.,objeto='tablet',expressao='feliz'),Ator(A_,pos=(-2.7,5.35),vista='frente',acao='comemorar',objeto='leitor',expressao='feliz')])
# 16. o X sai do chão
P('galpao',falas=['atomx-f08'],antes=.35,folga=.1,camera=dict(x=0,z=[(0,2.75),(.75,2.75),(1.3,2.9),(-.01,3.3)],y=[(0,.70),(.7,.70),(1.3,1.45)],hz=[(0,120),(.7,120),(1.3,150)]),estado=feito(placa_x=SEM,piso=dict(xis=[(0,1.),(.70,0.,'corta')],marca=1)),efeitos=[LUZ,Efeito('fita',ini=.70,cod=COD),Efeito('poeira',(0,.02,5.),ini=.70,forca=1.2)],legenda=dict(y=240),
  atores=[Ator(X_,pos=(-.12,5.36),vista='frente',acao=[(0,'agachado'),(.4,'puxar')],objeto='nenhum',visivel=[(0,True),(.95,False)]),Ator(X_,pos=(-.12,5.36),vista='frente',acao='levantar_objeto',t0=.35,objeto='nenhum',expressao='confiante',olhar=[(0,(0,0)),(1.2,(.7,-.2)),('atomx-f08.fim-.5',(0,0))],visivel=[(0,False),(.95,True)])])      # dois atores: a troca direta puxar → levantar_objeto desceria o braço
# 17. pátio, pôr do sol
P('patio',dur=1.9,camera=dict(x=[(0,-1.0),(-.01,.12)],z=[(0,-1.6),(-.01,-3.0)],y=1.0,hz=206),estado=dict(caminhao=dict(x=[(0,.6),(2.2,-6.5,'entra')],roda=[(0,0),(2.2,16,'entra')]),van_porta=[(0,1.),(.55,1.),(.9,0.,'entra')],escada_teto=dict(visivel=[(0,False),(.3,True)])),
  efeitos=[Efeito('poeira',(-4.2,.02,5.6),ini=.3,forca=1.5),Efeito('brilho',(1.1,1.7,3.7),ini=1.6,n=3,raio=16)],
  atores=[Ator(X_,pos=[(0,(-2.35,4.3)),(.95,(-2.35,4.3)),(2.2,(-.75,2.75))],vista=[(0,'lado'),(.95,None)],espelho=True,acao=[(0,'empurrar_porta'),(.95,'parado')],t0=.05)])
# 18. sem X para brigar
P('galpao',falas=['atomx-f09'],antes=.35,folga=.3,camera=dict(z=[(0,.2),(-.01,1.0)],y=.8,hz=190),estado=feito(placa_x=SEM,piso=dict(xis=0,marca=1)),efeitos=[LUZ,Efeito('bolha',x=(2.0,-2.4),z=(4.4,4.4),r=.19,ini=.0,fim=2.2,cod=COD)],legenda=dict(y=240),
  atores=[Ator(A_,pos=(-1.05,5.),vista=[(0,'lado'),(-.75,'frente')],espelho=True,acao=[(0,'em_pe'),(1.3,'cruzar_bracos'),(-.75,'em_pe')],cabeca_baixa=1,expressao='cansado',olhar=[(0,(0,1)),(-.75,(.9,0))]),Ator(B_,pos=(1.05,5.05),vista=[(0,'lado'),(-.75,'frente')],espelho=False,acao='em_pe',cabeca_baixa=1,expressao='cansado',olhar=[(0,(0,1)),(-.75,(.9,0))])])
# 19 a 21. o pão de queijo
P('cafe',falas=['atomx-f10#1/2'],antes=.1,camera=dict(z=[(0,2.5),(-.01,3.35)],y=1.18,hz=130),legenda=dict(y=236),efeitos=[LUZC,Efeito('brilho',(0,.90,4.85),ini=.2,n=2,raio=9)],
  atores=[Ator(A_,pos=(-.86,5.2),vista='lado',espelho=True,acao='duelo'),Ator(B_,pos=(.86,5.2),vista='lado',espelho=False,acao='duelo')])
P('cafe',falas=['atomx-f10#.5-.78'],camera=dict(x=.4,z=1.),moldura='faixa',legenda=dict(y=206),close=Close(A_,x=[(0,96),(-.01,90)],y=[(0,229),(-.01,224)],**OLHO_A))
P('cafe',falas=['atomx-f10#.78-1'],folga=.1,camera=dict(x=-.6,z=1.),moldura='faixa',legenda=dict(y=206),close=Close(B_,x=[(0,86),(-.01,92)],y=[(0,229),(-.01,224)],extras={'suor':[(0,.2),(-.1,1.)]},**OLHO_B))
P('cafe',falas=['atomx-f11'],antes=1.0,folga=.75,camera=dict(z=[(0,2.6),(.5,2.6),(1.05,1.15)],y=1.2,hz=[(0,130),(.5,130),(1.05,168)]),estado=dict(pao=dict(visivel=[(0,True),(.45,False)])),legenda=dict(y=238),efeitos=[LUZC],
  atores=[Ator(A_,pos=(-1.02,5.),vista=[(0,'lado'),(.6,'frente')],espelho=[(0,True),(.6,False)],acao=[(0,'duelo'),(.6,'susto'),(1.8,'desanimar')],expressao=[(0,'bravo'),(.5,'surpreso')],olhar=(.8,0)),Ator(B_,pos=(1.02,5.05),vista=[(0,'lado'),(.6,'frente')],espelho=False,acao=[(0,'duelo'),(.6,'susto'),(1.95,'cocar_cabeca')],expressao=[(0,'bravo'),(.5,'surpreso')],olhar=(-.8,0)),
          Ator(X_,pos=[(0,(.1,5.75)),(2.3,(.1,5.75)),(3.6,(1.4,6.4))],vista=[(0,'frente'),(2.3,None)],acao=[(0,'pegar'),(.6,'morder'),(2.3,'parado')],objeto='pao_queijo',expressao='neutro')])
_fim=cartao_final('atomx',dur=1.75,entra=('iris',.5,dict(em=(94,130)))); _fim.textos=[Texto('O X da questão.',90,196,'p','#F3ECD6',ini=.5,entra='corta')]; v.plano(_fim)      # texto inteiro de uma vez: digitado, acabaria junto com o vídeo
if __name__=='__main__': v.main()
