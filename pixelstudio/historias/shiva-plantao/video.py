"""Shiva Labs: «Plantão». python video.py planos | folha t0 t1 | quadro t | confere | final"""
import os,sys; AQUI=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQUI,os.path.dirname(os.path.dirname(AQUI))]      # a pasta da história e o estúdio
from estudio import *
import cartelas, fonte, rosto, pecas, ambientes
from functools import lru_cache
from ambientes import BX,BY,BZ,CADEIRAS,ZC
from acervo.objetos.consultorio_de_perto import giro_ventoinha as giro_vent
v=Video('shiva',nome='shiva-historia-v1')
v.estilo={**v.estilo,'_cod':pecas.VERSAO}

LB=dict(y=232)      # legenda sobre o chão, nos planos de corpo
LC=dict(y=214)      # legenda sobre o peito, nos closes
@lru_cache(128)
def figura_pc(ang=0.,y=.55,incl=-14.,z=.35,cx=90,tampa=True,aceso=0):
    """Recorte do computador (img, m) na resolução do vídeo, para ficar na frente de um close."""
    S=sala('so_pc'); S.ativa(); des=S._aplica({'pc_tampa':dict(ang=round(ang,2),visivel=tampa),'pc_vent':dict(ang=round(ang,2)),'pc':dict(aceso=aceso)}); cam=S.cam0.com(x=0,y=y,z=z,incl=incl,cx=cx)
    try: g=S.geometria(cam,True); img=S.compoe(g,[],(),[]); m=np.isfinite(g['prof'])
    finally: des()
    l=np.where(m.any(1))[0]; c=np.where(m.any(0))[0]; q=np.s_[l[0]:l[-1]+1,c[0]:c[-1]+1]; return img[q].copy(),m[q].copy()
# o que muda na sala do laboratório em toda a história
SEM={f'pc_bol{i}':dict(visivel=False) for i in(1,2,3)}; NA_BANDEJA={f'band_bol{i}':dict(visivel=False) for i in(1,2,3)}
LAMP=dict(giro=150,x=-.36)      # a cúpula vira para o lado: não pode tampar o rosto dele
LAB={'notebook':dict(visivel=False),'bandeja':dict(visivel=False),'manta':1.,**NA_BANDEJA}

# 1 · rua ---------------------------------------------------------------------------------------------------------------
V=2.45; 
v.plano('rua',falas=['shiva-f01'],antes=.06,folga=.12,camera=dict(x=[(0,-4.75),(9,-4.75+V*9,'linear')],z=.42,y=.80,hz=154),legenda=dict(y=252),
    atores=[Ator('mae',pos=[(0,(-4.52,3.3)),(9,(-4.52+V*9,3.3))],acao='correr',vista='lado',espelho=True,expressao='preocupado',objeto='cobertor',itens='sem_fio'),
            Ator('crianca',pos=[(0,(-5.38,3.62)),(9,(-5.38+V*9,3.62))],acao='correr',vista='lado',espelho=True,expressao='preocupado'),
            Ator('florista',pos=[(0,(-3.0,4.75)),(9,(-12.,4.75))],nome='passa1'),Ator('zelador',pos=[(0,(1.1,4.6)),(9,(-7,4.6))],nome='passa2')],
    efeitos=[Efeito('guarda_chuva',quem='passa1',cor='coral'),Efeito('guarda_chuva',quem='passa2',cor='petroleo'),Efeito('tomada',quem='mae',vx=V,fase=.13,tam=1.25),Efeito('chuva',forca=1.)])
v.plano('rua',dur=.75,camera=dict(x=4.25,z=.5,y=1.1,hz=190),legenda=LB,
    atores=[Ator('mae',pos=[(0,(3.30,3.15)),(.92,(4.95,5.15))],acao='correr',vista='3q_costas',espelho=True,objeto='cobertor'),Ator('crianca',pos=[(0,(2.80,2.95)),(.92,(4.35,4.75))],acao='correr',vista='3q_costas',espelho=True)],
    estado={'entrada':[(.45,0),(.92,.8)]},efeitos=[Efeito('chuva',forca=1.)])
