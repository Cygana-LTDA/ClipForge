"""Relógios, bilhetes e o balcão de uma relojoaria. O lugar em que eles nasceram está em acervo/lugares/relojoaria.py.
mostrador(q, f, cx, cy, r, hora) pinta um relógio em qualquer face, dentro da textura de um móvel. Chame cores() antes de usar um móvel em outra sala; os de parede ficam na parede z = 3,5."""
from salas import *
FICHAS=[
 {'id': 'relogio_de_parede', 'nome': 'relógio de parede', 'resumo': 'relógio redondo de parede; a hora vem do estado', 'canal': 'livre', 'cores': 'relogios.cores'},
 {'id': 'cuco', 'resumo': 'cuco de madeira: a porta abre e o pássaro sai', 'canal': 'livre', 'cores': 'relogios.cores'},
 {'id': 'pendulo', 'nome': 'pêndulo', 'resumo': 'pêndulo de latão que balança pelo estado', 'canal': 'livre', 'cores': 'relogios.cores'},
 {'id': 'relogio_de_pendulo', 'nome': 'relógio de pêndulo', 'resumo': 'relógio de caixa comprida, com vidro e pêndulo', 'canal': 'livre', 'cores': 'relogios.cores'},
 {'id': 'quadro_de_bilhetes', 'resumo': 'quadro de cortiça com seis bilhetes que se riscam e um bilhete final', 'canal': 'livre', 'cores': 'relogios.cores'},
 {'id': 'balcao_de_vidro', 'nome': 'balcão de vidro', 'resumo': 'balcão de relojoaria com vitrine de relógios de pulso', 'canal': 'livre', 'cores': 'relogios.cores'},
 {'id': 'luz_de_mesa', 'nome': 'luminária de mesa', 'resumo': 'luminária de latão com cúpula, para cima do balcão', 'canal': 'livre', 'cores': 'relogios.cores'},
 {'id': 'telefone_de_fio', 'resumo': 'telefone antigo de disco, preto e latão', 'canal': 'livre', 'cores': 'relogios.cores'},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'relogio_de_parede': {'args': [0, 1.4, 0.4]},
 'cuco': {'args': [0, 0, 1.4]},
 'pendulo': {'args': [0, 1.4, 0.3, 0.05, 'pend0', 3.4]},
 'relogio_de_pendulo': {'args': [0, 1.0, 'pend4']},
 'quadro_de_bilhetes': {'args': [], 'sala': {'esq': -4, 'dir': 4, 'fundo': 3.5}},
 'balcao_de_vidro': {'args': []},
 'luz_de_mesa': {'args': []},
 'telefone_de_fio': {'args': [], 'camera': {'y': 1.6, 'incl': -10}},
}

Z=3.5; TAMPO=.80; ELE=(.28,2.52); APARELHO=(-.20,2.05); CUCOS=((-.88,2.52),(.98,2.42),(-.42,3.42),(.80,3.36))
QUADRO=(-1.30,.98,.86,.98)      # x, y, largura e altura do quadro de bilhetes
BILHETES=('SITE','CÂMERA','REDE','E-MAIL','PC','BACKUP')
def mostrador(q,f,cx,cy,r,h,aro='rl_latao',numeros=True):
    """Pinta um relógio na face, nas medidas do mundo: aro, fundo creme, marcas e ponteiros na hora h."""
    a,b=q.x-cx,q.y-cy; d=np.hypot(a,b); p=float(np.median(q.fv)); e=max(r*.17,p*1.3); f=f&(d<r)
    if not f.any(): return
    q.pinta(f,aro,soma=.10); q.pinta(f&(d<r-e),cor=('rl_creme',4)); q.pinta(f&(d<r-e)&((a-b)<-r*.55),cor=('rl_creme',5)); q.pinta(f&(d<r-e)&(d>r-e-p)&(a+b<0),cor=('rl_creme',2))
    if numeros and r/p>9:
        for k in range(12): t=k*np.pi/6; R=(r-e)*.82; q.pinta(f&(np.abs(a-R*np.sin(t))<p*(1.05 if k%3==0 else .55))&(np.abs(b-R*np.cos(t))<p*(1.05 if k%3==0 else .55)),cor=('rl_tinta',1))
    for t,c,w in ((2*np.pi*h/12,.50,1.15 if r/p>14 else .62),(2*np.pi*(h%1),.76,.62)):
        s,o=np.sin(t),np.cos(t); u=a*s+b*o; q.pinta(f&(u>-r*.08)&(u<(r-e)*c+p*.4)&(np.abs(a*o-b*s)<p*w),cor=('rl_tinta',0))
