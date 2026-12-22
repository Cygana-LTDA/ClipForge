"""Galpão de estoque no fim da tarde. Lugares: galpao (corredor de estantes, claraboia, portão de enrolar), galpao_cafe (o canto do
café) e galpao_patio (o portão visto de fora, com caminhão, van e pôr do sol).
Móveis soltos: porta_paletes, empilhadeira, palete_filme, placa_balde, plataforma, ponto_wifi, cabo_grosso, cacto (chame cores() antes) e ceu_poente (céu).
Estados do galpao: portao 0..1, piso dict(xis=1) (um X de fita no chão), ap0..ap3 dict(luz=), plataforma, escadinha, empilhadeira, cabo, calha, pilar, teto
(esconda o teto nas câmeras do alto). SalaSol: o sol entra por buracos no teto e no portão e faz sombra das pessoas."""
from . import _raiz
import motor
from salas import *
from motor import Cabo,acaso,acaso_v,hexs
XIS=(0.,5.)            # centro da marca no chão (x, z)
MEIA=2.2               # meia largura do corredor principal
TETO=6.6; FUNDO=18.6; LADO=8.6; FRENTE=-6.
Y_CALHA=5.0
ROTA=[(-1.5,17.9),(-1.5,12.6),(1.3,9.8),(1.3,4.6),(-1.5,1.8),(-1.5,-4.6)]      # por onde o cabo passa, visto de cima (x, z)
APS=[(-1.5,14.6),(1.3,8.6),(1.3,5.0),(-1.5,-1.0)]
def cores():
    rampa('cimento','#1B1A24','#312F39','#4A4850','#66625F','#877E72','#E2C08A')      # o nível de cima é o sol cor de areia
    rampa('chapa','#1C1D27','#2E303B','#454853','#5F636A','#7E8182','#B8AE99')
    rampa('telhado','#11121A','#1A1C26','#252833','#333743','#474B56','#666970')
    rampa('viga','#14151D','#20232D','#30343F','#454A55','#5F656D','#858884')
    rampa('ocre','#2A1C18','#4C3222','#74502C','#9C7038','#BC9048','#DDB66A')
    rampa('fita','#4B4850','#77737A','#A5A19C','#CFC9B8','#EAE3CC','#FFFBE9')
    rampa('caixa_a','#241816','#442E26','#6A4A36','#8F6A48','#AE885E','#D8B27C')
    rampa('caixa_b','#201A1E','#3C3232','#5C4C46','#7E6A5C','#A08A74','#CDB28C')
    rampa('caixa_c','#1A1E28','#2C3440','#434E5A','#5F6B74','#838C8E','#B4B3A4')
    rampa('caixa_d','#17201F','#26352F','#3B4E42','#566A55','#788A6C','#A8AE86')
    rampa('plast','#2C3140','#4B5364','#707A88','#98A2A8','#C0C6C2','#ECE8D8')
    rampa('poente','#7A3A2E','#B05A34','#D98242','#EFA955','#F8CB78','#FFEBB4')
    rampa('terra','#33201C','#5A382A','#855638','#AE784A','#CF9C62','#F0C78A')
    rampa('faixa','#2E2618','#54461F','#7E6928','#A68A36','#C4A64C','#E8CC78')
    rampa('led','#2B2C36','#4A4C57','#2E9A58','#5ED07E','#A6F0A8','#E0FFD8')

class SalaSol(Sala):
    """Sala com sol entrando pelo teto e pelo portão, com a sombra das pessoas no chão. sois = [dict(dir, eixo 0|1|2, plano, ret=(a0,b0,a1,b1), chave)]:
    ret é o buraco no plano do eixo, nas outras duas coordenadas em ordem (x,z), (x,y) ou (z,y). chave 'portao' cresce com o portão."""
    sois=(); v_portao=0.
    def _aplica(s,estado):
        q=estado.get('portao',0.); s.v_portao=float(q) if not isinstance(q,dict) else 0.; return Sala._aplica(s,estado)
    def geometria(s,cam=None,estavel=True):
        g=Sala.geometria(s,cam,estavel); quem=[p for p in s.pecas if p.sombra and not p.some]; P,Q,nor,ok=g['P'],g['Q'],g['nor'],g['ok']; R=[]
        for q in s.sois:
            L=np.array(q['dir'],float); L/=np.linalg.norm(L); e=q['eixo']; a,b=[(1,2),(0,2),(0,1)][e]
            if e==0: a,b=2,1
            a0,b0,a1,b1=q['ret']; 
            if q.get('chave')=='portao':
                b1=b0+(b1-b0)*s.v_portao
                if s.v_portao<.03: continue
            t=(q['plano']-P[:,e])/L[e]; X=P+t[:,None]*L; m=ok&(t>0)&(nor@L>0)&(X[:,a]>a0)&(X[:,a]<a1)&(X[:,b]>b0)&(X[:,b]<b1)
            for lo,hi in q.get('ripas',()): m&=~((X[:,a]>lo)&(X[:,a]<hi))
            k=np.where(m)[0]; k=k[~s._oclui(Q[k],L,q.get('ate',9.),quem)]; R.append((L,k,q))
        if R:
            pr=max(R,key=lambda r:(r[2].get('chave')=='portao',0)); g['sol']=(pr[0],pr[1])      # um sol só faz sombra de gente: o do portão, quando aberto
            for L,k,q in R:
                if q is not pr[2]: c=np.zeros(len(P)); c[k]=-s.sol['forca']*s.luz_sol; g['cantos']=[*g['cantos'],c]
        return g
