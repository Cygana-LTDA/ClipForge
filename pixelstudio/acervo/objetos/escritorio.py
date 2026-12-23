"""Objetos de escritorio. O lugar em que eles nasceram está em acervo/lugares/escritorio.py."""
import numpy as np
from salas import *
from acervo.objetos.cartaz import documento,FW,FH
FICHAS=[
 {'id': 'papel_impresso', 'resumo': 'folha com desenho nítido a qualquer distância', 'canal': 'livre', 'cores': 'escritorio.cores', 'exemplo': {'sem_imagem': True}},
 {'id': 'copiadora', 'resumo': 'impressora grande que cospe folhas', 'canal': 'livre', 'cores': 'escritorio.cores', 'exemplo': {'args': [0, 3]}},
 {'id': 'mesa_dupla', 'resumo': 'estação de trabalho completa, com biombo e cadeira', 'canal': 'livre', 'cores': 'escritorio.cores', 'exemplo': {'args': [0, 3, 0, 3, 'm']}},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'papel_impresso': {'kw': {'x': 0, 'y': 0.8, 'z': 3, 'frente': True}, 'funcao': {'arte': 'folha'}},
}

FLW=.45; FLH=FLW*FH/FW      # a folha: 45 x 47 cm
def _k(q,m): return float(np.clip(round(FLW/FW/max(float(np.median(q.fu[m])),1e-5)*4)/4,.5,3.5)) if m.any() else 1.
def papel_impresso(S,x,y,z,arte,incl=0,giro=0,frente=False,w=FLW,h=FLH):
    """Folha com arte vetorial: escolhe sozinha a resolução que dá um pixel de desenho por pixel de tela. arte(k, est) -> img."""
    def t(q):
        m=q.face==('frente' if frente else 'topo'); q.pinta(~m,cor=('papel',3))
        if m.any(): q.imagem(m,arte(_k(q,m)*w/FLW if w!=FLW else _k(q,m),q.est))
    if frente: return S.caixa(x,y,z,w,h,.012,'papel',tex=t,sombra=False)
    return S.caixa(x,y,z,w,.006,h,'papel',tex=t,incl=incl,giro=giro,sombra=False)
RAMPA_TRAY=57.
def folha(k,est): return documento(k,est.get('titulo','AVISO'),est.get('semente',0))
def copiadora(S,x,z,giro=0,arte=folha):
    """Impressora grande de escritório: a fenda é a boca, a folha escorrega na rampa da frente. Estados: 'folha_sai' dict(s=0..1) pelo
    controle 'sai'; 'tampa' (aceso) dict(luz); 'imp_luz' dict(luz); 'visor' dict(luz)."""
    W_,D=.70,.62
    with S.em(x,z,0,giro):
        with S.junto(): S.caixa(0,.06,.04,W_,.50,D-.08,'plast',.0,tex=lambda q:[q.pinta((q.face=='frente')&q.moldura(.03,.03+i*.155,q.w-.03,.165+i*.155),nivel=-1) or fx(q,(q.face=='frente')&q.ret(q.w*.38,.115+i*.155,q.w*.62,.135+i*.155),'preto',2) for i in range(3)])
        S.caixa(0,0,.04,W_-.08,.06,D-.16,'preto')
        S.caixa(0,.56,.02,W_,.36,D-.04,'plast',.03,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.07,.20,q.w-.07,.31),'preto',0),fx(q,(q.face=='frente')&q.ret(.07,.30,q.w-.07,.31),*(('luz',4) if q.est.get('boca',0)>.5 else ('preto',1)))))       # a fenda
        S.caixa(0,.92,0,W_+.02,.07,D,'plast',.05)
        with S.nome('fresta'): S.caixa(0,.99,0,W_-.06,.022,D-.05,'luz',tex=lambda q:fx(q,tudo(q),*(('luz',4) if q.est.get('luz',0)>.5 else ('preto',1))),sombra=False)
        with S.nome('tampa',pivo=(0,1.012,D/2-.04)): S.caixa(-.03,1.012,.02,W_-.10,.17,D-.06,'plast',.06,tex=lambda q:q.pinta((q.face=='frente')&(np.abs(q.v-.03)<q.fv*.6),nivel=-1))
        # painel com visor âmbar e dois botões
        with S.nome('visor'): S.caixa(.20,.965,-D/2-.04,.27,.03,.15,'preto',.12,incl=-38,tex=lambda q:(fx(q,(q.face=='topo')&q.ret(.03,.04,.16,.125),*(('ambar',4) if q.est.get('luz',1)>.5 else ('preto',2))),fx(q,(q.face=='topo')&q.ret(.05,.075,.13,.09)&(q.est.get('luz',1)>.5),'ambar',1),fx(q,(q.face=='topo')&q.ret(.19,.08,.22,.11),'led',3 if q.est.get('luz',1)>.5 else 0),fx(q,(q.face=='topo')&q.ret(.19,.04,.22,.065),'vermelho',3)))
        # rampa de saída com beirada
        a=np.radians(RAMPA_TRAY); L=.56; c0=(.86-np.sin(a)*L/2,-D/2+.03-np.cos(a)*L/2)
        S.caixa(0,c0[0]-.028,c0[1]+.01,W_-.12,.02,L,'preto',.10,incl=-RAMPA_TRAY); S.caixa(0,.86-np.sin(a)*L-.01,-D/2+.02-np.cos(a)*L,W_-.12,.07,.03,'preto',.16)
        for s in (-1,1): S.caixa(s*(W_/2-.045),c0[0]-.01,c0[1]+.01,.03,.05,L,'plast',-.02,incl=-RAMPA_TRAY)
        lim=L-.03; ps=FLH/2+.02
        with S.nome('folha_sai'): papel_impresso(S,0,.86-np.sin(a)*ps,-D/2+.02-np.cos(a)*ps,arte,incl=-RAMPA_TRAY)
        with S.nome('folha_antes'): papel_impresso(S,.012,.86-np.sin(a)*(ps+.012)-.004,-D/2+.026-np.cos(a)*(ps+.012),arte,incl=-RAMPA_TRAY,giro=0)
        with S.nome('imp_luz'): S.lampada(0,1.0,-D/2-.42,.62,1.5); S.lampada(0,1.25,.0,.45,1.7)
    S.controles['sai']=lambda v:{'folha_sai':dict(y=(1-v)*np.sin(a)*(FLH+.05),z=(1-v)*np.cos(a)*(FLH+.05))}
