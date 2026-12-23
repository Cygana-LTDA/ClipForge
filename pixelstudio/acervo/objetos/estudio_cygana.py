"""Móveis do estúdio da Cygana: o painel de linhas que acende, a luminária do círculo de luz, o varal de rascunhos, o relógio grande, a mesa baixa, livros e o cacto da janela.
As tintas (cyg_...) entram com cores(), uma vez, antes da primeira peça; o lugar `cygana` já faz isso. Servem a qualquer sala escura.
Painel, estado: t (segundos, a linha que corre), corre=0 para parar, texto='COCO 1|00' (a linha que muda; | = onde falta a vírgula), virgula 0..1, v 0..1 (conserto)."""
import numpy as np
import fonte
from motor import acaso,desenho,rampa
from moveis import fx,tudo
from acervo.objetos.letras import letra_lisa
from acervo.objetos.rede import cabo
FICHAS=[
 {'id':'painel_linhas','nome':'painel de linhas','resumo':'painel do chão ao teto com linhas de código que acendem; os textos são livres','canal':'cygana','cores':'estudio_cygana.cores'},
 {'id':'luminaria_foco','nome':'luminária de foco','resumo':'projetor de teto que faz um círculo de luz no chão','canal':'livre','cores':'estudio_cygana.cores'},
 {'id':'relogio_grande','nome':'relógio grande','resumo':'relógio de parede que mostra a hora do estado, com minutos legíveis','canal':'livre','cores':'estudio_cygana.cores'},
 {'id':'varal_papeis','nome':'varal de papéis','resumo':'corda com folhas de rascunho presas por pregador','canal':'livre','cores':'estudio_cygana.cores'},
 {'id':'rascunho_parede','nome':'rascunho na parede','resumo':'uma folha com o desenho de uma tela; há quatro desenhos','canal':'livre','cores':'estudio_cygana.cores'},
 {'id':'mesa_baixa','resumo':'mesa baixa com teclado, telefone de botão, caneca e caderno','canal':'livre','cores':'estudio_cygana.cores'},
 {'id':'bau_livros','nome':'baú com livros','resumo':'baú de madeira com cinco livros em cima','canal':'livre','cores':'estudio_cygana.cores'},
 {'id':'estante_livros','nome':'estante de livros','resumo':'três prateleiras de livros na parede esquerda','canal':'livre','cores':'estudio_cygana.cores'},
 {'id':'cacto_pequeno','resumo':'cacto de vaso claro, para parapeito','canal':'livre','cores':'estudio_cygana.cores'},
]
EXEMPLOS={
 'painel_linhas':{'args':[0,4.9]},
 'luminaria_foco':{'args':[0,3],'kw':{'teto':5}},
 'relogio_grande':{'args':[0,4.9],'kw':{'y':1.6}},
 'varal_papeis':{'args':[[-1.6,2.6,4.2],[1.6,2.7,4.4]]},
 'rascunho_parede':{'args':[0,1.2,3]},
 'mesa_baixa':{'args':[0,3]},
 'bau_livros':{'args':[0,3]},
 'estante_livros':{'args':[-1.6,3],'sala':{'esq':-1.6,'dir':3},'camera':{'giro':-32}},
 'cacto_pequeno':{'args':[0,3]},
}
k0=dict(sombra=False)
def cores():
    """As tintas do estúdio. Chame uma vez antes das peças deste arquivo; o lugar `cygana` já chama."""
    rampa('cyg_parede','#101118','#1B1C26','#282A36','#3A3D4B','#565A68','#7D818C'); rampa('cyg_piso','#0F1016','#191A23','#272934','#57555A','#B9AF9F','#DDD3C0')
    rampa('cyg_painel','#0A0B10','#14151D','#262833','#454855','#6C707C','#969AA2'); rampa('cyg_linha','#1A1B24','#34363F','#595A60','#8C887F','#C9BFA9','#F7EDD4')
    rampa('cyg_teto','#0B0C11','#12131A','#1B1C25','#282A35','#3B3E4A','#565A66'); rampa('cyg_papel','#4C4A55','#77737A','#A49D98','#CBC1B1','#E4DAC5','#F6EEDB')
    rampa('cyg_planta','#0C1518','#152528','#22393A','#37534A','#577259','#87996F'); rampa('cyg_madeira','#17121A','#2A1F26','#433236','#614A46','#83685A','#A98C73')