class CaboM(Cabo):
    """Cabo de grossura em METROS (o do motor tem grossura fixa em pixels da câmera original e engorda quando a câmera anda)."""
    def __init__(s,S,pts,r,mat='cabo',tex=None,sombra=False):
        Cabo.__init__(s,S,pts,r,mat,0.,tex,sombra); s.folga=r; s.raio=np.linalg.norm(s.p-s.c,axis=1).max()+r
    def _perto(s,o,d):
        best=None
        for i in range(len(s.p)-1):
            A,e=s.p[i],s.p[i+1]-s.p[i]; w=o-A; a=(d*d).sum(-1); b=d@e; c=e@e; D=(d*w).sum(-1); E=w@e; den=np.maximum(a*c-b*b,1e-12); u=np.clip((a*E-b*D)/den,0,1); t=(u*b-D)/a; q=w+t[...,None]*d-u[...,None]*e; r=np.sqrt((q*q).sum(-1))
            if best is None: best=[r,t,u*0+i,u]
            else:
                k=r<best[0]
                for j,x in enumerate((r,t,u*0+i,u)): best[j]=np.where(k,x,best[j])
        return best
def cabo_grosso(S,pts,r=.05,cor='vermelho'):
    """Cabo de rede grosso, com borda clara: lê-se de longe. r em metros."""
    def t(q):
        for a,b,c in ((-9,-.55,('cabo',5)),(-.55,-.15,(cor,4)),(-.15,.25,(cor,3)),(.25,.6,(cor,2)),(.6,9,('cabo',4))): fx(q,(q.u>=a)&(q.u<b),*c)
    R,d=S._pil[-1]; return S.junta(CaboM(S,[d+R@np.array(p,float) for p in pts],r,tex=t))
def poly(S,pts,y,larg,alt,mat,tom=0.,tex=None):
    """Tira de caixas ao longo de uma linha (x, z), com emendas cheias."""
    with S.junto():
        for (x0,z0),(x1,z1) in zip(pts,pts[1:]):
            L=np.hypot(x1-x0,z1-z0); S.caixa((x0+x1)/2,y,(z0+z1)/2,larg,alt,L+larg*.4,mat,tom,tex=tex,giro=np.degrees(np.arctan2(x1-x0,z1-z0)),sombra=False)

# estantes ---------------------------------------------------------------------------------------------------------
MATS=('caixa_a','caixa_a','caixa_b','caixa_a','caixa_c','caixa_d','caixa_b')
def tex_caixa(i):
    def t(q):
        f=(q.face=='frente')|(q.face=='tras'); l=(q.face=='esq')|(q.face=='dir'); tp=q.face=='topo'; k=acaso('tc',i)
        if k<.72: q.pinta((tp&(np.abs(q.v-q.h/2)<.035))|(l&(np.abs(q.u-q.w/2)<.035)&(q.v>q.h-.14)),nivel=1); q.pinta(f&(np.abs(q.v-q.h+.02)<q.fv*.6),nivel=-1)
        if k<.5: a=q.w*.12; fx(q,f&q.ret(a,q.h*.42,a+min(.20,.4*float(np.max(q.w))),q.h*.42+.12),'fita',3); q.pinta(f&q.ret(a+.02,q.h*.42+.05,a+.14,q.h*.42+.05+q.fv),cor=('preto',2))
        elif k<.72: q.pinta(f&q.ret(q.w*.62,.05,q.w*.62+.05,.16),nivel=-2); q.pinta(f&q.ret(q.w*.76,.05,q.w*.76+.05,.16),nivel=-2)
        else: q.pinta(f&(np.mod(q.v,.13)<q.fv),nivel=-1)      # engradado
    return t
def fila(q,sem,w,mat0='preto'):
    """Uma fileira de caixas pintada numa caixa só: barata, para o que está longe."""
    a=np.where((q.face=='esq')|(q.face=='dir'),q.w*0+9.,q.u); a=np.where(q.face=='tras',q.w-q.u,a); x=0.; i=0; f=(q.face=='frente')|(q.face=='tras'); h=float(np.max(q.h[f])) if f.any() else 1.
    while x<w:
        l=.38+.55*acaso(sem,i); m=(a>=x)&(a<x+l); al=h*(.62+.38*acaso(sem,i,'h')); vaz=np.bool_(acaso(sem,i,'v')<.12); q.pinta(m,MATS[int(acaso(sem,i,'m')*7)],soma=-.04+.08*acaso(sem,i,'t')+.001*i)
        q.pinta(m&f&((q.v>al)|vaz),cor=('preto',0)); q.pinta(m&f&(a-x<q.fu),cor=('preto',1)); q.pinta(m&f&~vaz&(np.abs(q.v-al*.5)<al*.13)&(np.abs(a-x-l*.4)<.09),cor=('fita',3)) if acaso(sem,i,'e')<.5 else None
        q.pinta(m&f&~vaz&(np.abs(q.v-al)<q.fv),nivel=1); x+=l; i+=1
NIVEIS=(.14,1.42,2.66,3.86)
def porta_paletes(S,x,z,giro=0,w=2.6,d=1.,sem=1,leve=False,fim=False,h=4.7):
    """Um vão de estante de galpão. leve = caixas pintadas (longe); fim = fecha com o último montante."""
    with S.em(x,z,0,giro):
        def mont(q): f=(q.face=='frente')|(q.face=='tras')|(q.face=='esq')|(q.face=='dir'); q.pinta(f&(np.mod(q.v,.16)<.05)&(np.abs(q.u-q.w/2)<.018),nivel=-2)
        for a in (-1,1) if fim else (-1,):
            for b in (-1,1): S.caixa(a*w/2,0,b*(d/2-.05),.10,h,.10,'aco',.02,tex=mont)
            if not leve:
                for j in range(3): S.caixa(a*w/2,.35+j*1.4,0,.05,.05,d*1.45,'aco',-.1,incl=45 if j%2 else -45,sombra=False)
        for n,y in enumerate(NIVEIS):
            S.caixa(0,y-.13,-d/2+.04,w-.1,.13,.07,'ocre',.02); S.caixa(0,y-.05,.02,w-.1,.04,d-.1,'compensado',-.08)
            if leve: S.caixa(0,y-.01,.05,w-.16,.95,d-.22,'caixa_a',tex=lambda q,n=n:fila(q,(sem,n),w-.16)); continue
            u=-w/2+.10; i=0
            while u<w/2-.45:
                k=(sem,n,i); l=min(.42+.50*acaso(k),w/2-.08-u); hh=.38+.52*acaso(k,'h')
                if acaso(k,'vazio')>.13:
                    m=MATS[int(acaso(k,'m')*7)]; r=(acaso(k,'r')-.5)*8
                    S.caixa(u+l/2,y,-.06+.10*acaso(k,'z'),l-.05,hh,d*.72,m,-.02+.06*acaso(k,'t'),tex=tex_caixa(k),giro=r*.5)
                    if hh<.55 and acaso(k,'p')>.45: S.caixa(u+l*.45,y+hh,-.04,l*.62,.30,d*.5,MATS[int(acaso(k,'n')*7)],.02,tex=tex_caixa((k,2)),giro=r)
                u+=l; i+=1
        S.caixa(0,.1,d/2-.02,w,h-.5,.03,'preto',-.05,sombra=False)
