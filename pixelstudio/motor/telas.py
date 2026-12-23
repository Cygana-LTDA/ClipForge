"""O que aparece nas telas (notebook, monitor, celular, tela de reunião). Uma tela é escolhida no estado da peça:
estado={'notebook': dict(tela='erro')} ou dict(tela='barra', v=.4). Para criar outra: @tela('nome') numa função f(t, v), com t de Quadro."""
import numpy as np
TELAS={}; SEM_LEITURA={'off','ligada'}      # telas que são só cenário: a legenda pode passar por cima
def tela(nome):
    def d(f): TELAS[nome]=f; return f
    return d
class Quadro:
    """O miolo da tela em pixels: larg x alt, com ret, ponto e desenho em (coluna, linha) a partir do canto de cima à esquerda."""
    def __init__(s,q,f,b):
        s.q=q; m=f&q.ret(b,b,q.w-b,q.h-b); s.m=m; a=np.median(q.fu[m]) if m.any() else .01; c=np.median(q.fv[m]) if m.any() else .01; W,H=q.w if np.isscalar(q.w) else q.w[0],q.h if np.isscalar(q.h) else q.h[0]
        W=float(np.max(q.w[m])) if m.any() else 1; H=float(np.max(q.h[m])) if m.any() else 1
        s.larg=max(4,int(round((W-2*b)/a))); s.alt=max(4,int(round((H-2*b)/c))); s.c=np.floor((q.u-b)/(W-2*b)*s.larg); s.l=np.floor((H-b-q.v)/(H-2*b)*s.alt)
    def pinta(s,m,cor): m=m&s.m; s.q.pinta(m,soma=.013*(cor[1]+1),cor=cor)
    def fundo(s,cor): s.pinta(s.m,cor)
    def escreve(s,texto,x,y,cor,tam='p'):
        """Texto em pixels da tela, com o canto de cima à esquerda em (x, y). A legenda automática passa a ver esta letra."""
        import fonte; m=fonte.escreve(texto,tam); l,k=(s.l-y).astype(int),(s.c-x).astype(int); g=(l>=0)&(l<m.shape[0])&(k>=0)&(k<m.shape[1])&s.m; g[g]=m[l[g],k[g]]; s.pinta(g,cor); s.q.ocupa(g,texto)
    def ret(s,x,y,w,h,cor): s.pinta((s.c>=x)&(s.c<x+w)&(s.l>=y)&(s.l<y+h),cor)
    def desenho(s,x,y,linhas,cores):
        for j,l in enumerate(linhas.strip('\n').split('\n')):
            for i,c in enumerate(l):
                if c in cores: s.pinta((s.c==x+i)&(s.l==y+j),cores[c])
    def centro(s,linhas,cores,dy=0):
        L=linhas.strip('\n').split('\n'); n=max(1,int(min(s.larg*.45/max(map(len,L)),s.alt*.5/len(L)))); L=[''.join(c*n for c in l) for l in L for _ in range(n)]; linhas='\n'.join(L); s.desenho((s.larg-max(map(len,L)))//2,(s.alt-len(L))//2+dy,linhas,cores)
def pinta_tela(q,f,nome,v=0.,borda=.02):
    t=Quadro(q,f,borda)
    if t.m.any(): TELAS[nome](t,v); nome in SEM_LEITURA or q.ocupa(t.m,f'tela {nome}')
P=('preto',0); B=('papel',5); C=('papel',3); V=('vermelho',3); A=('ardosia',2)
@tela('off')
def _(t,v): t.fundo(('preto',1)); t.pinta(np.abs(t.c-t.l*.6-t.larg*.45)<1.5,('preto',2))
@tela('ligada')
def _(t,v):
    t.fundo(('ardosia',1)); t.ret(0,0,t.larg,2,('ardosia',3))
    for i in range(4): t.ret(2,4+i*3,int((t.larg-4)*(.9,.6,.75,.45)[i]),1,('papel',3) if i%2 else ('azul',4))
@tela('codigo')
def _(t,v):
    t.fundo(('preto',1)); n=int(v*8)
    for i in range((t.alt-2)//2): t.ret(2+(i+n)%3*2,1+i*2,int((t.larg-8)*(.7,.4,.55,.25,.8)[(i+n)%5]),1,(('verde',5),('papel',3),('azul',5),('vermelho',4))[(i+n)%4])
@tela('erro')
def _(t,v): t.fundo(('vermelho',1)); t.centro('x...x\n.x.x.\n..x..\n.x.x.\nx...x',{'x':('papel',5)},-1 if t.alt>9 else 0); t.ret(t.larg//5,t.alt-3,t.larg-2*(t.larg//5),1,('vermelho',4))
@tela('azul')
def _(t,v):
    t.fundo(('azul',3)); t.desenho(2,2,'x..xx\n...x.\nx..xx' if t.alt>9 else 'x.x',{'x':B})
    for i in range(3): t.ret(2,7+i*2,int((t.larg-4)*(.9,.7,.4)[i]),1,('azul',5))
@tela('certo')
def _(t,v): t.fundo(('verde',2)); t.centro('......x\n.....xx\nx...xx.\nxx.xx..\n.xxx...\n..x....',{'x':B})
@tela('barra')
def _(t,v):
    t.fundo(('ardosia',1)); w=t.larg-6; y=t.alt//2; t.ret(3,y,w,3,('metal',1)); t.ret(3,y,int(round(w*min(max(v,0),1))),3,('vermelho',4)); t.ret(3,y-3,w//2,1,C)
@tela('alerta')
def _(t,v): t.fundo(('preto',1)); t.centro('....a....\n...aaa...\n...aka...\n..aakaa..\n..aakaa..\n.aaaaaaa.\n.aaakaaa.\naaaaaaaaa',{'a':('luz',1),'k':P})
@tela('chamada')
def _(t,v):
    t.fundo(('ardosia',1)); t.centro('..sss..\n..sss..\n..sss..\n.......\n.ccccc.\nccccccc',{'s':('madeira',5),'c':('azul',4)},-1); t.ret(t.larg//2-3,t.alt-3,2,2,V); t.ret(t.larg//2+1,t.alt-3,2,2,('verde',4))
@tela('grafico')
def _(t,v):
    t.fundo(('ardosia',1)); n=max(3,(t.larg-4)//4)
    for i in range(n): h=int((t.alt-4)*(.25+.7*(i/(n-1))**1.5*min(1,v if v else 1))); t.ret(2+i*4,t.alt-2-h,3,h,V if i==n-1 else ('papel',3))
@tela('mensagens')
def _(t,v):
    t.fundo(('ardosia',1)); n=int(v) if v>=1 else 3
    for i in range(min(n,(t.alt-1)//3)): e=i%2; t.ret(t.larg//3 if e else 1,1+i*3,t.larg*2//3-1,2,('verde',3) if e else ('papel',4))
