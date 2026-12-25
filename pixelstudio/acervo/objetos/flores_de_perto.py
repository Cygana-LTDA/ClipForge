"""A floricultura vista de perto, em quadros de tela cheia: a bancada de cima, os dois cartões que se trocam, o quadro arrumado, o cartão que se abre
nas mãos, as costas dele, o abraço nas flores e o guardanapo no olho. Vieram do vídeo aprovado do IRISAC, no mesmo traço.
Todo texto é parâmetro: um cartão é dict(linhas=, r=, figura=), com duas ou três linhas; grande= troca as linhas só no close.
    from acervo.objetos import flores_de_perto as fp
    v.plano(None, dur=3.9, sobre=Sobre(fp.troca_de_cartoes(),(formato.CX,formato.CY)), legenda=False)
    v.plano(..., sobre=Sobre(fp.cartao_na_mao(dict(linhas=('CASA','COMIGO?'),figura='anel')),(90,172)))
Na tela deitada os quadros de tela cheia são os mesmos, no meio de uma bancada mais larga."""
import numpy as np, fonte, formato
from functools import lru_cache
from formato import W,H
from acervo.objetos import flores as D
from acervo.objetos.flores import Folha,R_
FICHAS=[
 {'id':'desenho_etiqueta','nome':'etiqueta de buquê','resumo':'etiqueta pendurada, com coração ou chave inglesa e o texto que você quiser','canal':'livre','codigo':'etiqueta','exemplo':{'chama':['MEU AMOR','coracao']}},
 {'id':'desenho_bancada_flores','nome':'bancada de flores','resumo':'bancada vista de cima, coberta de talos, pétalas, fita e tesoura','canal':'livre','codigo':'bancada','exemplo':{'chama':[False]}},
 {'id':'desenho_bancada_limpa','nome':'bancada arrumada','resumo':'a mesma bancada com toalha rosa e nada sobrando','canal':'livre','codigo':'bancada','exemplo':{'chama':[True]}},
 {'id':'desenho_troca_de_cartoes','nome':'troca de cartões','resumo':'duas mãos trocam os cartões de dois buquês enquanto um celular toca','canal':'livre','codigo':'troca_de_cartoes','exemplo':{'chama':[]}},
 {'id':'desenho_cartoes_certos','nome':'cartões certos','resumo':'o mesmo quadro arrumado: cada cartão no seu buquê, com o sinal de certo','canal':'livre','codigo':'cartoes_certos','exemplo':{'chama':[]}},
 {'id':'desenho_marca_certo','nome':'sinal de certo','resumo':'bola verde com o visto, que cresce com mola','canal':'livre','codigo':'marca_certo','exemplo':{'chama':[]}},
 {'id':'desenho_marca_duvida','nome':'sinal de dúvida','resumo':'bola rosa com ?!, que cresce com mola','canal':'livre','codigo':'marca_duvida','exemplo':{'chama':[]}},
 {'id':'desenho_cartao_na_mao','nome':'cartão nas mãos','resumo':'duas mãos abrem um cartão dobrado e o texto aparece grande','canal':'livre','codigo':'cartao_na_mao','exemplo':{'chama':[]}},
 {'id':'desenho_costas_do_cartao','nome':'costas do cartão','resumo':'alguém lê o cartão; vemos as costas até ele virar','canal':'livre','codigo':'costas_do_cartao','exemplo':{'chama':[99]}},
 {'id':'desenho_abraco_flores','nome':'abraço nas flores','resumo':'dois braços grandes apertam um buquê no peito e pulam pétalas','canal':'livre','codigo':'abraco_flores','exemplo':{'chama':[[2.7]]}},
 {'id':'desenho_braco_guardanapo','nome':'braço com guardanapo','resumo':'braço que sobe com um guardanapo e enxuga o olho','canal':'livre','codigo':'braco_guardanapo','exemplo':{'chama':[]}},
]
CASA=dict(linhas=('CASA','COMIGO?'),r='rosa',figura='anel'); PIA=dict(linhas=('VALEU','POR DESENTUPIR','A PIA!'),grande=('VALEU POR','DESENTUPIR','A PIA!'),r='azul',figura='chave')      # os exemplos do vídeo
AMOR=('MEU AMOR','coracao','rosa'); OFICIO=('ENCANADOR','chave','azul')
class Quadro(Folha):
    """Folha do tamanho da tela cujas contas são as do quadro em pé (180 x 320); na deitada, tudo anda (dx, dy) para o meio."""
    def __init__(s,w=None,h=None,dx=None,dy=None):
        Folha.__init__(s,w or W,h or H); s.dx=formato.escolhe(0,130) if dx is None else dx; s.dy=formato.escolhe(0,6) if dy is None else dy; s.X=s.X-s.dx; s.Y=s.Y-s.dy
    def cola(s,i,m,x,y): Folha.cola(s,i,m,x+s.dx,y+s.dy)
    def linha(s,x0,y0,x1,y1,c,e=1): Folha.linha(s,x0+s.dx,y0+s.dy,x1+s.dx,y1+s.dy,c,e)
