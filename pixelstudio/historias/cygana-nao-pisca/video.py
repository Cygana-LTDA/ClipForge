"""Cygana, «Não pisca». python video.py planos | folha | quadro 3.2 | previa | confere | final. O roteiro é roteiro.md; o que mudou dele está em LEIA.md."""
import os,sys; AQUI=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQUI,os.path.dirname(os.path.dirname(AQUI))]      # a pasta da história e o estúdio
from estudio import *
import numpy as np
from acervo.personagens.cygana import EB,PORTE
import acervo.personagens.praia,acervo.acoes.boia,acervo.acoes.botao,acervo.acoes.coco,acervo.acoes.oculos,acervo.objetos.no_olho,acervo.objetos.vestir,acervo.objetos.na_mao_coco      # as pessoas, o que elas fazem e o que usam
from acervo.lugares.estudio_cygana import CAMERAS,LINHA,ONDE_VIRGULA,PG,estudio_cygana,linha_y
from acervo.lugares.praia import praia
from acervo.objetos.avisos import bilhete
from acervo.objetos.cocos import alto_do_monte,cocos_caindo,montanha_cocos as montanha
from acervo.objetos.letras import letrona
from acervo.objetos.na_tela import aviao_alto,chamada,gota,respingo,suor
from acervo.objetos.praia import basculante
from acervo.objetos.volume import movel,solto,solto_de_perto      # pelo nome: a chave do cache quebra em função que usa um módulo e `np` juntos
from acervo.efeitos.pisca import palpebras
from acervo.acoes.soterrado import no_monte
v=Video('cygana',nome='cygana-sexta',alvo=(45,50))
class _Seg:      # segundos puros, para as curvas que duas peças seguem juntas (a mão e o que ela leva)
    quando=staticmethod(float)
def curva(K,modo='suave'): return lambda t:valor(K,t,_Seg,modo)
def F(n): return f'cygana-sexta-f{n:02d}'
def na(n,i,dt=0.):
    """O instante em que a palavra i da fala n começa: vem do tempo da voz, então o gesto anda com ela."""
    return f'{F(n)}{v.tab[F(n)].palavras[i][0]+dt:+.3f}'
def fim(n,antes=.12): return antes+v.tab[F(n)].dur      # o segundo em que a fala n acaba, para as curvas do plano dela
def onda(t,ciclo,amp=1.,fase=0.): return amp*float(np.sin(2*np.pi*(t/ciclo-fase)))
PISCA=.5      # segundos da passagem 'pisca'

# === lugares desta história: os do acervo com as peças dela =====================================================================
BOTAO=(.62,3.80); OLHO=(-.18,3.75); APRES=(1.12,3.82); VIRG=(.20,3.86)      # VIRG: onde a vírgula cai (plano 6) e o pé pousa (plano 7)
def _da_sala(S,luz=(1,1,1)):
    movel(S,'botao',*BOTAO,luz=luz,rotulo='botao'); movel(S,'botao',*BOTAO,aceso=True,luz=luz,rotulo='botao_aceso')
def _mala(S): movel(S,'bolsa',-1.10,3.62,giro=-20,rotulo='bolsa'); movel(S,'chinelos',.80,2.86,y=.13,incl=48,giro=-14,tam=1.2,rotulo='chinelos')
def _virg(S,x,z,**k): movel(S,'virgula',x,z,y=.02,rotulo='virgula',**k)
def _frascos(S,n,luz=(1,1,1)):      # os do parapeito e do chão: a fila cresce do plano 10 ao 16
    P=[(-2.14+.155*i,1.62,6.17) for i in range(5)]+[(-2.10+.20*i,0.,3.02+.05*(i%2)) for i in range(9)]+[(-2.0+.20*i,0.,3.30+.05*(i%3)) for i in range(8)]
    for i,(x,y,z) in enumerate(P[:n]): c=i in (6,11,17); movel(S,'frasco',x,z,y+(.055 if c else 0),giro=30*(i%4),tomba=90. if c else 0.,vazio=c or i%3==1,aberto=c,tam=1.15,luz=luz,rotulo=f'frasco{i}')
