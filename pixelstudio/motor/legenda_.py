"""A legenda: como a fala se divide em telas, em que linha da tela ela fica e a chamada do desenho, que é de motor/efeitos.py.
A linha é a que o vídeo escreveu ou a que menos cobre rosto, mão e o que já está escrito (`legenda='auto'`; na tela deitada, também quando ninguém disse)."""
import numpy as np, formato, fonte, efeitos, caixas
from motor import H
from atuacao_ import onde_estao
from movimento_ import valor
# as telas de uma fala ---------------------------------------------------------------------------------------------------
def paginas(F):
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
def _pagina(F,u):
    """(página da fala no segundo u, índice da palavra atual)."""
    atual=max([i for i,(a,b) in enumerate(F.palavras) if a<=u+.04] or [0]); return next(q for q in paginas(F) if any(atual in l for l in q)),atual
# história sem voz ---------------------------------------------------------------------------------------------------------
LE=17      # letras por segundo que um adulto lê com folga numa legenda
def _pagina_muda(F,u):
    """(página, nenhuma palavra atual): sem voz não há ritmo a seguir, e cada tela fica o tempo proporcional ao que tem para ler."""
    P=F.texto.split(); L=paginas(F); n=[sum(len(P[i])+1 for l in q for i in l) for q in L]; q=max(0.,u)/F.dur*sum(n)
    for pg,k in zip(L,n):
        if q<k: return pg,-1
        q-=k
    return L[-1],-1
def nome_de(k,F):
    """O nome escrito em cima da legenda nesta fala. legenda=dict(nome='ANA') vale para o plano inteiro; nome=True escreve o de quem fala, e nome={'moradora': 'ANA', 'narrador': None}
    diz como escrever cada um (None = sem nome). Com muda=True, o nome vem sem pedir."""
    n=k.get('nome',True if k.get('muda') else None)
    if isinstance(n,dict): n=n.get(F.quem,True)
    return (F.quem.replace('_',' ').upper() or None) if n is True else n or None
def corrida(p):
    """[(fala, segundos, letras)] do plano mudo que ninguém lê a tempo."""
    k=p.legenda if isinstance(p.legenda,dict) else {}; return [(F.id,tb-ta,len(F.texto)) for F,ta,tb,_ in p.trechos if k.get('muda') and ta<=0 and tb>=F.dur-1e-6 and len(F.texto)/max(tb-ta,.01)>LE]
def _caixas_da_fala(p,passo=.25):
    """[(segundo do plano, caixa da legenda se ela começasse na linha 0, linhas dela)] a cada `passo` segundos de fala."""
    k=p.legenda if isinstance(p.legenda,dict) else {}
    for F,ta,tb,ini in p.trechos:
        P=F.texto.split()
        for u in np.linspace(ta,tb-1e-3,max(2,int(np.ceil((tb-ta)/passo))+1)): pg=(_pagina_muda if k.get('muda') else _pagina)(F,u)[0]; yield ini+u-ta,efeitos.caixa_legenda([[P[i] for i in l] for l in pg],int(k.get('x',efeitos.LEG.x)),0),len(pg)
# a linha e o desenho ----------------------------------------------------------------------------------------------------
def _no_rosto(p):
    """A legenda na linha de sempre cobriria o rosto de alguém durante a fala? Olha uma vez por segundo: cada olhada desenha quem está em cena, e isto vale para todo plano com fala."""
    y=efeitos.LEG.y; return any(f and caixas.toca((x0,y0+y,x1,y1+y),f) for t,(x0,y0,x1,y1),_ in _caixas_da_fala(p,1.) for _,f,_ in caixas.na_tela(onde_estao(p,t),p.divisao))
