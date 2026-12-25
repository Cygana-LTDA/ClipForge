"""Objetos de padaria. O lugar em que eles nasceram está em acervo/lugares/padaria.py."""
from salas import *
FICHAS=[
 {'id': 'forno', 'resumo': 'forno de tijolo com fogo e porta', 'canal': 'livre', 'cores': 'padaria.tinge', 'exemplo': {'args': [0, 4.9]}},
 {'id': 'saco', 'resumo': 'saco de farinha', 'canal': 'livre', 'cores': 'padaria.tinge'},
 {'id': 'fileira', 'resumo': 'fila de pães (redondo, baguete, francês, broa)', 'canal': 'livre', 'cores': 'padaria.tinge', 'exemplo': {'args': [0, 0.4, 3, 1.4]}},
 {'id': 'cesto', 'resumo': 'cesto trançado', 'canal': 'livre', 'cores': 'padaria.tinge'},
 {'id': 'prateleiras', 'resumo': 'tábuas de parede, vazias ou cheias de pão', 'canal': 'livre', 'cores': 'padaria.tinge', 'exemplo': {'args': [0, 4.98, 1.6], 'kw': {'pao': True}}},
 {'id': 'balcao_vidro', 'nome': 'balcão de vidro', 'resumo': 'balcão de padaria com vitrine', 'canal': 'livre', 'cores': 'padaria.tinge', 'exemplo': {'args': [0, 3.4], 'kw': {'pao': True}}},
 {'id': 'caixa_registradora', 'resumo': 'máquina do caixa com tela', 'canal': 'livre', 'cores': 'padaria.tinge', 'exemplo': {'args': [0, 3], 'kw': {'y': 0}}},
 {'id': 'mesa_massa', 'resumo': 'mesa de madeira enfarinhada', 'canal': 'livre', 'cores': 'padaria.tinge'},
 {'id': 'bacia', 'nome': 'bacia de metal', 'resumo': 'bacia ou panela de metal, a que fica embaixo da mesa de massa', 'canal': 'livre', 'cores': 'padaria.tinge',
  'aprovacao': {'palavras': 'Eu gostei dos assets desse daqui', 'data': '2026-12-25', 'onde': 'prova P1, aprovada pelo usuário em 25/12/2026, sobre o vídeo p1-antes-depois'}},
 {'id': 'assadeira', 'resumo': 'assadeira com pãezinhos crus', 'canal': 'livre', 'cores': 'padaria.tinge'},
 {'id': 'bolas', 'resumo': 'bolas de massa', 'canal': 'livre', 'cores': 'padaria.tinge', 'exemplo': {'args': [[[-0.2, 3, 0.13], [0.1, 3.1, 0.09], [0.3, 2.9, 0.07]]], 'kw': {'y': 0}}},
 {'id': 'lousa', 'resumo': 'lousa com cardápio, na parede direita', 'canal': 'livre', 'cores': 'padaria.tinge', 'exemplo': {'sem_imagem': True}},
 {'id': 'faixa', 'resumo': 'faixa de pano com duas linhas, que cai', 'canal': 'livre', 'cores': 'padaria.tinge', 'exemplo': {'args': [0, 1.6, 4]}},
 {'id': 'placa_porta', 'resumo': 'aviso de horário, com a hora corrigida à mão', 'canal': 'livre', 'cores': 'padaria.tinge', 'exemplo': {'args': [0, 1.0, 3]}},
 {'id': 'porta_loja', 'resumo': 'porta de loja com vidro e sino', 'canal': 'livre', 'cores': 'padaria.tinge', 'exemplo': {'args': [-0.5, 0.5, 2.2, 4.5]}},
 {'id': 'parede_frente', 'resumo': 'parede da rua vista de dentro, com vitrine e porta', 'canal': 'livre', 'cores': 'padaria.tinge', 'exemplo': {'sem_imagem': True}},
 {'id': 'caixilho', 'resumo': 'moldura de madeira da vitrine', 'canal': 'livre', 'cores': 'padaria.tinge', 'exemplo': {'args': [4.9]}},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'saco': {'args': [0, 3]}, 'bacia': {'args': [0, 3]}, 'cesto': {'args': [0, 3]}, 'mesa_massa': {'args': [0, 3]}, 'assadeira': {'args': [0, 3, 0.0]},
 'lousa': {'args': [3.0], 'camera': {'x': 0.4, 'z': 1.6, 'giro': 55}},
 'parede_frente': {'args': [1.0], 'sala': [], 'camera': {'x': 0.2, 'z': 5.5, 'giro': 180}},
}