def empilhadeira(S,x,z,giro=0,nome='empilhadeira'):
    """Empilhadeira pequena, frente para +x."""
    with S.nome(nome,pivo=(x,0,z)),S.em(x,z,0,giro):
        with S.junto(): S.caixa(-.35,.22,0,1.3,.62,1.0,'faixa',.02,tex=lambda q:q.pinta((q.face=='frente')&(q.v<.10),cor=('preto',1))); S.caixa(-.85,.84,0,.45,.35,.95,'faixa',.04)
        S.caixa(-.25,.84,0,.5,.10,.5,'preto',.05); S.caixa(-.5,.94,0,.10,.45,.5,'preto',.08)
        for a in (-.95,.28):
            for b in (-.44,.44): S.caixa(a,.8,b,.06,1.35,.06,'preto',.1)
        S.caixa(-.33,2.12,0,1.35,.07,1.0,'preto',.12)
        for b in (-.3,.3): S.caixa(.52,.1,b,.09,2.4,.09,'aco',.05); S.caixa(1.05,.10,b,1.05,.05,.13,'aco',.1)
        S.caixa(.62,.12,0,.05,.6,.9,'preto',.05); S.cilindro(.12,1.05,0,.16,.03,'preto',.1,incl=30)
        for a,r in ((-.72,.22),(.2,.27)):
            for b in (-.5,.5): S.cilindro(a,r-.09,b,r,.18,'preto',.05,incl=-90,tex=lambda q,r=r:fx(q,(q.face!='lado')&(np.hypot(q.u-r,q.v-r)<r*.5),'faixa',3))
def palete_filme(S,x,z,giro=0,h=1.35,sem=1):
    """Palete de caixas enrolado em filme plástico."""
    with S.em(x,z,0,giro):
        for a in (-.4,0,.4): S.caixa(a,0,0,.12,.10,1.,'compensado',-.06)
        S.caixa(0,.10,0,1.05,.04,1.,'compensado',.02)
        def t(q):
            f=q.face!='topo'; q.pinta((np.mod(q.v,.45)<q.fv)|(np.mod(q.u+.2*np.mod(np.floor(q.v/.45),2),.5)<q.fu),nivel=-1); q.pinta(f&(np.mod(q.u*.5+q.v,.37)<np.maximum(q.fv*.8,.012)),nivel=1); q.pinta(f&(q.v>q.h-.05),nivel=1)
        S.caixa(0,.14,0,.98,h,.94,'caixa_b',.05,tex=t)
def placa_balde(S,x,z,giro=0,linhas=('WI-FI:','SÓ AQUI')):
    """Placa de papelão em duas linhas num cabo de vassoura dentro de um balde de cimento, com seta para baixo."""
    with S.nome('placa',pivo=(x,0,z)),S.em(x,z,0,giro):
        S.cilindro(0,0,0,.13,.26,'aco',.06,r2=.17); S.cilindro(0,.25,0,.15,.02,'cimento',.1); S.cilindro(0,.25,.01,.02,.85,'compensado',.05)
        def t(q):
            f=q.face=='frente'; q.pinta(f,soma=.10); q.pinta(f&q.moldura(.02,.02,q.w-.02,q.h-.02,.015),nivel=-1); letreiro(q,f,linhas[0],('preto',0),.21,y=.73); letreiro(q,f,linhas[1],('preto',0),.21,y=.42)
            u=np.abs(q.u-q.w/2); fx(q,f&(((u<.028)&(q.v>.10)&(q.v<.19))|((q.v>.04)&(q.v<.115)&(u<(q.v-.035)*.95))),'preto',0)
        S.caixa(0,.98,-.02,1.26,.90,.03,'caixa_a',.12,tex=t)
def plataforma(S,x,z,alto=3.35):
    """Plataforma tesoura com grade, para trabalho no alto."""
    with S.nome('plataforma',pivo=(x,0,z)),S.em(x,z):
        S.caixa(0,.12,0,1.7,.32,.95,'faixa',.0,tex=lambda q:q.pinta((q.face!='topo')&(np.mod(q.u+q.v,.3)<.15)&(q.v<.12),cor=('preto',1)))
        for a in (-.62,.62):
            for b in (-.42,.42): S.cilindro(a,.04,b,.14,.12,'preto',.05,incl=-90)
        n=3; v=(alto-.55)/n; L=np.hypot(1.35,v); an=np.degrees(np.arctan2(v,1.35))
        for i in range(n):
            for b,s in ((-.34,1),(.34,-1)):
                for k in (-1,1): S.caixa(0,.47+v*(i+.5)-.035,b+.03*k,L,.07,.04,'aco',.02,tomba=k*an,sombra=False)
        S.caixa(0,alto-.10,0,1.75,.10,1.0,'aco',.04,tex=lambda q:q.pinta((q.face=='topo')&((np.mod(q.u,.12)<q.fu)|(np.mod(q.v,.12)<q.fv)),nivel=-1))
        for b in (-.47,.47): guarda_corpo(S,-.84,.84,b,h=1.0,mat='faixa',passo=.84,y=alto)
        for a in (-.84,.84): S.caixa(a,alto+1.0,0,.05,.05,.94,'faixa',.05); S.caixa(a,alto+.5,0,.03,.03,.94,'faixa')
