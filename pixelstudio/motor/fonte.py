"""Letra em pixels, desenhada em grade: maiúscula de 7 de altura, minúscula de 5, acentos do português. Três tamanhos:
'p' (legenda, balão, placa), 'g' (título: o dobro, com as diagonais arredondadas) e 'gg' (o triplo: título da tela deitada). escreve(texto) -> máscara; largura(texto) em pixels."""
import numpy as np
from functools import lru_cache
G={
'A':'.xxx./x...x/x...x/xxxxx/x...x/x...x/x...x','B':'xxxx./x...x/x...x/xxxx./x...x/x...x/xxxx.','C':'.xxx./x...x/x..../x..../x..../x...x/.xxx.',
'D':'xxxx./x...x/x...x/x...x/x...x/x...x/xxxx.','E':'xxxx/x.../x.../xxx./x.../x.../xxxx','F':'xxxx/x.../x.../xxx./x.../x.../x...','G':'.xxx./x...x/x..../x.xxx/x...x/x...x/.xxx.',
'H':'x...x/x...x/x...x/xxxxx/x...x/x...x/x...x','I':'xxx/.x./.x./.x./.x./.x./xxx','J':'...x/...x/...x/...x/...x/x..x/.xx.','K':'x...x/x..x./x.x../xx.../x.x../x..x./x...x',
'L':'x.../x.../x.../x.../x.../x.../xxxx','M':'x...x/xx.xx/x.x.x/x.x.x/x...x/x...x/x...x','N':'x...x/xx..x/x.x.x/x..xx/x...x/x...x/x...x','O':'.xxx./x...x/x...x/x...x/x...x/x...x/.xxx.',
'P':'xxxx./x...x/x...x/xxxx./x..../x..../x....','Q':'.xxx./x...x/x...x/x...x/x.x.x/x..x./.xx.x','R':'xxxx./x...x/x...x/xxxx./x.x../x..x./x...x','S':'.xxxx/x..../x..../.xxx./....x/....x/xxxx.',
'T':'xxxxx/..x../..x../..x../..x../..x../..x..','U':'x...x/x...x/x...x/x...x/x...x/x...x/.xxx.','V':'x...x/x...x/x...x/x...x/x...x/.x.x./..x..','W':'x...x/x...x/x...x/x.x.x/x.x.x/xx.xx/x...x',
'X':'x...x/x...x/.x.x./..x../.x.x./x...x/x...x','Y':'x...x/x...x/.x.x./..x../..x../..x../..x..','Z':'xxxxx/....x/...x./..x../.x.../x..../xxxxx',
'a':'..../..../.xx./...x/.xxx/x..x/.xxx','b':'x.../x.../xxx./x..x/x..x/x..x/xxx.','c':'.../.../.xx/x../x../x../.xx','d':'...x/...x/.xxx/x..x/x..x/x..x/.xxx','e':'..../..../.xx./x..x/xxxx/x.../.xxx',
'f':'.xx/x../xxx/x../x../x../x..','g':'..../..../.xxx/x..x/x..x/x..x/.xxx/...x/.xx.','h':'x.../x.../xxx./x..x/x..x/x..x/x..x','i':'x/./x/x/x/x/x','j':'.x/../.x/.x/.x/.x/.x/.x/x.','k':'x.../x.../x..x/x.x./xx../x.x./x..x',
'l':'x./x./x./x./x./x./.x','m':'...../...../xxxx./x.x.x/x.x.x/x.x.x/x.x.x','n':'..../..../xxx./x..x/x..x/x..x/x..x','o':'..../..../.xx./x..x/x..x/x..x/.xx.','p':'..../..../xxx./x..x/x..x/x..x/xxx./x.../x...',
'q':'..../..../.xxx/x..x/x..x/x..x/.xxx/...x/...x','r':'.../.../x.x/xx./x../x../x..','s':'..../..../.xxx/x.../.xx./...x/xxx.','t':'x../x../xxx/x../x../x../.xx','u':'..../..../x..x/x..x/x..x/x..x/.xxx','v':'...../...../x...x/x...x/x...x/.x.x./..x..',
'w':'...../...../x...x/x.x.x/x.x.x/x.x.x/.x.x.','x':'..../..../x..x/x..x/.xx./x..x/x..x','y':'..../..../x..x/x..x/x..x/x..x/.xxx/...x/.xx.','z':'..../..../xxxx/...x/.xx./x.../xxxx',
'0':'.xxx./x...x/x..xx/x.x.x/xx..x/x...x/.xxx.','1':'.x./xx./.x./.x./.x./.x./xxx','2':'.xxx./x...x/....x/..xx./.x.../x..../xxxxx','3':'xxxx./....x/....x/.xxx./....x/....x/xxxx.','4':'...x./..xx./.x.x./x..x./xxxxx/...x./...x.',
'5':'xxxxx/x..../xxxx./....x/....x/x...x/.xxx.','6':'.xxx./x..../x..../xxxx./x...x/x...x/.xxx.','7':'xxxxx/....x/...x./...x./..x../..x../..x..','8':'.xxx./x...x/x...x/.xxx./x...x/x...x/.xxx.','9':'.xxx./x...x/x...x/.xxxx/....x/....x/.xxx.',
'.':'./././././x/x'.replace('./x/x','./x/x'),',':'../../../../../.x/.x/x.','!':'x/x/x/x/x/./x','?':'.xxx./x...x/....x/..xx./..x../...../..x..',':':'././x/./././x','…':'...../...../...../...../...../...../x.x.x',';':'../../.x/../../.x/.x/x.',
'-':'.../.../.../xxx/.../.../...','–':'..../..../..../xxxx/..../..../....','—':'...../...../...../xxxxx/...../...../.....','+':'...../..x../..x../xxxxx/..x../..x../.....','=':'..../..../xxxx/..../xxxx/..../....','/':'...x/...x/..x./..x./.x../x.../x...',
'"':'x.x/x.x/.../.../.../.../...',"'":'x/x/./././././'[:13],'(':'.x/x./x./x./x./x./.x',')':'x./.x/.x/.x/.x/.x/x.','%':'xx..x/xx.x./...x./..x../.x.../.x.xx/x..xx','&':'.xx../x..x./x.x../.x.../x.x.x/x..x./.xx.x','#':'.x.x./.x.x./xxxxx/.x.x./xxxxx/.x.x./.x.x.',
'@':'.xxx./x...x/x.xxx/x.x.x/x.xxx/x..../.xxxx','*':'.../x.x/.x./x.x/.../.../...','º':'xxx/x.x/xxx/.../.../.../...','ª':'xxx/x.x/xxx/.../.../.../...','→':'...../..x../...x./xxxxx/...x./..x../.....','·':'././././x/././.'[:13],'$':'..x../.xxxx/x.x../.xxx./..x.x/xxxx./..x..'}
G["'"]='x/x/././././.'; G['·']='./././x/././.'; G['.']='./././././x/x'
G['«']='...../...../..x.x/.x.x./x.x../.x.x./..x.x'; G['»']='...../...../x.x../.x.x./..x.x/.x.x./x.x..'
G['“']=G['”']=G['"']; G['‘']=G['’']=G["'"]
ACENTO={'á':'a´','à':'a`','â':'a^','ã':'a~','é':'e´','ê':'e^','í':'i´','ó':'o´','ô':'o^','õ':'o~','ú':'u´','ü':'u¨','ç':'c¸'}
AC={'´':'..x/.x.','`':'x../.x.','^':'.x./x.x','~':'.x.x/x.x.','¨':'x.x/...'}
def _g(s): return np.array([[c=='x' for c in l] for l in s.split('/')])
TOPO=3      # linhas livres acima da maiúscula, para o acento
VEZES=dict(p=1,g=2,gg=3)      # quantas vezes cada tamanho amplia a letra de 12 linhas
@lru_cache(None)
def glifo(c):
    """Máscara de 12 linhas: 3 de acento, 7 de corpo, 2 de perna."""
    if c==' ': return np.zeros((12,3),bool)
    b=c; a=None
    if c.lower() in ACENTO: b,a=ACENTO[c.lower()]; b=b if c.islower() else b.upper()
    if b not in G: b='?'
    g=_g(G[b]); o=np.zeros((12,g.shape[1]),bool); o[TOPO:TOPO+g.shape[0]]=g
    if a=='¸':
        k=g.shape[1]//2; o[10,k]=True; o[11,k-1]=True
    elif a:
        m=_g(AC[a]); alto=TOPO-1-m.shape[0]+(2 if b.islower() else 0); w=max(o.shape[1],m.shape[1]); p=np.zeros((12,w),bool); d=(w-o.shape[1])//2; p[:,d:d+o.shape[1]]=o
        if b=='i': p[TOPO:TOPO+2]=False
        e=(w-m.shape[1]+(1 if a=='´' else 0))//2; e=min(max(e,0),w-m.shape[1]); p[alto:alto+m.shape[0],e:e+m.shape[1]]|=m; o=p
    return o