ESQ,DIR,FUNDO,TETO,FRENTE=-2.2,2.2,7.0,3.3,-2.4
PORTA=(.35,1.45,2.3); VITRINE=(-1.85,.75,.0,2.35)        # x0, x1, altura | x0, y0, x1, y1 na parede da frente
CORES=dict(
 vazia=dict(gesso=['#292A33','#474850','#68686A','#88867F','#A5A195','#C1BDAF'],azul_=['#31343C','#50545A','#717472','#90908A','#ABA9A0','#C6C3B7'],pisoa=['#2F3037','#4C4D51','#6D6C69','#8B8881','#A29E93','#BAB5A7'],pisob=['#1F1F26','#34333A','#4B484B','#625D5B','#787169','#8E867A'],
   tabua=['#1C1A20','#332E32','#4E4645','#695E58','#83766B','#9C8E7F'],barro=['#26191E','#412C2E','#5E4240','#7A5A52','#937065','#AC897B'],forrop=['#1D1C23','#2F2D35','#45424A','#5B575B','#706A69','#868078'],friso=['#16202A','#22323C','#334853','#486068','#61797D','#7F9492']),
 pronta=dict(gesso=['#3B1F26','#6E3F33','#A0683F','#CC9450','#E8BC70','#F8DE9E'],azul_=['#4A2E2E','#825848','#B88C68','#DEBA8B','#F3DDB2','#FDF2D2'],pisoa=['#432A2A','#74503E','#A67E58','#CFA878','#E9CC9A','#F8E6BE'],pisob=['#2A1118','#4F2320','#7A3A28','#A05433','#BE7244','#D8965E'],
   tabua=['#26120F','#4A2719','#77431F','#A1632D','#C78943','#E6B469'],barro=['#33121A','#5E2424','#8C3C2C','#B25A3A','#CD7C4E','#E6A46E'],forrop=['#200F13','#3A1D1B','#572F22','#75462C','#93613B','#B0804E'],friso=['#2A0F14','#561A1E','#8C2A26','#B4442E','#D06C42','#E89A60']))
FIXAS=dict(pao=['#4A2212','#874A1C','#BC752B','#DDA046','#F2C878','#FCEAB6'],massa=['#6A5148','#A38A74','#CDB797','#E6D6B4','#F5EACC','#FFFAE8'],marrom=['#1E0E10','#3A1C18','#5A2F20','#7A462C','#9A643E','#B88758'],
 brasa=['#3A0F0C','#8A2210','#D04A14','#F08A24','#FCC850','#FFF0B0'],giz=['#1B2622','#26352F','#33463E','#8FA095','#C9D2C4','#F2F2E2'])
def tinge(estado):
    for n,c in {**CORES['vazia' if estado=='vazia' else 'pronta'],**FIXAS}.items(): rampa(n,*c)
