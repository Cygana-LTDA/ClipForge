"""A flor facetada da Lotus Squad em pixels, nos dois tamanhos da placa de «Com quem eu falo?»: 46 e 24 pixels de largura.
    placa_lotus(S, 0, 2.2, 4, simbolo=flor_lotus())         a placa pendurada com a flor (acervo/objetos/marcas.py)
Cada letra é uma faceta. É desenho para estes dois tamanhos: para uma tela inteira falta o vetor da marca."""
import numpy as np
from motor import hexs
FICHAS=[
 {'id':'desenho_flor_lotus','nome':'flor da Lotus','resumo':'a flor facetada da marca, em 46 ou 24 pixels de largura','canal':'lotus','codigo':'flor_lotus','exemplo':{'chama':[]}},
]
TONS={'a':'#7E1620','b':'#A6151F','c':'#D02A33'}
DESENHO={
 46:(
  '..............................................',
  '..............................................',
  '......................bc......................',
  '......................bc......................',
  '.....................bbcc.....................',
  '....................bbbccc....................',
  '....................bbbccc....................',
  '...................bbbbcccc...................',
  '...................bbbbcccc...................',
  '..................bbbbbccccc..................',
  '..................bbbbbccccc..................',
  '.................bbbbbbcccccc.................',
  '.................bbbbbbcccccc.................',
  '................bbbbbbbccccccc................',
  '.c..............bbbbbbbccccccc..............c.',
  '.bcc............bbbbbbbccccccc............ccb.',
  '..bccc..........bbbbbbbcccccca..........cccb..',
  '..bbcccc.........bbbbbbcccccc.........ccccbb..',
  '..bbbccccc.......abbbbbccccca.......cccccbbb..',
  '...bbbcccccc.....abbbbbccccaa.....ccccccbbb...',
  '...bbbbccccccc....abbbbcccca....cccccccbbbb...',
  '...bbbaccccccc....aabbbcccaa....ccccccaabbb...',
  '....bbaaccccccc...aabbbcccaa...cccccccaabb....',
  '....bbaaacccccc....aabbccaa....ccccccaaabb....',
  '.....baaaacccccc...aabbccaa...ccccccaaaab.....',
  '.....baaaaaccccc...aaabcaaa...cccccaaaaab.....',
  '.....baaaaaaccccc...aabcaa...cccccaaaaaab.....',
  '......aaaaaaacccc...aaaaaa...ccccaaaaaaa......',
  '..c....aaaaaaacccc..aaaaaa..ccccaaaaaaa....c..',
  '..ccc...aaaaaacccc...aaaa...ccccaaaaaa...ccc..',
  '...ccc....aaaaacccc..aaaa..ccccaaaaa....ccc...',
  '...bbccc...aaaaaccc..aaaa..cccaaaaa...cccbb...',
  '....bbacc....aaaacc...aa...ccaaaa....ccabb....',
  '.....baaacc....aaacc..aa..ccaaa....ccaaab.....',
  '.....baaaaac....aaac..aa..caaa....caaaaab.....',
  '......aaaaaacc....aac....caa....ccaaaaaa......',
  '........aaaaaac....aa....aa....caaaaaa........',
  '............aaaac....c..c....caaaa............',
  '...............aaa..........aaa...............',
  '..................aa......aa..................',
  '..............................................',
 ),
 24:(
  '........................',
  '...........bc...........',
  '...........bc...........',
  '..........bbcc..........',
  '..........bbcc..........',
  '.........bbbccc.........',
  '.........bbbccc.........',
  '........bbbbcccc........',
  '.bc......bbbccc......cb.',
  '.bbcc....bbbccc....ccbb.',
  '..bcccc..abbcca..ccccb..',
  '..bacccc..abca..ccccab..',
  '..baaccc..abca..cccaab..',
  '...aaaccc.aaaa.cccaaa...',
  '...aaaacc..aa..ccaaaa...',
  '.cc..aaacc.aa.ccaaa..cc.',
  '..bcc..aac.aa.caa..ccb..',
  '...aac..aac..caa..caa...',
  '....aaac..a..a..caaa....',
  '.......aa......aa.......',
  '........................',
 ),
}
def flor_lotus(larg=46):
    """(img, m) da flor. larg: 46 ou 24."""
    if larg not in DESENHO: raise ValueError(f'flor_lotus: larg={larg!r}: há {tuple(DESENHO)}')
    q=np.array([list(l) for l in DESENHO[larg]]); i=np.zeros(q.shape+(3,),np.float32)
    for k,c in TONS.items(): i[q==k]=hexs(c)[0]
    return i,q!='.'
