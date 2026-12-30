"""Prédio da Lotus à noite: as janelas acendem de cima para baixo até formar 2027, com o letreiro no alto.
    estado=dict(janelas=0..1)        FILA e onde(x, cima) põem 11 pessoas em duas filas na entrada
O número sai de DIG, dígito por dígito: para outro ano, acrescente os que faltam ali. Fogos: Efeito('fogos'), de acervo/efeitos/fogos.py."""
from salas import *
from motor import cidade
FICHAS=[
 {'id': 'fachada_2027', 'nome': 'fachada de 2027', 'resumo': 'prédio da Lotus à noite, com as janelas acesas formando 2027', 'canal': 'lotus'},
]

DIG={'2':('111','001','111','100','111'),'0':('111','101','101','101','111'),'7':('111','001','010','010','010')}
def desenho_2027():
    M=np.zeros((11,7),bool)
    for l,par in enumerate(('20','27')):
        for c,d in enumerate(par):
            for i,s in enumerate(DIG[d]): M[l*6+i,c*4:c*4+3]=[k=='1' for k in s]
    return M
M2027=desenho_2027(); PF=9.5; PASSO_X,PASSO_Y=.71,.50; BASE=2.98
FILA=[(-1.78,0),(-1.08,0),(-.38,0),(.32,0),(1.02,0),(1.79,0),(-1.62,1),(-.80,1),(.0,1),(.80,1),(1.62,1)]
def onde(x,cima): return (.80,7.62) if cima else (.0,6.55)      # altura e z de cada fila
@ambiente('fachada_2027')
def _():
    S=Sala(cx=90,horiz=246,olho=1.5,limpa=True); S.deitada=dict(cx=240,hz=130,f=252); S.amb,S.forca=.34,.42
    rampa('fa_muro','#0E1020','#191C34','#272B4A','#383E62','#50577E','#6E769E'); rampa('fa_noite','#060814','#0B0F24','#131A38','#1E2850','#2E3B6C','#465690'); rampa('fa_vidro','#0C1430','#142046','#1E3060','#2C447E','#42609E','#7090C4'); rampa('fa_verm','#3A060C','#6A0C14','#94111B','#BE1622','#E23A40','#FF8A80'); rampa('fa_pedra','#1C1A28','#302C3E','#4A4454','#6A606C','#8E8086','#B4A4A4')
    S.ceu=cidade(90,250,[(-99,('fa_noite',4)),(30,('fa_noite',3)),(80,('fa_noite',2)),(150,('fa_noite',1))],[('fa_noite',2,70,14),('fa_noite',1,46,11)],janelas=('luz',2),semente=6)
    LG=7*PASSO_X+.42; TOPO=BASE+11*PASSO_Y+.12
    def predio(q):
        f=q.face=='frente'; v=q.est.get('janelas',1.); c=(q.x+3.5*PASSO_X)/PASSO_X; l=(BASE+11*PASSO_Y-q.y)/PASSO_Y; i,j=np.floor(l).astype(int),np.floor(c).astype(int); d=f&(i>=0)&(i<11)&(j>=0)&(j<7); a,b=c-j,l-i
        q.pinta(f&(np.mod(l,1)<.06)&(i>=0)&(i<=11),nivel=1); vid=d&(a>.12)&(a<.88)&(b>.16)&(b<.90); i_,j_=np.clip(i,0,10),np.clip(j,0,6); ac=vid&M2027[i_,j_]&((i_+.45*acaso_v(j_,i_,9))/11.<v)
        fx(q,vid,'fa_vidro',1); fx(q,vid&(np.abs((a-.5)+(b-.5)*.8+.1)<.09),'fa_vidro',2); fx(q,ac,'luz',4); fx(q,ac&(b<.34),'luz',5); fx(q,ac&(np.abs(a-.5)<.5*q.fu/PASSO_X),'luz',2); q.pinta(d&~vid&(b>=.90),nivel=1)
        t=f&(q.y<BASE-.30); q.pinta(t,'fa_pedra'); q.pinta(t&(np.mod(q.y,.42)<q.fv),nivel=-1); p=f&(np.abs(q.x)<1.35)&(q.y>.78)&(q.y<2.60); fx(q,p,'luz',4); fx(q,p&(q.y<1.5),'luz',3); fx(q,p&(np.mod(q.x+.0,.675)<.05),'fa_muro',0); q.pinta(f&(np.abs(q.y-BASE+.22)<.10),'fa_pedra',soma=.12)
    with S.nome('predio'): S.caixa(0,0,PF+1.,LG,TOPO,2.,'fa_muro',.0,tex=predio)
    S.caixa(0,TOPO,PF+.95,LG+.20,.14,2.2,'fa_pedra',.08)
    S.caixa(0,TOPO+.20,PF+.1,5.3,.92,.16,'fa_verm',.0,tex=lambda q:(fx(q,q.face=='frente','fa_verm',3),fx(q,(q.face=='frente')&q.moldura(.0,.0,q.w,q.h,.045),'fa_verm',5),letreiro(q,q.face=='frente','LOTUS SQUAD',('luz',5),.53,tam='g')),sombra=False)
    for s in (-1.9,1.9): S.caixa(s,TOPO+.1,PF+.3,.08,.2,.08,'fa_muro',.1,sombra=False)
    for k in range(4): S.caixa(0,0,8.35-.27*(3-k),5.6,.20*(k+1),1.9,'fa_pedra',.06)      # degraus da entrada
    S.caixa(0,-.05,7.,40.,.05,9.,'fa_pedra',-.06,tex=lambda q:q.pinta((q.face=='topo')&((np.mod(q.x,1.)<q.fu)|(np.mod(q.z,1.)<q.fv)),nivel=-1),sombra=False)
    S.lampada(0,2.4,7.6,.40,3.6); S.lampada(0,2.2,5.2,.34,3.4); S.controles['janelas']=lambda v:{'predio':dict(janelas=v)}; return S
