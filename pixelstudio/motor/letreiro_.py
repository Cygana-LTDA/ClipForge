"""O que se escreve ou se cola na tela por cima da cena, menos a legenda: Texto, Balao e Sobre. Onde cada um fica, o que não cabe e a chamada do desenho,
que é de motor/efeitos.py. A legenda (legenda_.py) pergunta aqui o que já está escrito, para desviar; este arquivo não sabe dela, só da área que o formato lhe reserva."""
import numpy as np, formato, fonte, efeitos, caixas
from motor import W,H
from movimento_ import QPS,valor,_andado,_na_grade
from atuacao_ import onde_estao
# o arranjo da tela deitada: onde fica o que o vídeo não disse. Na tela em pé estes valores nunca são None ---------------------------
def _onde_texto(p,x,t):
    """(x, y, larg) do Texto no instante t. A largura sai de onde ele fica no meio do tempo dele: texto que atravessa a tela não muda de linha no caminho."""
    X,Y,larg=_na_grade(x.x,valor(x.x,t,p)),_na_grade(x.y,valor(x.y,t,p)),x.larg
    if None not in (X,Y,larg): return X,Y,larg
    a,z=p.quando(x.ini),p.dur if x.fim is None else p.quando(x.fim); A=caixas._pedaco(p,t,10); m=valor(x.x,(a+z)/2,p); m=A.cx if m is None else m; f=2*efeitos.MEDIDA[x.tam].lado if x.fundo is not None else 0
    if larg is None: larg=int(max(min(400,A.larg-f,2*min(m-A.x0,A.x1-m)-f),100))
    if Y is None: Y=A.y0+6+efeitos.tamanho_texto(x.texto,x.tam,x.negrito,larg)[1]/2
    return A.cx if X is None else X,Y,larg
def _curto(s): return repr(s if len(s)<=40 else s[:37]+'...')
def _cabe(p):
    """Recusa, antes de desenhar, a letra que não cabe na tela deitada: encolher para caber daria uma letra que ninguém lê no celular."""
    n=f'plano {p.i+1}' if getattr(p,'i',None) is not None else 'este plano'; R=[]
    if p.legenda is not False: R+=[f'a palavra {w!r} é mais larga que a legenda ({efeitos.LEG.cabe} pixels): divida' for F,*_ in p.trechos for w in F.texto.split() if fonte.largura(w,efeitos.LETRA['p'])>efeitos.LEG.cabe]
    for q in [p]+list(p.quadros or []):
        for x in q.textos:
            u=p.quando(x.ini); A=caixas._pedaco(q,u,10); w,h=efeitos.tamanho_texto(x.texto,x.tam,x.negrito,_onde_texto(q,x,u)[2])
            if w>A.larg or h>A.alt: R.append(f'o texto {_curto(x.texto)} ocupa {w}x{h} pixels e só há {A.larg}x{A.alt}: encurte, quebre em mais linhas com | ou use '+("tam='p'" if x.tam=='g' else 'mais de um Texto'))
        for b in q.baloes:
            A=caixas._pedaco(q,p.quando(b.ini),10); L,w,h=efeitos.medida_balao(b.texto,b.larg or min(efeitos.BALAO[-1],A.larg-20))
            if len(L)>5 or w>A.larg: R.append(f'o balão {_curto(b.texto)} dá {len(L)} linhas de {w} pixels e o limite são 5 de {A.larg}: encurte ou divida em dois balões, um depois do outro (ini=, fim=)')
    if R: raise ValueError(f'{n}, na tela horizontal: '+'; '.join(R))
def _dentro_de(A,centro,w,h):
    """A caixa w x h em volta do centro, empurrada para dentro da área."""
    x,y=min(max(centro[0]-w/2,A.x0),max(A.x1-w,A.x0)),min(max(centro[1]-h/2,A.y0),max(A.y1-h,A.y0)); return x,y,x+w,y+h
def _ponta(c,b):
    """Onde o rabicho acaba: perto da boca, do lado do balão, ou no alto da cabeça se ele está em cima dela. c = caixa do rosto; b = a do balão."""
    y=c[1]+(c[3]-c[1])*.72; return (c[2]+3,y) if b[0]>=c[2] else (c[0]-4,y) if b[2]<=c[0] else ((c[0]+c[2])/2,c[1]-3 if b[1]+b[3]<c[1]+c[3] else c[3]+3)