@ambiente('cs_tarde')
def _(): return estudio_cygana('tarde',poeira=False,extra=lambda S:(_da_sala(S),_mala(S),_virg(S,*VIRG,tomba=15,tam=.78,r=5.)))
@ambiente('cs_noite')
def _(): return estudio_cygana('noite',poeira=False,extra=lambda S:(_da_sala(S),_frascos(S,5),movel(S,'frasco',-1.142,4.22,.575,aberto=True,tam=2.16,rotulo='colirio')))
@ambiente('cs_amanhecer')
def _(): return estudio_cygana('amanhecer',poeira=False,extra=lambda S:(_da_sala(S),_frascos(S,21)))
@ambiente('cs_apagada')
def _(): return estudio_cygana('apagada',poeira=False,extra=lambda S:_da_sala(S,(.86,.80,.94)))
FORA=dict(visivel=False)
VIDA='vida'      # trocado no fim do arquivo pelo segundo do vídeo inteiro: nada recomeça no corte, qualquer que seja a duração das vozes
def sala_(**k): return {'vida':VIDA,'botao_aceso':FORA,**k}      # a sala com o botão em pé
def lisa(**k): return sala_(**{**{n:FORA for n in ('painel','painel_moldura','regua','janela','planta_janela','varal','foco','botao','mesa','teclado','telefone','caneca','caderno')},**k})      # só parede atrás do anel
@ambiente('cs_praia')
def _(): return praia('sol',extra=lambda S:(montanha(S,.02,6.9,2),basculante(S,-1.62,7.6)))
@ambiente('cs_monte')
def _(): return praia('sol',extra=lambda S:(montanha(S,-.55,6.6,3),montanha(S,-.80,3.43,1)))
@ambiente('cs_tardinha')
def _(): return praia('tarde')
SEM={n:FORA for n in ('guarda_sol','cadeira','isopor','castelo')}
def praia_(**k): return {'vida':VIDA,**k}
QUIOSQUE=dict(x=-.22)      # placa e visor um palmo para dentro do quadro

# === os planos ======================================================================================================================
# 1 · o olho enche a tela; no furo do anel, o botão e o dedo que chega em dois avanços. Quando ele para a um fio do botão, o olho arregala
v.plano('cs_tarde',falas=[F(1)],dur=2.4,camera=dict(z=3.3,x=-.24,y=2.5,hz=104),estado=lisa(hora=17.965),
        close=Close('cygana',y=[(0,238),(-.01,240)],perto=[(0,1.10),(-.01,1.2)],arco=[(0,1.12),(-.72,1.12),(-.6,1.24),(-.3,1.18)],furo=[(0,1.32),(-.72,1.32),(-.6,1.24),(-.3,1.30)],grosso=1.14,treme=1,fundo=0,
            reflexo=[(0,('botao_dedo',0.)),(.35,('botao_dedo',0.)),(.75,('botao_dedo',.42)),(1.15,('botao_dedo',.42)),(-.72,('botao_dedo',.8)),(-.4,('botao_dedo',.8))]),sobre=Sobre(lambda t:suor(t),(34,196)),
        textos=Texto('SEXTA, 17:59',90,106,'g',entra='corta'),legenda=dict(y=249),chave=1.5)
# 2 · a revelação: a câmera recua; ele olha o dedo, depois o rosto de quem perguntou, e se ajeita dentro da boia
v.plano('cs_tarde',falas=[F(2)],dur=2.,camera=dict(x=.22,y=1.25,z=[(0,.72),(1.1,.32,'sai')],hz=141),estado=sala_(hora=17.965,placa=dict(texto='SEXTA|NÃO SE|MEXE'),virgula=FORA),
        atores=[Ator('cygana',pos=OLHO,acao='parado',arco=1.2,olhar=[(0,(.75,.25)),(na(2,2),(.75,.25)),(na(2,2,.12),(.85,-.55)),(-.55,(.85,-.55)),(-.42,(.75,.25))],treme=1,acessorio='pato',
                     gira=[(0,0.),(-.62,0.),(-.5,-6.),(-.36,5.),(-.24,-2.),(-.14,0.)],pulo=[(0,0.),(-.62,0.),(-.5,3.),(-.36,0.)]),
                Ator('apressado',pos=APRES,acao='dedo_congelado',vista='lado')],legenda=dict(x=71,y=254),chave=1.2)
# 3 · a pálpebra treme e cai um dedo; a mão vem por baixo da ponta e a devolve. Corta no meio do segundo empurrão
PONTA3=[(0,34.),(.30,34.),(.62,16.),(.86,14.),(1.22,34.),(1.42,34.),(1.72,22.),(1.9,30.)]; ponta3=curva(PONTA3); fecha3=curva([(0,.40),(.30,.40),(.62,.58),(.86,.60),(1.22,.40),(1.42,.40),(1.72,.52),(1.9,.44)])
desce3=curva([(0,-8.),(.44,-8.),(.78,0.)])      # a mão esquerda espera embaixo e só encosta quando a ponta já caiu
def maos3(t):
    y=16.5+(ponta3(t)-20.9)*EB/PORTE*.8; tr=.5*(1 if int(t*12)%2 else -1) if .8<t<1.2 or t>1.5 else 0.
    return [dict(p=(-20.,(8. if t<.6 else y)+desce3(t)+tr if t<.78 else y+tr,10),ang=12),dict(p=(27,16+onda(t,2.6,.8),4))]
