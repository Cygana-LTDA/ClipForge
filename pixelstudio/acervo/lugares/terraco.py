"""Terraço à noite, com varal de lâmpadas, mesas de jantar e a cidade. Lugar: terraco.
Grupos: lamp0..lamp29 na ordem em que acendem (dict(luz=0..1, visivel=)), mesa1, mesa2."""
import motor,formato
from salas import *
from motor import cidade
from acervo.lugares.floricultura import cores
from acervo.objetos.flores import desenho_em
from acervo.objetos import flores as D
FICHAS=[
 {'id': 'terraco', 'nome': 'terraço', 'resumo': 'terraço à noite com varal de lâmpadas, mesas e a cidade', 'canal': 'livre'},
]

N_LAMPADAS=30
@ambiente('terraco')
def _():
    S=Sala(cx=90,horiz=166,olho=1.55); S.deitada=dict(cx=240,hz=130,f=252); LG,GC=formato.escolhe((12,5),(20,9)); cores(); moveis.rampas(); S.amb,S.forca=.19,.24; k=dict(sombra=False); S.alcance=4.
    rampa('deque','#16101C','#2A1C2A','#432E38','#624646','#86645A','#AC8A74'); rampa('toalha','#3E3450','#6E5E78','#A48E98','#CDB6AE','#EAD8C4','#FCF2DC')
    def piso(q): i=np.floor(q.x/.17).astype(int); q.pinta(q.u>-99,soma=np.array([-.06,0,0,.05])[(motor.acaso_v(i,np.floor((q.z+motor.acaso_v(i)*2)/1.6).astype(int))*4).astype(int)]); q.pinta(q.grade(q.x,q.fu,.17),nivel=-1); q.pinta(np.mod(q.z+motor.acaso_v(i)*2,1.6)<q.fv,nivel=-1)
    S.caixa(0,-.1,2.6,LG,.1,9.0,'deque',.10,tex=piso,**k); S.caixa(0,-.1,7.12,LG,.42,.16,'predio',.1,**k)
    # guarda-corpo com vidro e jardineiras
    guarda_corpo(S,-GC,GC,7.0,h=1.08,mat='metal',passo=1.0,y=.2)
    for i,(x,tp,cr) in enumerate(((-2.1,'bola','rosa'),(-1.25,'margarida','creme'),(1.35,'rosa',['rosa','creme']),(2.2,'espiga','lilas'))):
        S.caixa(x,0,6.55,.72,.38,.34,'cremosa',-.04,tex=lambda q:q.pinta((q.face=='frente')&q.moldura(.04,.05,q.w-.04,q.h-.05),nivel=-1)); desenho_em(S,lambda e,tp=tp,cr=cr,i=i:D.ramalhete(e,tp,cr,.80,.42,20,.062,'eucalipto',20+i,.06),x,.36,6.45)
    planta(S,-1.72,4.15,1.5,pote='cremosa',r=.20,h=.40,semente=3); planta_redonda(S,2.0,5.4,alt=1.35,r=.22,h=.40,fr=.11,vaso='rosado')
    # cidade
    cid=cidade(S.cx,172,[(-99,('noite',5)),(12,('noite',4)),(34,('noite',3)),(62,('noite',2)),(96,('noite',1)),(128,('noite',0))],[('predio',5,54,10),('predio',3,38,13),('predio',1,20,15)],janelas=('luz',2),semente=8)
    est=[(int(motor.acaso('e',i)*240),int(motor.acaso('f',i)*92)) for i in range(26)]
    def ceu(xx,yy):
        i=cid(xx,yy); x_=np.mod(xx+40,240)
        for a,b in est: i[(x_==a)&(yy==b)]=motor.PAL[NOMES.index('noite')][5]
        d=np.hypot(xx-138,yy-52); P=motor.PAL[NOMES.index('luz')]; i[d<9.5]=motor.PAL[NOMES.index('noite')][3]; i[d<7.6]=P[4]; i[(d<7.6)&(np.hypot(xx-135,yy-49.5)>7.4)]=P[1]; i[(np.hypot(xx-136,yy-50)<1.5)|(np.hypot(xx-140,yy-54.5)<1.2)]=P[3]; return i
    S.ceu=ceu
    # varal de lâmpadas: três barrigas; lamp0..29 na ordem em que acendem
    for x,z in ((-2.3,6.7),(2.45,6.7),(-2.45,3.2),(2.5,3.4)): S.cilindro(x,0,z,.035,3.45,'metal',-.05)
    FIOS=[((-2.3,3.4,6.7),(2.45,3.4,6.7),.62,10),((-2.45,3.42,3.2),(2.45,3.4,6.7),.50,10),((-2.3,3.4,6.7),(2.5,3.42,3.4),.55,10)]; n=0
    for a,b,s_,q in FIOS:
        a,b=np.array(a),np.array(b); pt=lambda u:a+(b-a)*u-np.array([0,s_*4*u*(1-u),0]); cabo(S,[tuple(pt(u)) for u in np.linspace(0,1,13)],.018,'preto',3)
        for i in range(q):
            x,y,z=pt((i+.5)/q)
            with S.nome(f'lamp{n}'):
                S.cilindro(x,y-.05,z,.022,.05,'preto',.1,**k); S.cilindro(x,y-.155,z,.030,.105,'luz',r2=.045,tex=lambda q:(q.pinta(q.u>-9,cor=('luz',5)),q.pinta((q.face=='lado')&(q.v<.03),cor=('luz',3))),**k)
                if i%3==1: S.lampada(x,y-.2,z,.20,2.7)
            n+=1
    def mesa(x,z,r,nome):
        with S.nome(nome):
            S.cilindro(x,.03,z,.05,.35,'preto'); S.cilindro(x,.30,z,r+.05,.44,'toalha',.02,r2=r,tex=lambda q:(q.pinta((q.face=='lado')&(np.mod(q.u,.17)<.055),nivel=-1),q.pinta((q.face=='lado')&(q.v<.03),nivel=1)))
            S.cilindro(x-.02,.74,z,.045,.025,'ambar',.1); S.cilindro(x-.02,.765,z,.030,.09,'toalha',.3); S.cilindro(x-.02,.86,z,.013,.05,'luz',sombra=False,r2=.004,tex=lambda q:q.pinta(q.u>-9,cor=('luz',4))); S.lampada(x-.02,1.0,z-.05,.30,1.5)
            for a in(-1,1): S.cilindro(x+a*.20,.74,z-.10,.028,.008,'vidro',.2); S.cilindro(x+a*.20,.75,z-.10,.006,.07,'vidro',.3); S.cilindro(x+a*.20,.82,z-.10,.016,.09,'vidro',.25,r2=.034); S.cilindro(x+a*.22,.742,z+.06,.085,.012,'toalha',.25)
    def cadeira_t(x,z,g):
        with S.em(x,z,0,g):
            for a in(-.18,.18):
                for b in(-.17,.17): S.caixa(a,0,b,.03,.44,.03,'nogueira',.08)
            S.caixa(0,.44,0,.42,.05,.40,'rosado',-.02)
            for a in(-.18,.18): S.caixa(a,.49,.18,.03,.46,.03,'nogueira',.08)
            for y in(.62,.76,.90): S.caixa(0,y,.18,.38,.05,.02,'nogueira',.12)
    mesa(.98,5.15,.40,'mesa1'); cadeira_t(.34,5.25,-80); cadeira_t(1.62,5.3,75)
    mesa(1.17,2.55,.42,'mesa2'); cadeira_t(1.17,3.22,0)
    S.livre=dict(x=(-2.2,2.4),y=(.3,4.2),z=(-1.5,5.)); return S