# 2 · a porta se abre, vista de dentro ------------------------------------------------------------------------------------------
v.plano('recepcao',dur=1.08,camera=dict(giro=180,x=.36,y=1.40,z=[(0,4.55),(1.2,4.85,'sai')],hz=150),
    atores=[Ator('mae',pos=[(0,(.28,-1.7)),(1.17,(.18,1.0))],acao='correr',vista='frente',expressao='preocupado',objeto='cobertor'),Ator('crianca',pos=[(0,(.62,-2.6)),(1.17,(.50,.1))],acao='correr',vista='frente',expressao='preocupado'),
            Ator('shiva',pos=(1.00,2.45),acao=[(0,'em_pe'),(.25,'susto'),(.95,'em_pe')],vista=[(0,'lado'),(.33,'3q_costas'),(.75,'costas')],espelho=True,expressao=[(0,'neutro'),(.25,'surpreso')])],
    estado={'entrada':[(0,.1),(.25,1.,'sai')]},efeitos=[Efeito('vento',ini=.1,dir=-1,n=12),Efeito('chuva',forca=.8,so_fora=True)])
# 3 · a bancada ---------------------------------------------------------------------------------------------------------------
v.plano('lab',falas=['shiva-f02'],antes=.33,folga=.04,camera=dict(x=[(0,-.42),(1.5,-.12,'suave')],z=.62,y=1.45,cx=90,hz=132),legenda=LB,
    estado={**LAB,'leito':dict(visivel=False),'fio':dict(visivel=False),'bandeja_metal':dict(visivel=False),'notebook':dict(x=[(.10,0),(.42,-.46,'sai')],giro=[(.10,0),(.42,24,'sai')]),'luminaria':dict(giro=[(.75,210),(1.1,150,'mola')],x=-.36),'luz':[(0,.86),(1.0,.86),(1.08,1.)]},
    atores=[Ator('shiva',pos=(-.72,4.1),acao=[(0,'varrer'),(.62,'apontar'),(1.15,'lupa_mao'),(1.95,'em_pe')],para='lado',expressao='confiante',lupa=[(0,'alta'),(1.48,'baixa')],olhar=[(0,(0,1)),(.6,(1,0))]),
            Ator('mae',pos=[(0,(1.55,3.7)),(1.2,(.42,3.45))],vista='lado',espelho=False,expressao='preocupado',objeto='cobertor',acao=[(0,'andar'),(1.2,'estender')]),
            Ator('crianca',pos=[(0,(2.3,4.1)),(1.5,(.95,4.05))],vista='lado',espelho=False,expressao='preocupado')])
# 4 · o cobertor se abre, e o silêncio ------------------------------------------------------------------------------------------
v.plano('lab',dur=1.17,camera=dict(x=-.62,z=[(0,2.30),(1.3,2.48,'suave')],y=2.35,incl=-52,cx=90),estado={**LAB,'manta':[(.10,0),(.88,1.,'linear')]},
    sobre=[Sobre(lambda t:pecas.mao_borda(1.4,vira=True)[:2],pos=[(0,(128,206)),(.12,(128,206)),(.42,(140,262,)),(.60,(210,330))]),Sobre(lambda t:pecas.mao_borda(1.4)[:2],pos=[(0,(52,206)),(.12,(52,206)),(.42,(40,262)),(.60,(-40,330))])])
v.plano('lab',dur=1.33,parado_ok=True,camera=dict(x=-.70,z=1.15,y=1.25,cx=90,hz=150),estado={**LAB,'luminaria':LAMP},
    atores=[Ator('shiva',pos=(-.72,4.15),acao='em_pe',lupa='baixa',expressao='neutro',olhar=[(0,(0,1)),(.85,(1,0))]),Ator('mae',pos=(.05,4.1),acao='em_pe',expressao='preocupado',olhar=[(0,(-1,1)),(.95,(-1,0))]),Ator('crianca',pos=(-1.36,3.98),acao='em_pe',expressao='preocupado',olhar=[(0,(1,0)),(1.05,(-1,0))])])
