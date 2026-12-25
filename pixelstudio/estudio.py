"""Estúdio: transforma as salas paradas em vídeo com câmera viva. Uso em README.md; exemplos em demo.py e exemplo_ambiente.py.

Um vídeo é uma lista de planos. Um plano tem lugar, câmera, atores, falas e efeitos; quase todo valor pode mudar no tempo:
    3.0                               fixo
    [(0, a), ('pixel-f03', b), (-.5, c)]   quadros-chave: segundos do plano, início de uma fala, ou negativo = antes do fim
    lambda t: ...                     função dos segundos do plano
    Caminho(...), Tremor(...)         andar por uma linha; tremer com semente
A curva de um quadro-chave é um nome de SUAVE ou uma curva de movimento em texto, como 'bezier(0.16,1,0.3,1)' ou 'bounce(2,0.25)' (motor/curvas.py).
12 desenhos por segundo num arquivo de 30 quadros por segundo.
"""
import os
for _k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'): os.environ.setdefault(_k,'1')
import sys,re,json,math,time,hashlib,inspect,subprocess,tempfile,bisect      # os vídeos fazem `from estudio import *` e usam alguns destes
A=os.path.dirname(os.path.abspath(__file__))
def _abre():
    """Põe motor/, gente/ e comandos/ no caminho do Python, logo depois desta pasta: assim cada arquivo tem um nome só (fonte, rosto, voz...) e um só módulo.
    Quem importa já pôs esta pasta no sys.path; pô-la na frente esconderia um arquivo de mesmo nome do vídeo. Em motor/, gente/ e comandos/ não pode haver
    __init__.py: sem ele `import motor` acha motor/motor.py; com ele acharia a pasta."""
    P=[os.path.normcase(os.path.abspath(p or '.')) for p in sys.path]; k=P.index(os.path.normcase(A))+1 if os.path.normcase(A) in P else len(P)
    sys.path[k:k]=[d for d in (os.path.join(A,n) for n in ('motor','gente','comandos')) if os.path.normcase(d) not in P]
_abre()
import formato      # primeiro: decide a tela deste processo, e o resto copia W e H dela
import numpy as np, motor, fonte, logo, efeitos, caixas, curvas
from motor import Camera, W, H, acaso, hexs, reescala, Tela, desenho
from salas_ import sala, ambiente, AMBIENTES
from moveis import *
from io_ import write
QPS=12; FPS=30
def _cor(h): return hexs(h)[0]
MARCA={ # placa da legenda, letra, bloco da palavra atual, letra dela, cor da marca
 'lotus':dict(placa='#111219',letra='#EFE7CB',bloco='#EB7B88',sobre='#111219',cor='#C9303A'),'pixel':dict(placa='#111219',letra='#F3ECD6',bloco='#BE1622',sobre='#FFFFFF',cor='#BE1622'),
 'atomx':dict(placa='#111219',letra='#C6C6C0',bloco='#F3F0E4',sobre='#111219',cor='#494949'),'shiva':dict(placa='#111219',letra='#EFE7CB',bloco='#DDDDDD',sobre='#111219',cor='#DDDDDD'),
 'irisac':dict(placa='#111219',letra='#F3ECD6',bloco='#DA4A61',sobre='#FFFFFF',cor='#DA4A61'),'cygana':dict(placa='#111219',letra='#F3ECD6',bloco='#BE1622',sobre='#FFFFFF',cor='#BE1622')}
NEUTRO=dict(placa='#111219',letra='#F3ECD6',bloco='#E6A53A',sobre='#111219',cor='#E6A53A')      # canal que não está em MARCA e não disse o seu
def claro(cor): return float(_cor(cor)@np.array([.3,.59,.11]))>.5
def estilo_de(canal,estilo=None):
    """As cinco cores do canal. Quem dá só `cor` ganha o bloco da palavra nessa cor, com letra que contrasta."""
    e=dict(estilo or {}); r=dict(MARCA.get(canal,NEUTRO)); fora=set(e)-set(r)
    if fora: raise ValueError(f'estilo: não conheço {sorted(fora)}; use {list(r)}')
    if 'cor' in e: e.setdefault('bloco',e['cor'])
    if 'bloco' in e: e.setdefault('sobre','#111219' if claro(e['bloco']) else '#FFFFFF')
    return {**r,**e}

# tempo e valores ------------------------------------------------------------------------------------------------
SUAVE={'linear':lambda u:u,'suave':lambda u:u*u*(3-2*u),'entra':lambda u:u*u,'sai':lambda u:1-(1-u)**2,'forte':lambda u:(4*u**3 if u<.5 else 1-(2-2*u)**3/2),'corta':lambda u:0. if u<1 else 1.,
 'mola':lambda u:1-np.cos(u*np.pi*2.5)*(1-u)**2.2,'degrau':lambda u:0. if u<1 else 1.}
def _eh_chaves(x): return isinstance(x,list) and x and all(isinstance(k,tuple) and len(k) in (2,3) for k in x)
def _mistura(a,b,u,v=None):
    """u = quanto andou. v = fração do tempo, para a curva que passa do ponto ou quica: o que não é número (letra, liga e desliga) só troca no fim do trecho."""
    if isinstance(a,dict) and isinstance(b,dict): return {k:_mistura(a.get(k,b.get(k)),b.get(k,a.get(k)),u,v) for k in {**a,**b}}
    w=u if v is None else v
    if isinstance(a,(bool,str)) or a is None or isinstance(b,(bool,str)) or b is None: return a if w<1 else b
    if isinstance(a,(int,float)) and isinstance(b,(int,float)): return a+(b-a)*u
    if isinstance(a,(tuple,np.ndarray)) and isinstance(b,(tuple,np.ndarray)) and len(a)==len(b): return tuple(_mistura(p,q,u,v) for p,q in zip(a,b))
    return a if w<1 else b
def valor(x,t,p,modo='suave'):
    """Resolve um valor no instante t do plano p. Dicionários são resolvidos por dentro."""
    if isinstance(x,Movimento): return x.em(t,p)
    if callable(x): return x(t)
    if _eh_chaves(x):
        K=[(p.quando(k[0]),k[1],k[2] if len(k)>2 else modo) for k in x]
        if t<=K[0][0]: return valor(K[0][1],t,p)
        for (t0,a,_),(t1,b,m) in zip(K,K[1:]):
            if t<t1:
                a,b=valor(a,t,p),valor(b,t,p)
                if isinstance(a,(str,bool)) or a is None: return a
                return _mistura(a,b,SUAVE[m]((t-t0)/max(t1-t0,1e-6))) if m in SUAVE else _mistura(a,b,*_andado(m,t,t0,t1))
        return valor(K[-1][1],t,p)
    if isinstance(x,dict): return {k:valor(v,t,p,modo) for k,v in x.items()}
    return x
# movimento pedido: curva escrita em texto (motor/curvas.py), caminho e tremor. Nada aqui vale sem o vídeo pedir ----------------
def curva_de(nome):
    """A função de um nome de SUAVE ou de uma curva de movimento escrita em texto; curva errada levanta ValueError dizendo o que escrever."""
    return SUAVE[nome] if nome in SUAVE else curvas.ler(nome)
def _andado(nome,t,t0,t1):
    """(quanto andou, fração do tempo) no instante t do trecho t0..t1. Em `elastic` e `bounce` o trecho vai para a grade dos desenhos:
    sem isso a batida cai entre dois desenhos e o objeto nunca encosta."""
    u=(t-t0)/max(t1-t0,1e-6); c=curva_de(nome)
    if getattr(c,'encaixa',False):
        a,b=round(t0*QPS),round(t1*QPS)
        if b>a: u=(round(t*QPS,6)-a)/(b-a); c=c.num_trecho(b-a)
    return c(u),u
class Movimento:
    """Um valor que se calcula sozinho no instante t do plano (Caminho, Tremor): vale onde um valor fixo vale. eixo(0) e eixo(1) dão um número só
    de um par, para x= e y= separados. O mesmo t dá sempre o mesmo valor, em qualquer ordem."""
    def eixo(s,i): return _Eixo(s,i)
class _Eixo(Movimento):
    def __init__(s,de,i): s.de,s.i=de,i
    def em(s,t,p): return s.de.em(t,p)[s.i]
class Caminho(Movimento):
    """Anda por uma linha de pontos com a mesma velocidade em todo o comprimento, de `ini` a `fim` (tempos como nos quadros-chave).
    pontos = pixels da tela (Sobre, Close, Texto, câmera) e o valor sai inteiro; mundo=True = metros, (x, z) do Ator ou (x, y, z) do Solto.
    paradas = {índice do ponto: segundos parado nele}; o tempo parado sai do tempo de andar. curva = a de cada trecho entre paradas.
    Em linha inclinada o eixo mais longo manda e o outro o segue, para o desenho não ziguezaguear."""
    def __init__(s,pontos,ini=0.,fim='100%',paradas=None,curva='linear',mundo=False):
        P=[tuple(float(v) for v in q) for q in pontos]
        if len(P)<2 or len({len(q) for q in P})!=1 or len(P[0]) not in ((2,3) if mundo else (2,)): raise ValueError("Caminho: dois pontos ou mais, todos (coluna, linha); metros, (x, z) ou (x, y, z), pedem mundo=True")
        if not mundo: P=[tuple(curvas.para_pixel(v) for v in q) for q in P]
        if any(a==b for a,b in zip(P,P[1:])): raise ValueError(f'Caminho: há dois pontos seguidos no mesmo lugar em {P}')
        paradas=dict(paradas or {})
        if any(i not in range(len(P)) or v<0 for i,v in paradas.items()): raise ValueError(f'Caminho(paradas={paradas}): índice de 0 a {len(P)-1} e segundos a partir de 0')
        curva_de(curva)
        comp=[0.]
        for a,b in zip(P,P[1:]): comp.append(comp[-1]+math.sqrt(sum((v-u)*(v-u) for u,v in zip(a,b))))
        s.pontos,s.ini,s.fim,s.paradas,s.curva,s.mundo,s.comp=P,ini,fim,paradas,curva,mundo,comp
    def _distancia(s,t,p):
        """Quanto já andou pela linha no instante t. Cada trecho entre paradas ganha um número inteiro de desenhos, pelo comprimento dele."""
        a,b=round(p.quando(s.ini)*QPS),round(p.quando(s.fim)*QPS); para={i:round(v*QPS) for i,v in s.paradas.items()}; cortes=sorted({0,len(s.pontos)-1,*para})
        anda=b-a-sum(para.values()); marcas=[curvas.para_pixel(anda*s.comp[i]/s.comp[-1]) for i in cortes]
        if anda<=0 or any(y<=x for x,y in zip(marcas,marcas[1:])): raise ValueError(f'Caminho: de {s.ini!r} a {s.fim!r} há {max(b-a,0)} desenhos e {sum(para.values())} são de parada: não sobra para andar cada trecho')
        k=round(t*QPS,6)-a; passou=para.get(0,0)
        if k<passou: return 0.
        for i,j,m0,m1 in zip(cortes,cortes[1:],marcas,marcas[1:]):
            n=m1-m0
            if k<passou+n:
                c=curva_de(s.curva)
                if getattr(c,'encaixa',False): c=c.num_trecho(n)
                return s.comp[i]+c((k-passou)/n)*(s.comp[j]-s.comp[i])
            passou+=n
            if k<passou+para.get(j,0): return s.comp[j]
            passou+=para.get(j,0)
        return s.comp[-1]
    def em(s,t,p):
        d=s._distancia(t,p); i=min(max(bisect.bisect_right(s.comp,d)-1,0),len(s.pontos)-2); A,B=s.pontos[i],s.pontos[i+1]; f=(d-s.comp[i])/(s.comp[i+1]-s.comp[i])
        if s.mundo: return tuple(u+f*(v-u) for u,v in zip(A,B))
        D=(B[0]-A[0],B[1]-A[1]); m=0 if abs(D[0])>=abs(D[1]) else 1; q=[0,0]      # além das pontas (elastic) segue reto
        q[m]=curvas.para_pixel(round(A[m]+f*D[m],6)); q[1-m]=curvas.para_pixel(round(A[1-m]+(q[m]-A[m])*D[1-m]/D[m],6))
        return tuple(q)