def ponto_wifi(S,x,z,y,nome,forca=.34,raio=6.2):
    """Ponto de Wi-Fi redondo preso sob a calha; a luz aparece por cima e por baixo. estado={nome: dict(luz=0..1)}."""
    def t(q):
        r=.27; d=np.hypot(q.u-r,q.v-r); f=(q.face=='base')|(q.face=='topo'); fx(q,f,'fita',4); fx(q,f&(np.abs(d-r*.62)<np.maximum(.035,q.fu*.7)),'led',4); fx(q,(q.face=='lado')&(np.abs(q.v-.035)<np.maximum(.016,q.fv*.6)),'led',4)
    with S.nome(nome): S.cilindro(x,y,z,.24,.09,'fita',.05,r2=.27,tex=t,sombra=False); S.caixa(x,y+.09,z,.05,.16,.05,'preto',.1,sombra=False); S.lampada(x,y-.15,z,forca,raio)

# céu de fim de tarde ------------------------------------------------------------------------------------------------
def ceu_poente(cx,hz,sol=(0,14),r=15,morros=True):
    """Faixas do poente com o disco do sol; sol = (coluna a partir de cx, altura em px acima do horizonte)."""
    def f(xx,yy):
        PL=motor.PAL[NOMES.index('poente')]; a=hz-yy; x=xx-cx; img=np.zeros(xx.shape+(3,),np.float32); on=np.sin(xx*.21)*1.2+np.sin(xx*.083+1)*2.2
        img[:]=PL[4]
        for h,n in ((34,3),(84,2),(146,1),(230,0)): img[a+on>h]=PL[n]
        for h,l,x0,w in ((40,2,-46,52),(47,2,22,60),(72,3,-70,64),(82,2,34,40),(120,3,-30,80),(136,2,-96,44)): m=(np.abs(a-h-.5*np.sin(xx*.3))<l*.7)&(np.mod(x-x0,230)<w); img[m]=PL[min(5,int(5-h/40)+1)]
        d=np.hypot(x-sol[0],a-sol[1]); img[d<r+5]=PL[4]; img[d<r+2]=PL[5]; img[d<r]=hexs('#FFF6D8')[0]
        if morros:
            m1=7+3*np.sin(xx*.035+.5)+2.*np.sin(xx*.081); m2=3+2*np.sin(xx*.052+2.4); mesa=(np.mod(x+74,260)<34)*9+(np.mod(x-60,260)<22)*6; img[a<np.maximum(m1,mesa)]=PL[1]*.86; img[a<m2]=PL[0]*.80
        return img
    return f

# galpão ---------------------------------------------------------------------------------------------------------------
def _casca(S,portao=True):
    """Chão, paredes, telhado com claraboia e o sol."""
    vao=1.8; alto=3.5
    def parede(q):
        f=(q.face=='frente')|(q.face=='tras')|(q.face=='esq')|(q.face=='dir'); a=np.where((q.face=='frente')|(q.face=='tras'),q.x,q.z); q.pinta(f&(np.mod(a,.36)<np.maximum(q.fu,.05)),nivel=-1); q.pinta(f&(q.y<1.1),'cimento',soma=-.03); q.pinta(f&(np.abs(q.y-1.1)<q.fv),nivel=1); q.pinta(f&(np.mod(q.y,2.2)<q.fv)&(q.y>1.3),nivel=-1)
    def fundo(q):
        parede(q); f=q.face=='frente'
        if not portao: return
        q.pinta(f&(np.abs(q.x)<vao+.22)&(np.abs(q.x)>vao)&(q.y<alto+.2),cor=('faixa',3)); k=f&(np.abs(q.x)<vao+.22)&(np.abs(q.x)>vao)&(q.y<alto)&(np.mod(q.y+q.x,.6)<.3); q.pinta(k,cor=('preto',1)); q.pinta(f&(np.abs(q.x)<vao+.22)&(q.y>alto)&(q.y<alto+.45),cor=('viga',3)); q.pinta(f&(np.abs(q.x)<vao+.22)&(np.abs(q.y-alto-.45)<q.fv),cor=('viga',5))
    def piso(q):
        f=q.face=='topo'; i,j=np.floor(q.x/2.2+.5).astype(int),np.floor(q.z/2.2).astype(int); q.pinta(f,soma=np.array([-.03,0,.0,.03])[(acaso_v(i,j,5)*4).astype(int)]); q.pinta(f&(q.grade(q.x+1.1,q.fu,2.2)|q.grade(q.z,q.fv,2.2)),nivel=-1)
        for a in (-1,1): m=f&(np.abs(q.x-a*(MEIA-.12))<.05)&((q.z<3.1)|(q.z>7.0)); q.pinta(m&(acaso_v(np.floor(q.z*5).astype(int),a,3)>.12),'faixa',soma=-.02)
        for zz in (3.1,7.0): q.pinta(f&(np.abs(q.z-zz)<.05)&(np.abs(q.x)>MEIA-.12)&(acaso_v(np.floor(q.x*5).astype(int),1,3)>.12),'faixa',soma=-.02)
        # manchas e riscos de pneu
        for (x,z,r) in ((1.5,6.3,.45),(-1.2,9.4,.6),(.9,1.2,.5),(-.6,13.,.7),(4.6,4.4,.5)): an=np.arctan2(q.z-z,q.x-x); q.pinta(f&(np.hypot(q.x-x,(q.z-z)*1.3)<r*(1+.22*np.sin(an*3+x)+.12*np.sin(an*5))),soma=-.055)
        for x0 in (-.72,.62): q.pinta(f&(np.abs(q.x-x0-.10*np.sin(q.z*.55))<.05)&(q.z>7.6)&(np.mod(q.z,1.7)<1.25),nivel=-1)
        v=q.est.get('xis',0.); dx,dz=q.x-XIS[0],q.z-XIS[1]; p,r=(dx+dz)*.7071,(dx-dz)*.7071
        if v>0: m=f&(((np.abs(p)<.075)&(np.abs(r)<.62))|((np.abs(r)<.075)&(np.abs(p)<.62))); q.pinta(m,'fita',soma=.02); q.pinta(m&(np.abs(p)<.075)&(np.abs(np.abs(r)-.075)<q.fu*.5),nivel=-1)
        elif q.est.get('marca',0): m=f&(((np.abs(p)<.075)&(np.abs(r)<.62))|((np.abs(r)<.075)&(np.abs(p)<.62))); q.pinta(m,soma=.05); q.pinta(m,nivel=0)
    def teto(q):
        f=q.face=='base'; q.pinta(f&(np.mod(q.x,.42)<np.maximum(q.fu,.05)),nivel=-1)
        for z0 in (0.2,5.6,11.0,15.4):      # claraboias
            m=f&(q.z>z0)&(q.z<z0+2.5)&(q.x>-4.0)&(q.x<-1.0); q.pinta(m,cor=('poente',5)); q.pinta(m&((np.mod(q.x+4.0,1.0)<np.maximum(q.fu,.06))|(np.mod(q.z-z0,1.25)<np.maximum(q.fv,.06))),cor=('viga',2))
    S.comodo(esq=-LADO,dir=LADO,fundo=FUNDO,teto=TETO,frente=FRENTE,vaos_fundo=[(-vao,0,vao,alto)] if portao else (),tex_esq=parede,tex_fundo=fundo,tex_piso=piso,tex_teto=teto,mat='chapa',mat_piso='cimento',mat_teto='telhado')
    with S.nome('parede_dir'): S.caixa(LADO+.11,0,(FRENTE+FUNDO)/2,.22,TETO,FUNDO-FRENTE,'chapa',tex=parede,sombra=False)
    with S.nome('parede_frente'): S.caixa(0,0,FRENTE-.11,2*LADO,TETO,.22,'chapa',tex=parede,sombra=False)
    for z in (-3.4,-.4,3.4,8.8,14.2,17.8): # treliças do telhado
        with S.nome('teto'):      # vai junto com o telhado: some nas tomadas do alto
            S.caixa(0,TETO-.16,z,2*LADO,.14,.16,'viga',.0,sombra=False); S.caixa(0,TETO-.72,z,2*LADO,.10,.12,'viga',.03,sombra=False)
            for i in range(-5,5): S.caixa(i*1.3+.65,TETO-.46,z,1.42,.05,.06,'viga',-.05,tomba=(1 if i%2 else -1)*23,sombra=False)
    S.livre=dict(x=(-LADO+.4,LADO-.4),y=(.08,13.),z=(FRENTE-5,FUNDO+9))