# peças ------------------------------------------------------------------------------------------------------------
def forno(S,x,z,w=1.75,d=1.1,h=2.1,vazia=False):
    """Forno de tijolo com boca em arco; z = parede das costas. estado={'forno': dict(fogo=0..1)}; a porta de ferro é 'porta_forno' (y sobe e desce)."""
    cx,cy,r=w/2,1.02,.40
    def t(q):
        f=q.face=='frente'; fi=np.floor(q.v/.11).astype(int); a=q.u+.11*np.mod(fi,2); s=acaso_v(np.floor(a/.22).astype(int),fi,3)
        lat=q.face!='topo'; q.pinta(lat&(s>.72),soma=.09); q.pinta(lat&(s<.18),soma=-.10); q.pinta(lat&(q.grade(q.v,q.fv,.11)|(np.mod(a,.22)<q.fu)),nivel=-1)
        dx,dy=q.u-cx,q.v-cy; b=f&(np.abs(dx)<r)&(dy>-.12)&((dy<0)|(dx*dx+dy*dy<r*r)); R=np.hypot(dx,np.maximum(dy,0)); arco=f&~b&(np.where(dy>=0,R,np.abs(dx))<r+.15)&(dy>-.12)
        an=np.where(dy>=0,np.arctan2(dy,dx),0.); q.pinta(arco,cor=('barro',4)); q.pinta(arco&((np.mod(an,.314)<q.fu/r)&(dy>=0)|(np.mod(dy,.13)<q.fv)&(dy<0)),cor=('barro',2)); q.pinta(arco&(np.where(dy>=0,R,np.abs(dx))<r+q.fu),cor=('barro',1))
        g=q.est.get('fogo',0. if vazia else .8); fx(q,b,'preto',0)
        if g>0:
            fx(q,b&(dy<.26*g),'brasa',0); fx(q,b&(dy<.13*g+.03*np.sin(dx*17)),'brasa',1); fx(q,b&(dy<.05*g+.05*np.sin(dx*23+q.est.get('chama',0.))),'brasa',2); fx(q,b&(dy<-.02+.04*np.sin(dx*31+1+q.est.get('chama',0.)*1.7)),'brasa',3)
        else: fx(q,b&(dy<-.05),'cinza',1)
        lj=f&(np.abs(dx)<r+.22)&(dy<=-.12)&(dy>-.21); q.pinta(lj,'azul_',soma=.10); fx(q,f&(np.abs(dx)<.30)&(q.v>.18)&(q.v<.58),'preto',1)
        if not vazia:
            for i in range(3): fx(q,f&(np.abs(dx-(-.18+i*.18))<.075)&(q.v>.20)&(q.v<.20+.10+.02*i),'marrom',3-i%2); fx(q,f&(np.hypot(dx-(-.18+i*.18),q.v-.40)<.06),'tabua',3+i%2)
        else: q.pinta(f&(np.hypot(dx+.55,(q.v-1.55)*.7)<.13),nivel=-1)
    with S.em(x,z,0,0):
        with S.nome('forno'): S.caixa(0,0,-d/2,w,h,d,'barro',.02,tex=t); S.caixa(0,h,-d/2,w+.12,.09,d+.10,'azul_',.04); S.caixa(0,h+.09,-d*.42,.8,TETO-h-.09,.55,'barro',-.02,tex=lambda q:q.pinta((q.face!='topo')&(q.grade(q.v,q.fv,.11)|(np.mod(q.u+.11*np.mod(np.floor(q.v/.11),2),.22)<q.fu)),nivel=-1))
        if not vazia: S.lampada(0,1.0,-d-.25,.22,1.5)
def saco(S,x,z,giro=0,y=0.,e=1.,rotulo=True):
    """Saco de farinha em pé, com a boca amarrada."""
    def t(q):
        l=q.face=='lado'; R=float(np.max(q.w))/2/np.pi; c=np.pi*R; q.pinta(l&(np.mod(q.u,.17)<q.fu),nivel=-1)
        if rotulo and float(np.max(q.h))>.25: fx(q,l&(np.abs(q.u-c)<.13*e)&(np.abs(q.v-.17*e)<.075*e),'friso',3); fx(q,l&(np.abs(q.u-c)<.085*e)&(np.abs(q.v-.17*e)<np.maximum(q.fv*.6,.012)),'papel',5)
    with S.em(x,z,y,giro): torno(S,0,0,0,[(0,.19*e),(.07*e,.24*e),(.42*e,.23*e),(.52*e,.13*e),(.56*e,.07*e),(.63*e,.12*e)],'papel',-.05,tex=t)
