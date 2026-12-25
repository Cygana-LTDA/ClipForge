"""Curvas de movimento escritas em texto e o sorteio do tremor: a mesma conta de animation/src/time (curve.ts, random.ts, wobble.ts),
conferida por igualdade com animation/fixtures/curves (docs/index.html#animacao-documento). A ORDEM das contas é parte do contrato:
outra fórmula equivalente muda o último bit e, com ele, o vídeo. Só + - * / e raiz; uma curva já usada em vídeo nunca muda de número."""
import math,re
from functools import lru_cache

SIMPLES=('linear','hold','ease-in','ease-out','ease-in-out')
FORMAS={'bezier':'bezier(x1,y1,x2,y2)','speed':'speed(a,b)','elastic':'elastic(n,força)','bounce':'bounce(n,altura)'}
EXEMPLOS='linear, hold, ease-in, ease-out, ease-in-out, bezier(0.16,1,0.3,1), speed(0.2,0.4), elastic(1,0.08) ou bounce(2,0.25)'
# até 4 casas, ponto decimal, sem expoente nem '+'; fullmatch, porque o `$` do Python também casa antes de uma quebra de linha no fim
_NUMERO=re.compile(r'-?(?:(?:0|[1-9][0-9]*)(?:\.[0-9]{1,4})?|\.[0-9]{1,4})')
_ESPACO=re.compile(r'[ \t\r\n]')

class CurvaInvalida(ValueError):
    """codigo = o mesmo motivo que o TypeScript e o C# dão (curve.unknown, curve.range...)."""
    def __init__(s,codigo,texto): super().__init__(texto); s.codigo=codigo

class Curva:
    """c(u) = quanto do caminho já andou na fração u do tempo do trecho: 0 até u=0 e 1 de u=1 em diante. min e max dizem se ela
    passa das pontas. trechos = onde acaba cada batida de `elastic` e `bounce` (None nas outras)."""
    def __init__(s,texto,dentro,viradas=(),trechos=None,encaixe=None):
        s.texto,s._dentro,s.viradas,s.trechos,s._encaixe=texto,dentro,list(viradas),trechos,encaixe
        s.min=min([0.]+[v for _,v in s.viradas]); s.max=max([1.]+[v for _,v in s.viradas])
    def __call__(s,u): return 0. if u<=0 else 1. if u>=1 else s._dentro(u)
    @property
    def encaixa(s): return s._encaixe is not None
    def num_trecho(s,quadros):
        """A curva para um trecho de tantos desenhos: em `elastic` e `bounce` cada batida cai num desenho inteiro."""
        return s._encaixe(quadros) if s._encaixe else s

def _ease_saida(u): w=1-u; return 1-w*w*w
def _ease_dupla(u):
    if u<0.5: d=u*2; return (d*d*d)/2
    d=(1-u)*2; return 1-(d*d*d)/2
_SIMPLES={'linear':lambda u:u,'hold':lambda u:0.,'ease-in':lambda u:u*u*u,'ease-out':_ease_saida,'ease-in-out':_ease_dupla}

def _eixo(p1,p2):
    c=3*p1; b=3*(p2-p1)-c; a=1-c-b; return a,b,c
def _ao_longo(k,s): return ((k[0]*s+k[1])*s+k[2])*s
def _bezier(x,y,u):
    lo,hi=0.,1.
    for _ in range(30):      # sempre 30 divisões ao meio: nunca parar «quando estiver bom»
        meio=(lo+hi)/2
        if _ao_longo(x,meio)<u: lo=meio
        else: hi=meio
    return _ao_longo(y,(lo+hi)/2)
def _viradas_bezier(x,y):
    qa,qb,qc=3*y[0],2*y[1],y[2]; q=qb*qb-4*qa*qc
    if not q>0: return []
    r=math.sqrt(q)
    return [(_ao_longo(x,s),_ao_longo(y,s)) for s in sorted(s for s in ((-qb-r)/(2*qa),(-qb+r)/(2*qa)) if 1e-9<s<1-1e-9)]
def _speed(a,b,u):
    topo=2/(1+b-a)
    if u<a: z=u/a; return topo*a*(z*z*z*(1-z/2))
    if u>b: w=(1-u)/(1-b); return 1-topo*(1-b)*(w*w*w*(1-w/2))
    return topo*(u-a/2)
