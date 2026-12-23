"""Peças prontas, em metros e todas do mesmo jeito: f(S, x, z, giro=0, ...). A frente olha para a câmera (-z) com giro 0;
giro=90 encosta as costas na parede DIREITA (frente para a esquerda), giro=-90 na ESQUERDA, giro=180 de costas para a câmera.
O que fica em cima de algo recebe y (a altura do tampo). Dê nome ao que for mexer: with S.nome('van'): van(S, 1, 6)."""
import sys
from motor import *
import motor, telas, fonte, logo
FIXO={ # rampas usadas aqui; não trocam as que a sala já registrou
 'alvo':['#5A535C','#8A8286','#B3AAA4','#D3C9BA','#E8DFCC','#F6F0E0'],'aco':['#1A1E29','#2A313E','#3F4957','#566270','#75808A','#9AA2A4'],
 'rack':['#07080D','#0F1118','#191C26','#262A36','#3A404C','#59606A'],'led':['#0C2A1E','#1C5A3A','#2E9A58','#5ED07E','#A6F0A8','#E0FFD8'],
 'ambar':['#3A200C','#7A4714','#B87420','#E6A53A','#F8CF72','#FFEFC0'],'compensado':['#241A1C','#46332E','#6E5140','#957052','#B8926A','#D6B68A'],
 'azulao':['#101726','#1B2A44','#29456A','#3D648C','#6189A6','#94B2BE'],'cabo':['#2B2C36','#4A4C57','#70737B','#9A9C9F','#C6C6C0','#ECE9DC'],
 'vidro':['#1B2430','#33424F','#5B7078','#8AA0A2','#B4C6C2','#DCE8E0'],'asfalto':['#17161D','#25242C','#34333B','#45444B','#5A5859','#77736F'],
 'calcada':['#3A3640','#5A545A','#7C7573','#9A918A','#B5AA9E','#CEC3B2'],'tijolo':['#2A1418','#4C2226','#6E332F','#8E4A3C','#AA654F','#C68A6C'],
 'papelao':['#2E1D1A','#573A2B','#80593C','#A87A50','#C69A6A','#DFBD8C'],'reboco':['#3B3540','#625A60','#8B8280','#B0A69C','#CBC0B0','#E3D8C5'],
 'ceu_dia':['#5B86A6','#7BA3B8','#9DBEC8','#BFD5D3','#DCE5DA','#F2EFDF'],'chuva':['#1E2430','#343D4C','#525F6E','#7C8A94','#A9B4B8','#D3DAD8'],
 'rosado':['#33122A','#66203F','#A02F4C','#DA4A61','#EA7580','#F6A9A2'],'creme':['#4A3C40','#83706A','#B9A48A','#D8C7A2','#E8DDBC','#F7F0D8']}
def rampas():
    """Registra as rampas das peças na paleta atual, sem trocar as que já existem. As salas já chamam."""
    for n,c in FIXO.items():
        if n not in NOMES: rampa(n,*c)
rampas()
def fx(q,m,nome,n):
    """Cor fixa: não muda com a luz nem some no filtro."""
    q.pinta(m,soma=.013*(n+1),cor=(nome,n))
def tudo(q): return np.ones(len(q.u),bool)
def _mascara(q,f,m,p,x,y,cor):
    h,w=m.shape; W,H=float(np.max(q.w)),float(np.max(q.h)); x=W/2 if x is None else x; y=H/2 if y is None else y
    c=np.floor((q.u-x)/p+w/2+1e-6).astype(int); l=np.floor((y-q.v)/p+h/2+1e-6).astype(int); k=f&(c>=0)&(c<w)&(l>=0)&(l<h); k[k]=m[l[k],c[k]]; fx(q,k,*cor)
def letreiro(q,f,texto,cor,alt=.3,x=None,y=None,tam='p'):
    """Escreve numa face: alt = altura da maiúscula em metros; (x, y) = centro do texto (o meio da face se faltar). Lê-se se
    alt*f/z >= 7 pixels (fonte 'p') ou 14 ('g')."""
    k=2 if tam=='g' else 1; m=fonte.escreve(texto,tam); _mascara(q,f,m,alt/(7*k),x,(float(np.max(q.h))/2 if y is None else y),cor)
def _nome(marca,nome): return nome or ('LOTUS SQUAD' if marca=='lotus' else marca.upper())
def simbolo_marca(q,f,marca,cor,larg=.5,x=None,y=None,completo=False,px=44,nome=None):
    """Símbolo oficial (ou o logotipo inteiro) numa face, com larg metros. px = pixels do desenho: use larg*f/z arredondado.
    Canal sem logotipo no repositório: sai o nome escrito."""
    if not logo.tem(marca): n=_nome(marca,nome); return letreiro(q,f,n,cor,larg/9 if n=='LOTUS SQUAD' else min(larg*.25,larg*7/fonte.largura(n)),x,y)
    m=logo.completo(marca,px) if completo else logo.simbolo(marca,px); _mascara(q,f,m,larg/px,x,y,cor)

# cabos, rede e técnica -------------------------------------------------------------------------------------------
def cabo(S,pts,larg=.03,mat='preto',nivel=None,tex=None,sombra=False):
    """Cabo por uma linha quebrada de pontos (x, y, z). nivel fixa a cor; larg em metros no meio do caminho.
    Com nome, cresce ao longo do caminho: estado={'cabo': dict(v=0..1)}."""
    p=[S._pil[-1][1]+S._pil[-1][0]@np.array(q,float) for q in pts]; z=max(.3,np.mean([abs(q[2]) for q in p]))
    return S.junta(Cabo(S,p,larg/2/z,mat,tex=tex or ((lambda q:fx(q,tudo(q),mat,nivel)) if nivel is not None else None),sombra=sombra))
def cabo_marca(S,pts,larg=.09,miolo='vermelho',borda=('cabo',5)):
    """O cabo da AtomX: miolo vermelho em três tons com contorno claro. Faça as curvas com cotovelos de 45 graus."""
    def t(q):
        for a,b,c in ((-9,-.6,borda),(-.6,-.2,(miolo,4)),(-.2,.2,(miolo,3)),(.2,.6,(miolo,2)),(.6,9,(borda[0],borda[1]-1))): fx(q,(q.u>=a)&(q.u<b),*c)
    return cabo(S,pts,larg,tex=t)
def rack(S,x,z,giro=0,w=.62,h=2.05,d=.9,semente=1,led='led'):
    """Rack com LEDs. estado={'rack': dict(cores={'led':'vermelho'})} põe em alarme; dict(luz=0) apaga."""
    n=int((h-.12)/.075); tip=[('sw','srv','srv','pat','disco','srv','cego')[int(acaso(semente,i)*7)] for i in range(n)]
    def t(q):
        f=q.face=='frente'; q.pinta(f,cor=('rack',1)); q.pinta(f&q.moldura(0,0,q.w,q.h,.03),cor=('rack',4)); e=(q.face=='esq')|(q.face=='dir'); q.pinta(e&q.moldura(.06,.06,q.w-.06,q.h-.06),nivel=-1); q.pinta(e&(np.abs(q.v-q.h*.52)<q.fv),nivel=-1)
        i=np.floor((q.v-.06)/.075).astype(int); v=(q.v-.06)-i*.075; u=(q.u-.07)/(q.w-.14); m=f&(u>0)&(u<1)&(i>=0)&(i<n)
        for k in range(n):
            a=m&(i==k)
            if not a.any(): continue
            ty=tip[k]; c=np.floor(u*18).astype(int); g=acaso_v(c,k,semente); fx(q,a,'rack',{'cego':1,'pat':2,'sw':2,'srv':3,'disco':2}[ty]); fx(q,a&(v>.075-np.maximum(q.fv,.012)),'rack',4 if ty!='cego' else 2); o=a&(v>.018)&(v<.05)
            if ty=='pat': fx(q,o&(c%2==1),'cabo',4); fx(q,o&(c%4==1),'cabo',2)
            if ty=='sw': fx(q,o&(c%2==0)&(c<14),led,3); fx(q,o&(c%2==0)&(c<14)&(g<.3),led,1); fx(q,o&(c==16),led,4)
            if ty=='srv': fx(q,o&(c%4!=0)&(c<13),'rack',1); fx(q,o&(c==16),led,3)
            if ty=='disco': fx(q,o&(c%3!=0),'rack',4); fx(q,o&(c%3==1)&(v<.03),led,3)
    with S.em(x,z,0,giro): return S.caixa(0,0,d/2,w,h,d,'rack',tex=t)
