"""Uma casa muito clara, de noite: a entrada vista da rua, a sala e o quarto pronto. Os móveis estão em acervo/objetos/casa_clara.py.

Os três são SalaSombra: aceitam Projeta, de acervo/objetos/sombra_com_forma.py. Têm câmera própria na horizontal.
    v.plano('casa_clara_entrada',estado=dict(painel=dict(texto='BOM DIA'),folha=dict(giro=[(.9,0.,'suave'),(1.95,-68.)])))"""
import numpy as np
from salas import *
from acervo.objetos.mobilia import sofa
from acervo.objetos.sombra_com_forma import SalaSombra
from acervo.objetos import casa_clara as cc
from acervo.objetos.casa_clara import rodape,tabuas,placas,almofada
FICHAS=[
 {'id':'casa_clara_entrada','nome':'casa clara, a entrada','resumo':'fachada branca acesa numa rua de casas iguais, de noite; porta que abre e painel','canal':'livre'},
 {'id':'casa_clara_sala','nome':'casa clara, a sala','resumo':'sala toda clara, com teto aceso, sofá, planta, quadro e uma porta ao fundo','canal':'livre'},
 {'id':'casa_clara_quarto','nome':'casa clara, o quarto','resumo':'quarto pronto visto da porta: cama feita, mesinha, tapete e chinelos','canal':'livre'},
]
PAINEL=(-.52,1.42)      # x do meio e altura do pé do painel, na fachada
CHINELOS=(-.10,3.42)
@ambiente('casa_clara_sala')
def _():
    """Teto que acende por igual, tudo claro e arredondado, nenhum canto escuro."""
    S=SalaSombra(cx=90,horiz=150,limpa=True); S.deitada=dict(cx=240,hz=92,f=300,z=.3); S.amb,S.forca=.70,.14; cc.cores()
    S.comodo(esq=-3.1,dir=2.9,fundo=5.4,teto=2.7,frente=-2.6,mat='casa_parede',mat_piso='casa_piso',mat_teto='casa_luz',tex_esq=rodape,tex_fundo=rodape,tex_dir=rodape,tex_piso=tabuas,tex_teto=placas)
    sofa(S,-1.75,4.85,0,w=1.9,mat='casa_menta'); S.caixa(-2.25,.45,4.72,.36,.32,.13,'casa_pessego',.04,incl=-14)
    with S.nome('porta_fundo'): S.caixa(1.75,0,5.36,1.25,2.12,.05,'casa_luz',tex=almofada); S.caixa(1.24,.92,5.32,.03,.28,.02,'casa_menta',-.2); S.caixa(1.75,2.14,5.35,1.4,.06,.08,'casa_menta')
    cc.quadro_claro(S,.18,1.15,5.38,.62)
    planta(S,.62,4.95,alt=1.15,mat='casa_menta',pote='casa_pessego',r=.15,h=.28,folhas=13,larg=.62)
    return S