@lru_cache(4096)
def escreve(texto,tam='p',negrito=False):
    """Máscara (altura, largura). 'p' = 12 linhas; 'g' = 24; 'gg' = 36. A linha de base é a 10 (a 20, a 30)."""
    if not texto: return np.zeros((12*VEZES[tam],0),bool)
    p=[]
    for c in texto:
        g=glifo(c)
        if negrito: g=np.pad(g,((0,0),(0,1))); g=g|np.roll(g,1,1)
        p+=[g,np.zeros((12,1),bool)]
    m=np.concatenate(p[:-1],1)
    if tam=='g':
        a=np.pad(m,1); C=a[1:-1,1:-1]; A,B,D,E=a[:-2,1:-1],a[1:-1,2:],a[1:-1,:-2],a[2:,1:-1]; o=np.empty((24,m.shape[1]*2),bool)
        # só preenche o canto de dentro das diagonais: nada some, a haste fica com 2 px
        o[::2,::2]=C|(A&D); o[::2,1::2]=C|(A&B); o[1::2,::2]=C|(D&E); o[1::2,1::2]=C|(B&E); m=o
    elif tam=='gg':      # a mesma regra: cada ponto vira 3x3 e só o canto de dentro da diagonal é preenchido
        a=np.pad(m,1); C=a[1:-1,1:-1]; A,B,D,E=a[:-2,1:-1],a[1:-1,2:],a[1:-1,:-2],a[2:,1:-1]; o=C.repeat(3,0).repeat(3,1)
        for l,k,q in ((0,0,A&D),(0,2,A&B),(2,0,D&E),(2,2,B&E)): o[l::3,k::3]|=q
        m=o
    return m
