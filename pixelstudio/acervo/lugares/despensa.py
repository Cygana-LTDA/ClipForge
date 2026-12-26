"""Despensa pequena e fechada, acesa só por uma lanterna no chão: uma porta branca de correr de um lado, uma estante de potes do outro. É uma SalaSombra, boa para teatro de sombras.

A lanterna aponta para a porta, que serve de tela. Junte sempre o facho dela: v.plano('despensa', focos=[facho()], ...). Os móveis estão em acervo/objetos/despensa.py e lanterna_de_pilha.py.
Dois lados: de fábrica a câmera olha para a porta, com a estante atrás dela (tire-a com PARA_A_PORTA); com camera=PARA_A_ESTANTE e estado=SEM_PORTA ela olha para a estante."""
from salas import *
from acervo.objetos.sombra_com_forma import SalaSombra
from acervo.objetos import casa_clara as cc,despensa as dp
from acervo.objetos.lanterna_de_pilha import lanterna_de_pilha,VIDRO_Y
FICHAS=[
 {'id':'despensa','resumo':'despensa fechada, acesa só por uma lanterna: porta de correr e estante de potes','canal':'livre','exemplo':{'estado':{'prateleiras':{'visivel':False},'porta':{'x':1.1}}}},
]
LANTERNA=(0.,.35,1.35); PORTA=3.0; ZP=-.14      # o vidro da lanterna, o z da porta e o do meio das prateleiras
_SOME=dict(visivel=False)
PARA_A_PORTA=dict(prateleiras=_SOME,rebatida=dict(luz=0),corredor=_SOME)
SEM_PORTA=dict(porta=_SOME,batente=_SOME,parede_fundo=_SOME,corredor=_SOME,lanterna=_SOME,lata=_SOME)
PARA_A_ESTANTE=dict(giro=180,z=2.2,y=1.05,f=300,hz=120,x=0.)
def facho(ang=31.,forca=.62):
    """O círculo de luz da lanterna na porta, para focos= do plano."""
    return dict(p=LANTERNA,alvo=(0.,.98,PORTA),ang=ang,forca=forca,raio=6.)
@ambiente('despensa')
def _():
    """estado: porta dict(x=0..1.9) corre para o lado e mostra o corredor claro; prateleiras, porta, lanterna, lata, corredor dict(visivel=False); lanterna dict(giro=180); rebatida dict(luz=0..1), a luz que volta da porta."""
    S=SalaSombra(cx=90,horiz=150,limpa=True); S.deitada=dict(x=0,y=.95,z=0,f=335,cx=240,hz=105); S.amb,S.forca=.07,.03; dp.cores()
    def escuro(q): q.pinta(q.u>-9,soma=-.46)
    def chao(q): q.pinta(q.u>-9,soma=-.12)
    S.comodo(esq=-1.35,dir=1.35,fundo=PORTA+.06,teto=2.5,frente=-1.2,vaos_fundo=[(-.96,0.,.96,2.22)],mat='desp_parede',mat_piso='desp_parede',mat_teto='desp_parede',tex_esq=escuro,tex_dir=escuro,tex_teto=escuro,tex_piso=chao)
    dp.porta_de_correr(S,0,PORTA)
    with S.nome('batente'): S.caixa(0,2.23,PORTA-.0,2.1,.07,.12,'desp_prat',.02)
    dp.estante_de_potes(S,0,ZP,vira=True)
    dp.lata_de_mantimento(S,0,LANTERNA[2]-.10,LANTERNA[1]-VIDRO_Y)
    with S.nome('lanterna',pivo=(LANTERNA[0],0,LANTERNA[2]-.10)): lanterna_de_pilha(S,LANTERNA[0],LANTERNA[2],LANTERNA[1]-VIDRO_Y)
    # o corredor claro, do outro lado da porta: só aparece quando ela corre. As cores e o rodapé são os da casa clara
    cc.cores(); K=.72
    with S.nome('corredor'):
        S.caixa(0,-.02,3.95,5.,.02,1.72,'casa_piso',K,sombra=False,tex=cc.tabuas); S.caixa(0,2.6,3.95,5.,.04,1.72,'casa_luz',K+.1,sombra=False); S.caixa(0,0,4.84,5.,2.6,.05,'casa_parede',K+.04,sombra=False,tex=cc.rodape)
        S.caixa(-.52,1.18,4.80,.46,.40,.03,'casa_menta',K,sombra=False,tex=lambda q:q.pinta((q.face=='frente')&q.ret(.04,.04,q.w-.04,q.h-.04),'casa_pessego'))
    S.lampada(LANTERNA[0],LANTERNA[1]+.35,LANTERNA[2],.26,3.6)
    with S.nome('rebatida'): S.lampada(0,1.05,2.9,.80,5.6)          # a luz que volta da porta branca e alcança as prateleiras
    return S