# 5 · o ouvido na grade ---------------------------------------------------------------------------------------------------------
def ouvido(t):
    """Ele deitou a orelha na grade: o close de frente girado um quarto de volta (sem perder pixel), com o topo da cabeça para a direita."""
    F=v.tab['shiva-f03']; u=t-.42; b=rosto.busto('shiva',expressao='preocupado',boca=F.boca(u) if 0<=u<F.dur else 0,falando=0<=u<F.dur,piscar=2 if t<.62 else 0,olhar=(0,0) if t<1.2 else (0,-1),t=round(t*12)/12,extras={'lupa':'alta'}); return np.rot90(b['img'],-1),np.rot90(b['m'],-1)
v.plano('lab',falas=['shiva-f03'],antes=.42,folga=.10,camera=dict(x=-.5,z=2.0,y=1.35,cx=90,giro=-4),estado={**LAB,'leito':dict(visivel=False)},legenda=dict(y=238),efeitos=[],
    sobre=[Sobre(lambda t:figura_pc(),pos=(100,214)),Sobre(ouvido,pos=[(0,(18,108)),(.33,(46,141),'sai'),(.42,(46,139))])])
# 6 · os sintomas, e o menino atrás dela -----------------------------------------------------------------------------------------
v.plano('lab',falas=['shiva-f04'],antes=.08,folga=.22,camera=dict(x=.15,z=1.0,y=1.25,hz=135,cx=90,giro=[(0,-16),('shiva-f04+1.5',-16),('shiva-f04+2.2',9)]),estado=LAB,legenda=LB,
    atores=[Ator('mae',pos=(.02,2.72),acao='conta_dedos',bate=.78,expressao='preocupado',olhar=(-1,0)),Ator('crianca',pos=(.92,3.75),acao=[(0,'em_pe'),(2.45,'esconder_mao')],expressao=[(0,'neutro'),(2.2,'surpreso')],olhar=[(0,(-1,0)),(2.45,(1,0))])])
# 7 · o segredo -----------------------------------------------------------------------------------------------------------------
v.plano('lab',dur=1.0,camera=dict(x=.92,z=1.6,y=.95,cx=90,giro=6),estado=LAB,close=Close('crianca',expressao=[(0,'surpreso'),(.30,'culpado')],olhar=[(0,(0,0)),(.30,(1,0)),(.75,(-1,0))]),efeitos=[Efeito('farelo',em=(128,196),ini=.36,cai=64,n=11,larg=9,tam=3,cores=('#552423','#83402E','#C98855')),Efeito('gota','crianca',ini=.8)])
# 8 · a frase da marca -------------------------------------------------------------------------------------------------------------
v.plano('lab',falas=['shiva-f05#0-.68'],antes=.15,camera=dict(x=[(0,.62),(-.01,.50)],z=[(0,.95),(-.01,1.22)],y=1.42,cx=90,hz=132,giro=-17),estado={**LAB,'luminaria':LAMP},legenda=LB,
    atores=[Ator('shiva',pos=(-.74,4.1),acao=[(0,'lupa_mao'),(.65,'mao_no_paciente')],lupa=[(0,'baixa'),(.36,'alta')],expressao='confiante',olhar=(1,0)),Ator('mae',pos=(.40,3.0),acao='em_pe',vista='3q_costas',espelho=False,expressao='preocupado')])
v.plano('lab',falas=['shiva-f05#.68-1'],folga=.35,camera=dict(x=-.3,z=1.7,y=1.5,cx=90,giro=-6),estado=LAB,legenda=LC,close=Close('shiva',expressao='confiante',olhar=(1,0),extras={'lupa':'alta'},**rosto.gesto_close('acenar',ini=.75)))
# 9 · a espera -------------------------------------------------------------------------------------------------------------------
XB=CADEIRAS[1]
v.plano('recepcao',dur=1.25,entra=('iris',.4),camera=dict(x=[(0,-.35),(1.42,-.85)],z=.75,y=1.30,hz=138),estado={'relogio':dict(hora=[(0,4.5),(1.42,7.2,'linear')]),'planta':dict(visivel=False)},
    atores=[Ator('mae',pos=[(0,(.35,4.0)),(1.42,(-1.05,4.0))],expressao='preocupado',acao='andar'),Ator('crianca',pos=(XB,ZC-.03),acao='sentado',expressao='preocupado',olhar=[(0,(1,0)),(1.1,(0,0))])])