class Tremor(Movimento):
    """Treme em volta de `base` (número, par ou trio, fixo ou no tempo), até `quanto` para cada lado. hz = vaivéns por segundo, até 1.5.
    semente = número inteiro: a mesma dá sempre o mesmo tremor, e dois desenhos com a mesma semente tremem juntos. segura = por quantos desenhos
    cada posição fica; maciez de 0 (seco) a 1. ini e fim em tempo do plano. Em pixels o resultado é inteiro; mundo=True = metros, sem arredondar.
    eixo = o sorteio usado quando a base é um número só."""
    def __init__(s,base,quanto,hz,semente,segura=2,maciez=1.,ini=0.,fim=None,mundo=False,eixo='x'):
        if not quanto>0: raise ValueError(f'Tremor(quanto={quanto}): o máximo que ele se afasta, maior que 0')
        if not .05<=hz<=1.5: raise ValueError(f'Tremor(hz={hz}): de 0.05 a 1.5; acima disso, {QPS} desenhos por segundo não mostram')
        if not isinstance(semente,int) or isinstance(semente,bool) or semente<0: raise ValueError(f'Tremor(semente={semente!r}): número inteiro a partir de 0')
        if not isinstance(segura,int) or segura<1 or not 0<=maciez<=1 or eixo not in ('x','y','z'): raise ValueError("Tremor: segura é um inteiro a partir de 1, maciez vai de 0 a 1 e eixo é 'x', 'y' ou 'z'")
        s.base,s.quanto,s.hz,s.semente,s.segura,s.maciez,s.ini,s.fim,s.mundo,s.letra=base,quanto,hz,semente,segura,maciez,ini,fim,mundo,eixo
    def em(s,t,p):
        b=valor(s.base,t,p); um=not isinstance(b,(tuple,list)); liga=p.quando(s.ini)-1e-6<=t<(p.dur if s.fim is None else p.quando(s.fim))-1e-6
        quadro=int(round(t*QPS,6))//s.segura*s.segura*FPS/QPS; r=[]
        for v,letra in zip((b,) if um else b,(s.letra,) if um else 'xyz'):
            d=s.quanto*curvas.Ruido(s.semente,letra,s.hz,s.maciez)(quadro) if liga else 0.
            r.append(v+d if s.mundo else curvas.para_pixel(v)+curvas.para_pixel(d))
        return r[0] if um else tuple(r)
def _na_grade(de,v):
    """Posição de tela vinda de um Movimento ou de chaves com curva em texto: pixel inteiro. O quarto de pixel que vai a mais faz o desenho de
    largura ímpar arredondar sempre para o mesmo lado (o round do Python manda o .5 para o par, e o movimento engasgaria). O resto passa como veio."""
    if not (isinstance(de,Movimento) and not getattr(de,'mundo',False) or _eh_chaves(de) and any(len(k)>2 and k[2] not in SUAVE for k in de)): return v
    return tuple(curvas.para_pixel(q)+.25 for q in v) if isinstance(v,(tuple,list)) else curvas.para_pixel(v)+.25
def silabas(t):
    """Vogais de cada sílaba, para a boca: aberta em a/e/o, estreita em i/u."""
    return re.findall(r'[aeiouáàâãéêíóôõúü]+',t.lower()) or ['a']
class Fala:
    """Uma fala com tempo. ini e fim são segundos do vídeo inteiro; palavras = [(ini, fim)] relativos ao começo da fala."""
    def __init__(s,d):
        s.id=d['id']; s.quem=d.get('quem') or d.get('personagem') or ''; s.texto=d['texto']; s.dur=float(d.get('dur_s') or d.get('dur_estimada_s') or d.get('dur') or d.get('duracao') or max(1.,len(silabas(d['texto']))*.19+.3)); P=s.texto.split()
        if d.get('palavras') and len(d['palavras'])==len(P): s.palavras=[tuple(map(float,q)) for q in d['palavras']]
        else:
            peso=[len(silabas(q))+.6+(1.1 if q[-1] in '.!?…' else .5 if q[-1] in ',;:' else 0) for q in P]; peso[-1]-=(1.1 if P[-1][-1] in '.!?…' else 0); tot=sum(peso); u=s.dur-.12; a=.04; s.palavras=[]
            for q,k in zip(P,peso): d_=u*k/tot; s.palavras.append((a,a+d_*(.78 if q[-1] in '.!?…,;:' else .97))); a+=d_
        s.ini=s.fim=0.
    def boca(s,t):
        """Abertura 0..4 no segundo t da fala (rosto_fala.py), no tempo das palavras: o mesmo da legenda."""
        import rosto_fala; return rosto_fala.boca_da_fala(s.texto,t,s.dur,[(w,a,b) for w,(a,b) in zip(s.texto.split(),s.palavras)])

def _padrao(vertical):
    """O valor de quem não disse nada: o da tela em pé, ou None na deitada, onde o lugar é calculado na hora."""
    return formato.escolhe(vertical,None)
def _lado(onde,x):
    if x not in (None,'dir','esq'): raise ValueError(f"{onde}{x!r}): use 'dir' ou 'esq', o lado da tela em que fica a cabeça")
def _tomba(i,m,pts,lado):
    """Um quarto de volta exato, sem refazer pixel: a cabeça vai para a direita ('dir') ou para a esquerda. pts = pontos (coluna, linha), que giram junto."""
    h=len(m); i,m=np.rot90(i,-1),np.rot90(m,-1); P=[q and (h-1-q[1],q[0]) for q in pts]
    if lado=='esq': i,m=i[:,::-1],m[:,::-1]; P=[q and (h-1-q[0],q[1]) for q in P]
    return i,m,P
def nome_acao(x): return x[0] if isinstance(x,tuple) else x
class Ator:
    """Personagem de corpo inteiro no chão da cena.
    pos=(x, z) ou quadros-chave: entre dois lugares diferentes ele anda (ou corre, acima de 1,9 m/s) com o passo no ritmo do chão.
    acao, vista, expressao, olhar, objeto, espelho, y (altura: sentado em algo, escada), visivel: fixos ou no tempo.
    vista None = escolhida pelo rumo ao andar e 'frente' parado. quem fala mexe a boca sozinho (fala=False desliga).
    acao também aceita (nome, segundos) para começar no meio, e (nome, 'emenda') para começar no ponto em que o braço continua de onde a ação anterior o deixou.
    luz=(r, g, b) multiplica as cores: a tinta da luz do lugar (`cor` é o nome antigo e vale igual). deita='dir' ou 'esq': o desenho de pé virado um quarto de volta,
    com a cabeça para esse lado; vista='cima': o corpo visto de cima, virado para onde anda (girar= manda).
    entra_em_cena=True: entra, sai ou aparece cortado de propósito; desliza_ok=True: muda de lugar sem dar passos (carrinho, plataforma). `confere` não acusa."""
    def __init__(s,quem,pos=(0,4),acao='parado',vista=None,expressao='neutro',olhar=(0,0),objeto=None,espelho=None,y=0.,visivel=True,sombra=True,fala=True,nome=None,escala=1.,dz=0.,cor=None,anda='andar',t0=None,modo='linear',entra_em_cena=False,desliza_ok=False,luz=None,deita=None,**extra):
        _lado('Ator(deita=',deita)
        if isinstance(pos,tuple) and len(pos)==3 and all(isinstance(q,(int,float)) for q in pos): raise ValueError(f'Ator({quem!r}, pos={pos}): pos é (x, z); a altura vai em y={pos[1]}')
        s.__dict__.update(luz=luz,deita=deita,entra_em_cena=entra_em_cena,desliza_ok=desliza_ok,quem=quem,pos=pos,acao=acao,vista=vista,expressao=expressao,olhar=olhar,objeto=objeto,espelho=espelho,y=y,visivel=visivel,sombra=sombra,fala=fala,nome=nome or quem,escala=escala,dz=dz,cor=cor,anda=anda,t0=t0,modo=modo,extra=extra)
    def onde(s,t,p): q=valor(s.pos,t,p,s.modo); return (float(q[0]),float(q[1]))
class Close:
    """Rosto grande (rosto.busto) sobre o fundo do plano. x, y = pixel onde fica a base do pescoço (180 deixa a legenda no peito; suba y para mostrar menos corpo e ponha a legenda em outro lugar).
    Na tela deitada, o que não for dito (x, y, escala) sai do arranjo dela: rosto maior, e mais de um close no plano divide a largura, na ordem da lista (_onde_close).
    fundo: 0 = como está, 1 = um nível mais escuro e sem miudeza (padrão), 2 = bem escuro.
    lustre: o que fazer com o que está pendurado no teto atrás do rosto, porque a perda da miudeza some com o fio: 'inteiro' guarda o fio, 'sem' tira a peça
    e deixa a luz dela; None = nada.
    mao='queixo' (ou dict(pose=, x=, y=, ang=, k=, objeto=, sobe=), ou uma lista): a mão na frente do rosto; poses em ROSTO.md, «Mãos». luz=(r, g, b): como no Ator.
    deitado='dir' ou 'esq': a cabeça para esse lado e o corpo saindo pelo outro; (x, y) continua sendo a base do pescoço."""
    def __init__(s,quem,vista='frente',x=_padrao(90),y=_padrao(180),expressao='neutro',olhar=(0,0),cabeca=(0,0),espelho=False,fundo=1,escala=_padrao(1.),fala=True,visivel=True,cor=None,lustre=None,luz=None,deitado=None,**extra):
        _lado('Close(deitado=',deitado)
        if lustre not in (None,'inteiro','sem'): raise ValueError(f"Close(lustre={lustre!r}): use 'inteiro', 'sem' ou None")
        s.__dict__.update(quem=quem,vista=vista,x=x,y=y,expressao=expressao,olhar=olhar,cabeca=cabeca,espelho=espelho,fundo=fundo,escala=escala,fala=fala,visivel=visivel,cor=cor,lustre=lustre,luz=luz,deitado=deitado,nome=quem,extra=extra)