@ambiente('galpao')
def _():
    cores(); S=SalaSol(cx=90,horiz=160,olho=1.5); S.amb,S.forca=.235,.50; S.alcance=3.2; S.luz_ator=(1.,.96,.90)
    _casca(S); S.ceu=ceu_poente(90,160,(0,16),16); S.sol=dict(dir=(-.3,.9,.25),panos=[],forca=.42)
    hx,hz_=XIS[0]-.36*TETO,XIS[1]+.30*TETO; S.sois=[dict(dir=(-.36,1.,.30),eixo=1,plano=TETO,ret=(hx-1.55,hz_-1.25,hx+1.55,hz_+1.25),ripas=((hx-.53,hx-.47),(hx+.47,hx+.53)),ate=6.),dict(dir=(.0,.24,1.),eixo=2,plano=FUNDO,ret=(-1.8,0.,1.8,3.5),chave='portao',ate=14.)]
    # portão de enrolar e o lado de fora
    with S.nome('portao_folha'): S.caixa(0,0,FUNDO+.11,3.6,3.5,.05,'chapa',.02,tex=lambda q:(q.pinta(np.mod(q.v,.22)<np.maximum(q.fv,.03),nivel=-1),q.pinta(q.v<.12,cor=('faixa',2))),sombra=False)
    S.controles['portao']=lambda v:{'portao_folha':dict(y=3.5*v)}
    S.caixa(0,-.06,FUNDO+13,40,.05,25.6,'terra',.10,tex=lambda q:q.pinta((q.face=='topo')&(acaso_v(np.floor(q.x*2).astype(int),np.floor(q.z).astype(int),2)>.8),soma=-.07),sombra=False)
    # estantes do corredor principal
    for i,z in enumerate((8.4,11.0,13.6,16.2)):
        porta_paletes(S,MEIA+.5,z,90,sem=10+i,leve=i>1,fim=i==0); porta_paletes(S,-MEIA-.5,z,-90,sem=20+i,leve=i>1,fim=i==3)
        if i==0: S.caixa(-MEIA-.95,0,7.1,.10,4.7,.10,'aco'); S.caixa(-MEIA-.05,0,7.1,.10,4.7,.10,'aco')
    for i,z in enumerate((1.7,-.9,-3.5)):
        porta_paletes(S,MEIA+.5,z,90,sem=30+i,leve=i>0,fim=i==0); porta_paletes(S,-MEIA-.5,z,-90,sem=40+i,leve=i>0)
        if i==0: S.caixa(-MEIA-.95,0,3.0,.10,4.7,.10,'aco'); S.caixa(-MEIA-.05,0,3.0,.10,4.7,.10,'aco')
    # segunda fila, vista pelo corredor que cruza
    for s in (-1,1):
        for i,z in enumerate((8.4,11.,13.6,1.7,-.9)): porta_paletes(S,s*(MEIA+3.4),z,90*s,sem=50+i+10*s,leve=True,fim=i in(0,3))
    # vida do corredor que cruza
    empilhadeira(S,5.6,5.9,180); palete_filme(S,-6.6,5.4,12,1.3); palete_filme(S,-7.7,4.2,-5,1.0,2); palete_filme(S,7.5,4.0,4,1.5,3)
    with S.nome('cone1'): S.caixa(-1.75,0,7.4,.36,.03,.36,'preto',.05); S.cilindro(-1.75,.03,7.4,.14,.52,'ocre',.12,r2=.03,tex=lambda q:q.pinta((q.v>.20)&(q.v<.33),'fita'))
    with S.nome('caixas_chao'): caixa_papelao(S,1.75,7.55,12,.6,.42,.5); caixa_papelao(S,1.8,7.6,-8,.44,.30,.38,y=.42)
    with S.nome('setor'): quadro(S,LADO,2.6,5.1,90,w=2.9,h=.95,mat='azulao',moldura='metal',texto='SETOR B',alt=.42,cor=('fita',5)); quadro(S,-LADO,2.6,5.1,-90,w=2.9,h=.95,mat='azulao',moldura='metal',texto='SETOR A',alt=.42,cor=('fita',5))
    for x,z,n in ((0.,2.2,'lum0'),(0.,11.2,'lum1'),(5.,5.1,'lum2'),(-5.,5.1,'lum3')):
        with S.nome(n),S.nome('lums'): S.cilindro(x,5.05,z,.008,TETO-5.05,'preto',sombra=False); S.cilindro(x,4.75,z,.30,.32,'aco',.02,r2=.08,aberto=('base',),sombra=False,tex=lambda q:q.pinta(q.dentro,'luz',tom=.6)); S.lampada(x,4.6,z,.12,4.5)
    # calha, cabo e pontos de Wi-Fi
    with S.nome('calha'):
        poly(S,ROTA,Y_CALHA-.05,.36,.05,'aco',.08,tex=lambda q:(q.pinta((np.abs(q.u-q.w/2)>q.w/2-np.maximum(.035,q.fu)),nivel=1),q.pinta(((q.face=='topo')|(q.face=='base'))&(np.mod(q.v,.32)<.20)&(np.abs(q.u-q.w/2)<q.w/2-.05),cor=('viga',1))))
        for x,z in ((-1.5,16.4),(-1.5,13.),(1.3,9.2),(1.3,6.6),(-1.5,1.2),(-1.5,-2.6)): S.caixa(x,Y_CALHA,z,.03,.35,.03,'viga',.05,sombra=False)
    with S.nome('cabo'): cabo_grosso(S,[(-1.5,Y_CALHA+.05,18.3)]+[(x,Y_CALHA+.05,z) for x,z in ROTA],.062)
    for i,(x,z) in enumerate(APS): ponto_wifi(S,x,z,Y_CALHA-.42,f'ap{i}')
    plataforma(S,.62,10.95,3.85)
    with S.nome('pilar'): S.caixa(-1.35,0,-1.55,.34,TETO,.34,'viga',.05,tex=lambda q:q.pinta((q.face!='topo')&(q.y<1.5)&(np.mod(q.y+q.u,.5)<.25),cor=('faixa',3)))
    # escadinha de estoque, com degraus
    with S.nome('escadinha',pivo=(1.35,0,8.3)),S.em(1.35,8.3,0,90):
        for i in range(3): S.caixa(0,.28+i*.28,-.25+i*.25,.62,.05,.26,'faixa',.05); [S.caixa(a,0,-.25+i*.25,.05,.28+i*.28,.05,'aco',.05) for a in (-.29,.29)]
        for a in (-.32,.32): S.caixa(a,.40,.0,.04,.10,1.12,'aco',.08,incl=-48); S.caixa(a,.84,.36,.04,.85,.04,'aco',.1)
        S.caixa(0,1.66,.36,.62,.04,.04,'aco',.1)
    return S

