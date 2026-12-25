"""IRISAC · «Casa comigo?». python video.py planos | folha | quadro | previa | confere | final"""
import os,sys; AQUI=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQUI,os.path.dirname(os.path.dirname(AQUI))]      # a pasta da história e o estúdio
from estudio import *
import rosto as R, ambientes, desenhos as D, detalhes as X
from acervo.objetos.conversas import toque as pulo
v=Video('irisac')
def cheio(f,**k): return Sobre(f,(90,160),**k)
TOCA={f'cel{i}':pulo(i) for i in range(3)}
def petalas(n=16,s=1):
    """Pétalas que caem girando na frente da cena."""
    def f(t):
        F=D.Folha(180,320)
        for i in range(n):
            y=(D.ac(s,i)*340+t*(34+26*D.ac(s,i,'v')))%340-10; x=D.ac(s,i,'x')*180+9*np.sin(t*2.2+i); F.elipse(x,y,3.2,1.2+1.5*abs(np.sin(t*3+i)),40*np.sin(t*1.7+i),('rosa','creme','rosa')[i%3],.72)
        return F.par()
    return f

# 1 · FLORICULTURA: três celulares pulam; quem vende atende dois
v.plano('floricultura',falas=['irisac-f01#0-.42'],antes=.10,camera=dict(z=[(0,1.05),(-.01,1.35)],y=1.42,x=[(0,-.42),(-.01,.10)],incl=-5,treme=1),estado=TOCA,
        atores=Ator('florista',pos=[(0,(1.35,3.95)),(.95,(.12,3.72))],expressao='preocupado',acao='correr'),efeitos=[Efeito('onda',(-.40,1.45,2.9),cor='#F3ECD6'),Efeito('onda',(.38,1.45,2.9),cor='#F3ECD6',ini=.3)],
        textos=[Texto('TRIM!',38,96,'p','#FFFFFF','#DA4A61',ini=0,entra='corta'),Texto('TRIM!',112,68,'p','#FFFFFF','#DA4A61',ini=.45,entra='corta')],legenda=dict(y=240))
v.plano('floricultura',falas=['irisac-f01#.42-1'],folga=.12,camera=dict(z=[(0,1.72),(-.01,2.0)],y=1.46,x=[(0,.12),('45%',-.12),(-.01,.12)],treme=1),estado=dict(TOCA,cel0=dict(visivel=False),cel2=dict(visivel=False),cel1=dict(visivel=False)),
        atores=Ator('florista',pos=(0,3.70),acao='telefone_dois',expressao=[(0,'preocupado'),(1.2,'surpreso')],olhar=[(0,(-1,0)),(.5,(1,0)),(1.0,(-1,0)),(1.4,(1,1))]),sobre=cheio(petalas(12)),efeitos=Efeito('gota','florista',ini=.3),legenda=dict(y=240))
# 2 · A TROCA
v.plano(None,dur=3.9,sobre=cheio(X.troca),legenda=False)
# 3 · TERRAÇO: de joelho
TERRACO=dict(x=0,y=1.30,z=[(0,.85),(-.01,1.22)],hz=172)
MEIA={f'lamp{i}':dict(luz=0) for i in range(30) if i%3!=1}      # só um terço do varal aceso
def casal(exp_ele,exp_ela,cartao=.75,acao=None): return [Ator('florista',pos=(-.42,3.62),vista='lado',espelho=True,acao='ajoelhar',objeto='buque_rosas',roupa='paleto',expressao=exp_ele),
        Ator('namorada',pos=(.40,3.62),vista='lado',acao=acao or [(0,'mao_peito'),(cartao,'segurar')],objeto=[(0,None),(cartao,'cartao')],expressao=exp_ela)]