def bobina(S,x,z,giro=30,r=.27,larg=.24,cor='cabo',disco='compensado',y=0.):
    with S.em(x,z,y+r,giro):
        def dis(q): c=q.face=='topo'; d=np.hypot(q.u-r,q.v-r); fx(q,c&(d>r-q.fv*1.1),disco,4); fx(q,c&(np.abs(d-r*.46)<q.fv*.6),disco,2); fx(q,c&(d<r*.17),'preto',0)
        with S.junto():
            for s in (-1,1): S.cilindro(0,-.0125,s*larg/2,r,.025,disco,-.06,incl=-90,tex=dis)
        S.cilindro(0,-larg/2+.02,0,r*.80,larg-.04,cor,.10,incl=-90,tex=lambda q:q.pinta(np.mod(q.v,.06)<.03,nivel=-1))
def escada(S,x,z,giro=0,h=1.12,degraus=3):
    with S.em(x,z,0,giro):
        a=11; c=h/np.cos(np.radians(a)); av=h*np.tan(np.radians(a))/2; k=dict(sombra=False)
        for s in (-1,1): S.caixa(s*.17,h/2-c/2,av,.035,c,.03,'metal',-.12,incl=-a,**k); S.caixa(s*.20,h/2-c/2,-av,.04,c,.05,'metal',.06,incl=a,**k)
        for i in range(1,degraus+1): S.caixa(0,h*i/(degraus+1),-2*av*(1-i/(degraus+1)),.36,.035,.12,'metal',.02,**k)
        S.caixa(0,h,0,.46,.04,.2,'vermelho',.05)
def caixa_ferramentas(S,x,z,giro=0,y=0.,mat='azulao'):
    with S.em(x,z,y,giro):
        S.caixa(0,0,0,.44,.17,.22,mat,.02,tex=lambda q:q.pinta((q.face=='frente')&(q.ret(.08,q.h-.05,.12,q.h)|q.ret(q.w-.12,q.h-.05,q.w-.08,q.h)),cor=('metal',4))); S.caixa(0,.17,0,.45,.05,.23,mat,.14)
        for s in (-1,1): S.caixa(s*.09,.22,0,.025,.05,.03,'metal')
        S.caixa(0,.27,0,.22,.028,.035,'metal',.1)
def multimetro(S,x,z,y=0.,giro=0):
    def t(q): f=q.face=='frente'; fx(q,f,'ambar',3); fx(q,f&q.ret(.018,.115,q.w-.018,.165),'vidro',4); fx(q,f&(np.hypot(q.u-q.w/2,q.v-.07)<.025),'preto',2); fx(q,f&(np.abs(q.u-q.w/2)<q.fu*.6)&(q.v>.07)&(q.v<.095),'papel',5)
    with S.em(x,z,y,giro): S.caixa(0,0,0,.10,.18,.045,'ambar',tex=t)
def frasco(S,x,z,y=0.,liq='azul',tampa='vermelho',r=.04,h=.14,mat='alvo'):
    S.cilindro(x,y,z,r,h,mat,.05,tex=lambda q:q.pinta((q.face=='lado')&(q.v>h*.25)&(q.v<h*.62),liq)); S.cilindro(x,y+h,z,r*.55,.05,tampa,.05)
def roteador(S,x,z,y=0.,giro=0):
    with S.em(x,z,y,giro):
        S.caixa(0,0,0,.26,.05,.16,'preto',.1,tex=lambda q:[fx(q,(q.face=='frente')&(np.abs(q.u-.05-i*.035)<.007)&(q.v>.02)&(q.v<.035),'led',3) for i in range(4)])
        for a in (-1,1): S.caixa(a*.10,.05,.06,.018,.17,.018,'preto',.1)
def wifi_teto(S,x,z,teto=None,r=.17):
    """Ponto de Wi-Fi redondo no teto, com luz. Com nome: estado={'ap1': dict(luz=0)} apaga."""
    teto=S.teto if teto is None else teto; S.cilindro(x,teto-.05,z,r,.05,'alvo',.1,r2=r*1.1,sombra=False,tex=lambda q:(fx(q,q.face=='base','alvo',3),fx(q,(q.face=='base')&(np.hypot(q.u-r*1.1,q.v-r*1.1)<np.maximum(r*.35,q.fu)),'led',3)))
def cone(S,x,z,h=.5): S.caixa(x,0,z,.34,.03,.34,'preto',.05); S.cilindro(x,.03,z,.13,h,'vermelho',.12,r2=.03,tex=lambda q:q.pinta((q.v>h*.38)&(q.v<h*.62),'papel'))

# escritório ------------------------------------------------------------------------------------------------------
def mesa_escritorio(S,x,z,giro=0,w=1.4,d=.7,h=.74,mat='alvo',gaveta=1):
    """Painéis laterais e gaveteiro (gaveta: 1 à direita, -1 à esquerda, 0 sem). A frente é o lado de quem senta."""
    with S.em(x,z,0,giro):
        S.caixa(0,h-.05,0,w,.05,d,mat,.04)
        for a in (-1,1): S.caixa(a*(w/2-.03),0,0,.05,h-.05,d-.06,mat,.05)
        S.caixa(0,.30,d/2-.06,w-.12,h-.35,.03,mat,-.27)
        def g(q):
            f=q.face=='frente'
            for k in (1,2): q.pinta(f&q.fioh(q.h*k/3),nivel=-1)
            for k in range(3): q.pinta(f&q.ret(q.w*.34,q.h*(k+.62)/3,q.w*.66,q.h*(k+.62)/3+q.fv),cor=('preto',2))
        if gaveta: S.caixa(gaveta*(w/2-.25),.06,-.02,.36,h-.13,d-.14,mat,.07,tex=g)
def mesa_redonda(S,x,z,r=.45,h=.74,mat='madeira',toalha=None):
    if toalha: S.cilindro(x,h*.45,z,r+.03,h*.55,toalha,.02,tex=lambda q:q.pinta((q.face=='lado')&(np.mod(q.u,.16)<q.fu),nivel=-1),r2=r); S.cilindro(x,0,z,.05,h*.5,'preto')
    else: S.cilindro(x,h-.04,z,r,.04,mat,.05); S.cilindro(x,.03,z,.04,h-.07,'metal'); S.cilindro(x,0,z,r*.5,.03,'metal',-.05)
def cadeira_giratoria(S,x,z,giro=0,mat='preto',tom=.10,h=.41):
    """Giro 0: encosto do lado da câmera (quem senta olha para longe). Giro 180: quem senta olha para a câmera."""
    with S.em(x,z,0,giro):
        with S.junto(): S.caixa(0,.08,0,.60,.045,.06,'metal',-.04); S.caixa(0,.08,0,.06,.045,.60,'metal',-.04)
        for a,b in ((-.28,0),(.28,0),(0,-.28),(0,.28)): S.caixa(a,0,b,.06,.075,.05,'preto',-.05)
        S.caixa(0,.12,0,.065,h-.11,.065,'metal'); S.caixa(0,h,.02,.46,.075,.44,mat,tom); S.caixa(0,h+.03,-.225,.07,.14,.03,'metal',.05); S.caixa(0,h+.13,-.23,.42,.27,.055,mat,tom,tex=lambda q:q.pinta((q.face=='frente')&q.ret(.04,.045,q.w-.04,q.h-.045),nivel=-1))
def notebook(S,x,z,y=.74,giro=0,w=.38,h=.25,incl=-12,tela='ligada'):
    """Notebook com a TELA virada para a câmera (giro 0). estado={nome: dict(tela='erro', v=0)}; telas em telas.py. Giro 180 mostra a tampa."""
    with S.em(x,z,y,giro):
        S.caixa(0,0,-.12,w,.02,.26,'metal',0,tex=lambda q:(q.pinta((q.face=='topo')&q.ret(.03,.09,q.w-.03,q.h-.03),cor=('preto',2)),q.pinta((q.face=='topo')&q.ret(.03,.09,q.w-.03,q.h-.03)&(np.mod(q.v,.045)<q.fv),cor=('cinza',3))))
        S.caixa(0,.02,.03,w,h,.018,'metal',tex=lambda q:(fx(q,q.face=='frente','preto',1),telas.pinta_tela(q,q.face=='frente',q.est.get('tela',tela),q.est.get('v',0.),.015)),incl=incl)
