"""Quadros de detalhe em tela cheia (Sobre): a troca dos cartões, o cartão certo, o cartão na mão, o abraço nas flores e os balões."""
import numpy as np
from functools import lru_cache
import desenhos as D
from desenhos import Folha,R_
from acervo.objetos.conversas import _curva
from acervo.objetos.flores_de_perto import _certo, _tac, entre, mola, sua
@lru_cache(None)
def _bancada(limpa=False):
    """Tampo visto de cima. Bagunçado: talos, pétalas, fita solta e tesoura. Limpo: toalha rosa e nada sobrando."""
    F=Folha(180,320); F.ret(0,0,180,320,('mesa',3))
    for i in range(7):
        x0=i*28-6; n=(3,4,3,3,4,3,4)[i]; F.ret(x0,0,x0+28,320,('mesa',n)); F.ret(x0,0,x0+1,320,('mesa',2)); 
        for k in range(5): y=D.ac(i,k)*320; x=x0+5+D.ac(i,k,1)*18; F.linha(x,y,x,y+18+30*D.ac(i,k,2),('mesa',n-1))
    if limpa:
        F.ret(0,18,180,300,('rosa',4)); [F.ret(0,y,180,y+2,('rosa',5)) for y in(22,294)]
        for j in range(17):
            for i in range(12): F.elipse(8+i*15+(j%2)*7.5,32+j*16,1.2,1.2,0,'rosa',.95,.0)
        return F.par()
    for i in range(26):
        x,y=D.ac('t',i)*180,D.ac('u',i)*320; a=D.ac('v',i)*180; D.folha_(F,x,y,7+9*D.ac(i),a,'folha',.34,.5,False)
    for i in range(12): x,y,a=D.ac('h',i)*180,D.ac('k',i)*320,D.ac('m',i)*3.1; F.capsula(x,y,x+np.cos(a)*22,y+np.sin(a)*22,1.3,1.3,'folha',.5,.2)
    for i in range(22): x,y=D.ac('p',i)*180,D.ac('q',i)*320; F.elipse(x+1,y+1,4.2,2.9,D.ac(i,'r')*180,'mesa',.2,0); F.elipse(x,y,4.2,2.9,D.ac(i,'r')*180,('rosa','creme','amarelo')[i%3],.72)
    x=np.linspace(0,1,60)
    for a in range(59): F.capsula(96+80*x[a],140+9*np.sin(x[a]*9),96+80*x[a+1],140+9*np.sin(x[a+1]*9),2.4,2.4,'rosa',.55+.25*np.cos(x[a]*9),.1)
    # tesoura
    F.capsula(150,296,176,262,2.6,1.2,'metal',.7,.3,borda=1); F.capsula(168,298,150,262,2.6,1.2,'metal',.6,.3,borda=1)
    for x,y in((148,303),(171,304)): F.elipse(x,y,8,9,0,'amarelo',.55,borda=1); F.elipse(x,y,4.4,5.4,0,'mesa',.6,0)
    return F.par()
LIN=((50,122),(50,246))      # nó de cada buquê: rosas em cima, girassóis embaixo
def _fundo(limpa,tremor=(0,0)):
    F=Folha(180,320); F.cola(*_bancada(limpa),0,0)
    for (x,y),tp,et,dx in zip(LIN,('rosas','girassois'),('amor','enc'),tremor):
        i,m,(ax,ay)=D.buque(tp,.88); G=Folha(180,320); G.cola(i,m,x-ax+dx,y-ay); F.sombra(G.m,3,4,.60); F.cola(i,m,x-ax+dx,y-ay); i,m,(ax,ay)=D.etiqueta(et); q=x-ax+dx; F.ret(q+2,y+3,q+m.shape[1]-1,y+44,('mesa',1) if not limpa else ('rosa',2)); F.cola(i,m,q,y-ay+7)
    return F
def _poe(F,tp,x,y,alto=0):
    i,m=D.cartao(tp,96,60); G=Folha(180,320); G.cola(i,m,x-48,y-30); F.sombra(G.m,2+alto,3+alto,.6); F.cola(i,m,x-48,y-30)