def sua(u): u=min(max(u,0.),1.); return u*u*(3-2*u)
def entre(t,a,b): return min(max((t-a)/max(b-a,1e-6),0.),1.)
def mola(u): u=min(max(u,0.),1.); return 1-np.cos(u*np.pi*2.2)*(1-u)**2.4
@lru_cache(None)
def etiqueta(texto='MEU AMOR',figura='coracao',r='rosa',w=52):
    """Etiqueta pendurada no laço: figura ('coracao' ou 'chave') e uma palavra ou duas. Devolve (img, m, ancora no furo)."""
    lw=fonte.largura(texto); w=max(w,lw+12); F=Folha(w+4,46); F.poli([(9,3),(w-9,3),(w-1,12),(w-1,42),(1,42),(1,12)],'papel',.80,borda=1); F.ret(w/2-1.5,6,w/2+1.5,9,('miolo',1))
    if figura=='coracao': D.coracao(F,w/2,19,9,r)
    else:
        G=Folha(30,30); D.chave(G,15,15,25,48); F.cola(*G.par(),w/2-15,4)
    F.letra(texto,w/2,31,(r,2)); return F.i,F.m,(w/2,7)
_ac=D.ac
@lru_cache(None)
def bancada(limpa=False):
    """Tampo visto de cima, do tamanho da tela. Bagunçado: talos, pétalas, fita solta e tesoura. Limpo: toalha rosa e nada sobrando."""
    F=Quadro(); x_,X_,y_,Y_=-F.dx,W-F.dx,-F.dy,H-F.dy; F.ret(x_,y_,X_,Y_,('mesa',3)); n_=formato.escolhe(1,3)
    for i in range(-5*(n_>1),7+6*(n_>1)):
        x0=i*28-6; n=(3,4,3,3,4,3,4)[i%7]; F.ret(x0,y_,x0+28,Y_,('mesa',n)); F.ret(x0,y_,x0+1,Y_,('mesa',2)); 
        for k in range(5): y=_ac(i,k)*320; x=x0+5+_ac(i,k,1)*18; F.linha(x,y,x,y+18+30*_ac(i,k,2),('mesa',n-1))
    if limpa:
        F.ret(x_,18,X_,300,('rosa',4)); [F.ret(x_,y,X_,y+2,('rosa',5)) for y in(22,294)]
        for j in range(17):
            for i in range(-9*(n_>1),12+12*(n_>1)): F.elipse(8+i*15+(j%2)*7.5,32+j*16,1.2,1.2,0,'rosa',.95,.0)
        return F.par()
    for i in range(26*n_):
        x,y=_ac('t',i)*W+x_,_ac('u',i)*320; a=_ac('v',i)*180; D.folha_(F,x,y,7+9*_ac(i),a,'folha',.34,.5,False)
    for i in range(12*n_): x,y,a=_ac('h',i)*W+x_,_ac('k',i)*320,_ac('m',i)*3.1; F.capsula(x,y,x+np.cos(a)*22,y+np.sin(a)*22,1.3,1.3,'folha',.5,.2)
    for i in range(22*n_): x,y=_ac('p',i)*W+x_,_ac('q',i)*320; F.elipse(x+1,y+1,4.2,2.9,_ac(i,'r')*180,'mesa',.2,0); F.elipse(x,y,4.2,2.9,_ac(i,'r')*180,('rosa','creme','amarelo')[i%3],.72)
    x=np.linspace(0,1,60)
    for a in range(59): F.capsula(96+80*x[a],140+9*np.sin(x[a]*9),96+80*x[a+1],140+9*np.sin(x[a+1]*9),2.4,2.4,'rosa',.55+.25*np.cos(x[a]*9),.1)
    # tesoura
    F.Y=F.Y+formato.escolhe(0,46)
    F.capsula(150,296,176,262,2.6,1.2,'metal',.7,.3,borda=1); F.capsula(168,298,150,262,2.6,1.2,'metal',.6,.3,borda=1)
    for x,y in((148,303),(171,304)): F.elipse(x,y,8,9,0,'amarelo',.55,borda=1); F.elipse(x,y,4.4,5.4,0,'mesa',.6,0)
    return F.par()