# o painel ------------------------------------------------------------------------------------------------------------------------------------------------
PASSO=.215; ALT_T=.150; ALT_L=.088
LARG,ALT=3.173,4.62      # medidas do painel do estúdio
LISO=1.14                   # até aqui o painel é liso: quem fica na frente dele não tapa as linhas
# As peças de cada linha: (recuo, palavras). '@' é a linha que o estado muda.
TEXTOS=[(0,'quando o pedido chega no balcão'),(1,'confere o endereço do cliente'),(1,'soma os itens e tira o desconto do dia'),(0,'fim'),(0,'PREÇOS DE HOJE'),(1,'ÁGUA 4,00'),(1,'@'),(1,'MILHO 9,00'),(1,'SUCO 7,50 com ou sem gelo'),(0,'para cada item da lista'),(1,'preço vezes quantidade mais entrega'),(2,'tira do estoque e anota'),(1,'avisa quem vende e quem entrega'),(0,'fim'),(0,'manda o recibo por mensagem para o cliente'),(0,'volta ao começo e espera')]
def _larg(t): return fonte.largura(t)*ALT_L/7
class Linhas:
    """O que está escrito no painel e onde cada peça cai. textos = [(recuo, palavras), ...], de cima para baixo; '@' marca a linha que o estado muda, e `texto` é o que ela diz
    no começo: 'A|B' deixa entre A e B o buraco da vírgula. base = quanto as peças ficam mais claras (+1) ou mais apagadas (-2)."""
    def __init__(s,textos=None,texto='COCO 1|00',larg=LARG,alt=ALT,base=0): s.textos=textos or TEXTOS; s.texto=texto; s.larg,s.alt,s.base=larg,alt,base; s.n=len(s.textos); s.linha=next((i for i,(r,t) in enumerate(s.textos) if t=='@'),-1)
    def y(s,i): return s.alt-.10-ALT_T-(i)*PASSO         # base da peça da linha i
    def pecas(s,i,texto=None):
        """[(x0, x1, texto, nível)] em metros a partir da esquerda do painel."""
        rec,t=s.textos[i]; x=.30+rec*.26; r=[]
        if t=='@':
            a,b=((s.texto if texto is None else texto)+'|').split('|')[:2]
            for j,w in enumerate(a.split(' ')): L=_larg(w)+.055; r.append((x,x+L,w,4)); x+=L+.02
            r[-1]=(*r[-1][:3],4); x-=.02; r.append((x,x+.075,',',-1)); x+=.075; L=_larg(b)+.055; r.append((x,x+L,b,4)); return r
        for j,w in enumerate(t.split(' ')): L=_larg(w)+.055; r.append((x,x+L,w,(3,2,4,3,2)[int(acaso('n',i,j)*5)])); x+=L+.02
        return r
    def buraco(s,texto=None):
        """(u, y) do meio do buraco da vírgula, em metros a partir do canto de baixo à esquerda do painel."""
        x0,x1=next((a,b) for a,b,w,n in s.pecas(s.linha,texto) if w==','); return (x0+x1)/2,s.y(s.linha)+ALT_T/2
    def nivel(s,u,y,est):
        """Nível 0..5 da peça acesa em (u, y), -1 onde não há peça: serve à face e ao reflexo no chão."""
        i=np.floor((s.alt-.10-y)/PASSO).astype(int); dentro=(y>=s.alt-.10-ALT_T-i*PASSO)&(i>=0)&(i<s.n); n=np.full(len(u),-1); t=est.get('t',0.); corre=int(t/.75)%s.n if est.get('corre',1) else -1; cons=est.get('v',0.)
        for j in range(s.n):
            m=dentro&(i==j)
            if not m.any(): continue
            for x0,x1,w,g in s.pecas(j,est.get('texto',s.texto)):
                k=m&(u>=x0)&(u<x1); vg=est.get('virgula',0.)
                if g<0: n[k]=5 if vg>=1 else -1; continue
                if j==s.linha: n[k]=5 if vg>=1 else np.clip(g+s.base,1,4); continue
                n[k]=np.clip(g+s.base+(1 if j==corre else 0)+(1 if cons>.02 and abs(s.y(j)-s.y(s.linha))<cons*4.4 else 0),1,4 if not cons else 5)
        return n
    def face(s,q):
        f=q.face=='frente'; est=q.est; fx(q,f,'cyg_painel',1); fx(q,f&(q.v>LISO),'cyg_painel',0); fx(q,~f,'cyg_painel',2)
        i=np.floor((s.alt-.10-q.y)/PASSO).astype(int); pe=s.alt-.10-ALT_T-i*PASSO; tr=f&(i>=0)&(i<s.n)&(q.y<pe)&(q.y>pe-np.maximum(q.fv,.016)); fx(q,tr&(q.u>.10)&(q.u<s.larg-.10),'cyg_painel',2)      # o trilho em que as peças correm
        n=s.nivel(q.u,q.y,est); perto=float(np.median(q.fv[f])) if f.any() else 1.
        fv=q.y-pe
        for g in range(6): fx(q,f&(n==g),'cyg_linha',g)
        if perto<.0165:
            for g in range(1,6): m=f&(n==g); fx(q,m&(fv>ALT_T-np.maximum(q.fv,.008)),'cyg_linha',min(5,g+1)); fx(q,m&(fv<np.maximum(q.fv,.010)),'cyg_linha',g-1)
        txt=est.get('texto',s.texto); vg=est.get('virgula',0.); t_=est.get('t',0.); corre=int(t_/.75)%s.n if est.get('corre',1) else -1
        for j in range(s.n):
            m=f&(i==j)&(q.y>=pe)
            if not m.any(): continue
            y0=s.y(j); fx(q,m&(np.abs(q.u-.165)<np.maximum(.020,q.fu*.95))&(np.abs(q.y-y0-ALT_T/2)<np.maximum(.020,q.fv*.95)),*(('vermelho',4) if j==corre else ('cyg_painel',3)))      # a luz de cada linha: vermelha só na que está correndo
            for x0,x1,w,g in s.pecas(j,txt):
                if g<0:
                    if vg<1: fx(q,m&(q.u>=x0)&(q.u<x1),'cyg_painel',0); fx(q,m&(q.u>=x0)&(q.u<x1)&((q.u<x0+np.maximum(q.fu,.006))|(q.u>=x1-np.maximum(q.fu,.006))|(q.y<y0+np.maximum(q.fv,.006))|(q.y>=y0+ALT_T-np.maximum(q.fv,.006))),'cyg_painel',3); continue
                k=m&(q.u>=x0)&(q.u<x1); fx(q,k&(q.u<x0+q.fu)&(perto<.0165),'cyg_linha',4 if j==s.linha and vg>=1 else int(np.clip(g+s.base+1,1,5)))
                if perto<.0112: letra_lisa(q,k,w,x0+(x1-x0-_larg(w))/2,y0+.034 if w!=',' else y0+.042,ALT_L,('cyg_painel',0),.53)
                elif w!=',': fx(q,k&(np.abs(q.y-y0-ALT_T*.5)<ALT_T*.17)&(q.u>x0+.02)&(q.u<x1-.02)&(np.mod(q.u-x0,.076)<.052)&(perto<.0165),'cyg_painel',2)
            if j==s.linha and vg>=1 and perto<.0165: fx(q,m&(q.u>.30)&(q.u<s.larg-.3)&(q.y<y0+q.fv),'cyg_linha',5)