CIMA,BAIXO=62,190      # linha do meio do cartão ao lado de cada buquê
def troca(t):
    """0-1,5 s: cada cartão ao lado do seu buquê. Um celular toca. 1,5-2,6: duas mãos trocam os cartões. Depois fica errado, à vista."""
    toca=t>.95; k=int(t*12); tr=(1 if k%2 else -1) if 2.35<t<2.62 else 0; F=_fundo(False,(tr if t<2.5 else 0,tr if t>=2.42 else 0))
    # celular que distrai, na borda
    j=(k%2*2-1) if toca and t<3.2 else 0; i,m=D.celular('ceu',toca and (k%4<3 or t>3.2),1.); F.sombra(_em(m,150+j,106),2,3); F.cola(i,m,150+j,106)
    if j: [F.linha(146-a,112+b,146-a,126-b,('papel',5)) for a,b in((0,2),(5,0))]
    u=sua(entre(t,1.62,2.30)); ent=sua(entre(t,1.22,1.55)); sai=sua(entre(t,2.52,2.85)); alto=int(4*np.sin(np.pi*u)); c=np.sin(np.pi*u)
    xa,ya=123-9*sua(entre(t,2.24,2.40))-c*2,CIMA+(BAIXO-CIMA)*u        # CASA COMIGO desce por fora
    xb,yb=123-9*sua(entre(t,2.40,2.56))-c*34,BAIXO+(CIMA-BAIXO)*u        # VALEU sobe por dentro
    if t<1.55 and t>.0: ya+=0
    fx=70*(1-ent)+90*sai
    def par(tp,x,y,s):
        _poe(F,tp,x,y,alto)
        if ent>0 and sai<1: D.mao_lado(F,x+37+fx,y+6+s,'rosada','manga',1,1.)
    par('pia',xb,yb,8); par('casa',xa,ya,8)
    for q,x,y in((2.38,xa,ya),(2.54,xb,yb)):
        if q<=t<q+.17: _tac(F,x,y,(t-q)/.17)
    if t>=2.95:
        for y in (ya,yb): e=mola(entre(t,2.95,3.25)); R=int(12*e)+1; F.elipse(166,y-31,R+1.5,R+1.5,0,'papel',.9,0); F.elipse(166,y-31,R,R,0,'rosa',.55,.1); (F.letra('?!',166,y-37,('papel',5),'g',True) if e>.8 else None)
    return F.par()
def _em(m,x,y): G=Folha(180,320); G.cola(np.zeros((*m.shape,3),np.float32),m,x,y); return G.m
def certo(t,t1=.50,t2=1.00):
    """O mesmo quadro, agora arrumado: o cartão certo entra nas rosas; o outro já está com o encanador."""
    F=_fundo(True); u=sua(entre(t,.10,t1)); sai=sua(entre(t,t1+.12,t1+.45)); x=128+80*(1-u)-14*sua(entre(t,t1-.1,t1)); _poe(F,'pia',114,BAIXO); _poe(F,'casa',x,CIMA,int(4*(1-u)))
    if sai<1: D.mao_lado(F,x+44+90*sai,CIMA+12,'rosada','manga',1,1.)
    if t1<=t<t1+.17: _tac(F,x,CIMA,(t-t1)/.17)
    if t>t1+.17: _certo(F,166,CIMA-31,mola(entre(t,t1+.17,t1+.5)))
    if t>t2: _certo(F,166,BAIXO-31,mola(entre(t,t2,t2+.33)))
    i,m=F.par(); return np.concatenate([i[10:],i[-1:].repeat(10,0)]),np.concatenate([m[10:],m[-1:].repeat(10,0)])      # sobe 10 linhas: a legenda cabe abaixo da etiqueta
def cartao_na_mao(tp,pele='fair',unha='rosa',abre=.42,k=1.,manga=None,treme=0.):
    """Cartão dobrado em close que se abre e mostra o texto grande. Uns 160x230 px, para pos=(90,150)."""
    def f(t):
        F=Folha(180,250); y0=40+int(round(10*(1-sua(t/.3)))); dx=int(round(treme*np.sin(t*31))); w,h=152,104; cx=90+dx; u=entre(t,abre,abre+.42)
        D.dedos_atras(F,cx-w/2+3,y0+48,pele,-1,k); D.dedos_atras(F,cx+w/2-3,y0+48,pele,1,k)
        ci,cm=D.cartao(tp,w,h); vi,vm=D.verso(w,h,'rosa')
        if u<=0: F.cola(vi,vm,cx-w/2,y0)
        else:
            F.cola(ci,cm,cx-w/2,y0)
            if u<.5: a,b=D.largo(vi,vm,1-2*u); F.cola(a*np.array([.92,.88,.86]),b,cx-w/2,y0)
        D.polegar(F,cx-w/2+17,y0+h-9,pele,-1,k,unha,manga); D.polegar(F,cx+w/2-17,y0+h-9,pele,1,k,unha,manga); return F.par()
    return f
def costas_do_cartao(vira=1.,pele='fair'):
    """Ela lê: nós vemos as costas. No segundo `vira` ele se volta para nós."""
    def f(t):
        F=Folha(180,150); w,h=112,74; u=entre(t,vira,vira+.36); y0=22-int(round(5*np.sin(np.pi*u))); cx=90
        D.dedos_atras(F,cx-w/2+3,y0+30,pele,-1,.8); D.dedos_atras(F,cx+w/2-3,y0+30,pele,1,.8); i,m=(D.verso(w,h) if u<.5 else D.cartao('casa',w,h)); a,b=D.largo(i,m,max(.04,abs(1-2*u))); F.cola(a,b,cx-b.shape[1]/2,y0)
        for s in(-1,1): D.polegar(F,cx+s*(w/2*max(.25,abs(1-2*u))-12),y0+h-7,pele,s,.8,'rosa')
        return F.par()
    return f