def fileira(S,x,y,z,w,tipo='redondo',giro=0,passo=None,alt=None,semente=1,sobra=0,sombra=False):
    """Uma fila de pães recortada numa placa só: tipo 'redondo', 'baguete' (em pé, em cesto), 'frances' ou 'broa'. z = plano dos pães."""
    P0=dict(redondo=(.32,.24),baguete=(.085,.50),frances=(.20,.14),broa=(.27,.26))[tipo]; passo=passo or P0[0]; alt=alt or P0[1]; R,d=S._pil[-1]; base=d+R@np.array([x,y,z],float); Rg=R@giro_m(giro); n=int(w/passo)
    def forma(u,v):
        i=np.clip(np.floor(u/passo),0,n-1).astype(int); a=u-(i+.5)*passo; k=acaso_v(i,semente); h=alt*(.86+.20*k); rx=passo*(.47 if tipo!='baguete' else .40)
        if tipo=='baguete': m=(np.abs(a-(v-.1)*.10*(k-.5))<rx*np.clip((h-v)/.06,0,1)**.5)&(v<h)
        else: m=((a/rx)**2+((v-h*.42)/(h*.60))**2<1)&(v>=0)
        return i,a,k,h,rx,m&(u<n*passo)
    def t(q):
        i,a,k,h,rx,m=forma(q.u,q.v); l=(-a/rx*.55+(q.v/h-.45)*1.25); base_=3 if tipo!='broa' else 2; fx(q,m,'pao',base_); fx(q,m&(l>.42),'pao',base_+1); fx(q,m&(l<-.42),'pao',base_-1); fx(q,m&(q.v<np.maximum(q.fv,.012)),'pao',base_-2)
        if tipo=='baguete': fx(q,m&(np.mod(q.v+a*.8,.11)<np.maximum(q.fv,.022)),'pao',5)
        elif tipo=='broa': fx(q,m&(np.abs(a)<np.maximum(q.fu*.6,.012))&(q.v>h*.35),'pao',4)
        else: fx(q,m&(np.abs(a*.8-(q.v-h*.62))<np.maximum(q.fv*.55,.010))&(np.abs(a)<rx*.45),'pao',5)
    with S.em(x,z,y,giro): p=S.caixa(w/2-w/2,0,0,w,alt*1.12,.04,'pao',tex=t,sombra=sombra)
    def fora(P): l=(P-base)@Rg; return ~forma(l[:,0]+w/2,l[:,1])[5]
    return vazar(p,fora)
def cesto(S,x,z,y=0.,r=.16,h=.26,mat='tabua'): S.cilindro(x,y,z,r*.86,h,mat,.03,r2=r,tex=lambda q:q.pinta((q.face=='lado')&((np.mod(q.v,.06)<q.fv)|(np.mod(q.u+.05*np.mod(np.floor(q.v/.06),2),.10)<q.fu)),nivel=-1))
def prateleiras(S,x,z,w,ys=(1.30,1.76,2.22),giro=0,pao=False,semente=1):
    """Tábuas na parede (z = face da parede) com mão-francesa; com pao=True, cheias."""
    with S.em(x,z,0,giro):
        for j,y in enumerate(ys):
            S.caixa(0,y,-.17,w,.05,.34,'tabua',.05)
            for a in (-w/2+.14,w/2-.14): S.caixa(a,y-.15,-.03,.04,.15,.05,'preto',.05); S.caixa(a,y-.05,-.12,.03,.04,.20,'preto',.05)
        if pao:
            tipos=('redondo','frances','broa')
            for j,y in enumerate(ys):
                with S.nome(f'paes{j}'): fileira(S,0,y+.05,-.20,w-.08,tipos[j%3],semente=semente+j); fileira(S,.05,y+.09,-.10,w-.22,tipos[j%3],semente=semente+j+7)