XA,XB=formato.escolhe((0,0),(-85,100))      # na tela deitada os dois buquês ficam lado a lado: isto é quanto cada um anda
LIN=((50+XA,122),(50+XB,formato.escolhe(246,122)))      # nó de cada buquê: rosas em cima (ou à esquerda), girassóis embaixo (ou à direita)
def _fundo(limpa,etiquetas,buques,tremor=(0,0)):
    F=Quadro(); Folha.cola(F,*bancada(limpa),0,0)
    for (x,y),tp,et,dx in zip(LIN,buques,etiquetas,tremor):
        i,m,(ax,ay)=D.buque(tp,.88); G=Quadro(); G.cola(i,m,x-ax+dx,y-ay); F.sombra(G.m,3,4,.60); F.cola(i,m,x-ax+dx,y-ay); i,m,(ax,ay)=etiqueta(*et); q=x-ax+dx; F.ret(q+2,y+3,q+m.shape[1]-1,y+44,('mesa',1) if not limpa else ('rosa',2)); F.cola(i,m,q,y-ay+7)
    return F
def _cartao(c,w,h,g=False):
    """O cartão com a letra do vídeo: a primeira linha grande e a figura ao lado. g=True é o close, com todas as linhas grandes. Texto que não cabe assim sai no arranjo de flores.cartao."""
    L=tuple(c.get('grande') if g and c.get('grande') else c['linhas']); r=c.get('r','rosa'); fig=c.get('figura'); n=len(L); lg=lambda s,t='g',neg=False:fonte.largura(s,t,neg)
    cabe=n in(2,3) and (lg(L[0],'g',not(g and n==3))<w*(.94 if g and n==3 else .72) and lg(L[1],'g' if g or n==2 else 'p',g and n==2)<w-10 and (n==2 or lg(L[2],'g' if g else 'p',True)<w*(.66 if g else .92)))
    if not cabe: return D.cartao(L,w,h,r,fig,g)
    i,m=D.cartao((),w,h,r); F=Folha(w+3,h+3); F.cola(i,m,0,0); T=D.TINTA
    def figura(x,y,R):
        if fig=='anel': D.anel(F,x,y,R)
        elif fig=='coracao': D.coracao(F,x,y,R*1.1,r)
        elif fig=='chave': q=int(R*3.2) if g else 18; K=Folha(q,q); D.chave(K,q/2,q/2,R*2.85 if g else 13,48); F.cola(*K.par(),x-q/2,y-q/2)
    if n==2 and g: F.letra(L[0],w*.40,h*.20,T,'g',True); F.letra(L[1],w/2,h*.56,(r,3),'g',True); figura(w*.79,h*.33,10.5)
    elif n==2: F.letra(L[0],w*.38,13,T,'g',True); F.letra(L[1],w/2,36,(r,3),'g'); figura(w*.80,22,6.5)
    elif g: F.letra(L[0],w/2,h*.12,T,'g'); F.letra(L[1],w/2,h*.38,(r,3),'g'); F.letra(L[2],w*.38,h*.66,T,'g',True); figura(w*.78,h*.74,10.5)
    else: F.letra(L[0],w*.41,10,T,'g',True); F.letra(L[1],w/2,32,(r,3),'p'); F.letra(L[2],w/2,45,(r,3),'p',True); figura(w*.89,16,6.5)
    return F.par()