# o desenho --------------------------------------------------------------------------------------------------------------
def _texto(img,x,p,t,idade,entra,**k):
    if entra in ('cai','cai_livre') and hasattr(x,'curva'):
        a=p.quando(x.ini); e,u=_andado(x.curva or 'sai',t,a,a+(x.dura or .2)); k['progresso']=1. if u>=1 else e
    X,Y,larg=_onde_texto(p,x,t); efeitos.texto(img,x.texto,X,Y,x.tam,efeitos.C(x.cor),None if x.fundo is None else efeitos.C(x.fundo),idade,entra,x.negrito,larg,x.contorno,**k)
class Letreiros:
    """Os balões, os Sobre e a queda dos textos de um vídeo. `linhas` é a memória do vídeo: o lugar escolhido uma vez vale para o plano inteiro, senão o balão pularia
    de um desenho para o outro. É do vídeo e não daqui porque ele a esvazia ao montar de novo, e porque a legenda guarda nela a linha que escolheu."""
    def __init__(s,linhas): s._linhas=linhas
    def balao(s,img,b,p,t,info,idade,falta):
        if not formato.HORIZONTAL: efeitos.balao(img,b.texto,caixas._ponto(p,b.alvo,t,info),idade,falta,dx=b.dx,dy=b.dy,tipo=b.tipo,larg=b.larg); return
        c=caixas._cara(p,b.alvo,t,info)
        if c is None: return
        x0,y0,x1,y1=s._caixa_balao(p,b,t,c); efeitos.balao_deitado(img,b.texto,((x0+x1)/2,(y0+y1)/2),_ponta(c,(x0,y0,x1,y1)),idade,b.tipo,s._lugar_balao(p,b)[2])
    def _caixa_balao(s,p,b,t,c):
        """A caixa do balão no instante t. Com dx ou dy, onde o vídeo disse, contado do alto da cabeça; sem eles, o lugar escolhido. Nunca passa da margem."""
        solto,q,larg=s._lugar_balao(p,b); _,w,h=efeitos.medida_balao(b.texto,larg); x,y=(c[0]+c[2])/2,c[1]
        if b.dx is not None or b.dy is not None: q=(x+(b.dx or 0),y+(-8 if b.dy is None else b.dy)-h/2)
        elif solto: q=(x+q[0],y+q[1])
        return _dentro_de(caixas._pedaco(p,t,10),q,w,h)
    def _lugar_balao(s,p,b):
        """Onde o balão fica o tempo todo: (False, centro na tela, largura da letra), ou (True, distância até o alto da cabeça, largura) quando quem fala anda ou a câmera se mexe.
        Experimenta os dois lados do rosto e em cima dele, em quatro instantes e em cada largura de letra, e fica com o que menos cobre rosto, mão, letra, corpo e a área da
        legenda; em empate, ao lado e perto da cabeça."""
        k=('balao',id(p),id(b))
        if k in s._linhas: return s._linhas[k]
        a,z=p.quando(b.ini),p.dur if b.fim is None else p.quando(b.fim); C=[]
        for u in (.04,.35,.65,.96):
            t=min(max(a+(z-a)*u,0.),p.dur-1e-3); info=onde_estao(p,t); c=caixas._cara(p,b.alvo,t,info)
            if c is None: continue
            corpos=np.zeros((H,W),bool)
            for q in info['atores']:
                if q.get('close'): x0,y0,m=q['tela']
                else: X,Y,_=info['cam'].ve(q['p']); m=q['m']; x0,y0=int(round(X-q['ancora'][0])),int(round(Y-q['ancora'][1]))
                l0,l1,c0,c1=max(y0,0),min(y0+len(m),H),max(x0,0),min(x0+m.shape[1],W)
                if l0<l1 and c0<c1: corpos[l0:l1,c0:c1]|=m[l0-y0:l1-y0,c0-x0:c1-x0]
            N=caixas.na_tela(info); outros=s.escrito(p,t,info,baloes=False)
            for q in p.baloes[:p.baloes.index(b)]:      # quem vem antes na lista já escolheu
                i,f=p.quando(q.ini),p.dur if q.fim is None else p.quando(q.fim); d=caixas._cara(p,q.alvo,t,info) if i<=t<f else None
                if d is not None: outros.append(s._caixa_balao(p,q,t,d))
            if p.trechos and p.legenda is not False and not getattr(p,'janela',None): outros.append(tuple(formato.LEGENDA))
            C.append((c,np.pad(corpos.cumsum(0).cumsum(1),((1,0),(1,0))),[f for _,f,_ in N if f],[m for *_,M in N for m in M],outros,caixas._pedaco(p,t,10)))
        A=caixas._pedaco(p,a,10); T=[g for g in efeitos.BALAO if g+20<=A.larg]; T=[b.larg] if b.larg else [g for i,g in enumerate(T) if i==len(T)-1 or len(efeitos.medida_balao(b.texto,g)[0])<=5]; r=(False,(W/2,H/2),T[-1])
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
    def sobre(s,img,o,p,t):
        if valor(o.visivel,t,p): i,m=o.fazer(t) if callable(o.fazer) else o.fazer; q=_na_grade(o.pos,valor(o.pos,t,p)); x,y=s._meio(o,p,t) if q is None else q; efeitos.cola(img,i,m,int(round(x-m.shape[1]/2)),int(round(y-m.shape[0]/2)))
    def _meio(s,o,p,t):
        """O centro de um Sobre sem pos na tela deitada: o meio do que se vê ou, com legenda e cabendo, o meio do que sobra acima dela. Vale a altura do desenho no fim do plano, já inteiro."""
        A=caixas._pedaco(p,t,1); k=('sobre',id(o),id(p))
        if k not in s._linhas: s._linhas[k]=len((o.fazer(p.dur-1/QPS) if callable(o.fazer) else o.fazer)[1])
        acima=formato.LEGENDA.y0-A.y0; livre=p.trechos and p.legenda is not False and not getattr(p,'janela',None) and s._linhas[k]<=acima
        return A.cx,A.y0+acima/2 if livre else A.cy
    def queda(s,p,x,a):
        """De quantos pixels o texto 'cai_livre' chega sem passar por um rosto: de 40 a 8 por cima; negativo, por baixo; 0, aparece no lugar.
        O rosto que ele já cobre parado não conta: disso `confere` avisa."""
        k=('cai',id(x))
        if k not in s._linhas:
            i=np.full((H,W,3),-1.,np.float32); _texto(i,x,p,a,9.,'corta'); l,c=np.where((i>=0).any(-1)); s._linhas[k]=0
            if len(l):
                q=(c.min()-1,l.min()-1,c.max()+1,l.max()+1); d_=getattr(x,'dura',None) or .2; R=[f for t in (a,a+d_/2,a+d_) for _,f,_ in caixas.na_tela(onde_estao(p,t),p.divisao) if f and not caixas.toca(q,f)]
                s._linhas[k]=next((d for d in [*range(40,7,-1),*range(-40,-7)] if not any(caixas.toca((q[0],q[1]-max(d,0),q[2],q[3]-min(d,0)),f) for f in R)),0)
        return s._linhas[k]
    def escrito(s,p,t,info,baloes=True):
        """Caixas do que já está escrito ou colado na tela no instante t: textos, balões e desenhos de Sobre."""
        R=[]
        def anota(f):
            i=np.full((H,W,3),-1.,np.float32); f(i); l,c=np.where((i>=0).any(-1))
            if len(l): R.append((c.min(),l.min(),c.max()+1,l.max()+1))
        for x in p.textos:
            a,z=p.quando(x.ini),p.dur if x.fim is None else p.quando(x.fim)
            if a<=t<z: anota(lambda i:_texto(i,x,p,t,9.,'corta'))
        for b in p.baloes if baloes else ():
            a,z=p.quando(b.ini),p.dur if b.fim is None else p.quando(b.fim)
            if a<=t<z and not p.quadros: anota(lambda i:s.balao(i,b,p,t,info,9.,z-t))
        for o in p.sobre: anota(lambda i:s.sobre(i,o,p,t))
        return R