v.plano('cs_tarde',falas=[F(3)],dur=1.9,camera=dict(z=3.3,x=-.24,y=1.7,hz=150),estado=lisa(hora=17.965),
        close=Close('cygana',y=212,perto=1.05,acao='empurrar_arco',fundo=0,ponta=lambda t:ponta3(t)+(.7 if int(t*12)%2 else -.7),fecha=lambda t:fecha3(t),maos=lambda t:maos3(t)),legenda=dict(y=257),chave=1.)
def MD(x,y): l=-1 if x<0 else 1; return dict(p=(x,y,4),ang=-170*l,gira=-205*l,pose='solta')      # a mão solta, pendurada
# 4 · seis em ponto: ele recolhe o dedo; o olho enche o peito que não tem, solta o ar e a pálpebra desce até virar a passagem
v.plano('cs_tarde',falas=[F(4)],dur=2.5,camera=dict(z=.45,x=.24,y=1.2,hz=146),estado=sala_(varal=FORA,hora=[(0,17.965),(.2,17.965),(.35,18.)],relogio=dict(z=-2.3,y=-.42,x=.20),foco=FORA,virgula=FORA),
        atores=[Ator('cygana',pos=OLHO,acao='parado',arco=[(0,1.2),(.45,1.2),(1.,1.)],olhar=[(0,(.5,.1)),(.35,(.5,.1)),(.47,(.35,-.7)),(1.,(.35,-.7)),(1.3,(0.,0.))],pulo=[(0,0.),(.5,0.),(.85,4.),(1.05,4.),(1.55,-5.),(-.01,-6.)],estica=[(.5,1.),(.85,1.05),(1.05,1.05),(1.55,.95)],
                     maos=[(0,(MD(-34,25),MD(34,25))),(.55,(MD(-34,25),MD(34,25))),(.95,(MD(-36,31),MD(36,31))),(1.15,(MD(-36,31),MD(36,31))),(1.7,(MD(-31,12),MD(31,12))),(1.95,(MD(-31,15),MD(31,15)))],
                     fecha=[(0,0.),(na(4,2),0.),(-.2,.66)],acessorio='pato'),
                Ator('apressado',pos=APRES,acao=[(0,'dedo_congelado'),(.5,'recolher_dedo')],vista='lado',expressao=[(0,'neutro'),(.5,'culpado')])],
        legenda=dict(x=71,y=254),chave=1.7)
# 5 · clic
v.plano(None,dur=.8,cor_fundo='#07080C',entra=('pisca',PISCA),sobre=Sobre(letrona('CLIC.',40),[(0,(92,147)),(.2,(92,147)),(.3,(92,150))],visivel=[(0,False),(.2,True)]),legenda=False,parado_ok=True,chave=.4)
# 6 · do ponto de vista do olho: ele acorda pesado; a vírgula salta do painel, quica no canto e ninguém comenta; aí o olho arregala
abre6=curva([(0,.34),(.35,.58),(.5,.54),(fim(5)-.05,.54),(fim(5)+.12,.86)]); PV=ONDE_VIRGULA(); CAI6=[(-1.35,PV),(-1.22,(PV[0]*.75+VIRG[0]*.25,PV[1]+.10,PV[2]*.75+VIRG[1]*.25),'sai'),(-.92,(VIRG[0]-.06,.05,VIRG[1]),'entra'),(-.80,(VIRG[0]-.02,.11,VIRG[1]),'sai'),(-.68,(VIRG[0],.02,VIRG[1]),'entra')]
v.plano('cs_tarde',falas=[F(5)],dur=2.2,entra=('pisca',.4),camera=dict(x=.72,y=1.25,z=1.45,hz=118),estado=sala_(hora=18.01,botao=FORA,botao_aceso=dict(visivel=True),bolsa=FORA,chinelos=FORA,foco=FORA,virgula=dict(visivel=[(0,False),(-.68,True)])),
        atores=Ator('apressado',pos=(1.11,3.82),acao=('apertar_botao',.3),vista='frente',expressao='feliz'),soltos=solto('virgula',pos=CAI6,visivel=[(0,False),(-1.35,True),(-.68,False)],tomba=lambda t:15.+45.*int(max(0.,fim(5)-.62-t)*12),tam=.78,r=5.,sombra=False),
        sobre=palpebras(lambda t:abre6(t)),legenda=dict(y=210),chave=1.95)