def balcao_vidro(S,x,z,w=1.8,d=.62,h=1.06,pao=False,sujo=False):
    """Balcão de padaria com vitrine de vidro na frente."""
    m='tabua'
    with S.em(x,z,0,0):
        S.caixa(0,0,.02,w-.06,.08,d-.06,'preto'); S.caixa(0,.08,0,w,.34,d,m,.02,tex=lambda q:(q.pinta((q.face!='topo')&(np.mod(q.u,.15)<q.fu),nivel=-1),q.pinta((q.face!='topo')&(q.v>q.h-.05),cor=('friso',3))))
        S.caixa(0,.42,d/2-.02,w,h-.47,.03,'azul_',-.16); S.caixa(0,.70,.05,w-.08,.025,d-.22,'azul_',.10); S.caixa(0,h-.05,0,w+.06,.05,d+.06,'azul_',.10)
        for a in (-w/2+.02,0,w/2-.02): S.caixa(a,.42,-d/2+.02,.035,h-.47,.035,m,.10)
        for a in (-1,1): reflexos(S,a*w/2,.42,0,d,h-.47,90,1.,.10)
        if pao: fileira(S,0,.42,.02,w-.14,'frances',semente=5); fileira(S,.05,.42,-.13,w-.24,'frances',semente=9); fileira(S,0,.725,.02,w-.14,'redondo',semente=3); fileira(S,0,.725,-.10,w-.30,'broa',semente=4)
        reflexos(S,0,.42,-d/2+.01,w,h-.47,0,.95,.13,nivel=4 if not sujo else 3)
def caixa_registradora(S,x,z,y=1.06,giro=0):
    """Máquina do caixa, com a tela para a câmera. estado={'caixa': dict(tela='certo', luz=1)}"""
    with S.em(x,z,y,giro),S.nome('caixa'):
        S.caixa(0,0,0,.40,.13,.34,'preto',.12,tex=lambda q:(q.pinta((q.face=='frente')&q.ret(.04,.03,q.w-.04,.10),nivel=1),fx(q,(q.face=='frente')&(np.abs(q.u-q.w/2)<.03)&(np.abs(q.v-.065)<.012),'metal',5))); S.caixa(0,.13,.04,.06,.10,.05,'preto',.1)
        S.caixa(0,.20,.02,.40,.27,.04,'preto',.05,incl=-10,tex=lambda q:(fx(q,q.face=='frente','preto',2),telas.pinta_tela(q,q.face=='frente',q.est.get('tela','off'),q.est.get('v',0.),.02)))
        S.caixa(.28,0,-.04,.10,.07,.16,'cinza',.10)
def mesa_massa(S,x,z,w=1.6,d=.78,h=.86):
    def t(q): q.pinta((q.face=='topo')&(np.mod(q.v,.195)<q.fv),nivel=-1); g=acaso_v(np.floor(q.u/.05).astype(int),np.floor(q.v/.05).astype(int),4); c=np.hypot((q.u-q.w*.5)/.62,(q.v-q.h*.5)/.30); fx(q,(q.face=='topo')&(c+g*.45<1.),'massa',4); fx(q,(q.face=='topo')&(c+g*.7<.72),'massa',5)
    with S.em(x,z,0,0),S.nome('mesa_massa'):
        S.caixa(0,h-.08,0,w,.08,d,'tabua',.08,tex=t); S.caixa(0,.22,0,w-.16,.04,d-.14,'tabua',-.04)
        for a in (-1,1):
            for b in (-1,1): S.caixa(a*(w/2-.08),0,b*(d/2-.08),.09,h-.08,.09,'tabua',.02)
        with S.nome('sacos_mesa'): saco(S,-.42,.02,10,.26,.72); S.cilindro(.10,.26,0,.17,.16,'metal',.05,r2=.20); S.caixa(.50,.26,0,.32,.18,.3,'papelao')