class Solto:
    """Desenho em pixels solto no mundo (folha voando, bola, item): fazer = (img, m) ou f(t) -> (img, m), na escala 63 px por metro;
    pos=(x, y, z) no tempo. Faz sombra e passa atrás dos móveis. ancora = (coluna, linha) do desenho que fica em pos; sem ela, o meio da base.
    apoiado=True: fica em cima do que houver ali (mesa, bandeja, chão), mesmo que o y esteja baixo demais, e a superfície não corta a parte da frente
    dele com a câmera inclinada; um y mais alto continua valendo, para cair ou quicar."""
    def __init__(s,fazer,pos,escala=1.,sombra=True,visivel=True,ancora=None,espelho=False,nome='solto',apoiado=False): s.__dict__.update(fazer=fazer,pos=pos,escala=escala,sombra=sombra,visivel=visivel,ancora=ancora,espelho=espelho,nome=nome,apoiado=apoiado)
class Sobre:
    """Desenho por cima da cena, em pixels da tela: fazer = (img, m) ou f(t) -> (img, m); pos = (coluna, linha) do CENTRO, no tempo.
    Serve para celular em close, folha legível, balão com desenho (ver cartelas.py). Na tela deitada, sem pos fica no meio, ou acima da legenda se houver e couber."""
    def __init__(s,fazer,pos=_padrao((90,140)),visivel=True,frente=True): s.__dict__.update(fazer=fazer,pos=pos,visivel=visivel,frente=frente)
class Balao:
    """Balão de fala ou de pensamento que aponta para um ator (nome) ou para um ponto (x, y, z) do mundo, ou pixel (c, l).
    Na tela deitada, sem dx nem dy ele acha lugar ao lado de quem fala, sem cobrir rosto, mão, letra nem a área da legenda, e fica ali (_lugar_balao)."""
    def __init__(s,texto,alvo,ini=0.,fim=None,dy=_padrao(-8),dx=_padrao(0),tipo='fala',cor=None,larg=_padrao(92)): s.__dict__.update(texto=texto,alvo=alvo,ini=ini,fim=fim,dy=dy,dx=dx,tipo=tipo,cor=cor,larg=larg)
class Texto:
    """Título ou etiqueta em pixels: tam 'p' ou 'g'; (x, y) = centro em pixels; fundo = cor da placa ou None (só contorno escuro;
    contorno=False tira, para letra escura em fundo claro). entra: 'letras', 'corta', 'cai' (desce 40 px: atravessa o que estiver em cima) ou
    'cai_livre' (desce só o que cabe sem passar por um rosto; se não couber em cima, sobe; se não couber em baixo, aparece no lugar).
    Na tela deitada a letra é maior e, sem x, y ou larg, o texto fica no meio, no alto da área de texto, e quebra antes da margem (_onde_texto).
    Em 'cai' e 'cai_livre', curva= troca o jeito de chegar (nome de SUAVE ou curva em texto) e dura= os segundos da queda (0.2). 'cai_livre' recusa
    curva que passa do ponto, porque passaria por cima do rosto que ela desvia."""
    def __init__(s,texto,x=_padrao(90),y=_padrao(52),tam='g',cor='#F3ECD6',fundo=None,ini=0.,fim=None,entra='letras',negrito=False,larg=_padrao(150),contorno=True,curva=None,dura=None):
        s.__dict__.update(contorno=contorno,texto=texto,x=x,y=y,tam=tam,cor=cor,fundo=fundo,ini=ini,fim=fim,entra=entra,negrito=negrito,larg=larg)
        if curva is None and dura is None: return      # sem pedir, o objeto é o de sempre, e a chave do cache também
        if entra not in ('cai','cai_livre'): raise ValueError(f"Texto(entra={entra!r}): curva= e dura= valem em 'cai' e 'cai_livre'")
        if dura is not None and not dura>0: raise ValueError(f'Texto(dura={dura}): segundos da queda, maior que 0')
        if curva is not None:
            c=curva_de(curva)
            if entra=='cai_livre' and (curva=='mola' or getattr(c,'min',0)<0 or getattr(c,'max',1)>1): raise ValueError(f"Texto(entra='cai_livre', curva={curva!r}): esta curva passa do ponto; use 'cai'")
        s.curva,s.dura=curva,dura
class Efeito:
    """Efeito de efeitos.py: chuva, fumaca, faisca, poeira, linhas, exclama, brilho, coracao, confete, feixe, tremor, clarao...
    em = ponto (x, y, z) do mundo, nome de ator (cabeça dele) ou None (tela toda). ini e fim em tempo do plano.
    rosto_ok=True: cobre um rosto de propósito; `confere` não acusa."""
    def __init__(s,tipo,em=None,ini=0.,fim=None,rosto_ok=False,**k): s.__dict__.update(tipo=tipo,em=em,ini=ini,fim=fim,rosto_ok=rosto_ok,k=k)

class Plano:
    """dur=segundos, ou falas=['id', ...] com `antes` e `folga` em volta (e `pausa` entre elas). Os dois juntos: dur é o mínimo.
    Uma fala pode passar por cima do corte: falas=['x-f08#1/2'] num plano e ['x-f08#2/2'] no outro (ou '#0-.4' e '#.4-1').
    camera = dict com x, y, z, giro, incl, f, cx, hz (o que faltar vem da câmera aprovada da sala), mais mira=(x, y, z) ou nome de ator
    com na_tela=(col, lin) (sem ela, perto do meio da tela), e treme=pixels. entra=('iris', .5) ou 'iris': a transição do corte de ANTES deste plano.
    quadros=[Plano, ...] divide a tela (divisao='v', 'h' ou 'diag'); moldura='lembranca'. centro= de cada um é a coluna (a linha, em 'h') que aparece no meio do pedaço dele.
    legenda='auto' (ou dict(y='auto', ...)) põe a legenda onde não cobre rosto, mão nem letra, numa linha só para o plano inteiro; em empate, fica a do plano anterior.
    chave = o instante que o representa na folha de `quadros` (segundos, '50%', 'x-f03+.4'; sem ela o estúdio escolhe).
    corte_ok=True: gente cortada ou coberta neste plano é de propósito; parado_ok=True: nada mexer também. `confere` se cala."""
    def __init__(s,sala=None,dur=None,falas=(),antes=.12,folga=.3,pausa=.15,camera=None,atores=(),close=None,estado=None,soltos=(),sobre=(),baloes=(),textos=(),efeitos=(),focos=(),entra=None,legenda=True,quadros=None,divisao='v',moldura=None,cor_fundo='#111219',nome=None,parado_ok=False,letra_ok=False,luz_ator=None,centro=_padrao(90),chave=None,corte_ok=False):
        L=lambda x:list(x) if isinstance(x,(list,tuple)) else [x]
        s.__dict__.update(sala=sala,dur_pedida=dur,falas=L(falas),antes=antes,folga=folga,pausa=pausa,camera=camera or {},atores=L(atores),close=close if isinstance(close,(list,tuple)) else ([close] if close else []),estado=estado or {},soltos=L(soltos),sobre=L(sobre),baloes=L(baloes),textos=L(textos),efeitos=L(efeitos),focos=L(focos),entra=(entra,.45) if isinstance(entra,str) else entra,legenda=legenda,quadros=quadros,divisao=divisao,moldura=moldura,cor_fundo=cor_fundo,nome=nome,parado_ok=parado_ok,letra_ok=letra_ok,luz_ator=luz_ator,centro=centro,chave=chave,corte_ok=corte_ok)
        if isinstance(legenda,str): s.legenda=dict(y=legenda)      # 'auto'
        s.dur=dur or 1.; s.ini=0.; s.marcas={}
    def monta(s,tab):
        """Calcula duração e o tempo de cada fala dentro do plano. tab = {id: Fala}. Recusa o que ainda não tem arranjo na tela horizontal."""
        formato.confere_plano(s)
        t=s.antes; s.trechos=[]
        for i,f in enumerate(s.falas):
            q=f.split('#'); F=tab.get(q[0])
            if F is None: raise KeyError(f'fala {q[0]!r} não está no arquivo de falas; há {sorted(tab)}')
            a,b=0.,1.
            if len(q)>1:
                if '/' in q[1]: n,d=map(int,q[1].split('/')); a,b=(n-1)/d,n/d
                else: a,b=map(float,q[1].split('-'))
            if i==0 and a>0: t=0.
            # corta numa fronteira de palavra, para a boca e a legenda não partirem no meio
            c=[0.]+[(x[1]+y[0])/2 for x,y in zip(F.palavras,F.palavras[1:])]+[F.dur]; ta=min(c,key=lambda v:abs(v-a*F.dur)) if a>0 else 0.; tb=min(c,key=lambda v:abs(v-b*F.dur)) if b<1 else F.dur
            s.trechos.append((F,ta,tb,t)); s.marcas.setdefault(F.id,t-ta); s.marcas[F.id+'.fim']=t+tb-ta; t+=tb-ta+(s.pausa if b>=1 else 0); s._corta=b<1
        if s.falas: t=t-(0 if s._corta else s.pausa)+(0 if s._corta else s.folga); s.dur=max(t,s.dur_pedida or 0)
        elif s.dur_pedida is None: raise ValueError(f'plano {s.nome or s.sala}: diga dur= ou falas=')
        else: s.dur=float(s.dur_pedida)
        s.dur=max(1,round(s.dur*QPS))/QPS
        for i,q in enumerate(s.quadros or []):
            q.dur=s.dur; q.marcas=s.marcas; q.trechos=s.trechos; q.ini=s.ini
            if formato.HORIZONTAL: q.janela=(len(s.quadros),i,s.divisao)      # o pedaço da tela que é dele: letra e rosto se arrumam ali dentro
        if formato.HORIZONTAL: _cabe(s)
        return s
    def quando(s,x):
        """'id', 'id.fim', 'id+.3', 'id.fim-.2', '50%', segundos, ou negativo a partir do fim."""
        if isinstance(x,(int,float)): return float(x) if x>=0 else s.dur+x
        if x.endswith('%'): return s.dur*float(x[:-1])/100
        m=re.match(r'^(.*?)([+-][\d.]+)?$',x); k=m[1]
        if k not in s.marcas and re.search(r'[+-][\d.]+$',x) is None: raise KeyError(f'tempo {x!r}: a fala não está neste plano ({sorted(s.marcas)})')
        return s.marcas[k]+float(m[2] or 0)
    def falando(s,t):
        """[(Fala, segundo dentro da fala)] ativas no instante t do plano."""
        return [(F,t-ini+ta) for F,ta,tb,ini in s.trechos if ini<=t<ini+tb-ta]

# o arranjo da tela deitada: onde fica o que o vídeo não disse. Na tela em pé estes valores nunca são None ---------------------------
def _centro(p,t):
    """A coluna (ou a linha, em 'h') que aparece no meio do pedaço do plano na tela dividida."""
    c=valor(p.centro,t,p); return c if c is not None else 110 if getattr(p,'janela',(0,0,'v'))[2]=='h' else W/2