v.plano('terraco',falas=['irisac-f02'],antes=.40,folga=.15,camera=TERRACO,estado=MEIA,atores=casal('feliz','feliz',1.25),efeitos=[Efeito('coracao','namorada',n=4)],legenda=dict(y=262))
# 4 · o cartão errado, em tela cheia
v.plano('terraco',dur=1.65,camera=dict(x=.3,y=1.5,z=2.2,giro=6),estado=dict(MEIA,luz=.6),sobre=Sobre(X.cartao_na_mao('pia',abre=.28),(90,172)),legenda=False)
# 5 · só a sobrancelha
v.plano('terraco',dur=1.5,camera=dict(x=.2,z=1.4,giro=8),estado=MEIA,close=Close('namorada',y=196,expressao=[(0,'neutro'),(.45,'desconfiado')],sobrancelha=[(0,(0,0)),(.45,(0,0)),(.7,(0,-4),'mola')],olhar=[(0,(0,1)),(.40,(-.6,0))]),
        textos=[Texto('CRI...',38,92,'p','#F3ECD6',ini=.55,entra='letras'),Texto('CRI...',146,70,'p','#F3ECD6',ini=1.0,entra='letras')],legenda=False)
# 6 · o sorriso cai, a flor também
v.plano('terraco',falas=['irisac-f03'],antes=.40,folga=.12,camera=dict(x=[(0,-.5),(-.01,-.7)],z=[(0,1.6),(-.01,.9)],giro=-8),estado=MEIA,close=Close('florista',y=[(0,190),(-.01,184)],expressao=[(0,'feliz'),(.35,'surpreso'),('irisac-f03.fim-.5','preocupado')],olhar=[(0,(1,0)),(.7,(0,0)),(1.2,(1,1)),(1.9,(1,0))],
        extras=lambda t:{'paleto':1,'flor':int(150*max(0,t-1.0)**2)}),efeitos=Efeito('gota','florista',ini=1.3),legenda=dict(y=226))
# 7 · OFICINA
def _cartao_dele(t):
    """Cartão na escala da câmera, sem ampliar pixel: 0,33 m, por cima do objeto pequeno da base. Sobe quando a leitura termina."""
    p=v.planos[I8]; c=v.camera(p,t); x,y,z=c.ve((.03,1.22,3.24)); e=c.f/z; w,h=max(12,int(.33*e)),max(8,int(.22*e)); F=D.Folha(w+8,h+12); i,m=D.verso(w,h); F.cola(i,m,3,1)
    k=e/63; [F.capsula(3+w*.5-2.6*k+j*2.6*k,h+4,3+w*.5-2.6*k+j*2.6*k,h-1.6*k,1.5*k,1.3*k,'tan',.66,.3) for j in range(3)]; return F.par()
def _onde_cartao(t): c=v.camera(v.planos[I8],t); q=c.ve((.03,1.22,3.24)); return (q[0],q[1]-(3 if t>.85 else 0))
v.plano('oficina',dur=1.25,camera=dict(z=[(0,.55),(-.01,1.45)],x=[(0,.30),(-.01,.05)],y=1.5),atores=Ator('encanador',pos=(.05,3.35),acao='segurar',objeto='cartao',objeto2='buque_girassois',olhar=[(0,(-1,1)),(.45,(1,1)),(.85,(0,0))],cabeca_baixa=[(0,1),(.85,0)],expressao=[(0,'neutro'),(.85,'surpreso')]),estado={'lamp':dict(giro=lambda t:3*np.sin(t*2.4))},efeitos=Efeito('exclama','encanador',ini=.9),sobre=Sobre(_cartao_dele,_onde_cartao),legenda=False); I8=len(v.planos)-1
v.plano('oficina',dur=1.25,camera=dict(z=1.6,x=.2,y=1.4),estado=dict(luz=.7),sobre=Sobre(X.cartao_na_mao('casa','tan',None,abre=-.2,k=1.25,treme=1.2),(90,172)),legenda=False)
# 8 · as flores apertadas no peito
v.plano('oficina',falas=['irisac-f04'],antes=.30,folga=.35,camera=dict(x=[(0,.35),(-.01,.15)],z=[(0,.6),(-.01,1.3)],y=1.7),estado={'lamp':dict(visivel=False)},close=Close('encanador',y=[(0,136),(-.01,130)],expressao=[(0,'surpreso'),(.3,'emocionado')],extras=lambda t:{'lagrima':min(1.,max(0.,(t-1.0)/1.2))},**R.gesto_close('tremer',ini=.3)),
        sobre=Sobre(X.abraco((.35,1.25,2.1)),(90,228)),efeitos=Efeito('coracao',(90,60),ini=.4,n=6,raio=46),legenda=dict(y=252))