def monitor(S,x,z,y=.74,giro=0,w=.56,h=.34,tela='ligada'):
    with S.em(x,z,y,giro):
        S.caixa(0,0,.02,.22,.015,.16,'preto',.1); S.caixa(0,.01,.05,.05,.14,.03,'preto',.05); S.caixa(0,.11,0,w,h,.035,'preto',.05,tex=lambda q:(fx(q,q.face=='frente','preto',2),telas.pinta_tela(q,q.face=='frente',q.est.get('tela',tela),q.est.get('v',0.),.02)))
def gabinete(S,x,z,y=0.,giro=0,aberto=False,led='led'):
    """Computador de mesa. aberto=True tira a lateral (face esquerda de quem olha a frente) e mostra placa e ventoinha."""
    def t(q):
        f=q.face=='frente'; q.pinta(f&q.ret(.03,q.h-.12,q.w-.03,q.h-.04),nivel=1); q.pinta(f&q.ret(.03,.05,q.w-.03,.20)&(np.mod(q.v,.03)<q.fv),nivel=-1); fx(q,f&(np.hypot(q.u-q.w/2,q.v-.27)<np.maximum(q.fu,.012)),led,3)
        if aberto: e=q.face=='esq'; m=e&q.ret(.03,.03,q.w-.03,q.h-.03); fx(q,m,'verde',2); d=np.hypot(q.u-.14,q.v-.30); fx(q,m&(d<.085),'preto',1); an=np.arctan2(q.v-.30,q.u-.14)+q.est.get('giro_ventoinha',0.); fx(q,m&(d<.075)&(np.mod(an,1.2566)<.6),'metal',3); fx(q,m&(d<.022),'metal',5); fx(q,m&q.ret(.24,.22,.30,.40),'vermelho',3); fx(q,m&q.ret(.05,.06,q.w-.06,.13),'metal',2)
    with S.em(x,z,y,giro): S.caixa(0,0,0,.19,.44,.42,'preto',.12,tex=t)
def teclado(S,x,z,y=.74,giro=0,mat='preto'):
    with S.em(x,z,y,giro): S.caixa(0,0,0,.40,.02,.14,mat,.1,tex=lambda q:q.pinta((q.face=='topo')&((np.mod(q.u,.04)<q.fu)|(np.mod(q.v,.04)<q.fv)),nivel=-1)); S.caixa(.28,0,0,.06,.025,.09,mat,.14)
def hd(S,x,z,y=.74,giro=0,ok=2):
    """Torre de backup com quatro marcadores; estado: dict(ok=0..4)."""
    def t(q):
        f=q.face=='frente'; fx(q,f&q.ret(.03,.10,q.w-.03,q.h-.03),'preto',0); n=q.est.get('ok',ok); a,b=(.24-.06)/2,(.32-.13)/2
        for i in range(4): u,v=.03+(i%2)*a,.10+(1-i//2)*b; m=f&q.ret(u+.012,v+.012,u+a-.012,v+b-.012); fx(q,m,*(('vermelho',3) if i<n else ('metal',2))); fx(q,m&(np.abs(q.v-v-b*.42-(np.abs(q.u-u-a*.42)-.012))<q.fu*.7),*(('alvo',5) if i<n else ('metal',2)))
    with S.em(x,z,y,giro): S.caixa(0,0,0,.24,.32,.22,'alvo',.10,tex=t)
def telefone_fixo(S,x,z,y=.74,giro=0,mat='preto'):
    """Telefone de mesa; o fone é o grupo 'fone': estado={'fone': dict(visivel=False)} tira do gancho."""
    with S.em(x,z,y,giro):
        S.caixa(0,0,0,.22,.05,.20,mat,.10,tex=lambda q:(fx(q,(q.face=='topo')&q.ret(.10,.02,.20,.12)&(np.mod(q.u,.03)>q.fu)&(np.mod(q.v,.03)>q.fv),'papel',3),fx(q,(q.face=='topo')&q.ret(.10,.14,.20,.18),'vidro',3)))
        with S.nome('fone'): S.caixa(-.07,.05,0,.05,.035,.22,mat,.2)
def celular(S,x,z,y=.74,giro=0,deitado=True,tela='mensagens'):
    """Celular na mesa. estado: dict(aceso=1) acende a tela do deitado. Na mão do personagem, use objeto= do Ator."""
    with S.em(x,z,y,giro):
        if deitado: S.caixa(0,0,0,.08,.012,.16,'preto',tex=lambda q:fx(q,(q.face=='topo')&q.ret(.008,.012,q.w-.008,q.h-.012),*(('vidro',5) if q.est.get('aceso') else ('preto',1))))
        else: S.caixa(0,0,0,.10,.20,.014,'preto',incl=-12,tex=lambda q:telas.pinta_tela(q,q.face=='frente',q.est.get('tela',tela),q.est.get('v',0.),.008))
def papeis(S,x,z,y=.74,giro=8,n=3):
    with S.em(x,z,y):
        for i in range(n): S.caixa(.01*i,.008*i,-.008*i,.21,.008,.29,'papel',.05,giro=giro+i*7,tex=lambda q:q.pinta((q.face=='topo')&q.ret(.03,.03,q.w-.03,q.h-.05)&(np.mod(q.v,.045)<q.fv),nivel=-1))
def folha(S,img,x,z,y=0.,w=.42,h=None,giro=0,em_pe=False,mask=None):
    """Um desenho (h,w,3) como folha: deitada no chão ou na mesa, ou em pé (cartaz, com z = face da parede). Dê nome para mover."""
    a,b=img.shape[:2]; h=h or w*a/b
    with S.em(x,z,y,giro):
        if em_pe: return S.caixa(0,0,-.008,w,h,.012,'papel',tex=lambda q:q.imagem(q.face=='frente',img,mask),sombra=False)
        return S.caixa(0,0,0,w,.008,h,'papel',tex=lambda q:q.imagem(q.face=='topo',img,mask),sombra=False)
def caixa_papelao(S,x,z,giro=0,w=.45,h=.34,d=.36,y=0.,aberta=False,etiqueta=True):
    def t(q):
        f=q.face=='frente'; tp=q.face=='topo'
        if not aberta: q.pinta((np.abs(q.u-q.w/2)<.03)&(tp|(f&(q.v>q.h-.09))),cor=('papelao',5)); q.pinta(tp&(np.abs(q.v-q.h/2)<q.fv*.6),nivel=-1)
        else: fx(q,tp&q.ret(.02,.02,q.w-.02,q.h-.02),'papelao',0)
        if etiqueta: q.pinta(f&q.ret(q.w*.60,q.h*.18,q.w*.88,q.h*.46),cor=('papel',4)); q.pinta(f&q.ret(q.w*.64,q.h*.30,q.w*.84,q.h*.30+q.fv),cor=('preto',2))
    with S.em(x,z,y,giro):
        S.caixa(0,0,0,w,h,d,'papelao',tex=t)
        if aberta:
            for s in (-1,1): S.caixa(s*(w/2+.075),h-.045,0,.17,.012,d,'papelao',.08,tomba=-s*35); S.caixa(0,h-.05,s*(d/2+.07),w,.012,.16,'papelao',.03,incl=s*35)
def bebedouro(S,x,z,giro=0):
    with S.em(x,z,0,giro):
        S.caixa(0,0,0,.32,.95,.32,'alvo',.03,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.05,.60,q.w-.05,.85),'cinza',2),fx(q,(q.face=='frente')&q.ret(.09,.76,.13,.82),'azul',4),fx(q,(q.face=='frente')&q.ret(q.w-.13,.76,q.w-.09,.82),'vermelho',4)))
        S.cilindro(0,.95,0,.06,.05,'vidro',0,r2=.13); S.cilindro(0,1.0,0,.135,.30,'vidro',.12,tex=lambda q:(q.pinta((q.face=='lado')&(np.abs(q.v-.15)<q.fv),nivel=-1),q.pinta((q.face=='lado')&(q.v>.22),nivel=1))); S.cilindro(0,1.30,0,.135,.03,'vidro',.05,r2=.09)