def mesa_dupla(S,x,z,giro,semente,nome):
    """Estação de trabalho: mesa, biombo baixo, monitor apagado, teclado, tralha de gente que já foi embora."""
    r=lambda *k:acaso(semente,*k)
    with S.nome(nome),S.em(x,z,0,giro):
        mesa_escritorio(S,0,0,0,w=1.42,d=.72,mat='movel',gaveta=1 if r('g')>.5 else -1); S.caixa(0,.10,.40,1.50,1.02,.045,'biombo',.04,tex=lambda q:(q.pinta((q.face=='frente')&q.moldura(0,0,q.w,q.h,.035),nivel=1),[fx(q,(q.face=='frente')&q.ret(.2+i*.17,.80-.05*(i%2),.31+i*.17,.93-.05*(i%2)),*c) for i,c in enumerate((('ambar',3),('papel',4),('vermelho',4),('papel',3),('ambar',4))) if r('n',i)>.35]))
        monitor(S,-.10+.2*r('m'),.12,.74,8-16*r('mg'),tela='off'); teclado(S,-.08,-.18,.74,3)
        if r('p')>.3: papeis(S,.50,-.05,.74,12)
        if r('c')>.4: S.cilindro(-.55,.74,-.12,.04,.095,'vermelho' if r('cc')>.5 else 'papel',.05)
        if r('l')>.5: S.caixa(-.58,.74,.16,.20,.27,.10,'biombo',.10); S.caixa(-.46,.74,.16,.07,.25,.17,'vermelho',.02)
        cadeira_giratoria(S,.10*r('d'),-.62-.12*r('e'),-25+50*r('f'),mat='preto',tom=.12)
def cores():
    """As cores que o lugar e os móveis soltos usam."""
    rampa('parede','#1B1626','#2A2136','#3A2E46','#4C3C55','#625066','#7D6A78'); rampa('carpete','#15111D','#211A2B','#2E2438','#3D3147','#504158','#69576B')
    rampa('forroe','#0D0B13','#15111C','#1E1826','#291F31','#372B3F','#4A3C50'); rampa('movel','#1C1822','#2D2532','#443843','#625259','#857270','#A9958A')
    rampa('plast','#1E1A26','#302937','#484050','#6A6068','#948983','#C3B7A6'); rampa('biombo','#1A1420','#2A1F2C','#40303C','#59424A','#765A5A','#987A70')
    rampa('noitec','#120E1C','#1C1529','#2A1E37','#3D2A47','#573A54','#7C5564'); rampa('caix','#14101A','#1F1926','#2C2432','#3C3240','#524552','#6E5E68')