# 9 · FLORICULTURA À NOITE: na ponta do balcão, de perfil (cabeca_na_mesa só se lê de lado)
v.plano('floricultura_noite',falas=['irisac-f05'],antes=.30,folga=.08,camera=dict(x=[(0,.95),(-.01,.98)],y=[(0,2.45),(-.01,1.50)],incl=[(0,-15),(-.01,-4)],z=[(0,-.3),(-.01,.95)]),estado=dict(luz=.62,lamp0=dict(luz=.0),fita5=dict(visivel=False),fita6=dict(visivel=False),cel0=pulo(0,1.4,99,.62),cel1=pulo(1,1.4,99,.52),cel2=pulo(2,1.4,99,.40)),
        atores=Ator('florista',pos=(1.62,3.10),vista='lado',acao='cabeca_na_mesa',altura=.95,expressao='cansado'),efeitos=[Efeito('onda',(.35,1.35,2.9),ini=1.6,cor='#EA7580'),Efeito('onda',(.76,1.35,2.9),ini=1.75,cor='#EA7580')],legenda=dict(y=244))
# 10 · SALA DO IRISAC: a chegada com os aparelhos
CEL=((-.74,1.05,4.30),(-.44,1.05,4.36),(-.16,1.05,4.52))
def aparelho(i,ini=0.,k=.62):
    c=('rosa','folha','ceu')[i]; i_,m=D.celular(c,True,k); return Solto((i_,m),CEL[i],visivel=[(0,False),(ini,True)] if ini else True,sombra=False)
BASE=dict(x=-.15,y=1.55,z=.4,cx=90)
SOLTA=(.50,.78,1.06)       # a mão vai à frente em cada um; o aparelho sai .16 s depois e pousa em mais .16 s
def _pouso(i):
    a=SOLTA[i]+.16
    def f(t):
        u=min(max((t-a)/.16,0),1); h=(-.27,1.22,3.50); q=CEL[i]; b=.05 if u>=1 and t-a<.25 else 0; return (h[0]+(q[0]-h[0])*u,h[1]+(q[1]-h[1])*u+.10*np.sin(np.pi*u)+b,h[2]+(q[2]-h[2])*u)
    i_,m=D.celular(('rosa','folha','ceu')[i],True,.62); return Solto((i_,m),f,visivel=[(0,False),(a,True)],sombra=False)
v.plano('irisac',dur=1.75,camera=dict(BASE,z=[(0,-.2),(-.01,.75)],x=[(0,.05),(-.01,-.28)]),estado={'interfone':dict(visivel=False),'sino':dict(x=.52,y=[(0,0),(1.36,0),(1.44,.05),(1.52,0)])},
        atores=[Ator('florista',pos=[(0,(.42,2.85)),(.50,(.16,3.50))],vista='3q_costas',objeto=[(0,'celular'),(SOLTA[2]+.16,None)],acao=[(0,'andar')]+[(q,'estender') for q in SOLTA],expressao='cansado'),Ator('irisac',pos=(-.86,5.10),acao=[(0,'parado'),(.3,'acenar'),(1.0,'parado')],expressao='feliz')],
        soltos=[_pouso(i) for i in range(3)],efeitos=[Efeito('nota',(-.45,1.2,4.3),ini=1.36,n=2)],textos=[Texto('PLIM!',34,238,'p','#DA4A61','#F3ECD6',ini=1.36,entra='corta')],legenda=False)