v.plano('recepcao',falas=['shiva-f06'],antes=.10,folga=.12,camera=dict(x=-1.12,z=[(0,2.45),(-.01,2.75)],y=.95,hz=112),legenda=LB,estado={'relogio':dict(hora=7.2),'planta':dict(visivel=False)},
    atores=[Ator('mae',pos=(-.93,4.62),acao='em_pe',vista='frente',cabeca_baixa=[(0,0),(.9,1)],expressao='preocupado',olhar=[(0,(0,0)),(.7,(-1,1))]),Ator('crianca',pos=(XB,ZC-.03),acao='puxa_manga',expressao='preocupado',olhar=[(0,(0,1)),(1.2,(1,-1))])])
# 11 · golpe preciso, em três tempos --------------------------------------------------------------------------------------------------
T3=.53; P0=(BX+.42,BY+.52,BZ+.10)
bol=[(BX+a,BY+.13,BZ+b) for a,b in((.001,.055),(.121,.045),(.066,-.065))]; ban=[(BX+.45+a,BY+.05,BZ-.12+b) for a,b in((-.06,-.05),(.045,-.06),(-.055,.055))]
cam=[(0,P0)]; fe=[(0,0.)]; lv=[(0,None)]; est={**LAB,'pc_tampa':dict(visivel=False)}; ef=[]
for i in range(3):
    a=.06+i*T3; cam+=[(a+.14,bol[i],'forte'),(a+.21,bol[i]),(a+.42,ban[i],'forte')]; fe+=[(a+.14,1.,'corta'),(a+.44,0.,'corta')]; lv+=[(a+.16,'bolacha'),(a+.43,None)]; est[f'pc_bol{i+1}']=dict(visivel=[(0,True),(a+.16,False)]); est[f'band_bol{i+1}']=dict(visivel=[(0,False),(a+.43,True)]); ef.append(Efeito('plim',em=ban[i],ini=a+.43,r=11))
cam.append((.06+3*T3+.2,P0,'sai'))
v.plano('lab',dur=1.75,camera=dict(x=-.52,z=[(0,2.62),(.56,2.62),(.60,2.70,'corta'),(1.09,2.70),(1.13,2.78,'corta')],y=1.95,incl=-58,cx=90),estado=est,efeitos=[Efeito('pinca',em=cam,fecha=fe,leva=lv,E=1.6),*ef])
v.plano('lab',dur=.92,camera=dict(x=-.6,z=1.6,y=1.5,cx=90),estado=LAB,close=Close('shiva',x=84,expressao=[(0,'neutro'),(.35,'desconfiado')],sobrancelha=[(0,(0,0)),(.35,(0,-3),'mola')],olhar=(1,0),extras={'lupa':'baixa'}),efeitos=[Efeito('pinca',em=[(0,(140,260)),(.30,(138,128),'sai')],leva='dino',E=1.4,fecha=1.)])
# 12 · o laudo --------------------------------------------------------------------------------------------------------------------
REL={'relogio':dict(hora=7.2),'planta':dict(visivel=False)}; 
v.plano('recepcao',falas=['shiva-f07#0-.32'],antes=.25,camera=dict(x=[(0,.70),(1.2,.45)],z=.55,y=1.35,hz=138),legenda=LB,estado={**REL,'porta':[(0,.15),(.28,1.,'sai'),(1.2,.35)]},
    atores=[Ator('shiva',pos=[(0,(1.16,4.9)),(1.05,(.62,3.45))],acao=[(0,'andar'),(1.05,'segurar')],vista='frente',objeto='bandeja',itens='shiva',lupa='alta',expressao='neutro'),Ator('mae',pos=(-.34,3.95),vista='lado',espelho=True,acao='em_pe',expressao='preocupado')])
