"""Objetos de galpao. O lugar em que eles nasceram está em acervo/lugares/galpao.py."""
from salas import *
from motor import Cabo,acaso
FICHAS=[
 {'id': 'cabo_grosso', 'resumo': 'cabo de rede grosso, em metros, de qualquer cor', 'canal': 'livre', 'cores': 'galpao.cores', 'exemplo': {'args': [[[-0.6, 0.1, 3], [0.1, 0.1, 3], [0.1, 0.8, 3], [0.7, 0.8, 3]]]}},
 {'id': 'poly', 'resumo': 'canaleta ou trilho por uma linha no chão ou no alto', 'canal': 'livre', 'cores': 'galpao.cores', 'exemplo': {'args': [[[-0.8, 3], [0, 3.6], [0.9, 3.6]], 0.3, 0.2, 0.06, 'aco']}},
 {'id': 'porta_paletes', 'resumo': 'estante alta de galpão, com caixas', 'canal': 'livre', 'cores': 'galpao.cores', 'exemplo': {'args': [0, 4]}},
 {'id': 'empilhadeira', 'resumo': 'empilhadeira pequena', 'canal': 'livre', 'cores': 'galpao.cores'},
 {'id': 'palete_filme', 'resumo': 'palete enrolado em filme plástico', 'canal': 'livre', 'cores': 'galpao.cores'},
 {'id': 'placa_balde', 'resumo': 'placa de papelão num balde de cimento, com seta', 'canal': 'livre', 'cores': 'galpao.cores'},
 {'id': 'plataforma', 'resumo': 'plataforma tesoura para trabalho no alto', 'canal': 'livre', 'cores': 'galpao.cores', 'exemplo': {'args': [0, 4], 'kw': {'alto': 2.2}}},
 {'id': 'ponto_wifi', 'nome': 'ponto de Wi-Fi', 'resumo': 'ponto de Wi-Fi preso no alto, com luz', 'canal': 'livre', 'cores': 'galpao.cores', 'exemplo': {'args': [0, 3, 1.4, 'ap']}},
 {'id': 'cacto', 'resumo': 'cacto de faroeste em vaso', 'canal': 'livre', 'cores': 'galpao.cores'},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'empilhadeira': {'args': [0, 3]}, 'palete_filme': {'args': [0, 3]}, 'placa_balde': {'args': [0, 3]}, 'cacto': {'args': [0, 3]},
}

def cores():
    rampa('cimento','#1B1A24','#312F39','#4A4850','#66625F','#877E72','#E2C08A')      # o nível de cima é o sol cor de areia
    rampa('chapa','#1C1D27','#2E303B','#454853','#5F636A','#7E8182','#B8AE99')
    rampa('telhado','#11121A','#1A1C26','#252833','#333743','#474B56','#666970')
    rampa('viga','#14151D','#20232D','#30343F','#454A55','#5F656D','#858884')
    rampa('ocre','#2A1C18','#4C3222','#74502C','#9C7038','#BC9048','#DDB66A')
    rampa('fita','#4B4850','#77737A','#A5A19C','#CFC9B8','#EAE3CC','#FFFBE9')
    rampa('caixa_a','#241816','#442E26','#6A4A36','#8F6A48','#AE885E','#D8B27C')
    rampa('caixa_b','#201A1E','#3C3232','#5C4C46','#7E6A5C','#A08A74','#CDB28C')
    rampa('caixa_c','#1A1E28','#2C3440','#434E5A','#5F6B74','#838C8E','#B4B3A4')
    rampa('caixa_d','#17201F','#26352F','#3B4E42','#566A55','#788A6C','#A8AE86')
    rampa('plast','#2C3140','#4B5364','#707A88','#98A2A8','#C0C6C2','#ECE8D8')
    rampa('poente','#7A3A2E','#B05A34','#D98242','#EFA955','#F8CB78','#FFEBB4')
    rampa('terra','#33201C','#5A382A','#855638','#AE784A','#CF9C62','#F0C78A')
    rampa('faixa','#2E2618','#54461F','#7E6928','#A68A36','#C4A64C','#E8CC78')
    rampa('led','#2B2C36','#4A4C57','#2E9A58','#5ED07E','#A6F0A8','#E0FFD8')
