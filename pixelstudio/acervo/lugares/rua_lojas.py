"""Rua de lojas, comprida para câmera que corre de lado. Lugares: rua_chuva (chão molhado que reflete, postes acesos) e rua_sol.
Para outra placa na loja de vidro, registre o seu lugar: ambiente('minha_rua')(lambda: rua_lojas.rua(True, 'FLIPERAMA')).
Controle: entrada 0..1 (a porta de vidro abre). Combine rua_chuva com Efeito('chuva') e com guarda_chuva, de acervo/efeitos/extras.py."""
import formato
from salas import *
from motor import acaso_v,cidade
from acervo.objetos.recepcao import cores
FICHAS=[
 {'id': 'rua_chuva', 'nome': 'rua com padaria, livraria e café, chuva', 'resumo': 'rua de lojas molhada, com reflexos e postes acesos', 'canal': 'livre', 'exemplo': {'camera': {'x': -1.5, 'z': -1.2, 'y': 1.2}}},
 {'id': 'rua_sol', 'nome': 'rua com padaria, livraria e café, sol', 'resumo': 'a mesma rua de lojas com sol', 'canal': 'livre', 'exemplo': {'camera': {'x': -1.5, 'z': -1.2, 'y': 1.2}}},
]

LOJA=4.0      # x do meio da loja de vidro
def _agua(x,z): return np.sin(x*1.9+z*.8)+np.sin(x*.83-z*2.3+1.4)+.7*np.sin(x*3.7+z*3.1+.5)+.4*np.sin(x*7.3-z*5.7)
def rua(sol=False,loja='CONSERTOS'):
    """Quatro lojas: padaria, livraria, café e uma de vidro, com o nome em `loja`."""
    S=Sala(cx=90,horiz=150,olho=.95); S.deitada=dict(cx=240,hz=142,f=252,x=.2); cores(); S.alcance=5.
    if sol: S.amb,S.forca=.33,.58; rampa('lajota','#4A4652','#6E6870','#98908E','#BEB4A6','#DCD2BD','#F2EAD3'); rampa('nuvem','#6FA3C4','#86B6D0','#A6CCDA','#CBE0DE','#E9EEDF','#FBF6E4')
    else: S.amb,S.forca=.29,.40; rampa('lajota','#23283A','#343B4E','#4C5566','#69737F','#89929A','#ACB3B5'); rampa('nuvem','#55606E','#6C7886','#8592A0','#9FAAB2','#B6BEC1','#CDD2CF')
    vit=[(-7.35,-5.75),(-3.95,-1.45),(-.65,.65),(2.35,4.05)]
    def piso(q):
        t=q.face=='topo'; i,j=np.floor(q.x/.55).astype(int),np.floor(q.z/.55).astype(int); n=np.array([2,3,3,3,2] if not sol else [3,4,4,4,3])[(acaso_v(i,j,2)*5).astype(int)]
        g=_agua(q.x,q.z); seco=g<(.12 if not sol else 1.35)
        for k in range(2,5): fx(q,t&seco&(n==k),'lajota',k)
        ju=(q.grade(q.x,q.fu,.55)|q.grade(q.z,q.fv,.55))&(q.z<9); q.pinta(t&seco&ju,cor=('lajota',1 if not sol else 2)); bo=t&~seco&(g<(.12 if not sol else 1.35)+.14); fx(q,bo,'lajota',1 if not sol else 2)
        if not sol:      # a luz quente das vitrines escorre no chão molhado
            for a,b in vit:
                m=t&~seco&~bo&(q.x>a-.1)&(q.x<b+.1)&(q.z>2.2); h=acaso_v(np.floor(q.z/.09).astype(int),np.floor(q.x/.5).astype(int),5); fx(q,m&(h>.35+.12*np.maximum(0,5-q.z)),'luz' if a<2 else 'nuvem',2 if a<2 else 5); fx(q,m&(h>.80),'luz' if a<2 else 'nuvem',4 if a<2 else 5)
    S.caixa(0,-.12,5.3,22,.12,8.0,'lajota',-.02,tex=piso,sombra=False).espelho=3
    def asf(q): t=q.face=='topo'; g=_agua(q.x*.8,q.z*1.4); fx(q,t&(g<.9),'asfalto',2 if not sol else 3); fx(q,t&(g<.9)&(acaso_v(np.floor(q.x/.05).astype(int),np.floor(q.z/.08).astype(int),3)>.93),'asfalto',3 if not sol else 4)
    S.caixa(0,-.24,-1.0,22,.12,4.4,'asfalto',tex=asf,sombra=False).espelho=2; S.caixa(0,-.12,1.25,22,.125,.16,'cinza',.12,sombra=False)
    Z=5.6
    def andar(x,w,y,mat='vidro'):      # janelas de cima
        for a in np.linspace(x-w/2+.55,x+w/2-.55,max(2,int(w/1.1))): S.caixa(a,y,Z-.02,.62,.9,.05,'papel',-.1,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.05,.06,q.w-.05,q.h-.05),mat,2),fx(q,(q.face=='frente')&q.ret(.05,.06,q.w-.05,q.h-.05)&(np.mod(q.u-q.v*.6,.5)<.10),mat,4),q.pinta((q.face=='frente')&(np.abs(q.u-q.w/2)<.02),'papel'))); S.caixa(a,y-.06,Z-.06,.74,.06,.14,'papel',-.05)
    # padaria
    fachada(S,-6.2,Z,3.5,4.3,mat='tijolo',texto='PADARIA',cor=('luz',4),placa='nogueira',alt=.26,vaos=[(-1.35,.75,.45,2.2),(.75,0,1.55,2.2)],tijolo=True,y_placa=2.62); interior(S,-7.9,-4.5,Z+.3,Z+1.9,2.6,mat='creme'); reflexos(S,-6.65,.75,Z+.2,1.8,1.45); toldo(S,-6.65,2.72,Z,w=2.1,cor='vermelho'); andar(-6.2,3.5,3.1)
    with S.em(-6.7,Z+.75,0): S.caixa(0,0,0,1.6,.85,.4,'nogueira',.05); [S.cilindro(-.6+.24*i,.85,-.02,.09,.10,'papelao',.15) for i in range(6)]
    porta_parede(S,-5.05,Z+.12,0,w=.8,h=2.1,mat='vermelho',nome='porta_p',tex=lambda q:fx(q,(q.face=='frente')&q.ret(.14,1.0,q.w-.14,1.9),'luz',3))
    # livraria
    rampa('folhagem','#122024','#1D3438','#2B4C4C','#3E6860','#5A8474','#84A88E'); fachada(S,-2.7,Z,3.5,5.0,mat='folhagem',texto='LIVROS',cor=('papel',4),placa='folhagem',alt=.26,vaos=[(-1.3,.5,1.3,2.35)],y_placa=2.62); interior(S,-4.4,-1.0,Z+.3,Z+1.8,2.6,mat='creme'); reflexos(S,-2.7,.5,Z+.2,2.6,1.85)
    estante_caixas(S,-3.3,Z+1.5,w=1.2,h=1.9,cores=('vermelho','azulao','verde','mostarda' if 'mostarda' in NOMES else 'ambar'),mat='nogueira'); estante_caixas(S,-2.0,Z+1.5,w=1.2,h=1.9,semente=4,cores=('azulao','ambar','vermelho','papel'),mat='nogueira'); andar(-2.7,3.5,3.4)
    # café
    fachada(S,.55,Z,2.9,3.5,mat='azulao',texto='CAFÉ',cor=('luz',4),placa='azulao',alt=.28,vaos=[(-1.2,.75,.1,2.25),(.45,0,1.2,2.15)],y_placa=2.55); interior(S,-.85,1.95,Z+.3,Z+1.8,2.5,mat='tijolo'); reflexos(S,0,.75,Z+.2,1.3,1.5)
    with S.nome('cafe_luz'): [S.cilindro(a,1.75,Z+.8,.13,.13,'vermelho',r2=.04,sombra=False,tex=lambda q:fx(q,q.v<.04,'luz',5)) for a in(-.35,.25)]
    porta_parede(S,1.375,Z+.12,0,w=.75,h=2.05,mat='nogueira',nome='porta_c',tex=lambda q:fx(q,(q.face=='frente')&q.ret(.12,.9,q.w-.12,1.85),'luz',2)); S.caixa(.0,0,Z-.35,.5,.70,.04,'nogueira',incl=12,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.04,.06,q.w-.04,q.h-.05),'preto',2),[fx(q,(q.face=='frente')&q.ret(.09,.2+.1*k,q.w-.12,.225+.1*k),'papel',3) for k in range(4)]))
    # a loja de vidro
    fachada(S,LOJA,Z,3.8,4.7,mat='casa',vaos=[(-1.65,.45,.05,2.3),(.35,0,1.65,2.3)]); interior(S,LOJA-1.9,LOJA+1.9,Z+.3,Z+2.6,2.7,mat='casa',piso='casa2'); reflexos(S,LOJA-.8,.45,Z+.2,1.7,1.85)
    S.caixa(LOJA,2.60,Z-.04,2.9,.86,.10,'preto',tex=lambda q:(q.pinta((q.face=='frente')&q.moldura(0,0,q.w,q.h,.03),'metal'),letreiro(q,q.face=='frente',loja,('papel',5),.36)))
    porta_vidro(S,LOJA+1.0,Z+.15,w=1.3,h=2.25,nome='entrada',fundo=('nuvem',3)); S.caixa(LOJA,2.42,Z-.28,3.4,.07,.62,'preto',.12)
    with S.em(LOJA-.9,Z+2.3,0): [S.caixa(-.5+.45*i,.40,0,.40,.05,.38,'tampo') or S.caixa(-.5+.45*i,.52,.18,.40,.36,.04,'tampo') for i in range(3)]
    balcao(S,LOJA+1.0,Z+2.2,w=1.2,mat='gaveta',faixa='preto'); relogio(S,LOJA-.8,1.9,Z+2.58,r=.2)
    for a in(-1.75,.18): vaso(S,LOJA+a,Z-.32,.17,.34,'preto'); planta_redonda(S,LOJA+a,Z-.32,alt=1.05,r=.17,h=.34,vaso='preto')
    # frente: o que passa rápido entre a câmera e a corrida
    for a in(-3.75,formato.escolhe(1.75,2.5)): poste(S,a,2.05,h=4.4,aceso=not sol)
    arvore(S,-7.6,4.1); arvore(S,7.2,4.2,semente=3); banco_praca(S,-3.1,5.1); S.cilindro(-.9,0,2.15,.17,.62,'verde',.1); S.cilindro(-.9,.62,2.15,.18,.06,'verde',.2)
    with S.em(-8.6,2.6): S.caixa(0,0,0,.8,.36,.32,'nogueira',.05); planta_redonda(S,-.2,0,.12,alt=.8,r=.14,h=.24,fr=.09); planta_redonda(S,.22,0,.12,alt=.72,r=.14,h=.24,fr=.09)
    from motor import cidade; S.ceu=cidade(S.cx,152,[(-99,('nuvem',4)),(30,('nuvem',3)),(75,('nuvem',2)),(110,('nuvem',1))],[('nuvem',1 if not sol else 2,70,11),('nuvem',0 if not sol else 1,46,9)],janelas=('nuvem',2)); S.livre=dict(x=(-7,7),y=(.12,5),z=(-2.8,5)); return S
@ambiente('rua_chuva')
def _(): return rua(False)
@ambiente('rua_sol')
def _(): return rua(True)