def painel_linhas(S,x,z,giro=0,linhas=None,regua=True,**k):
    """O painel inteiro, com moldura e régua; (x, z) = o meio da face, no chão. linhas=Linhas(textos=..., texto=...), ou esses argumentos soltos aqui. Devolve as Linhas, que sabem onde cada peça está."""
    L_=linhas or Linhas(**k); PL_,PH,BASE=L_.larg,L_.alt,LISO
    with S.em(x,z,0,giro):
        with S.nome('painel'): S.caixa(0,0,.09,PL_,PH,.18,'cyg_painel',tex=L_.face).linhas=L_
        with S.nome('painel_moldura'):
            S.caixa(0,PH,.07,PL_+.10,.10,.26,'cyg_painel',.26,**k0)
            for a in (-1,1): S.caixa(a*(PL_/2+.03),0,.06,.07,PH+.02,.26,'cyg_painel',.22,**k0)
        if not regua: return L_
        with S.nome('regua'):
            S.caixa(0,BASE-.03,-.055,PL_,.035,.13,'cyg_madeira',.20,tex=lambda q:q.pinta(q.face=='topo',nivel=1))
            for i,(a,w,g) in enumerate(((-1.35,.09,3),(-1.22,.13,2),(-.62,.20,3),(.38,.09,4),(.50,.09,2),(1.12,.16,3))): S.caixa(a,BASE+.005,-.055,w,.085,.03,'cyg_linha',.0,tex=lambda q,g=g:fx(q,tudo(q),'cyg_linha',g-(q.face[0]!='frente')),**k0)
    return L_
