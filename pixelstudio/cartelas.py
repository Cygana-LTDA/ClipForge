"""Desenhos de tela inteira ou quase, para Sobre(...): celular na mão com conversa, folha legível, recado, mapa de luzes. Cada função
devolve f(t) -> (img, m), com t em segundos do plano, e aceita tempos em segundos."""
import numpy as np, fonte, efeitos
from efeitos import C,cola,PRETO
def _tela(w,h): return np.zeros((h,w,3),np.float32),np.zeros((h,w),bool)
def _ret(i,m,x0,y0,x1,y1,cor,r=0):
    h,w=m.shape; yy,xx=np.mgrid[0:h,0:w]; k=(xx>=x0)&(xx<x1)&(yy>=y0)&(yy<y1)
    if r: qx=np.maximum(np.maximum(x0+r-xx,xx-(x1-1-r)),0); qy=np.maximum(np.maximum(y0+r-yy,yy-(y1-1-r)),0); k&=np.hypot(qx,qy)<=r+.3
    i[k]=C(cor) if isinstance(cor,str) else cor; m|=k
def _cola(i,q,x,y,cor):
    h,w=q.shape; H,W=i.shape[:2]; a,b,c,d=max(y,0),min(y+h,H),max(x,0),min(x+w,W)
    if a<b and c<d: i[a:b,c:d][q[a-y:b-y,c-x:d-x]]=C(cor) if isinstance(cor,str) else cor
def linhas(s,larg,tam='p'):
    r=[]
    for par in s.split('|'): r+=[' '.join(par.split()[k] for k in l) for l in fonte.quebra(par,larg,tam)] if par.strip() else ['']
    return r
def celular(mensagens,titulo='Conversa',cor='#DA4A61',w=128,h=196,mao=True,digita=.6,capa='#20222B',pele=('#6E3F31','#A4674A','#C98A62')):
    """Celular em close com conversa. mensagens = [(segundo, 'eu'|'ele', texto)]: 'eu' à direita, na cor dada. Antes de cada mensagem de
    'ele' aparecem os três pontinhos por `digita` segundos. A conversa rola sozinha. O celular chega de baixo em 0,3 s."""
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
def papel(titulo,corpo,w=132,h=None,cor='#C9303A',carimbo=None,carimba=1.2,item_a_item=0.,tinta='#26232B',fundo='#F6F0E0'):
    """Folha grande legível (cartão, orçamento, bilhete). corpo com | entre as linhas; '- ' no começo vira caixinha, '+ ' caixinha marcada.
    item_a_item=segundos entre linhas; carimbo='APROVADO' bate no segundo `carimba`."""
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
def recado(texto,w=70,cor='#F8CF72'):
    """Bilhete adesivo."""
    L=linhas(texto,w-10); h=max(w-14,len(L)*12+14); i,m=_tela(w+2,h+2); _ret(i,m,2,2,w+2,h+2,'#4A3C40'); _ret(i,m,0,0,w,h,cor); _ret(i,m,0,0,w,5,'#E6A53A'); [_cola(i,fonte.escreve(l),(w-fonte.largura(l))//2,8+j*12,'#26232B') for j,l in enumerate(L)]; return i,m
def tela_cheia(nome,v=0.,w=172,h=120):
    """Uma tela de telas.py em close, com moldura de monitor. v pode ser f(t)."""
    import motor,telas
    from moveis import rampas
    def f(t):
        S=motor.Sala(cx=90,horiz=160); rampas(); W_,H_=w/100,h/100
        S.caixa(0,-H_/2,0,W_,H_,.05,'preto',tex=lambda q:(q.pinta(q.face=='frente',cor=('preto',2)),telas.pinta_tela(q,q.face=='frente',nome,v(t) if callable(v) else v,.05)))
        g=S.render(cam=motor.Camera(0,0,-1.,0,0,100.,90,160),estavel=True); return g[160-h//2:160-h//2+h,90-w//2:90-w//2+w],np.ones((h,w),bool)
    return f