v.plano('bandeja',falas=['shiva-f07#.32-1'],folga=.14,camera=dict(y=1.55,z=.12,incl=-46,cx=[(0,104),('shiva-f07+1.75',104),('shiva-f07+2.1',78,'forte')]),legenda=dict(y=238),
    sobre=[Sobre(lambda t:pecas.mao_borda(1.5)[:2],pos=[(0,(2,196)),('shiva-f07+1.75',(2,196)),('shiva-f07+2.1',(-24,196),'forte')])],efeitos=[Efeito('dino',em=(.135,.634,.985),E=1.7,ini='shiva-f07+2.6'),Efeito('pinca',em=[(0,(150,-95)),('shiva-f07+1.75',(150,-95)),('shiva-f07+2.45',(114,130),'sai'),('shiva-f07+2.65',(114,130)),('shiva-f07+2.95',(150,60),'entra')],E=1.888,leva=[(0,'dino'),('shiva-f07+2.6',None)],fecha=[(0,1.),('shiva-f07+2.6',0.,'corta')]),Efeito('plim',em=(.135,.634,.985),ini='shiva-f07+2.6',r=16)])
# 13 · o silêncio -------------------------------------------------------------------------------------------------------------------
v.plano('recepcao',dur=1.62,parado_ok=True,camera=dict(x=[(.45,-.86),(1.5,-1.10)],z=2.35,y=1.05,hz=122),estado=REL,
    atores=[Ator('mae',pos=(-.80,4.55),acao='em_pe',vista='frente',cabeca_vista=[(0,None),(.62,'lado')],expressao=[(0,'surpreso')],olhar=(0,0)),Ator('crianca',pos=(XB,ZC-.03),acao='culpa_sentado',baixa=[(0,0.),(1.0,0.),(1.25,1.)],expressao=[(0,'neutro'),(.9,'preocupado')],olhar=[(0,(0,0)),(.75,(1,0)),(1.05,(0,1))])])
v.plano('recepcao',falas=['shiva-f08'],antes=.15,folga=.12,camera=dict(x=-1.3,z=2.9,y=1.,giro=-4),estado=REL,legenda=LC,close=Close('crianca',expressao='culpado',olhar=[(0,(0,1)),(.3,(1,-1))],cabeca=[(0,(0,3)),(.3,(0,0),'suave')],extras={'capuz':'baixo'}))
# 14 · a lembrança -------------------------------------------------------------------------------------------------------------------
v.plano('quarto',falas=['shiva-f09'],antes=.42,folga=.10,moldura='lembranca',entra=('clarao',.35),camera=dict(x=[(0,.12),(-.01,.30)],z=[(0,.62),(-.01,.98)],y=.42,hz=150),legenda=LB,
    atores=[Ator('crianca_casa',nome='menino',pos=[(0,(-.42,2.55)),(.42,(-.12,2.55))],vista='lado',espelho=True,acao=[(0,'engatinhar'),(.42,'de_quatro')],alcanca=[(.55,0.),(.95,1.),(1.3,1.),(1.6,0.)],expressao='feliz')],soltos=[Solto(lambda t:pecas.bolacha(1.,deitada=.55)[:2],pos=[(.42,(.18,.02,2.50)),(.55,(.18,.02,2.50)),(1.0,(.46,.02,2.62),'suave')],escala=.55,visivel=[(0,False),(.42,True),(1.12,False)])],efeitos=[Efeito('particulas')])
def rosto_na_fresta(t):
    b=rosto.busto('crianca',expressao='feliz',olhar=(0,1) if t<1.1 else (-1,1),piscar=1 if .7<t<.8 else 0,t=round(t*12)/12,extras={'capuz':'baixo'}); return b['img'],b['m']
v.plano('dentro',falas=['shiva-f10'],antes=.10,folga=.15,moldura='lembranca',camera=dict(z=0.,y=1.15,hz=118,cx=[(0,90),(-.01,78)]),legenda=dict(y=238),
    soltos=[Solto(rosto_na_fresta,pos=(-.12,.62,5.6),escala=1.4,sombra=False,ancora=(90,92)),Solto(lambda t:pecas.dino(1.,True)[:2],pos=[(0,(.55,0,5.0)),(.15,(.55,0,5.0)),(.95,(-.02,0,3.75),'suave')],escala=1.9),
            Solto(lambda t:pecas.mao_dedos(1.)[:2],pos=[(0,(1.05,.32,4.9)),(.15,(1.05,.32,4.9)),(.95,(.50,.32,3.70),'suave'),(1.15,(.50,.32,3.70)),(1.6,(1.4,.4,5.2),'suave')],escala=1.7,sombra=False)],efeitos=[Efeito('coracao',em=(-.05,1.05,3.7),ini=1.35)])