# canto do café --------------------------------------------------------------------------------------------------------
@ambiente('galpao_cafe')
def _():
    cores(); S=SalaSol(cx=90,horiz=160,olho=1.5); S.amb,S.forca=.24,.50; S.luz_ator=(1.,.96,.90)
    def par(q):
        f=(q.face=='frente')|(q.face=='tras')|(q.face=='esq')|(q.face=='dir'); a=np.where((q.face=='frente')|(q.face=='tras'),q.x,q.z); b=f&(q.y<1.25); q.pinta(b,'compensado',soma=-.06); q.pinta(b&(np.mod(a,.30)<np.maximum(q.fu,.012)),nivel=-1); q.pinta(f&(np.abs(q.y-1.27)<.04),'ocre',soma=.1); q.pinta(f&(q.y>1.31)&(np.mod(a,.36)<np.maximum(q.fu,.05)),nivel=-1)
    def piso(q): f=q.face=='topo'; q.pinta(f&(q.grade(q.x+.6,q.fu,1.2)|q.grade(q.z,q.fv,1.2)),nivel=-1); i,j=np.floor(q.x/1.2+.5).astype(int),np.floor(q.z/1.2).astype(int); q.pinta(f,soma=np.array([-.03,0,.0,.03])[(acaso_v(i,j,5)*4).astype(int)])
    S.comodo(esq=-3.4,dir=5.,fundo=8.,teto=4.4,frente=-2.5,tex_esq=par,tex_fundo=par,tex_piso=piso,tex_teto=lambda q:q.pinta(np.mod(q.x,.42)<np.maximum(q.fu,.05),nivel=-1),mat='chapa',mat_piso='cimento',mat_teto='telhado')
    with S.nome('parede_dir'): S.caixa(5.11,0,2.75,.22,4.4,10.5,'chapa',tex=par,sombra=False)
    with S.nome('parede_frente'): S.caixa(.8,0,-2.61,8.4,4.4,.22,'chapa',tex=par,sombra=False)
    S.livre=dict(x=(-3.,4.6),y=(.1,4.2),z=(-2.2,7.4))
    for z in (2.,5.2): S.caixa(.8,4.1,z,8.4,.14,.16,'viga',sombra=False)
    # janela larga com o poente pintado e o sol que ela joga na mesa
    def vidro(q,f):
        q.pinta(f,cor=('poente',4)); q.pinta(f&(q.v>q.h*.45+.03*np.sin(q.u*7)),cor=('poente',3)); q.pinta(f&(q.v>q.h*.78+.03*np.sin(q.u*5)),cor=('poente',2)); d=np.hypot(q.u-q.w*.62,q.v-q.h*.36); q.pinta(f&(d<.24),cor=('poente',5)); q.pinta(f&(q.v<.14+.05*np.sin(q.u*4)),cor=('poente',1)); k=f&(q.u>q.w*.16)&(q.u<q.w*.22)&(q.v<.52); k|=f&(q.u>q.w*.08)&(q.u<q.w*.16)&(np.abs(q.v-.28)<.035); k|=f&(q.u>q.w*.08)&(q.u<q.w*.115)&(q.v>.28)&(q.v<.42); q.pinta(k,cor=('poente',0)); q.pinta(f&((np.mod(q.u,q.w/3)<np.maximum(.04,q.fu))|(np.abs(q.v-q.h*.6)<np.maximum(.02,q.fv*.6))|q.moldura(0,0,q.w,q.h,.05)),cor=('viga',1))
    janela(S,.55,1.55,8.,w=2.3,h=1.35,vidro=vidro,mat='viga')
    S.sol=dict(dir=(-.3,.9,.25),panos=[],forca=.42); hx,hz_=XIS[0]-.36*4.4,XIS[1]+.30*4.4; S.sois=[dict(dir=(-.36,1.,.30),eixo=1,plano=4.4,ret=(hx-1.25,hz_-1.0,hx+1.25,hz_+1.0),ripas=((hx-.03,hx+.03),),ate=4.)]
    # a mesa é uma bobina de cabo em pé
    with S.nome('mesa'):
        def dis(q): c=(q.face=='topo'); d=np.hypot(q.u-.62,q.v-.62); q.pinta(c&(np.mod(q.v,.2)<q.fv),nivel=-1); fx(q,c&(d<.07),'preto',0); q.pinta((q.face=='lado')&(np.mod(q.u,.2)<q.fu),nivel=-1)
        S.cilindro(0,.0,XIS[1],.52,.06,'compensado',.04); S.cilindro(0,.06,XIS[1],.27,.62,'compensado',-.02,tex=lambda q:q.pinta((q.face=='lado')&(np.mod(q.u,.17)<q.fu),nivel=-1)); S.cilindro(0,.68,XIS[1],.62,.07,'compensado',.08,tex=dis)
    with S.nome('prato'): S.cilindro(0,.75,XIS[1]-.12,.13,.015,'fita',.06,r2=.17,tex=lambda q:q.pinta((q.face=='topo')&(np.abs(np.hypot(q.u-.17,q.v-.17)-.12)<q.fu*.6),nivel=-1)); [S.caixa(.05+.05*a,.768,XIS[1]-.16+.03*a,.012,.008,.012,'ocre',.2) for a in (-3,-2,1.2)]
    with S.nome('pao'): torno(S,0,.765,XIS[1]-.12,[(0,.060),(.025,.086),(.065,.086),(.095,.062),(.112,.016)],'faixa',.12)
    # apoio: bancada com cafeteira, garrafa, canecas; geladeira, mural, relógio, estante com caixas
    with S.nome('bancada'): gaveteiro(S,-2.25,8.,w=1.9,h=.92,d=.6,col=3,lin=2,mat='aco'); S.caixa(-2.25,.92,7.7,2.0,.05,.7,'compensado',.05)
    S.caixa(-2.75,.97,7.7,.34,.44,.32,'preto',.08,tex=lambda q:(fx(q,(q.face=='frente')&q.ret(.07,.06,.27,.24),'poente',1),fx(q,(q.face=='frente')&q.ret(.24,.34,.29,.38),'led',4))); torno(S,-2.2,.97,7.65,[(0,.09),(.26,.09),(.32,.05),(.36,.05)],'azulao',.05)
    for i,m in enumerate(('fita','caixa_d','fita')): S.cilindro(-1.9+i*.15,.97,7.6+.03*i,.045,.10,m,.05)
    prateleira(S,-2.3,1.85,8.,w=1.5,d=.26,mat='compensado',itens=((.16,.24,'caixa_a',.1),(.05,0,'',0),(.12,.20,'azulao',.05),(.13,.26,'fita',-.05),(.06,0,'',0),(.22,.16,'caixa_d',.05),(.05,0,'',0),(.18,.24,'ocre',.05)))
    with S.nome('relogio'): relogio(S,-.95,2.55,8.,r=.24,hora=17.4)
    with S.nome('geladeira'): S.caixa(2.75,0,7.6,.72,1.72,.70,'caixa_c',.12,tex=lambda q:(q.pinta((q.face=='frente')&(np.abs(q.v-1.16)<q.fv),nivel=-2),fx(q,(q.face=='frente')&q.ret(.06,.8,.10,1.08),'preto',2),fx(q,(q.face=='frente')&q.ret(.30,1.34,.42,1.48),'fita',4),fx(q,(q.face=='frente')&q.ret(.46,.86,.56,.98),'ocre',4)))
    S.caixa(2.75,1.72,7.6,.5,.3,.45,'caixa_a',.05,tex=tex_caixa(3))
    quadro(S,-3.4,1.35,5.6,-90,w=1.7,h=1.05,mat='caixa_b',moldura='compensado',tex=lambda q:[fx(q,(q.face=='frente')&q.ret(a,b,a+.22,b+.26),m,n) for a,b,m,n in ((.12,.6,'fita',4),(.45,.52,'faixa',4),(.8,.62,'fita',3),(1.2,.5,'caixa_d',4),(.25,.18,'fita',3),(.7,.16,'poente',4),(1.15,.14,'fita',4))])
    porta_paletes(S,4.5,5.4,90,sem=71,fim=True); porta_paletes(S,4.5,2.8,90,sem=72,leve=True); palete_filme(S,-2.7,3.0,8,1.1)
    banco(S,-1.9,6.7,h=.6,mat='azulao'); banco(S,1.7,7.1,h=.6,mat='azulao'); planta(S,1.95,7.75,alt=.0+1.35,pote='ocre',semente=4)
    lampada_pendente(S,0.,5.,3.0,teto=4.4,forca=.10,raio=2.6)
    return S