def _poe(F,tp,x,y,alto=0):
    i,m=_cartao(tp,96,60); G=Quadro(); G.cola(i,m,x-48,y-30); F.sombra(G.m,2+alto,3+alto,.6); F.cola(i,m,x-48,y-30)
def _tac(F,x,y,u):
    for k in range(8): a=k*np.pi/4+.3; r0,r1=34+22*u,42+26*u; F.linha(x+np.cos(a)*r0*1.35,y+np.sin(a)*r0,x+np.cos(a)*r1*1.35,y+np.sin(a)*r1,('papel',5),2)
XC=formato.escolhe(150,302)      # o celular, na borda
CIMA,BAIXO=62,formato.escolhe(190,62)      # linha do meio do cartão ao lado de cada buquê
COMP=formato.escolhe(70,330)      # na tela deitada o braço vai mais longe, até sair pela borda
def _em(m,x,y): G=Quadro(); G.cola(np.zeros((*m.shape,3),np.float32),m,x,y); return G.m
def _duvida(F,x,y,e): R=int(12*e)+1; F.elipse(x,y,R+1.5,R+1.5,0,'papel',.9,0); F.elipse(x,y,R,R,0,'rosa',.55,.1); (F.letra('?!',x,y-6,('papel',5),'g',True) if e>.8 else None)
def _certo(F,x,y,e):
    R=13*e; F.elipse(x,y,R+1.5,R+1.5,0,'papel',.95,0); F.elipse(x,y,R,R,0,'folha',.62,.12)
    if e>.7: F.capsula(x-6,y,x-2,y+5,1.7,1.7,'papel',.95,0); F.capsula(x-2,y+5,x+7,y-5,1.7,1.7,'papel',.95,0)
def marca_certo(ini=0.):
    """f(t) -> (img, m), 32x32: o visto na bola verde, que salta em `ini`."""
    def f(t):
        F=Folha(32,32); e=mola(entre(t,ini,ini+.33))
        if t>=ini and e>.05: _certo(F,16,16,min(e,1.08))
        return F.par()
    return f
def marca_duvida(ini=0.):
    """f(t) -> (img, m), 32x32: ?! na bola rosa, que salta em `ini`."""
    def f(t):
        F=Folha(32,32)
        if t>=ini: _duvida(F,16,16,min(mola(entre(t,ini,ini+.30)),1.08))
        return F.par()
    return f
def troca_de_cartoes(a=CASA,b=PIA,etiquetas=(AMOR,OFICIO),buques=('rosas','girassois'),pele='rosada',manga='manga'):
    """f(t), tela inteira. 0-1,5 s: cada cartão ao lado do seu buquê (a em cima, b embaixo; na tela deitada, a à esquerda e b à direita). Um celular toca. 1,5-2,6: duas mãos trocam os cartões.
    Depois fica errado, à vista, com ?! em cada um. a e b: dict(linhas=, r=, figura=); etiquetas: (texto, figura, cor)."""
    def f(t):
        toca=t>.95; k=int(t*12); tr=(1 if k%2 else -1) if 2.35<t<2.62 else 0; F=_fundo(False,etiquetas,buques,(tr if t<2.5 else 0,tr if t>=2.42 else 0))
        # celular que distrai, na borda
        j=(k%2*2-1) if toca and t<3.2 else 0; i,m=D.celular('ceu',toca and (k%4<3 or t>3.2),1.); F.sombra(_em(m,XC+j,106),2,3); F.cola(i,m,XC+j,106)
        if j: [F.linha(XC-4-a_,112+b_,XC-4-a_,126-b_,('papel',5)) for a_,b_ in((0,2),(5,0))]
        u=sua(entre(t,1.62,2.30)); ent=sua(entre(t,1.22,1.55)); sai=sua(entre(t,2.52,2.85)); alto=int(4*np.sin(np.pi*u)); c=np.sin(np.pi*u)
        xa,ya=123-9*sua(entre(t,2.24,2.40))-c*2+XA+(XB-XA)*u,CIMA+(BAIXO-CIMA)*u-formato.escolhe(0,22)*c        # CASA COMIGO desce por fora
        xb,yb=123-9*sua(entre(t,2.40,2.56))-c*34+XB+(XA-XB)*u,BAIXO+(CIMA-BAIXO)*u+formato.escolhe(0,44)*c        # VALEU sobe por dentro
        fx=(70*(1-ent)+90*sai)*formato.escolhe(1,3)
        def par(tp,x,y,s):
            _poe(F,tp,x,y,alto)
            if ent>0 and sai<1: D.mao_lado(F,x+37+fx,y+6+s,pele,manga,1,1.,COMP)
        par(b,xb,yb,8); par(a,xa,ya,8)
        for q,x,y in((2.38,xa,ya),(2.54,xb,yb)):
            if q<=t<q+.17: _tac(F,x,y,(t-q)/.17)
        if t>=2.95:
            for x,y in ((XB,ya),(XA,yb)): _duvida(F,166+x,y-31,mola(entre(t,2.95,3.25)))
        return F.par()
    return f