def bacia(S,x,z,y=0.): S.cilindro(x,y,z,.17,.16,'metal',.05,r2=.20)      # o mesmo desenho que mesa_massa leva embaixo
def assadeira(S,x=-1.0,z=4.86,y=.865,col=4,lin=3):
    """Assadeira com pãezinhos crus em grade: cada um é 'pz0'...; estado={'pz3': dict(visivel=False)}."""
    with S.nome('trena'): S.caixa(x+.02,y,z-.31,.70,.012,.045,'ambar',.0,tex=lambda q:(fx(q,q.face=='topo','ambar',4),fx(q,(q.face=='topo')&(np.mod(q.u,.05)<q.fu)&(q.v>.018),'preto',1)),sombra=False); S.caixa(x+.40,y,z-.31,.10,.09,.10,'ambar',.05)
    with S.nome('assadeira'):
        S.caixa(x,y,z,.62,.02,.46,'metal',.10); [S.caixa(x+a*.31,y,z,.02,.045,.48,'metal',.2) for a in (-1,1)]; [S.caixa(x,y,z+a*.23,.64,.045,.02,'metal',.2) for a in (-1,1)]
        for i in range(col*lin):
            a=x-.225+(i%col)*.15; b=z+.14-(i//col)*.14
            with S.nome(f'pz{i}'): torno(S,a,y+.02,b,[(0,.050),(.022,.060),(.045,.050),(.058,.026)],'massa',.02,sombra=False); S.caixa(a,y+.078,b,.05,.004,.010,'pao',.1,giro=35,sombra=False)
def bolas(S,pts,y=.865):
    for i,(x,z,r) in enumerate(pts):
        with S.nome(f'bola{i}'): torno(S,x,y,z,[(0,r*.8),(r*.35,r),(r*.75,r*.82),(r*.98,r*.42)],'massa',.0)
def lousa(S,z=3.9,y=1.35,w=1.5,h=.95):
    """Lousa da parede direita."""
    def t(q):
        f=q.face=='frente'; fx(q,f&q.ret(.03,.03,w-.03,h-.03),'giz',1); letreiro(q,f,'PÃO',('giz',5),.19,y=h-.17); fx(q,f&(np.abs(q.v-(h-.32))<np.maximum(q.fv*.6,.01))&(np.abs(q.u-w/2)<.5),'brasa',3)
        for i in range(3): v=h-.46-i*.15; fx(q,f&(np.abs(q.v-v)<np.maximum(q.fv*.6,.012))&(q.u>.18)&(q.u<.18+(.6,.5,.66)[i]),'giz',4); fx(q,f&(np.abs(q.v-v)<np.maximum(q.fv*.6,.012))&(q.u>w-.36)&(q.u<w-.2),'brasa',4)
    with S.nome('lousa'): quadro(S,DIR,y,z,90,w=w,h=h,mat='giz',moldura='tabua',tex=t)
def faixa(S,x=.05,y=2.30,z=5.55,w=3.0,h=.94,linhas=('INAUGURA','EM 15 DIAS')):
    """Faixa de pano com duas linhas, presa por dois cantos. estado={'faixa': dict(tomba=-..)} cai girando no canto direito."""
    def t(q):
        f=q.face=='frente'; letreiro(q,f,linhas[0],('vermelho',3),.40,y=h*.70,tam='g'); letreiro(q,f,linhas[1],('preto',2),.40,y=h*.26,tam='g'); q.pinta(f&q.moldura(.05,.05,q.w-.05,q.h-.05,.02),cor=('vermelho',3)); q.pinta(f&(np.abs(np.mod(q.u+.1,.5)-.25)<q.fu*.5),soma=-.02)
    with S.nome('faixa',pivo=(x+w/2-.05,y+h,z)):
        S.caixa(x,y,z,w,h,.02,'papel',.14,tex=t)
    with S.nome('fita'): S.caixa(x-w/2+.06,y+h-.10,z-.015,.18,.12,.01,'compensado',.2,tomba=35,sombra=False)
    for a in (-1,1): S.caixa(x+a*(w/2-.08),y+h,z,.015,TETO-y-h,.015,'preto',.2,sombra=False)
def placa_porta(S,x,y,z,nova=False,dois=True):
    """ABRE ÀS 6H, na folha da porta (legível dos dois lados). estado={'aviso': dict(oito=1)} mostra o 6H riscado e o 8H à mão."""
    def t(q):
        f=(q.face=='frente')|(q.face=='tras'); fx(q,f,'papel',5); q.pinta(f&q.moldura(0,0,q.w,q.h,.02),cor=('vermelho',3)); letreiro(q,f,'ABRE ÀS',('preto',2),.135,y=.46)
        if q.est.get('oito',nova):
            letreiro(q,f,'6H',('metal',4),.20,x=.21,y=.21,tam='g'); [fx(q,f&q.risco(.05,.09+d,.38,.32+d),'vermelho',3) for d in (0,.02)]; letreiro(q,f,'8H',('vermelho',3),.28,x=.60,y=.21,tam='g')
        else: letreiro(q,f,'6H',('vermelho',3),.28,x=.42,y=.21,tam='g')
    with S.nome('aviso',pivo=(x,y+.52,z)): S.caixa(x,y,z,.84,.62,.02,'papel',.1,tex=t,sombra=False)
def porta_loja(S,x0,x1,h,z,nova=False,mat='marrom'):
    """Porta de vidro com moldura de madeira; estado={'porta': 0..1} abre para dentro (+z)."""
    w=x1-x0
    with S.junto():
        for a in (x0-.05,x1+.05): S.caixa(a,0,z,.10,h+.08,.26,mat,.05,sombra=False)
        S.caixa((x0+x1)/2,h,z,w,.10,.26,mat,.05,sombra=False)
    with S.nome('porta',pivo=(x1,0,z)):
        with S.junto():
            for a in (x0+.06,x1-.06): S.caixa(a,.02,z,.12,h-.03,.05,mat,.12,sombra=False)
            S.caixa((x0+x1)/2,.02,z,w-.2,.62,.05,mat,.10,sombra=False,tex=lambda q:q.pinta(q.moldura(.08,.10,q.w-.08,q.h-.08),nivel=-1)); S.caixa((x0+x1)/2,h-.15,z,w-.2,.14,.05,mat,.12,sombra=False)
        S.caixa(x0+.14,1.02,z,.05,.16,.16,'ambar',.2,sombra=False)
        placa_porta(S,(x0+x1)/2,1.18,z-.04,nova)
    S.controles['porta']=lambda v:{'porta':dict(giro=-82*v)}
    with S.nome('sino',pivo=((x0+x1)/2,h-.02,z+.16)): S.cilindro((x0+x1)/2,h-.17,z+.16,.07,.10,'ambar',.1,r2=.03,sombra=False)
def parede_frente(S,z,vazia=False,tex=None,nova=False):
    """A parede da rua vista de dentro, com a vitrine e a porta nos mesmos lugares da fachada."""
    e=.22; k=dict(sombra=False,tex=tex); m=z-e/2; vx0,vy0,vx1,vy1=VITRINE; px0,px1,ph=PORTA; g='gesso'
    with S.nome('parede_frente'),S.junto():
        S.caixa((ESQ+vx0)/2,0,m,vx0-ESQ,TETO,e,g,**k); S.caixa((vx0+vx1)/2,0,m,vx1-vx0,vy0,e,g,**k); S.caixa((vx0+vx1)/2,vy1,m,vx1-vx0,TETO-vy1,e,g,**k); S.caixa((vx1+px0)/2,0,m,px0-vx1,TETO,e,g,**k); S.caixa((px0+px1)/2,ph,m,px1-px0,TETO-ph,e,g,**k); S.caixa((px1+DIR)/2,0,m,DIR-px1,TETO,e,g,**k)
    caixilho(S,m)
    porta_loja(S,px0,px1,ph,m,nova)
def caixilho(S,z,mat='marrom'):
    x0,y0,x1,y1=VITRINE; k=dict(sombra=False)
    with S.junto():
        for a in (x0+.04,(x0+x1)/2,x1-.04): S.caixa(a,y0,z,.07,y1-y0,.10,mat,.1,**k)
        for b in (y0,y1-.07,y1-.45): S.caixa((x0+x1)/2,b,z,x1-x0,.07,.10,mat,.1,**k)
    S.caixa((x0+x1)/2,y0-.05,z,x1-x0+.1,.05,.36,'papel',.0,**k)
