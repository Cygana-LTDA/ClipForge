"""A sombra projetada: uma silhueta entre uma luz e a sala, com a forma, a luz e o tom que o plano pedir. A sombra comum do ator, com uma luz igual para a sala toda, é de motor.py.

    v.plano('oficina',atores=Ator('zelador',pos=...,sombra=False),sombras=dict(de='zelador',luz=(0,1.2,-1.),tons=2))
    v.plano('oficina',atores=...,focos=dict(p=(0,1.,1.),alvo=(0,1.2,5.)),sombras=dict(de='zelador',foco=0))          # tira de trás dele a luz daquela lanterna, e só ela

A conta é a da projeção: do ponto da sala até a luz, passando pelo plano da silhueta. Por isso ela dobra em móvel e em canto. O plano fica em pé e virado para a luz.
Ela entra no tom, antes de ele virar cor: `compoe` deixa em g['tons'] o tom de cada ponto já com tudo somado, e em g['tons_sem_sombra'] o de antes da projetada."""
import numpy as np
from formato import W,H
from motor import _blur,dobra
from movimento_ import valor
NIVEL=.17      # um nível da rampa, em tom
SO_DELA=('de','forma','pos','luz','foco','tons','alvo','tam','espelho','visivel','miudo','fina')
ESCALA=2.      # em que tamanho o corpo é desenhado para virar silhueta: na escala da tela, ampliado na parede, um tufo de cabelo vira chifre
def le(L):
    """As sombras do plano, conferidas na hora em que ele é escrito."""
    L=list(L) if isinstance(L,(list,tuple)) else [L]
    for q in L:
        if not isinstance(q,dict): raise ValueError(f'Plano(sombras=): cada sombra é um dict, e veio {type(q).__name__}')
        if ('de' in q)==('forma' in q): raise ValueError("Plano(sombras=): diga de='nome do ator' ou forma=, um dos dois")
        if 'forma' in q:
            if fora:=sorted(set(q)-set(SO_DELA)): raise ValueError(f'Plano(sombras=): não conheço {fora}; use {list(SO_DELA)}')
            if 'pos' not in q: raise ValueError('Plano(sombras=): com forma=, diga também pos=(x, y, z), onde fica a âncora dela')
        if ('luz' in q)==('foco' in q): raise ValueError('Plano(sombras=): diga luz=(x, y, z), de onde a sombra nasce, ou foco=, o número da lanterna em focos= (0 é a primeira)')
    return L
def _silhueta(p,q,t,cam):
    """(máscara, âncora, pixels por metro, ponto do mundo) do ator, na pose que ele tem neste desenho: a sombra dá o passo junto com ele."""
    import atuacao_ as A,gente
    a=A._ator(p,q['de']); x,z=a.onde(t,p); y=float(valor(a.y,t,p)); k,*_=A._pose(p,a,t,cam.giro); k.update({n:v for n,v in q.items() if n not in SO_DELA})
    lo,hi=gente.PROPRIOS.get(a.quem,{}).get('escalas',(.6,2.)); e=min(max(ESCALA,lo),hi); fina=q.get('fina',True)
    def f():
        d=gente.desenha(a.quem,escala=e,**k); m=np.pad(d['m'],4); ax,ay=(c+4 for c in d['ancora'])
        if not fina: return m,(ax,ay),1
        m=dobra(np.ones((*m.shape,3),np.float32),m)[1]; m=_blur(_blur(m*1.))>.5; return m,(ax*2,ay*2),2      # a borda arredondada: fio solto de cabelo não se lê numa sombra
    m,anc,v=A._guarda(('sombra',a.quem,e,fina,repr(sorted(k.items()))),f,120); return m,anc,63.*e*v/a.escala,(x,y,z)