class CaboM(Cabo):
    """Cabo de grossura em METROS (o do motor tem grossura fixa em pixels da câmera original e engorda quando a câmera anda)."""
    def __init__(s,S,pts,r,mat='cabo',tex=None,sombra=False):
        Cabo.__init__(s,S,pts,r,mat,0.,tex,sombra); s.folga=r; s.raio=np.linalg.norm(s.p-s.c,axis=1).max()+r
    def _perto(s,o,d):
        best=None
        for i in range(len(s.p)-1):
            A,e=s.p[i],s.p[i+1]-s.p[i]; w=o-A; a=(d*d).sum(-1); b=d@e; c=e@e; D=(d*w).sum(-1); E=w@e; den=np.maximum(a*c-b*b,1e-12); u=np.clip((a*E-b*D)/den,0,1); t=(u*b-D)/a; q=w+t[...,None]*d-u[...,None]*e; r=np.sqrt((q*q).sum(-1))
            if best is None: best=[r,t,u*0+i,u]
            else:
                k=r<best[0]
                for j,x in enumerate((r,t,u*0+i,u)): best[j]=np.where(k,x,best[j])
        return best
def cabo_grosso(S,pts,r=.05,cor='vermelho'):
    """Cabo de rede grosso, com borda clara: lê-se de longe. r em metros."""
    def t(q):
        for a,b,c in ((-9,-.55,('cabo',5)),(-.55,-.15,(cor,4)),(-.15,.25,(cor,3)),(.25,.6,(cor,2)),(.6,9,('cabo',4))): fx(q,(q.u>=a)&(q.u<b),*c)
    R,d=S._pil[-1]; return S.junta(CaboM(S,[d+R@np.array(p,float) for p in pts],r,tex=t))
def poly(S,pts,y,larg,alt,mat,tom=0.,tex=None):
    """Tira de caixas ao longo de uma linha (x, z), com emendas cheias."""
    with S.junto():
        for (x0,z0),(x1,z1) in zip(pts,pts[1:]):
            L=np.hypot(x1-x0,z1-z0); S.caixa((x0+x1)/2,y,(z0+z1)/2,larg,alt,L+larg*.4,mat,tom,tex=tex,giro=np.degrees(np.arctan2(x1-x0,z1-z0)),sombra=False)
# estantes ---------------------------------------------------------------------------------------------------------
MATS=('caixa_a','caixa_a','caixa_b','caixa_a','caixa_c','caixa_d','caixa_b')
def tex_caixa(i):
    def t(q):
        f=(q.face=='frente')|(q.face=='tras'); l=(q.face=='esq')|(q.face=='dir'); tp=q.face=='topo'; k=acaso('tc',i)
        if k<.72: q.pinta((tp&(np.abs(q.v-q.h/2)<.035))|(l&(np.abs(q.u-q.w/2)<.035)&(q.v>q.h-.14)),nivel=1); q.pinta(f&(np.abs(q.v-q.h+.02)<q.fv*.6),nivel=-1)
        if k<.5: a=q.w*.12; fx(q,f&q.ret(a,q.h*.42,a+min(.20,.4*float(np.max(q.w))),q.h*.42+.12),'fita',3); q.pinta(f&q.ret(a+.02,q.h*.42+.05,a+.14,q.h*.42+.05+q.fv),cor=('preto',2))
        elif k<.72: q.pinta(f&q.ret(q.w*.62,.05,q.w*.62+.05,.16),nivel=-2); q.pinta(f&q.ret(q.w*.76,.05,q.w*.76+.05,.16),nivel=-2)
        else: q.pinta(f&(np.mod(q.v,.13)<q.fv),nivel=-1)      # engradado
    return t
def fila(q,sem,w,mat0='preto'):
    """Uma fileira de caixas pintada numa caixa só: barata, para o que está longe."""
    a=np.where((q.face=='esq')|(q.face=='dir'),q.w*0+9.,q.u); a=np.where(q.face=='tras',q.w-q.u,a); x=0.; i=0; f=(q.face=='frente')|(q.face=='tras'); h=float(np.max(q.h[f])) if f.any() else 1.
    while x<w:
        l=.38+.55*acaso(sem,i); m=(a>=x)&(a<x+l); al=h*(.62+.38*acaso(sem,i,'h')); vaz=np.bool_(acaso(sem,i,'v')<.12); q.pinta(m,MATS[int(acaso(sem,i,'m')*7)],soma=-.04+.08*acaso(sem,i,'t')+.001*i)
        q.pinta(m&f&((q.v>al)|vaz),cor=('preto',0)); q.pinta(m&f&(a-x<q.fu),cor=('preto',1)); q.pinta(m&f&~vaz&(np.abs(q.v-al*.5)<al*.13)&(np.abs(a-x-l*.4)<.09),cor=('fita',3)) if acaso(sem,i,'e')<.5 else None
        q.pinta(m&f&~vaz&(np.abs(q.v-al)<q.fv),nivel=1); x+=l; i+=1
