"""Uma praia com quiosque de coco, mar que se mexe e coqueiros. Lugares: praia (sol forte), praia_tarde (dourada e calma).
Estado: vida (segundos: mar, folhas, nuvens, barco, gaivotas), mare (metros a mais de mar), visor dict(texto=), placa dict(texto='A|B').
Peças com nome: chao, nuvens, barco, gaivota0-1, quiosque, cocos_quiosque, visor, placa, guarda_sol, cadeira, isopor, prancha, castelo, coq0-3, coqb0-3.
CAMERAS = enquadramentos prontos, nome: (lugar, câmera, estado); LUGAR_DE = onde pôr gente e coisas, em metros."""
import numpy as np
import motor,formato
from salas import *
from acervo.objetos.praia import QB,TEMPO,castelo,coqueiro,cores,espreguicadeira,guarda_sol,isopor,moita,nuvem,prancha,quiosque
FICHAS=[
 {'id':'praia','resumo':'praia de sol forte, com quiosque de coco, mar e coqueiro','canal':'livre'},
 {'id':'praia_tarde','resumo':'a mesma praia no fim da tarde, dourada e calma','canal':'livre'},
]
k0=dict(sombra=False); QX,QZ=1.46,6.55      # o centro do quiosque
class SalaPraia(Sala):
    """Sem `vida` no estado, vale o instante 0: dos quatro desenhos de vento e dos dois da gaivota, um só aparece."""
    def _aplica(s,est): return Sala._aplica(s,est if 'vida' in est else {'vida':0.,**est})