def abraco(aperta=(.5,1.5),pele='tan',guardanapo=None):
    """Girassóis apertados no peito por dois braços grandes. Desenho de 180x190 px (o alto do buquê na linha 6)."""
    def f(t):
        F=Folha(180,190); e=sum(np.sin(np.pi*entre(t,a,a+.5)) for a in aperta); q=int(round(12*e)); i,m,(ax,ay)=D.buque('girassois',1.12); F.cola(i,m,90-ax,122-ay-q)
        for s in(-1,1):
            if s>0 and guardanapo is not None and t>=guardanapo: continue
            x=90+s*(13-.7*q); y=92-q if s<0 else 104-q; F.capsula(90+s*84,150,90+s*40,y+8,16,12.5,pele,.60,.34,borda=1); F.capsula(90+s*44,y+8,x+s*8,y+2,12,11,pele,.62,.32)
            for j in range(4): yy=y-11+j*7.2; F.capsula(x+s*8,yy+1,x-s*(9+(2 if j in(1,2) else 0)),yy,4.4,3.8,pele,.70,.34,borda=1); F.elipse(x-s*(9+(2 if j in(1,2) else 0)),yy-.8,2.1,1.8,0,pele,.95,.05)
        for a in aperta:      # pétalas que pulam a cada aperto
            u=entre(t,a+.1,a+1.); 
            if 0<u<1:
                for j in range(7): an=-2.6+j*.35; r=38+34*u; F.elipse(90+np.cos(an)*r*1.25,58+np.sin(an)*r+60*u*u,3.6,2.0,j*50+t*300,'amarelo',.65)
        return F.par()
    return f
def braco_guardanapo(ini=.25,pele='tan'):
    """O braço direito da tela sobe com o guardanapo até o olho e esfrega. 180x320, coordenadas da tela."""
    def f(t):
        F=Folha(180,320); u=mola(entre(t,ini,ini+.4)); d=2.2*np.sin(t*13) if t>ini+.35 else 0; x=112+d; y=250-150*u; F.capsula(172,300,150,y+62,17,14,pele,.55,.34,borda=1); F.capsula(150,y+62,x+12,y+20,13.5,10.5,pele,.60,.34,borda=1); F.capsula(x+12,y+20,x+7,y+12,12,10.5,pele,.62,.3)
        F.poli([(x-15,y-11),(x+3,y-14),(x+13,y-4),(x+10,y+9),(x-2,y+20),(x-14,y+12),(x-11,y+1)],'papel',.72-.02*(F.X-x),borda=2); F.linha(x-7,y-8,x-2,y+12,('papel',2)); F.linha(x+4,y-8,x+5,y+6,('papel',2))
        for j in range(4): yy=y-3+j*6; F.capsula(x+13,yy+1,x+1-(j in(1,2))*2,yy,4,3.5,pele,.70,.34,borda=1)
        return F.par()
    return f
# balões ------------------------------------------------------------------------------------------------------------------
def convergem(origens,centro=(90,112),R=74,abre=1.15,pousos=(1.55,1.85,2.10,2.35),destaque=2.9,ini=.10):
    """Balões saem dos aparelhos (origens em pixels da tela, função de t), sobem dos dois lados em curva, se cruzam e pousam cada um na sua
    fila do painel redondo. O gesto da marca: tudo converge para um lugar só."""
    q=((1,-1),(0,1),(2,1),(1,-1))      # de que aparelho sai e para que lado abre a curva do cliente j
    def f(t):
        F=Folha(180,320); O=origens(t); e=sua(entre(t,abre,abre+.42)); cx,cy=centro
        if e>0:
            n=sum(t>=p for p in pousos)
            if e>=.985 or t>abre+.5: g=int((t-destaque)/.21); i,m=D.painel(n,False if t<destaque else (1,0,2,3,1,0)[min(g,5)]); F.cola(i,m,cx-m.shape[1]/2,cy-m.shape[0]/2)
            else: i,m=D.disco(max(4,int(R*e))); F.cola(i,m,cx-m.shape[1]/2,cy-m.shape[0]/2)
        for n_,(j,dy) in enumerate(D.LINHAS):
            o,s=q[n_]; a=ini+n_*.16; b=pousos[n_]
            if not a<=t<b: continue
            u=entre(t,a,b); u=u*u*(3-2*u)*.6+u*.4; y=cy+dy; hw=min(56,np.sqrt(max((74-12)**2-(abs(dy)+11)**2,1))); P=[O[o],(80+s*8,O[o][1]-112),(cx+s*112,cy-34),(cx-hw+13,y)]; x,yy=_curva(P,u)
            R_b=int(round(6+13*sua(entre(u,0,.25))-9*sua(entre(u,.80,1.)))); 
            for k in range(1,5):
                w=max(0,u-.035*k); X,Y=_curva(P,w); F.elipse(X,Y,max(1,2.6-.5*k),max(1,2.6-.5*k),0,'rosa',.75,.1) if k*.035<u else None
            i,m=D.balao(j,max(6,R_b),j==0); F.cola(i,m,x-m.shape[1]/2,yy-m.shape[0]/2)
        for j,p in enumerate(pousos):
            if p<=t<p+.17: y=cy+D.LINHAS[j][1]; [F.linha(cx+a*62,y+b,cx+a*(70+30*(t-p)),y+b*1.6,('rosa',5),2) for a in(-1,1) for b in(-6,0,6)]
        return F.par()
    return f