# 16 · o orçamento, sem valor -----------------------------------------------------------------------------------------------------------
TRIO=[Ator('mae',pos=(-.42,3.65),vista='lado',espelho=True,acao='em_pe',expressao='neutro',olhar=(0,1)),Ator('crianca',pos=(-.92,4.25),vista='lado',espelho=True,acao='em_pe',expressao='preocupado',olhar=(0,-1))]
v.plano('recepcao',falas=['shiva-f11#0-.46'],antes=.12,camera=dict(x=[(0,.06),(-.01,-.04)],z=[(0,.85),(-.01,1.12)],y=1.30,hz=135),legenda=LB,estado=REL,atores=[Ator('shiva',pos=(.52,3.6),vista='lado',espelho=False,acao='estender',objeto='folha',lupa='alta',expressao='confiante'),*TRIO])
folha_=cartelas.papel('ORÇAMENTO','- Limpar por dentro|- Testar antes de entregar',w=138,cor='#33353F')
v.plano('recepcao',falas=['shiva-f11#.46-.86'],camera=dict(x=.1,z=2.4,y=1.2,incl=-8),estado=REL,legenda=dict(y=226),sobre=[Sobre(lambda t:folha_(t),pos=[(0,(92,150)),(.2,(92,128),'sai')]),Sobre(lambda t:pecas.mao_borda(1.4,vira=True)[:2],pos=[(0,(178,176)),(.2,(178,154),'sai')])],close=[],efeitos=[])
v.plano('recepcao',falas=['shiva-f11#.86-1'],folga=.32,camera=dict(x=-.4,z=2.4,y=1.45,giro=-52),estado=REL,legenda=LC,close=Close('shiva',expressao='confiante',sobrancelha=[(0,(0,0)),(.45,(-2,-2))],olhar=(-1,0),extras={'lupa':'alta'}))
v.plano('recepcao',falas=['shiva-f12'],antes=.22,folga=.15,camera=dict(x=-.3,z=3.2,y=1.45,giro=180),estado=REL,legenda=LC,close=Close('mae',expressao=[(0,'emocionado'),(.22,'feliz')],olhar=(1,0),**rosto.gesto_close('acenar',ini=.25)))
# 18 · respirou --------------------------------------------------------------------------------------------------------------------------
gv=giro_vent(.46)
v.plano('lab',dur=.92,camera=dict(x=-.60,z=[(0,2.42),(1.,2.62)],y=1.72,incl=-38,cx=90),estado={**LAB,**SEM,'pc_tampa':dict(ang=gv),'pc':dict(aceso=[(0,0),(.40,1)]),'bandeja_metal':dict(visivel=False)},efeitos=[Efeito('vento',ini=.72,n=9,y0=40,y1=200,forca=1.3)])
gv2=giro_vent(-.8)
v.plano('lab',falas=['shiva-f13'],antes=.30,folga=.06,camera=dict(x=-.4,z=1.9,y=1.2,cx=90,giro=8),estado=LAB,legenda=dict(y=236),
    close=Close('crianca',y=[(0,168),(.35,160,'mola')],expressao=[(0,'surpreso'),(.36,'feliz')],olhar=(0,1),extras={'capuz':'baixo','vento':[(0,.2),(.3,1.)]}),sobre=[Sobre(lambda t:figura_pc(gv2(t),aceso=1),pos=(92,232))],efeitos=[Efeito('vento',n=6,forca=1.4,y0=30,y1=175)])
v.plano('lab',dur=.83,camera=dict(x=[(0,-.66),(.92,-.60)],z=.95,y=1.35,cx=90,hz=140),estado={**LAB,**SEM,'pc_tampa':dict(ang=gv2),'pc':dict(aceso=1),'luminaria':dict(visivel=False),'bandeja_metal':dict(visivel=False)},
    atores=[Ator('crianca',pos=(BX,3.98),y=.42,acao='abraca_mesa',expressao='feliz',capuz='baixo'),Ator('mae',pos=(.05,4.45),acao='palmas',expressao='feliz',olhar=(-1,0)),Ator('shiva',pos=(-1.42,4.5),acao='cruzar_bracos',lupa='alta',expressao='feliz',olhar=(1,0))],efeitos=[Efeito('coracao',em=(BX+.05,1.95,3.9),ini=.25)])