# 7 · a boia muda de dono: ele a tira pelo alto do olho, veste e sai; o olho dá um passo para impedir, e o pé cai em cima da vírgula
PISA7=(VIRG[0]+.30)*63/PORTE; pe7=curva([(1.0,(12.,0.,2.)),(1.17,(19.,9.,3.)),(1.33,(PISA7,0.,3.),'entra')])
def toca7(t,a=0.): k=int((t+a)*12)%8; return (.05,.0,.06,.0,.04,0.,0.,0.)[k]      # quatro pulinhos e uma pausa: o toque
v.plano('cs_tarde',falas=[F(6)],dur=2.5,camera=dict(x=.06,y=1.25,z=.50,hz=136),estado=sala_(hora=18.02,telefone=dict(toca=1,y=lambda t:toca7(t)),foco=FORA,varal=FORA,chinelos=FORA,bolsa=FORA,virgula=dict(visivel=lambda t:t<1.30)),
        atores=[Ator('cygana',pos=(-.30,3.74),acao=[(0,'susto'),(.92,'panico')],olhar=[(0,(.35,-.3)),(.45,(.35,-.6)),(.95,(.6,-.2)),(1.5,(.6,0.)),(2.2,(-.9,0.))],pes=lambda t:True if t<.5 else [True,dict(p=pe7(t),bico=-12. if t<1.3 else 0.)],gira=[(0,0.),(1.,0.),(1.33,7.),(1.9,7.),(2.3,-4.)]),
                Ator('apressado',pos=[(0,(.74,3.2)),(1.45,(.74,3.2)),(-.01,(-.95,3.2))],acao=[(0,'vestir_boia'),(1.45,'andar_boia')],vem_de=-.40,anda='andar_boia',entra_em_cena=True,boia=True,expressao='feliz')],
        efeitos=Efeito('onda',(-.96,.62,4.4),fim=-.62,cor='#F3ECD6'),legenda=dict(x=71,y=254),chave=.62)
# 8 · um coco: a câmera chega, o caminhão despeja, e o «Um!» sobe com a mão
v.plano('cs_praia',falas=[F(7)],dur=2.9,camera=dict(x=.30,y=1.4,z=[(0,.72),(-.3,1.02)],hz=165),estado=praia_(**SEM,visor=dict(texto='COCO 100',**QUIOSQUE),placa=dict(x=-.32,z=-.16),cacamba=dict(y=lambda t:.03*(int(t*12)%3==0))),
        atores=Ator('vendedor_coco',pos=(.72,3.9),acao='telefone_coco',erga='@'+na(7,5,-.12),vista='frente',expressao=[(0,'neutro'),(na(7,1),'preocupado')],olhar=[(0,(0,0)),(na(7,1,-.2),(-1,0)),(na(7,2),(0,0))]),
        soltos=cocos_caindo((-.75,1.75,7.0),(.0,1.22,6.7),n=11,cada=.25,ini=-.3),legenda=dict(y=250),chave=2.5)
# 9 · a parede de linhas e o bilhete: as mãos o trazem para perto, ele lê, e na segunda pergunta a cabeça que não tem entorta
def _na_frente(cam,r,l):
    """(x, z) do ponto r metros à frente e l à direita de uma câmera virada."""
    g=np.radians(cam['giro']); return (float(cam['x']+r*np.sin(g)+l*np.cos(g)),float(cam['z']+r*np.cos(g)-l*np.sin(g)))
C9=dict(x=-1.5,z=2.2,y=.55,giro=PG,hz=190); P9,B9,M9=_na_frente(C9,2.5,0.),_na_frente(C9,2.4,0.),_na_frente(C9,2.3,0.)
s9=curva([(0,-.30),(.10,-.30),(.50,.03),(.66,0.)])
def sobe9(t): return round(s9(t)+.008*round(1.3*onda(t,1.8)),3)
v.plano('cs_noite',falas=[F(8)],dur=2.5,camera=C9,estado=sala_(colirio=FORA,hora=22.,foco=FORA,botao=FORA),
        atores=[Ator('cygana',pos=P9,vista='costas',maos=False,olhar=[(0,(-.5,-.6)),(.45,(-.6,-.6)),(1.1,(.6,-.6)),(1.2,(-.4,-.6)),(1.6,(.3,-.6)),(1.75,(0,-.5))],gira=[(0,0.),(na(8,2,-.05),0.),(na(8,2,.2),12.)],pulo=[(0,0.),(na(8,2,-.05),0.),(na(8,2,.12),4.),(na(8,2,.3),1.)]),
                Ator('cygana',nome='maos',pos=M9,y=lambda t:sobe9(t),corpo=False,pes=False,sombra=False,maos=[dict(p=(-31,64,0),ang=80,gira=180,pose='segura'),dict(p=(31,64,0),ang=-80,gira=180,pose='segura')])],
        soltos=Solto(bilhete('g'),lambda t:(B9[0],1.02+sobe9(t),B9[1]),escala=2.4*63/252,sombra=False),legenda=dict(y=257),chave=1.2)