NIVEIS=(.14,1.42,2.66,3.86)
def porta_paletes(S,x,z,giro=0,w=2.6,d=1.,sem=1,leve=False,fim=False,h=4.7):
    """Um vão de estante de galpão. leve = caixas pintadas (longe); fim = fecha com o último montante."""
    with S.em(x,z,0,giro):
        def mont(q): f=(q.face=='frente')|(q.face=='tras')|(q.face=='esq')|(q.face=='dir'); q.pinta(f&(np.mod(q.v,.16)<.05)&(np.abs(q.u-q.w/2)<.018),nivel=-2)
        for a in (-1,1) if fim else (-1,):
            for b in (-1,1): S.caixa(a*w/2,0,b*(d/2-.05),.10,h,.10,'aco',.02,tex=mont)
            if not leve:
                for j in range(3): S.caixa(a*w/2,.35+j*1.4,0,.05,.05,d*1.45,'aco',-.1,incl=45 if j%2 else -45,sombra=False)
        for n,y in enumerate(NIVEIS):
            S.caixa(0,y-.13,-d/2+.04,w-.1,.13,.07,'ocre',.02); S.caixa(0,y-.05,.02,w-.1,.04,d-.1,'compensado',-.08)
            if leve: S.caixa(0,y-.01,.05,w-.16,.95,d-.22,'caixa_a',tex=lambda q,n=n:fila(q,(sem,n),w-.16)); continue
            u=-w/2+.10; i=0
            while u<w/2-.45:
                k=(sem,n,i); l=min(.42+.50*acaso(k),w/2-.08-u); hh=.38+.52*acaso(k,'h')
                if acaso(k,'vazio')>.13:
                    m=MATS[int(acaso(k,'m')*7)]; r=(acaso(k,'r')-.5)*8
                    S.caixa(u+l/2,y,-.06+.10*acaso(k,'z'),l-.05,hh,d*.72,m,-.02+.06*acaso(k,'t'),tex=tex_caixa(k),giro=r*.5)
                    if hh<.55 and acaso(k,'p')>.45: S.caixa(u+l*.45,y+hh,-.04,l*.62,.30,d*.5,MATS[int(acaso(k,'n')*7)],.02,tex=tex_caixa((k,2)),giro=r)
                u+=l; i+=1
        S.caixa(0,.1,d/2-.02,w,h-.5,.03,'preto',-.05,sombra=False)
def empilhadeira(S,x,z,giro=0,nome='empilhadeira'):
    """Empilhadeira pequena, frente para +x."""
    with S.nome(nome,pivo=(x,0,z)),S.em(x,z,0,giro):
        with S.junto(): S.caixa(-.35,.22,0,1.3,.62,1.0,'faixa',.02,tex=lambda q:q.pinta((q.face=='frente')&(q.v<.10),cor=('preto',1))); S.caixa(-.85,.84,0,.45,.35,.95,'faixa',.04)
        S.caixa(-.25,.84,0,.5,.10,.5,'preto',.05); S.caixa(-.5,.94,0,.10,.45,.5,'preto',.08)
        for a in (-.95,.28):
            for b in (-.44,.44): S.caixa(a,.8,b,.06,1.35,.06,'preto',.1)
        S.caixa(-.33,2.12,0,1.35,.07,1.0,'preto',.12)
        for b in (-.3,.3): S.caixa(.52,.1,b,.09,2.4,.09,'aco',.05); S.caixa(1.05,.10,b,1.05,.05,.13,'aco',.1)
        S.caixa(.62,.12,0,.05,.6,.9,'preto',.05); S.cilindro(.12,1.05,0,.16,.03,'preto',.1,incl=30)
        for a,r in ((-.72,.22),(.2,.27)):
            for b in (-.5,.5): S.cilindro(a,r-.09,b,r,.18,'preto',.05,incl=-90,tex=lambda q,r=r:fx(q,(q.face!='lado')&(np.hypot(q.u-r,q.v-r)<r*.5),'faixa',3))
def palete_filme(S,x,z,giro=0,h=1.35,sem=1):
    """Palete de caixas enrolado em filme plástico."""
    with S.em(x,z,0,giro):
        for a in (-.4,0,.4): S.caixa(a,0,0,.12,.10,1.,'compensado',-.06)
        S.caixa(0,.10,0,1.05,.04,1.,'compensado',.02)
        def t(q):
            f=q.face!='topo'; q.pinta((np.mod(q.v,.45)<q.fv)|(np.mod(q.u+.2*np.mod(np.floor(q.v/.45),2),.5)<q.fu),nivel=-1); q.pinta(f&(np.mod(q.u*.5+q.v,.37)<np.maximum(q.fv*.8,.012)),nivel=1); q.pinta(f&(q.v>q.h-.05),nivel=1)
        S.caixa(0,.14,0,.98,h,.94,'caixa_b',.05,tex=t)