def cartoes_certos(a=CASA,b=PIA,etiquetas=(AMOR,OFICIO),buques=('rosas','girassois'),t1=.50,t2=1.00,pele='rosada',manga='manga'):
    """f(t), tela inteira: o mesmo quadro da troca, arrumado. O cartão a entra no buquê de cima em t1; o b já está no dele; os vistos saltam em t1 e t2.
    Na tela em pé o quadro sobe 10 linhas, para a legenda (y=287) caber embaixo da etiqueta; na deitada ela já cabe embaixo."""
    def f(t):
        F=_fundo(True,etiquetas,buques); u=sua(entre(t,.10,t1)); sai=sua(entre(t,t1+.12,t1+.45)); x=XA+128+80*(1-u)*formato.escolhe(1,3)-14*sua(entre(t,t1-.1,t1)); _poe(F,b,114+XB,BAIXO); _poe(F,a,x,CIMA,int(4*(1-u)))
        if sai<1: D.mao_lado(F,x+44+90*sai*formato.escolhe(1,3),CIMA+12,pele,manga,1,1.,COMP)
        if t1<=t<t1+.17: _tac(F,x,CIMA,(t-t1)/.17)
        if t>t1+.17: _certo(F,166+XA,CIMA-31,mola(entre(t,t1+.17,t1+.5)))
        if t>t2: _certo(F,166+XB,BAIXO-31,mola(entre(t,t2,t2+.33)))
        i,m=F.par()
        if formato.HORIZONTAL: return i,m
        return np.concatenate([i[10:],i[-1:].repeat(10,0)]),np.concatenate([m[10:],m[-1:].repeat(10,0)])      # sobe 10 linhas: a legenda cabe abaixo da etiqueta
    return f
def cartao_na_mao(carta=CASA,pele='fair',unha='rosa',abre=.42,k=1.,manga=None,treme=0.):
    """Cartão dobrado em close que se abre e mostra o texto grande. 180x250 px, centro em (90,150) na tela em pé.
    abre = segundo em que se abre (negativo: já aberto); k = tamanho das mãos; manga = cor da manga, ou None; treme = pixels de tremor."""
    def f(t):
        F=Folha(180,250); y0=40+int(round(10*(1-sua(t/.3)))); dx=int(round(treme*np.sin(t*31))); w,h=152,104; cx=90+dx; u=entre(t,abre,abre+.42)
        D.dedos_atras(F,cx-w/2+3,y0+48,pele,-1,k); D.dedos_atras(F,cx+w/2-3,y0+48,pele,1,k)
        ci,cm=_cartao(carta,w,h,True); vi,vm=D.verso(w,h,'rosa')
        if u<=0: F.cola(vi,vm,cx-w/2,y0)
        else:
            F.cola(ci,cm,cx-w/2,y0)
            if u<.5: a,b=D.largo(vi,vm,1-2*u); F.cola(a*np.array([.92,.88,.86]),b,cx-w/2,y0)
        D.polegar(F,cx-w/2+17,y0+h-9,pele,-1,k,unha,manga); D.polegar(F,cx+w/2-17,y0+h-9,pele,1,k,unha,manga); return F.par()
    return f