def estante_caixas(S,x,z,giro=0,w=.9,h=1.95,d=.38,niveis=5,mat='alvo',semente=1,cores=('cinza','vermelho','preto','papelao')):
    """Estante já arrumada com caixas e pastas, por sorteio fixo."""
    it=[]
    for i in range(niveis):
        l=[]; a=.02; k=0
        while a<w-.27:
            r=acaso(semente,i,k); m=cores[int(acaso(semente,i,k,'c')*len(cores))]; k+=1
            if r<.45: l.append((.25,.20+.05*acaso(semente,i,k,'h'),m,.05,'caixa')); a+=.25
            elif r<.8: l+=[(.085,.27,m,.05,'pasta')]*3; a+=.255
            else: l.append((.15,.1,'x',0,'vao')); a+=.15
        it.append(l)
    estante(S,x,z,w,h,d,niveis,mat,it,giro)
def gaveteiro(S,x,z,giro=0,w=1.2,h=.98,d=.40,col=4,lin=5,mat='alvo'):
    """Costas em z."""
    def t(q):
        f=q.face=='frente'; a,b=q.w/col,q.h/lin; i,j=np.floor(q.u/a).astype(int),np.floor(q.v/b).astype(int); u,v=q.u-i*a,q.v-j*b
        fx(q,f,mat,3); fx(q,f&(acaso_v(i,j,2)>.6),mat,4); q.pinta(f&(np.abs(u-a/2)<a*.18)&(np.abs(v-b*.55)<np.maximum(q.fv*.6,.006)),cor=('preto',2)); q.pinta(f&((u<q.fu)|(v<q.fv)),cor=('preto',3))
    with S.em(x,z,0,giro): S.caixa(0,0,-d/2,w,h,d,mat,.02,tex=t)
def prateleira(S,x,y,z,giro=0,w=.7,d=.24,mat='alvo',itens=((.17,.22,'preto',.1),(.04,0,'',0),(.12,.28,'metal',-.02),(.12,.20,'vermelho',.05),(.02,0,'',0),(.10,.14,'preto',.15))):
    """Prateleira com as costas em z (a face da parede). itens = (largura, altura, rampa, tom)."""
    with S.em(x,z,y,giro):
        S.caixa(0,0,-d/2,w,.045,d,mat,.05); a=-w/2+.05
        for lw,lh,m,t in itens:
            if m: S.caixa(a+lw/2,.045,-d/2,lw-.01,lh,d*.7,m,t,tex=lambda q:q.pinta((q.face=='frente')&q.ret(q.fu,q.h*.45,q.w-q.fu,q.h*.45+np.maximum(q.fv,.02)),'papel',soma=.05))
            a+=lw
def banco(S,x,z,h=.62,r=.19,mat='preto'): S.cilindro(x,0,z,r*1.02,.035,'metal',-.08,r2=r*.9); S.cilindro(x,.035,z,.028,h-.12,'metal',.05); S.cilindro(x,.20,z,r*.80,.025,'metal',.05,furo=r*.68,sombra=False); S.cilindro(x,h-.065,z,r,.065,mat,.04)
def poltrona(S,x,z,giro=0,r=.42,alt=.76,mat='alvo',almofada='cinza',tom=-.06):
    """Poltrona redonda; com giro 0 a abertura olha para a câmera."""
    A=112; b=.17; e=.075
    with S.em(x,z,0,giro+180):
        S.cilindro(0,0,0,r*.60,.03,'metal',-.1); S.cilindro(0,.03,0,.045,b,'metal',-.1)
        with S.junto(): S.cilindro(0,b,0,r*.62,.08,mat,tom-.1,r2=r*.86); S.cilindro(0,b+.08,0,r*.86,.10,mat,tom,r2=r)
        S.cilindro(0,b+.18,0,r-e-.005,.11,almofada,.04)
        with S.junto():
            S.cilindro(0,b+.18,0,r,alt-b-.18,mat,tom,arco=(-A,A),furo=r-e,aberto=('base',)); S.cilindro(0,b+.18,0,r-e,alt-b-.18,mat,tom-.05,arco=(-A,A),aberto=('topo','base'))
            for s in (-1,1): a=np.radians(s*A); S.cilindro(np.sin(a)*(r-e/2),b+.18,-np.cos(a)*(r-e/2),e/2,alt-b-.18,mat,tom)
def sofa(S,x,z,giro=0,w=1.7,mat='cinza',lugares=2):
    with S.em(x,z,0,giro):
        for a in (-1,1):
            for b in (-1,1): S.caixa(a*(w/2-.1),0,b*.3,.05,.12,.05,'nogueira')
        with S.junto(): S.caixa(0,.12,.05,w,.20,.75,mat,-.04); S.caixa(0,.30,.34,w,.50,.18,mat); [S.caixa(a*(w/2-.08),.30,-.02,.16,.28,.72,mat,.02) for a in (-1,1)]
        c=(w-.32)/lugares; [S.caixa(-w/2+.16+c*(i+.5),.32,-.05,c-.01,.13,.62,mat,.06) for i in range(lugares)]
def lixeira(S,x,z,r=.14,h=.32,mat='preto'): S.cilindro(x,0,z,r*.8,h,mat,.08,r2=r,aberto=('topo',)); S.cilindro(x,h*.7,z,r*.9,.01,'papel',-.1)
def extintor(S,x,z,y=.45): S.cilindro(x,y,z,.075,.38,'vermelho',.05,tex=lambda q:q.pinta((q.face=='lado')&(q.v>.12)&(q.v<.24),'papel')); S.cilindro(x,y+.38,z,.03,.07,'preto',.1)
def impressora(S,x,z,y=.74,giro=0,papel=True,mat='alvo'):
    """Impressora de mesa. Com nome: estado dict(sai=0..1) empurra a folha para fora, dict(aceso=0/1) a luz da tampa."""
    with S.em(x,z,y,giro):
        S.caixa(0,0,0,.48,.24,.40,mat,.02,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.06,.07,q.w-.06,.12),'preto',1),fx(q,(q.face=='frente')&q.ret(q.w-.12,.16,q.w-.05,.20),*(('led',3) if q.est.get('aceso',1) else ('preto',2)))))
        if papel: S.caixa(0,.24,.10,.34,.16,.03,'papel',.02,incl=-14); S.caixa(0,.075,-.24,.30,.01,.20,'papel',.1,tex=None)
def ar_condicionado(S,x,y,z,giro=0,w=.9):
    with S.em(x,z,y,giro): S.caixa(0,0,-.11,w,.28,.22,'alvo',.04,tex=lambda q:(q.pinta((q.face=='frente')&(np.abs(q.v-.07)<np.maximum(q.fv*.6,.012)),cor=('cinza',2)),q.pinta((q.face=='frente')&q.ret(q.w-.12,.20,q.w-.09,.225),cor=('led',3))))
def relogio(S,x,y,z,giro=0,r=.2,hora=10.2,mat='preto'):
    """Relógio na parede (z = face da parede). hora em horas (17.67 = 17h40); estado: dict(hora=...)"""
    def t(q):
        c=q.face=='topo'; q.pinta(c&(np.hypot(q.u-r,q.v-r)<r*.82),'papel',tom=.9); h=q.est.get('hora',hora)
        for a,l in ((h/12*2*np.pi,.45),((h%1)*2*np.pi,.68)): fx(q,c&q.risco(r,r,r+np.sin(a)*r*l,r+np.cos(a)*r*l),'preto',1)
    with S.em(x,z,y,giro): S.cilindro(0,-.03,-.03,r,.06,mat,.1,incl=-90,tex=t)
def quadro(S,x,y,z,giro=0,w=.8,h=.6,mat='preto',moldura='metal',tex=None,texto=None,cor=('papel',5),alt=.10,sombra=True):
    """Quadro, cartaz ou lousa numa parede qualquer (z = face da parede). texto com | quebra linha.
    Na parede ESQUERDA (giro=-90) use sombra=False: a luz da sala vem de fora dela e a sombra do quadro cairia solta no meio do piso."""
    def t(q):
        f=q.face=='frente'; q.pinta(~f,moldura); q.pinta(f&q.moldura(0,0,q.w,q.h,.03),moldura); tex and tex(q)
        if texto: L=texto.split('|'); [letreiro(q,f,l,cor,alt,y=h/2+((len(L)-1)/2-i)*alt*1.7) for i,l in enumerate(L)]
    with S.em(x,z,y,giro): S.caixa(0,0,-.025,w,h,.05,mat,tex=t,sombra=sombra)