def espalha(n=150,semente=7):
    """Onde vão os relógios pequenos: dos maiores para os menores, sem encostar uns nos outros nem nas peças grandes."""
    g=np.random.default_rng(semente); L=[]; fora=[(x,y+.12,.33) for x,y in CUCOS]+[(x,y-.18,.17) for x,y in CUCOS]+[(.18,2.86,.44),(-.98,3.30,.22),(-.98,3.62,.2),(1.22,1.62,.20),(1.22,1.36,.2),(.24,1.36,.27),(.24,1.12,.24)]      # os dois últimos: parede limpa atrás da cabeça dele
    def livre(x,y,r):
        if QUADRO[0]-r-.03<x<QUADRO[0]+QUADRO[2]+r+.03 and QUADRO[1]-r<y<QUADRO[1]+QUADRO[3]+r+.03: return False
        return all(np.hypot(x-a,y-b)>r+c+.018 for a,b,c in fora+[l[:3] for l in L])
    for r0,r1,m,k in ((.150,.185,700,13),(.105,.14,1500,30),(.066,.095,4000,n)):
        c=0
        for _ in range(m):
            x,y,r=g.uniform(-1.9,1.9),g.uniform(.95,4.1),g.uniform(r0,r1)
            if c<k and livre(x,y,r): L.append((x,y,r,int(g.integers(0,4)),float(g.normal(0,.035)))); c+=1
    return L
PEQUENOS=espalha()
def relogio_de_parede(S,x,y,r,aro='rl_latao',fundo=.07,n='relogios'):
    with S.nome(n): S.cilindro(x,y-fundo/2,Z-fundo/2-.005,r,fundo,aro,.05,incl=-90,tex=lambda q:mostrador(q,q.face=='topo',x,y,r,q.est.get('hora',8.)))