def costas_do_cartao(vira=1.,carta=CASA,pele='fair'):
    """Ela lê: nós vemos as costas. No segundo `vira` ele se volta para nós."""
    def f(t):
        F=Folha(180,150); w,h=112,74; u=entre(t,vira,vira+.36); y0=22-int(round(5*np.sin(np.pi*u))); cx=90
        D.dedos_atras(F,cx-w/2+3,y0+30,pele,-1,.8); D.dedos_atras(F,cx+w/2-3,y0+30,pele,1,.8); i,m=(D.verso(w,h) if u<.5 else _cartao(carta,w,h)); a,b=D.largo(i,m,max(.04,abs(1-2*u))); F.cola(a,b,cx-b.shape[1]/2,y0)
        for s in(-1,1): D.polegar(F,cx+s*(w/2*max(.25,abs(1-2*u))-12),y0+h-7,pele,s,.8,'rosa')
        return F.par()
    return f
def abraco_flores(aperta=(.5,1.5),pele='tan',guardanapo=None,buque='girassois'):
    """Um buquê apertado no peito por dois braços grandes. Desenho de 180x190 px (220 de largura na tela deitada, para os cotovelos caberem).
    aperta = segundos de cada aperto; guardanapo = segundo em que o braço da direita sai de cena, para braco_guardanapo; buque = rosas ou girassois."""
    def f(t):
        F=Quadro(formato.escolhe(180,220),190,formato.escolhe(0,20),0); e=sum(np.sin(np.pi*entre(t,a,a+.5)) for a in aperta); q=int(round(12*e)); i,m,(ax,ay)=D.buque(buque,1.12); F.cola(i,m,90-ax,122-ay-q)
        for s in(-1,1):
            if s>0 and guardanapo is not None and t>=guardanapo: continue
            x=90+s*(13-.7*q); y=92-q if s<0 else 104-q; F.capsula(90+s*84,150,90+s*40,y+8,16,12.5,pele,.60,.34,borda=1); F.capsula(90+s*44,y+8,x+s*8,y+2,12,11,pele,.62,.32)
            for j in range(4): yy=y-11+j*7.2; F.capsula(x+s*8,yy+1,x-s*(9+(2 if j in(1,2) else 0)),yy,4.4,3.8,pele,.70,.34,borda=1); F.elipse(x-s*(9+(2 if j in(1,2) else 0)),yy-.8,2.1,1.8,0,pele,.95,.05)
        for a in aperta:      # pétalas que pulam a cada aperto
            u=entre(t,a+.1,a+1.); 
            if 0<u<1:
                for j in range(7): an=-2.6+j*.35; r=38+34*u; F.elipse(90+np.cos(an)*r*1.25,58+np.sin(an)*r+60*u*u,3.6,2.0,j*50+t*300,'amarelo' if buque=='girassois' else 'rosa',.65)
        return F.par()
    return f
def braco_guardanapo(ini=.25,pele='tan'):
    """O braço direito da tela sobe com o guardanapo até o olho e esfrega. 180x320 (na tela deitada, 220x270): o centro do desenho é o meio do rosto e o braço vem de baixo."""
    def f(t):
        F=Quadro(formato.escolhe(180,220),H,formato.escolhe(0,10),formato.escolhe(0,-40)); u=mola(entre(t,ini,ini+.4)); d=2.2*np.sin(t*13) if t>ini+.35 else 0; x=112+d; y=250-150*u; F.capsula(172,300,150,y+62,17,14,pele,.55,.34,borda=1); F.capsula(150,y+62,x+12,y+20,13.5,10.5,pele,.60,.34,borda=1); F.capsula(x+12,y+20,x+7,y+12,12,10.5,pele,.62,.3)
        F.poli([(x-15,y-11),(x+3,y-14),(x+13,y-4),(x+10,y+9),(x-2,y+20),(x-14,y+12),(x-11,y+1)],'papel',.72-.02*(F.X-x),borda=2); F.linha(x-7,y-8,x-2,y+12,('papel',2)); F.linha(x+4,y-8,x+5,y+6,('papel',2))
        for j in range(4): yy=y-3+j*6; F.capsula(x+13,yy+1,x+1-(j in(1,2))*2,yy,4,3.5,pele,.70,.34,borda=1)
        return F.par()
    return f