def placa_marca(S,x,y,z,marca,giro=0,larg=1.3,escala_px=None,mat='preto',cor=('papel',5),completo=True,moldura='metal',nome=None,sombra=True):
    """Placa na parede com o logotipo oficial em pixels ou, para quem não tem, `nome` escrito (sombra: ver quadro). escala_px = pixels de largura do desenho;
    por padrão, o da distância z vista da câmera original: chegue com a câmera e ele continua fiel."""
    px=escala_px or int(np.clip(round(larg*.8*S.f/max(z,1)),44,140))
    if logo.tem(marca) and not escala_px and larg*.8*S.f/max(z,1)<43: print(f'AVISO: a placa {marca} a {z:.1f} m com {larg} m de largura fica pequena demais e o símbolo se parte; use larg>={44*z/S.f/.8:.1f} ou chegue a câmera',file=sys.stderr)
    if logo.tem(marca): m=logo.completo(marca,px) if completo else logo.simbolo(marca,px); a=larg*.8*m.shape[0]/m.shape[1]
    else: a=larg*.16; n=_nome(marca,nome)
    def t(q): f=q.face=='frente'; q.pinta(~f,moldura); q.pinta(f&q.moldura(0,0,q.w,q.h,.03),moldura); simbolo_marca(q,f,marca,cor,larg*.8,completo=completo,px=px) if logo.tem(marca) else letreiro(q,f,n,cor,larg*.8/9.5 if n=='LOTUS SQUAD' else min(larg*.17,larg*.8*7/fonte.largura(n)))
    with S.em(x,z,y,giro): S.caixa(0,0,-.03,larg,a+larg*.2,.06,mat,tex=t,sombra=sombra)
def balcao(S,x,z,giro=0,w=2.2,h=1.05,d=.6,mat='nogueira',tampo='alvo',faixa='vermelho'):
    with S.em(x,z,0,giro):
        S.caixa(0,.09,0,w,h-.14,d,mat,.02,tex=lambda q:(q.pinta((q.face!='topo')&(np.mod(q.u,.12)<q.fu),nivel=-1),q.pinta((q.face!='topo')&(np.abs(q.v-(h-.24))<np.maximum(q.fv*.6,.012)),cor=(faixa,3)))); S.caixa(0,0,.03,w-.08,.09,d-.06,'preto'); S.caixa(0,h-.05,-.02,w+.08,.05,d+.10,tampo,.05)
def porta_parede(S,x,z,giro=0,w=.9,h=2.1,mat='nogueira',batente='cinza',nome='porta',texto=None,tex=None,fora=None):
    """Porta em qualquer parede (z = face da parede), com fundo escuro pintado: abre com estado={nome: 0..1} (negativo abre para o outro
    lado), sem precisar de vão. fora=(rampa, nível) troca o escuro por uma cor, por exemplo o céu."""
    def t(q):
        f=(q.face=='frente')|(q.face=='tras'); q.pinta(f&q.moldura(.1,.95,q.w-.1,q.h-.12),nivel=-1); q.pinta(f&q.moldura(.1,.12,q.w-.1,.85),nivel=-1); tex and tex(q)
        if texto: letreiro(q,q.face=='frente',texto,('papel',5),.09,y=1.6)
    def buraco(q):
        f=q.face=='frente'; v=q.v/q.h; a=np.abs(q.u-q.w/2)/q.w; fx(q,tudo(q),*(fora or ('preto',1)))
        if not fora: fx(q,f&(v<.16)&(a<.5-v*.9),'cinza',1); fx(q,f&(v>=.16)&(a<.36)&(v<.9),'cinza',0)
    with S.em(x,z,0,giro):
        with S.junto():
            for a in (-1,1): S.caixa(a*(w/2+.04),0,-.03,.08,h+.08,.06,batente)
            S.caixa(0,h,-.03,w,.08,.06,batente)
        S.caixa(0,0,-.003,w,h,.006,'preto',tex=buraco,sombra=False)
        with S.nome(nome,pivo=(-w/2,0,-.02)): S.caixa(0,0,-.02,w,h,.024,mat,tex=t); S.caixa(w/2-.1,1.0,-.05,.11,.03,.04,'metal',.2)
    S.controles[nome]=lambda v:{nome:dict(giro=80*v)}
def porta_vidro(S,x,z,giro=0,w=1.6,h=2.2,mat='preto',nome='porta_vidro',fundo=('vidro',3)):
    """Porta de correr de vidro, duas folhas: estado={nome: 0..1}. Aberta mostra o que há atrás (faça um vão)."""
    def t(q): f=(q.face=='frente')|(q.face=='tras'); fx(q,f,*fundo); k=np.mod(q.u-q.v*.55,.9); fx(q,f&(k<.16),fundo[0],fundo[1]+1); fx(q,f&(k>.22)&(k<.27),fundo[0],fundo[1]+1); q.pinta(f&q.moldura(0,0,q.w,q.h,.05),mat,tom=.4); q.pinta(~f,mat)
    with S.em(x,z,0,giro):
        with S.junto(): S.caixa(0,h,0,w+.16,.12,.12,mat); [S.caixa(a*(w/2+.04),0,0,.08,h,.12,mat) for a in (-1,1)]
        for a,n in ((-1,nome+'_e'),(1,nome+'_d')):
            with S.nome(n): S.caixa(a*w/4,0,a*.02,w/2,h,.03,'vidro',tex=t); S.caixa(a*.07,.95,-.05,.03,.35,.03,'metal',.2)
    r=S._pil[-1][0]@giro_m(giro)@np.array([1,0,0]); S.controles[nome]=lambda v:{nome+'_e':dict(x=-r[0]*w*.46*v,z=-r[2]*w*.46*v),nome+'_d':dict(x=r[0]*w*.46*v,z=r[2]*w*.46*v)}
def janela(S,x,y,z,giro=0,w=1.2,h=1.2,colunas=2,linhas=2,mat='preto',vidro=None,cores=(('ceu_dia',4),('ceu_dia',3),('ceu_dia',2),('ceu_dia',1))):
    """Janela de encostar na parede, sem vão: o vidro é pintado (faixas de céu de baixo para cima, em `cores`; ou vidro(q, f)).
    Para ver o céu de verdade, com chuva, use janela_esq e os vãos do cômodo."""
    def t(q):
        f=q.face=='frente'
        if vidro: return vidro(q,f)
        for i,c in enumerate(cores): fx(q,f&(q.v>(0,.35,.62,.85)[i]*q.h),*c)
        q.pinta(f&(np.mod(q.u-q.v*.55,1.1)<.12),nivel=1)
    with S.em(x,z,y,giro):
        S.caixa(0,0,-.01,w,h,.02,'vidro',tex=t,sombra=False)
        with S.junto():
            for i in range(colunas+1): S.caixa(-w/2+i*w/colunas,-.03,-.04,.05,h+.06,.05,mat,.1)
            for i in range(linhas+1): S.caixa(0,i*h/linhas-.025,-.04,w,.05,.05,mat,.1)
        S.caixa(0,-.09,-.08,w+.14,.05,.16,'papel',-.1)
def torno(S,x,y,z,perfil,mat,tom=0.,tex=None,sombra=True):
    """Peça de torno: perfil = [(altura, raio), ...] de baixo para cima."""
    with S.junto():
        for (a,r0),(b,r1) in zip(perfil,perfil[1:]): S.cilindro(x,y+a,z,r0,b-a,mat,tom,tex,r2=r1,sombra=sombra)
