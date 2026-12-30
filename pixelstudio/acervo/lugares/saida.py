"""Escritório da saída: pé-direito alto, escada em dois lances até a porta da rua e o telefone vermelho embaixo.
    estado=dict(filas=4..0)      quantas fileiras de luz estão acesas, do alto da escada para baixo; a tecla de cada uma acompanha
    'telefone' (mexe tudo), 'monofone' (visivel, y, tomba), 'botao_viva' e 'luz_toque' (aceso=1), 'folhinha' (mes=, dia=), 'caixa_natal'
    LUGAR = onde cabem 11 pessoas na escada; degrau(x, cima) = (altura, z) do degrau; FONE = onde está o telefone.
A noite com a luz do telefone é Efeito('escuro_vermelho'), de acervo/efeitos/luz_vermelha.py."""
from salas import *
from acervo.objetos.moveis_da_saida import *
FICHAS=[
 {'id': 'saida', 'nome': 'saída do escritório', 'resumo': 'escritório de dois andares com escada até a porta da rua e telefone vermelho', 'canal': 'lotus'},
]

@ambiente('saida')
def _():
    S=Sala(cx=90,horiz=190,limpa=True); S.deitada=dict(cx=240,hz=96,f=335); S.amb,S.forca=.30,.46; cores()
    def parede(q):
        a=np.where((q.face=='dir')|(q.face=='esq'),q.z,q.x); f=(q.face!='topo')&(q.face!='base'); q.pinta(f&(q.y<.12),'ul_ferro',soma=.05); q.pinta(f&(np.abs(q.y-.12)<q.fv*.6),nivel=1)
    def tabuas(q):
        f=q.face=='topo'; i=np.floor(q.x/.30).astype(int); j=np.floor((q.z+.37*np.mod(i,3))/1.3).astype(int); s=acaso_v(i,j,4); q.pinta(f&(s>.74),soma=.06); q.pinta(f&(s<.20),soma=-.06); q.pinta(f&(q.grade(q.x,q.fu,.30)|(np.mod(q.z+.37*np.mod(i,3),1.3)<q.fv)),nivel=-1)
    J=[(-2.12,2.42,-1.12,3.42),(.98,4.05,2.12,5.85)]
    S.comodo(esq=ESQ,dir=DIR,fundo=FUNDO,teto=TETO,mat='ul_parede',mat_piso='ul_piso',mat_teto='ul_parede',vaos_fundo=J,tex_fundo=parede,tex_esq=parede,tex_dir=parede,tex_piso=tabuas); S.fecha(frente=-.6,mat='ul_parede',tex_frente=parede)
    for x0,y0,x1,y1 in J:
        for a in (x0,(x0+x1)/2,x1): S.caixa(a,y0,FUNDO+.06,.05,y1-y0,.06,'ul_ferro',.12,sombra=False)
        for b in np.linspace(y0,y1,2+round((y1-y0)/.9)): S.caixa((x0+x1)/2,b-.02,FUNDO+.06,x1-x0,.05,.06,'ul_ferro',.12,sombra=False)
        S.caixa((x0+x1)/2,y0-.06,FUNDO-.05,x1-x0+.14,.06,.14,'ul_degrau',.08,sombra=False)
    S.ceu=cidade(S.cx,190,[(-99,('ul_noite',3)),(60,('ul_noite',3)),(95,('ul_noite',2)),(130,('ul_noite',1))],[('ul_noite',2,52,11),('ul_noite',1,40,9)],janelas=('luz',3))
    escada_dois_lances(S); porta_saida(S); armario_da_escada(S); mesa_do_telefone(S); telefone_vermelho(S); interruptores(S); calendario(S); caixa_de_natal(S,-.72,3.95)
    with S.nome('fila0'):
        for x,y in ((.72,5.45),(1.42,4.95),(2.02,5.55)): pendente(S,x,y,6.0)
    with S.nome('fila1'): fio_de_luzes(S); S.lampada(-.2,3.0,5.9,.16,2.6)
    with S.nome('fila2'):
        for z in (5.0,3.4,1.8): arandela(S,z)
    with S.nome('fila3'): S.lampada(.4,1.9,3.4,.22,2.6); S.lampada(-.9,1.6,4.6,.14,2.4)
    def filas(v):
        """4 = tudo aceso; 0 = tudo apagado. Apaga do alto da escada para baixo; a tecla de cada fileira acompanha."""
        a=[float(np.clip(v-i,0,1)) for i in range(4)][::-1]; return {**{f'fila{i}':dict(luz=a[i]) for i in range(4)},**{f'tecla{i}':dict(aperta=int(a[i]<.5)) for i in range(4)}}
    S.controles['filas']=filas; return S