def _costa(x,base): return base+.16*x+.30*np.sin(x*.55+.6)
def praia(hora='sol',extra=None,visor='COCO 1,00',placa='COCO|GELADO'):
    """hora: 'sol' ou 'tarde'. visor e placa = os textos do quiosque. extra(S): peças em volume de uma história (caminhão, montanha), sem mexer aqui:
    @ambiente('minha_praia') sobre lambda: praia('sol', extra=f)."""
    H_=TEMPO[hora]; S=SalaPraia(cx=90,horiz=150,olho=1.5,limpa=True); S.deitada=dict(cx=240,hz=130,f=252); moveis.rampas(); cores(hora); tarde=hora=='tarde'
    S.amb,S.forca=H_['amb'],H_['forca']; S.alcance=9.; S.chave=np.array(H_['chave'],float); S.chave/=np.linalg.norm(S.chave)
    if H_['luz']: S.luz_ator=H_['luz']
    SOLX=(.018 if tarde else -9.)
    def chao(q):
        f=q.face=='topo'; x,z=q.x,q.z; t=q.est.get('t',0.); d=z-_costa(x,H_['costa']-q.est.get('mare',0.)); lim=-.10-.42*(.5+.5*np.sin(t*1.05+x*.35))-.14*np.sin(x*1.7+t*.5)-.06*np.sin(x*4.3-t*.8); mx=-1.05-.16*np.sin(x*1.3)-.10*np.sin(x*3.1+1)
        # areia seca: ondas de vento, pegadas, conchas
        seca=f&(d<mx); g=np.sin(z*7.5+1.4*np.sin(x*1.15)+.7*np.sin(x*3.1)); q.pinta(seca&(z<7.6)&(g>1-np.maximum(q.fv*7.5,.10))&(np.sin(x*1.9+z*2.3)>.15),nivel=-1); q.pinta(seca&(np.hypot((x+1.9)*.5,z-3.1)<.55)&(g>.55),soma=0)
        for k in range(11):
            px=-1.75+k*.33+.05*(k%2); pz=2.75+k*.36+.10*np.sin(k); a=.35; u=(x-px)*np.cos(a)-(z-pz)*np.sin(a); v=(x-px)*np.sin(a)+(z-pz)*np.cos(a); u=u-(.07 if k%2 else -.07); q.pinta(seca&((u/.055)**2+(v/.12)**2<1),nivel=-1)
        i,j=np.floor(x/.42).astype(int),np.floor(z/.42).astype(int); a=acaso_v(i,j,9); cx,cz=(i+.2+.6*acaso_v(i,j,10))*.42,(j+.2+.6*acaso_v(i,j,11))*.42; k=seca&(a>.90)&(z<8)&(np.abs(x-cx)<np.maximum(q.fu*.8,.016))&(np.abs(z-cz)<np.maximum(q.fv*.6,.016)); fx(q,k&(a>.95),'pr_pano',5); fx(q,k&(a<=.95),'pr_areia',1)
        # areia molhada: espelha o céu
        m=f&(d>=mx)&(d<lim); fx(q,m,'pr_molhada',3); fx(q,m&(d>lim-.34-.10*np.sin(x*2.2)),'pr_molhada',4); fx(q,m&(d<mx+np.maximum(q.fv,.03)),'pr_molhada',2)
        # mar: faixas de cor, do raso ao fundo
        s=f&(d>=lim); on=.5*np.sin(x*.9+t*.7)+.35*np.sin(x*2.1-t*.5); fx(q,s,'pr_mar',3)
        for a,n in ((2.4,2),(7.5,1),(24.,0)): fx(q,s&(d>a+on*(.45+a*.05)),'pr_mar',n)
        fx(q,s&(z>150),'pr_mar',1 if not tarde else 2)
        # renda de espuma no raso
        r1=np.sin(x*3.3+1.2*np.sin(z*2.1+t*.6)+t*.3)+np.sin(z*4.6+1.1*np.sin(x*1.7-t*.4)-t*.9); fx(q,s&(d<2.9)&(np.abs(r1)<.16+.10*(d<1.2)),'pr_mar',4)
        # cristas que vêm vindo e quebram
        for k in range(4):
            u=(t/9.+k/4.)%1; D=15.*(1-u)**1.35+.15; am=np.sin(np.pi*min(1,u*1.15)); y_=d-D-.35*np.sin(x*.55+k*2.1)-.12*np.sin(x*1.6+k); c=np.sin(x*(.42+.10*k)+k*2.3+.15*t); on_=s&(c>.30-.9*u); e=np.maximum(q.fv*1.05,.10+.30*u)
            fx(q,on_&(y_>-e*1.1)&(y_<0),'pr_mar',4 if u<.45 else 5); fx(q,on_&(y_>=0)&(y_<np.maximum(q.fv,.16)),'pr_mar',1 if D<6 else 0); (fx(q,on_&(y_>-e*2.6)&(y_<=-e*1.1)&(acaso_v(np.floor(x*7).astype(int),k)>.45),'pr_mar',4) if u>.5 else None)
        # beira: a espuma que lambe a areia
        fx(q,s&(d<lim+np.maximum(.42+.14*np.sin(x*2.6+t),q.fv)),'pr_mar',4); fx(q,s&(d<lim+np.maximum(.17+.07*np.sin(x*5.1-t),q.fv*1.1)),'pr_mar',5)
        # brilhos: riscos curtos que acendem e apagam; no poente, o caminho do sol
        L=np.log(np.maximum(d,.5)+2)*13; l=np.floor(L).astype(int); w=.030*z; c=np.floor(x/np.maximum(w,.05)+acaso_v(l,1)*9+t*.12).astype(int); a=acaso_v(c,l,int(t*3)//2); meio=np.mod(L,1)<.5
        if tarde: p=np.abs(x/z-SOLX); fx(q,s&(d>2.2)&meio&(p<.050+.30/np.maximum(z,4))&(a>.34),'pr_mar',5); fx(q,s&(d>2.2)&meio&(p<.11+.5/np.maximum(z,4))&(a>.78),'pr_mar',4)
        fx(q,s&(d>3.)&(z<140)&meio&(a>(.955 if not tarde else .965)),'pr_mar',4)
    with S.nome('chao'): S.caixa(0,-6,600,900,6,1210,'pr_areia',.0,tex=chao,**k0)
    # céu, morro com farol, nuvens
    def ceu(xx,yy):
        P=motor.PAL[NOMES.index('pr_ceu')]; M=motor.PAL[NOMES.index('pr_morro')]; a=S.cam0.hz-yy; img=np.zeros(xx.shape+(3,),np.float32); o=np.sin(xx*.16)*1.1+np.sin(xx*.061+1)*2.; img[:]=P[5]
        for h,n in ((7,4),(26,3),(58,2),(100,1),(158,0)): img[a+o>h]=P[n]
        x=np.mod(xx+200,620)-200
        if tarde:
            for h,l,x0,w in ((31,1,-40,74),(33,2,-22,38),(47,1,96,70),(64,1,-80,46),(66,1,120,30),(20,1,70,40)): img[(np.abs(a-h)<=l*.6)&(x>=x0)&(x<x0+w)]=P[5]
            d=np.hypot(xx-(90+SOLX*252),a-15.5); img[d<20]=P[4]; img[d<15]=P[5]; img[d<11.5]=motor.hexs('#FFFBE4')[0]
        h1=13*np.clip(1-((x-4)/50.)**2,0,1)+4*np.clip(1-((x-40)/34.)**2,0,1)+.8*np.sin(x*.5); h2=7*np.clip(1-((x-150)/46.)**2,0,1)+.6*np.sin(x*.4)
        k=a<h2; img[k&(a>=-3)]=M[4]; k=a<h1; img[k&(a>=-3)]=M[3]; img[k&(a>=-3)&(x>4+a*1.4+3*np.sin(a))]=M[2]
        b=lambda x0,y0,w,h:(x>=x0)&(x<x0+w)&(a>=y0)&(a<y0+h); T=motor.PAL[NOMES.index('pr_pano')]
        if not tarde: img[b(20,11,4,11)]=T[5]; img[b(23,11,1,11)]=T[3]; img[b(20,15,4,2)]=M[0]; img[b(19,22,6,1)]=M[0]; img[b(20,23,4,2)]=T[5]; img[b(20,25,4,1)]=M[0]; img[b(21,26,2,1)]=M[0]
        else: img[b(62,1,4,11)]=T[3]; img[b(65,1,1,11)]=T[2]; img[b(62,5,4,2)]=M[0]; img[b(61,12,6,1)]=M[0]; img[b(62,13,4,2)]=T[5]; img[b(62,15,4,1)]=M[0]; img[b(63,16,2,1)]=M[0]
        return img
    S.ceu=ceu
    with S.nome('nuvens'):
        for i,(c,l,w,h) in enumerate(((36,40,74,24),(150,62,52,17),(96,92,30,8),(-60,70,60,20),(230,40,80,26)) if not tarde else ((150,112,46,9),(10,96,34,7),(236,100,70,14),(-70,90,60,12))):
            im,m=nuvem(w,h,i+3); z=90.; S.recorte(im,m,(c-90)*z/252,1.5+(150-l-h/2)*z/252,z,(m.shape[1]/2,m.shape[0]/2),sombra=False)
    with S.nome('barco'):
        S.recorte(*desenho("""
.....b....
....bbc...
....bbc...
...bbbcc..
...bbbcc..
..bbbbccc.
..bbbbccc.
.bbbbbcccc
.....d....
tttttttttt
.uuuuuuuu.
""",dict(b=('pr_pano',5),c=('pr_pano',3),d=('pr_pau',1),t=('pr_tinta',2),u=('pr_tinta',0))),(118-90)*70/252,.0+.35,70.,(5,11),sombra=False)
    for k,d in enumerate(("""
aa.....aa
.aaa.aaa.
...aba...
""","""
...aba...
.aaa.aaa.
aa.....aa
""")):
        with S.nome(f'gaivota{k}'):
            for c,l in ((60,86),(72,92)): S.recorte(*desenho(d,dict(a=('pr_pano',5 if not tarde else 1),b=('pr_pano',2 if not tarde else 0))),(c-90)*40/252,1.5+(150-l)*40/252,40.,(4.5,1.5),sombra=False)
    # quiosque, guarda-sol, coqueiros, miudezas
    quiosque(S,QX,QZ,visor,placa); guarda_sol(S,-1.42,5.35); espreguicadeira(S,-1.72,4.95,-24)
    coqueiro(S,-2.35,6.6 if not tarde else 6.3,5.1,.95,1.75,1,'coq'); coqueiro(S,5.3,8.8,5.8,-.85,1.9,5,'coqb')
    isopor(S,-.98,5.25)
    prancha(S,-2.42,5.7); castelo(S,1.42,4.75)
    for x,z,l,a,s_ in ((3.3,6.4,1.4,.55,1),(4.4,7.4,1.8,.75,2),(-3.6,6.4,1.5,.6,3),(-4.6,7.6,2.0,.8,4),(2.95,7.7,1.0,.5,6)): moita(S,x,z,l,a,s_)
    S.livre=dict(x=(-5,5),y=(.12,9.),z=(-4.5,7.))
    def vida(v):
        k=int(v*2.4)%4; g=int(v*4)%2 if (v%6)<3.4 else 0; r={'chao':dict(t=round(v*8)/8),'nuvens':dict(x=round(v*.9*2.8)/2.8*.36),'barco':dict(x=-round(v*.30*3.6)/3.6)}
        for n in ('coq','coqb'): r.update({f'{n}{i}':dict(visivel=i==k) for i in range(4)})
        r.update({f'gaivota{i}':dict(visivel=i==g,x=round(v*.75*6.3)/6.3,y=round(.25*np.sin(v*.8)*6.3)/6.3) for i in (0,1)}); return r
    S.controles['vida']=vida; S.controles['mare']=lambda v:{'chao':dict(mare=v)}
    if extra: extra(S)
    return S
@ambiente('praia')
def _(): return praia('sol')
@ambiente('praia_tarde')
def _(): return praia('tarde')
CAMERAS={      # Plano('praia', camera=CAMERAS['praia_aberto'][1], estado={**CAMERAS['praia_aberto'][2], 'vida': ...})
 'praia_aberto':('praia',dict(z=-.5),{}),
 'praia_vendedor':('praia',dict(z=1.0,x=.05,y=1.4,hz=165),{}),
 'praia_celular':('praia',dict(z=1.6,x=.1,y=1.0,hz=190),{}),
 'praia_close':('praia',dict(z=2.2,x=-.1,y=1.35,hz=160),{}),
 'tarde_aberto':('praia_tarde',dict(z=-.4),dict(mare=1.7)),
 'tarde_medio':('praia_tarde',dict(z=1.5,x=.05,y=.75,hz=185),dict(mare=1.7)),
 'tarde_close':('praia_tarde',dict(z=2.6,x=-.30,y=.62,hz=190),dict(mare=1.7)),
 'tarde_ceu':('praia_tarde',dict(z=-1.4,hz=212,y=1.2),{}),
}
if formato.HORIZONTAL: CAMERAS={n:(l,{**c,'f':252,'hz':c['hz']-25} if 'hz' in c else c,e) for n,(l,c,e) in CAMERAS.items()}      # a tela é 50 px mais baixa: o assunto continua a meia altura, na lente em que cada quadro foi feito
LUGAR_DE={     # (x, z) no chão; três números = (x, y, z)
 'praia':dict(frente=(-.55,3.9),balcao=(QX,QB,QZ-.90),areia_livre=((-1.,6.5),(1.4,8.)),fundo_esquerda=(-3.25,8.0)),
 'praia_tarde':dict(frente=(-.55,3.9),direita=(.75,4.1),na_agua=(-.30,5.9),na_agua_direita=(.62,5.6),ceu=(0.,8.6,30.)),
}