def vaso_redondo(S,x,z,y=0.,r=.2,h=.34,mat='alvo'): torno(S,x,y,z,[(0,r*.55),(h*.12,r*.80),(h*.30,r*.97),(h*.5,r),(h*.70,r*.93),(h*.88,r*.76),(h*.93,r*.72)],mat,-.04); S.cilindro(x,y+h*.93,z,r*.78,h*.07,mat,.10); S.cilindro(x,y+h-.004,z,r*.62,.01,'nogueira',-.2)
LEQUE=[(-78,.80,0),(74,.82,0),(-30,1.0,0),(22,1.06,0),(-54,.98,0),(50,.98,0),(-4,.92,1),(-64,.60,1),(62,.58,1),(-34,.70,1),(34,.72,1),(6,.62,2),(-20,.42,2),(24,.36,2)]
def _redonda(e,L_,fr,larg,leque,mat):
    L=L_*e; m0=int(L*1.1+fr*e)+3; t=Tela(2*m0+1,m0+int(fr*e)+3); cx,cy=m0+.5,m0+.5; yy,xx=np.mgrid[0:t.h,0:t.w]+.5; R=max(2.5,fr*e); PL=motor.PAL[NOMES.index(mat)]
    for cam in (0,1,2):
        F=[(np.radians(a*larg),c*L) for a,c,k in leque if k==cam]
        for a,c in F:
            for j in range(60): v=j/59; b=a*(.45+.55*v); t.ponto(cx+np.sin(b)*c*v,cy-np.cos(b)*c*v,mat,(1,2,3)[cam])
        for a,c in F:
            px,py=cx+np.sin(a)*c,cy-np.cos(a)*c; dx,dy=xx-px,yy-py; b=a*1.15; u=dx*np.sin(b)-dy*np.cos(b); v=dx*np.cos(b)+dy*np.sin(b); q=R*(.92+.06*cam); m=np.hypot(u,v/.80)/q<1; luz=(-dx*.7-dy)/q; base=(.40,.50,.58)[cam]-.08*(a>.5)
            n=np.digitize(np.where(luz>.42,base+.17,np.where(luz<-.55,base-.17,base)),CORTES)
            if R>4: n=np.where((np.abs(v)<.55)&(u<q*.45),np.maximum(n-1,0),n)
            f=(np.hypot(dx-1,dy-1)/q<1.02)&~m&t.m; t.img[f]=PL[1 if cam else 0]; t.img[m]=PL[n][m]; t.m|=m
    return t.img,t.m,(cx,cy)
def _escala(S,x,y,z): return S.f/max(.8,(S._pil[-1][1]+S._pil[-1][0]@np.array([x,y,z],float))[2])
def planta_redonda(S,x,z,y=0.,alt=1.2,r=.2,h=.34,fr=.10,larg=1.,leque=LEQUE,mat='verde',vaso='alvo'):
    """Folhas redondas em vaso bojudo; redesenhada quando a câmera chega perto."""
    vaso_redondo(S,x,z,y,r,h,vaso); e=_escala(S,x,y,z); f=lambda k:_redonda(e*k,alt-h,fr,larg,leque,mat); i,m,a=f(1.); S.recorte(i,m,x,y+h+.01,z-.001,a,refaz=f)
def anel_luz(S,x,y,z,r=.6,l=.08,h=.06,teto=None):
    teto=teto or S.teto
    with S.junto(): S.cilindro(x,y,z,r,h,'branco',-.1,furo=r-l,sombra=False,tex=lambda q:[q.pinta(q.face=='base',cor=('luz',5)),q.pinta(q.face=='lado',cor=('branco',3))]); S.cilindro(x,y,z,r-l,h,'luz',aberto=('topo','base'),sombra=False,tex=lambda q:q.pinta(q.face=='lado',cor=('luz',3)))
    S.cilindro(x,teto-.05,z,.15,.05,'cinza',.05,sombra=False)
    for a in (75,195,315): cabo(S,[(x+np.sin(np.radians(a))*(r-l/2),y+h,z-np.cos(np.radians(a))*(r-l/2)),(x,teto-.05,z)],.012,'cinza',4)
def lampada_pendente(S,x,z,y=2.4,teto=None,forca=.35,raio=2.4):
    """Bulbo aceso num fio. Com nome, estado={'lamp1': dict(luz=0..1)} apaga e acende: uma fila acende com tempos diferentes."""
    teto=teto or S.teto; S.cilindro(x,y+.16,z,.008,max(.05,teto-y-.16),'preto',sombra=False); S.cilindro(x,y+.10,z,.03,.06,'preto',.1,sombra=False); S.cilindro(x,y,z,.05,.10,'luz',sombra=False,r2=.035,tex=lambda q:q.pinta(tudo(q),cor=('luz',5))); S.lampada(x,y,z,forca,raio)
def luminaria_tubo(S,x,z,y=None,w=1.5,giro=0,forca=.25,raio=3.5):
    """Calha de luz no teto (galpão, corredor). Com nome acende e apaga por estado dict(luz=...)."""
    y=(S.teto-.06) if y is None else y
    with S.em(x,z,y,giro): S.caixa(0,0,0,w,.06,.20,'metal',sombra=False,tex=lambda q:q.pinta(q.face=='base',cor=('luz',5))); S.lampada(0,-.05,0,forca,raio)
def luminaria_pe(S,x,z,h=1.5,mat='creme',forca=.4,raio=2.2):
    """Abajur de pé."""
    S.cilindro(x,0,z,.15,.03,'preto',.1); S.cilindro(x,.03,z,.014,h-.25,'preto',.1); S.cilindro(x,h-.25,z,.20,.27,mat,r2=.12,sombra=False,tex=lambda q:(fx(q,tudo(q),'luz',3),fx(q,q.v<.09,'luz',4))); S.lampada(x,h-.2,z,forca,raio)
def janela_redonda(S,x,y,z,giro=0,r=.6,mat='branco',vidro=None):
    """De encostar na parede, com vidro pintado (noite com luzes)."""
    def t(q):
        c=q.face=='topo'
        if vidro: return vidro(q,c)
        fx(q,c,'azul',1); fx(q,c&(q.v<r*.9),'azul',0); i,j=np.floor(q.u/.05).astype(int),np.floor(q.v/.05).astype(int); fx(q,c&(q.v<r*.85)&(acaso_v(i,j,4)>.8),'luz',2); fx(q,c&(np.hypot(q.u-r*1.4,q.v-r*1.45)<r*.13),'luz',4)
    with S.em(x,z,y,giro):
        S.cilindro(0,-.01,-.02,r,.02,'azul',incl=-90,tex=t,sombra=False); S.cilindro(0,-.05,-.05,r+.07,.10,mat,.05,incl=-90,arco=(-180,180),furo=r-.01,aberto=('base',),sombra=False)
        with S.junto(): S.caixa(0,-r,-.05,.045,2*r,.03,mat,sombra=False); S.caixa(0,-.022,-.05,2*r,.045,.03,mat,sombra=False)

# rua -------------------------------------------------------------------------------------------------------------
def poca(S,x,z,rx=.7,rz=.4,semente=1):
    """Poça que espelha as peças, o céu e os personagens."""
    px,_,pz=S._pil[-1][1]+S._pil[-1][0]@np.array([x,0,z],float)
    def raio(X,Z): a=np.arctan2(Z-pz,X-px); return np.hypot((X-px)/rx,(Z-pz)/rz)/(.80+.10*np.sin(a*3+semente)+.07*np.sin(a*5+semente*2.))
    p=vazar(S.caixa(x,.002,z,2*rx,.006,2*rz,'chuva',.12,tex=lambda q:q.pinta(raio(q.x,q.z)>1-np.maximum(q.fv/rz,.03),cor=('chuva',4)),sombra=False),lambda P:raio(P[:,0],P[:,2])>1); p.espelho=3; return p
def poste(S,x,z,h=4.6,braco=.9,mat='aco',aceso=False):
    S.cilindro(x,0,z,.09,.35,mat,-.05); S.cilindro(x,.3,z,.05,h-.3,mat,0); S.caixa(x+braco/2,h-.06,z,abs(braco)+.05,.05,.05,mat); S.caixa(x+braco,h-.13,z,.36,.08,.16,mat,.1,tex=lambda q:fx(q,q.face=='base',*(('luz',5) if aceso else ('metal',3))))
    if aceso: S.lampada(x+braco,h-.3,z,.45,4.5)
def arvore(S,x,z,alt=3.6,copa=1.1,semente=1,mat='verde'):
    S.cilindro(x,0,z,.09,alt-copa*1.2,'nogueira',.05,r2=.06)
    def f(e):
        L=copa*e; n=int(L*2.6)+4; t=Tela(n,n,semente); c=n/2; g=np.random.default_rng(semente); yy,xx=np.mgrid[0:n,0:n]+.5; PL=motor.PAL[NOMES.index(mat)]
        for cam,(k,b) in enumerate(((9,.26),(9,.42),(8,.56))):
            for i in range(k): a=g.uniform(0,6.283); d=g.uniform(.2,.75-.12*cam); px,py=c+np.cos(a)*d*L-cam*L*.06,c+np.sin(a)*d*L*.8-cam*L*.10; q=L*g.uniform(.30,.42); m=np.hypot(xx-px,(yy-py)*1.1)<q; s=((xx-px)*-.6+(yy-py)*-.8)/q; t.img[m]=PL[np.digitize(np.where(s>.35,b+.16,np.where(s<-.45,b-.16,b)),CORTES)][m]; t.m|=m
        return t.img,t.m,(c,n*.80)
    e=_escala(S,x,0,z); i,m,a=f(e); S.recorte(i,m,x,alt-copa*1.2,z,a,refaz=lambda k:f(e*k))
