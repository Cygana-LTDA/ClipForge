"""Quem é quem: cores (nomes de rampa em gente_tela.RAMPA), medidas do corpo e roupa. Pessoas inventadas; nenhum nome real.

larg = largura do tronco, ombro = meia distância entre os ombros (14,7 = aprovado), alt = altura dos ossos, membro = grossura, quadril = largura do quadril.
"""
from gente_tela import rampa
for n,c in {'amarelo':('#3E2A1A','#80581E','#BE8E2C','#E2B646','#F2D578'),'palha':('#3C2A1E','#7A5A34','#B08A4E','#D0AC68','#E8CD90'),
 'capa':('#25343A','#466458','#739A7C','#A2C29A','#C8DCB8'),'oriental':('#3C2630','#7C5042','#B08058','#D6AC82','#E8C8A0'),'petroleo':('#081A20','#0F3138','#1B4E54','#2F7270','#5C9A8E'),
 'dino':('#1A2A1C','#32502C','#55803A','#7DA64C','#A8C66E'),'pelegato':('#3A1C14','#7A4020','#B86E2E','#DC9A4A','#F0C27C'),
 'xadrez':('#1C1210','#3E261C','#694430','#8E6444','#B08A60'),'pijama':('#22263C','#40486A','#66749A','#92A0B8','#BCC4CC'),'claro':('#34343E','#5C5E68','#8A8D90','#B2B3AC','#CFCBBB'),
 'amareloclaro':('#4E4038','#94804E','#CDB86A','#E6D68E','#F2E8B4'),'macacao':('#0A0E1C','#141E38','#22305A','#354A7C','#55709A')}.items(): rampa(n,*c)
ELENCO={
 'lotus':dict(skin='fair',hair='blond',iris='#5F7F70',top='black',pants='pants',shoe='shoe',sleeve='short',pose='belt',kind='polo',tat='lotus'),
 'pixel':dict(skin='tan',hair='curly',iris='#201018',top='white',pants='slate',shoe='sneak',sleeve='short',pose='laptop',kind='open',tat='pixel'),
 'atomx':dict(skin='tan',hair='black',iris='#3A2218',top='black',pants='slate',shoe='brown',sleeve='short',pose='cross',kind='vest'),
 'shiva':dict(skin='fair',hair='red',iris='#6A8C94',top='black',pants='grey',shoe='shoe',sleeve='long',pose='tool',kind='hood'),
 'irisac':dict(skin='browns',hair='curly',iris='#2C1810',top='jacket',pants='navy',shoe='brown',sleeve='long',pose='cross',kind='jacket'),
 'lotus_b':dict(skin='fair',hair='black',iris='#2E1C14',top='black',pants='pants',shoe='shoe',sleeve='short',pose='belt',kind='tee',tat='lotus_b'),
 # LOTUS
 'padeira':dict(skin='tan',hair='prata',iris='#2A1812',top='mostarda',pants='tan',shoe='brown',sleeve='short',kind='vestido',baixo='white',larg=1.06,ombro=13.6,alt=.88,membro=1.06,quadril=1.1,batom='#A03C34',lenco='creme',bolinha='#B4402E',sobr=0),
 'fornecedor':dict(skin='rosada',hair='castanho',iris='#2E1C14',top='claro',pants='slate',shoe='brown',sleeve='short',kind='camisa',larg=1.0,ombro=14.4,bone=True,cores=('claro','oliva','creme')),
 # PIXEL
 'zelador':dict(skin='escura',hair='branco',iris='#1C1010',top='claro',baixo='verde',pants='grey',shoe='shoe',sleeve='long',kind='colete',larg=.88,ombro=13.4,alt=1.03,membro=.86,chaves=True),
 'dona_gato':dict(skin='browns',hair='escuro',iris='#1C1010',top='amarelo',pants='pijama',shoe='sneak',sleeve='long',kind='moletom',larg=1.0,ombro=13.4,alt=.95,membro=1.0,xadrez='#C2563E',batom='#96403A',oculos='#4E3428',meia=True,sobr=0,bolinha='#C0443A'),
 # ATOMX
 'estoquista_a':dict(skin='rosada',hair='acaju',iris='#4A5A3A',top='creme',baixo='verde',pants='brown',shoe='shoe',sleeve='short',kind='colete',larg=.84,ombro=12.2,alt=.88,membro=.84,batom='#A85048',sobr=0,bolinha='#4E8A62',cinto='leitor',cintura=.13),
 'estoquista_b':dict(skin='tan',hair='black',iris='#2A1812',top='xadrez',pants='slate',shoe='brown',sleeve='long',kind='suspensorio',larg=1.0,ombro=15.,alt=1.08,xadrez='#2A1A16',chapeu='palha',cinto='tablet'),
 # SHIVA
 'mae':dict(skin='escura',hair='escuro',iris='#1C1010',top='capa',baixo='white',pants='pants',shoe='sneak',sleeve='long',kind='capa',larg=.96,ombro=13.2,alt=.95,membro=.95,batom='#8E3430',sobr=0,listra='#3A4A6A'),
 'crianca':dict(skin='escura',hair='escuro',iris='#1C1010',top='amarelo',pants='slate',shoe='petroleo',sleeve='long',kind='capinha',larg=.70,ombro=8.6,alt=.58,membro=.72,dino='dino',cap='amarelo'),
 # IRISAC
 'florista':dict(skin='rosada',hair='castanho',iris='#4A5A3A',top='creme',baixo='oliva',pants='slate',shoe='brown',sleeve='short',kind='avental',larg=.92,ombro=13.6,alt=1.0,membro=.9,oculos='#4A3024',flor='#DE5262'),
 'namorada':dict(skin='oriental',hair='black',iris='#2A1812',top='amareloclaro',pants='oriental',shoe='red',sleeve='short',kind='vestido',baixo=None,larg=.82,ombro=11.8,alt=.94,membro=.78,quadril=1.0,batom='#B03A3E',brinco='#E8CD90',cintura=.15,sobr=0),
 'encanador':dict(skin='tan',hair='branco',iris='#2A1812',top='claro',baixo='macacao',pants='macacao',shoe='brown',sleeve='short',kind='macacao',larg=1.2,ombro=15.2,alt=.95,membro=1.16,bone=True,boneramp='macacao',chave=True),
}