def pede(p,t,cam):
    """As sombras do plano no segundo t dele, prontas para o motor."""
    R=[]; acesas=[i for i,f in enumerate(p.focos) if valor(f,t,p).get('forca',.5)>0]      # as que `cena` manda ao motor, nesta ordem
    for q in getattr(p,'sombras',()):
        q=valor(q,t,p); n=q.get('foco')
        if n is not None and not 0<=n<len(p.focos): raise ValueError(f'Plano(sombras=dict(foco={n})): o plano tem {len(p.focos)} em focos=, contados de 0')
        if not q.get('visivel',True) or n is not None and n not in acesas: continue
        if 'de' in q: m,anc,k,pos=_silhueta(p,q,t,cam)
        else: f=q['forma']; m,anc,k,pos=f['m'],f['ancora'],f['k'],q['pos']
        R.append(dict(m=m,ancora=anc,k=k/q.get('tam',1.),pos=pos,luz=q.get('luz'),foco=None if n is None else acesas.index(n),tons=q.get('tons',2.),alvo=q.get('alvo'),espelho=q.get('espelho',False),miudo=q.get('miudo',0.)))
    return R
def _dentro(P,ok,q):
    """Os pontos da sala que a silhueta tapa da luz."""
    L,o=np.asarray(q['luz'],float),np.asarray(q['pos'],float); n=np.array([o[0]-L[0],0.,o[2]-L[2]]); c=np.hypot(n[0],n[2]); n=n/c if c>.05 else np.array([0.,0.,1.])      # luz em cima dele: o plano de frente para a câmera
    r=np.array([abs(n[2]),0.,-n[0]*(1. if n[2]>=0 else -1.)]); den=(P-L)@n
    with np.errstate(divide='ignore',invalid='ignore'): t=((o-L)@n)/den
    k=np.where(ok&(np.abs(den)>1e-6)&(t>0)&(t<1))[0]; X=L+(P[k]-L)*t[k][:,None]-o; e=-1 if q['espelho'] else 1
    c=np.floor(q['ancora'][0]+e*(X@r)*q['k']).astype(int); l=np.floor(q['ancora'][1]-X[:,1]*q['k']).astype(int); h,w=q['m'].shape; d=(c>=0)&(c<w)&(l>=0)&(l<h); k=k[d]; R=np.zeros(len(P),bool); R[k]=q['m'][l[d],c[d]]; return R
def _por_cima(S,g,d,miudo):
    """Em peça menor que `miudo` metros a sombra é a do que está em volta: em cima de um vidrinho, a conta certa a quebra em pedaços que ninguém lê."""
    pequena=np.array([p.raio<miudo for p in S.pecas]+[False])[g['I']]; v=d.reshape(H,W)*1.; falta=pequena.reshape(H,W)&g['ok'].reshape(H,W); v[falta]=0
    for _ in range(40):
        if not falta.any(): break
        s=np.zeros((H,W)); n=np.zeros((H,W))
        for a,b,c,e in ((0,H-1,1,H),(1,H,0,H-1)): s[a:b]+=v[c:e]*~falta[c:e]; n[a:b]+=~falta[c:e]
        for a,b,c,e in ((0,W-1,1,W),(1,W,0,W-1)): s[:,a:b]+=v[:,c:e]*~falta[:,c:e]; n[:,a:b]+=~falta[:,c:e]
        k=falta&(n>0)
        if not k.any(): break
        v[k]=s[k]/n[k]; falta=falta&~k
    return v.ravel()>=.5
def escurece(S,g,tom,L,lanternas):
    """Quanto cada ponto perde de tom. tom = o de cada ponto, sem o contorno; lanternas = o que cada uma de focos= soma. Duas sombras juntas não somam: vale a mais escura."""
    des=np.zeros(H*W)
    for q in L:
        if q['foco'] is not None: q=dict(q,luz=lanternas[q['foco']][0])
        d=_dentro(g['P'],g['ok'],q)
        if q['miudo']: d=_por_cima(S,g,d,q['miudo'])
        d=_blur(d.reshape(H,W)*1.).ravel()>.5 if d.any() else d      # tira o pixel solto
        perde=lanternas[q['foco']][1] if q['foco'] is not None else np.full(H*W,q['tons']*NIVEL) if q['alvo'] is None else tom-q['alvo']; des[d]=np.maximum(des[d],perde[d])
    return des
def duplas(p):
    """Os nomes de quem tem a sombra comum e a projetada ao mesmo tempo."""
    import atuacao_ as A; R=[]
    for q in getattr(p,'sombras',()):
        if isinstance(q.get('de'),str):
            a=A._ator(p,q['de']); s=getattr(a,'sombra',False)
            if (any(k[1] for k in s) if isinstance(s,list) else s) and a.nome not in R: R.append(a.nome)
    return R