# 10 · as mãos não dormem: uma digita sem parar; a outra larga o teclado, sobe com o colírio, pinga, e volta a trabalhar
def tecla10(t,i): k=int(t*6)+i; return dict(y=(0.,2.2)[k%2],pose=('digita','digita2')[k%2])
PEGA10,PINGA10=(7.5,12.5),(28.,50.)      # onde a mão está com o frasco em pé na mesa e de bico para baixo sobre o olho
def maos10(t):
    a,b=tecla10(t,0),tecla10(t,1); E=dict(p=(-8.,15+a['y'],0),ang=168,incl=20,gira=0,pose=a['pose']); D=dict(p=(9.,15+b['y'],0),ang=-168,incl=20,gira=0,pose=b['pose']); u=valor([(0,0.),(.56,0.),(.92,1.),(1.58,1.),(1.90,0.)],t,_Seg)
    if t<.41 or t>=2.05: return [E,D]
    com=.56<=t<1.92; x,y=(p+(q-p)*u for p,q in zip(PEGA10,PINGA10)); aperta=1.2 if 1.0<=t<1.09 else 0.
    return [E,dict(p=(x+9*np.sin(np.pi*u),y+aperta+(0 if com else 3.),4),ang=-270+180*u,gira=170,incl=0,pose='segura' if com or t>1 else 'aberta',obj='frasco' if com else None)]
fecha10=curva([(0,.66),(1.28,.66),(1.33,.36),(1.5,.30),(1.75,.66)])
v.plano('cs_noite',dur=2.4,entra=('pisca',PISCA),camera=dict(z=1.9,x=-1.15,y=1.2,hz=172),estado=sala_(hora=3.1,relogio=dict(y=-.42,x=.05),botao=FORA,varal=FORA,caneca=FORA,telefone=dict(x=.14),colirio=dict(visivel=lambda t:not .56<=t<1.92)),
        atores=[Ator('cygana',pos=(-1.22,4.95),y=.22,fecha=lambda t:fecha10(t),ponta=[(0,-6.),(1.28,-6.),(1.36,14.),(1.75,-6.)],gira=lambda t:round(4+3*onda(t,2.4,1.,.1),1) if t<1.28 or t>1.75 else 0.,pulo=lambda t:round(-2-1.6*onda(t,2.4,1.,.1))+(6 if 1.28<=t<1.45 else 0),pes=False,maos=False),
                Ator('cygana',nome='mao',pos=(-1.46,4.20),y=.53,corpo=False,pes=False,sombra=False,maos=lambda t:maos10(t))],
        sobre=Sobre(lambda t:gota(t-1.0,30.,.3),(94,186),visivel=lambda t:1.0<=t<1.33),textos=Texto('SÁBADO',90,40,'g',fundo='#111219',entra='corta'),legenda=False,chave=1.1)
# 11 · a chamada, na mão de alguém: o vendedor acena de dentro dos cocos, o outro fala, toma o coco dele e mais um cai
v.plano('cs_monte',falas=[F(9)],dur=2.2,entra=('pisca',PISCA),camera=dict(z=1.6,x=lambda t:-.50+.012*onda(t,1.7)+.008*onda(t,.7,1.,.3),y=lambda t:1.0+.012*onda(t,1.1,1.,.2),hz=196),estado=praia_(**SEM,visor=FORA,placa=FORA),
        atores=[no_monte(-.80,3.5,monte=1,expressao=[(0,'cansado'),(-.58,'surpreso')]),Ator('apressado',pos=(-.55,6.55),y=alto_do_monte(3)-.45,assento=.45,acao=('sentado_coco',2.45),vista='frente',escuros=True,sombra=False,expressao='feliz')],
        soltos=solto('coco',pos=[(0,(-.82,2.9,3.46)),(-.95,(-.82,2.9,3.46)),(-.58,(-.80,1.07,3.46),'entra'),(-.38,(-1.02,1.24,3.42),'sai'),(-.05,(-1.30,.35,3.40),'entra')],visivel=[(0,False),(-.95,True)],giro=40.,tomba=lambda t:-240.*t,sombra=False),
        sobre=chamada('VENDEDOR'),textos=Texto('DOMINGO',62,54,'g',fundo='#111219',entra='corta'),legenda=dict(y=250),chave=1.2)