def cuco(S,i,x,y):
    """Casinha com porta no alto. O pássaro mora dentro da caixa e sai para a frente."""
    zc=Z-.09
    def frente(q):
        f=q.face=='frente'; a,b=q.x-x,q.y-(y+.33); q.pinta(f&(np.mod(q.u,.06)<q.fu),nivel=-1); mostrador(q,f,x,y+.125,.098,q.est.get('hora',8.),'rl_escura')
    with S.junto():
        with S.nome('relogios'): S.caixa(x,y,zc,.30,.26,.18,'rl_madeira',.02,tex=frente)
        for k in range(4): S.caixa(x,y+.26+k*.045,zc,.30-.075*k,.046,.17,'rl_madeira',.02)
    with S.nome(f'porta_cuco{i}'): S.caixa(x,y+.258,zc-.10,.125,.130,.022,'rl_escura',tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.010,.0,q.w-.010,q.h-.010),*(('rl_tinta',0) if q.est.get('aberta') else ('rl_vinho',3))),fx(q,(q.face=='frente')&(np.abs(q.u-q.w/2)<q.fu*.55)&(q.v<q.h-.01),'rl_tinta',0) if not q.est.get('aberta') else None),sombra=False)
    for s in (-1,1): S.caixa(x+s*.098,y+.335,zc-.02,.27,.035,.27,'rl_escura',.10,tomba=-s*41)
    with S.nome(f'passaro{i}'),S.junto():
        S.caixa(x,y+.262,zc+.01,.030,.012,.14,'rl_latao',.05,sombra=False); S.caixa(x,y+.274,zc-.02,.084,.066,.095,'rl_petroleo',.12,sombra=False,tex=lambda q:fx(q,(q.face=='frente')&(np.abs(q.u-q.w/2)<.022)&(q.v<.046),'rl_creme',4))
        S.caixa(x,y+.336,zc-.045,.070,.056,.066,'rl_petroleo',.18,sombra=False,tex=lambda q:(fx(q,(q.face=='frente')&(q.v>.024)&(q.v<.044)&(np.abs(np.abs(q.u-q.w/2)-.021)<.010),'rl_creme',5),fx(q,(q.face=='frente')&(q.v>.028)&(q.v<.040)&(np.abs(np.abs(q.u-q.w/2)-.019)<.005),'rl_tinta',0)))
        S.caixa(x,y+.345,zc-.090,.026,.018,.040,'rl_latao',.24,sombra=False)
    for s,c in ((-1,.26),(1,.36)): S.cilindro(x+s*.07,y-c,Z-.10,.005,c,'rl_latao',sombra=False); S.cilindro(x+s*.07,y-c-.09,Z-.10,.018,.10,'rl_escura',.10,r2=.030,sombra=False)
    pendulo(S,x,y+.02,.23,.034,f'pend{i}',Z-.06)
def pendulo(S,x,y,l,r,nome,z):
    with S.nome(nome,pivo=(x,y,z)): S.caixa(x,y-l,z,.012,l,.010,'rl_latao',.05,sombra=False); S.cilindro(x,y-l-.01,z-.008,r,.016,'rl_latao',.18,incl=-90,sombra=False)
def relogio_de_pendulo(S,x,y,nome,w=.27,h=.66):
    """Caixa comprida com vidro e pêndulo."""
    def t(q):
        f=q.face=='frente'; v=f&q.ret(.035,.035,q.w-.035,h-.27); fx(q,v,'rl_tinta',1); fx(q,v&(np.abs((q.u-.05)-(q.v-.10)*.35)<.012),'rl_escura',3); q.pinta(f&q.moldura(.025,.025,q.w-.025,h-.26),'rl_latao',soma=.05); mostrador(q,f,x,y+h-.135,w*.40,q.est.get('hora',8.))
    with S.nome('relogios'): S.caixa(x,y,Z-.06,w,h,.12,'rl_madeira',.0,tex=t)
    S.caixa(x,y+h,Z-.07,w+.06,.045,.16,'rl_escura',.10); S.caixa(x,y-.03,Z-.07,w+.04,.03,.15,'rl_escura',.06); pendulo(S,x,y+h-.27,.22,.042,nome,Z-.135)