def _pedaco(p,t,folga=0):
    """O que se vê do plano, em pixels da tela dele: ela toda ou, na tela dividida, só a janela. Com folga, sem as margens do formato nem o que fica rente à divisória."""
    T=formato.TEXTO if folga else formato.Area(0,0,W,H)
    if not getattr(p,'janela',None): return T
    n,i,div=p.janela; dx,dy,a,b=efeitos.janelas(n,div,[_centro(p,t)]*n)[i]; a,b=int(a),int(b); f=folga+(efeitos.FOLGA_DIAG if folga and div=='diag' else 0); a+=f*(i>0); b-=f*(i<n-1)
    return formato.Area(T.x0,max(a,T.y0)+dy,T.x1,min(b,T.y1)+dy) if div=='h' else formato.Area(max(a,T.x0)+dx,T.y0,min(b,T.x1)+dx,T.y1)
def _onde_texto(p,x,t):
    """(x, y, larg) do Texto no instante t. A largura sai de onde ele fica no meio do tempo dele: texto que atravessa a tela não muda de linha no caminho."""
    X,Y,larg=_na_grade(x.x,valor(x.x,t,p)),_na_grade(x.y,valor(x.y,t,p)),x.larg
    if None not in (X,Y,larg): return X,Y,larg
    a,z=p.quando(x.ini),p.dur if x.fim is None else p.quando(x.fim); A=_pedaco(p,t,10); m=valor(x.x,(a+z)/2,p); m=A.cx if m is None else m; f=2*efeitos.MEDIDA[x.tam].lado if x.fundo is not None else 0
    if larg is None: larg=int(max(min(400,A.larg-f,2*min(m-A.x0,A.x1-m)-f),100))
    if Y is None: Y=A.y0+6+efeitos.tamanho_texto(x.texto,x.tam,x.negrito,larg)[1]/2
    return A.cx if X is None else X,Y,larg
def _onde_close(p,c,t):
    """(x, y, escala) do Close no instante t. Deitada: um rosto ocupa meia largura; dois dividem a tela; de três em diante, e na faixa baixa da divisão 'h', o rosto é menor."""
    X,Y,e=_na_grade(c.x,valor(c.x,t,p)),_na_grade(c.y,valor(c.y,t,p)),valor(c.escala,t,p)
    if None not in (X,Y,e): return X,Y,e
    A=_pedaco(p,t); L=[q for q in p.close if q.x is None]; n=max(len(L),1); baixa=A.alt<H
    if e is None: e=1.5 if A.larg/n>=150 and not baixa else 1. if A.alt>=120 else .75
    if X is None: X=A.x0+A.larg*(2*(L.index(c) if c in L else 0)+1)/(2*n)-(48*e if c.deitado=='dir' else -48*e if c.deitado=='esq' else 0)      # deitado, quem fica no meio é o rosto, e não o pescoço
    if Y is None: Y=A.y0+(A.alt*.45 if c.deitado else min(A.alt*.88,110*e) if baixa else 184+(e-1.5)*97)      # o alto da cabeça sempre na mesma linha e o queixo acima da área da legenda
    return X,Y,e
def _curto(s): return repr(s if len(s)<=40 else s[:37]+'...')
def _cabe(p):
    """Recusa, antes de desenhar, a letra que não cabe na tela deitada: encolher para caber daria uma letra que ninguém lê no celular."""
    n=f'plano {p.i+1}' if getattr(p,'i',None) is not None else 'este plano'; R=[]
    if p.legenda is not False: R+=[f'a palavra {w!r} é mais larga que a legenda ({efeitos.LEG.cabe} pixels): divida' for F,*_ in p.trechos for w in F.texto.split() if fonte.largura(w,efeitos.LETRA['p'])>efeitos.LEG.cabe]
    for q in [p]+list(p.quadros or []):
        for x in q.textos:
            u=p.quando(x.ini); A=_pedaco(q,u,10); w,h=efeitos.tamanho_texto(x.texto,x.tam,x.negrito,_onde_texto(q,x,u)[2])
            if w>A.larg or h>A.alt: R.append(f'o texto {_curto(x.texto)} ocupa {w}x{h} pixels e só há {A.larg}x{A.alt}: encurte, quebre em mais linhas com | ou use '+("tam='p'" if x.tam=='g' else 'mais de um Texto'))
        for b in q.baloes:
            A=_pedaco(q,p.quando(b.ini),10); L,w,h=efeitos.medida_balao(b.texto,b.larg or min(efeitos.BALAO[-1],A.larg-20))
            if len(L)>5 or w>A.larg: R.append(f'o balão {_curto(b.texto)} dá {len(L)} linhas de {w} pixels e o limite são 5 de {A.larg}: encurte ou divida em dois balões, um depois do outro (ini=, fim=)')
    if R: raise ValueError(f'{n}, na tela horizontal: '+'; '.join(R))

# corpo e rosto: gente.py e rosto.py -----------------------------------------------------------------------------------
def _gente():
    import gente; return gente
_CACHE={}
def _guarda(k,f,maxi=600):
    if k not in _CACHE:
        if len(_CACHE)>maxi: _CACHE.clear()
        _CACHE[k]=f()
    return _CACHE[k]
ANDAM=('parado','em_pe','falar','andar','andar_devagar','correr','engatinhar')
def _alto(g,quem):
    try: return g.PASSO[quem]['andar']/1.02
    except Exception: return 1.
def corpo(quem,e,**k):
    """Personagem na escala e, pela gente.py (0.6 a 2.0, ou o que ele registrou) e reescalado fora disso."""
    g=_gente(); lo,hi=g.PROPRIOS.get(quem,{}).get('escalas',(.6,2.)); q=min(max(e,lo),hi); q=round(q*40)/40; chave=('corpo',quem,q,repr(sorted(k.items())))
    d=_guarda(chave,lambda:g.desenha(quem,escala=q,**k))
    if abs(e/q-1)>.02:
        r=round(e/q*50)/50
        def f(): i,m=reescala(d['img'],d['m'],r); return dict(img=i,m=m,ancora=(d['ancora'][0]*r,d['ancora'][1]*r),cabeca=d.get('cabeca') and tuple(c*r for c in d['cabeca']),maos={a:p and (p[0]*r,p[1]*r) for a,p in (d.get('maos') or {}).items()},caixa=d.get('caixa') and tuple(c*r for c in d['caixa']))
        return _guarda((*chave,r),f)
    return d
_PISCA={}      # {(quem, semente): os segundos do vídeo em que ele pisca}: contar do começo a cada desenho custaria mais quanto mais longe no vídeo
def _piscada(quem,t,semente=0):
    """0 aberto, 1 meio, 2 fechado; a cada 2 a 4,5 s, em hora própria de cada um."""
    L=_PISCA.setdefault((quem,semente),[])
    while not L or L[-1]<=t: L.append((L[-1] if L else 0.)+2.+2.5*acaso(quem,semente,len(L)))
    j=bisect.bisect_right(L,t)-1; d=(t-L[j])*QPS if j>=0 else 3
    return (1,2,1)[int(d)] if d<3 else 0

def _extra(a,t,p):
    """Os argumentos a mais do Ator ou do Close no instante t; mandam nos que o estúdio calcula (piscar=True, por exemplo). Cada mão, pé e acessório de uma lista também anda no tempo."""
    k=valor(a.extra,t,p)
    for n in ('mao','maos','pes','acessorio'):
        if isinstance(k.get(n),list): k[n]=[valor(q,t,p) for q in k[n]]
    return k