# 11 · a confissão e o riso preso
v.plano('irisac',falas=['irisac-f06'],antes=.10,folga=.10,camera=dict(x=[(0,.5),(-.01,.35)],z=[(0,.8),(-.01,1.2)],giro=-4),estado={'anel':dict(visivel=False)},close=Close('florista',y=186,expressao='preocupado',olhar=[(0,(1,0)),(.9,(0,1)),(1.5,(1,0))],**R.gesto_close('murchar',ini=1.2)),legenda=dict(y=226))
v.plano('irisac',dur=.75,camera=dict(x=-.3,z=1.6),estado={'anel':dict(visivel=False)},close=Close('irisac',y=192,expressao='segurando_riso',**R.gesto_close('riso',ini=.05)),legenda=False)
# 12 · pela ponta do balcão, de mãos abertas
v.plano('irisac',falas=['irisac-f07'],antes=.12,folga=.08,camera=dict(BASE,x=[(0,-.18),(-.01,-.42)],z=[(0,.75),(-.01,1.35)],y=1.6),estado={'interfone':dict(visivel=False),'sino':dict(x=.52)},
        atores=[Ator('irisac',pos=[(0,(.72,4.75)),(.75,(.16,4.02))],acao=[(0,'andar'),(.75,'falar')],expressao='feliz',olhar=(-1,0)),Ator('florista',pos=(-1.02,3.52),vista='3q_costas',espelho=True,acao='em_pe')],soltos=[aparelho(i) for i in range(3)],legenda=dict(y=244))
# 13 e 14 · os balões convergem para um painel só
CAM13=dict(BASE,x=-.42,z=[(0,1.35),(1.5,.75)],y=1.6,hz=[(0,160),(1.5,206)])
def _origens(t):
    p=v.planos[I13]; c=v.camera(p,t); return [(lambda q:(q[0],q[1]-20))(c.ve(a)) for a in CEL]
v.plano('irisac',falas=['irisac-f08'],antes=.12,folga=.25,camera=CAM13,estado={'interfone':dict(visivel=False),'sino':dict(x=.52),'anel':dict(visivel=False),'luz':[(0,1.),(1.6,.72)]},
        atores=[Ator('irisac',pos=(.16,4.02),acao=[(0,'falar'),(1.2,'parado')],vista=[(0,'frente'),(1.3,'3q_costas')],expressao='feliz',olhar=(0,-1)),Ator('florista',pos=(-1.02,3.52),vista='3q_costas',espelho=True,acao=[(0,'em_pe'),(3.4,'desanimar')])],
        soltos=[aparelho(i) for i in range(3)],sobre=cheio(X.convergem(_origens,(90,106))),efeitos=Efeito('coracao',(66,92),ini=3.2,n=4),legenda=dict(y=244)); I13=len(v.planos)-1
# 15 · A LOJA ARRUMADA
v.plano('floricultura_arrumada',falas=['irisac-f09#0-.334'],dur=1.6,antes=.80,entra=('iris',.4),camera=dict(x=[(0,-1.0),(-.01,.05)],z=[(0,.55),(-.01,.85)],y=1.55),estado={'porta':[(.1,.9),(.9,0)]},
        atores=[Ator('florista',pos=[(0,(-1.0,3.78)),(1.05,(.42,3.78))],objeto='buque_rosas',expressao='confiante',olhar=(-1,1)),Ator('dona_gato',pos=[(0,(1.7,7.4)),(3,(-1.5,7.8))])],textos=[Texto('SEMANAS|DEPOIS',90,62,'g','#FFFFFF','#DA4A61',ini=.15,fim=1.6,entra='cai')],legenda=dict(y=240))
v.plano(None,falas=['irisac-f09#.334-1'],folga=.35,sobre=cheio(X.certo),legenda=dict(y=287))
# 16 · O MESMO QUADRO DO PLANO 3
v.plano('terraco',falas=['irisac-f10'],antes=.20,folga=.05,camera=TERRACO,estado=MEIA,atores=casal('preocupado','desconfiado',1.25,[(0,'mao_cintura'),(1.25,'segurar')]),efeitos=Efeito('gota','florista',ini=.5),legenda=dict(y=262))
# 17 · só vemos as costas do cartão; depois ele vira
v.plano('terraco',dur=2.6,camera=dict(x=[(0,.1),(-.01,.35)],z=[(0,1.1),(-.01,1.6)],giro=8),estado=MEIA,close=Close('namorada',y=164,expressao=[(0,'neutro'),(1.35,'feliz')],olhar=[(0,(-1,1)),(.3,(1,1)),(.65,(-1,0)),(1.05,(0,1)),(1.35,(-.5,0))],sobrancelha=[(0,(0,0)),(.65,(0,-3)),(1.2,(0,0))],**R.gesto_close('acenar',ini=1.95)),
        sobre=Sobre(X.costas_do_cartao(1.45),(90,245)),legenda=False)