# o resto da sala -------------------------------------------------------------------------------------------------------------------------------------
def luminaria_foco(S,x,z,y=3.36,teto=4.75,acesa=True,nome='foco'):
    """y = a boca da luminária. É só a peça: a luz redonda no chão é da sala (lugar cygana)."""
    h=lambda v:round(y+v,6)
    with S.nome(nome):
        S.cilindro(x,h(.36),z,.012,round(teto-y-.62,6),'cyg_painel',.3,**k0); S.cilindro(x,h(.29),z,.07,.14,'cyg_painel',.22,**k0)
        dentro=('luz',4) if acesa else ('cyg_painel',1)
        S.cilindro(x,y,z,.36,.31,'cyg_painel',.16,r2=.10,aberto=('base',),tex=lambda q:(q.pinta(q.dentro,cor=dentro),q.pinta(~q.dentro&(q.v<np.maximum(.03,q.fv)),nivel=1)),**k0)
        if acesa: S.cilindro(x,h(.01),z,.15,.06,'luz',aberto=(),tex=lambda q:q.pinta(q.u>-9,cor=('luz',5)),**k0)
def relogio_grande(S,x,z,y=3.02,r=.36,hora=10.17,papel=4,nome='relogio'):
    """hora em decimal (17.983 = 17h59); o plano muda com estado={'relogio': dict(hora=..., t=segundos)}. O ponteiro dos segundos só aparece de perto."""
    CR=r
    def rel(q):
        c=q.face=='topo'; u,v=q.u-CR,q.v-CR; d=np.hypot(u,v); an=np.arctan2(u,v); fx(q,c,'cyg_painel',3); fx(q,c&(d<CR*.88),'cyg_papel',papel); e=np.maximum(q.fu,.011)
        m=np.abs(np.mod(an+np.pi/12,np.pi/6)-np.pi/12)*d; fx(q,c&(d<CR*.82)&(d>CR*.70)&(m<e*.55),'cyg_parede',2)
        h=q.est.get('hora',hora)
        def pont(a,l,g,cor):
            s_,c_=np.sin(a),np.cos(a); p=u*s_+v*c_; r=np.abs(u*c_-v*s_); fx(q,c&(p>-CR*.10)&(p<CR*l)&(r<np.maximum(g,q.fu*.62)),*cor)
        pont(h/12*2*np.pi,.46,.021,('cyg_parede',0)); pont((h%1)*2*np.pi,.74,.013,('cyg_parede',0)); s_=np.floor(q.est.get('t',0.)); pont(((s_+35)%60)/60*2*np.pi,.66,.004,('vermelho',3)) if q.est.get('t') is not None and float(np.median(q.fu))<.022 else None; fx(q,c&(d<np.maximum(.03,q.fu*1.1)),'cyg_parede',0)
    with S.nome(nome),S.em(x,z,y,0): S.cilindro(0,-.04,-.04,CR,.08,'cyg_painel',.25,incl=-90,tex=rel)