class Legendas:
    """As legendas de um vídeo. `planos` são os dele, porque em empate a linha é a do plano anterior; `letreiros` diz o que já está escrito; `linhas` é a memória do vídeo.
    `placas(p, t, info)`, que os métodos recebem, dá as caixas do que se lê nas peças da sala: quem monta a geometria é o vídeo, e aqui só se pergunta em poucos instantes.
    `linha(p, t)`, também recebida, é o `linha_legenda` do vídeo: um vídeo pode ter o seu, e é ele que vale no desenho e na linha do plano anterior."""
    def __init__(s,planos,letreiros,linhas): s.planos,s.letreiros,s._linhas=planos,letreiros,linhas
    def linha(s,p,t,placas,linha):
        """A linha da tela em que a legenda começa no instante t (efeitos.LEG.y se o plano não disser)."""
        y=valor(p.legenda.get('y',formato.escolhe(188,None)),t,p) if isinstance(p.legenda,dict) else formato.escolhe(188,None)
        if y is None:      # deitada: a área de legenda do formato, a não ser que ali esteja o rosto de alguém
            if ('area',p.i) not in s._linhas: s._linhas['area',p.i]=s._linha_livre(p,placas) if _no_rosto(p) else efeitos.LEG.y
            return s._linhas['area',p.i]
        if not isinstance(y,str): return y
        if y!='auto': raise ValueError(f"legenda y={y!r}: use um número ou 'auto'")
        if p.i not in s._linhas: s._linhas[p.i]=s._linha_livre(p,placas,linha)
        return s._linhas[p.i]
    def _linha_livre(s,p,placas,linha=None):
        """A linha em que a legenda menos cobre rosto, mão e letra durante o plano inteiro. É uma só: legenda que muda de lugar no meio da fala é pior de ler.
        Se a linha do plano anterior, que só se olha com `linha`, cobre tão pouco quanto a melhor, fica ela. Fica dentro da área de texto (na vertical, entre as linhas 26 e 265, onde a rede não põe botões)."""
        k=p.legenda if isinstance(p.legenda,dict) else {}; G=efeitos.LEG; A=list(_caixas_da_fala(p)); C=[]; lidas=[]; nome=G.nome if k.get('nome') or k.get('muda') else 0; topo=G.area.y0+G.cima+nome
        for t,(x0,_,x1,_),n in A:
            info=onde_estao(p,t); N=caixas.na_tela(info,p.divisao); lidas=placas(p,t,info) if len(A)<4 or len(C)%max(1,len(A)//3)==0 else lidas; C.append((x0,x1,n,[f for _,f,_ in N if f],[m for *_,M in N for m in M],s.letreiros.escrito(p,t,info)+lidas))
        def cobre(y):
            L=[]
            for x0,x1,n,R,M,T in C:
                q=(x0-1,y-G.cima-1-nome,x1+1,y+G.alto+G.baixo+1+(n-1)*G.passo); L.append(sum(4*caixas.toca(q,r)+20*caixas.parte(q,r)+caixas.toca((q[0],q[1]-6,q[2],q[3]+4),r) for r in R)+sum(3*caixas.parte(q,m)+.8*caixas.toca(q,m) for m in M)+sum(8*caixas.parte(b,q) for b in T))
            return float(max(L)+np.mean(L))
        if not C: return G.y
        Y={y:cobre(y) for y in range(topo,G.area.y1-G.alto-G.baixo+1-G.passo*(max(n for _,_,n,*_ in C)-1))}; antes=s._linha_antes(p,linha) if linha else None
        if antes in Y and Y[antes]<=min(Y.values())+1e-6: return antes
        return min(Y,key=lambda y:Y[y]+abs(y-G.y)*.004+(.3 if y<formato.escolhe(150,H//2) else 0))      # sem plano anterior que sirva: perto da linha de sempre, e embaixo antes de em cima
    def _linha_antes(s,p,linha):
        """A linha em que acabou a legenda do último plano com fala antes deste; None se não houver."""
        q=next((q for q in reversed(s.planos[:p.i]) if q.trechos and q.legenda is not False),None); return None if q is None else int(round(linha(q,q.dur)))
    def desenha(s,img,p,t,cores,linha):
        """(a imagem com a legenda do segundo t do plano, a caixa que ela ocupou), ou (a mesma imagem, None) se não há o que escrever."""
        if p.legenda is False: return img,None
        caixa=None
        k=p.legenda if isinstance(p.legenda,dict) else {}
        at=p.falando(t) or [(F,tb-1e-3) for F,ta,tb,ini in p.trechos if 0<=t-(ini+tb-ta)<.18 and tb>=F.dur-1e-6][-1:]
        for F,u in at[:1]:
            P=F.texto.split(); pg,atual=(_pagina_muda if k.get('muda') else _pagina)(F,u); img=img.copy(); y=linha(p,t); x0=k.get('x',efeitos.LEG.x)
            caixa=efeitos.legenda(img,[[P[i] for i in l] for l in pg],[[i==atual for i in l] for l in pg],int(x0),int(y),cores,nome_de(k,F))
        return img,caixa