def _fins(somas,quadros):
    total=somas[-1]
    return [s/total if quadros is None else math.floor((quadros*s)/total+0.5)/quadros for s in somas]
def _trecho(fins,u):
    i=0
    while u>=fins[i]: i+=1
    ini=0. if i==0 else fins[i-1]
    return i,(u-ini)/(fins[i]-ini)
def _elastic(texto,n,forca,quadros=None):
    pontas,somas,balanco=[0.],[1.5],forca
    for k in range(1,n+1):
        pontas.append(1+balanco if k%2==1 else 1-balanco); somas.append(somas[k-1]+1); balanco=balanco*0.4
    pontas.append(1.)
    fins=_fins(somas,quadros)
    def dentro(u):
        i,v=_trecho(fins,u); w=1-v
        parte=1-w*w*w if i==0 else v*v*(3-2*v)
        return pontas[i]+(pontas[i+1]-pontas[i])*parte
    viradas=[] if forca==0 else [(u,pontas[i+1]) for i,u in enumerate(fins[:-1])]
    return Curva(texto,dentro,viradas,fins,lambda q:_elastic(texto,n,forca,q))
def _bounce(texto,n,altura,quadros=None):
    volta=math.sqrt(altura); alturas,somas,meio=[1.],[1.],volta
    for i in range(1,n+1):
        alturas.append(alturas[i-1]*altura); somas.append(somas[i-1]+2*meio); meio=meio*volta
    fins=_fins(somas,quadros)
    def dentro(u):
        i,v=_trecho(fins,u)
        return v*v if i==0 else 1-alturas[i]*4*v*(1-v)
    viradas=[p for i,topo in enumerate(alturas[1:]) if fins[i+1]>fins[i] for p in ((fins[i],1.),((fins[i]+fins[i+1])/2,1-topo))]
    return Curva(texto,dentro,viradas,fins,lambda q:_bounce(texto,n,altura,q))

def _citado(t): return f'«{t[:60]+"…" if len(t)>60 else t}»'

@lru_cache(maxsize=256)
def ler(texto):
    """Gramática fechada: nome conhecido, números com ponto e até 4 casas, sem espaço. O resto é recusado, nunca consertado, e as
    conferências vão nesta ordem: nome, parênteses, espaço, quantos números, cada número, faixas."""
    def nao(codigo,frase): raise CurvaInvalida(codigo,frase)
    if texto in SIMPLES: return Curva(texto,_SIMPLES[texto])
    abre=texto.find('('); nome=texto if abre<0 else texto[:abre]
    if nome=='cubic-bezier': nao('curve.unknown','A forma do CSS não é aceita. Escreva bezier(x1,y1,x2,y2), sem espaços e com até 4 casas: bezier(0.16,1,0.3,1).')
    if nome not in FORMAS:
        if _ESPACO.search(nome): nao('curve.space',f'A curva {_citado(texto)} tem espaço. Escreva sem espaços: {EXEMPLOS}.')
        if nome in SIMPLES: nao('curve.arguments',f'A curva «{nome}» não leva números nem parênteses: escreva só {nome}.')
        nao('curve.unknown',f'Curva desconhecida: {_citado(texto)}. Use {EXEMPLOS}, em minúsculas.')
    forma=FORMAS[nome]
    if abre<0: nao('curve.arguments',f'Faltam os números de «{nome}». Escreva {forma}.')
    if texto.find(')',abre)!=len(texto)-1: nao('curve.syntax',f'A curva {_citado(texto)} precisa abrir e fechar um parêntese só, no fim do texto: {forma}.')
    corpo=texto[abre+1:-1]
    if _ESPACO.search(corpo): nao('curve.space',f'A curva {_citado(texto)} tem espaço. Escreva sem espaços: {forma}.')
    partes=corpo.split(','); quantos=4 if nome=='bezier' else 2
    if len(partes)!=quantos: nao('curve.arguments',f'«{nome}» leva {quantos} números e recebeu {0 if corpo=="" else len(partes)}: {forma}. A vírgula separa os números; a casa decimal é com ponto.')
    for p in partes:
        if not _NUMERO.fullmatch(p): nao('curve.number',f'{_citado(p)} não é um número aceito em {_citado(texto)}. Use ponto decimal e até 4 casas, como 0.25.')
    N=[float(p) for p in partes]
    if nome in ('elastic','bounce'):
        n,f=N
        if not (n.is_integer() and 1<=n<=4): nao('curve.range',f'Em {_citado(texto)}, o primeiro número é quantas vezes {"passa do ponto e volta" if nome=="elastic" else "pula depois de bater"}: 1, 2, 3 ou 4.')
        if not 0<=f<=0.5: nao('curve.range',f'Em {_citado(texto)}, {"a força (quanto passa do ponto)" if nome=="elastic" else "a altura do primeiro pulo"} vai de 0 a 0.5 do caminho.')
        return (_elastic if nome=='elastic' else _bounce)(texto,int(n),f)
    if nome=='speed':
        a,b=N
        if not 0<=a<=b<=1: nao('curve.range',f'Em {_citado(texto)}, vale 0 ≤ a ≤ b ≤ 1: a é onde chega à velocidade máxima e b, onde começa a frear.')
        return Curva(texto,lambda u:_speed(a,b,u))
    x1,y1,x2,y2=N
    if not (0<=x1<=1 and 0<=x2<=1): nao('curve.range',f'Em {_citado(texto)}, x1 e x2 vão de 0 a 1: são o tempo, que não volta.')
    if not (-1<=y1<=2 and -1<=y2<=2): nao('curve.range',f'Em {_citado(texto)}, y1 e y2 vão de -1 a 2.')
    x,y=_eixo(x1,x2),_eixo(y1,y2)
    # com os dois y entre 0 e 1 a curva nunca sai das pontas: 0 e 1 exatos, sem ruído de arredondamento
    dentro_das_pontas=0<=y1<=1 and 0<=y2<=1
    return Curva(texto,lambda u:_bezier(x,y,u),[] if dentro_das_pontas else _viradas_bezier(x,y))

