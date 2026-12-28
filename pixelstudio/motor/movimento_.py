"""O que muda no tempo de um vídeo: quadros-chave e as curvas deles, `Caminho`, `Tremor` e a grade de pixels em que o movimento cai.
Só conta: não sabe de ator, balão nem câmera. De um plano usa apenas `p.quando(tempo)` e `p.dur`. Os vídeos recebem estes nomes por `from estudio import *`.
O nome acaba em _ porque o arquivo do vídeo vem na frente dos daqui, e já há história com um `movimento.py` dela."""
import math,bisect
import numpy as np, curvas
QPS=12; FPS=30      # desenhos por segundo e quadros por segundo do MP4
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
    """Treme em volta de `base` (número, par ou trio, fixo ou no tempo), até `quanto` para cada lado. hz = vaivéns por segundo, até 1.5; com segura=1, até 3 (mão nervosa).
    semente = número inteiro: a mesma dá sempre o mesmo tremor, e dois desenhos com a mesma semente tremem juntos. segura = por quantos desenhos
    cada posição fica; maciez de 0 (seco) a 1. ini e fim em tempo do plano. Em pixels o resultado é inteiro; mundo=True = metros, sem arredondar.
    eixo = o sorteio usado quando a base é um número só."""
    def __init__(s,base,quanto,hz,semente,segura=2,maciez=1.,ini=0.,fim=None,mundo=False,eixo='x'):
        if not quanto>0: raise ValueError(f'Tremor(quanto={quanto}): o máximo que ele se afasta, maior que 0')
        if not isinstance(semente,int) or isinstance(semente,bool) or semente<0: raise ValueError(f'Tremor(semente={semente!r}): número inteiro a partir de 0')
        if not isinstance(segura,int) or segura<1 or not 0<=maciez<=1 or eixo not in ('x','y','z'): raise ValueError("Tremor: segura é um inteiro a partir de 1, maciez vai de 0 a 1 e eixo é 'x', 'y' ou 'z'")
        maxi=max(1.5,QPS/4/segura)      # quatro sorteios por vaivém, e cada desenho mostra um só
        if not .05<=hz<=maxi: raise ValueError(f'Tremor(hz={hz}): de 0.05 a {maxi:g}'+('; até 3 com segura=1' if maxi<3 else '')+f'; acima disso, {QPS} desenhos por segundo não mostram')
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