def quadro_de_bilhetes(S):
    """«LIGAR PRA LOTUS»: um bilhete por chamado do ano, todos riscados. riscos = quantos já estão riscados."""
    x,y,w,h=QUADRO; S.caixa(x+w/2,y,Z-.02,w,h,.04,'rl_escura',.10,sombra=False)
    def cortica(q): f=q.face=='frente'; s=acaso_v(np.floor(q.u/.022).astype(int),np.floor(q.v/.022).astype(int),5); q.pinta(f&(s>.90),nivel=1); q.pinta(f&(s<.07),nivel=-1)
    S.caixa(x+w/2,y+.03,Z-.045,w-.06,h-.06,.012,'rl_cortica',.02,tex=cortica,sombra=False)
    S.caixa(x+w/2,y+h-.175,Z-.058,w-.12,.115,.010,'rl_creme',.10,tex=lambda q:letreiro(q,q.face=='frente','LIGAR PRA LOTUS',('rl_vinho',2),.052),sombra=False)
    for i,txt in enumerate(BILHETES):
        cx,cy=x+.235+.39*(i%2),y+h-.42-.235*(i//2)
        def t(q,i=i,txt=txt):
            f=q.face=='frente'; letreiro(q,f,txt,('rl_tinta',0),.075 if len(txt)<3 else .054,y=.078)
            if q.est.get('riscos',6)>i: e=max(float(np.median(q.fv))*.9,.007); fx(q,f&(np.abs((q.v-.078)-(q.u-q.w/2)*(.22 if i%2 else -.18))<e)&(np.abs(q.u-q.w/2)<q.w*.44),'rl_risco',4)
            fx(q,f&(np.abs(q.u-q.w/2)<.013)&(np.abs(q.v-.158)<.011),'rl_risco',3)
        with S.nome('bilhetes'): S.caixa(cx,cy,Z-.058,.33,.175,.010,'rl_creme',.10-.03*(i%3==1),tex=t,sombra=False)
    def fim(q): f=q.face=='frente'; fx(q,f&q.moldura(.012,.012,q.w-.012,q.h-.012,.012),'rl_risco',3); letreiro(q,f,'DIZER',('rl_tinta',0),.060,y=.215); letreiro(q,f,'OBRIGADO',('rl_risco',3),.075,y=.095); fx(q,f&(np.hypot(q.u-q.w/2,q.v-q.h+.030)<.017),'rl_risco',4)
    with S.nome('bilhete_final'): S.caixa(x+w/2+.012,y+.268,Z-.066,.74,.30,.006,'rl_escura',-.1,sombra=False); S.caixa(x+w/2,y+.285,Z-.085,.74,.30,.012,'rl_creme',.14,tex=fim,sombra=False)
def balcao_de_vidro(S):
    """Balcão com vitrine de relógios de pulso e o nome da loja."""
    w,z,d=3.4,2.05,.46
    def t(q):
        f=q.face=='frente'; v=f&(q.v>.12)&(q.v<.60); fx(q,v,'rl_vinho',1); fx(q,v&(np.abs(q.v-.36)<.016),'rl_latao',3); fx(q,v&(q.v<.36)&(q.v>.33),'rl_vinho',0)
        for v0 in (.17,.41):
            u=np.mod(q.u+(.09 if v0>.3 else 0),.18)-.09; b=q.v-v0-.075; fx(q,v&(np.abs(u)<.017)&(np.abs(b)<.075),'rl_couro',3); fx(q,v&(np.hypot(u,b)<.040),'rl_latao',4); fx(q,v&(np.hypot(u,b)<.028),'rl_creme',5); fx(q,v&(np.abs(u)<q.fu*.55)&(b>-.002)&(b<.022),'rl_tinta',0); fx(q,v&(np.abs(b)<q.fv*.55)&(u>-.002)&(u<.018),'rl_tinta',0)
        for k in (.55,1.95): fx(q,v&(np.abs((q.u-k)-(q.v-.36)*.55)<.022),'rl_vinho',3)
        fx(q,f&((np.abs(q.v-.12)<.012)|(np.abs(q.v-.60)<.012)),'rl_latao',3); letreiro(q,f,'RELOJOARIA',('rl_latao',5),.075,y=.685)
    S.caixa(0,0,z,w,TAMPO-.04,d,'rl_madeira',.02,tex=t); S.caixa(0,TAMPO-.04,z,w+.06,.04,d+.07,'rl_escura',.16)
    S.caixa(.34,TAMPO,z+.02,.46,.010,.30,'rl_petroleo',.04,sombra=False)      # o pano de trabalho e um relógio aberto
    S.cilindro(.34,TAMPO+.01,z,.062,.022,'rl_latao',.10,tex=lambda q:(fx(q,(q.face=='topo')&(np.hypot(q.x-.34,q.z-z)<.047),'rl_creme',4),fx(q,(q.face=='topo')&(np.abs(np.hypot(q.x-.352,q.z-z+.004)-.020)<.007),'rl_latao',2)))
    for a,b,r in ((.20,.04,.026),(.47,-.05,.020),(.235,-.075,.015)): S.cilindro(a,TAMPO+.01,z+b,r,.008,'rl_latao',.14,sombra=False)
    S.caixa(.50,TAMPO+.01,z+.04,.15,.010,.012,'rl_vinho',.16,giro=35,sombra=False)
def luz_de_mesa(S,x=.70,z=2.02):
    """Luminária de latão com cúpula. estado={'abajur': dict(luz=0..1)}."""
    with S.nome('abajur'): S.cilindro(x,TAMPO,z,.085,.022,'rl_latao',.06); S.cilindro(x,TAMPO+.02,z,.011,.30,'rl_latao',.10); S.cilindro(x,TAMPO+.27,z,.155,.125,'rl_petroleo',.10,r2=.075,sombra=False,tex=lambda q:(fx(q,(q.face=='lado')&(q.v<.018),'luz',5),fx(q,q.face=='base','luz',5))); S.lampada(x-.10,TAMPO+.22,z-.05,.24,1.3)
def telefone_de_fio(S):
    """Telefone antigo de disco, preto e latão. O fone é 'fone_no_gancho'."""
    x,z=APARELHO
    with S.nome('aparelho'),S.em(x,z,TAMPO,0):
        with S.junto(): S.caixa(0,0,0,.235,.040,.19,'rl_tinta',.10); S.caixa(0,.040,.012,.190,.045,.15,'rl_tinta',.14); S.caixa(0,.085,.030,.130,.040,.09,'rl_tinta',.14)
        with S.em(0,-.082,.060,0,-52): S.cilindro(0,0,0,.062,.014,'rl_latao',.08,sombra=False,tex=lambda q:(fx(q,(q.face=='topo')&(np.hypot(q.u-.062,q.v-.062)<.022),'rl_creme',5),[fx(q,(q.face=='topo')&(np.hypot(q.u-.062-.041*np.sin(k*.6),q.v-.062-.041*np.cos(k*.6))<.0085),'rl_tinta',0) for k in range(9)]))
        for s in (-1,1): S.caixa(s*.055,.125,.030,.022,.035,.05,'rl_latao',.10)
        with S.nome('fone_no_gancho'),S.junto(): S.caixa(0,.158,.030,.25,.030,.036,'rl_tinta',.18); [S.cilindro(s*.112,.118,.030,.036,.045,'rl_tinta',.12,r2=.028) for s in (-1,1)]

def cores():
    rampa('rl_parede','#1C0F12','#33191A','#4F2822','#6B3A2A','#875036','#A56B45'); rampa('rl_madeira','#24120F','#472318','#6F3B22','#965630','#BC7A42','#DCA35E'); rampa('rl_escura','#160B0C','#2B1614','#43241C','#5E3626','#7C4C32','#9C6844')
    rampa('rl_latao','#3A200E','#6B4018','#A06A22','#CF9A36','#EEC65E','#FFEAA4'); rampa('rl_creme','#6E5444','#A08262','#C9AB80','#E4CC9E','#F4E4BE','#FFF6DC'); rampa('rl_tinta','#120C10','#241A1E','#382A2E','#54434A','#75636A','#9A8A8E')
    rampa('rl_petroleo','#081C1E','#0F3032','#1A4A4A','#2A6864','#468A80','#74AE9E'); rampa('rl_vinho','#1E080E','#3A0E18','#5C1824','#822632','#A84044','#CC6A62'); rampa('rl_cortica','#4A2C1C','#6E4428','#946038','#B67E4C','#CE9A64','#E2B884'); rampa('rl_couro','#1C0F0C','#3A2016','#5C3422','#7E4C30','#A06A44','#C08C60'); rampa('rl_risco','#4A0C12','#7A1218','#A8161E','#BE1622','#D8262E','#F0605C')