# 12 · o patinho: nada se mexe, só o anel fecha em volta dele
v.plano('cs_noite',falas=[F(10)],dur=1.9,camera=dict(z=3.3,x=-.24,y=1.2,hz=150),estado=lisa(hora=5.,relogio=FORA,colirio=FORA),
        close=Close('cygana',y=222,perto=1.2,fecha=.40,tilt=-.8,ponta=14,furo=[(0,1.34),(.3,1.34),(-.25,1.14)],grosso=[(0,1.14),(.3,1.14),(-.25,1.08)],fundo=0,reflexo=('patinho',1.)),legenda=dict(y=249),chave=1.2,parado_ok=True)
# 13 · a confissão: os óculos descem, o sorriso murcha, e o pato sobe para o abraço
v.plano('praia',falas=[F(11)],dur=2.2,camera=dict(z=2.2,x=-.1,y=1.35,hz=160),estado=praia_(**SEM,nuvens=FORA),
        close=Close('apressado',y=lambda t:198+round(.7*onda(t,.9)),x=lambda t:84+round(.8*onda(t,1.3)),expressao=[(0,'feliz'),(na(11,1),'surpreso'),(na(11,3),'culpado')],olhar=[(0,(0,0)),(-.75,(0,0)),(-.6,(1,1)),(-.2,(1,1))],cabeca=[(0,(0,0)),(.3,(0,1)),(-.7,(0,1)),(-.5,(0,3))],
            extras=dict(escuros=[(0,0.),(.12,0.),(.5,1.)]),mao=dict(pose='segura',objeto='pato',sobe=[(0,0),(-1.35,0),(-.9,1)])),legenda=dict(y=50),chave=1.5)
# 14 · a ficha cai: uma piscada lenta e só o anel desce. Corta com ele descendo
v.plano('cs_noite',dur=1.4,camera=dict(z=3.3,x=-.24,y=1.2,hz=150),estado=lisa(hora=5.,relogio=FORA,colirio=FORA),
        close=Close('cygana',y=168,perto=1.05,fundo=0,pes=True,fecha=[(0,.18),(.25,.18),(.5,1.),(.62,1.),(.85,0.)],olhar=[(0,(0,0)),(.95,(0,0)),(-.01,(0,1.6),'entra')]),legenda=False,chave=1.25,parado_ok=True)
# 15 · na sola
@ambiente('cs_pe')
def _(): return estudio_cygana('noite',poeira=False)
PE15=[(0,0.),(.30,0.),(.50,6.),(.62,6.5),(.95,25.),(1.05,23.),(1.2,24.)]      # altura do pé: descola, prende um instante, sobe e balança
alto15=curva(PE15)
v.plano('cs_pe',dur=1.7,camera=dict(z=2.72,x=-.02,y=.78,hz=30),estado={'vida':VIDA,'relogio':FORA,'janela':FORA,'planta_janela':FORA},
        atores=Ator('cygana',pos=(-.18,3.75),corpo=False,maos=False,sombra=False,camera=8,pes=lambda t:[dict(p=(-9,0,0)),dict(p=(9,alto15(t),0),bico=-14*min(1.,alto15(t)/12.))]),
        soltos=solto_de_perto('chiclete',(.02,0,3.70),h=lambda t:1.2*alto15(t)+3.),legenda=False,chave=1.1)
# 16 · dois dias, uma vírgula: uma piscada longa na pausa, a vírgula sobe um palmo, e ele olha para quem assiste
def _m16(y): return tuple(dict(p=(l*19,62+y,20),ang=-60*l,gira=180,pose='segura') for l in (-1,1))
M16,M16b=_m16(0.),_m16(4.); sobe16=float(na(12,2,-.12)[len(F(12)):])
v.plano('cs_amanhecer',falas=[F(12)],dur=2.7,camera=dict(z=1.15,x=-.90,y=.9,hz=194,cx=128),estado=sala_(hora=6.1,planta_janela=FORA,frasco1=FORA,frasco2=FORA,frasco3=FORA,planta=FORA,botao=FORA,mesa=FORA,teclado=FORA,telefone=FORA,caneca=FORA,caderno=FORA),
        atores=Ator('cygana',pos=(-1.30,3.6),acao='parado',fecha=[(0,.5),(na(12,1,.35),.5),(na(12,1,.5),1.),(na(12,1,.62),1.),(na(12,2,-.05),.5)],ponta=-10,olhar=[(0,(-.1,-.6)),(-.42,(-.1,-.6)),(-.3,(0.,.05))],pulo=[(0,-2.),(1.,-3.)],
                    acessorio=lambda t:dict(nome='virgula',dy=36+valor([(sobe16+.12,0.),(sobe16+.36,4.)],t,_Seg)-(2. if t<1. else 3.)+2.),maos=[(0,M16),(na(12,2,-.12),M16),(na(12,2,.12),M16b)]),legenda=dict(y=250),chave=1.8)