def _roda(S,a,b,r,esp=.22):
    def t(q): d=np.hypot(q.u-r,q.v-r); f=(q.face=='topo')|(q.face=='base'); fx(q,f&(d<r*.58),'metal',4); fx(q,f&(d<r*.22),'metal',2); an=np.arctan2(q.v-r,q.u-r)+q.est.get('roda',0.); fx(q,f&(d<r*.5)&(d>r*.26)&(np.mod(an,1.571)<.35),'metal',2)
    p=S._põe('cil',a,r-esp/2,b,esp,(r,r,esp),'preto',.10,t,True,None,0,-90,0,arco=None,furo=0.,aberto=()); return p
def van(S,x,z,giro=0,mat='alvo',faixa='vermelho',texto=None,cor_texto=None,nome='van'):
    """Furgão de 4,2 m, comprido no eixo x, frente para +x com giro 0 (texto nas duas laterais). Anda com estado={nome: dict(x=metros,
    roda=metros/.33)}; portas de trás com estado={nome+'_porta': 0..1}."""
    W,Hh=1.8,2.1
    def lado(q):
        f=(q.face=='frente')|(q.face=='tras'); a=q.face=='frente'; u=np.where(a,q.u,3.1-q.u); q.pinta(f&(np.abs(q.v-.42)<.07),cor=(faixa,3)); q.pinta(f&((np.abs(u-1.35)<q.fu*.6)|(np.abs(u-2.35)<q.fu*.6))&(q.v>.1),nivel=-1); fx(q,f&(u>1.44)&(u<1.53)&(q.v>.62)&(q.v<.67),'preto',2); q.pinta(f&(np.hypot(u-.75,q.v+.02)<.40),cor=('preto',1))
        if texto: letreiro(q,f,texto,cor_texto or (faixa,3),min(.30,1.9/len(texto)),x=1.55,y=1.12)
    def cab(q):
        f=(q.face=='frente')|(q.face=='tras'); u=np.where(q.face=='frente',q.u,.92-q.u); v=f&(u>.12)&(u<.80)&(q.v>.74)&(q.v<1.40); d=q.face=='dir'; w_=d&q.ret(.12,.72,q.w-.12,1.45); fx(q,w_,'vidro',3); fx(q,w_&(np.mod(q.u-q.v*.5,1.2)<.18),'vidro',5); fx(q,v,'vidro',2); fx(q,v&(np.mod(u-q.v*.5,.6)<.12),'vidro',4); q.pinta(f&(np.abs(q.v-.42)<.07),cor=(faixa,3)); q.pinta(f&(u<q.fu),nivel=-1); q.pinta(f&(np.hypot(u-.25,q.v+.02)<.40),cor=('preto',1))
    with S.nome(nome,pivo=(x,0,z)),S.em(x,z,0,giro):
        with S.junto(): S.caixa(-.55,.30,0,3.1,Hh-.30,W,mat,.0,tex=lado); S.caixa(1.46,.30,0,.92,1.62,W,mat,.0,tex=cab)
        S.caixa(1.98,.30,0,.24,.60,W,mat,.05,tex=lambda q:(fx(q,(q.face=='dir')&(q.v>.32)&(q.v<.48)&((q.u<.32)|(q.u>q.w-.32)),'luz',4),fx(q,(q.face=='dir')&q.ret(.45,.16,q.w-.45,.40),'preto',2),q.pinta(((q.face=='frente')|(q.face=='tras'))&(np.abs(q.v-.42)<.07),cor=(faixa,3)))); S.caixa(2.12,.22,0,.10,.16,W+.02,'preto',.1); S.caixa(-2.12,.22,0,.08,.14,W+.02,'preto',.1)
        for a in (-1.35,1.25):
            for b in (-1,1): _roda(S,a,b*(W/2-.10),.33)
        S.caixa(-2.105,.34,0,.01,Hh-.42,W-.12,'preto',tex=lambda q:(fx(q,tudo(q),'preto',1),fx(q,(q.v<.5)&(q.u>.2)&(q.u<.8),'papelao',3),fx(q,(q.v<.8)&(q.u>.95)&(q.u<1.45),'papelao',2)),sombra=False)
        for s,n in ((-1,nome+'_porta_a'),(1,nome+'_porta_b')):
            with S.nome(n,pivo=(-2.11,0,s*W/2)): S.caixa(-2.125,.34,s*W/4,.03,Hh-.42,W/2-.03,mat,.05,tex=lambda q:fx(q,(q.face=='esq')&q.ret(.14,1.0,q.w-.14,1.45),'vidro',2))
    S.controles[nome+'_porta']=lambda v:{nome+'_porta_a':dict(giro=-105*v),nome+'_porta_b':dict(giro=105*v)}
def caminhao(S,x,z,giro=0,mat='azulao',bau='alvo',faixa=None,texto=None,nome='caminhao'):
    """Caminhão de baú, 6 m, frente para +x."""
    def b(q):
        f=(q.face=='frente')|(q.face=='tras'); q.pinta(f&(np.mod(q.u,.7)<q.fu),nivel=-1)
        if faixa: q.pinta(f&(np.abs(q.v-.4)<.10),cor=(faixa,3))
        if texto: letreiro(q,f,texto,(faixa or 'vermelho',3),.38,y=1.35)
    def c(q): f=(q.face=='frente')|(q.face=='tras'); u=np.where(q.face=='frente',q.u,1.5-q.u); v=f&(u>.35)&(u<1.2)&(q.v>1.05)&(q.v<1.7); fx(q,v,'vidro',2); fx(q,v&(np.mod(u-q.v*.5,.6)<.12),'vidro',4); fx(q,(q.face=='dir')&q.ret(.15,1.05,q.w-.15,1.75),'vidro',3); fx(q,(q.face=='dir')&(q.v>.25)&(q.v<.42)&((q.u<.4)|(q.u>q.w-.4)),'luz',4); q.pinta(f&(np.abs(u-.28)<q.fu*.6),nivel=-1)
    with S.nome(nome,pivo=(x,0,z)),S.em(x,z,0,giro):
        S.caixa(-.85,.75,0,4.3,2.3,2.1,bau,tex=b); S.caixa(-.3,.55,0,5.4,.2,1.0,'preto',.05); S.caixa(2.15,.45,0,1.5,1.95,2.0,mat,tex=c); S.caixa(2.93,.35,0,.12,.25,2.0,'preto',.1)
        for a in (-2.2,-1.3,2.15):
            for d in (-1,1): _roda(S,a,d*.92,.42,.26)
def carro(S,x,z,giro=0,mat='azulao',nome='carro'):
    def corpo(q):
        f=(q.face=='frente')|(q.face=='tras'); q.pinta(f&((np.abs(q.u-1.35)<q.fu*.6)|(np.abs(q.u-2.35)<q.fu*.6)),nivel=-1)
        for c in (.75,3.15): q.pinta(f&(np.hypot(q.u-c,q.v-.03)<.38),cor=('preto',1))
        fx(q,(q.face=='dir')&(q.v>.25)&(q.v<.40)&((q.u<.35)|(q.u>q.w-.35)),'luz',4); fx(q,(q.face=='esq')&(q.v>.25)&(q.v<.40)&((q.u<.35)|(q.u>q.w-.35)),'vermelho',3)
    def vid(q): f=q.face!='topo'; m=f&(q.v>.05)&(q.v<q.h-.06); fx(q,m,'vidro',2); fx(q,m&(np.mod(q.u-q.v*.5,.7)<.1),'vidro',4); q.pinta(((q.face=='frente')|(q.face=='tras'))&(np.abs(q.u-q.w*.5)<.04),mat,tom=.5)
    with S.nome(nome,pivo=(x,0,z)),S.em(x,z,0,giro):
        with S.junto(): S.caixa(0,.28,0,3.9,.50,1.66,mat,.02,tex=corpo); S.caixa(-.15,.78,0,2.0,.48,1.45,mat,.05,tex=vid)
        for a in (-1.2,1.2):
            for b in (-1,1): _roda(S,a,b*.74,.31,.20)
