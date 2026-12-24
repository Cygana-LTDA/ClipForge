"""Desenhos de tela inteira ou quase, para Sobre(...): celular na mão com conversa, folha legível, recado e tela cheia."""
import numpy as np
import fonte,formato
from efeitos import C
from cartelas import _cola,_ret,_tela,linhas
ALTO=236      # na tela deitada, a cartela mais alta que ainda deixa margem em cima e embaixo
FICHAS=[
 {'id': 'cartela_celular', 'resumo': 'conversa de celular em tela cheia, digitando', 'canal': 'livre', 'exemplo': {'chama': [[[0, 'ele', 'Chegou?'], [0, 'eu', 'Agora!']]]}, 'codigo': 'celular'},
 {'id': 'cartela_papel', 'resumo': 'folha de papel com título, texto e carimbo', 'canal': 'livre', 'exemplo': {'chama': ['AVISO', 'Loja fechada|- volta às 14h|+ caixa aberto']}, 'codigo': 'papel'},
 {'id': 'cartela_recado', 'resumo': 'bilhete colado', 'canal': 'livre', 'exemplo': {'chama': ['VOLTO JÁ']}, 'codigo': 'recado'},
 {'id': 'cartela_tela_cheia', 'resumo': 'uma das telas de computador, grande', 'canal': 'livre', 'exemplo': {'chama': ['erro']}, 'codigo': 'tela_cheia'},
]