def _rascunho(q,n,p=4):
    """Uma folha com o desenho de uma tela: é o que este estúdio faz."""
    f=q.face=='frente'; w,h=float(np.max(q.w)),float(np.max(q.h)); fx(q,f,'cyg_papel',p); fx(q,f&(q.v<np.maximum(q.fv,.01)),'cyg_papel',max(0,p-2)); L=lambda a,b,c,d,n_=1:fx(q,f&q.ret(a*w,b*h,np.maximum(c*w,a*w+q.fu),np.maximum(d*h,b*h+q.fv)),'cyg_parede',n_)
    if n==0: L(.14,.70,.86,.84,3); L(.14,.52,.60,.52); L(.14,.38,.75,.38); L(.14,.16,.44,.27,4)
    elif n==1: L(.14,.48,.44,.84,3); L(.56,.48,.86,.84,4); L(.14,.32,.80,.32); L(.14,.18,.60,.18)
    elif n==2: fx(q,f&(np.abs(np.hypot((q.u-w*.5),(q.v-h*.60))-w*.24)<np.maximum(q.fu*.6,.012)),'cyg_parede',2); L(.22,.16,.78,.24,3)
    else: L(.14,.76,.86,.84,2); [L(.14,.58-i*.16,.80-.12*i,.58-i*.16) for i in range(3)]
def varal_papeis(S,de,para,folhas=(.10,.235,.37,.505),barriga=.34,papel=4,nome='varal'):
    """Corda de `de` a `para` (pontos x, y, z), com uma folha em cada fração de `folhas`."""
    A,B=np.array(de,float),np.array(para,float); pt=lambda u:A+(B-A)*u-np.array([0,barriga*4*u*(1-u),0]); PAP=papel
    with S.nome(nome):
        cabo(S,[tuple(pt(u)) for u in np.linspace(0,1,11)],.021,'cyg_parede',4)
        for i,u in enumerate(folhas): x,y,z=pt(u); S.caixa(x,y-.40,z-.02,.27,.38,.008,'cyg_papel',tex=lambda q,i=i:_rascunho(q,i%4,PAP),tomba=(3,-2,2,-3,2)[i%5],**k0); S.caixa(x,y-.03,z-.03,.03,.05,.02,'cyg_madeira',.3,**k0)
def rascunho_parede(S,x,y,z,n=0,giro=0,papel=4,nome='rascunhos'):
    """n = 0 a 3: qual desenho."""
    with S.nome(nome): S.caixa(x,y,z,.32,.42,.012,'cyg_papel',giro=giro,tex=lambda q:_rascunho(q,n%4,papel),sombra=False)
