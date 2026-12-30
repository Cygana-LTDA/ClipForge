"""A equipe da Lotus: quatro personagens, A a D, cada um com três roupas. Só dos canais da casa: não são gente livre do acervo.

    from acervo.personagens import equipe
    Ator('equipe_b_blusa', ...); Close('equipe_b_blusa', expressao='feliz')

O id é equipe_<quem>_<roupa>. A pessoa (cabeça, rosto, medidas) fica em PESSOAS; a roupa, em cada `_poe(...)` do fim: roupa nova é mais uma linha dessas.

O que este arquivo acrescenta ao corpo só age em quem tem o campo na ficha; nas outras pessoas chama o de sempre, seja qual for a ordem dos imports:
  mechas=      cabelo comprido, que cai por cima do ombro e das costas (a gradinha da cabeça para no queixo)
  tronco=      {vista: função} no lugar do desenho do tronco
  sem_manga=   ombro e braço à mostra;  manga_larga= manga solta até o cotovelo;  tatuado= antebraços;  perna_larga= boca da calça, em px"""
import numpy as np
import gente_corpo as gc
from gente_tela import RAMPA,rampa,hexs
from gente_cores import cabelo,PANO,FIO_CLOSE
from gente_elenco import registra
from gente_grades_apoio import J,NUCA,tres_quartos
from rosto_elenco import _ROUPA_LADO,_bib,_lc,_paleto,_r,camisa,lb
from rosto_gente import DOBRAS,RED,_braco_dir,_braco_esq
FICHAS=[
 {'id':'equipe_a_linho','nome':'equipe A: camisa de linho','resumo':'pessoa A da equipe da Lotus; camisa de linho preta e calça preta','canal':['lotus','pixel','atomx','shiva','irisac','cygana'],'vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
 {'id':'equipe_a_polo','nome':'equipe A: polo da Lotus','resumo':'pessoa A da equipe da Lotus; polo da Lotus e calça preta','canal':['lotus','pixel','atomx','shiva','irisac','cygana'],'vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
 {'id':'equipe_a_moletom','nome':'equipe A: moletom','resumo':'pessoa A da equipe da Lotus; moletom bordô, jeans e tênis','canal':['lotus','pixel','atomx','shiva','irisac','cygana'],'vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
 {'id':'equipe_b_blusa','nome':'equipe B: blusa vermelha','resumo':'pessoa B da equipe da Lotus; blusa vermelha transpassada, crachá e calça preta','canal':['lotus','pixel','atomx','shiva','irisac','cygana'],'vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
 {'id':'equipe_b_polo','nome':'equipe B: polo da Lotus','resumo':'pessoa B da equipe da Lotus; polo da Lotus e calça preta','canal':['lotus','pixel','atomx','shiva','irisac','cygana'],'vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
 {'id':'equipe_b_jardineira','nome':'equipe B: jardineira','resumo':'pessoa B da equipe da Lotus; jardineira jeans, camiseta branca e tênis','canal':['lotus','pixel','atomx','shiva','irisac','cygana'],'vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
 {'id':'equipe_c_verde','nome':'equipe C: blusa verde','resumo':'pessoa C da equipe da Lotus; blusa verde de um ombro, jeans claro largo e tênis','canal':['lotus','pixel','atomx','shiva','irisac','cygana'],'vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
 {'id':'equipe_c_polo','nome':'equipe C: polo da Lotus','resumo':'pessoa C da equipe da Lotus; polo da Lotus, jeans e tênis','canal':['lotus','pixel','atomx','shiva','irisac','cygana'],'vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
 {'id':'equipe_c_blazer','nome':'equipe C: blazer','resumo':'pessoa C da equipe da Lotus; blazer creme e calça preta','canal':['lotus','pixel','atomx','shiva','irisac','cygana'],'vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
 {'id':'equipe_d_marrom','nome':'equipe D: camiseta marrom','resumo':'pessoa D da equipe da Lotus; camiseta marrom e calça preta larga','canal':['lotus','pixel','atomx','shiva','irisac','cygana'],'vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
 {'id':'equipe_d_polo','nome':'equipe D: polo da Lotus','resumo':'pessoa D da equipe da Lotus; polo da Lotus, calça preta e tênis','canal':['lotus','pixel','atomx','shiva','irisac','cygana'],'vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
 {'id':'equipe_d_vestido','nome':'equipe D: vestido','resumo':'pessoa D da equipe da Lotus; vestido terracota e tênis','canal':['lotus','pixel','atomx','shiva','irisac','cygana'],'vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'},
]
# cores: cinco tons, da sombra à luz ------------------------------------------------------------------------------------------------
rampa('equipe_pele_a','#40242E','#86503F','#B67A60','#D9A888','#EBC8A8'); rampa('equipe_pele_b','#3E2530','#84503F','#B67C5E','#DCAA86','#EECBA8')
rampa('equipe_pele_c','#3E242A','#844E3C','#B67C5A','#DBA981','#EECAA4'); rampa('equipe_pele_d','#36201F','#6E3F2E','#A06A49','#C88E66','#DEAE86')
rampa('equipe_linho','#0B0D12','#171A21','#252931','#363B44','#4C525B'); rampa('equipe_bordo','#17070D','#34101B','#561A2B','#76293C','#94475A')
rampa('equipe_vermelho','#2A060C','#5C0E16','#8E1720','#B4232A','#CE4540'); rampa('equipe_branco','#5A5664','#8E8A92','#BFBBB8','#E0DCD2','#F4F0E6')
rampa('equipe_verde','#06120F','#0E2A25','#184339','#25594C','#3E7565'); rampa('equipe_creme','#5C4C46','#97836F','#C8B394','#E4D4B4','#F4EAD2')
rampa('equipe_marrom','#160D0B','#2E1D18','#4A3027','#644438','#805E4E'); rampa('equipe_terracota','#3A1410','#6E2A1C','#A2482C','#C4683F','#DC8E62')
rampa('equipe_jeans','#0E1420','#1C2A40','#2E4260','#456084','#6884A4'); rampa('equipe_jeans_claro','#3A4452','#66778A','#93A5B4','#B9C7CF','#D8E0E0')
FIO=dict(a=('#130D0C','#2A1E18','#46342A','#67503F','#8A7058'),b=('#0A080B','#171216','#292023','#453637','#6A5552'),
 c=('#5E3D1C','#94682C','#C49440','#E0BA60','#F4DC94'),d=('#0D0809','#1D1312','#33231D','#54392A','#7C583C'))
DOURADO=hexs('#3E2412','#6A421E','#94632E','#BA8642','#D8A95E')      # as mechas claras
for _q,_c in FIO.items(): cabelo('equipe_fio_'+_q,*_c); rampa('equipe_fio_'+_q,*_c)      # o cabelo comprido é pintado como pano, na mesma cor
rampa('equipe_fio_dourado','#3E2412','#6A421E','#94632E','#BA8642','#D8A95E')
TINTA=hexs('#55454A')[0]; PRATA=hexs('#D9D4CC')[0]; ARO=hexs('#8E878E')[0]

# corpo inteiro: a cabeça (letras em gente_grades.py) --------------------------------------------------------------------------------
CAB={}
def _por_fio(L,fio): return '\n'+'\n'.join('.'*a+fio[a:b] for a,b in L)+'\n'      # cabelo liso visto de trás: a mesma letra desce a coluna inteira
_LISA=_por_fio([(5,12),(3,14),(2,16),(1,17),(1,18)]+[(1,19)]*16,'.HyHHyHHHyHHHhHhhhh')
CAB['a']={'frente':"""
.....HyyHyHH
...yHHyHHyHHHh
..HyyHHyHHHyHHHhh
.yHyHHyHHHyHHHHhhh
.HHyHHHyHHHHhHHhhh
.HyHHHhHHHHHHhHhhh
.hHHhHssSShHhHHhhh
..hHSSSSSSSShhhhh
..hSSSSSSSSSSshhh
..hSSSSSSSSSSsshh
..SSSSSSSSSSSsshh
..SbbbSSSSbbbsshd
..SwikSggSwikggsd
..SgggSsSSgggssdsd
..SSSSSsSSSSSsdd
..SSSSSrdSSSSssd
...SSbbbbbbSSsd
...SSSrrrrSSssd
...sSSSbbSSSssd
....sSbbbbSssd
.....sbBBbssd
......bbbbsd
""",'lado':"""
.....HyyHyHH
...yHHyHHyHHHh
..HyyHHyHHHyHHHhh
.yHyHHyHHHyHHHHhhh
.HHyHHHyHHHHhHHhhhh
.hHyHHHhHHHHHhHhhhh
..hHHhHHHHHhHHhhhhh
..SShhHHHHHHhhhhhh
..SSSSSHHHHhhhhhhh
..SSSSSSHHhhhhhhh
..SSSSSSShHhhhhhh
..bbbSSSSShhhhhh
..SikggggggSdhhhh
.SSggSSSSssSsdhhh
SSSSrSSSssSddhhh
.sSSrSSSsssddhh
..bbbbSSSsssdd
..rrrSSSSssdd
..SbSSSSSsssd
..bbbSSSSssd
..bBBbSSssd
...bbbsss
""",'costas':J(""".....HyyHyHH
...yHHHyyHHHHh
..HyyHHHHyHHHHhhh
.yHHHyyHHHhHHHhhhh
.HHyyHHHyyHHhHhhhh
.HyyHHhHHHyHHhhhhh
.HHHHyyHhHHHHhhhhh
..HyyHHyyHHhHhhhh
..yHHHhHHyHHhhhhh
..HHyyHHhHHHhhhhh
..hHHHyHHHhHhhhhh
.SshHhHHhHhhhhhsd
.SshhHhhHhhhhhhsd
.dshhhhHhhhhhhhdd
...Sshhhhhhhhsd
...SSssshhhsssd""",NUCA)}
CAB['b']={'frente':"""
.....HHyHHHh
...HHyyHHHHHhh
..HHyyHHHHHHHHhh
.HHyyHHHHHHHHHhhh
.HyyHHHHHHHHHHHhhh
.HyHHHHHHHHHHHhhhh
.HHHyHHHyHHHHHhhhh
.HHyHHHyHHHyHHhhhh
.HhHHhHHHhHHhHhhhh
.HhhShhShhShhshhhh
.HhbbbSSSSbbbshhhh
.HhwikSSSSwiksshhh
.HhSSSSsSSSSSsshhh
.HhSSSSsSSSSSsshhh
.HhSSSSrdSSSSsdhhh
.HHsSSSSSSSSssdhhh
.HHhSSrrrrSSsdhhhh
.HHhsSSrrSSssdhhhh
.HHhhsSSSSSsdhhhhh
.HyHhhsSSSsdhhhhhh
.HyHHh.ssdd.hhhhhh
""",'lado':"""
......HHHHHH
....HHyyHHHHHhh
..HHyyHHHHHHHHhhh
..HyyHHHHHHHHHHhhh
..yyHHHHHHHHHHHHhhh
..yHHHHHHHHHHHHHhhh
..HHHHHHyHHHHHHHhhh
..HHHHHHyHHHHHHHhhhh
..hHhHHHyHHHHHHHhhhh
..SShShHHyHHHHHHhhhh
..bbbSSHHyHHHHHhhhhh
..SikSSHHyHHHHHhhhhh
.SSSSSSsHHyHHHHhhhhh
SSSSSSSsHHyHHHHhhhhh
.sSSSSSsHHHyHHHhhhhh
..SSSSSsHHHyHHhhhhhh
..rrrSSsHHHHHHhhhhhh
..srSSSsHHHHHhhhhhhh
..SSSSSsHHHHHhhhhhhh
...SSSsdHHHHHhhhhhhh
....ssd.HHHHhhhhhhhh
""",'costas':_LISA}
_LISO="""
......HHyyHH
....HyyHhHyHHh
...HyyHHhHHyHHh
..HyyHHhhhHHyHHh
..HyHHhSShHHHyHhh
..HyHhSSSSShHHyhh
.HyHhSSSSSSSshHHhh
.HyHSSSSSSSSsshHhh
.HyHSSSSSSSSSshHhh
.HyHSSSSSSSSSssHhh
.HybbbSSSSbbbssHhh
.HywikSSSSwiksdHhh
.HySSSSsSSSSSsdHhh
.HySSSSsSSSSSsdHhh
.HyHSSSrdSSSssdHhh
.HyHSSSSSSSSssHHhh
.HyHsSrrrrSSsdHHhh
.HyHHsSrrSSssdHHhh
.HyyHhsSSSSsdhHHhh
.HyyHhhsSSsdhhHHhh
.HyyHh..ssdd.hHHhh
"""
_LISO_LADO="""
......HHHHHH
....HHyyHHHHHhh
...HyyHHHHHHHHhhh
..HyyHHHHHHHHHHhhh
..HyHHHHHHHHHHHHhhh
..SHHyHHHHHHHHHHhhh
..SSHHyHHHHHHHHHhhh
..SSShHHyHHHHHHHhhhh
..SSSSHHyHHHHHHhhhhh
..SSSSSHHyHHHHHhhhhh
..bbbSSHHyHHHHHhhhhh
..SikSSHHyHHHHHhhhhh
.SSSSSSsHHyHHHHhhhhh
SSSSSSSsHHyHHHHhhhhh
.sSSSSSsHHHyHHHhhhhh
..SSSSSsHHHyHHhhhhhh
..rrrSSsHHHHHHhhhhhh
..srSSSsHHHHHhhhhhhh
..SSSSSsHHHHHhhhhhhh
...SSSsdHHHHHhhhhhhh
....ssd.HHHHhhhhhhhh
"""
CAB['c']={'frente':_LISO,'lado':_LISO_LADO,'costas':CAB['b']['costas']}
CAB['d']={'frente':"""
......HHyyHH
....HyyHhHyHHh
...HyyHHhHHyHHh
..HyyHHhhhHHyHHh
..HyHHhSShHHHyHhh
..HyHhSSSSShHHhhh
.HyHhSSSSSSSshHhhh
.HyHSSSSSSSSsshhhh
.HyhSSSSSSSSSshhhh
.HyhSSSSSSSSSsshhh
.HybbbSSSSbbbsshhh
.HywikSSSSwiksdhhh
.HmSSSSsSSSSSsdmhh
.HmSSSSsSSSSSsdmhh
.HmSSSSrdSSSSsdmhh
.HmmSSSSSSSSssdmhh
.HymSSrrrrSSssdmhh
.HymmSSrrSSssdmmhh
.HyHmsSSSSSsdmmhhh
.HyHmmsSSSsdmmhhhh
.HyyHmm.ssdd.mhhhh
""",'lado':_LISO_LADO.replace('SSsHHyH','SSsmHyH').replace('SSsHHHyH','SSsmmHyH').replace('SSsHHHHH','SSsmmHHH').replace('SsdHHHHH','SsdmmHHH'),'costas':CAB['b']['costas']}
for _q,_o in (('a',12),('b',11),('c',11),('d',11)): CAB[_q]['3q_costas']=tres_quartos(CAB[_q]['costas'],_o)

# cabelo comprido --------------------------------------------------------------------------------------------------------------------
# cada item, em px a partir do pé do pescoço (x para a direita, y para baixo; de lado, a frente é a esquerda):
#   ('fio', [três pontos], [três meias larguras], sombra, cor)      ('pano', contorno, sombra, [dobras], cor)
def _fio(q,p,l,s=0.,cor=None): return ('fio',p,l,s,cor or 'equipe_fio_'+q)
def _manto(q,L,larg=8.6,s=.04,x=0.):
    """O cabelo solto nas costas, com a ponta irregular."""
    a=larg; p=[(-a+.4,-7),(a-.4,-7),(a+.6,4),(a+.4,L-5),(a-1.4,L-1),(a-3,L-2.6),(2.6,L+.6),(.4,L-1.4),(-2.6,L+.8),(-a+3.4,L-1.6),(-a+1.2,L+.2),(-a-.6,L-5),(-a-.6,4)]
    d=[[(-a+2,-4),(-a+1.4,L*.5),(-a+2.4,L-3)],[(-a*.45,-5),(-a*.5,L*.45),(-a*.36,L-3)],[(a*.1,-4),(a*.14,L*.5),(a*.02,L-2)],[(a*.55,-5),(a*.62,L*.4),(a*.5,L-3)]]
    return ('pano',[(u+x,v) for u,v in p],s,[[(u+x,v) for u,v in f] for f in d],'equipe_fio_'+q)
def _de_lado(q,L,s=.03):
    p=[(-2.4,-8),(8.6,-8),(9.8,3),(9.6,L*.6),(8.6,L-1),(6.4,L-2.4),(4.6,L+.4),(2.4,L-1.6),(.6,L),(-1.2,L*.6),(-3.2,5)]
    return ('pano',p,s,[[(0,-6),(-.6,6),(1.4,L-3)],[(3,-7),(3.4,L*.4),(4.2,L-2)],[(6,-6),(7,L*.4),(6.6,L-3)]],'equipe_fio_'+q)
MECHAS=dict(
 b=dict(frente=[_fio('b',[(-6.8,-6),(-8.6,5),(-7.,14.5)],(2.4,3.7,1.7),-.02),_fio('b',[(6.6,-6),(8.6,5),(7.6,14.)],(2.6,3.5,1.6),.26)],lado=[_de_lado('b',10),_fio('b',[(-1.6,-4),(-3.6,6),(-5.4,14)],(2.2,2.5,1.2),.02)],costas=[_manto('b',10,9.)]),
 c=dict(frente=[_fio('c',[(-6.8,-6),(-7.4,9),(-6.8,23)],(2.4,3.6,2.5),-.02),_fio('c',[(6.6,-6),(8.2,9),(7.6,23)],(2.6,3.5,2.4),.24)],lado=[_de_lado('c',21),_fio('c',[(-1.6,-4),(-3.4,8),(-3.6,21)],(2.2,2.4,1.5),.0)],costas=[_manto('c',22,8.8,.13)]),
 d=dict(frente=[_fio('d',[(-6.8,-6),(-8.4,7),(-7.4,18.5)],(2.4,4.2,1.8),-.02),_fio('d',[(-4.8,-3),(-5.8,8),(-6.,17)],(1.,1.3,.8),.0,'equipe_fio_dourado'),_fio('d',[(-9.6,8),(-9.4,13),(-8.6,18.6)],(.4,1.,.6),.1,'equipe_fio_dourado'),_fio('d',[(6.8,-6),(8.,0),(8.2,4.4)],(2.4,2.8,1.8),.28),_fio('d',[(5.2,-3),(6.2,0),(6.8,3.6)],(.7,.9,.6),.12,'equipe_fio_dourado')],
  lado=[_de_lado('d',19),_fio('d',[(1.4,4),(2.2,11),(3.4,18.6)],(.5,1.1,.7),.0,'equipe_fio_dourado'),_fio('d',[(6.6,6),(7.2,12),(6.6,17.4)],(.5,1.,.6),.12,'equipe_fio_dourado')],
  costas=[_manto('d',21,8.8,.08),_fio('d',[(-6.4,6),(-6.8,12),(-6.2,19)],(.5,1.1,.7),.0,'equipe_fio_dourado'),_fio('d',[(-1.4,9),(-1.8,14),(-1.6,20)],(.4,1.,.6),.06,'equipe_fio_dourado'),_fio('d',[(4.4,7),(4.8,13),(4.2,18.6)],(.5,1.,.6),.14,'equipe_fio_dourado')]))
_c0,_t0,_b0,_p0=gc.desenha_cabeca,gc.desenha_tronco,gc.braco,gc.perna
def _cabeca(T,quem,spec,x,y,vista='frente',boca=0,olhar=(0,0),piscar=False,expr='neutro',vert=0,mecha=0,ang=0.,espelho=False):
    """O cabelo comprido cai a prumo mesmo com a cabeça torta; deitada, ele acompanha a cabeça."""
    M=spec.get('mechas')
    if M:
        e=-1 if espelho else 1; a=np.radians(ang if abs(ang)>45 else ang*.3); ca,sa=np.cos(a),np.sin(a)
        def P(u,v): u=e*u+mecha*.09*max(v,0); return (x+u*ca-v*sa,y+u*sa+v*ca)
        an=(round(x-44.5),round(y-36))
        for tipo,p,*r in M['costas' if vista in('costas','3q_costas') else vista]:
            if tipo=='fio': l,s,cor=r; T.tubo([P(*q) for q in p],list(zip((0,1,2),l)),cor,s,anc=an,sombra=.14,dobras=())
            else: s,d,cor=r; T.poli([P(*q) for q in p],cor,s,[[P(*q) for q in f] for f in d],anc=an,sombra=.14)
    return _c0(T,quem,spec,x,y,vista,boca,olhar,piscar,expr,vert,mecha,ang,espelho)

# roupa no corpo inteiro ---------------------------------------------------------------------------------------------------------------
def _tronco(T,E,vista,V,*a,**k):
    f=E.c.get('tronco',{}).get(vista)
    if not f: return _t0(T,E,vista,V,*a,**k)
    N=lambda pts:[V(*p) for p in pts]; an=tuple(np.round(np.array(V(44.5,56))-np.array([44.5,56])))
    def part(pts,r,sh=0.,folds=(),lift=0.,sombra=0.): return T.poli(N(pts),r,sh,[N(q) for q in folds],lift,anc=an,sombra=sombra)
    def px(pts,cor,fio=None): T.px([tuple(np.floor(np.array(V(x+.5,y+.5))+1e-6)) for x,y in pts],cor,None if fio is None else N([(x+.5,y+.5) for x,y in fio]))
    def fio(pts,cor): T.risca(N(pts),cor,novo=False)
    f(part,px,fio,E.c)
def _braco(T,E,L,shade,parte='tudo'):
    c0=E.c
    if not(c0.get('sem_manga') or c0.get('manga_larga') or c0.get('tatuado')): return _b0(T,E,L,shade,parte)
    g=c0.get('membro',1.); Jt=[E.tela(p)[0] for p in E.br[L]]; antes=c0.get('_mao'); c=dict(c0); tubo=T.tubo; curta=c0['sleeve']!='long'
    def pulso(L_,h2,c2,e):       # entre o braço e a mão
        if c0.get('tatuado') and curta:
            k=0 if L=='e' else 3; pt=[(1.16+.085*i,.18+.64*(((i+k)*37)%11)/10,TINTA) for i in range(8)]
            tubo(Jt,[(1.,3.3*g),(1.25,3.35*g),(1.6,2.8*g),(2,2.2*g)],c0['skin'],shade-.02,s0=1.08,s1=1.94,reto=(True,True),pontos=pt)
        if c0.get('manga_larga'): tubo(Jt,[(0,5.4*g),(.6,5.9*g),(1.2,6.9*g)],c0['top'],shade,s0=0.,s1=1.14,reto=(False,True),dobras=[(.55,.35,1.,1.8,.24),(.92,.1,.8,-1.4,.22)],sombra=.16)
        if antes: antes(L_,h2,c2,e)
    c['_mao']=pulso
    if c0.get('sem_manga'):      # a manga some e o ombro ganha a curva dele
        c['manga']='_nada'
        def so_pele(J,larg,r,*a,**k): return tubo(J,[(0,4.3*g),(.35,3.9*g)]+[q for q in larg if q[0]>.6],r,*a,**{**k,'s0':0.,'reto':(False,False)}) if k.get('s0')==.35 else None if r=='_nada' else tubo(J,larg,r,*a,**k)
        T.tubo=so_pele
    E.c=c
    try: return _b0(T,E,L,shade,parte)
    finally:
        E.c=c0
        if 'tubo' in vars(T): del T.tubo
def _perna(T,E,L,shade):
    _p0(T,E,L,shade); b=E.c.get('perna_larga')
    if not b: return
    g=E.c.get('membro',1.)**.8; pts=[E.tela(p)[0] for p in E.pn[L][:3]]
    T.tubo(pts,[(0,6.7*g),(1.,5.6*g+(b-5.6)*.4),(1.5,5.4+(b-5.4)*.8),(2.06,b)],E.c['pants'],shade,s0=.7,s1=2.06,reto=(True,True),dobras=[(1.3,.2,.7,1.4,.2),(1.84,.1,.6,-1.2,.2)],anc=(round(pts[1][0]-39),round(pts[1][1]-97)))
gc.desenha_cabeca,gc.desenha_tronco,gc.braco,gc.perna=_cabeca,_tronco,_braco,_perna

CORPO=gc.CORPO
def t_polo(part,px,fio,c):
    """A polo da Lotus, como a do personagem do canal, sem a corrente e a tatuagem dele."""
    r=RAMPA['red']; part(CORPO,'black',.04,gc.DOBRAS); part([(39,37),(44.5,46),(41,48),(36,40)],'black',-.18); part([(49,37),(44.5,46),(48,48),(52,40)],'black',-.02); part([(41,37.5),(48,37.5),(44.6,45)],c['skin'],.16)
    fio([(36,41),(41,48),(44,45)],r[3]); fio([(52,41),(48,48),(45,45)],r[3]); px([(44,y) for y in range(46,52)],RAMPA['black'][0],[(44,46),(44,51)]); px([(51,50),(52,49),(53,50),(52,50),(50,51),(54,51),(51,51),(52,51),(53,51)],r[3])
def t_lisa(part,px,fio,c):
    part(CORPO,c['top'],.03,gc.DOBRAS); part([(40,37),(48.6,37),(47.6,41),(44.4,42.6),(41,41)],c['skin'],.12); fio([(39.6,38.6),(41.4,42),(44.4,43.2),(47.4,42),(49.2,38.6)],RAMPA[c['top']][1])
def _cracha(part,px,fio):
    fio([(39.6,39),(41,48),(44,60)],RAMPA['black'][1]); fio([(40.6,39),(42,48),(44.6,60)],RAMPA['black'][2]); fio([(49.4,39),(48,48),(45,60)],RAMPA['black'][0]); fio([(48.6,39),(47.2,48),(44.6,60)],RAMPA['black'][1])
    part([(41.6,60),(47.6,60),(47.6,69),(41.6,69)],'black',-.06,sombra=.16); px([(44,62),(43,63),(44,63),(45,63)],RED[3]); px([(43,66),(44,66),(45,66)],RAMPA['equipe_branco'][3],[(43,66),(45,66)])
def t_blusa(part,px,fio,c):
    t=c['top']; part([(39,38.5),(49.4,38.5),(57,41),(60.6,48),(60,60),(57,66),(56.6,73.5),(33,73.5),(32,66),(29.6,60),(29.6,48),(33,41)],t,.02,[[(35,56),(41,62)],[(52,54),(47,62)],[(34,63),(39,67)],[(55,60),(50,66)]])
    part([(39.6,37),(49.4,37),(47.6,45),(44.6,52),(41.4,45)],c['skin'],.10); fio([(39.4,38),(41.2,45),(45,53),(50,61)],RAMPA[t][1]); fio([(49.6,38),(47.8,45),(44.8,51.4)],RAMPA[t][4])
    part([(33,66.4),(56.8,66.4),(56.4,74.4),(33.2,74.4)],t,.10,[[(35,69),(44,70.4)],[(46,71),(55,69.6)]]); _cracha(part,px,fio)
def t_blusa_l(part,px,fio,c):
    t=c['top']; part([(41,38),(48.5,37),(53.6,42),(55.6,51),(54.6,61),(52.6,67),(52.8,74),(36.4,74),(36.4,67),(34,61),(33.8,52),(37,43)],t,.05,[[(39,58),(45,62)],[(38,64),(43,66)],[(48,58),(53,55)]]); part([(40.6,36.6),(46,36.4),(43.6,41),(40.4,44.6),(39,41)],c['skin'],.10)
    part([(36.4,66.6),(52.8,66.6),(52.6,74.4),(36.4,74.4)],t,.10,[[(38,70),(49,69)]]); part([(51.4,67),(55.8,64.6),(56,70),(52,70.4)],t,-.04); part([(52,70),(55,71),(55.4,79),(53,78)],t,.10)
    fio([(41,41),(37.4,50),(36.2,60)],RAMPA['black'][1]); part([(34.4,60),(36.4,60),(36.4,68.6),(34.4,68.6)],'black',-.1)
def t_blusa_c(part,px,fio,c):
    t=c['top']; part([(40,38.5),(48.6,38.5),(57,41),(60.6,48),(60,60),(57,66),(56.6,73.5),(33,73.5),(32,66),(29.6,60),(29.6,48),(33,41)],t,.04,[[(35,56),(41,60)],[(50,60),(56,57)],[(36,63),(42,66)]]); part([(39.6,36.5),(49.4,36.5),(48.4,40),(44.5,42),(40.6,40)],c['skin'],.16)
    part([(33,66.4),(56.8,66.4),(56.4,74.4),(33.2,74.4)],t,.12); part([(44,69),(38,65.6),(37.4,71),(43.6,71)],t,-.10,sombra=.14); part([(45,69),(51,65.6),(51.6,71),(45.4,71)],t,.04,sombra=.14); part([(43,71),(45,71),(42.6,81),(40,80)],t,.02,sombra=.12); part([(45,71),(46.8,71),(49,80),(46.6,81)],t,.16,sombra=.12)
_COLO=[(40,38.5),(48.6,38.5),(56,41),(59.6,46.4),(58.8,54),(31.4,54),(30.6,46.4),(34,41)]
def _um_ombro(m):      # m: de costas a alça está do outro lado da tela
    x=(lambda p:[(89-a,b) for a,b in p[::-1]]) if m else (lambda p:p)
    def f(part,px,fio,c):
        t=c['top']; part(_COLO,c['skin'],.04); part(x([(33.2,41.2),(37.6,39.2),(41,44),(46,48),(52,50.4),(58.6,51.4),(58.8,60),(57,75),(32.6,75),(31.4,60),(30.6,48)]),t,.03,[x(q) for q in ([(35,56),(41,60)],[(34,65),(40,68)],[(52,58),(56.6,55.6)],[(50,69),(56,66)])])
        fio(x([(38,40),(41.2,44.4),(46,48.4),(52,50.8),(58.4,51.8)]),RAMPA[t][4 if not m else 3])
        if not m: fio([(40.6,43.4),(43,44.4)],RAMPA[c['skin']][2]); fio([(46.4,44.4),(49.4,43.2)],RAMPA[c['skin']][2])
    return f
def t_um_ombro_l(part,px,fio,c):
    part([(41,38),(48.5,37),(53,42),(54,51),(53,55),(36,55),(35,51),(37,43)],c['skin'],.06); part([(35.4,50.6),(41,48.6),(48,48.4),(53.8,50),(52.4,62),(53,75),(36,75),(35.2,63),(34.6,53)],c['top'],.05,[[(40,60),(46,63)],[(39,67),(45,70)]]); fio([(35.4,51),(41,49),(48,48.8),(53.6,50.4)],RAMPA[c['top']][4])

# close: cabelo ------------------------------------------------------------------------------------------------------------------------
def _com(s,pal,f):
    p=s.pal; s.pal=pal
    try: f()
    finally: s.pal=p
def cab_a(s):
    T=s.T; T.pinta(T.mask([(-27.4,2),(-31,-8),(-33,-20),(-36,-32),(-32,-44),(-23,-51),(-14,-57),(-3,-55),(8,-59),(19,-54),(30,-51),(37,-41),(39.6,-30),(38,-18),(37,-6),(33.4,3),(30.6,1),(29.6,-9),(27,-18),(20,-24),(9,-23),(-2,-26),(-13,-24.6),(-21,-20),(-26,-11)]),s.pal[1])
    for p,l,n in(([(31,-14),(36,-8),(33,2)],4.4,1),([(-28,-15),(-31.4,-8),(-28.4,1.6)],4,2),([(28,-19),(37,-22),(39,-32),(31,-44)],9,1),([(22,-24),(33,-29),(33,-41),(20,-51)],9,1),([(14,-24),(26,-31),(24,-46),(9,-55)],10,1),([(6,-24.6),(18,-31),(15,-47),(0,-54)],10,2),([(-2,-26),(9,-33),(4,-49),(-10,-54)],10,2),([(-10,-24.6),(0,-34),(-7,-49),(-20,-50.6)],10,2),([(-17,-22),(-9,-33),(-17,-45),(-30,-43)],9,3),([(-23,-17),(-19,-28),(-26,-38),(-35,-33)],8,3),([(-26,-12),(-28,-20),(-33,-25)],5,2),
      ([(-12,-25),(-7,-19),(-1,-23)],4,2),([(2,-25),(7,-18.6),(13,-22)],4,2),([(15,-23.6),(20,-18.6),(25,-21)],4,1)): s.mecha(p,l,n)
    s.cam(1.2,True); q=s.g.get('queixo',36); m=T.mask([(-10,30),(-5,31.4),(-1,30.6),(3,31.4),(8,30),(10,34),(7,q+1.6),(2,q+4),(-4,q+4),(-9,q+1.6),(-12,34)])&~s.mb; T.pinta(m,s.pal[1]); s.pelos(m,s.pal,[(-8,31,.6,5,2),(-4,32,.4,6,2),(0,32,0,6,2),(4,32,-.4,6,1)],1.8)
    s.cam(1.25)
    for x0,l in((-14,9.6),(13,10)): T.traco([(x0-l,-5),(x0-l*.98,2),(x0-l*.76,7.6),(x0,8.6),(x0+l*.76,7.6),(x0+l*.98,2),(x0+l,-5)],ARO,1.7); T.traco([(x0-l,-5),(x0,-5.8),(x0+l,-5)],ARO*.8,1.7); T.forma([(x0-l*.6,1.4),(x0-l*.6+2.4,1.4),(x0-l*.6+2.4,3.8),(x0-l*.6,3.8)],PRATA,suave=False)
    T.traco([(-4.4,-2.4),(-.6,-3.8),(3,-2.4)],ARO,1.9); T.traco([(23,-3.6),(30,-4),(35,-3)],ARO*.75,1.9); T.traco([(-23.6,-3.6),(-29,-3.2)],ARO,1.9)
def lado_a(s):
    T=s.T; T.pinta(T.mask([(-21,-19),(-29,-24),(-34,-33),(-31,-44),(-20,-51),(-8,-56),(4,-54),(15,-55),(27,-48),(36,-38),(39,-22),(36,-6),(30,8),(23,17),(16,18),(12,12),(10,0),(8,-7),(2,-10),(-3,-8),(-4,1),(-8,-1),(-9,-12),(-14,-18)]),s.pal[1])
    for p,l,n in(([(17,16),(22,8),(23,0),(20,-8)],7,1),([(24,10),(32,0),(35,-12),(30,-24)],9,1),([(14,2),(15,-6),(10,-14)],6,1),([(-6,0),(-6,-8),(-3,-15)],3.6,1),([(26,-10),(37,-20),(35,-34),(25,-44)],10,1),([(15,-10),(27,-20),(27,-36),(14,-50)],11,1),([(6,-12),(18,-22),(18,-40),(4,-51)],11,2),([(-3,-11),(9,-22),(8,-42),(-8,-52)],11,2),([(-10,-14),(0,-24),(-2,-42),(-20,-47)],10,2),([(-16,-18),(-9,-27),(-14,-40),(-30,-38)],10,2),([(-22,-19),(-18,-26),(-24,-34),(-33,-31)],7,3)): s.mecha(p,l,n)
    s.cam(1); T.traco([(-31,-4.4),(-31.4,2),(-28.4,7.6),(-22,8),(-19.6,3),(-19.4,-4.4)],ARO,1.7); T.traco([(-31,-4.4),(-19.4,-4.6),(-8,-4.2),(4,-3)],ARO*.8,2.)
def _brilho(s,m,p):
    """A faixa de luz do cabelo liso, em pentes de poucos pixels."""
    T=s.T; x=np.floor(T.xx-T.ox); T.pinta(T.mask(p)&(x%5>1),s.pal[4],m,False)
def _metal(s):
    T=s.T; s.cam(1.4); T.traco([(-2.6,14.6),(-1.6,17),(.2,17.4),(2,17),(2.8,14.6)],PRATA*.94,1.5); s.cam(1.2,True); T.forma([(-2,29.4),(.4,29.4),(.4,31.8),(-2,31.8)],PRATA,suave=False)
def tras_b(s): s.T.pinta(s.T.mask([(-32,-10),(-40,20),(-42,52),(-20,62),(24,62),(46,52),(45,20),(38,-10)]),s.pal[0])
def cab_b(s):
    T=s.T; e=T.mask([(-10,-42),(-24,-38),(-33,-28),(-37,-12),(-38,8),(-42,28),(-48,48),(-50,66),(-44,82),(-36,92),(-29,86),(-25,74),(-22,58),(-22,40),(-26,24),(-28,8),(-26.6,-6),(-24,-16),(0,-20),(2,-42)]); d=T.mask([(2,-43),(16,-42),(30,-37),(39,-26),(42.6,-10),(43,8),(47,28),(53,48),(55,66),(49,82),(42,90),(34,85),(29,72),(26,56),(27,40),(31,24),(33,8),(31.6,-6),(28,-16),(0,-20)])
    T.pinta(e,s.pal[1]); T.pinta(d,s.pal[1])
    for p,l,n in(([(-22,-36),(-34,-18),(-34,8),(-43,34)],9,2),([(-34,0),(-36,22),(-46,46),(-43,76)],10,2),([(-31,4),(-31,26),(-36,50),(-33,88)],9,2),([(-28,8),(-27,28),(-25,46),(-29,72)],7,1),([(-40,34),(-48,50),(-48,66),(-39,84)],6,3),
      ([(28,-34),(39,-18),(39,8),(48,34)],9,1),([(39,0),(41,22),(51,46),(48,76)],10,1),([(36,4),(36,26),(41,50),(38,86)],9,1),([(33,8),(32,28),(30,46),(34,72)],7,1),([(45,34),(53,50),(53,66),(45,82)],6,2)): s.mecha(p,l,n)
    f=T.mask([(-27,-9),(-31,-20),(-28,-32),(-14,-41.6),(3,-44),(20,-41.6),(32,-32),(35.6,-20),(32,-9),(26,-10.6),(16,-9.4),(6,-10.6),(-4,-9.4),(-14,-10.6),(-22,-9.4)]); T.pinta(f,s.pal[1])
    for x in range(27,-27,-6): s.mecha([(x*.3+3,-42.6),(x*.78+1,-33),(x,-22),(x+(x%4-1.5)*.5,-9)],8,1 if x>12 else 2)
    _brilho(s,f,[(-29,-22),(-18,-28.6),(0,-31),(16,-29.6),(16,-26.4),(0,-27.4),(-18,-25),(-29,-18.4)]); _metal(s)
def lado_b(s):
    T=s.T; m=T.mask([(-27,-10),(-29,-22),(-24,-34),(-11,-42),(5,-45),(21,-41),(33,-30),(39,-11),(40,10),(42,30),(43,46),(36,58),(26,60),(16,66),(4,76),(-10,86),(-20,90),(-16,76),(-10,60),(-6,42),(-7,22),(-9,6),(-11,-6),(-16,-9.6)]); T.pinta(m,s.pal[1])
    for p,l,n in(([(22,-34),(35,-16),(36,14),(38,46)],11,1),([(14,-38),(27,-18),(28,14),(28,52)],11,1),([(8,-40),(18,-20),(18,16),(18,58)],11,1),([(4,-41),(9,-20),(8,14),(8,66)],11,2),([(0,-42),(-1,-22),(-1,12),(-1,56)],10,2),([(0,20),(-1,40),(-4,60),(-16,86)],8,2),([(0,-43),(-9,-34),(-13,-24),(-14,-10)],8,2),([(-3,-43),(-17,-36),(-20,-24),(-20,-10)],8,2),([(-6,-41),(-24,-32),(-26,-22),(-25,-10)],7,3)): s.mecha(p,l,n)
    _brilho(s,m,[(-28,-23),(-12,-31),(8,-31),(24,-26),(24,-22),(8,-27),(-12,-27),(-28,-19)]); s.cam(1); T.traco([(-32.6,16),(-32,19),(-29,19.4)],PRATA*.92,1.7); T.forma([(-30.6,28.4),(-28.2,28.4),(-28.2,30.8),(-30.6,30.8)],PRATA,suave=False)
def tras_liso(s): s.T.pinta(s.T.mask([(-30,-10),(-38,20),(-42,56),(-20,66),(24,66),(46,56),(43,20),(36,-10)]),s.pal[0])
def cab_c(s):
    T=s.T; e=T.mask([(3,-47),(-9,-45.4),(-20,-39.6),(-29,-28),(-34.6,-4),(-36,18),(-40,42),(-43,70),(-43,98),(-40,113),(-32,109),(-26,114),(-19,108),(-16,88),(-17,62),(-21,40),(-26,22),(-28,4),(-26,-9),(-21,-18),(-11,-26),(2,-31)]); d=T.mask([(2,-47),(15,-45.4),(26,-39.6),(35.4,-28),(40.6,-4),(41,18),(45,42),(48,70),(48,98),(45,112),(38,109),(31,114),(24,107),(21,88),(22,62),(26,40),(31,22),(33,4),(31,-9),(26,-18),(15,-26),(3,-31)])
    T.pinta(d,s.pal[1]); T.pinta(e,s.pal[1])
    for p,l,n in(([(4,-42),(24,-33),(34,-8),(34,24)],8,1),([(4,-36),(18,-28),(29,-14),(32.6,8)],7,2),([(6,-45.4),(29,-38),(38,-10),(39,26)],7,1),([(33,16),(31,46),(29,76),(27,108)],9,1),([(38,16),(39,46),(40,76),(36,109)],9,1),([(40,20),(45,50),(46,80),(43,108)],6,2),
      ([(1,-42),(-17,-33),(-28,-10),(-30,22)],8,3),([(2,-36),(-12,-28),(-23.6,-14),(-27.6,8)],7,2),([(0,-45.4),(-22,-38),(-32,-12),(-34,24)],7,2),([(-29,14),(-26,44),(-22,74),(-22,108)],9,2),([(-33,16),(-32,46),(-31,76),(-32,107)],9,3),([(-35,20),(-39,50),(-40,80),(-39,110)],7,2)): s.mecha(p,l,n)
    _brilho(s,e|d,[(-31,-18),(-22,-30),(-10,-38),(-8,-34.6),(-19,-26),(-29,-13)])
def lado_c(s):
    T=s.T; m=T.mask([(-20,-20),(-25,-28),(-19,-37),(-6,-42.4),(8,-44),(22,-40),(33,-29),(38,-10),(39,14),(42,44),(44,74),(42,106),(33,110),(24,106),(14,111),(4,106),(-6,109),(-13,104),(-14,80),(-12,50),(-9,26),(-9,6),(-11,-6),(-15,-14)]); T.pinta(m,s.pal[1])
    for p,l,n in(([(20,-36),(34,-14),(36,24),(38,104)],10,1),([(14,-39),(27,-16),(29,24),(28,104)],10,2),([(8,-41),(18,-18),(20,24),(18,107)],10,1),([(2,-41.6),(10,-20),(11,24),(8,104)],10,2),([(-4,-41),(2,-22),(3,20),(-1,106)],9,3),([(-10,-39),(-6,-24),(-4,14),(-10,102)],8,2),([(-15,-36),(-15,-25),(-9,-8),(-8,20)],7,3),([(-20,-32),(-20,-24),(-14,-14),(-10,0)],5,2)): s.mecha(p,l,n)
    _brilho(s,m,[(-22,-26),(-8,-32),(8,-32),(26,-25),(26,-21),(8,-28),(-8,-28),(-20,-22)])
def cab_d(s):
    T=s.T; e=T.mask([(3,-47.4),(-9,-46),(-20,-40),(-29.6,-28),(-35,-4),(-38,18),(-45,40),(-51,62),(-50,84),(-44,102),(-35,108),(-27,100),(-20,92),(-15,74),(-16,54),(-21,36),(-26,20),(-28,4),(-26,-9),(-21,-18),(-11,-26),(2,-31)]); d=T.mask([(2,-47.4),(15,-46),(26,-40),(36,-28),(41,-4),(41.6,18),(44,34),(46,47),(38,50),(32,40),(31.6,22),(33,4),(31,-9),(26,-18),(15,-26),(3,-31)])
    T.pinta(d,s.pal[1]); T.pinta(e,s.pal[1])
    for p,l,n in(([(4,-37),(19,-29),(30,-12),(34,26)],9,1),([(5,-44),(28,-37),(37,-10),(41,40)],9,1),([(1,-37),(-12,-29),(-24,-14),(-29,22)],9,2),([(0,-44),(-21,-37),(-32,-12),(-36,24)],9,2),([(-30,14),(-31,40),(-24,64),(-30,98)],10,2),([(-34,16),(-43,42),(-37,68),(-41,102)],10,2),([(-37,24),(-49,52),(-45,74),(-48,90)],8,3),([(-26,18),(-21,40),(-19,60),(-24,90)],7,1)): s.mecha(p,l,n)
    def claro():
        for p,l,n in(([(-23,-15),(-28.4,2),(-28,20),(-23,38)],3.4,2),([(-25,22),(-21,44),(-18,62),(-22,86)],4.4,2),([(-38,48),(-34,66),(-37,84),(-34,104)],4.4,2),([(-46,58),(-44,74),(-46,88)],3.4,2),([(29,-13),(32.6,2),(33,20),(35,42)],3.,1)): s.mecha(p,l,n)
    _com(s,DOURADO,claro); _brilho(s,e|d,[(-31,-18),(-22,-30),(-10,-38),(-8,-34.6),(-19,-26),(-29,-13)])
def lado_d(s):
    T=s.T; m=T.mask([(-20,-20),(-25,-28),(-19,-37),(-6,-43),(8,-45),(22,-41),(33,-30),(39,-10),(41,14),(46,42),(50,70),(47,98),(38,106),(28,100),(18,104),(9,92),(4,70),(0,46),(-6,26),(-9,6),(-11,-6),(-15,-14)]); T.pinta(m,s.pal[1])
    for p,l,n in(([(20,-37),(35,-14),(38,24),(42,98)],11,1),([(14,-40),(27,-16),(31,28),(32,98)],11,1),([(8,-42),(18,-18),(22,28),(22,98)],11,2),([(2,-42),(10,-20),(13,26),(14,88)],11,2),([(-4,-42),(2,-22),(3,16),(8,64)],10,2),([(-10,-40),(-6,-24),(-4,6),(-2,34)],8,2),([(-15,-37),(-15,-25),(-10,-8),(-8,14)],7,2),([(-20,-32),(-20,-24),(-14,-14),(-10,0)],5,2)): s.mecha(p,l,n)
    def claro():
        for p,l,n in(([(-14,-15),(-9,-2),(-7,16),(-2,38)],3.4,2),([(2,44),(8,62),(10,78),(17,98)],4.6,2),([(20,52),(25,70),(23,86),(28,98)],4.4,2),([(36,56),(42,72),(41,86),(43,98)],4.2,1)): s.mecha(p,l,n)
    _com(s,DOURADO,claro); _brilho(s,m,[(-22,-26),(-8,-33),(8,-33),(26,-26),(26,-22),(8,-29),(-8,-29),(-20,-22)])

# close: roupa -------------------------------------------------------------------------------------------------------------------------
def _decote(c,cor,n=1): c.T.traco([(38.6,39.8),(41,42.9),(44.4,44.1),(47.6,42.9),(50,39.8)],PANO[cor][n],.9)
def r_linho(c,v): camisa(c,'equipe_linho'); T=c.T; P=PANO['equipe_linho']; c.pano([(49.6,52),(55.6,52),(55.6,60),(49.6,60)],'equipe_linho',.10,suave=False); T.traco([(49.6,53),(55.6,53)],P[1],.3); T.traco([(49.6,52),(49.6,60),(55.6,60)],P[0],.27)
def r_polo(c,v):
    T=c.T; _braco_dir(c,'black'); _braco_esq(c,'black'); c.barra=RED; c.pesco(5.2,47)
    if 'dir' not in c.sem: T.pinta(T.mask([(57.6,56.8),(62,57.6),(66,56.8),(66.1,57.9),(62,58.8),(57.5,57.9)]),RED[1])
    if 'esq' not in c.sem: T.pinta(T.mask([(23.2,56.4),(28,58),(32.6,57.4),(32.4,58.5),(28,59.2),(23.1,57.5)]),RED[2])
    c.pano([(37.6,40),(39.6,43),(44.4,48),(48.8,43),(51,40),(56,41),(60,47),(59.4,60),(58,76),(31.4,76),(30.8,60),(30,47),(34,41)],'black',.04,DOBRAS[:4]); T.pinta(T.mask([(44,46.6),(45.4,46.6),(45.4,53),(44,53)],False),PANO['black'][0])
    c.pano([(39.2,36.6),(38,37.4),(35.6,40.6),(37,44),(40.6,48.6),(42.6,46.6),(43.8,45.6),(41,42.4),(39.4,39)],'black',-.16); c.pano([(49.4,36.6),(50.6,37.4),(53,40.6),(51.8,44),(48.6,48.6),(46.6,46.6),(45.2,45.6),(47.6,42.4),(49,39)],'black',-.02)
    T.traco([(35.6,40.8),(37,44.2),(40.6,48.8),(43.8,45.8)],RED[3],.42); T.traco([(53,40.8),(51.8,44.2),(48.6,48.8),(45.2,45.8)],RED[3],.42)
    for p,n in(([(50.2,51.6),(51,50.2),(52.6,51.7),(51.4,52)],2),([(55.4,51.6),(54.6,50.2),(53,51.7),(54.2,52)],2),([(51.4,51.4),(51.8,49.6),(52.8,51.8)],3),([(54.2,51.4),(53.8,49.6),(52.8,51.8)],2),([(52.8,48.6),(53.6,50.4),(52.8,52),(52,50.4)],4)): T.forma(p,RED[n])
def _x_polo(c):
    T=c.T; c.barra=RED
    if 'dir' not in c.sem: T.pinta(T.mask([(41.4,57),(48,58.6),(54.2,57.2),(54.1,58.3),(48,59.8),(41.6,58.2)]),RED[2])
    T.traco([(38.6,41.6),(40,44.8),(43.6,47),(49,44.2),(54.2,39.4)],RED[3],.42)
def _punho_gola(c,cor):
    P=PANO[cor]; c.pano([(37.8,39.4),(39.6,38.4),(41.6,41.4),(44.4,42.6),(47.2,41.4),(49.4,38.4),(51,39.4),(48.8,43.6),(44.4,45.6),(40,43.6)],cor,-.10)
    for a,b in(((39.6,40.4),(40.6,42.8)),((41.8,42),(42.4,44.2)),((44.4,43),(44.4,45.2)),((47,42),(46.4,44.2)),((49.2,40.4),(48.2,42.8))): c.T.traco([a,b],P[1],.27)
def r_moletom(c,v): camisa(c,'equipe_bordo','longa',gola=False,botao=False); _punho_gola(c,'equipe_bordo'); c.T.traco([(36.6,64),(44.4,64.6),(52.4,64)],PANO['equipe_bordo'][1],.4)
def _x_moletom(c): c.pano([(38.6,41.4),(41,39.4),(46,40.4),(51.4,35.6),(54,38),(49.6,43),(43.6,45.6),(39.6,44.6)],'equipe_bordo',-.08)
def _tinta(c,v):
    """As tatuagens dos antebraços: riscos soltos, só sobre a pele."""
    T=c.T; pele=np.zeros_like(T.m)
    for n in range(5): pele|=T.m&(np.abs(T.img-c.S[n]).sum(2)<1e-3)
    B=[(24.4,4.6,'esq'),(60.6,4.,'dir')] if v=='frente' else [(44.2,6.4,'dir')]; g=np.random.default_rng(8)
    for x0,l,q in B:
        if q in c.sem: continue
        for y in np.arange(60.5,80,1.9):
            x=x0+g.uniform(.2,.5)*l; r=g.uniform(.7,1.3); T.traco([(x-r,y),(x,y-r*.8),(x+r,y+.1),(x+.1,y+r*.8)],c.S[1]*.55+TINTA*.45,None,pele); T.traco([(x+r,y+.8),(x+r*1.7,y+1.6)],c.S[1]*.55+TINTA*.45,None,pele)
def r_blusa(c,v):
    T=c.T; cor='equipe_vermelho'; P=PANO[cor]; _braco_dir(c,cor); _braco_esq(c,cor); _tinta(c,'frente')
    for q,p,s in(('dir',[(56,42),(61,43.4),(65.4,48),(68.6,58),(69.4,66),(63.4,67.4),(58.4,66),(57.4,54)],.34),('esq',[(32.6,42),(27.6,43.6),(23,49),(19.6,58),(19,66),(25,67.6),(31.6,66),(33.4,54)],-.02)):
        if q not in c.sem: c.pano(p,cor,s,[[(p[2][0],52),((p[2][0]+44)/2,55),(46+(p[2][0]-46)*.62,59)]])
    c.pesco(4.6,54); T.traco([(38.6,43.6),(41,44.6),(43.2,46)],c.S[2],.3); T.traco([(50.6,43.6),(48,44.6),(45.8,46)],c.S[1],.3)
    c.pano([(37.6,39.4),(39.6,46),(44.6,54.6),(49.4,46),(51.4,39.4),(56.4,41),(60.4,47),(60,60),(58,76),(31.4,76),(30.4,60),(29.6,47),(33.6,41)],cor,.02,[[(34,56),(38.6,60),(42,65)],[(56,52),(52,58),(49,65)],[(33,64),(37,67),(40,68)]])
    T.traco([(51.2,39.6),(49.2,46.2),(44.4,55),(37,64)],P[1],.45); T.traco([(37.8,39.6),(39.8,46.2),(44.6,54.6)],P[4],.45)
    for p,s in(([(38,39),(39.8,38.6),(41.6,48),(45,61),(43.6,62),(39.8,49)],0),([(51,39),(49.2,38.6),(47.4,48),(43.8,61),(45.4,62),(49.2,49)],.2)): c.pano(p,'black',s)
    for x,y in((40.6,47),(41.8,52),(48.4,47),(47,52)): T.forma([(x-.7,y+.5),(x,y-.7),(x+.7,y+.5)],RED[3],suave=False)
    c.pano([(40.2,62),(48.6,62),(48.6,74.4),(40.2,74.4)],'black',-.10,suave=False); T.traco([(40.2,62),(48.6,62),(48.6,74.4),(40.2,74.4),(40.2,62)],PANO['metal'][3],.5)
    for p,n in(([(42.6,66.4),(43.6,65),(44.4,67.2)],2),([(46.2,66.4),(45.2,65),(44.4,67.2)],2),([(44.4,64),(45.3,65.6),(44.4,67.2),(43.5,65.6)],3)): T.forma(p,RED[n],suave=False)
    T.traco([(42,70),(46.8,70)],PANO['equipe_branco'][3],.55); T.traco([(43,71.8),(45.8,71.8)],PANO['metal'][2],.5)
def _x_blusa(c):
    if 'dir' not in c.sem: _tinta(c,'lado'); c.pano([(43,43),(48,41.6),(53.4,44),(56,52),(57,66),(49,68),(40.6,66),(41,52)],'equipe_vermelho',.06,[[(42.4,56),(46,58.4),(51,59)],[(42,61.6),(47,63),(53,62)]])
    c.T.traco([(39.6,41),(37,50),(35.4,62)],PANO['black'][1],1.3)
def r_jardineira(c,v):
    camisa(c,'equipe_branco',gola=False,botao=False); _tinta(c,'frente'); J_='equipe_jeans'; T=c.T; _bib(c,J_,54); c.pano([(34.8,41),(38,39.6),(39.6,48),(40.4,56),(37.4,56.6),(36,49)],J_,-.05); c.pano([(51,39.6),(54.2,41),(53.2,49),(51.6,56.6),(48.8,56),(49.6,48)],J_,.12)
    for x,s in((38.2,4),(49.6,3)): T.forma([(x,54.4),(x+2,54.4),(x+2,57),(x,57)],PANO['mostarda'][s],suave=False); T.ponto(x+1,55.6,PANO['mostarda'][1])
    T.traco([(40.4,61),(48.8,61)],PANO[J_][4],.3); T.traco([(40.4,61),(40.6,69),(48.6,69),(48.8,61)],PANO[J_][1],.4)
def _x_jardineira(c):
    if 'dir' not in c.sem: _tinta(c,'lado')
    c.pano([(35,54),(40.6,53),(41,62),(42.6,76),(35.4,76),(34.2,62)],'equipe_jeans',0.); c.pano([(39.4,41),(42.4,40.4),(41.6,48),(40.6,54),(37.6,54),(38,47)],'equipe_jeans',-.05); c.T.forma([(37.4,53),(39.4,53),(39.4,55.4),(37.4,55.4)],PANO['mostarda'][4],suave=False)
def _pele_nua(c):
    c.mangas.update(dir=('equipe_pele_c',False),esq=('equipe_pele_c',False)); p=c.pano
    if 'dir' not in c.sem: p([(53,42),(57,42.2),(61,44),(63.6,48),(64.8,56),(65.2,66),(64.4,80),(60,80),(58.8,66),(57,54)],c.S,.32)
    if 'esq' not in c.sem: p([(35,42),(31.6,42.2),(27.6,44),(25,48),(23.8,56),(23.4,66),(24.4,80),(29,80),(30.6,66),(32.6,54)],c.S,-.04)
def r_verde(c,v):
    T=c.T; cor='equipe_verde'; _pele_nua(c); c.pesco(4.5,47); c.pano([(38.6,40),(44.4,43),(50,40),(56,41.4),(60,47),(59.4,58),(31,58),(30,47),(33.4,41.4)],c.S,.05,cortes=(.10,.30,.52,.94)); T.traco([(37,44.4),(40.4,45.2),(43,46.8)],c.S[2],.4); T.traco([(52,44.4),(48.6,45.2),(46,46.8)],c.S[1],.4)
    c.pano([(33,41.6),(37.4,40),(41,45.4),(46.4,50),(53,52.8),(59.6,54),(59.2,62),(58,76),(31.6,76),(30.8,60),(30.4,48)],cor,.03,DOBRAS[1:4]); T.traco([(37.4,40.2),(41,45.6),(46.4,50.2),(53,53),(59.4,54.2)],PANO[cor][4],.42)
def _l_verde(c):
    pele='equipe_pele_c'; _lc(pele)(c); c.pano([(33.8,54.4),(39,51.6),(46,51),(57.8,52.6),(56.6,64),(55.6,76),(35.4,76),(34.4,62)],'equipe_verde',.03,[[(36,62),(39,65),(43,66)]])
    if 'dir' not in c.sem: c.pano([(43.6,43.6),(48,42),(52.6,44.4),(53.4,52),(52,66),(50.4,80),(44.4,80),(43,66),(42.2,52)],c.S,.08)
def r_blazer(c,v): camisa(c,'navy',gola=False,botao=False); _paleto(c,'equipe_creme'); c.T.traco([(42.4,62),(42.2,76)],PANO['equipe_creme'][1],.3)
def _x_blazer(c): c.pano([(39.4,38),(41.4,36.8),(47,38.6),(52.6,34),(55,39.4),(49,45),(43,49),(40.6,56),(38.4,47)],'equipe_creme',-.12)
def r_marrom(c,v): camisa(c,'equipe_marrom',gola=False,botao=False,larg=4.8); _decote(c,'equipe_marrom')
def r_vestido(c,v):
    T=c.T; cor='equipe_terracota'; _braco_dir(c,cor); _braco_esq(c,cor); c.pesco(4.6,52); T.traco([(38,43.4),(41,44.4),(43.4,46)],c.S[2],.3); T.traco([(51,43.4),(48,44.4),(45.6,46)],c.S[1],.3)
    c.pano([(36.8,40.2),(39,45),(44.4,49.4),(49.8,45),(52,40.2),(56,41.4),(60,47),(59.4,60),(58,76),(31.4,76),(30.8,60),(30,47),(33.6,41.4)],cor,.02,DOBRAS[:4]); T.traco([(37,40.4),(39.2,45.2),(44.4,49.5),(49.6,45.2),(51.8,40.4)],PANO[cor][4],.45); T.traco([(33,66),(44,67.4),(56.6,66)],PANO[cor][1],.4)

# quem é quem ----------------------------------------------------------------------------------------------------------------------------
_f=dict(fem=1,sob=2.5,maxilar=-1.6,queixo=35.4,nariz=-1.)
PESSOAS=dict(
 a=dict(corpo=dict(skin='equipe_pele_a',hair='equipe_fio_a',iris='#3A281C',larg=1.03,ombro=14.8,alt=1.02,membro=1.02,oculos='#8E878E'),
  medida=dict(y0=15,boca=(17,6,9),bl=17,fio='onda',traco=dict(cores=dict(g='#8E878E',b='#2A1C18',B='#46322A'))),
  rosto=dict(pele='equipe_pele_a',cabelo='equipe_fio_a',barba='fina',barba_cor='equipe_fio_a',iris='#4A3424',sob=3.6,sombra_barba=1,nariz=.8,queixo=36.6,frente=cab_a,frente_lado=lado_a)),
 b=dict(corpo=dict(skin='equipe_pele_b',hair='equipe_fio_b',iris='#2A1812',larg=.82,ombro=12.2,alt=.95,membro=.8,cintura=.14,batom='#B0585A',sobr=0,tatuado=True,mechas=MECHAS['b']),
  medida=dict(y0=16,boca=(16,6,9),bl=16,fio='onda',batom=True),
  rosto=dict(_f,pele='equipe_pele_b',cabelo='equipe_fio_b',iris='#3A241A',teto=-12.,labio='#B4545A',frente=cab_b,tras=tras_b,frente_lado=lado_b,corpo=(.86,1.))),
 c=dict(corpo=dict(skin='equipe_pele_c',hair='equipe_fio_c',iris='#3E4A48',larg=.82,ombro=12.2,alt=.98,membro=.8,cintura=.14,batom='#B8706A',sobr=0,mechas=MECHAS['c']),
  medida=dict(y0=16,boca=(16,6,9),bl=16,fio='onda',batom=True,traco=dict(cores=dict(b='#7A5230',B='#8E6438'))),
  rosto=dict(_f,pele='equipe_pele_c',cabelo='equipe_fio_c',iris='#54625C',sob_cor=('#4E3220','#7A5230','#96703E'),labio='#B8686A',maxilar=-.8,frente=cab_c,tras=tras_liso,frente_lado=lado_c,corpo=(.86,1.))),
 d=dict(corpo=dict(skin='equipe_pele_d',hair='equipe_fio_d',iris='#2A1812',larg=.9,ombro=12.8,alt=.96,membro=.9,cintura=.14,batom='#A8564E',sobr=0,bolinha='#94632E',mechas=MECHAS['d']),
  medida=dict(y0=16,boca=(16,6,9),bl=16,fio='onda',batom=True),
  rosto=dict(_f,pele='equipe_pele_d',cabelo='equipe_fio_d',iris='#3A2218',sob=3.,labio='#A8504C',maxilar=-.4,queixo=35.8,nariz=-.4,riso=.4,frente=cab_d,tras=tras_liso,frente_lado=lado_d,corpo=(.92,1.))))
def _poe(quem,roupa,frente,lado,**corpo):
    """Mais uma roupa para alguém da equipe: a do corpo inteiro em `corpo`, a do close em `frente` e `lado`."""
    p=PESSOAS[quem]; n=f'equipe_{quem}_{roupa}'; _ROUPA_LADO[n]=lado; registra(n,cabeca=CAB[quem],corpo={**p['corpo'],**corpo},medida=p['medida'],rosto={**p['rosto'],'roupa':_r(n,frente)})
_L_POLO=_lc('black',gola='black',extra=_x_polo); _POLO=dict(top='black',shoe='shoe',sleeve='short',kind='polo',tronco={'frente':t_polo})
_poe('a','linho',r_linho,_lc('equipe_linho',gola='equipe_linho'),top='equipe_linho',pants='pants',shoe='shoe',sleeve='short',kind='camisa',chaves=True)
_poe('a','polo',r_polo,_L_POLO,pants='pants',**_POLO)
_poe('a','moletom',r_moletom,_lc('equipe_bordo','longa',extra=_x_moletom),top='equipe_bordo',pants='equipe_jeans',shoe='sneak',sleeve='long',kind='moletom')
_poe('b','blusa',r_blusa,_lc('equipe_vermelho',extra=_x_blusa),top='equipe_vermelho',pants='pants',shoe='shoe',sleeve='short',kind='equipe_blusa',manga_larga=True,perna_larga=6.,tronco={'frente':t_blusa,'lado':t_blusa_l,'costas':t_blusa_c})
_poe('b','polo',lambda c,v:(r_polo(c,v),_tinta(c,'frente')),_lc('black',gola='black',extra=lambda c:(_x_polo(c),'dir' in c.sem or _tinta(c,'lado'))),pants='pants',**_POLO)
_poe('b','jardineira',r_jardineira,_lc('equipe_branco',extra=_x_jardineira),top='equipe_branco',baixo='equipe_jeans',pants='equipe_jeans',shoe='sneak',sleeve='short',kind='macacao')
_poe('c','verde',r_verde,_l_verde,top='equipe_verde',pants='equipe_jeans_claro',shoe='sneak',sleeve='short',kind='equipe_um_ombro',sem_manga=True,perna_larga=7.,tronco={'frente':_um_ombro(False),'lado':t_um_ombro_l,'costas':_um_ombro(True)})
_poe('c','polo',r_polo,_L_POLO,pants='equipe_jeans',**{**_POLO,'shoe':'sneak'})
_poe('c','blazer',r_blazer,_lc('equipe_creme','longa',dentro='navy',extra=_x_blazer),top='equipe_creme',pants='pants',shoe='shoe',sleeve='long',kind='jacket')
_poe('d','marrom',r_marrom,_lc('equipe_marrom'),top='equipe_marrom',pants='pants',shoe='shoe',sleeve='short',kind='tee',perna_larga=6.8,tronco={'frente':t_lisa})
_poe('d','polo',r_polo,_L_POLO,pants='pants',**{**_POLO,'shoe':'sneak'})
_poe('d','vestido',r_vestido,_lc('equipe_terracota'),top='equipe_terracota',pants='equipe_pele_d',shoe='sneak',sleeve='short',kind='vestido')