# 17 · o encaixe: as mãos sobem com ela, encaixam, a linha acende e elas se abrem
C17=dict(CAMERAS['sala_detalhe'][1]); V17=_na_frente(C17,1.50,-.02)
s17=curva([(0,-36.),(.05,-36.),(.42,24.),(.52,22.5),(.72,22.5),(.98,-1.),(1.08,0.)]); a17=curva([(0,0.),(.72,0.),(.90,1.),(1.1,.85)])      # sobe até o buraco, encosta, e só então as mãos se abrem e recuam
def maos17(t): a=a17(t); y=s17(t)+(0 if t<1.08 else round(onda(t-1.08,1.4)*.9,1)); g=1.-a; pose='aberta' if a>.4 else 'segura'; return [dict(p=(-31+12*g,8+y+2*g,0),ang=62,gira=180,pose=pose),dict(p=(36-12*g,8+y+2*g,0),ang=-62,gira=180,pose=pose)]
def virg17(t): return [dict(nome='virgula' if t<.55 else 'virgula_media' if t<.63 else 'virgula_pequena',dy=round(s17(t)-18.,1),dx=2.6)] if t<.70 else []
v.plano('cs_amanhecer',dur=1.8,camera=C17,estado=sala_(botao=FORA,virgula=[(0,0.),(.7,0.),(.71,1.)],conserto=[(.7,0.),(-.01,1.)]),
        atores=Ator('cygana',nome='maos',entra_em_cena=True,pos=V17,y=linha_y(LINHA)-.75,corpo=False,pes=False,sombra=False,acessorio=lambda t:virg17(t),maos=lambda t:maos17(t)),legenda=False,chave=1.2)
# 18 · sexta seguinte: a câmera chega de lado; os pés batem na água sozinhos; o coco é oferecido e fica no ar
NA_BOIA=dict(acao='boiar',maos=[None,None],acessorio=['pato','oculos'])
def chuta(t):
    """Os pés longe, um de cada vez; o bico cai na água junto com o respingo, a cada meio segundo."""
    L=[]
    for i in (0,1): u=((t+.5*i)%1.); h=float(np.interp(u,(0.,.12,.45,.80,1.),(0.,-1.,1.,11.,0.))); L.append(dict(p=((-10,10)[i],h-1.,0),bico=-14+1.6*h))
    return L
PES=lambda **k:Ator('cygana',nome='pes',pos=(-.42,7.4),y=-.02,escala=2.5,corpo=False,maos=False,sombra=False,pes=lambda t:chuta(t),**k)
v.plano('cs_tardinha',dur=2.3,camera=dict(z=.1,x=[(0,-.34),(1.2,-.09,'sai')],y=1.75,hz=150),estado=praia_(mare=1.7,isopor=FORA,placa=dict(texto='LEVE 1|GANHE 99',x=-.48,z=-.16),visor=dict(x=-.4)),entra=('fusao',.4),
        atores=[Ator('cygana',pos=(-.62,3.6),**NA_BOIA),PES(),Ator('vendedor_coco',pos=(.78,4.1),acao=[(0,'parado'),(.55,'estender_coco')],objeto='coco_canudo',vista='lado',expressao=[(0,'feliz'),(-.45,'surpreso')])],
        soltos=Solto(respingo,(-.42,0,7.0),escala=1.5,sombra=False),textos=Texto('SEXTA|SEGUINTE',90,54,'g',fundo='#111219',entra='corta'),legenda=False,chave=1.25)
# 19 · cadê: o vendedor espera, olha de um lado, do outro, e só então espia embaixo da boia
v.plano('cs_tardinha',falas=[F(13)],dur=2.1,camera=dict(z=.75,x=-.14,y=.85,hz=170),estado=praia_(mare=1.7,placa=dict(texto='LEVE 1|GANHE 99',x=-.70,z=-.16),visor=dict(x=-.62)),
        atores=[Ator('cygana',pos=(-.52,3.7),**NA_BOIA),Ator('vendedor_coco',pos=(.72,4.0),acao=[(0,('estender_coco',1.)),(.17,'procurar_canudo'),(na(13,1,.10),'olhar_embaixo')],objeto='coco_canudo',vista='lado',olhar=[(0,(0,0)),(.15,(-1,0)),(.4,(1,0)),(.62,(-1,1))],expressao=[(0,'surpreso'),(na(13,1),'desconfiado')])],legenda=dict(y=250),chave=1.3)