def mesa_baixa(S,x,z,giro=4,nome='mesa'):
    """Peças com nome: mesa, teclado, telefone (estado toca=1 acende a luz), fone, caneca, caderno."""
    MX,MZ,MH=x,z,.50
    with S.nome(nome),S.em(MX,MZ,0,giro):
        S.caixa(0,MH-.05,0,1.36,.05,.62,'cyg_madeira',.14,tex=lambda q:q.pinta((q.face=='topo')&(np.abs(q.v-.31)<q.fv*.6),nivel=-1))
        for a in (-1,1): S.caixa(a*.60,0,0,.05,MH-.05,.52,'cyg_painel',.20)
        S.caixa(0,.14,.02,1.16,.03,.44,'cyg_madeira',.0)
        for i,(a,w,h,m) in enumerate(((-.42,.05,.21,'cyg_papel'),(-.36,.06,.24,'cyg_parede'),(-.29,.05,.19,'cyg_linha'),(-.22,.07,.22,'cyg_madeira'))): S.caixa(a,.17,.02,w,h,.18,m,.12)
        S.caixa(.24,.17,.0,.40,.16,.30,'papelao',-.10)
    with S.em(MX,MZ,MH,giro):
        def tec(q):
            t=q.face=='topo'; fx(q,t,'cyg_parede',3); u,v=np.mod(q.u-.02,.046),np.mod(q.v-.015,.044); fx(q,t&(q.u>.02)&(q.u<q.w-.02)&(q.v>.015)&(q.v<q.h-.012)&(u>np.minimum(q.fu*.8,.012))&(v>np.minimum(q.fv*.8,.012)),'cyg_papel',4); fx(q,(q.face=='frente'),'cyg_parede',4)
        with S.nome('teclado'): S.caixa(-.04,0,-.10,.50,.028,.19,'cyg_papel',tex=tec)
        with S.nome('telefone',pivo=(.46,0,-.02)):
            S.caixa(.46,0,-.02,.25,.06,.24,'cyg_papel',.12,tex=lambda q:(fx(q,(q.face=='topo')&q.ret(.11,.03,.22,.15)&(np.mod(q.u-.11,.037)>q.fu)&(np.mod(q.v-.03,.04)>q.fv),'cyg_parede',2),fx(q,(q.face=='topo')&q.ret(.11,.17,.22,.215),'vermelho',4 if q.est.get('toca') else 1)))
            with S.nome('fone'): S.caixa(.385,.06,-.02,.065,.05,.27,'cyg_parede',.34)
        with S.nome('caneca'): S.cilindro(-.55,0,.02,.048,.105,'cyg_papel',.10,tex=lambda q:(q.pinta((q.face=='lado')&(np.abs(q.v-.05)<.012),cor=('cyg_parede',2)),fx(q,(q.face=='topo')&(np.hypot(q.u-.048,q.v-.048)<.036),'cyg_madeira',1)))
        with S.nome('caderno'): S.caixa(-.50,0,-.17,.17,.012,.22,'cyg_papel',.12,giro=12,tex=lambda q:fx(q,(q.face=='topo')&q.ret(.02,.03,q.w-.03,q.h-.03)&(np.mod(q.v,.034)<q.fv),'cyg_papel',2))
def bau_livros(S,x,z,nome='bau'):
    with S.nome(nome):
        S.caixa(x,0,z,.66,.44,.52,'cyg_madeira',.06,tex=lambda q:(q.pinta((q.face=='frente')&(np.abs(q.u-q.w/2)<q.fu*.6),nivel=-1),q.pinta((q.face=='frente')&(q.v>q.h-.04),nivel=1)))
        for i,(w,h,m,n) in enumerate(((.07,.30,'cyg_papel',.05),(.05,.27,'cyg_parede',.25),(.08,.33,'cyg_madeira',.2),(.05,.28,'cyg_linha',.1),(.06,.31,'cyg_parede',.1))): S.caixa(round(x-.10,6)+i*.075,.44,round(z+.05,6),w,h,.22,m,n)
def estante_livros(S,x,z,alturas=(1.15,1.62,2.09),nome='estante_esq'):
    """Encostada na parede esquerda: x = a parede, z = o meio dela (2 m de comprimento)."""
    with S.nome(nome):
        for y in alturas: S.caixa(x+.15,y,z,.28,.035,2.0,'cyg_madeira',.12,**k0)
        for j,y in enumerate([round(v+.035,6) for v in alturas]):
            a=round(z-.9,6)
            for i in range(17):
                w=.05+.05*acaso('lv',j,i); 
                if acaso('vao',j,i)<.16: a+=.12; continue
                S.caixa(x+.14,y,a+w/2,.19,.24+.12*acaso('lh',j,i),w,('cyg_papel','cyg_parede','cyg_madeira','cyg_linha','cyg_parede')[int(acaso('lm',j,i)*5)],.18*acaso('lt',j,i),**k0); a+=w+.006
                if a>z+.85: break
def _cacto():
    return desenho('''
...bb.....
..abbc....
..abbc.a..
b.abbc.ac.
bcabbc.ac.
bcabbcaac.
bccbbccc..
.cabbc....
..abbc....
..abbc....
..abbc....
..abcc....
''',dict(a=('cyg_planta',5),b=('cyg_planta',4),c=('cyg_planta',2)))
def cacto_pequeno(S,x,z,y=0.,nome='planta_janela'):
    with S.nome(nome): S.caixa(x,y,z,.17,.13,.15,'cyg_papel',-.05,**k0); S.recorte(*_cacto(),x,y+.13,round(z-.01,6),(5,13),sombra=False)
