"""A moradora de malha creme: coque alto, malha larga de casa, calça e chinelo claros. Clara, curta e de contorno redondo, para se reconhecer até na sombra.

    from acervo.personagens import moradora
    Ator('moradora_malha', ...); Close('moradora_malha', expressao='sorriso_manso')

A malha é um tipo de roupa novo, kind='malha_larga', nas cores top= e pants= da ficha de quem a usa. As funções do corpo que ela completa só agem para esse tipo de roupa,
e a do perfil, só para quem tem perfil_leve=1 no close: em todas as outras pessoas elas chamam a de sempre, seja qual for a ordem dos imports.
Expressões só do close: 'sorriso_manso' (olhos apertados, bochecha alta), 'rosto_calmo' e 'olha_as_maos'."""
import numpy as np
import rosto as R, rosto_lado as RL
import gente_corpo as gc
from gente_tela import RAMPA,rampa
from gente_cores import cabelo,PANO
from gente_elenco import registra
from gente_grades_apoio import J,NUCA,tres_quartos
from gente_cabeca import PARECIDA
from rosto_elenco import _ROUPA_LADO,_lc,_r
from rosto_gente import _braco_dir,_braco_esq
FICHAS=[
 {'id':'moradora_malha','nome':'moradora de malha','resumo':'moça de coque alto, malha creme larga, calça e chinelo claros','canal':'livre','vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
]
rampa('moradora_pele','#3C222A','#7E4A3E','#AE7552','#D3A077','#EBC79F')
rampa('moradora_malha','#6A5247','#A88C6C','#DCC292','#F0DDAE','#FBF2D8')
rampa('moradora_calca','#474A5C','#767D92','#A3ABB9','#C6CCD2','#E2E5E2')
rampa('moradora_chinelo','#33454A','#54736F','#83A79A','#B0CDBE','#D8E8DA')
cabelo('moradora_fio','#1F1115','#3B211D','#5F3826','#8B5A37','#B9854F')

# corpo inteiro: a cabeça. O coque ocupa quatro linhas a mais em cima, por isso y0=12; os olhos ficam na linha de todos
CAB={}
CAB['frente']="""
.......yHHh
......yHHhHh
......HHhHHh
.......hHHh
.....HyHHyHHh
...HHyHHyHHHHhh
..HyHHyHHHyHHHhh
.HyHHyHHhHHyHHHhh
.HyHHHhhShhHHyHhh
.HHHhhSSSSShhHHhhh
.HHhSSSSSSSSShHhhh
.HhSSSSSSSSSSShhh
.HhSSSSSSSSSSsshh
.HSSSSSSSSSSSssh
.HSbbSSSSSbbSssh
.HSwikSSSSwiksdsd
.hSSSSSsSSSSSsdsd
.h.SrSSsSSSrSssd
.h.SSSSrdSSSSssd
.h.SSSSSSSSSSsd
....SSrrrrSSssd
....sSSrrSSssd
.....sSSSSssd
......sSSssd
"""
CAB['lado']="""
............yHHh
...........yHHhHh
...........HHhHHh
............hHHh
.......HyHHyHHHh
.....HyHHyHHyHHhh
....HyHHyHHyHHHHhh
...HyHHyHHyHHHHHhhh
..HyHHyHHyHHHHHHhhh
..HHhHyHHyHHHHHHhhh
..hSShHyHHyHHHHHhhh
..SSSShHHyHHyHHHhhh
..SSSSShHHyHHyHhhh
..SSSSSShHHyHHhhhh
..bbbSSShhHHyHhhhh
..SikSSSHhsSdHhhh
.SSSSSSSHsSssdhhh
SSSSrrSSHsSsddhh
.sSSrSSShssdddh
..SSSSSSHssddd
..rrrSSShsssdd
..srSSSSssssdd
..SSSSSSssssd
...SSSSssssd
"""
CAB['costas']=J("""
.......yHHh
......yHHhHh
......HHhHHh
.......hhhh
.....HyHHyHHh
...HHyHHyHHyHhh
..HyHHyHHyHHyHhh
.HyHHyHHyHHyHHhhh
.HyHHyHHHyHHyHhhhh
.HHyHHyHHHyHHhHhhh
.HyHHHyHHHyHHhhhhh
.HHyHHHyHHyHHhhhhh
.HHHyHHyHyHHhhhhhh
..HHyHHhyHhHhhhhh
..hHHyHHHHhhhhhhh
.SshHHyHHhHhhhhsd
.SshhHHyHhhhhhssd
.dsshhHHhhhhhhsdd
...ssshhhhhhhsdd""",NUCA,".....SSssssdd\n.....SSssssdd")
CAB['3q_costas']=tres_quartos(CAB['costas'],15)

def _eh(c): return c.get('kind')=='malha_larga'
def _tronco(T,E,vista,V):
    """Malha larga de casa: gola canelada redonda, corpo solto que passa do quadril e barra canelada."""
    c=E.c; C=c['top']; R_=RAMPA[C]
    q=E.tela(E.Q)[0][1]; jo=np.mean([E.tela(E.pn[L][1])[0][1] for L in'ed'])-q; ag=float(np.clip(1-jo/16,0,1)) if vista!='lado' else 0.      # agachada: a malha sobe e se recolhe entre as coxas, em vez de virar um saco
    def N(P):
        o=[]
        for x,y in P:
            u=np.clip((y-52)/28,0,1)*ag; o.append(V(44.5+(x-44.5)*(1-.17*u),y-7.5*u))
        return o
    an=tuple(np.round(np.array(V(44.5,56))-np.array([44.5,56])))
    def part(p,r,sh=0.,f=(),lift=0.,sombra=0.): return T.poli(N(p),r,sh,[N(q) for q in f],lift,anc=an,sombra=sombra)
    def fio(p,cor): T.risca(N(p),cor,novo=False)
    if vista=='frente':
        part([(39,38.5),(50,38.5),(57.6,41),(61,48),(61.6,62),(60.4,76),(57,80),(32,80),(28.8,76),(27.6,62),(28.2,48),(31.6,41)],C,-.02,[[(34,57),(40,61)],[(32,67),(38,70)],[(53,57),(58,60.6)],[(50,69),(57,66.6)],[(38,48),(41,51)]])
        part([(31,76.4),(58.6,76.4),(57.6,81.4),(32,81.4)],C,.12,sombra=.12)
        for x in range(33,58,3): fio([(x+.5,77.6),(x+.5,80.6)],R_[2])
        part([(39,36.6),(50,36.6),(50.6,39),(48.4,42.2),(44.5,43.6),(40.6,42.2),(38.4,39)],C,-.10,sombra=.14); part([(40.6,36),(48.6,36),(48.4,38.8),(46.6,40.8),(44.5,41.4),(42.4,40.8),(40.6,38.8)],c['skin'],.16)
    elif vista=='lado':
        part([(41,38),(48.5,37),(54,42),(56.4,52),(56.4,64),(57,76),(54,80.4),(35,80.4),(32.8,76),(32.4,64),(33,52),(37,43)],C,.0,[[(38,59),(45,62.6)],[(36.6,68),(43,71)],[(48,72),(54,69)]])
        part([(34.4,76.4),(56,76.4),(55,81.4),(35,81.4)],C,.13,sombra=.12)
        for x in range(36,55,3): fio([(x+.5,77.6),(x+.5,80.6)],R_[2])
        part([(39.6,37.4),(42,35.4),(48.6,34.8),(50,38.4),(46,40.8),(41,41.4)],C,-.08,sombra=.14)
    else:
        part([(40,38.5),(48,38.5),(57.6,41),(61,48),(61.6,62),(60.4,76),(57,80),(32,80),(28.8,76),(27.6,62),(28.2,48),(31.6,41)],C,.04,[[(35,56),(42,59.4)],[(34,67),(40,69.6)],[(50,66),(57,63)],[(49,55),(55,53)]])
        part([(31,76.4),(58.6,76.4),(57.6,81.4),(32,81.4)],C,.16,sombra=.12)
        for x in range(33,58,3): fio([(x+.5,77.6),(x+.5,80.6)],R_[2])
        part([(39,36.6),(50,36.6),(50.6,39.4),(44.5,41.6),(38.4,39.4)],C,-.08,sombra=.14)
_t0,_b0,_p0=gc.desenha_tronco,gc.braco,gc.perna
def _desenha_tronco(T,E,vista,V,*a,**k): return _tronco(T,E,vista,V) if _eh(E.c) else _t0(T,E,vista,V,*a,**k)
def _braco(T,E,L,shade,parte='tudo'):
    if not _eh(E.c): return _b0(T,E,L,shade,parte)
    c0=E.c; antes=c0.get('_mao'); g=c0.get('membro',1.); Jt=[E.tela(p)[0] for p in E.br[L]]
    def punho(L_,h2,c2,e):       # manga fofa que fecha num punho canelado
        T.tubo(Jt,[(1,5.0*g),(1.5,5.1*g),(1.82,4.5*g)],c0['top'],shade,s0=1.18,s1=1.80,reto=(True,True),dobras=[(1.45,.1,.8,1.6,.22)])
        T.tubo(Jt,[(1.7,3.7*g),(2,3.5*g)],c0['top'],shade+.10,s0=1.78,s1=1.98,reto=(True,True),sombra=.14)
        if antes: antes(L_,h2,c2,e)
    E.c=dict(c0,_mao=punho)
    try: return _b0(T,E,L,shade,parte)
    finally: E.c=c0
def _perna(T,E,L,shade):
    _p0(T,E,L,shade)
    if not _eh(E.c): return
    g=E.c.get('membro',1.)**.8; pts=[E.tela(p)[0] for p in E.pn[L][:3]]       # boca reta e larga, por cima do peito do pé
    T.tubo(pts,[(1.,5.7*g),(1.5,5.7*g),(2.03,6.0*g)],E.c['pants'],shade,s0=1.12,s1=2.0,reto=(True,True),dobras=[(1.5,.2,.7,1.4,.2),(1.86,.1,.6,-1.2,.2)],anc=(round(pts[1][0]-39),round(pts[1][1]-97)))
gc.desenha_tronco,gc.braco,gc.perna=_desenha_tronco,_braco,_perna

# close ----------------------------------------------------------------------------------------------------------------
# o sorriso de verdade aperta os olhos e sobe a bochecha; a calma não tem canto de boca caído nem olho arregalado
R.EXPR.update(sorriso_manso=dict(si=-.4,so=.6,sy=-1.6,ab=.80,inf=1.7,c=3.2,lb=23,tor=0,ang=-3,cab=(0,-1),d=0,olhar=(0,0),boch=.4),
 rosto_calmo=dict(si=0,so=.4,sy=-.6,ab=.92,inf=.3,c=1.7,lb=18,tor=0,ang=0,cab=(0,0),d=0,olhar=(0,0),boch=0),
 olha_as_maos=dict(si=-.2,so=.8,sy=.2,ab=.80,inf=0,c=1.5,lb=17,tor=0,ang=2,cab=(0,3),d=0,olhar=(0,1),boch=0))
PARECIDA.update(sorriso_manso=('feliz',''),rosto_calmo=('neutro',''),olha_as_maos=('neutro',''))      # no corpo inteiro valem estas
def _coque(s,cx,cy,r=11.):
    T=s.T; c=lambda k:[(cx+r*k*np.cos(a),cy+r*.86*k*np.sin(a)) for a in np.linspace(0,2*np.pi,14,False)]
    T.pinta(T.mask(c(1.)),s.pal[1])
    for p,l,n in(([(cx+r*.75,cy+r*.2),(cx+r*.3,cy-r*.75),(cx-r*.5,cy-r*.6),(cx-r*.8,cy+r*.1)],6,2),([(cx-r*.75,cy+r*.1),(cx-r*.4,cy+r*.62),(cx+r*.35,cy+r*.6),(cx+r*.8,cy+r*.1)],6,1),([(cx-r*.3,cy+r*.25),(cx-r*.2,cy-r*.3),(cx+r*.35,cy-r*.2),(cx+r*.2,cy+r*.3)],5,2)): s.mecha(p,l,n)
def _tras(s): _coque(s,3,-53); s.T.pinta(s.T.mask([(-26,-4),(-26,14),(-14,24),(20,24),(31,14),(33,-4)]),s.pal[0])
def _frente(s):
    T=s.T
    sil=T.mask([(-27.4,2),(-31,-4),(-33,-16),(-30,-30),(-20,-39.4),(-6,-43.4),(8,-43.4),(23,-40),(33.4,-31),(37,-17),(35.4,-3),(32.4,3),(31,-4),(29.6,-13),(25,-21),(16,-26.6),(6,-30),(1,-33),(-4,-29.6),(-14,-25.6),(-22,-19.6),(-26,-11)]); T.pinta(sil,s.pal[1])
    for p,l,n in(([(3,-34),(16,-32),(27,-24),(32,-8)],8,1),([(2,-37),(18,-37),(31,-28),(35,-10)],8,1),([(3,-41),(18,-41),(30,-34),(36,-20)],7,1),([(30,-16),(33.4,-8),(32.6,1)],4,1),
                 ([(0,-34),(-12,-31),(-22,-24),(-28,-8)],8,2),([(1,-37),(-14,-36),(-27,-28),(-31,-10)],8,2),([(1,-41),(-12,-41),(-25,-34),(-32,-20)],7,2),([(-27,-16),(-30,-8),(-28.6,1)],4,2)): s.mecha(p,l,n)
    # os fios que escapam do coque
    s.mecha([(-26,-16),(-31.4,-4),(-30.4,10),(-27.4,20)],3.2,2); s.mecha([(31,-12),(35.6,0),(34.4,12),(36.4,19)],2.6,1); s.mecha([(9,-43),(16,-49),(23,-48)],2.2,2)
def _tras_lado(s): _coque(s,20,-51)
def _cabeca_lado(s):
    T=s.T
    sil=[(-23,-19),(-27,-26),(-22,-35.4),(-10,-41.6),(5,-44),(20,-41),(31,-31),(34.4,-17),(32,-3),(26,7),(18,12),(11.4,10),(9.4,-4),(4,-10),(-2,-9),(-4.6,-3),(-8,-6),(-12,-15),(-17,-20)]; T.pinta(T.mask(sil),s.pal[1])
    for p,l,n in(([(16,10),(24,2),(28,-12),(24,-34)],8,1),([(12,4),(19,-6),(22,-20),(22,-38)],8,1),([(8,-8),(14,-18),(18,-30),(21,-42)],8,1),([(-4,-6),(2,-18),(10,-30),(18,-42)],8,2),([(-11,-15),(-4,-25),(6,-34),(16,-43)],7,2),([(-18,-20),(-11,-30),(0,-37),(14,-44)],7,2),([(-24,-21),(-18,-32),(-6,-40),(10,-45)],6,2)): s.mecha(p,l,n)
    s.mecha([(-7,-10),(-9.4,2),(-8,14),(-9.6,22)],3.2,2); s.mecha([(20,8),(23,14),(21,21)],2.4,1); s.mecha([(10,-44),(4,-50),(-3,-50)],2.2,2)
_cranio0=RL.Perfil.cranio
def _cranio(s):
    """Perfil leve: queixo menor e mandíbula que sobe macia até a orelha. Só vale para quem tem perfil_leve no close."""
    if not s.g.get('perfil_leve'): return _cranio0(s)
    T,g=s.T,s.g; s.cam(1,True); q=35.; n=g.get('nariz',0)*1.5
    s.perfil=[(-10,-40),(-20,-35),(-26,-26),(-28,-16),(-28.2,-8),(-26.4,-2.5),(-29,3),(-33.4-n,10.),(-33.8-n,13.2),(-30.6,15.4),(-28.4,17),(-29.4,20.6),(-29.,22.8),(-28.6,25.2),(-26.4,27.6),(-27.2,30.6),(-25.2,q-.8),(-20.6,q+.2),(-13,q-2.6),(-4,q-8.4),(3.6,q-15.6),(8,12),(20,6),(28,-8),(24,-27),(8,-40)]
    s.cara=T.mask(s.perfil); s.tom(s.cara,2,-3,40,46,aj=.20 if T.e<0 else .10)
RL.Perfil.cranio=_cranio
def _canelado(c,pts,cor):
    for a,b in pts: c.T.traco([a,b],cor)
def _tricot(c,cor,x0,x1,y0,y1):
    """Pontinhos do tricô, só um tom abaixo e bem espalhados."""
    P=PANO[cor]
    for k,y in enumerate(np.arange(y0,y1,2.6)):
        for x in np.arange(x0+(k%2)*1.9,x1,3.8):
            c.T.traco([(x,y),(x+.42,y+.62)],P[2],None,(np.abs(c.T.img-P[3]).sum(2)<1e-3)|(np.abs(c.T.img-P[4]).sum(2)<1e-3))
def _roupa(c,v):
    T=c.T; C='moradora_malha'; P=PANO[C]; _braco_dir(c,C,'longa'); _braco_esq(c,C,'longa'); c.pesco(4.5,45)
    c.pano([(38.4,40),(41,43.4),(44.4,44.6),(47.8,43.4),(50.4,40),(56.4,41.4),(60.6,47),(60.4,60),(59.4,76),(30,76),(29.4,60),(29.2,47),(33,41.4)],C,-.02,[[(34,57),(38,60.6),(42,62)],[(32.6,66),(37,69),(41,70)],[(51,56),(54.6,59),(58,61)],[(50,68.6),(54,68),(58,66)]])
    _tricot(c,C,31,58,48,75)
    c.pano([(37.2,39.2),(39.6,38),(41.8,41),(44.4,42.2),(47,41),(49.2,38),(51.6,39.2),(49,44.4),(44.4,46.8),(39.8,44.4)],C,-.08)
    _canelado(c,[((38.8,40.2),(40,42.6)),((40.6,41.4),(41.4,44.2)),((42.6,42.8),(43,45.4)),((44.6,43.2),(44.6,46)),((46.6,42.6),(46.2,45.2)),((48.4,41.2),(47.8,44)),((50,40),(49,42.4))],P[2])
def _x_lado(c):
    P=PANO['moradora_malha']; c.pano([(38.6,41),(40.6,39),(45.4,39.6),(51,35),(54.4,37.6),(50.4,43.4),(44,46),(39.4,44.6)],'moradora_malha',-.10)
    _canelado(c,[((40.4,40.4),(40.8,44)),((43,40.8),(43.4,45)),((45.8,40.6),(46.6,44)),((48.4,38.8),(49.6,42.4)),((50.8,36.8),(52.4,39.8))],P[2]); _tricot(c,'moradora_malha',34,54,48,75)
def _lado(c):                 # o pescoço do estúdio é o mesmo para todos; o desta é mais fino: troca só a primeira forma que ele desenha
    T=c.T; m0=T.mask; n=[0]
    def mask(p,*a,**k):
        n[0]+=1; return m0([(42.2,32),(46.6,29),(47.2,35),(49.4,43),(41.,45),(42.4,38)] if n[0]==1 else p,*a,**k)
    T.mask=mask
    try: _lc('moradora_malha','longa',extra=_x_lado)(c)
    finally: del T.mask
_ROUPA_LADO['moradora_malha']=_lado
PESSOA=dict(cabeca=CAB,
 corpo=dict(skin='moradora_pele',hair='moradora_fio',iris='#5A3A22',top='moradora_malha',pants='moradora_calca',shoe='moradora_chinelo',sleeve='long',kind='malha_larga',larg=.88,ombro=12.4,alt=.965,membro=.84,batom='#B4625A'),
 medida=dict(y0=12,boca=(20,6,9),bl=20,fio='onda',batom=True),
 rosto=dict(pele='moradora_pele',cabelo='moradora_fio',iris='#7A5230',fem=1,perfil_leve=1,sob=2.5,maxilar=-1.6,queixo=35.4,nariz=-.9,labio='#B0605A',frente=_frente,tras=_tras,frente_lado=_cabeca_lado,tras_lado=_tras_lado,roupa=_r('moradora_malha',_roupa),corpo=(.90,1.)))
registra('moradora_malha',**PESSOA)      # outra pessoa com a mesma roupa: registra('outro_id',**{**PESSOA,'corpo':dict(PESSOA['corpo'],top=...)})
