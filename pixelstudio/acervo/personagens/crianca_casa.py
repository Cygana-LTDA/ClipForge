"""O menino em casa: a criança do elenco sem a capa de dinossauro. O vídeo importa: from acervo.personagens import crianca_casa; Ator('crianca_casa', acao='engatinhar').
O rosto de perto é o da criança com o capuz baixo: Close('crianca', ...)."""
from gente_elenco import ELENCO,registra
from gente_grades import G,META
FICHAS=[{'id':'crianca_casa','nome':'criança em casa','resumo':'o menino sem a capa, de moletom listrado e calça mostarda','canal':'livre','vistas':['frente','lado','3q_costas','costas'],'acoes':'todas as pessoas'}]
from gente_tela import RAMPA,rampa
if 'listrado' not in RAMPA: rampa('listrado','#1E2A4A','#36507E','#6282AE','#9AB4CC','#D2DEDC')
registra('crianca_casa',corpo={**ELENCO['crianca'],**dict(kind='tee',top='listrado',sleeve='long',pants='mostarda',shoe='sneak',cabeca='mae',cap=None,dino=None,larg=.66)},cabeca=G['mae'],medida=META['mae'])