# 20 · em paz: a lente sobe um pouco, ele responde e a pálpebra pesa de gosto
v.plano('cs_tardinha',falas=[F(14)],dur=1.9,camera=dict(z=2.6,x=-.30,y=.9,hz=150),estado=praia_(mare=1.7,guarda_sol=FORA),
        close=Close('cygana',y=lambda t:212+round(1.6*onda(t,3.2)),perto=.95,fecha=[(0,.5),(-.55,.5),(-.25,.66)],gira=lambda t:round(1.5*onda(t,3.2,1.,.15),1),fundo=0,acessorio=lambda t:['pato',dict(nome='oculos',dy=round(9*min(1.,max(0.,(t-.15)/.35)),1))]),legenda=dict(y=250),chave=1.1)
# 21 · as mãos ficaram: ele chega na ponta dos pés; uma delas sai do escuro e agarra o dedo no contato, a outra faz «não, não»
x21=curva([(0,-40.),(.80,-40.),(1.0,1.5,'entra'),(1.08,0.)]); n21=curva([(0,-46.),(1.30,-46.),(1.55,2.),(1.65,0.)])      # as duas saem do escuro, pela esquerda
def maos21(t):
    pux=0. if t<1.1 else .7*(1 if int(t*12)%2 else -1)*(1 if (t-1.0)%.8<.4 else 0); w=onda(t-1.6,.5) if t>1.6 else 0.
    return [dict(p=(2.5+pux*.4+x21(t),63,0),ang=84,gira=180,pose='aberta' if t<.98 else 'segura'),dict(p=(12-3*w+n21(t),80,0),ang=18*w,gira=10,pose='aviso')]
v.plano('cs_apagada',falas=[F(15)],dur=3.1,antes=1.15,folga=.35,camera=dict(z=[(0,1.7),(1.,1.95)],x=.84,y=1.35,hz=156),estado=sala_(hora=2.4),
        atores=[Ator('apressado',pos=[(0,(1.7,3.82)),(1.0,APRES)],anda='ponta_dos_pes',entra_em_cena=True,acao=[(0,'ponta_dos_pes'),(1.0,'dedo_preso')],vista='lado',expressao=[(0,'neutro'),(1.0,'surpreso')],olhar=[(0,(0,0)),(1.6,(0,0)),(1.75,(-1,-1))]),
                Ator('cygana',nome='maos',pos=(.50,3.74),luz=(1.,.92,.92),corpo=False,pes=False,sombra=False,visivel=lambda t:t>.76,maos=lambda t:maos21(t))],legenda=dict(y=250),chave=2.)
# 22 · chega de adivinhações: o avião passa e a faixa abre; o vendedor desiste e toma o coco; o olho fecha sem pressa e a tela fecha com ele, e fica
abre22=curva([(0,1.3),(2.55,1.3),(3.0,0.)],'suave')
v.plano('cs_tardinha',dur=4.,camera=dict(z=-.9,hz=222,y=.95,x=-.04),estado=praia_(mare=1.7,placa=FORA,visor=FORA),sobre=[aviao_alto(112,-.4,1.6),Sobre(palpebras(lambda t:abre22(t)).fazer,(90,160),visivel=lambda t:t>=2.5)],
        atores=[Ator('cygana',pos=(-.62,3.6),**{**NA_BOIA,'fecha':[(0,.42),(1.7,.42),(2.2,.66),(2.45,1.)],'olhar':[(0,(-.3,0.)),(.3,(-.3,0.)),(.6,(.1,-.7)),(1.7,(.1,-.7)),(2.1,(-.2,0.))]}),Ator('vendedor_coco',pos=(.70,4.1),acao=[(0,'procurar_canudo'),(1.,'tomar_coco')],vista='lado',expressao=[(0,'desconfiado'),(1.,'neutro'),(1.6,'feliz')])],legenda=False,chave=2.2)
v.monta()
for p_ in v.planos:
    if p_.estado.get('vida')==VIDA: p_.estado={**p_.estado,'vida':lambda t,i=round(p_.ini,4):i+t}
    for a_ in [*p_.atores,*p_.close]:
        if a_.quem=='cygana': a_.extra.setdefault('piscar',False)      # o olho só pisca quando a história manda: «você não pisca?»
        for k_,x_ in a_.extra.items():
            if isinstance(x_,str) and x_[:1]=='@': a_.extra[k_]=p_.quando(x_[1:])      # um segundo que só se conhece com a fala no lugar
if __name__=='__main__': v.main()