def fachada(S,x,z,w=5,h=4.5,mat='reboco',texto=None,cor=('vermelho',3),placa='preto',alt=.32,vaos=(),tijolo=False,esp=.3,y_placa=None):
    """Parede de prédio, com a face da rua em z. vaos = [(x0,y0,x1,y1)] em metros a partir do centro x: buracos de verdade. texto vira placa."""
    def t(q):
        f=q.face=='frente'
        if tijolo: fi=np.floor(q.y/.12); q.pinta(f&(q.grade(q.y,q.fv,.12)|(np.mod(q.x+.13*np.mod(fi,2),.26)<q.fu)),nivel=-1)
        else: q.pinta(f&(q.grade(q.y,q.fv,1.1,0,.6)),nivel=-1)
        q.pinta(f&(q.y<.35),cor=('cinza',2)); q.pinta(f&(np.abs(q.y-.36)<q.fv),cor=('cinza',4))
    a=x-w/2; k=dict(tex=t)
    with S.junto():
        for x0,y0,x1,y1 in sorted(vaos):
            x0+=x; x1+=x
            if x0-a>1e-6: S.caixa((a+x0)/2,0,z+esp/2,x0-a,h,esp,mat,**k)
            if y0>0: S.caixa((x0+x1)/2,0,z+esp/2,x1-x0,y0,esp,mat,**k)
            S.caixa((x0+x1)/2,y1,z+esp/2,x1-x0,h-y1,esp,mat,**k); a=x1
        if x+w/2-a>1e-6: S.caixa((a+x+w/2)/2,0,z+esp/2,x+w/2-a,h,esp,mat,**k)
    S.caixa(x,h,z+esp/2-.05,w+.1,.14,esp+.2,'cinza',.05)
    if texto: S.caixa(x,h-1.15 if y_placa is None else y_placa,z-.07,fonte.largura(texto)*alt/7+alt*1.4,alt*2.1,.14,placa,tex=lambda q:(letreiro(q,q.face=='frente',texto,cor,alt),q.pinta((q.face=='frente')&q.moldura(0,0,q.w,q.h,.03),nivel=1)))
def interior(S,x0,x1,z0,z1,h=2.7,mat='reboco',piso='cinza',luz=True):
    """Sala simples atrás de uma fachada, para o que se vê pelos vãos: fundo, lados, piso, teto e uma calha de luz."""
    x=(x0+x1)/2; z=(z0+z1)/2; k=dict(sombra=False); S.caixa(x,0,z1,x1-x0,h,.05,mat,-.05,**k); S.caixa(x,-.001,z,x1-x0,.004,z1-z0,piso,.05,**k); S.caixa(x,h,z,x1-x0,.05,z1-z0,mat,-.15,**k)
    for a in (x0,x1): S.caixa(a,0,z,.05,h,z1-z0,mat,-.10,**k)
    if luz: luminaria_tubo(S,x,z,h-.06)
def reflexos(S,x,y,z,w,h,giro=0,passo=1.2,larg=.14,inclina=.5,nivel=4):
    """Vidro transparente de vitrine ou janela: só as faixas de reflexo aparecem; o resto deixa ver o que há atrás."""
    R,d=S._pil[-1]; d0=d+R@np.array([x,y,z],float); u=R@giro_m(giro)@np.array([1.,0,0])
    with S.em(x,z,y,giro): p=S.caixa(0,0,0,w,h,.012,'vidro',tex=lambda q:fx(q,tudo(q),'vidro',nivel),sombra=False)
    return vazar(p,lambda P:np.mod((P-d0)@u+w/2-(P[:,1]-d0[1])*inclina,passo)>larg)
def toldo(S,x,y,z,w=2.2,d=.9,cor='vermelho',outra='papel'):
    """Toldo listrado preso na fachada (z = face da parede)."""
    S.caixa(x,y-.16,z-d/2+.02,w,.04,d*1.06,cor,.05,incl=-20,tex=lambda q:q.pinta(np.mod(q.u,.4)<.2,outra)); S.caixa(x,y-.42,z-d+.03,w,.16,.03,cor,.05,tex=lambda q:q.pinta(np.mod(q.u,.4)<.2,outra))
def banco_praca(S,x,z,giro=0):
    with S.em(x,z,0,giro):
        for a in (-.6,.6): S.caixa(a,0,0,.06,.42,.36,'aco')
        for i in range(3): S.caixa(0,.42,-.14+i*.13,1.5,.04,.11,'madeira',.1)
        for i in range(2): S.caixa(0,.52+i*.13,.22,1.5,.10,.03,'madeira',.05)
def guarda_corpo(S,x0,x1,z,h=1.05,mat='metal',passo=.5,y=0.):
    S.caixa((x0+x1)/2,y+h,z,abs(x1-x0),.05,.05,mat,.05); S.caixa((x0+x1)/2,y+h*.5,z,abs(x1-x0),.03,.03,mat)
    for i in range(int(abs(x1-x0)/passo)+1): S.caixa(min(x0,x1)+i*passo,y,z,.04,h,.04,mat)
def caixa_dagua(S,x,z,r=.7,h=1.0,y=.4): S.cilindro(x,y,z,r*.9,h,'azulao',.12,r2=r,tex=lambda q:q.pinta((q.face=='lado')&(np.mod(q.v,.25)<q.fv),nivel=-1)); S.cilindro(x,y+h,z,r*1.04,.16,'azulao',.2,r2=r*.6); S.caixa(x,0,z,1.2,y,1.2,'cinza')
def antena(S,x,z,h=2.6,mat='metal'):
    S.cilindro(x,0,z,.03,h,mat,.05)
    for i in range(4): S.caixa(x,h-.15-i*.22,z,.7-i*.08,.03,.03,mat,.1)
def palete(S,x,z,giro=0,caixas=3):
    with S.em(x,z,0,giro):
        for a in (-.45,0,.45): S.caixa(a,0,0,.1,.1,.95,'compensado',-.08)
        for i in range(5): S.caixa(0,.1,-.42+i*.21,1.1,.03,.14,'compensado',.05)
        for i in range(caixas): S.caixa((i%2-.5)*.54,.13+(i//2)*.42,.02*(i%3-1),.50,.40,.55,'papelao',.03*(i%2),tex=lambda q:(q.pinta((q.face!='topo')&(np.abs(q.v-.2)<.03),cor=('papelao',5)),q.pinta((q.face=='topo')&(np.abs(q.u-q.w/2)<.03),cor=('papelao',5))))
def exterior(S,chao='calcada',ladrilho=.6,larg=16,longe=30,rua=None,rampa_ceu='ceu_dia',cidade_=True):
    """Chão de fora e céu. chao = rampa; rua=(z0, z1) abre uma faixa de asfalto com meio-fio. A sombra alcança mais longe."""
    def t(q): q.pinta(np.array([-.05,0,0,.03])[(acaso_v(np.floor(q.x/ladrilho).astype(int),np.floor(q.z/ladrilho).astype(int),2)*4).astype(int)]!=0,soma=.02); q.pinta((q.grade(q.x,q.fu,ladrilho)|q.grade(q.z,q.fv,ladrilho))&(q.z<14),nivel=-1)
    k=dict(sombra=False); S.alcance=7.
    def ped(z0,z1): S.caixa(0,-.12,(z0+z1)/2,larg,.12,z1-z0,chao,-.04,tex=t if ladrilho else None,**k)
    if rua: ped(-3,rua[0]); ped(rua[1],longe); S.caixa(0,-.24,sum(rua)/2,larg,.12,rua[1]-rua[0],'asfalto',.0,tex=lambda q:q.pinta((np.abs(q.z-sum(rua)/2)<.06)&(np.mod(q.x,2.)<1.1),cor=('papel',3)),**k); [S.caixa(0,-.12,z,larg,.125,.14,'cinza',.12,**k) for z in (rua[0]-.07,rua[1]+.07)]
    else: ped(-3,longe)
    S.ceu=cidade(S.cx,int(S.hz)+4,[(-99,(rampa_ceu,5)),(12,(rampa_ceu,4)),(34,(rampa_ceu,3)),(66,(rampa_ceu,2)),(104,(rampa_ceu,1))],[('vidro',4,34,9),('vidro',3,22,7)] if cidade_ else [],janelas=('vidro',3)); S.livre=dict(x=(-6,6),y=(.2,6),z=(-2.5,longe))