# 18 · abraço, e o varal inteiro acende
def confete(ini=.45,n=130):
    """Dois canhões, dos cantos de baixo, e uma chuva do alto: em meio segundo o quadro inteiro tem papel caindo."""
    def f(t):
        F=D.Folha(180,320); t-=ini; S=np.random.default_rng(7).random((n,3))      # D.ac é correlacionado em i: o papel saía em fileiras
        if t<0: return F.par()
        for i in range(n):
            a,b,c=S[i]
            if i<n*.55: s_=1 if i%2 else -1; w=max(0,t-.18*c); x=90+s_*(96-w*(30+175*a)/(1+1.1*w)); y=325-(300+330*b)*w/(1+.9*w)+105*w*w
            else: x=a*180+7*np.sin(t*5+i); y=-8-270*c+t*(200+120*b)
            if w_ok(x,y): q=abs(np.sin(t*9+i)); F.elipse(x,y,2.4,.8+1.3*q,i*37+t*260,('rosa','papel','rosa','amarelo')[i%4],.55+.3*q,.0)
        return F.par()
    return f
def w_ok(x,y): return -4<x<184 and -4<y<324
ACENDE={f'lamp{i}':dict(luz=1 if i%3==1 else [(.55+.03*i,0),(.63+.03*i,1)]) for i in range(30)}
v.plano('terraco',dur=1.75,camera=dict(x=0,y=[(0,1.30),(-.01,1.75)],z=[(0,1.22),(-.01,.35)],hz=[(0,172),(-.01,190)]),estado=dict(ACENDE,luz=[(.5,1.),(1.5,1.3)]),atores=[Ator('florista',pos=[(0,(-.42,3.62)),(.35,(-.18,3.62))],vista='lado',espelho=True,acao='abracar',roupa='paleto',expressao='feliz'),Ator('namorada',pos=[(0,(.40,3.6)),(.35,(.19,3.6))],vista='lado',acao='abracar',expressao='feliz')],
        efeitos=[Efeito('coracao','namorada',ini=.5,n=8,raio=26),],sobre=cheio(confete()),legenda=False)
# 19 · a placa e o convite
v.plano('irisac_placa',dur=2.2,camera=dict(x=[(0,.05),(-.01,.26)],y=1.62,z=[(0,1.35),(-.01,2.0)],hz=172,cx=90),estado={'anel':dict(visivel=False),'convite':dict(visivel=[(0,False),(.42,True)])},atores=Ator('irisac',pos=(.86,5.0),vista=[(0,'3q_costas'),(.42,'frente')],espelho=[(0,False),(.42,True)],objeto=[(0,'convite'),(.42,'nenhum')],acao=[(0,'estender'),(.42,'acenar')],olhar=[(0,(-1,0)),(.8,(0,0))],expressao='feliz'),
        efeitos=Efeito('brilho',(-.32,1.54,6.0),ini=.5),textos=[Texto('CONECTE VOCÊ|AO SEU CLIENTE.',90,42,'p','#F3ECD6',ini=.55,entra='letras')],legenda=False)
# 20 · na mesa do lado
v.plano('terraco',falas=['irisac-f11'],antes=.45,folga=.25,camera=dict(x=[(0,.0),(.55,.35)],z=.5,y=1.55,giro=[(0,-6),(.55,0)]),atores=[Ator('florista',pos=(-.98,4.9),vista='lado',espelho=True,acao='abracar',roupa='paleto',expressao='feliz'),Ator('namorada',pos=(-.61,4.88),vista='lado',acao='abracar',expressao='feliz')],
        close=Close('encanador',x=[(0,300),(.1,300),(.5,108,'mola')],y=136,expressao='emocionado',olhar=[(0,(-1,0)),(1.3,(-.4,-1))],extras=lambda t:{'gravata':1,'lagrima':min(1.,max(0.,(t-.6)/1.))},fundo=1),sobre=[Sobre(X.abraco((.7,),guardanapo=0),lambda t:(106+192*(1-X.mola(X.entre(t,.1,.5))),250)),Sobre(X.braco_guardanapo(.6),(106,160),visivel=[(0,False),(.6,True)])],legenda=dict(y=252))
if __name__=='__main__': v.main()