def para_pixel(v):
    """floor(x+0.5), o arredondamento de todo o movimento: o `round` do Python manda o meio para o par e faz o desenho engasgar."""
    return math.floor(v+0.5)

# tremor: o sorteio `wobble:v1` do motor de animação -------------------------------------------------------------------
_PRIMO,_PASSO,_UM,_DOIS=67108859,15485863,12345701,33554393
_QPS_DA_CONTA=30      # os quadros por segundo em que a conta foi definida; o pixel art converte o seu desenho para cá
def _sorteio(semente):
    """random.ts: FNV-1a e uma mistura de 32 bits. Só letras ASCII chegam aqui, então byte e unidade UTF-16 são o mesmo número."""
    h=0x811c9dc5
    for c in f's:{semente}'.encode('ascii'): h=((h^c)*0x01000193)&0xffffffff
    x=(h+0x9e3779b9)&0xffffffff
    x^=x>>16; x=(x*0x21f0aaad)&0xffffffff; x^=x>>15; x=(x*0x735a2d97)&0xffffffff; x^=x>>15
    return x/4294967296
def _ponto(base,n):
    x=(base+n*_PASSO)%_PRIMO
    x=(((x*x)%_PRIMO)*x+_UM)%_PRIMO
    x=(((x*x)%_PRIMO)*x+_DOIS)%_PRIMO
    return (x/_PRIMO)*2-1

class Ruido:
    """O movimento sozinho, de -1 a 1, de uma semente e um eixo. r(q) = no quadro q de 30 por segundo; qualquer quadro se calcula sozinho.
    volta=(quadros, pontos) fecha em laço."""
    def __init__(s,semente,eixo,hz,maciez,volta=None):
        s.base=int(_sorteio(f'wobble:v1:{semente}:{eixo}')*4294967296)%_PRIMO; s.taxa=para_pixel(4*hz*1000); s.maciez=maciez; s.volta=volta
    def __call__(s,quadro):
        if s.volta: inteiro,pontos=s.volta; tempo=(quadro-math.floor(quadro/inteiro)*inteiro)*pontos
        else: inteiro=_QPS_DA_CONTA*1000; tempo=quadro*s.taxa
        i=math.floor(tempo/inteiro); u=(tempo-i*inteiro)/inteiro
        p0,p1,p2,p3=[_ponto(s.base,(i+k)%s.volta[1] if s.volta else i+k) for k in range(4)]
        v=1-u
        macio=(v*v*v*p0+(3*u*u*u-6*u*u+4)*p1+(-3*u*u*u+3*u*u+3*u+1)*p2+u*u*u*p3)/6
        t=u*u*(3-2*u)
        seco=p1*(1-t)+p2*t
        return (1-s.maciez)*seco+s.maciez*macio
