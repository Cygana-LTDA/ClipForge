"""Os personagens principais dos cinco canais, como foram aprovados."""
from rosto_traco import hexs
from rosto_gente import CABELO,DOBRAS,LADO,PANO,RED,TRONCO,_braco_dir,_braco_esq,_perfil
from rosto_elenco import RED
from gente_elenco import registra
FICHAS=[
 {'id': 'lotus', 'nome': 'Lotus', 'resumo': 'personagem principal do canal; conduz a equipe', 'canal': 'lotus', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
 {'id': 'lotus_b', 'nome': 'Lotus B', 'resumo': 'segundo personagem do mesmo canal', 'canal': 'lotus', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
 {'id': 'pixel', 'nome': 'Pixel', 'resumo': 'personagem principal do canal; suporte, com notebook', 'canal': 'pixel', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
 {'id': 'atomx', 'nome': 'AtomX', 'resumo': 'personagem principal do canal; redes, com ferramentas', 'canal': 'atomx', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
 {'id': 'shiva', 'nome': 'Shiva', 'resumo': 'personagem principal do canal; bancada de conserto, com lupa', 'canal': 'shiva', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
 {'id': 'irisac', 'nome': 'IRISAC', 'resumo': 'personagem principal do canal; recebe e atende', 'canal': 'irisac', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': 'todas as pessoas'},
]

# corpo inteiro: a cabeça
CABECA={}      # as gradinhas do corpo inteiro (letras em gente_grades.py)
CABECA['lotus']={'frente':"""
.....yH...yHH
...HyyHHHyHHHHh
..HyHHyyHHHHhhHh.h
.HyHHyHHyHHHHhhhhh
.yHHyHHHHHhHHhhhhh
HHyHHhHHhHHHhHhhhhh
.HHHhHhHHhHHHhhhhh
.hHhSHSShHhHShhhhh
.hhSSSSSSHSSSshhh
..hSSSSSSSSSSsshd
..SbbbSSSSbbbsshd
.sSwikSSSSwiksdsd
.dSSSSSsSSSSSsddd
..SSrSSsSSSrssdd
..SSSSSrdSSSssd
..sSByyByyBSssd
..sSSrkkrSSSssd
...sSSyySSSssd
...sByyyyBBsdd
....ByyyyBbdd
.....BBBBb
""",
'lado':"""
.....yyHHyHH
...yHyyHHHyHHHh
..yHHyHHyHHHHHhhh
.yHyHHyHHHHHHHhhhh
.HyHHyHHHHHHhHHhhh
.HHyHHHHHhHHHhhhhhh
..HHHhHHHHhHhhhhhhh
..hHSSHhHhhhhhhhhhh
..SSSSSSHhhhhhhhhhh
..SSSSSSShhhhhhhhhh
..bbbSSSSshhhhhhhhh
..SikSSSSssSdhhhhh
.SSSSSSSssSsdhhhhh
SSSSrSSSssSddhhhh
.sSSrSSSsssddhhd
..ByyBSSSsssdd
..kkryBSSssdd
..SyyBSSSssd
..yyyBBSSsd
..ByyyBBsd
...BBBBb
""",
 'costas':"""
.....yH...yHH
...HyyHHHyHHHHh
..HyHHyyHHHHhhHh.h
.HyHHyHHyHHHHhhhhh
.yHHyHHHHHhHHhhhhh
HHyHHhHHhHHHhHhhhhh
.HHHHHhHHhHHHhhhhhh
.hHhHHHHhHhHHhhhhhh
.hHHhHHHHhHHhhhhhh
..HhHHhHHHhHhhhhh
..hHhHHhHhHhhhhhh
.SShHhHhHhhhhhhhsd
.SshhhHhhhhhhhhhsd
.dshhhhhhhhhhhhhdd
..dshhhhhhhhhhhdd
...Sshhhhhhhhsd
...SSsshhhhssdd
....SSsssssddd
....SSsssssddd
""",
 '3q_costas':"""
.....yHH..yHH
...HyyHHHyHHHHh
..yHHyyHHHHHhhHh.h
.HyHHyHHyHHHHhhhhh
.yHHyHHHHHhHHhhhhh
.HyHHhHHhHHHhHhhhhh
.HHHHHhHHhHHHhhhhhh
.hHhHHHHhHhHHhhhhhh
.SShHHHHHhHHhhhhhh
.SSShHhHHHhHhhhhh
.bSSShHHhHhHhhhhh
.SSSSsSdHhhhhhhhh
.SSSssSdhhhhhhhh
.SSSSssddhhhhhhh
..SSSSssdhhhhhd
..yBSSssshhhsdd
..yyBSsssssssd
...yBBSssssdd
....ByBssssdd
"""}
CABECA['pixel']={'frente':"""
.....HHyHH
...HyHHyHHHyh
..HHyHHyHHyHHhh
.HyHhHyHhHyHhHhh
.HHhHHhHHhHHhHhhh
.HhhHhHhHhHhhhhhh
.hHSShSShSShSshhh
.hSSSSSSSSSSSshh
.hSSSSSSSSSSSshh
..SbbbSSSSbbbssh
.gGGGGgSgGGGGgggd
.dGoGGggGoGGGgsrd
.dGGGGgSGGGGGgsdd
..gGGgSssgGGgksd
..SggSSrsSggSssd
..sSSSSrdSSSSsd
...SSSSSSSSSssd
...sSrrrrrSSsd
...sSSSSSSSssd
....sSBBBSssd
....sSBBBssd
.....sssdd
""",
'lado':"""
......HHyHHy
....HyHHyHHHyh
..HyHHyHHyHHyHHhh
.HyHhHHyHHhHyHhHhh
.HHyHHhHyHHhHHhhhhh
.HhHHyHHhHHhHhhhhhh
..HhSShHhHhHhhhhhhh
..SSSSSShHhhhhhhhhh
..SSSSSSShhhhhhhhh
..bbbSSSSshhhhhhhhh
.gGGGgggggggdhhhhhh
.gGoGgSSSssSsdhhhh
.gGGGgSSSssSddhhhh
SSgggSSSSssddhhhh
SSSSrSSSSsssdhdd
.sSSrSSSSsssdd
..SSSSSSSsssd
..rrrSSSSssd
..sSSSSSSsd
..SBBSSSsd
..SBBSSsd
...sssd
""",
 'costas':"""
.....HHyHHyH
...HyHHyHHHyhh
..HHyHHyHHyHHHhh
.HyHhHyHhHyHhHhhh
.HHhHHhHHhHHhHhhh
.HhHyHhHyHhHhhhhhh
.HHhHhHHhHHhHhhhhh
.hHyHHhHyHhHhhhhhh
.hHhHhHHhHhHhhhhh
.hhHHhHhHHhhhhhhh
..HhHhHHhHhhhhhhh
.gShHhHhHhhhhhhsg
.SshHhhHhhhhhhhsd
.dsShhHhhhhhhhsdd
...Sshhhhhhhhsdd
...SSsshhhhssdd
....SSsssssddd
....SSsssssddd
....SSsssssddd
""",
 '3q_costas':"""
.....HHyHHyH
...HyHHyHHHyhh
..HHyHHyHHyHHHhh
.HyHhHyHhHyHhHhhh
.HHhHHhHHhHHhHhhhh
.HhHyHhHyHhHhhhhhh
.hShHhHHhHHhHhhhhh
.SSShHhHyHhHhhhhhh
.SSShHHHhHhHhhhhh
.bSSShHhHHhhhhhhh
.ggggggdhHhhhhhhh
.GgSSsSdhHhhhhhh
.ggSSsSddhhhhhhh
.SSSSssddhhhhhh
..SSSSsssshhhdd
..SSSSssssssdd
..rSSSssssssd
...SSSsssssdd
...SBSssssddd
"""}
CABECA['atomx']={'frente':"""
......HyyHH
....HyyHHHHHh
...HyHHHyHHHHhh
..HyHHyHHHHhHHhh
..HHHyHHHHHhhhhhh
..HHHHHHHhHHhhhhh
..hHSSSSSSSSShhhh
..hSSSSSSSSSSshhh
..hSSSSSSSSSSsshh
..SkkkSSSkkkkssh
.sSwikSSSwikSsdsd
.dSSSSSsSSSSSsddd
.dSSrSSsSSSrsssd
..bSSSSrdSSSssbd
..bbSbbbbbbSsbbd
..bbbbrrrrbbbbb
..BbSSbbbSSbbbb
...BbbbbbbbbbB
...BbBbbbbbbb
....BbbBbbbb
......bbbb
""",
'lado':"""
......HyyHHH
....HyyHHHHHHhh
...HyHHHyHHHHHhhh
..HyHHyHHHHHHhhhhh
..HHyHHHHHHhHhhhhh
..HHHHHHHHhHhhhhhhh
..hHSSSHhHhhhhhhhhh
..SSSSSSHhhhhhhhhh
..SSSSSSShhhhhhhhhh
..kkkSSSSshhhhhhhhh
..SikSSSSssSdhhhhh
.SSSSSSSssSsdhhhhh
SSSSrSSSbbSddhhhh
.sSSrSSSbbbddhhd
..SSSSSbbbbbdh
..bbbbbbbbbbb
..rrbbbbbbbb
..Bbbbbbbbb
..BbbbBbbbb
..bBbbbbbb
...bbbbb
""",
 'costas':"""
......HyyHHH
....HyyHHHHHhh
...HyHHHyHHHHhhh
..HyHHyHHHHhHHhhh
..HHHyHHHHHhhhhhh
.HHyHHHHHhHHhhhhhh
.HHHHhHHHHhHhhhhhh
.hHHHHHhHHhhhhhhhh
..HHhHHHHhHhhhhhh
..hHHHhHHHhhhhhhh
..HhHHHhHhhhhhhhh
.SshHhHHhhhhhhhsd
.SshhhHhhhhhhhhsd
.dshhhhhhhhhhhhdd
..bshhhhhhhhhhdb
..bSsshhhhhhsdbb
..bBSSsssssddbb
...bSSsssssddb
....SSsssssddd
""",
 '3q_costas':"""
......HyyHHH
....HyyHHHHHhh
...HyHHHyHHHHhhh
..HyHHyHHHHhHHhhh
..HHHyHHHHHhhhhhh
..HyHHHHHhHHhhhhhh
..HHHhHHHHhHhhhhhh
..SShHHhHHhhhhhhhh
..SSShHHHhHhhhhhh
..kSSShHHHhhhhhhh
..SSSSsSdhhhhhhhh
.SSSSssSdhhhhhhh
.sSSSbsddhhhhhhh
..SSbbbsshhhhhhd
..bbbbbSssshhsd
..Bbbbbsssssdd
..bBbbbsssssd
...bbbbsssssdd
....bbbssssddd
"""}
CABECA['shiva']={'frente':"""
......cccccc
....cccSScccc
...ccSSSSScccc
..ccSSSSSSSccdd
..cSSSSSSSSSScd
..SSSSSSSSSSSsd
..SSSSSSSSSSSssd
..SSSSSSSSSSSssd
..SbbbSSSSbbbssd
..SwwwSSSwwwSssd
.wwikswwwsikswwsd
.dwSSSwswSSSwsddd
.wSwwwSrSwwwSssw
..bSSSSrdSSSssb
..HBBBBBBBBBBbb
..HHBByrrrBBBbb
..HyBHBBBHBHBbb
...HByHBBHBBBb
...HBHByBBHBb
....HBHBBHBb
....HByBHBBb
.....HBHBBb
......HBBb
.......Hb
""",
'lado':"""
......cccccc
....cSSScccccc
...cSSSSSScccccd
..SSSSSSSSSccccdd
..SSSSSSSSSSsccdd
..SSSSSSSSSSSscddd
..SSSSSSSSSSSsscdd
..SSSSSSSSSSSsscdd
..bbbSSSSSSsssscdd
.wwwwwwwwwwwdsscdd
.wSikwSSSSsSsdscd
.wSSSwSSSbsSddsdd
SSwwwSSSSbbsddsd
SSSSrSSSbbbbfdd
.sSSrSSbbBbbb
..BBBBBbBbbb
..rrBBByBbbb
..HBBHBBBbb
..HyBBHBBbb
..HBHByBBb
...HByBHBb
...HBHBBb
...HBHBb
....HBb
""",
 'costas':"""
......cccccc
....ccSSSSccc
...cSSSSSSSccd
..cSSSSSSSSSccd
..SSSSSSSSSSSsdd
..SSSSSSSSSSSsdd
..SSSSSSSSSSSssdd
..SSSSSSSSSSSssdd
..SSSSSSSSSSSssdd
..cSSSSSSSSSSsscd
.SsccSSSSSSssccsd
.SsccccccccccccsD
.dscccccccccccddD
.fbscccccccccddbf
..bBsssssssssdbb
..bbSSdddddddbb
...bSSSsssssdb
....SSsssssddd
....SSsssssddd
""",
 '3q_costas':"""
......cccccc
....ccSSSSccc
...cSSSSSSSccd
..SSSSSSSSSSccd
..SSSSSSSSSSSsdd
..SSSSSSSSSSSsdd
..SSSSSSSSSSSssdd
..SSSSSSSSSSSssdd
..bSSSSSSSSSSssdd
..wwwwwwScccccccd
..wSSSsSdccccccd
.SSSSSsSddcccccd
.SSSSbsddcccccdd
..rSBbbfsccccdd
..BBBBbbsssssdd
..HBHBbbsddddd
..HyBBBbssssdd
...HBHBbssssdd
...HByBbsssddd
....HBb
....HB
"""}
CABECA['irisac']={'frente':"""
......HHyHHyH
....HyHHyHHyHHh
..HHyHHyHHhHHyHhh
.HyHhHHyHHyHHhHHhh
.HHyHHhHHyHHhHyHhhh
HyHHhHyHHhHHyHHhHhhh
HHhHyHHhHyHHhHHhhhhh
HyHHhHHhHHhHhHHhhhhh
HHhHSShSSHShShhhhhhh
.HhSSSSSSSSSSShhhhh
.hhSSSSSSSSSSShhhh
..hSkkkSSSkkkSshh
..sSwikSSSwikSsds
..dSSSSSsSSSSSsdd
..dSrrSSsrSSrrssd
...SSSSrrdSSSSsd
...sSbbbbbbbSSsd
...sbbwwwwwbbssd
...sbSrwwwrSbssd
....bbSrrrSbbsd
....bbbbbbbbbd
.....bBbbbbbd
......bbbbb
""",
'lado':"""
......HHyHHyH
....HyHHyHHyHHhh
..HyHHyHHhHHyHHhhh
.HyHhHHyHHyHHhHHhhh
.HHyHHhHHyHHhHyHhhhh
HHyHHhHyHHhHHyHhHhhhh
HyHhHyHHhHyHHhHHhhhhh
HHyHHhHHyHhHhHHhhhhhh
.HhHHhHHhHHhHhhhhhhhh
..SShSHhHhHHhhhhhhhh
..SSSSSShHhhhhhhhhhh
..kkkSSSShhhhhhhhhh
..SikSSSSssSdhhhhhh
.SSSSSSSssSsdhhhhh
SSSSrSSSssSddhhhh
.sSSrrSSSssddhhd
..SbbbbSSSssdd
..wwwwrbSSSsd
..bwwrrbSSbd
..bbbrbbbbbd
..bbbbbbbbb
..bBbbbbb
...bbbb
""",
 'costas':"""
......HHyHHyH
....HyHHyHHyHHh
..HHyHHyHHhHHyHhh
.HyHhHHyHHyHHhHHhh
.HHyHHhHHyHHhHyHhhh
HyHHhHyHHhHHyHHhHhhh
HHhHyHHhHyHHhHHhhhhh
HyHHhHHhHHhHhHHhhhhh
HHhHyHhHHyHhHhhhhhhh
.HhHHhHyHhHHhhhhhhh
.hHhHyHhHHhHhhhhhhh
..HhHHhHhHhhhhhhhh
..ShHhHhHhhhhhhhs
..SshhHhhhhhhhhsd
..dshhhhhhhhhhhdd
...Sshhhhhhhhsd
...SSsshhhhssdd
....SSsssssddd
....SSsssssddd
....SSsssssddd
""",
 '3q_costas':"""
......HHyHHyH
....HyHHyHHyHHh
..HHyHHyHHhHHyHhh
.HyHhHHyHHyHHhHHhh
.HHyHHhHHyHHhHyHhhh
HyHHhHyHHhHHyHHhHhhh
HHhHyHHhHyHHhHHhhhhh
HyHHhHHhHHhHhHHhhhhh
.HhHyHhHHyHhHhhhhhhh
.SShHhHyHhHHhhhhhhh
.SSShHHhHHhHhhhhhhh
.kSSShHhHhhhhhhhhh
.SSSSsSdhHhhhhhhh
.SSSSsSdhhhhhhhh
.SSSSssddhhhhhhh
..rSSSssshhhhhd
..bbSSsssssssd
..wbSSssssssdd
..bbbSsssssdd
...bbbbssssdd
....bb
"""}
CABECA['lotus_b']={'frente':"""
.....HHyHHHH
...HHyHHHyHHHh
..HyHHyHHHHHHHhh
.HyHHyHHHHhHHHhhh
.HHHyHHHHHhHHhhhhh
HHyHHHyHHhHHHhhhhh
HyHHHHHhHHHhHhhhhh
.HHhHHSHhHHSHhhhhh
.HHSHSSHSHSSHshhh
.hSSSSSSSSSSSsshh
..SkkkSSSSkkkssh
.sSwikSSSSwiksdsd
.dSSSSSsSSSSSsddd
..SSSSSsSSSSssd.w
..sSSSSrdSSSssd
..sSSbbbbbSSssd
...SSrrrrSSssd
...sSSSSSSsssd
....sSbbbSssd
....ssbbbbsd
......bbb
""",
'lado':"""
......HyHHHH
....HyHHHyHHHhh
..HyHHyHHHHHHHhhh
.HyHHyHHHHhHHHhhhh
.HHyHHHyHHHhHHhhhhh
HyHHHyHHHhHHHhhhhhh
HHyHHHHHhHHHhhhhhhh
HHHhHHHhHHhHhhhhhhh
.HhHSHhHHhHhhhhhhh
..SSSSShHhhhhhhhhhh
..kkkSSSshhhhhhhhhh
..SikSSSSssSdhhhhh
.SSSSSSSssSsdhhhhh
SSSSrSSSssSddhhhh
.sSSrSSSssfddddd
..SSSSSSSssdd
..rrrSSSSssd
..sSSSSSSsd
..SbbSSSsd
..bbbbSsd
...bbbb
""",
 'costas':"""
.....HHyHHHH
...HHyHHHyHHHh
..HyHHyHHHHHHHhh
.HyHHyHHHHhHHHhhh
.HHHyHHHHHhHHhhhhh
HHyHHHyHHhHHHhhhhh
HyHHHHHhHHHhHhhhhh
.HHyHHHHHhHHHhhhhh
.HHHhHHHhHHhhhhhh
.hHHHHhHHHhHhhhhh
..HhHHHhHHhhhhhhh
.SshHhHHhHhhhhhsd
.SshhHhhhhhhhhhsd
.dshhhhhhhhhhhhdd
..fshhhhhhhhhhdf
...Sshhhhhhhssd
...SSsshhhssddd
....SSsssssddd
....SSsssssddd
""",
 '3q_costas':"""
.....HHyHHHH
...HHyHHHyHHHh
..HyHHyHHHHHHHhh
.HyHHyHHHHhHHHhhh
.HHHyHHHHHhHHhhhhh
.HyHHHyHHhHHHhhhhh
.HHHHHHhHHHhHhhhhh
.HhHyHHHHhHHHhhhhh
.SShHHHHhHHhhhhhh
.SSSHHhHHHhHhhhhh
.kSSShHhHHhhhhhhh
.SSSSsSdhHhhhhhh
.SSSSsSdhhhhhhhh
.SSSSssddhhhhhh
..SSSSfssshhhdd
..rSSSssssssdd
..SSSSssssssd
...SbSsssssdd
....bSssssssdd
"""}

# close: roupa, cabelo e chapéu
def polo(c,v):
    if v=='lado': return LADO['polo'](c)
    T=c.T; _braco_dir(c,'black'); _braco_esq(c,'black'); c.barra=RED; c.pesco(5.2,47)
    if 'dir' not in c.sem: T.pinta(T.mask([(57.6,56.8),(62,57.6),(66,56.8),(66.1,57.9),(62,58.8),(57.5,57.9)]),RED[1])
    if 'esq' not in c.sem: T.pinta(T.mask([(23.2,56.4),(28,58),(32.6,57.4),(32.4,58.5),(28,59.2),(23.1,57.5)]),RED[2])
    # o que fica por baixo da gola
    ink=c.S[2]*.4+hexs('#3F4C50')[0]*.6
    m=c.mp; T.traco([(42.6,41.4),(44.2,42.4),(46,41.2)],ink,None,m); T.traco([(43.4,43),(44.2,42.2),(45.2,43.2),(44.3,44.4),(43.4,43)],ink,None,m); T.traco([(41.6,42.4),(42.4,43.4)],ink,None,m); T.traco([(46.6,42.4),(46,43.6)],ink,None,m)
    corpo=c.pano([(37.6,40),(39.6,43),(44.4,48),(48.8,43),(51,40),(56,41),(60,47),(59.4,60),(58,76),(31.4,76),(30.8,60),(30,47),(34,41)],'black',.04,DOBRAS[:4])
    T.pinta(T.mask([(44,46.6),(45.4,46.6),(45.4,53),(44,53)],False),PANO['black'][0]); 
    our=hexs('#8A6A30','#B5923F','#E0C268')
    for i,(x,y) in enumerate([(40.4,41.4),(41,43),(41.7,44.6),(42.5,46.2),(43.2,47.8),(43.9,49.4),(48.1,41.6),(47.5,43.2),(46.8,44.8),(46.1,46.4),(45.4,48),(44.9,49.4)]):
        T.ponto(x,y,our[1+(i<6)]); T.ponto(x+.27,y+.27,our[0])
    T.forma([(43.9,50),(45,50),(45.2,52),(44.4,53.2),(43.7,52)],our[1]); T.ponto(44.2,50.8,our[2])
    e=c.pano([(39.2,36.6),(38,37.4),(35.6,40.6),(37,44),(40.6,48.6),(42.6,46.6),(43.8,45.6),(41,42.4),(39.4,39)],'black',-.16); d=c.pano([(49.4,36.6),(50.6,37.4),(53,40.6),(51.8,44),(48.6,48.6),(46.6,46.6),(45.2,45.6),(47.6,42.4),(49,39)],'black',-.02)
    T.traco([(35.6,40.9),(37,44.2),(40.6,48.4),(42.4,46.8),(43.8,45.8)],RED[3],.42); T.traco([(53,40.9),(51.8,44.2),(48.6,48.4),(46.7,46.8),(45.2,45.8)],RED[2],.42)
    # lótus do peito
    for p,n in (([(50.2,51.6),(51,50.2),(52.6,51.7),(51.4,52)],2),([(55.4,51.6),(54.6,50.2),(53,51.7),(54.2,52)],2),([(51.4,51.4),(51.8,49.6),(52.8,51.8)],3),([(54.2,51.4),(53.8,49.6),(52.8,51.8)],2),([(52.8,48.6),(53.6,50.4),(52.8,52),(52,50.4)],4)): T.forma(p,RED[n])
def camiseta(c,v):
    if v=='lado': return LADO['camiseta'](c)
    T=c.T; _braco_dir(c,'black'); _braco_esq(c,'black'); c.pesco(5.2,45)
    c.pano([(39,39.8),(41,42.4),(44.4,43.6),(47.6,42.4),(49.6,39.8),(56,41),(60,47),(59.4,60),(58,76),(31.4,76),(30.8,60),(30,47),(34,41)],'black',.04,DOBRAS[:4])
    T.traco([(38.6,39.8),(41,42.9),(44.4,44.1),(47.6,42.9),(50,39.8)],PANO['black'][0],.5)
    X=lambda P:[(44.4+(x-44.4)*1.,y) for x,y in P]
    for p,n in (([(40.4,54),(42,53.2),(44.2,57),(42,56.4)],2),([(48.4,54),(46.8,53.2),(44.6,57),(46.8,56.4)],2),([(41.8,54.6),(42.4,52),(44.4,57)],3),([(47,54.6),(46.4,52),(44.4,57)],2),([(44.4,50.2),(46,53.6),(44.4,57.6),(42.8,53.6)],3),([(44.4,50.2),(46,53.6),(44.4,57.6)],2)): T.forma(X(p),RED[n])
def aberta(c,v):
    if v=='lado': return LADO['aberta'](c)
    T=c.T; _braco_dir(c,'white'); _braco_esq(c,'white'); c.pesco(5.2,47)
    c.pano([(38,41),(41,44),(44.4,45.6),(47.8,44),(51,41),(54,46),(53,76),(35,76),(35,46)],'black',0,[[(42,58),(44.6,59.8),(47,60)],[(42,67),(44,66.2),(47,64)]])
    T.traco([(40.4,40),(41.6,44),(44.4,47.6),(47,44),(48.2,40)],hexs('#6E6A68')[0]); T.ponto(44.4,48,hexs('#B8B0A0')[0]); T.ponto(44.4,48.3,hexs('#8E8878')[0])
    c.pano([(39,38.4),(38.6,42),(40,48),(40.4,58),(40,76),(31.4,76),(30.8,60),(30,47),(34,41)],'white',.02,[[(33,60),(35,62.4),(38,63.6)],[(33.6,68),(36,69),(39,67.6)],[(37.6,45),(38.4,49),(39,53)]])
    c.pano([(49.6,38.4),(50,42),(48.6,48),(48.2,58),(48.8,76),(58,76),(59.4,60),(60,47),(55.6,41)],'white',.18,[[(51.6,57),(54,59),(57,60)],[(51,68.4),(54,67.6),(57,65.6)],[(49.8,46),(49.2,51),(48.8,56)]])
    c.pano([(39.2,36.4),(37.6,37.2),(35.4,40.4),(36,44),(38,48.6),(39.4,46),(41,43.4),(39.6,40)],'white',-.12); c.pano([(49.6,36.4),(51.2,37.2),(53.4,40.4),(52.8,44),(50.6,48.6),(49.2,46),(47.6,43.4),(49.2,40)],'white',.06)
    for y in(51,57,63): T.ponto(39,y,PANO['white'][0]); T.ponto(39.27,y,PANO['white'][1])
    T.forma([(53,51.4),(54.8,51.4),(54.8,55),(53,55)],RED[3],suave=False); T.pinta(T.mask([(53.9,51.4),(54.8,51.4),(54.8,55),(53.9,55)],False),RED[2])
def colete(c,v):
    if v=='lado': return LADO['colete'](c)
    T=c.T; _braco_dir(c,'black'); _braco_esq(c,'black'); c.pesco(5.2,47)
    c.pano([(38,40),(40,43),(44.6,48.6),(48.6,43),(51,40),(55,41),(56,60),(56,76),(33,76),(33,60),(34,41)],'black',0,[])
    T.traco([(44.7,48),(44.8,56),(44.8,76)],PANO['black'][0],.4)
    for y in(52,57,62): T.ponto(45.6,y,PANO['black'][4]); T.ponto(45.6,y+.27,PANO['black'][0])
    c.pano([(35.6,40.4),(38,45),(41.4,51),(43,57),(43,76),(31.4,76),(31,60),(30.6,48),(33,42)],'grey',-.04,[[(33,69),(37,70.4),(42,70)],[(33,58),(35,60),(38,61)]],cortes=(.12,.36,.72,.95)); c.pano([(53,40.4),(51,45),(48,51),(46.6,57),(46.6,76),(58,76),(59,60),(59.2,48),(56,42)],'grey',.14,[[(48,70),(52,70.4),(57,69)]])
    T.traco([(35.8,41),(38.2,45.4),(41.6,51.2),(43,57),(43,76)],PANO['grey'][4],.3); T.traco([(52.8,41),(50.8,45.4),(48,51.2),(46.8,57),(46.8,76)],PANO['grey'][3],.3)
    c.pano([(39.2,36.6),(37.8,37.4),(35.8,40.4),(37.6,44.6),(41,48.4),(43,47.4),(44.4,46.8),(41.2,43),(39.4,39.4)],'black',-.22); c.pano([(49.4,36.6),(50.8,37.4),(52.6,40.4),(51,44.6),(48,48.4),(46.2,47.4),(44.8,46.8),(47.6,43),(49,39.4)],'black',-.05)
def moletom(c,v):
    if v=='lado': return LADO['moletom'](c)
    T=c.T; c.pano([(33,42),(35.4,36),(39,33),(44,32),(50,33),(53.6,36),(56,42),(50,46),(39,46)],'black',.30); _braco_dir(c,'black','longa'); _braco_esq(c,'black','longa'); c.pesco(5.4,45)
    c.pano(TRONCO,'black',.03,DOBRAS[:4]); T.forma([(40,37),(48.6,37),(47.8,42),(44.4,46),(41,42)],PANO['black'][0])
    c.pano([(33.4,42),(36,36.4),(38.4,34.6),(39.4,38),(41.6,43),(44.4,47),(44.6,51.4),(40,50),(36,46.4)],'black',-.18,[[(36.4,42),(39,46.4),(42.6,49)]]); c.pano([(55.6,42),(53,36.4),(50.4,34.6),(49.4,38),(47.2,43),(44.4,47),(44.4,51.4),(49,50),(53,46.4)],'black',0,[[(52.4,42),(50,46.4),(46.4,49)]])
    c.pano([(36.4,63),(52.6,63),(55.4,76),(33.4,76)],'black',-.1); T.traco([(36.4,63),(44,63.4),(52.6,63)],PANO['black'][0],.4)
    for x,y1,a,b in((41.4,59.6,'#C8BEA4','#8E8674'),(47.4,57.4,'#A39A86','#6A6458')): T.traco([(x,48.6),(x-.2,53),(x+.1,y1)],hexs(a)[0],.56); T.traco([(x+.3,48.8),(x+.1,53),(x+.4,y1)],hexs(b)[0]); T.forma([(x-.4,y1),(x+.6,y1),(x+.5,y1+1.4),(x-.3,y1+1.4)],hexs('#4A4650')[0])
def jaqueta(c,v):
    if v=='lado': return LADO['jaqueta'](c)
    T=c.T; _braco_dir(c,'jacket','longa'); _braco_esq(c,'jacket','longa'); c.pesco(5.2,47)
    c.pano([(38,40),(40,43),(44.6,48.6),(48.6,43),(51,40),(55,46),(54,76),(35,76),(34,46)],'navy',.02,[[(40,58),(42,60),(44,60.6)]])
    T.traco([(44.7,48),(44.8,56),(44.8,76)],PANO['navy'][0],.4)
    for y in(53,59,65): T.ponto(45.5,y,PANO['navy'][4]); T.ponto(45.5,y+.27,PANO['navy'][1])
    c.pano([(39.2,37),(38,37.8),(36.8,40.4),(39,45),(41.4,49),(43.2,47.8),(44.4,46.8),(41.2,43),(39.4,39.4)],'navy',-.2); c.pano([(49.4,37),(50.6,37.8),(51.8,40.4),(50,45),(47.8,49),(46,47.8),(44.8,46.8),(47.6,43),(49,39.4)],'navy',-.02)
    c.pano([(37.4,38.4),(38.4,45),(40.4,53),(41,60),(40.6,76),(31,76),(30.6,60),(30,47),(33.6,41)],'jacket',-.04,[[(33,60),(35.6,62.4),(39,63.4)],[(33.6,69),(36,70),(39.4,68.6)]]); c.pano([(51.4,38.4),(50.4,45),(48.2,53),(47.6,60),(48,76),(58.6,76),(59.6,60),(60,47),(55.4,41)],'jacket',.14,[[(51.6,57),(54,59),(57.4,60)],[(50.6,69),(54,68),(57,66)]])
    c.pano([(38.4,36),(36.4,37.2),(33.4,41),(34,45),(37.2,49.6),(38.8,47),(40.4,45),(38.6,41)],'jacket',-.28); c.pano([(50.2,36),(52.2,37.2),(55.2,41),(54.6,45),(51.4,49.6),(49.8,47),(48.2,45),(50,41)],'jacket',-.06)
    T.forma([(53.6,51),(55.2,51),(55.2,53.4),(53.6,53.4)],hexs('#C24A5C')[0],suave=False); T.pinta(T.mask([(54.6,51),(55.2,51),(55.2,53.4),(54.6,53.4)],False),hexs('#8E3044')[0])
def cab_lotus(s):
    T=s.T; P=s.pal
    sil=T.mask([(-28,-6),(-32,-14),(-33,-25),(-29,-33),(-20,-39),(-8,-42),(6,-42),(20,-41),(31,-36),(37,-27),(38,-15),(36,-4),(33,1),(30.5,-3),(29,-11),(25,-18),(14,-20),(0,-19),(-12,-20),(-22,-18),(-26,-12)]); T.pinta(sil,P[1])
    T.pinta(sil&T.mask([(22,-44),(44,-44),(44,4),(28,4),(27,-14),(22,-24)]),P[0])
    M=[([(34,-26),(39,-18),(38,-9),(33,1)],7,1),([(28,-28),(34,-19),(33,-10),(30,-3)],7,1),([(22,-36),(33,-36),(39,-29),(41,-20)],9,1),([(12,-37),(22,-43),(31,-42),(38,-37)],10,1),([(2,-36),(8,-46),(17,-50),(27,-49)],10,2),([(10,-36),(18,-44),(26,-47),(33,-44)],8,1),
       ([(-6,-34),(-9,-44),(-3,-50),(6,-52)],10,2),([(-14,-32),(-22,-39),(-22,-45),(-17,-50)],9,2),([(-18,-28),(-28,-32),(-34,-32),(-38,-28)],9,2),([(-18,-24),(-28,-25),(-33,-20),(-36,-14)],10,2),([(-22,-22),(-29,-18),(-30,-11),(-28,-5)],7,2),
       ([(22,-34),(30,-28),(32,-19),(29,-11)],10,1),([(12,-35),(22,-31),(27,-23),(27,-14)],11,1),([(5,-37),(15,-33),(20,-24),(18,-11)],11,2),([(10,-40),(1,-37),(4,-28),(10,-18)],11,2),([(6,-41),(-5,-38),(-6,-26),(0,-12)],12,3),([(0,-41),(-13,-38),(-15,-28),(-10,-17)],12,2),([(-4,-42),(-18,-39),(-24,-28),(-19,-13)],11,3),([(-10,-40),(-24,-37),(-31,-28),(-31,-18)],8,2)]
    for p,l,n in M: s.mecha(p,l,n)
def cab_preto_solto(s):
    T=s.T; P=s.pal
    sil=T.mask([(-28,-4),(-32,-12),(-34,-24),(-30,-34),(-20,-40),(-6,-43),(10,-43),(24,-40),(34,-34),(39,-24),(39,-10),(36,-1),(32,2),(30.5,-3),(29,-11),(25,-18),(14,-20),(0,-19),(-12,-19),(-22,-17),(-26,-10)]); T.pinta(sil,P[1])
    M=[([(36,-26),(40,-18),(39,-8),(34,2)],6,1),([(31,-26),(34,-18),(33,-10),(31,-3)],5,1),([(24,-38),(34,-36),(39,-28),(41,-20)],7,1),([(10,-40),(20,-44),(29,-42),(35,-36)],8,1),([(2,-39),(-4,-44),(-14,-44),(-22,-41)],7,2),([(-14,-36),(-26,-38),(-33,-32),(-36,-24)],8,2),([(-20,-30),(-31,-28),(-34,-19),(-33,-10)],8,2),([(-22,-22),(-28,-18),(-29,-11),(-28,-4)],5,1),
       ([(20,-36),(29,-30),(32,-21),(31,-9)],9,1),([(12,-37),(22,-31),(26,-22),(24,-10)],9,1),([(4,-38),(14,-33),(18,-23),(15,-13)],9,2),([(-2,-40),(6,-34),(9,-23),(5,-9)],10,2),([(-6,-41),(-3,-34),(0,-23),(-4,-12)],9,1),([(-8,-41),(-13,-34),(-11,-22),(-14,-8)],10,2),([(-12,-39),(-22,-33),(-22,-21),(-20,-12)],9,2),([(-18,-36),(-28,-31),(-29,-20),(-27,-7)],8,2)]
    for p,l,n in M: s.mecha(p,l,n)
def cab_curto(s):
    T=s.T; P=s.pal
    sil=T.mask([(-28,-2),(-29.5,-10),(-30,-22),(-26,-32),(-16,-39),(0,-42),(16,-40),(28,-34),(34,-24),(35,-10),(34,1),(30,3),(29,-6),(28,-15),(22,-19),(8,-20),(-8,-20),(-20,-18),(-26,-13),(-26.5,-4)]); T.pinta(sil,P[1]); T.pinta(sil&T.mask([(20,-44),(40,-44),(40,6),(28,6),(27,-14),(21,-22)]),P[0])
    for p,l,n in [([(-4,-39),(-16,-36),(-24,-29),(-26,-21)],4,2),([(4,-37),(-8,-34),(-17,-28),(-20,-21)],4,2),([(10,-35),(0,-32),(-9,-27),(-12,-21)],4,2),([(16,-34),(8,-30),(0,-26),(-3,-21)],4,2),([(20,-32),(14,-28),(8,-24),(6,-21)],4,1),([(26,-30),(21,-26),(17,-22),(15,-20)],4,1),([(8,-41),(16,-39),(24,-35),(29,-28)],4,1),([(-26,-20),(-28,-14),(-28,-8),(-27.4,-3)],2.4,1)]: s.mecha(p,l,n,sil)
def cab_pixel(s):
    T=s.T
    sil=T.mask([(-28,-3),(-30,-12),(-31,-24),(-27,-33),(-18,-39),(-2,-43),(14,-41),(28,-36),(35,-26),(36,-12),(34.5,0),(30.5,1),(29.4,-8),(27,-15),(20,-18),(6,-19),(-8,-19),(-20,-17),(-26,-12),(-26.6,-5)]); s.cachos(sil,5.4,3.5,4)
def cab_irisac(s):
    T=s.T
    sil=T.mask([(-28,0),(-33,-8),(-37,-20),(-36,-32),(-28,-43),(-14,-50),(4,-52),(22,-49),(34,-41),(39,-29),(39.5,-15),(36,-4),(32,2),(30,-2),(29,-12),(24,-17),(8,-19),(-8,-19),(-21,-17),(-26,-12),(-26.6,-4)]); s.cachos(sil,6.,4.2,12)
def cab_shiva(s):
    """Raspado: só a sombra do cabelo no alto do crânio."""
    T=s.T; S=s.S; som=S[2]*.62+hexs('#6E6460')[0]*.38; som2=S[1]*.7+hexs('#4A4450')[0]*.3; c=T.tr([(2,-3)])[0]
    d=((T.xx-c[0])/33)**2+((T.yy-c[1])/37)**2; e=((T.xx-c[0]+2)/31)**2+((T.yy-c[1]-3)/38)**2; m=s.cara&(e>1)&(T.yy<c[1]-13); T.pinta(m,som); T.pinta(m&(T.xx>c[0]+20),som2)

registra('lotus',cabeca=CABECA['lotus'],
 corpo=dict(skin='fair',hair='blond',iris='#5F7F70',top='black',pants='pants',shoe='shoe',sleeve='short',pose='belt',kind='polo',tat='lotus'),
 medida=dict(y0=16,boca=(16,5,8),bl=16,fio='onda',traco=dict(cores=dict(b='#5A4030',B='#7E6038',y='#96753F'),barba_longa=True,barba_luz=True,labio_duplo=True)),
 rosto=dict(pele='fair',cabelo='loiro',barba='loira',barba_cor='loira_barba',iris='#5F8F80',sob_cor=CABELO['loira_barba'],sob=2.8,frente=cab_lotus,frente_lado=_perfil('lotus'),roupa=polo,queixo=36))
registra('pixel',cabeca=CABECA['pixel'],
 corpo=dict(skin='tan',hair='curly',iris='#201018',top='white',pants='slate',shoe='sneak',sleeve='short',pose='laptop',kind='open',tat='pixel'),
 medida=dict(y0=15,boca=(17,5,9),bl=17,fio='cacho',traco=dict(oculos='escuro')),
 rosto=dict(pele='tan',cabelo='cacheado',barba='mosca',iris='#2A161C',oculos='aviador',sob=3.2,sob_y=-2.2,frente=cab_pixel,frente_lado=_perfil('cacho'),roupa=aberta,larg=-1))
registra('atomx',cabeca=CABECA['atomx'],
 corpo=dict(skin='tan',hair='black',iris='#3A2218',top='black',pants='slate',shoe='brown',sleeve='short',pose='cross',kind='vest'),
 medida=dict(y0=16,boca=(15,6,9),bl=16,fio='onda',traco=dict(sobr_forte=True)),
 rosto=dict(pele='tan',cabelo='preto',barba='cheia',barba_cor='barba_preta',iris='#5A3422',sob=3.6,frente=cab_curto,frente_lado=_perfil('curto'),roupa=colete))
registra('shiva',cabeca=CABECA['shiva'],
 corpo=dict(skin='fair',hair='red',iris='#6A8C94',top='black',pants='grey',shoe='shoe',sleeve='long',pose='tool',kind='hood'),
 medida=dict(y0=14,boca=(15,7,9),bl=16,fio='onda',traco=dict(oculos='aro',barba_luz=True,topo_fixo=True)),
 rosto=dict(pele='fair',cabelo='careca',barba='longa',barba_cor='ruiva_barba',iris='#6A9CA8',sob=2.8,sob_y=-1.8,oculos='redondo',frente=cab_shiva,frente_lado=_perfil('raspado'),roupa=moletom))
registra('irisac',cabeca=CABECA['irisac'],
 corpo=dict(skin='browns',hair='curly',iris='#2C1810',top='jacket',pants='navy',shoe='brown',sleeve='long',pose='cross',kind='jacket'),
 medida=dict(y0=14,boca=(17,6,10),bl=18,fio='cacho',traco=dict(cores=dict(w='#DDD5BC'),sobr_forte=True,dentes=True)),
 rosto=dict(pele='browns',cabelo='cacheado',barba='cavanhaque',barba_cor='barba_preta',iris='#4A2A1C',sob=3.4,dentes=True,riso=1.6,nariz=1,frente=cab_irisac,frente_lado=_perfil('crespo'),roupa=jaqueta))
registra('lotus_b',cabeca=CABECA['lotus_b'],
 corpo=dict(skin='fair',hair='black',iris='#2E1C14',top='black',pants='pants',shoe='shoe',sleeve='short',pose='belt',kind='tee',tat='lotus_b'),
 medida=dict(y0=16,boca=(16,5,8),bl=16,fio='onda',traco=dict(sobr_forte=True)),
 rosto=dict(pele='fair',cabelo='preto',barba='fina',barba_cor='barba_preta',iris='#4A2E22',sob=3.2,brinco=True,frente=cab_preto_solto,frente_lado=_perfil('solto'),roupa=camiseta))
