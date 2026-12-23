"""Cabeças do elenco de apoio, na mesma linguagem de gente_grades.py.

Letras a mais: Y P Q X pano do chapéu, boné, lenço ou capuz (da luz à sombra) · m n N enfeites (bolinha, flor, crista, brinco)."""
def J(*b): return '\n'+'\n'.join(x.strip('\n') for x in b)+'\n'
NUCA=".....SSssssdd\n.....SSssssdd\n.....SSssssdd"
NUCAL="....SSsssssddd\n....SSsssssddd\n....SSsssssddd"
BF="""......PYPPP
....PYYPPPPPQ
...PYYPPPPPPQQQ
..PYYPPPPPPPPQQQ
..PYPPPPPPPPPQQQQ
..PPPPPPPPPPPPQQQ
.YYYYYYYYYPPPPQQQ
YYYPPPPPPPPPPQQXX"""
BL=""".........PYPPP
.......PYYPPPPPQ
......PYYPPPPPPQQQ
.....PYYPPPPPPPPQQQ
.....PYPPPPPPPPPQQQQ
.....PPPPPPPPPPPPQQQ
.YYYYYYPPPPPPPPPQQQQ
.XPPPPPPPPPPPPPPQQXX"""
BC="""......PYPPP
....PYYPPPPPQ
...PYYPPPPPPQQQ
..PYYPPPPPPPPQQQ
..PYPPPPPPPPPQQQQ
..PPPPPPPPPPPPQQQ
..YPPPPPPPPPPPQQQ
..PPPXXXXXXPPQQXX
..HPXHhHhhhXQhhh"""
COQ=""".....HyHhHyHh
....yHhyHhyHHh
....HhyHhyHhHh
.....HyHhHyHh
....yHyHHyHHHh
..yHhyHhyHhyHhhh
..HhyHhyHhyHhHhh"""
def tres_quartos(costas,olho):
    """3/4 de costas a partir das costas: abre a face e a orelha do lado esquerdo (quem tem chapéu largo ou capuz fica como está)."""
    L=[list(q) for q in costas.strip('\n').split('\n')]
    for j in range(olho-2,min(olho+7,len(L))):
        q=L[j]; a=next(i for i,c in enumerate(q) if c!='.'); a=min(a,3); 
        if j>=olho+3: a=max(a-1,2)
        novo={olho-2:'SSs',olho-1:'bSSs',olho:'SSSSsSd',olho+1:'SSSSsSd',olho+2:'SrSSsdd',olho+3:'SSSSss',olho+4:'SSSSss',olho+5:'rSSSss',olho+6:'SSSsss'}[j]
        while len(q)<a+len(novo): q.append('.')
        for k,c in enumerate(novo):
            if q[a+k] in 'PQXYnN' : continue
            q[a+k]=c
    for q in L[olho+7:]:
        for k in range(min(4,len(q))):
            if q[k] in 'hHyn': q[k]='.'
    return '\n'+'\n'.join(''.join(q) for q in L)+'\n'