@ambiente('casa_clara_entrada')
def _():
    """Céu preto e fachada branca. A porta gira para dentro; o painel fica embutido ao lado dela, para continuar legível com a porta aberta.
    estado: painel dict(texto='BOM DIA|VIZINHANÇA'); folha dict(giro=0..-84)."""
    S=SalaSombra(cx=90,horiz=150,limpa=True); S.deitada=dict(cx=240,hz=112,f=300,z=0.,y=1.35); S.amb,S.forca=.70,.14; cc.cores(); rampa('casa_noite','#08070D','#0D0B14','#120F1B','#171322','#1D182A','#241E33')
    def fachada(q):
        rodape(q); f=q.face!='topo'; q.pinta(f&(q.y>2.62),'casa_menta'); q.pinta(f&(q.y>2.62)&(q.y<2.62+q.fv),nivel=-1); q.pinta(f&(q.y>2.76),'casa_noite',soma=-.4); q.pinta(f&(q.y<2.62)&(np.abs(np.mod(q.x+2.2-.78,4.4))<.03),nivel=-1); estrelas(q)
    def calcada(q):
        f=q.face=='topo'; rua=q.z<.55; q.pinta(f&~rua&(q.grade(q.x+.3,q.fu,1.1)|q.grade(q.z+.2,q.fv,1.1)),nivel=-1); q.pinta(f&rua,'casa_parede',soma=-.13); q.pinta(f&(q.z<.70)&(q.z>.55),'casa_menta',nivel=3); q.pinta(f&(q.z<.55)&(q.z>.49),nivel=-2)
        q.pinta(f&(np.abs(q.z+3.1)<.07)&(np.mod(q.x,2.4)<1.4),'casa_luz',soma=.05)      # a faixa da pista
    def ceu(q): q.pinta(q.u>-9,'casa_noite')
    def estrelas(q):      # poucas, para o preto acima das casas ser céu e não teto
        i,j=np.floor((q.x+q.z)/.05).astype(int),np.floor(q.y/.05).astype(int); q.pinta((q.face!='topo')&(q.y>2.95)&(np.modf(np.abs(np.sin(i*12.9898+j*78.233)*43758.5453))[0]>.994),cor=('casa_luz',3))
    S.comodo(esq=-13.,dir=13.,fundo=3.4,teto=6.,frente=-12.,vaos_fundo=[(.28,0.,1.28,2.14)],mat='casa_parede',mat_piso='casa_luz',mat_teto='casa_noite',tex_fundo=fachada,tex_piso=calcada,tex_teto=ceu)
    for x,l in((.24,.07),(1.32,.07)): S.caixa(x,0,3.38,l,2.2,.10,'casa_menta')
    S.caixa(.78,2.14,3.38,1.15,.07,.10,'casa_menta'); cc.capacho(S,.78,3.05)
    # um pedaço da sala, atrás da porta: parede, sofá, piso
    S.caixa(.8,0,6.4,4.6,2.7,.05,'casa_parede',.06,sombra=False,tex=rodape); S.caixa(.8,-.02,4.98,4.6,.02,2.75,'casa_piso',sombra=False,tex=tabuas); S.caixa(.8,2.6,4.98,4.6,.04,2.75,'casa_luz',.1,sombra=False)
    S.caixa(-1.4,0,5.,.05,2.7,2.7,'casa_parede',sombra=False); S.caixa(3.,0,5.,.05,2.7,2.7,'casa_parede',sombra=False); sofa(S,1.9,5.8,0,w=1.7,mat='casa_menta')
    for a in(-3,-2,-1,1,2,3):      # as casas vizinhas, iguais: a mesma porta e o mesmo painel a cada 4,4 m, e a junta entre uma e outra
        x=.78+4.4*a; S.caixa(x,0,3.38,.98,2.12,.05,'casa_luz',sombra=False,tex=almofada); [S.caixa(x+b*.54,0,3.37,.07,2.2,.08,'casa_menta',sombra=False) for b in(-1,1)]; S.caixa(x,2.14,3.37,1.15,.07,.08,'casa_menta',sombra=False)
        S.caixa(x-1.30,PAINEL[1],3.38,1.12,.62,.05,'casa_menta',sombra=False,tex=lambda q:q.pinta((q.face=='frente')&q.ret(.035,.035,q.w-.035,q.h-.035),'casa_luz',nivel=5)); cc.capacho(S,x,3.05,sombra=False)
    cc.porta_que_gira(S,.78,3.46); cc.painel_de_porta(S,PAINEL[0],PAINEL[1],3.38,'BOM DIA')
    return S
@ambiente('casa_clara_quarto')
def _():
    """Visto do corredor: cama feita, mesinha, nada usado. Os chinelos esperam no pé da cama (CHINELOS); estado: chinelos dict(visivel=False)."""
    S=SalaSombra(cx=90,horiz=150,limpa=True); S.deitada=dict(cx=240,hz=100,f=300,z=0.,y=1.35); S.amb,S.forca=.70,.14; cc.cores()
    S.comodo(esq=-2.0,dir=2.2,fundo=5.2,teto=2.7,frente=-3.,mat='casa_parede',mat_piso='casa_piso',mat_teto='casa_luz',tex_esq=rodape,tex_fundo=rodape,tex_dir=rodape,tex_piso=tabuas,tex_teto=placas)
    # o batente por onde se olha
    for a in(-1,1): S.caixa(a*1.62,0,1.7,1.16,2.7,.10,'casa_parede',sombra=False,tex=rodape); S.caixa(a*1.03,0,1.64,.07,2.16,.14,'casa_menta',sombra=False)
    S.caixa(0,2.2,1.7,2.1,.5,.10,'casa_parede',sombra=False); S.caixa(0,2.13,1.64,2.13,.07,.14,'casa_menta',sombra=False)
    cc.cama_feita(S,.55,4.35); cc.mesinha_abajur(S,-1.35,4.75); cc.quadro_claro(S,-.35,1.35,5.17,.4); cc.tapete_debruado(S,-.10,3.42); cc.par_de_chinelos(S,*CHINELOS)
    return S