def celular(mensagens,titulo='Conversa',cor='#DA4A61',w=formato.escolhe(128,392),h=formato.escolhe(196,216),mao=True,digita=.6,capa='#20222B',pele=('#6E3F31','#A4674A','#C98A62')):
    """Celular em close com conversa. mensagens = [(segundo, 'eu'|'ele', texto)]: 'eu' à direita, na cor dada. Antes de cada mensagem de
    'ele' aparecem os três pontinhos por `digita` segundos. A conversa rola sozinha. O celular chega de baixo em 0,3 s.
    Na tela deitada o aparelho também está deitado, seguro pelos dois lados."""
    if formato.HORIZONTAL: return _celular_deitado(mensagens,titulo,cor,w,h,mao,digita,capa,pele)
    def f(t):
        i,m=_tela(w+24,h+8); x=12; _ret(i,m,x,0,x+w,h,capa,7); _ret(i,m,x+4,7,x+w-4,h-7,'#EFE7CB',3); _ret(i,m,x+4,7,x+w-4,24,cor,3); _ret(i,m,x+4,20,x+w-4,24,cor)
        _ret(i,m,x+8,10,x+18,20,'#F6F0E0',4); _cola(i,fonte.escreve(titulo),x+23,9,'#FFFFFF'); _ret(i,m,x+w//2-8,3,x+w//2+8,5,'#4A4C57')
        B=[]
        for a,q,s in mensagens:
            if t>=a: L=linhas(s,w-44); B.append((q,L,len(L)*11+8,min(1,(t-a+.09)/.17)))
            elif q!='eu' and t>=a-digita: B.append((q,None,14,1.)); break
            else: break
        tot=sum(b[2]+5 for b in B); y=30 if tot<h-42 else h-12-tot; corpo=i[25:h-8].copy()
        for q,L,a,e in B:
            la=20 if L is None else max(fonte.largura(l) for l in L)+10; x1=x+w-9 if q=='eu' else x+9+la; x0=x1-la; g=np.zeros_like(m); _ret(i,g,x0,y,x1,y+int(a*e),cor if q=='eu' else '#FFFFFF',3)
            if L is None: k=int(t*4)%3; [_ret(i,g,x0+4+j*5,y+6-(j==k),x0+6+j*5,y+8-(j==k),'#5C5B60') for j in range(3)]
            elif e>=1: [_cola(i,fonte.escreve(l),x0+5,y+3+j*11-2,'#FFFFFF' if q=='eu' else '#17161D') for j,l in enumerate(L)]
            y+=a+5
        topo=i[:25].copy()
        _ret(i,m,x+4,7,x+w-4,24,cor,3); _ret(i,m,x+4,20,x+w-4,24,cor); _ret(i,m,x+8,10,x+18,20,'#F6F0E0',4); _cola(i,fonte.escreve(titulo),x+23,9,'#FFFFFF'); _ret(i,m,x,0,x+w,7,capa); _ret(i,m,x,h-7,x+w,h,capa); m[:]=False; g=np.zeros_like(m); j=i.copy(); _ret(j,g,x,0,x+w,h,capa,7); m|=g; i[24:25,x+4:x+w-4]=C('#CEC3B2')
        if mao:      # dedos nas bordas, na frente do aparelho
            for k in range(3): _ret(i,m,x-7,h-92+k*21,x+7,h-77+k*21,pele[1],5); _ret(i,m,x-5,h-91+k*21,x+5,h-87+k*21,pele[2],2)
            _ret(i,m,x+w-9,h-104,x+w+8,h-62,pele[1],7); _ret(i,m,x+w-6,h-102,x+w+3,h-84,pele[2],4)
        d=int(round(60*max(0,1-t/.3)**2)); 
        if d: i=np.concatenate([np.zeros((d,i.shape[1],3),np.float32),i]); m=np.concatenate([np.zeros((d,m.shape[1]),bool),m])
        return i,m
    return f
def _celular_deitado(mensagens,titulo,cor,w,h,mao,digita,capa,pele):
    X=16; a0,a1=X+18,X+w-18; topo=34; cabe=h-topo-16; larg=min(w-120,280); L_=[linhas(s,larg,'g') for *_,s in mensagens]
    for (_,_,s),L in zip(mensagens,L_):
        if len(L)*20+10>cabe or max(map(lambda l:fonte.largura(l,'g'),L),default=0)>larg: raise ValueError(f'celular: a mensagem {s[:40]!r} não cabe na tela do aparelho; divida em duas')
    if fonte.largura(titulo,'g')>w-90: raise ValueError(f'celular: o título {titulo!r} não cabe; encurte')
    def f(t):
        i,m=_tela(w+2*X,h+8); B=[]; _ret(i,m,X,0,X+w,h,capa,16); _ret(i,m,a0,6,a1,h-6,'#EFE7CB',4)
        for (a,q,s),L in zip(mensagens,L_):
            if t>=a: B.append((q,L,len(L)*20+10,min(1,(t-a+.09)/.17)))
            elif q!='eu' and t>=a-digita: B.append((q,None,24,1.)); break
            else: break
        tot=sum(b[2]+7 for b in B)-7; y=topo+8 if tot<=cabe else h-8-tot
        for q,L,a,e in B:
            la=38 if L is None else max(fonte.largura(l,'g') for l in L)+20; x1=a1-14 if q=='eu' else a0+14+la; x0=x1-la; g=np.zeros_like(m); _ret(i,g,x0,y,x1,y+int(a*e),cor if q=='eu' else '#FFFFFF',5)
            if L is None: k=int(t*4)%3; [_ret(i,g,x0+8+j*8,y+11-2*(j==k),x0+12+j*8,y+15-2*(j==k),'#5C5B60') for j in range(3)]
            elif e>=1: [_cola(i,fonte.escreve(l,'g'),x0+10,y+7+j*20-6,'#FFFFFF' if q=='eu' else '#17161D') for j,l in enumerate(L)]
            y+=a+7
        # o cabeçalho e a moldura por cima do que rolou
        g=np.zeros_like(m); _ret(i,g,X,0,X+w,6,capa); _ret(i,g,a0,6,a1,topo-2,cor,4); _ret(i,g,a0,topo-8,a1,topo-2,cor); _ret(i,g,a0,topo-2,a1,topo-1,'#CEC3B2'); _ret(i,g,a0+10,9,a0+30,29,'#F6F0E0',9); _cola(i,fonte.escreve(titulo,'g'),a0+38,6,'#FFFFFF')
        m[:]=False; _ret(np.zeros_like(i),m,X,0,X+w,h,capa,16); i[~m]=0; _ret(i,g,X+7,h//2-3,X+13,h//2+3,'#4A4C57',3); _ret(i,g,X+w-10,h//2-22,X+w-8,h//2+22,'#4A4C57')
        if mao:      # os dois polegares por cima da moldura, vindos da palma, que fica atrás e fora do aparelho
            yy,xx=np.mgrid[0:m.shape[0],0:m.shape[1]]; xx=np.minimum(xx,m.shape[1]-1-xx); d=lambda x,y,r:np.hypot(xx-x,yy-y)<r; U=np.linspace(0,1,24); Q=[(4+(X+8)*u**1.6,h-34-46*u,11.5-3*u) for u in U]
            for folga,c in ((0,pele[0]),(1.4,pele[1])): k=np.any([d(x,y,r-folga) for x,y,r in Q],0); i[k]=C(c); m|=k
            k=np.any([d(x-1.5,y-2.5,r*.36) for x,y,r in Q[9:]],0)&m; i[k]=C(pele[2])
        d=int(round(60*max(0,1-t/.3)**2))
        if d: i=np.concatenate([np.zeros((d,i.shape[1],3),np.float32),i]); m=np.concatenate([np.zeros((d,m.shape[1]),bool),m])
        return i,m
    return f
def papel(titulo,corpo,w=formato.escolhe(132,None),h=None,cor='#C9303A',carimbo=None,carimba=1.2,item_a_item=0.,tinta='#26232B',fundo='#F6F0E0'):
    """Folha grande legível (cartão, orçamento, bilhete). corpo com | entre as linhas; '- ' no começo vira caixinha, '+ ' caixinha marcada.
    item_a_item=segundos entre linhas; carimbo='APROVADO' bate no segundo `carimba`.
    Na tela deitada, a lista que não cabe numa coluna vai para duas."""
    if formato.HORIZONTAL: return _papel_deitado(titulo,corpo,w,h,cor,carimbo,carimba,item_a_item,tinta,fundo)
    L=[]
    for par in corpo.split('|'):
        k=par[:2] if par[:2] in ('- ','+ ') else ''; r=linhas(par[len(k):],w-20-(11 if k else 0)) or ['']; L+=[(k if j==0 else ('  ' if k else ''),l) for j,l in enumerate(r)]
    T=linhas(titulo,w-16,'p'); hh=h or 22+len(T)*13+len(L)*13+(44 if carimbo else 10)
    def f(t):
        i,m=_tela(w+4,hh+4); _ret(i,m,3,3,w+3,hh+3,'#4A3C40'); _ret(i,m,0,0,w,hh,fundo); _ret(i,m,0,0,w,4,cor); _ret(i,m,w-2,4,w,hh,'#D8C7A2'); _ret(i,m,0,hh-2,w,hh,'#D8C7A2'); y=9
        for l in T: _cola(i,fonte.escreve(l,'p',True),8,y,cor); y+=13
        _ret(i,m,8,y+1,w-10,y+2,'#B9A48A'); y+=6
        for j,(k,l) in enumerate(L):
            if item_a_item and t<j*item_a_item: break
            if k in('- ','+ '):
                _ret(i,m,9,y+3,16,y+10,tinta); _ret(i,m,10,y+4,15,y+9,fundo)
                if k=='+ ': [_ret(i,m,10+a,y+b,12+a,y+b+2,cor) for a,b in ((0,6),(1,7),(2,6),(3,5),(4,4),(5,3))]
            _cola(i,fonte.escreve(l),9+(11 if k else 0),y,tinta); y+=13
        if carimbo and t>=carimba:
            q=fonte.escreve(carimbo,'g',True); a,b=q.shape; e=t-carimba; x=w//2-b//2; yy=hh-34; g=np.zeros_like(m); j=i.copy(); _ret(i,g,x-6,yy-3,x+b+6,yy+a+3,cor,3); _ret(i,g,x-4,yy-1,x+b+4,yy+a+1,fundo,2); _cola(i,q,x,yy,cor)
            if e<1/12: i[g]=C(cor)
        return i,m
    return f
def _papel_deitado(titulo,corpo,w,h,cor,carimbo,carimba,item_a_item,tinta,fundo):
    selo=fonte.escreve(carimbo,'g',True) if carimbo else np.zeros((24,0),bool)
    def arruma(w,col):
        """(linhas do título, [(marca, texto, coluna, linha)], altura) da folha com essa largura e tantas colunas."""
        vao=20; lc=(w-32-vao*(col-1))//col; P=titulo.split(); T=[' '.join(P[k] for k in l) for l in fonte.quebra(titulo,w-32,'g',True)]; par=[]
        for s in corpo.split('|'): k=s[:2] if s[:2] in ('- ','+ ') else ''; r=linhas(s[len(k):],lc-(20 if k else 0),'g') or ['']; par.append([(k if j==0 else ('  ' if k else ''),l) for j,l in enumerate(r)])
        if any(fonte.largura(l,'g')+(20 if k else 0)>lc for q in par for k,l in q) or any(fonte.largura(l,'g',True)>w-32 for l in T): return None
        n=sum(map(len,par)); C=[[]]
        for q in par:      # um item nunca se parte entre as colunas
            if len(C)<col and C[-1] and len(C[-1])+len(q)/2>n/col: C.append([])
            C[-1]+=q
        y0=16+len(T)*24+8; R=[(k,l,16+c*(lc+vao),y0+j*24) for c,q in enumerate(C) for j,(k,l) in enumerate(q)]; hh=y0+max(map(len,C))*24+8
        if carimbo:      # no canto de baixo, à direita; a folha só cresce se houver letra ali
            baixo=max([y+22 for k,l,x,y in R if x+(20 if k else 0)+fonte.largura(l,'g')>w-selo.shape[1]-40],default=y0); hh=max(hh,baixo+46)
        return T,R,max(hh,h or w*2//5)
    op=[(q,w,c) for w,c in ([(w,1),(w,2)] if w else [(300,1),(424,1),(424,2)]) for q in [arruma(w,c)] if q and q[2]<=ALTO]
    if not op: raise ValueError(f'papel: {titulo!r} não cabe na tela horizontal, nem em duas colunas; encurte ou divida em duas folhas')
    (T,R,hh),w,_=op[0]
    def f(t):
        i,m=_tela(w+4,hh+4); _ret(i,m,3,3,w+3,hh+3,'#4A3C40'); _ret(i,m,0,0,w,hh,fundo); _ret(i,m,0,0,w,6,cor); _ret(i,m,w-2,6,w,hh,'#D8C7A2'); _ret(i,m,0,hh-2,w,hh,'#D8C7A2')
        for j,l in enumerate(T): _cola(i,fonte.escreve(l,'g',True),16,10+j*24,cor)
        _ret(i,m,16,14+len(T)*24,w-16,16+len(T)*24,'#B9A48A')
        for j,(k,l,x,y) in enumerate(R):
            if item_a_item and t<j*item_a_item: break
            if k in('- ','+ '):
                _ret(i,m,x,y+1,x+14,y+15,tinta); _ret(i,m,x+2,y+3,x+12,y+13,fundo)
                if k=='+ ': [_ret(i,m,x+2+a*2,y+1+b*2,x+5+a*2,y+4+b*2,cor) for a,b in ((0,3),(1,4),(2,3),(3,2),(4,1),(5,0))]
            _cola(i,fonte.escreve(l,'g'),x+(20 if k else 0),y-5,tinta)
        if carimbo and t>=carimba:
            a,b=selo.shape; x,y=w-b-24,hh-38; g=np.zeros_like(m); _ret(i,g,x-10,y-4,x+b+10,y+a+4,cor,5); _ret(i,g,x-7,y-1,x+b+7,y+a+1,fundo,3); _cola(i,selo,x,y,cor)
            if t-carimba<1/12: i[g]=C(cor)
        return i,m
    return f
def recado(texto,w=formato.escolhe(70,150),cor='#F8CF72'):
    """Bilhete adesivo."""
    if formato.HORIZONTAL:
        L=linhas(texto,w-24,'g'); h=max(w-40,len(L)*22+30)
        if h>ALTO or max(fonte.largura(l,'g') for l in L)>w-12: raise ValueError(f'recado: {texto!r} não cabe num bilhete de {w} pixels; encurte ou diga w= maior')
        i,m=_tela(w+3,h+3); _ret(i,m,3,3,w+3,h+3,'#4A3C40'); _ret(i,m,0,0,w,h,cor); _ret(i,m,0,0,w,9,'#E6A53A'); y=9+(h-9-len(L)*22)//2; [_cola(i,fonte.escreve(l,'g'),(w-fonte.largura(l,'g'))//2,y+j*22-2,'#26232B') for j,l in enumerate(L)]; return i,m
    L=linhas(texto,w-10); h=max(w-14,len(L)*12+14); i,m=_tela(w+2,h+2); _ret(i,m,2,2,w+2,h+2,'#4A3C40'); _ret(i,m,0,0,w,h,cor); _ret(i,m,0,0,w,5,'#E6A53A'); [_cola(i,fonte.escreve(l),(w-fonte.largura(l))//2,8+j*12,'#26232B') for j,l in enumerate(L)]; return i,m
def tela_cheia(nome,v=0.,w=formato.escolhe(172,392),h=formato.escolhe(120,220)):
    """Uma tela de telas.py em close, com moldura de monitor. v pode ser f(t).
    Na tela deitada cada pixel dela vale 2x2: o arranjo é o mesmo da tela em pé e a letra sai do tamanho das outras."""
    import motor,telas
    from moveis import rampas
    k=formato.escolhe(1,2); w,h=w//k,h//k
    def f(t):
        x,y=formato.CX,formato.CY; S=motor.Sala(cx=x,horiz=y); rampas(); W_,H_=w/100,h/100
        S.caixa(0,-H_/2,0,W_,H_,.05,'preto',tex=lambda q:(q.pinta(q.face=='frente',cor=('preto',2)),telas.pinta_tela(q,q.face=='frente',nome,v(t) if callable(v) else v,.05)))
        g=S.render(cam=motor.Camera(0,0,-1.,0,0,100.,x,y),estavel=True); return g[y-h//2:y-h//2+h,x-w//2:x-w//2+w].repeat(k,0).repeat(k,1),np.ones((h*k,w*k),bool)
    return f