def largura(texto,tam='p',negrito=False): return escreve(texto,tam,negrito).shape[1]
def quebra(texto,larg,tam='p',negrito=False):
    """Quebra em linhas que cabem em `larg` pixels. Devolve lista de listas de índices de palavra."""
    P=texto.split(); linhas=[[]]; x=0; e=largura(' ',tam,negrito)+2*VEZES[tam]
    for i,p in enumerate(P):
        w=largura(p,tam,negrito)
        if linhas[-1] and x+e+w>larg: linhas.append([]); x=0
        x+=w+(e if linhas[-1] else 0); linhas[-1].append(i)
    return linhas
def contorna(m):
    """Máscara 1 px maior, nos oito lados: contorno da letra."""
    a=np.pad(m,1); return a|np.roll(a,1,0)|np.roll(a,-1,0)|np.roll(a,1,1)|np.roll(a,-1,1)|np.roll(np.roll(a,1,0),1,1)|np.roll(np.roll(a,1,0),-1,1)|np.roll(np.roll(a,-1,0),1,1)|np.roll(np.roll(a,-1,0),-1,1)
if __name__=='__main__':
    import sys,os; from io_ import write
    L=[('ABCDEFGHIJKLMNOPQRS','p'),('TUVWXYZ 0123456789','p'),('abcdefghijklmnopqrstuvwxyz','p'),('áàâãéêíóôõúüç ÁÃÇÉÊÍÓÕÚ','p'),('.,;:!?…-–"“()%&#@/+=→$*º\'','p'),('Não some nada: o backup já está pronto!','p'),('Pixel Atomx','g'),('ação não Çé 123?!','g')]
    y=2; im=np.zeros((160,190,3),np.float32)+.08
    for t,s in L: m=escreve(t,s); h,w=m.shape; w=min(w,186); im[y:y+h,2:2+w][m[:,:w]]=(.95,.92,.85); y+=h+2
    write(sys.argv[1],im,6)