def placa_balde(S,x,z,giro=0,linhas=('WI-FI:','SÓ AQUI')):
    """Placa de papelão em duas linhas num cabo de vassoura dentro de um balde de cimento, com seta para baixo."""
    with S.nome('placa',pivo=(x,0,z)),S.em(x,z,0,giro):
        S.cilindro(0,0,0,.13,.26,'aco',.06,r2=.17); S.cilindro(0,.25,0,.15,.02,'cimento',.1); S.cilindro(0,.25,.01,.02,.85,'compensado',.05)
        def t(q):
            f=q.face=='frente'; q.pinta(f,soma=.10); q.pinta(f&q.moldura(.02,.02,q.w-.02,q.h-.02,.015),nivel=-1); letreiro(q,f,linhas[0],('preto',0),.21,y=.73); letreiro(q,f,linhas[1],('preto',0),.21,y=.42)
            u=np.abs(q.u-q.w/2); fx(q,f&(((u<.028)&(q.v>.10)&(q.v<.19))|((q.v>.04)&(q.v<.115)&(u<(q.v-.035)*.95))),'preto',0)
        S.caixa(0,.98,-.02,1.26,.90,.03,'caixa_a',.12,tex=t)
def plataforma(S,x,z,alto=3.35):
    """Plataforma tesoura com grade, para trabalho no alto."""
    with S.nome('plataforma',pivo=(x,0,z)),S.em(x,z):
        S.caixa(0,.12,0,1.7,.32,.95,'faixa',.0,tex=lambda q:q.pinta((q.face!='topo')&(np.mod(q.u+q.v,.3)<.15)&(q.v<.12),cor=('preto',1)))
        for a in (-.62,.62):
            for b in (-.42,.42): S.cilindro(a,.04,b,.14,.12,'preto',.05,incl=-90)
        n=3; v=(alto-.55)/n; L=np.hypot(1.35,v); an=np.degrees(np.arctan2(v,1.35))
        for i in range(n):
            for b,s in ((-.34,1),(.34,-1)):
                for k in (-1,1): S.caixa(0,.47+v*(i+.5)-.035,b+.03*k,L,.07,.04,'aco',.02,tomba=k*an,sombra=False)
        S.caixa(0,alto-.10,0,1.75,.10,1.0,'aco',.04,tex=lambda q:q.pinta((q.face=='topo')&((np.mod(q.u,.12)<q.fu)|(np.mod(q.v,.12)<q.fv)),nivel=-1))
        for b in (-.47,.47): guarda_corpo(S,-.84,.84,b,h=1.0,mat='faixa',passo=.84,y=alto)
        for a in (-.84,.84): S.caixa(a,alto+1.0,0,.05,.05,.94,'faixa',.05); S.caixa(a,alto+.5,0,.03,.03,.94,'faixa')
def ponto_wifi(S,x,z,y,nome,forca=.34,raio=6.2):
    """Ponto de Wi-Fi redondo preso sob a calha; a luz aparece por cima e por baixo. estado={nome: dict(luz=0..1)}."""
    def t(q):
        r=.27; d=np.hypot(q.u-r,q.v-r); f=(q.face=='base')|(q.face=='topo'); fx(q,f,'fita',4); fx(q,f&(np.abs(d-r*.62)<np.maximum(.035,q.fu*.7)),'led',4); fx(q,(q.face=='lado')&(np.abs(q.v-.035)<np.maximum(.016,q.fv*.6)),'led',4)
    with S.nome(nome): S.cilindro(x,y,z,.24,.09,'fita',.05,r2=.27,tex=t,sombra=False); S.caixa(x,y+.09,z,.05,.16,.05,'preto',.1,sombra=False); S.lampada(x,y-.15,z,forca,raio)
# pátio de carga ---------------------------------------------------------------------------------------------------------
def cacto(S,x,z,y=0.,alt=1.3):
    """Cacto de faroeste num vaso de barro."""
    S.cilindro(x,y,z,.19,.30,'terra',.02,r2=.26); S.cilindro(x,y+.28,z,.28,.06,'terra',.10); g=lambda q:q.pinta((q.face=='lado')&(np.mod(q.u,.09)<np.maximum(q.fu*.8,.015)),nivel=-1); k=dict(mat='caixa_d',tex=g)
    with S.junto():
        S.cilindro(x,y+.32,z,.125,alt-.42,tom=.04,**k); S.cilindro(x,y+alt-.10,z,.125,.10,tom=.10,r2=.05,**k)
        for s,a,b in ((-1,.52,.36),(1,.70,.30)): S.cilindro(x+s*.18,y+a-.055,z,.065,.22,tom=.04,tomba=90,**k); S.cilindro(x+s*.29,y+a-.06,z,.07,b,tom=.05,**k); S.cilindro(x+s*.29,y+a-.06+b,z,.07,.06,tom=.1,r2=.03,**k)