# pátio de carga ---------------------------------------------------------------------------------------------------------
def cacto(S,x,z,y=0.,alt=1.3):
    """Cacto de faroeste num vaso de barro."""
    S.cilindro(x,y,z,.19,.30,'terra',.02,r2=.26); S.cilindro(x,y+.28,z,.28,.06,'terra',.10); g=lambda q:q.pinta((q.face=='lado')&(np.mod(q.u,.09)<np.maximum(q.fu*.8,.015)),nivel=-1); k=dict(mat='caixa_d',tex=g)
    with S.junto():
        S.cilindro(x,y+.32,z,.125,alt-.42,tom=.04,**k); S.cilindro(x,y+alt-.10,z,.125,.10,tom=.10,r2=.05,**k)
        for s,a,b in ((-1,.52,.36),(1,.70,.30)): S.cilindro(x+s*.18,y+a-.055,z,.065,.22,tom=.04,tomba=90,**k); S.cilindro(x+s*.29,y+a-.06,z,.07,b,tom=.05,**k); S.cilindro(x+s*.29,y+a-.06+b,z,.07,.06,tom=.1,r2=.03,**k)
@ambiente('galpao_patio')
def _():
    cores(); S=SalaSol(cx=90,horiz=172,olho=1.55); S.amb,S.forca=.27,.52; S.alcance=7.; S.luz_ator=(1.02,.93,.82)
    S.ceu=ceu_poente(90,172,(56,37),19)
    def chao(q):
        f=q.face=='topo'; q.pinta(f,soma=np.array([-.03,0,0,.03])[(acaso_v(np.floor(q.x/1.3+q.z*.2).astype(int),np.floor(q.z/.9).astype(int),2)*4).astype(int)]); q.pinta(f&(acaso_v(np.floor(q.x*9).astype(int),np.floor(q.z*9).astype(int),4)>.985)&(q.z<9),nivel=-1)
        for c in (3.0,4.7): q.pinta(f&(np.abs(q.z-c-.12*np.sin(q.x*.7))<.10)&(np.mod(q.x+q.z,.34)<.2),nivel=-1)
    S.caixa(0,-.12,16,70,.12,44,'terra',-.06,tex=chao,sombra=False)
    # o galpão por fora, com o portão aberto mostrando o corredor
    def chapa(q):
        f=q.face=='frente'; q.pinta(f&(np.mod(q.x,.42)<np.maximum(q.fu,.06)),nivel=-1); q.pinta(f&(q.y<.7),'cimento',soma=.02); q.pinta(f&(np.abs(q.y-.7)<q.fv),nivel=1)
        q.pinta(f&(np.abs(np.abs(q.x+2.4)-2.0)<.12)&(q.y<3.7),cor=('faixa',3)); q.pinta(f&(np.abs(np.abs(q.x+2.4)-2.0)<.12)&(q.y<3.7)&(np.mod(q.y+q.x,.6)<.3),cor=('preto',1))
    Z=8.6
    with S.junto():
        for a,b,c,d in ((-12,-4.3,0,5.2),(-.5,1.5,0,5.2),(-4.3,-.5,3.6,5.2)): S.caixa((a+b)/2,c,Z+.15,b-a,d-c,.3,'chapa',.02,tex=chapa,sombra=False)
    S.caixa(-5.2,5.2,Z+3,14.0,.16,7,'telhado',.08); S.caixa(-2.4,3.75,Z-.5,4.6,.08,1.1,'viga',.05); [S.caixa(x,4.0,Z-.35,.04,.55,.04,'viga',incl=50,sombra=False) for x in (-4.4,-.4)]
    S.caixa(-2.4,-.01,Z+5,3.8,.03,10,'cimento',-.10,sombra=False); S.caixa(-2.4,0,Z+9.4,9,5,.1,'preto',-.05,sombra=False); S.caixa(-2.4,3.9,Z+5,7.6,.1,10,'telhado',-.1,sombra=False)
    for s in (-1,1):
        for i in range(2): porta_paletes(S,-2.4+s*2.4,Z+2.+i*2.6,90*s,sem=80+i+5*s,leve=True,h=3.6)
    with S.nome('cartaz'): quadro(S,-6.4,2.2,Z,w=2.9,h=1.2,mat='azulao',moldura='metal',texto='CARGA E|DESCARGA',alt=.32)
    # caminhão que sai, van, cacto, cerca, barris, poste
    caminhao(S,-3.4,6.9,180,mat='ocre',bau='plast',faixa='azulao')
    van(S,.55,4.6,mat='plast',faixa='azulao')
    cacto(S,2.05,2.6,alt=1.45)
    for x in np.arange(2.2,20,1.5): S.caixa(x,0,10.5,.12,1.1,.12,'compensado',-.05)
    for y in (.45,.85): S.caixa(10.6,y,10.45,18,.10,.05,'compensado',.02)
    poste(S,3.3,9.4,h=6.0,braco=-1.0); palete(S,4.4,7.7,6,caixas=3); S.cilindro(5.4,0,7.9,.3,.9,'aco',.05,tex=lambda q:q.pinta((q.face=='lado')&(np.mod(q.v,.3)<np.maximum(q.fv,.02)),nivel=-1))
    S.livre=dict(x=(-6,6),y=(.2,6),z=(-7,7.5)); return S