# 19 · alta ---------------------------------------------------------------------------------------------------------------------------------
v.plano('rua_sol',dur=1.5,camera=dict(x=4.25,z=.5,y=1.1,hz=190),estado={'entrada':[(0,1.),(.9,1.),(1.5,.0)]},legenda=False,
    atores=[Ator('mae',pos=[(0,(4.80,5.1)),(1.6,(3.65,4.25))],acao='andar',vista='frente',expressao='feliz',objeto='computador'),Ator('crianca',pos=[(0,(5.0,5.9)),(1.6,(4.45,4.1))],acao='correr',vista='frente',expressao='feliz',capuz='baixo')],efeitos=[Efeito('sol',x0=190,forca=.08)])
# 20 · a volta --------------------------------------------------------------------------------------------------------------------------------
v.plano('recepcao_sol',falas=['shiva-f14'],antes=.36,folga=.2,camera=dict(x=.25,z=[(0,.95),('shiva-f14+.75',.95),('shiva-f14+1.75',1.30)],y=1.05,hz=[(0,120),('shiva-f14+.75',120),('shiva-f14+1.75',180)]),legenda=dict(y=248),
    atores=[Ator('shiva',pos=(.66,3.45),vista='lado',espelho=False,acao=[(0,'acenar'),(.4,'em_pe'),('shiva-f14+1.35','mao_peito')],lupa='alta',cabeca_baixa=[(0,0),(.5,1)],expressao=[(0,'feliz'),(.7,'surpreso'),('shiva-f14.fim','feliz')]),Ator('crianca',pos=[(0,(-1.10,3.4)),(.62,(.02,3.4))],vista='lado',espelho=True,acao=[(0,'correr'),(.62,'estender')],objeto='bolacha',expressao='feliz',capuz='baixo')])
def bolacha_na_mao(t):
    i=np.zeros((90,150,3),np.float32); m=np.zeros((90,150),bool)
    for d,x,y in((pecas.bolacha(1.9,t>=1.02),40,58),(pecas.mao_dedos(1.35,'fair','black'),52,42)):
        a,b,(ax,ay)=d; x0,y0=int(round(x-ax)),int(round(y-ay)); h,w=b.shape; q=np.s_[max(y0,0):min(y0+h,90),max(x0,0):min(x0+w,150)]; r=np.s_[max(-y0,0):max(-y0,0)+q[0].stop-q[0].start,max(-x0,0):max(-x0,0)+q[1].stop-q[1].start]; i[q]=np.where(b[r][...,None],a[r],i[q]); m[q]|=b[r]
    return i,m
v.plano('recepcao_sol',dur=1.75,camera=dict(x=-.4,z=2.4,y=1.45,giro=-52),legenda=False,
    close=[Close('shiva',y=182,visivel=[(0,True),(.55,False)],expressao='desconfiado',olhar=(1,1),extras={'lupa':'baixa'}),Close('shiva',y=[(0,182),(.62,182),(.70,175,'sai'),(.86,182)],visivel=[(0,False),(.55,True),(1.05,False)],expressao='neutro',olhar=(0,0),extras={'lupa':'alta'}),Close('shiva',y=182,visivel=[(0,False),(1.05,True)],expressao='feliz',olhar=(0,0),extras={'lupa':'alta','farelo':1},**rosto.gesto_close('acenar',ini=1.2))],
    sobre=[Sobre(bolacha_na_mao,pos=[(0,(150,176)),(.55,(150,170)),(.80,(150,176)),(1.0,(126,176),'forte'),(1.12,(126,176)),(1.4,(156,202),'suave')])],efeitos=[Efeito('farelo',em=(92,160),ini=1.05,cai=52,n=12,larg=9)])
def linha_marca(t):
    m=fonte.escreve('CUIDADO DOS DEUSES'); m=m&(np.arange(m.shape[1])[None]<max(1,(t-.35)*260)); return np.zeros((*m.shape,3),np.float32)+np.array([.067,.071,.098],np.float32),m
fim=cartao_final('shiva',dur=1.17); fim.sobre.append(Sobre(linha_marca,pos=(90,196))); v.plano(fim)
if __name__=='__main__': v.main()