# resolução de um desenho: vira dados puros (é a chave do cache) ---------------------------------------------------------
class Video:
    """marca = uma das de MARCA ou o nome de qualquer canal, com estilo=dict(cor=, bloco=, sobre=, placa=, letra=) (o que faltar é neutro).
    falas = arquivo .json da pasta do vídeo ou lista; sem ele, procura <nome>.falas.json e <marca>.falas.json na pasta e em ../roteiros.
    alvo = (mínimo, máximo) em segundos: `planos` e `confere` avisam fora dele. legenda='auto' vale para todo plano que não disser a sua."""
    def __init__(s,marca,falas=None,nome=None,pasta=None,titulo=None,estilo=None,alvo=None,legenda=True):
        s.marca=marca; s.nome=nome or marca; q=inspect.stack()[1].filename; s.arquivo=os.path.abspath(q); s.pasta=pasta or os.path.dirname(s.arquivo); s.planos=[]; s.pronto=False; s.estilo=estilo_de(marca,estilo); s.alvo=alvo; s.anota=False; s.tab={}; s.legenda_padrao=legenda; s._linhas={}
        if not pasta and os.path.dirname(s.arquivo)==A: s.pasta=os.path.join(tempfile.gettempdir(),'pixelstudio',s.nome); os.makedirs(s.pasta,exist_ok=True)      # demo.py: nada do que é produzido fica no repositório
        formato.confere(s.pasta,os.path.dirname(s.arquivo))
        if falas is None: falas=next((c for d in (s.pasta,os.path.join(s.pasta,'..','roteiros')) for n in (s.nome,marca) for c in [os.path.join(d,n+'.falas.json')] if os.path.exists(c)),None)
        if isinstance(falas,str): falas=json.load(open(falas if os.path.isabs(falas) else os.path.join(s.pasta,falas),encoding='utf8'))
        if isinstance(falas,dict): falas=falas.get('falas') or [dict(v,id=k) for k,v in falas.items()]
        for d in falas or []: s.tab[d['id']]=Fala(d)
    def plano(s,*a,**k):
        p=a[0] if a and isinstance(a[0],Plano) else Plano(*a,**k)
        if p.legenda is True and isinstance(s.legenda_padrao,str): p.legenda=dict(y=s.legenda_padrao)      # fica no plano: assim entra na chave do cache dele
        s.planos.append(p); s.pronto=False; return p
    def monta(s):
        if s.pronto: return s
        t=0.
        for i,p in enumerate(s.planos): p.ini=t; p.i=i; p.monta(s.tab); t+=p.dur
        s.dur=t; s.n=int(round(t*QPS)); s._K=None; s._linhas={}; s._cabe_no_formato(); T=[q for q in s.planos if q.entra and q.i>0]
        s._indice=dict(fins=[p.ini+p.dur-1e-9 for p in s.planos],trocas=T,inis=[q.ini for q in T],meia=max((q.entra[1]/2 for q in T),default=0.)); s.pronto=True; return s
    def _cabe_no_formato(s):
        """A tela horizontal tem duração máxima (formats/formats.json). A vertical do pixel art nunca teve: não ganha uma aqui."""
        n,maxi=int(round(s.dur*FPS)),formato.FORMATO.max_frames; minutos=lambda q:f'{q//(60*FPS)} min'+(f' {q//FPS%60} s' if q//FPS%60 else '')
        if formato.HORIZONTAL and n>maxi: raise ValueError(f'o vídeo tem {minutos(n)} ({n} quadros) e a tela horizontal aceita até {minutos(maxi)} ({maxi} quadros): encurte ou divida em dois vídeos')
    def em(s,t):
        """O plano do segundo t do vídeo; depois do fim, o último."""
        s.monta(); return s.planos[min(bisect.bisect_right(s._indice['fins'],t),len(s.planos)-1)]
    def trocas_perto(s,t):
        """Os planos que entram com transição e podem estar trocando no segundo t do vídeo, em ordem; quem chama confere a duração de cada um."""
        s.monta(); I=s._indice; m=I['meia']+1e-3; return I['trocas'][bisect.bisect_left(I['inis'],t-m):bisect.bisect_right(I['inis'],t+m)]
    # --- um desenho
    def quadro(s,n):
        """O desenho n (12 por segundo) pronto, H x W, com transição e legenda."""
        s.monta(); t=n/QPS; p=s.em(t+1e-6); img=None
        for q in s.trocas_perto(t):      # perto de um corte com transição, precisa dos dois lados
            nome,d=q.entra[0],q.entra[1]; k=q.entra[2] if len(q.entra)>2 else {}
            if abs(t-q.ini)<d/2-1e-6 or abs(t-q.ini)<1e-6:
                a=s.planos[q.i-1]; X=s.cena(a,min(t-a.ini,a.dur-1/QPS)); Y=s.cena(q,max(t-q.ini,0.)); u=(t-q.ini+d/2)/d; img=efeitos.TRANSICOES[nome](X,Y,min(max(u,0),1),_cor(s.estilo['cor']),n,**k)
        if img is None: img=s.cena(p,t-p.ini)
        return s.legenda(img,p,t-p.ini)
    def camera(s,p,t,S=None):
        S=S or sala(p.sala); c0=S.abertura; c=valor(p.camera,t,p); c={**c}; mira=c.pop('mira',None); na=c.pop('na_tela',formato.escolhe((90,150),(W//2,120))); tr=c.pop('treme',0.); solta=c.pop('encaixa',True); cam=c0.com(**c); zref=4.
        if mira is not None:
            if isinstance(mira,str): a=s._ator(p,mira); x,z=a.onde(t,p); mira=(x,valor(a.y,t,p)+1.1,z)
            X,Y,z=cam.ve(mira); cam=cam.mais(cx=na[0]-X if 'cx' not in c else 0,hz=na[1]-Y if 'hz' not in c else 0); zref=max(z,.6)
        if solta: cam=cam.encaixa(zref)
        if tr: k=int(t*QPS); cam=cam.mais(cx=round((acaso('tx',k)*2-1)*tr),hz=round((acaso('ty',k)*2-1)*tr))
        return cam
    def _ator(s,p,n):
        for a in list(p.atores)+list(p.close):
            if a.nome==n or a.quem==n: return a
        raise KeyError(f'ator {n!r} não está no plano; há {[a.nome for a in p.atores]}')
    def _boca(s,p,t,a):
        for F,u in p.falando(t):
            if F.quem in (a.quem,a.nome): return F.boca(u),True
        return 0,False
    def _acao(s,p,a,t):
        """(nome da ação no instante t, segundos em que ela começou adiantada)."""
        x=a.acao; ch=x if _eh_chaves(x) else None
        if ch is None or not any(isinstance(k[1],tuple) for k in ch): x=valor(x,t,p); return (x or 'parado',0.) if not isinstance(x,tuple) else (x[0],s._adianta(p,a,x,None,0.))
        i=max([j for j,k in enumerate(ch) if p.quando(k[0])<=t+1e-6] or [0]); x=ch[i][1]; return (nome_acao(x) or 'parado',s._adianta(p,a,x,ch[:i],p.quando(ch[i][0])))
    def _adianta(s,p,a,x,antes,ini):
        if not isinstance(x,tuple): return 0.
        if len(x)!=2 or not (x[1]=='emenda' or isinstance(x[1],(int,float)) and x[1]>=0): raise ValueError(f"acao={x!r}: use (nome, segundos) ou (nome, 'emenda')")
        if x[1]!='emenda': return float(x[1])
        if not antes: return 0.
        de,u=s._parou(p,a,antes,ini); k={q:v for q,v in _extra(a,ini,p).items() if q not in ('de','mix','segue')}
        return _guarda(('emenda',a.quem,de,round(u,3),x[0],repr(sorted(k.items())),valor(a.objeto,ini,p)),lambda:_gente().emenda(a.quem,de,u,x[0],objeto=valor(a.objeto,ini,p),**k))
    def _parou(s,p,a,antes,ini):
        """(ação, segundo dela) em que o ator estava quando a de agora entrou, em `ini`."""
        return nome_acao(antes[-1][1]) or 'parado',max(ini-p.quando(antes[-1][0]),0.)+s._adianta(p,a,antes[-1][1],antes[:-1],p.quando(antes[-1][0]))
    def _segue(s,p,a,t):
        """(ação de antes, segundo em que ela parou, segundos desde a troca) enquanto o braço passa de uma ação para a outra com 'emenda'; None fora disso."""
        ch=a.acao
        if not _eh_chaves(ch): return None
        i=max([j for j,k in enumerate(ch) if p.quando(k[0])<=t+1e-6] or [0]); x=ch[i][1]; ini=p.quando(ch[i][0])
        if not i or not isinstance(x,tuple) or x[1]!='emenda' or t-ini>=_gente().PASSA: return None
        return (*s._parou(p,a,ch[:i],ini),round(t-ini,3))
    def atua(s,p,a,t,giro):
        """(acao, segundos dentro dela, vista, espelho) do ator no instante t. Ao andar, a fase vem da distância: o pé não patina."""
        g=_gente(); dt=1/QPS; x1,z1=a.onde(min(t+dt,p.dur),p); x0,z0=a.onde(max(t-dt,0),p); h=min(t+dt,p.dur)-max(t-dt,0); vx,vz=(x1-x0)/h,(z1-z0)/h; v=np.hypot(vx,vz); acao,adianta=s._acao(p,a,t); vista=valor(a.vista,t,p); esp=valor(a.espelho,t,p); pr=g.PROPRIOS.get(a.quem); vy=0.
        if acao=='subir_escada': vy=abs(valor(a.y,min(t+dt,p.dur),p)-valor(a.y,max(t-dt,0),p))/h
        if (v>.12 and acao in ANDAM) or vy>.05:
            d=0.; N=max(1,int(t*QPS*2)); f=(lambda u:(valor(a.y,u,p),0.)) if vy>.05 else (lambda u:a.onde(u,p)); q=f(0)
            for i in range(1,N+1): r=f(t*i/N); d+=np.hypot(r[0]-q[0],r[1]-q[1]); q=r
            if acao in ('parado','em_pe','falar'): acao=a.anda if v<(pr['corre'] if pr else 1.9*min(1.,_alto(g,a.quem))) else 'correr'
            P=g.PASSO.get(a.quem,{}) if isinstance(g.PASSO,dict) else {}; passo=P.get(acao,P.get('andar',.9))*a.escala; ta=d/passo*g.acoes_de(a.quem).get(acao,{}).get('dur',.8)
            r=np.radians(giro); lado=vx*np.cos(r)-vz*np.sin(r); fund=vx*np.sin(r)+vz*np.cos(r)
            if vista is None and vy<=.05: vista='lado' if abs(lado)>abs(fund)*(.75 if fund<0 else 1.4) else 'frente' if fund<0 else '3q_costas' if abs(lado)>fund*.3 else 'costas'
            if esp is None and vista in ('lado','3q_costas'): esp=lado>0      # os desenhos de gente.py olham para a esquerda
        else:
            ta=t-(p.quando(a.t0) if a.t0 is not None else s._desde(p,a.acao,t))+adianta
            if s._boca(p,t,a)[1] and a.fala and not valor(a.objeto,t,p) and vista!='costas': f={'parado':'falar','em_pe':'falar','sentado':'sentado_falar'}.get(acao,acao); acao=f if not pr or f in pr['acoes'] else acao
        return acao,round(ta*48)/48,vista or 'frente',bool(esp)
    def resolve_ator(s,p,a,t,cam):
        """Escolhe vista, ação e desenho; devolve o dict que o motor compõe."""
        if not valor(a.visivel,t,p): return None
        x,z=a.onde(t,p); y=float(valor(a.y,t,p)); X,Y,prof=cam.ve((x,y,z))
        if prof<.35: return None
        boca,falando=s._boca(p,t,a) if a.fala else (0,False); acao,ta,vista,esp=s.atua(p,a,t,cam.giro); e=cam.f/prof/63.*a.escala; k=dict(vista=vista,acao=acao,t=ta,boca=boca,olhar=tuple(round(q,1) for q in valor(a.olhar,t,p)),piscar=_piscada(a.nome,p.ini+t)==2,expressao=valor(a.expressao,t,p),objeto=valor(a.objeto,t,p),espelho=esp); k.update(_extra(a,t,p))
        if vista=='cima' and 'girar' not in k: k['girar']=s._rumo(p,a,t,cam.giro)
        pr=_gente().PROPRIOS.get(a.quem)
        if (not pr or pr['passagem']) and 'de' not in k:      # ação nova na mesma vista: três desenhos de passagem, sem salto
            for i in (1,2,3):
                if t-i/QPS<-1e-6: break
                q=s.atua(p,a,t-i/QPS,cam.giro)
                if q[2:]!=(vista,esp): break
                if q[0]!=acao: k.update(de=(q[0],q[1]),mix=round((i-.35)/3,2)); break
        q=s._segue(p,a,t) if not pr and 'segue' not in k else None
        if q and acao==s._acao(p,a,t)[0]: k['segue']=q
        d=corpo(a.quem,e,**k); r=dict(img=d['img'],m=d['m'],ancora=d['ancora'],p=(x,y,z),ppm=cam.f/prof,sombra=valor(a.sombra,t,p),elipse=True,cabeca=d.get('cabeca'),caixa=d.get('caixa'),vista=vista,entra_em_cena=a.entra_em_cena,quem=a.quem,nome=a.nome,dz=a.dz,cor=a.cor if a.luz is None else a.luz,maos=d.get('maos'),fala=falando)
        if a.deita: M=r['maos'] or {}; r['img'],r['m'],(c_,*q)=_tomba(r['img'],r['m'],[r['cabeca'],*M.values()],a.deita); r.update(cabeca=c_,caixa=None,maos=dict(zip(M,q)),ancora=(r['m'].shape[1]/2,r['m'].shape[0]))      # a âncora vira o meio de baixo do corpo deitado
        if a.deita or vista=='cima': r['apoio']=y      # visto de cima, o chão em que ele está não corta o desenho
        return r
    def _rumo(s,p,a,t,giro):
        """Para onde a pessoa vista de cima olha: o rumo em que anda ou, parada, o último em que andou."""
        for i in range(int(t*QPS)+2):
            u=max(t-i/QPS,0.); (x0,z0),(x1,z1)=a.onde(max(u-1/QPS,0),p),a.onde(min(u+1/QPS,p.dur),p); vx,vz=x1-x0,z1-z0
            if np.hypot(vx,vz)>.02: r=np.radians(giro); return float(round(np.degrees(np.arctan2(-(vx*np.cos(r)-vz*np.sin(r)),-(vx*np.sin(r)+vz*np.cos(r))))/5)*5)
        return 0.
    def _desde(s,p,x,t):
        """Começo da ação atual: ações de uma vez contam do quadro-chave."""
        if not _eh_chaves(x): return 0.
        r=0.
        for k in x:
            q=p.quando(k[0])
            if q<=t+1e-6: r=q
        return max(r,0.)
    def _apoio(s,S,est,x,z,de):
        """A superfície embaixo de um ponto, com os móveis onde o estado do plano os pôs."""
        k=('apoio',S.nome_lugar,repr(est),round(x,3),round(z,3),round(de,3))
        def f():
            des=S._aplica(est)
            try: return S.apoio(x,z,de)
            finally: des()
        return _guarda(k,f)
    def fundo(s,S,cam,est,sem=False):
        """A geometria de um ponto de vista, guardada enquanto a câmera e o estado não mudam. sem=True tira o que está pendurado no teto e deixa a luz."""
        k=('g',S.nome_lugar,cam.tupla(),repr(est))+(('sem',) if sem else ())
        F=s.__dict__.setdefault('_fundos',{})
        if k not in F:
            while len(F)>=3: F.pop(next(iter(F)))
            S.ativa(); des=S._aplica(est); L=S.pendentes() if sem else ((),(),()); some=[p for p in (S.pecas[i] for i in L[1]) if not p.some]; recs=[r for r in L[2] if not r.get('some')]
            for p in some: p.some=True
            for r in recs: r['some']=True
            try: F[k]=S.geometria(cam,True)
            finally:
                for p in some: p.some=False
                for r in recs: r['some']=False
                des()
        return F[k]
    def _busto(s,p,c,t):
        """(img, m, coluna, linha, {'maos', 'rosto'} em pixels da tela) do Close no instante t. O dict vem vazio quando não há mão nem corpo deitado."""
        import rosto
        boca,fal=s._boca(p,t,c) if c.fala else (0,False); k=dict(vista=valor(c.vista,t,p),boca=boca,olhar=tuple(round(q,1) for q in valor(c.olhar,t,p)),piscar=_piscada(c.nome,p.ini+t),expressao=valor(c.expressao,t,p),cabeca=tuple(int(round(q)) for q in valor(c.cabeca,t,p)),t=round(t*QPS)/QPS,espelho=c.espelho,falando=fal); k.update(_extra(c,t,p))
        if c.deitado and k.get('mao'): k['mao']=[{'lado':'esq' if c.vista=='frente' and not c.espelho else 'dir',**(dict(pose=q) if isinstance(q,str) else q)} for q in (k['mao'] if isinstance(k['mao'],(list,tuple)) else [k['mao']]) if q]      # deitado, gesticula o braço que está por cima
        X,Y,e=_onde_close(p,c,t); e=round(e*50)/50
        if _gente().PROPRIOS.get(c.quem,{}).get('close'): k['perto']=k.get('perto',1.)*e; e=1.      # quem se desenha em qualquer escala não tem o pixel ampliado
        chave=('rosto',c.quem,repr(sorted(k.items()))); d=_guarda(chave,lambda:rosto.busto(c.quem,**k),120); i,m,(ax,ay)=d['img'],d['m'],d['ancora']
        if abs(e-1)>.01: i,m=_guarda((*chave,e),lambda:reescala(i,m,e),120); ax,ay=ax*e,ay*e
        luz=c.cor if c.luz is None else valor(c.luz,t,p); mede={}
        if luz is not None and len(luz): i=np.clip(i*np.array(luz,float),0,1)
        cx=[tuple(q*e for q in b) for b in ((d['rosto'],*d['maos']) if d.get('rosto') else ())]
        if formato.HORIZONTAL and not cx and not c.deitado: b=max(int(ay-8*e),1); o=np.where(m[:b].any(0))[0]; cx=[(o.min(),np.where(m.any(1))[0][0],o.max(),b)] if len(o) else []      # do cabelo ao queixo, na escala em que saiu
        if c.deitado:
            if not cx: l,o=np.where(m); n=l.min()+int(70*e); o=o[l<n]; cx=[(o.min(),l.min(),o.max(),n)]
            falta=int(np.ceil((X if c.deitado=='dir' else W-X)+ay-len(m)))+2      # o corpo sai pelo lado oposto ao da cabeça
            if falta>0: i=np.concatenate([i,i[-1:].repeat(falta,0)]); m=np.concatenate([m,m[-1:].repeat(falta,0)])
            i,m,q=_tomba(i,m,[(ax,ay)]+[v for b in cx for v in (b[:2],b[2:])],c.deitado); (ax,ay),q=q[0],q[1:]; cx=[(min(u[0],v[0]),min(u[1],v[1]),max(u[0],v[0]),max(u[1],v[1])) for u,v in zip(q[::2],q[1::2])]
        x0,y0=int(round(X-ax)),int(round(Y-ay))
        if cx: cx=[(b[0]+x0,b[1]+y0,b[2]+x0,b[3]+y0) for b in cx]; mede=dict(rosto=cx[0],maos=cx[1:])
        if c.deitado: return i,m,x0,y0,mede
        if y0+len(m)<H: k_=H-y0-len(m); i=np.concatenate([i,i[-1:].repeat(k_,0)]); m=np.concatenate([m,m[-1:].repeat(k_,0)])      # o busto acaba antes da tela: continua a roupa
        return i,m,x0,y0,mede
    def onde_estao(s,p,t):
        """Quem está em cena no instante t e onde, com a mesma forma do info de cena(), sem desenhar o lugar."""
        t=min(max(t,0),p.dur-1e-6)
        if p.quadros: return dict(quadros=[s.onde_estao(q,t) for q in p.quadros],janelas=efeitos.janelas(len(p.quadros),p.divisao,[_centro(q,t) for q in p.quadros]))
        info=dict(atores=[],cam=None)
        if p.sala is not None: S=sala(p.sala); info['cam']=cam=s.camera(p,t,S); info['atores']=[q for q in (s.resolve_ator(p,a,t,cam) for a in p.atores) if q]
        for c in p.close:
            if valor(c.visivel,t,p): _,m,x0,y0,mede=s._busto(p,c,t); info['atores'].append(dict(nome=c.nome,close=True,tela=(x0,y0,m),**mede))
        return info
    def cena(s,p,t):
        """A imagem do plano p no segundo t dele, sem legenda."""
        t=min(max(t,0),p.dur-1e-6)
        if p.quadros:
            Q,I=[],[]; C=[_centro(q,t) for q in p.quadros]
            for q in p.quadros: Q.append(s.cena(q,t)); I.append(s.info)
            s.info=dict(quadros=I,janelas=efeitos.janelas(len(Q),p.divisao,C)); return efeitos.divide(Q,p.divisao,C,_cor(s.estilo['cor']),t,p.dur)
        info=dict(atores=[],cam=None,prof=None,fora=None,letras=[],tapa=[],placas=[],soterrados=[],fio=None)
        if p.sala is None: img=np.zeros((H,W,3),np.float32)+_cor(valor(p.cor_fundo,t,p))
        else:
            S=sala(p.sala); cam=s.camera(p,t,S); est=_redondo(valor(p.estado,t,p)); g=s.fundo(S,cam,est,any(c.lustre=='sem' and valor(c.visivel,t,p) for c in p.close)); info['placas']=g['letras']; S.ativa(); at=[q for q in (s.resolve_ator(p,a,t,cam) for a in p.atores) if q]; tom=p.luz_ator or getattr(S,'luz_ator',None)
            for q in at:
                c=q.pop('cor') or tom
                if c is not None: q['img']=np.clip(q['img']*np.array(valor(c,t,p),float),0,1)
            info['atores']=list(at)
            for o in p.soltos:
                if not valor(o.visivel,t,p): continue
                i,m=o.fazer(t) if callable(o.fazer) else o.fazer; q=valor(o.pos,t,p); alto=s._apoio(S,est,q[0],q[2],max(cam.y,q[1])) if o.apoiado or s.anota else None
                if s.anota and not o.apoiado and alto is not None and alto>q[1]+.03: info['soterrados'].append((o.nome,alto-q[1]))
                if o.apoiado and alto is not None: q=(q[0],max(q[1],alto),q[2])
                X,Y,z=cam.ve(q)
                if z<.3: continue
                e=cam.f/z/63.*valor(o.escala,t,p); e=round(e*25)/25 or .04
                if abs(e-1)>.02: i,m=reescala(i,m,e)
                if valor(o.espelho,t,p): i,m=i[:,::-1],m[:,::-1]
                ax,ay=o.ancora or (m.shape[1]/2/e,m.shape[0]/e); at.append(dict(img=i,m=m,ancora=(ax*e,ay*e),p=q,ppm=cam.f/z,sombra=valor(o.sombra,t,p),elipse=False,nome=o.nome,apoio=alto if o.apoiado else None))
            img=S.compoe(g,at,(),[valor(f,t,p) for f in p.focos if valor(f,t,p).get('forca',.5)>0]); info.update(cam=cam,movel=g['T'],prof=g['prof'],fora=~np.isfinite(g['prof']),S=S)
        for c in p.close:
            if not valor(c.visivel,t,p): continue
            f=0 if any(a.get('close') for a in info['atores']) else max(valor(q.fundo,t,p) or 0 for q in p.close if valor(q.visivel,t,p))      # uma vez só, antes do primeiro: senão o segundo close escurece o primeiro
            if f and p.sala:
                if s.anota and not c.lustre: fios,_,recs=S.pendentes(); info['fio']=S.mascara(g,fios,recs)
                if c.lustre=='inteiro': _,tudo,recs=S.pendentes(); img=efeitos.simplifica(img,f,S.mascara(g,tudo,recs))
                else: img=efeitos.simplifica(img,f)
            i,m,x0,y0,mede=s._busto(p,c,t); efeitos.cola(img,i,m,x0,y0); info['atores'].append(dict(nome=c.nome,close=True,tela=(x0,y0,m),**mede))
        for o in p.sobre: 
            if not o.frente: s._sobre(img,o,p,t)
        for f in p.efeitos:
            a=p.quando(f.ini); b=p.dur if f.fim is None else p.quando(f.fim)
            if a<=t<b:
                F=lambda i:efeitos.EFEITOS[f.tipo](i,t-a,b-a,s._ponto(p,f.em,t,info),info,**valor(f.k,t,p))
                if s.anota and not f.rosto_ok: s._tapa(info,f.tipo,F,img)
                img=F(img)
        for o in p.sobre: 
            if o.frente: s._sobre(img,o,p,t)
        for b in p.baloes:
            a=p.quando(b.ini); z=p.dur if b.fim is None else p.quando(b.fim)
            antes=img.copy() if s.anota else None
            if a<=t<z: s._balao(img,b,p,t,info,t-a,z-t); s._letra(info,'o balão',b.texto,antes,img)
        if p.moldura: img=efeitos.MOLDURAS[p.moldura](img,t)
        for x in p.textos:
            a=p.quando(x.ini); z=p.dur if x.fim is None else p.quando(x.fim)
            antes=img.copy() if s.anota else None
            if a<=t<z: s._texto(img,x,p,t,t-a,x.entra,**(dict(queda=s._queda(p,x,a)) if x.entra=='cai_livre' and t-a<(getattr(x,'dura',None) or .2) else {})); s._letra(info,'o texto',x.texto,antes,img)
        s.info=info; return img
    def _letra(s,info,oque,texto,antes,img):
        """Com `anota` ligado (confere), guarda onde a letra caiu, para saber se cobre um rosto."""
        if antes is not None: info['letras'].append((oque,texto,(antes!=img).any(-1)))
    def _tapa(s,info,tipo,F,img):
        """Com `anota` ligado (confere), guarda onde o efeito esconde o que havia embaixo. O efeito é desenhado sobre a cena e sobre a cena com as cores trocadas:
        onde as duas saem iguais, nada do fundo passou. Tinta de luz, sombra e tremor deixam o fundo passar e não contam."""
        A,B=F(img.copy()),F((img+.5)%1); info['tapa'].append((tipo,(np.abs(A-img).max(-1)>.02)&(np.abs(A-B).max(-1)<.2)))
    def _texto(s,img,x,p,t,idade,entra,**k):
        if entra in ('cai','cai_livre') and hasattr(x,'curva'):
            a=p.quando(x.ini); e,u=_andado(x.curva or 'sai',t,a,a+(x.dura or .2)); k['progresso']=1. if u>=1 else e
        X,Y,larg=_onde_texto(p,x,t); efeitos.texto(img,x.texto,X,Y,x.tam,_cor(x.cor),None if x.fundo is None else _cor(x.fundo),idade,entra,x.negrito,larg,x.contorno,**k)
    def _balao(s,img,b,p,t,info,idade,falta):
        if not formato.HORIZONTAL: efeitos.balao(img,b.texto,s._ponto(p,b.alvo,t,info),idade,falta,dx=b.dx,dy=b.dy,tipo=b.tipo,larg=b.larg); return
        c=s._cara(p,b.alvo,t,info)
        if c is None: return
        x0,y0,x1,y1=s._caixa_balao(p,b,t,c); efeitos.balao_deitado(img,b.texto,((x0+x1)/2,(y0+y1)/2),_ponta(c,(x0,y0,x1,y1)),idade,b.tipo,s._lugar_balao(p,b)[2])
    def _cara(s,p,em,t,info):
        """A caixa do rosto para onde o balão aponta: a do ator, ou o ponto, que não tem tamanho. None se não está em cena."""
        em=valor(em,t,p)
        if isinstance(em,str): a=next((a for a in info['atores'] if a['nome']==em or a['nome'].startswith(em)),None); return a and caixas.rosto(a,info)
        X,Y=(info['cam'].ve(em) if len(em)==3 and info['cam'] is not None else em)[:2]; return X,Y,X,Y
    def _caixa_balao(s,p,b,t,c):
        """A caixa do balão no instante t. Com dx ou dy, onde o vídeo disse, contado do alto da cabeça; sem eles, o lugar escolhido. Nunca passa da margem."""
        solto,q,larg=s._lugar_balao(p,b); _,w,h=efeitos.medida_balao(b.texto,larg); x,y=(c[0]+c[2])/2,c[1]
        if b.dx is not None or b.dy is not None: q=(x+(b.dx or 0),y+(-8 if b.dy is None else b.dy)-h/2)
        elif solto: q=(x+q[0],y+q[1])
        return _dentro_de(_pedaco(p,t,10),q,w,h)
    def _lugar_balao(s,p,b):
        """Onde o balão fica o tempo todo: (False, centro na tela, largura da letra), ou (True, distância até o alto da cabeça, largura) quando quem fala anda ou a câmera se mexe.
        Experimenta os dois lados do rosto e em cima dele, em quatro instantes e em cada largura de letra, e fica com o que menos cobre rosto, mão, letra, corpo e a área da
        legenda; em empate, ao lado e perto da cabeça."""
        k=('balao',id(p),id(b))
        if k in s._linhas: return s._linhas[k]
        a,z=p.quando(b.ini),p.dur if b.fim is None else p.quando(b.fim); C=[]
        for u in (.04,.35,.65,.96):
            t=min(max(a+(z-a)*u,0.),p.dur-1e-3); info=s.onde_estao(p,t); c=s._cara(p,b.alvo,t,info)
            if c is None: continue
            corpos=np.zeros((H,W),bool)
            for q in info['atores']:
                if q.get('close'): x0,y0,m=q['tela']
                else: X,Y,_=info['cam'].ve(q['p']); m=q['m']; x0,y0=int(round(X-q['ancora'][0])),int(round(Y-q['ancora'][1]))
                l0,l1,c0,c1=max(y0,0),min(y0+len(m),H),max(x0,0),min(x0+m.shape[1],W)
                if l0<l1 and c0<c1: corpos[l0:l1,c0:c1]|=m[l0-y0:l1-y0,c0-x0:c1-x0]
            N=caixas.na_tela(info); outros=s._letreiros(p,t,info,baloes=False)
            for q in p.baloes[:p.baloes.index(b)]:      # quem vem antes na lista já escolheu
                i,f=p.quando(q.ini),p.dur if q.fim is None else p.quando(q.fim); d=s._cara(p,q.alvo,t,info) if i<=t<f else None
                if d is not None: outros.append(s._caixa_balao(p,q,t,d))
            if p.trechos and p.legenda is not False and not getattr(p,'janela',None): outros.append(tuple(formato.LEGENDA))
            C.append((c,np.pad(corpos.cumsum(0).cumsum(1),((1,0),(1,0))),[f for _,f,_ in N if f],[m for *_,M in N for m in M],outros,_pedaco(p,t,10)))
        A=_pedaco(p,a,10); T=[g for g in efeitos.BALAO if g+20<=A.larg]; T=[b.larg] if b.larg else [g for i,g in enumerate(T) if i==len(T)-1 or len(efeitos.medida_balao(b.texto,g)[0])<=5]; r=(False,(W/2,H/2),T[-1])
        if C and b.dx is None and b.dy is None:
            topo=lambda c:((c[0]+c[2])/2,c[1]); P=np.array([topo(c[0]) for c in C]); solto=bool(np.ptp(P,0).max()>10); c0=C[len(C)//2][0]; x,y=topo(c0); alt=c0[3]-c0[1]; A=C[len(C)//2][-1]; L=[]
            longe=12 if b.tipo=='pensa' else 0      # as bolinhas precisam de espaço para aparecer
            for larg in T:
                n,w,h=efeitos.medida_balao(b.texto,larg); n=len(n)
                for lado in (1,-1):
                    for g in (16+longe,26+longe,40,60): L+=[((c0[2] if lado>0 else c0[0])+lado*(g+w/2),y+d,w,h,larg,.35*max(n-3,0)) for d in (alt*.35,alt*.35-h*.35,-h*.4,alt*.8)]
                L+=[(x+d,y-14-longe-h/2,w,h,larg,1.5+.35*max(n-3,0)) for d in (0,-w*.3,w*.3,-w*.55,w*.55)]
            def custo(q):
                *q,w,h,_,forma=q; n=[]
                for c,soma,R,M,O,A_ in C:
                    m=topo(c) if solto else (x,y); B=_dentro_de(A_,(q[0]+m[0]-x,q[1]+m[1]-y),w,h); i=[int(np.clip(v,0,lim)) for v,lim in zip(B,(W,H,W,H))]
                    corpo=(soma[i[3],i[2]]-soma[i[1],i[2]]-soma[i[3],i[0]]+soma[i[1],i[0]])/(w*h); perto=(B[0]-5,B[1]-5,B[2]+5,B[3]+5)
                    n.append(sum(6*caixas.toca(perto,f)+30*caixas.parte(B,f) for f in R)+sum(6*caixas.parte(B,f) for f in M)+sum(3*caixas.toca(B,f)+10*max(caixas.parte(B,f),caixas.parte(f,B)) for f in O)+5*corpo)
                espaco=(A.x1-c0[2] if q[0]>x else c0[0]-A.x0)/W
                x0,y0,x1,y1=_dentro_de(A,q,w,h); d=np.hypot(max(c0[0]-x1,x0-c0[2],0),max(c0[1]-y1,y0-c0[3],0)); return max(n)+np.mean(n)+forma-espaco+.012*d+(2 if d<16+longe-8 else 0)
            q=min(L,key=custo); r=(True,(q[0]-x,q[1]-y),q[4]) if solto else (False,q[:2],q[4])
        s._linhas[k]=r; return r
    def _sobre(s,img,o,p,t):
        if valor(o.visivel,t,p): i,m=o.fazer(t) if callable(o.fazer) else o.fazer; q=_na_grade(o.pos,valor(o.pos,t,p)); x,y=s._meio(o,p,t) if q is None else q; efeitos.cola(img,i,m,int(round(x-m.shape[1]/2)),int(round(y-m.shape[0]/2)))
    def _meio(s,o,p,t):
        """O centro de um Sobre sem pos na tela deitada: o meio do que se vê ou, com legenda e cabendo, o meio do que sobra acima dela. Vale a altura do desenho no fim do plano, já inteiro."""
        A=_pedaco(p,t,1); k=('sobre',id(o),id(p))
        if k not in s._linhas: s._linhas[k]=len((o.fazer(p.dur-1/QPS) if callable(o.fazer) else o.fazer)[1])
        acima=formato.LEGENDA.y0-A.y0; livre=p.trechos and p.legenda is not False and not getattr(p,'janela',None) and s._linhas[k]<=acima
        return A.cx,A.y0+acima/2 if livre else A.cy
    def _ponto(s,p,em,t,info):
        """Ponto da tela (col, lin, profundidade): cabeça de um ator, ponto do mundo ou pixel."""
        if em is None: return None
        em=valor(em,t,p)
        if isinstance(em,str):
            for a in info['atores']:
                if a['nome']==em or a['nome'].startswith(em):
                    if a.get('rosto'): b=a['rosto']; return (b[0]+b[2])/2,b[1],0.      # com mão na frente ou deitado, o alto do desenho não é a cabeça
                    if a.get('close'): x0,y0,m=a['tela']; l,c=np.where(m); k=l<l.min()+30; return x0+c[k].mean(),y0+l.min(),0.
                    X,Y,z=info['cam'].ve(a['p']); l,c=np.where(a['m']); k=l<l.min()+14; return X-a['ancora'][0]+c[k].mean(),Y-a['ancora'][1]+l.min(),z
            return None
        if len(em)==3 and info['cam'] is not None: return info['cam'].ve(em)
        return em[0],em[1],0.
    # --- legenda
    def paginas(s,F):
        """Divide a fala em telas de até 2 linhas, do mesmo tamanho e de preferência numa pausa: nunca sobra uma palavra sozinha."""
        P=F.texto.split(); cabe,tam=efeitos.LEG.cabe,efeitos.LETRA['p']; dobro=fonte.VEZES[tam]; L=fonte.quebra(F.texto,cabe,tam)
        def duas(a,b):
            # quebra equilibrada, de preferência na pontuação e nunca depois de palavra curta de ligação
            lg=lambda i,j:fonte.largura(' '.join(P[i:j]),tam)
            if lg(a,b)<=cabe: return [list(range(a,b))]
            c=min((c for c in range(a+1,b) if lg(a,c)<=cabe and lg(c,b)<=cabe),key=lambda c:abs(lg(a,c)-lg(c,b))-(45*dobro if P[c-1][-1] in '.!?…,;:' else 0)+(22*dobro if len(P[c-1].strip('.,'))<=2 else 0)); return [list(range(a,c)),list(range(c,b))]
        if len(L)<=2: return [duas(0,len(P))]
        w=[fonte.largura(q,tam)+efeitos.LEG.esp for q in P]; k=(len(L)+1)//2; cab=lambda a,b:len(fonte.quebra(' '.join(P[a:b]),cabe,tam))<=2; n=len(P); alvo=sum(w)/k; INF=1e9; T={(0,0):(0.,())}
        for q in range(1,k+2):
            for b in range(1,n+1):
                m=min(((T[q-1,a][0]+((sum(w[a:b])-alvo)/alvo)**2+(0 if b==n or P[b-1][-1] in '.!?…' else .06 if P[b-1][-1] in ',;:' else .25),T[q-1,a][1]+((a,b),)) for a in range(b) if (q-1,a) in T and cab(a,b)),default=None)
                if m: T[q,b]=m
        cortes=next(T[q,n][1] for q in (k,k+1) if (q,n) in T); return [duas(a,b) for a,b in cortes]
    def _pagina(s,F,u):
        """(página da fala no segundo u, índice da palavra atual)."""
        atual=max([i for i,(a,b) in enumerate(F.palavras) if a<=u+.04] or [0]); return next(q for q in s.paginas(F) if any(atual in l for l in q)),atual
    def linha_legenda(s,p,t):
        """A linha da tela em que a legenda começa no instante t (efeitos.LEG.y se o plano não disser)."""
        y=valor(p.legenda.get('y',_padrao(188)),t,p) if isinstance(p.legenda,dict) else _padrao(188)
        if y is None:      # deitada: a área de legenda do formato, a não ser que ali esteja o rosto de alguém
            if ('area',p.i) not in s._linhas: s._linhas['area',p.i]=s._linha_livre(p,antes=False) if s._no_rosto(p) else efeitos.LEG.y
            return s._linhas['area',p.i]
        if not isinstance(y,str): return y
        if y!='auto': raise ValueError(f"legenda y={y!r}: use um número ou 'auto'")
        if p.i not in s._linhas: s._linhas[p.i]=s._linha_livre(p)
        return s._linhas[p.i]
    def _caixas_da_fala(s,p,passo=.25):
        """[(segundo do plano, caixa da legenda se ela começasse na linha 0, linhas dela)] a cada `passo` segundos de fala."""
        k=p.legenda if isinstance(p.legenda,dict) else {}
        for F,ta,tb,ini in p.trechos:
            P=F.texto.split()
            for u in np.linspace(ta,tb-1e-3,max(2,int(np.ceil((tb-ta)/passo))+1)): pg=s._pagina(F,u)[0]; yield ini+u-ta,efeitos.caixa_legenda([[P[i] for i in l] for l in pg],int(k.get('x',efeitos.LEG.x)),0),len(pg)
    def _no_rosto(s,p):
        """A legenda na linha de sempre cobriria o rosto de alguém durante a fala? Olha uma vez por segundo: cada olhada desenha quem está em cena, e isto vale para todo plano com fala."""
        y=efeitos.LEG.y; return any(f and caixas.toca((x0,y0+y,x1,y1+y),f) for t,(x0,y0,x1,y1),_ in s._caixas_da_fala(p,1.) for _,f,_ in caixas.na_tela(s.onde_estao(p,t),p.divisao))
    def _linha_livre(s,p,antes=True):
        """A linha em que a legenda menos cobre rosto, mão e letra durante o plano inteiro. É uma só: legenda que muda de lugar no meio da fala é pior de ler.
        Se a linha do plano anterior cobre tão pouco quanto a melhor, fica ela. Fica dentro da área de texto (na vertical, entre as linhas 26 e 265, onde a rede não põe botões)."""
        k=p.legenda if isinstance(p.legenda,dict) else {}; G=efeitos.LEG; A=list(s._caixas_da_fala(p)); C=[]; placas=[]; nome=G.nome if k.get('nome') else 0; topo=G.area.y0+G.cima+nome
        for t,(x0,_,x1,_),n in A:
            info=s.onde_estao(p,t); N=caixas.na_tela(info,p.divisao); placas=s._placas_em(p,t,info) if len(A)<4 or len(C)%max(1,len(A)//3)==0 else placas; C.append((x0,x1,n,[f for _,f,_ in N if f],[m for *_,M in N for m in M],s._letreiros(p,t,info)+placas))
        def cobre(y):
            L=[]
            for x0,x1,n,R,M,T in C:
                q=(x0-1,y-G.cima-1-nome,x1+1,y+G.alto+G.baixo+1+(n-1)*G.passo); L.append(sum(4*caixas.toca(q,r)+20*caixas.parte(q,r)+caixas.toca((q[0],q[1]-6,q[2],q[3]+4),r) for r in R)+sum(3*caixas.parte(q,m)+.8*caixas.toca(q,m) for m in M)+sum(8*caixas.parte(b,q) for b in T))
            return float(max(L)+np.mean(L))
        if not C: return G.y
        Y={y:cobre(y) for y in range(topo,G.area.y1-G.alto-G.baixo+1-G.passo*(max(n for _,_,n,*_ in C)-1))}; antes=s._linha_antes(p) if antes else None
        if antes in Y and Y[antes]<=min(Y.values())+1e-6: return antes
        return min(Y,key=lambda y:Y[y]+abs(y-G.y)*.004+(.3 if y<formato.escolhe(150,H//2) else 0))      # sem plano anterior que sirva: perto da linha de sempre, e embaixo antes de em cima
    def _linha_antes(s,p):
        """A linha em que acabou a legenda do último plano com fala antes deste; None se não houver."""
        q=next((q for q in reversed(s.planos[:p.i]) if q.trechos and q.legenda is not False),None); return None if q is None else int(round(s.linha_legenda(q,q.dur)))
    def _queda(s,p,x,a):
        """De quantos pixels o texto 'cai_livre' chega sem passar por um rosto: de 40 a 8 por cima; negativo, por baixo; 0, aparece no lugar.
        O rosto que ele já cobre parado não conta: disso `confere` avisa."""
        k=('cai',id(x))
        if k not in s._linhas:
            i=np.full((H,W,3),-1.,np.float32); s._texto(i,x,p,a,9.,'corta'); l,c=np.where((i>=0).any(-1)); s._linhas[k]=0
            if len(l):
                q=(c.min()-1,l.min()-1,c.max()+1,l.max()+1); d_=getattr(x,'dura',None) or .2; R=[f for t in (a,a+d_/2,a+d_) for _,f,_ in caixas.na_tela(s.onde_estao(p,t),p.divisao) if f and not caixas.toca(q,f)]
                s._linhas[k]=next((d for d in [*range(40,7,-1),*range(-40,-7)] if not any(caixas.toca((q[0],q[1]-max(d,0),q[2],q[3]-min(d,0)),f) for f in R)),0)
        return s._linhas[k]
    def _placas_em(s,p,t,info):
        """Caixas do que se lê nas peças da sala: letra, tela e cartaz. Custa montar a geometria, então a legenda só pergunta em poucos instantes. O que toma quase
        metade da tela é fundo, e não texto: não conta."""
        return [] if p.quadros or p.sala is None or p.close else [q[-1] for q in s.fundo(sala(p.sala),info['cam'],_redondo(valor(p.estado,t,p)))['letras'] if q[4]>.3 and (q[-1][2]-q[-1][0])*(q[-1][3]-q[-1][1])<.45*W*H]
    def _letreiros(s,p,t,info,baloes=True):
        """Caixas do que já está escrito ou colado na tela no instante t: textos, balões e desenhos de Sobre."""
        R=[]
        def anota(f):
            i=np.full((H,W,3),-1.,np.float32); f(i); l,c=np.where((i>=0).any(-1))
            if len(l): R.append((c.min(),l.min(),c.max()+1,l.max()+1))
        for x in p.textos:
            a,z=p.quando(x.ini),p.dur if x.fim is None else p.quando(x.fim)
            if a<=t<z: anota(lambda i:s._texto(i,x,p,t,9.,'corta'))
        for b in p.baloes if baloes else ():
            a,z=p.quando(b.ini),p.dur if b.fim is None else p.quando(b.fim)
            if a<=t<z and not p.quadros: anota(lambda i:s._balao(i,b,p,t,info,9.,z-t))
        for o in p.sobre: anota(lambda i:s._sobre(i,o,p,t))
        return R
    def legenda(s,img,p,t):
        if p.legenda is False: return img
        k=p.legenda if isinstance(p.legenda,dict) else {}
        at=p.falando(t) or [(F,tb-1e-3) for F,ta,tb,ini in p.trechos if 0<=t-(ini+tb-ta)<.18 and tb>=F.dur-1e-6][-1:]
        for F,u in at[:1]:
            P=F.texto.split(); pg,atual=s._pagina(F,u); img=img.copy(); y=s.linha_legenda(p,t); x0=k.get('x',efeitos.LEG.x)
            s._leg=efeitos.legenda(img,[[P[i] for i in l] for l in pg],[[i==atual for i in l] for l in pg],int(x0),int(y),{a:_cor(s.estilo[a]) for a in NEUTRO},k.get('nome'))
        return img
    def main(s,argv=None): import render_; return render_.main(s,argv)
def _dentro_de(A,centro,w,h):
    """A caixa w x h em volta do centro, empurrada para dentro da área."""
    x,y=min(max(centro[0]-w/2,A.x0),max(A.x1-w,A.x0)),min(max(centro[1]-h/2,A.y0),max(A.y1-h,A.y0)); return x,y,x+w,y+h
def _ponta(c,b):
    """Onde o rabicho acaba: perto da boca, do lado do balão, ou no alto da cabeça se ele está em cima dela. c = caixa do rosto; b = a do balão."""
    y=c[1]+(c[3]-c[1])*.72; return (c[2]+3,y) if b[0]>=c[2] else (c[0]-4,y) if b[2]<=c[0] else ((c[0]+c[2])/2,c[1]-3 if b[1]+b[3]<c[1]+c[3] else c[3]+3)
def _redondo(x):
    if isinstance(x,dict): return {k:_redondo(v) for k,v in x.items()}
    if isinstance(x,float): return round(x,3)
    return x
def cartao_final(marca,dur=2.2,linha=None,fundo=None,entra=None,nome=None,cor=None):
    """Plano de fecho em fundo liso: logotipo oficial em pixels ou, para quem não tem, `nome` escrito; embaixo, uma linha de texto.
    A linha é digitada e fica pelo menos meio segundo inteira na tela; em cartão curto demais para isso, aparece de uma vez."""
    f=fundo or dict(pixel='#BE1622',atomx='#494949',shiva='#DDDDDD').get(marca,'#111219'); luz=claro(f); T=[]
    if linha:
        n=len(linha)/28; ini=min(.7,dur-.5-n); inteira=ini<.25; T=[Texto(linha,W//2,formato.escolhe(196,226),'p',cor or ('#111219' if luz else '#F3ECD6'),ini=min(.3,dur*.2) if inteira else ini,entra='corta' if inteira else 'letras',contorno=not luz)]
    return Plano(None,dur=dur,cor_fundo=f,entra=entra,legenda=False,parado_ok=True,sobre=[Sobre(lambda t:efeitos.logotipo(marca,cor or ('#111219' if luz else '#F6F1E4'),t,nome=nome),formato.escolhe((90,130),(W//2,112)))],textos=T)
