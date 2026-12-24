"""O estúdio da Cygana, a software house: escuro, com um círculo de luz no chão, janela para a cidade, relógio e o painel de linhas espelhado no piso.
Lugares: cygana (fim de tarde), cygana_noite, cygana_amanhecer, cygana_apagada (só a lua). A sala consertada é um estado: conserto 0..1 abre a luz a partir da linha.
Estado: vida (segundos: linha que corre, ponteiro, poeira), hora (17.983 = 17h59), virgula 0..1, conserto 0..1, placa dict(texto='A|B'), painel dict(texto='COCO 1|00'), foco dict(luz=).
Peças com nome: foco, janela, relogio, placa, painel, painel_moldura, regua, mesa, teclado, telefone, fone, caneca, caderno, bau, planta, planta_janela, varal, estante_esq, rascunhos, porta.
CAMERAS = enquadramentos prontos, nome: (lugar, câmera, estado); LUGAR_DE = onde pôr gente e coisas. no_painel(u, y) = um ponto do mundo na face do painel."""
import numpy as np
import motor,formato
from salas import *
from motor import cidade
from acervo.objetos.letras import placa_aviso
from acervo.objetos.estudio_cygana import ALT_T,Linhas,bau_livros,cacto_pequeno,cores,estante_livros,luminaria_foco,mesa_baixa,painel_linhas,rascunho_parede,relogio_grande,varal_papeis
FICHAS=[
 {'id':'cygana','nome':'Cygana','resumo':'estúdio escuro da software house, com círculo de luz, janela, relógio e o painel de linhas','canal':'cygana'},
 {'id':'cygana_noite','resumo':'o estúdio da Cygana de madrugada','canal':'cygana'},
 {'id':'cygana_amanhecer','resumo':'o estúdio da Cygana com o dia nascendo','canal':'cygana'},
 {'id':'cygana_apagada','resumo':'o estúdio da Cygana de luz apagada, só com a lua','canal':'cygana'},
]
ESQ,DIR,FUNDO,TETO,FRENTE=-2.55,2.95,6.3,4.75,-1.7
CIRC=(.05,3.80); RAIO=1.12                      # o círculo de luz no chão
JAN=(-2.28,1.62,-1.12,3.22)                      # vão da janela na parede do fundo
PA,PB=(.86,6.22),(2.90,3.79)                    # as duas pontas do painel, no chão
PG=float(np.degrees(np.arctan2(PA[1]-PB[1],PB[0]-PA[0]))); PM=((PA[0]+PB[0])/2,(PA[1]+PB[1])/2); PL_=float(np.hypot(PB[0]-PA[0],PB[1]-PA[1])); PH=4.62
PADRAO=Linhas(larg=PL_,alt=PH); LINHA=PADRAO.linha; linha_y=PADRAO.y      # o painel como ele vem; quem troca os textos usa S.grupos['painel'].pecas[0].linhas
def no_painel(u,y,frente=.10):
    """Ponto do mundo a u metros da borda esquerda do painel, na altura y, `frente` metros à frente dele."""
    a=np.radians(PG); l=u-PL_/2; return (PM[0]+l*np.cos(a)-frente*np.sin(a),y,PM[1]-l*np.sin(a)-frente*np.cos(a))
def ONDE_VIRGULA(linhas=PADRAO,texto=None):
    """Ponto (x, y, z) do mundo no centro do buraco da vírgula, na face do painel."""
    return no_painel(*linhas.buraco(texto))
class SalaCygana(Sala):
    """Sala com três luzes que a base não tem: o foco redondo no chão, com sombra de gente; o sol que entra pela janela; e o painel espelhado
    no piso. Tudo vira peso por ponto, somado às lâmpadas."""
    jan_sol=None; _cons=0.
    def _aplica(s,est):
        est=est if 'vida' in est else {'vida':0.,**est}      # poeira e vapor têm lugar já no instante 0
        c=est.get('conserto',0.); s._cons=0. if isinstance(c,dict) else float(c); return Sala._aplica(s,est)
    def geometria(s,cam=None,estavel=True):
        g=Sala.geometria(s,cam,estavel); P,Q,nor,ok=g['P'],g['Q'],g['nor'],g['ok']; quem=[p for p in s.pecas if p.sombra and not p.some]; O=g['cam'].O; N=len(P); pt=g['pontos']
        L=np.array([-.16,1.,-.20]); L/=np.linalg.norm(L); X=P-L*(P[:,1]/L[1])[:,None]; d=np.hypot(X[:,0]-CIRC[0],X[:,2]-CIRC[1]); lz=ok&(nor@L>.05)&(P[:,1]<2.9)
        k=np.where(lz&(d<RAIO))[0]; k=k[~s._oclui(Q[k],L,4.,quem)]; g['sol']=(L,k)
        k=np.where(lz&(d>=RAIO)&(d<RAIO+.13))[0]; k=k[~s._oclui(Q[k],L,4.,quem)]; w=np.zeros(N); w[k]=1.; w[ok&(np.abs(P[:,1])<.02)&(d<RAIO)]=.75; pt[s.i_anel]=w      # na sombra, dentro do círculo, sobra uma luz de volta
        w=np.zeros(N)
        if s.jan_sol:      # o sol que atravessa o vão da janela
            L=np.array(s.jan_sol,float); L/=np.linalg.norm(L); t=(FUNDO-P[:,2])/L[2]; X=P+t[:,None]*L; m=ok&(t>0)&(nor@L>0)&(X[:,0]>JAN[0]+.05)&(X[:,0]<JAN[2]-.05)&(X[:,1]>JAN[1]+.05)&(X[:,1]<JAN[3]-.05)&(np.abs(X[:,0]-(JAN[0]+JAN[2])/2)>.045)&(np.abs(X[:,1]-(JAN[1]+(JAN[3]-JAN[1])*.62))>.045); k=np.where(m)[0]; k=k[~s._oclui(Q[k],L,8.,quem)]; w[k]=1.; c=k[((np.hypot(P[k,0]-CIRC[0],P[k,2]-CIRC[1])>RAIO+.13)|(not s.sol['forca']))&(np.abs(P[k,1])<.004)]; g['ram'].ravel()[c]=NOMES.index('cyg_sol')      # no chão, o sol da janela tem cor
        pt[s.i_jan]=w
        w=np.zeros(N); chao=np.where(ok&(np.abs(P[:,1])<.004)&(nor[:,1]>.9))[0]      # piso encerado: as linhas do painel e a janela aparecem nele
        if len(chao) and s.brilho_piso:
            d=(P[chao]-O)*np.array([1,-1,1]); p=s.grupos['painel'].pecas[0]
            if not p.some:
                t,f=p.hit(Q[chao],d); m=np.isfinite(t)&(f==4); j=chao[m]; m2=~s._oclui(Q[j],np.zeros(3),0,[]); R=P[j]+t[m][:,None]*d[m]; u,v,*_=p.coords(R,f[m]); n=p.linhas.nivel(u+.02*np.sin(R[:,1]*31),v,p.est); w[j]=np.where(n>=2,1.,0.)*(v<3.4)
            d_=(P[chao]-O)*np.array([1,-1,1]); t=(FUNDO-P[chao,2])/np.maximum(d_[:,2],1e-6); X=P[chao]+t[:,None]*d_; m=(t>0)&(X[:,0]>JAN[0])&(X[:,0]<JAN[2])&(X[:,1]>JAN[1])&(X[:,1]<JAN[3])&(np.abs(X[:,0]-(JAN[0]+JAN[2])/2)>.04); w[chao[m]]=np.maximum(w[chao[m]],s.brilho_jan)
        w[np.hypot(P[:,0]-CIRC[0],P[:,2]-CIRC[1])<RAIO+.13]=0; pt[s.i_piso]=w      # dentro do círculo a luz é tanta que não há reflexo
        w=np.zeros(N)
        if s._cons>0:      # a luz do conserto: um círculo que cresce a partir da linha, com a frente mais forte
            c=np.array(s.virgula); r=np.linalg.norm(P-c,axis=1); R=s._cons*8.5; w=np.where(r<R,.55,0.); w=np.where((r<R)&(r>R-.55),1.,w)*ok
        pt[s.i_onda]=w; g['luzes']=np.ones(len(s.pontos))*g['luzes']; return g
HORAS={      # luz geral, luz de cima, foco, painel, rampa do céu, luzes na cidade, sol que entra
 'tarde':dict(amb=.17,forca=.20,foco=.52,base=0,sol=(-.42,.40,1.),f_sol=.26,brilho=.8,ceu=('#5A3B52','#8C4F55','#C4705A','#E59A6B','#F3C48C','#FBE3B4'),pred=('#2A2233','#3A2D3F','#50394A','#6B4B55','#8B6260','#B08070'),jan=('luz',2),luar=0,chao=('#0F1016','#1E1A22','#5A3A3C','#A8644C','#D08A60','#EDB483')),
 'noite':dict(amb=.145,forca=.17,foco=.50,base=0,sol=None,f_sol=0.,brilho=.35,ceu=('#0B0E1C','#111629','#1A2038','#262C49','#363B5C','#4C4E70'),pred=('#090B16','#0F1220','#171B2E','#22273D','#30354F','#454A66'),jan=('luz',2),luar=1,chao=('#0F1016','#191A23','#272934','#3A3E52','#5A6078','#8088A0')),
 'amanhecer':dict(amb=.185,forca=.21,foco=.44,base=-1,sol=(-.62,.50,1.),f_sol=.22,brilho=.9,ceu=('#41506E','#6A7490','#9C95A6','#D0AFAE','#EFD0B8','#FBEBD2'),pred=('#2B3246','#3B4359','#50586E','#6B7086','#8B8A9A','#B0A8AE'),jan=('luz',1),luar=0,chao=('#0F1016','#20202B','#4E4854','#8E7C7C','#CDB3A2','#EDD6BE')),
 'apagada':dict(amb=.085,forca=.13,foco=0.,base=-2,sol=(-.45,.62,1.),f_sol=.17,brilho=.5,ceu=('#0D1224','#141B33','#1E2745','#2B3557','#3D476B','#566084'),pred=('#080A14','#0D101E','#14182A','#1D2238','#2A3049','#3D4460'),jan=('luz',1),luar=1,chao=('#0F1016','#14161F','#26304A','#3F5074','#6078A0','#90A6C4'))}
def estudio_cygana(hora='tarde',extra=None,poeira=True,textos=None,texto='COCO 1|00'):
    """hora: tarde, noite, amanhecer ou apagada. textos e texto = o que o painel diz (acervo/objetos/estudio_cygana.py, Linhas).
    poeira=False: sem os pontos claros que descem no ar (de perto eles viram sujeira sobre letra e parede lisa). extra(S) põe na sala peças em volume de uma história, sem mexer aqui: @ambiente('minha_sala') sobre lambda: estudio_cygana('tarde',extra=f)."""
    H_=HORAS[hora]; S=SalaCygana(cx=90,horiz=166,olho=1.42,limpa=True); S.deitada=dict(cx=240,hz=108,f=335); cores(); moveis.rampas(); S.amb,S.forca=H_['amb'],H_['forca']; S.alcance=2.2; S.brilho_piso=1; S.brilho_jan=H_['brilho']; S.jan_sol=H_['sol']; S.luz_ator={'tarde':(.97,.92,.88),'noite':(.86,.88,.98),'amanhecer':(.95,.93,.94),'apagada':(.52,.58,.80)}[hora]
    rampa('cyg_ceu',*H_['ceu']); rampa('cyg_pred',*H_['pred']); rampa('cyg_sol',*H_['chao'])
    PAP=4 if H_['foco'] else 1
    def parede(q):
        f=(q.face=='frente')|(q.face=='tras')|(q.face=='esq')|(q.face=='dir')
        q.pinta(f&(q.y<.14),cor=('cyg_parede',0)); q.pinta(f&(np.abs(q.y-.15)<q.fv*.6),cor=('cyg_parede',3)); q.pinta(f&(q.y>3.62)&(q.y<3.62+np.maximum(q.fv,.02)),cor=('cyg_parede',3)); q.pinta(f&(q.y>=3.64+q.fv),nivel=-1)
    def piso(q):
        f=q.face=='topo'; j=(np.abs(np.mod(q.x+.55,1.2))<q.fu)|(np.mod(q.z+.1,1.2)<q.fv); c=np.hypot(q.x-CIRC[0],q.z-CIRC[1])<RAIO+.13; q.pinta(f&j&(~c if H_['foco'] else True),nivel=-1)
    S.comodo(esq=ESQ,dir=DIR,fundo=FUNDO,teto=TETO,frente=.5,vaos_fundo=[JAN],tex_fundo=parede,tex_esq=parede,tex_dir=parede,tex_piso=piso,mat='cyg_parede',mat_piso='cyg_piso',mat_teto='cyg_teto',tex_teto=lambda q:q.pinta(q.face=='base',cor=('cyg_teto',1)))
    S.fecha(frente=FRENTE,mat='cyg_parede',tex_dir=parede,tex_esq=parede,tex_frente=parede); S.livre=dict(x=(ESQ+.3,DIR-.3),y=(.10,4.4),z=(FRENTE+.25,5.6))
    # pesos de luz próprios: entram como lâmpadas para obedecer ao estado
    def peso(forca,nome=None):
        i=len(S.pontos)
        if nome:
            with S.nome(nome): S.lampada(0,-50,0,forca,1e-3)
        else: S.lampada(0,-50,0,forca,1e-3)
        return i
    S.sol=dict(dir=(-.16,1.,-.20),panos=[],forca=H_['foco']*.72); S.i_anel=peso(H_['foco']*.42); S.i_jan=peso(H_['f_sol'],'janela_luz'); S.i_piso=peso(.105); S.i_onda=peso(.21)
    # teto: vigas, trilho e o projetor que faz o círculo
    for z in (1.0,3.0,5.0): S.caixa(.2,TETO-.20,z,5.5,.20,.16,'cyg_teto',.10,sombra=False)
    S.caixa(CIRC[0]+.35,TETO-.32,3.8,.07,.06,4.4,'cyg_painel',.10,sombra=False)
    luminaria_foco(S,CIRC[0]+.10,CIRC[1]+.62,teto=TETO,acesa=bool(H_['foco']))
    # janela e a cidade
    x0,y0,x1,y1=JAN; xm=(x0+x1)/2
    with S.nome('janela'):
        with S.junto():
            for a in (x0+.03,xm,x1-.03): S.caixa(a,y0,FUNDO+.09,.055,y1-y0,.06,'cyg_painel',.18,sombra=False)
            for y in (y0,y0+(y1-y0)*.62-.025,y1-.055): S.caixa(xm,y,FUNDO+.09,x1-x0,.055,.06,'cyg_painel',.18,sombra=False)
        S.caixa(xm,y0-.06,FUNDO-.05,x1-x0+.18,.06,.24,'cyg_madeira',.16,sombra=False)
    cid=cidade(S.cx,162,[(-99,('cyg_ceu',5)),(22,('cyg_ceu',4)),(34,('cyg_ceu',3)),(48,('cyg_ceu',2)),(64,('cyg_ceu',1))],[('cyg_pred',4,30,10),('cyg_pred',2,17,11)],janelas=H_['jan'],semente=12)
    def ceu(xx,yy):
        i=cid(xx,yy); C=motor.PAL[NOMES.index('cyg_ceu')]
        if H_['luar']:
            d=np.hypot(xx-14,yy-109); L=motor.PAL[NOMES.index('luz')]; i[d<8.6]=C[3]; i[d<6.6]=L[4]; i[(d<6.6)&(np.hypot(xx-11.6,yy-106.8)>6.2)]=L[1]
            for a,b in ((4,101),(30,103),(38,112),(25,118),(35,124),(6,124)): i[(xx==a)&(yy==b)]=C[5]
        elif hora=='tarde':
            for y,a,w in ((112,2,18),(114,8,22),(105,24,16)): i[(yy==y)&(xx>=a)&(xx<a+w)]=C[5]
        return i
    S.ceu=ceu
    # relógio grande: 17h59 e seis em ponto têm de ser diferentes a olho nu
    relogio_grande(S,-.30,FUNDO,hora=dict(tarde=17+59/60,noite=3.2,amanhecer=6.1,apagada=2.4)[hora],papel=4 if hora!='apagada' else 1)
    # placa que aparece quando o estado traz texto
    placa_aviso(S,-.13,FUNDO,1.08,papel='cyg_papel',tinta='cyg_parede')
    # o painel de linhas, do chão ao teto, e a régua com peças soltas
    L_=painel_linhas(S,*PM,PG,textos=textos,texto=texto,larg=PL_,alt=PH,base=H_['base']); S.virgula=ONDE_VIRGULA(L_) if '|' in texto else no_painel(PL_/2,2.3)
    if hora!='apagada': S.lampada(*no_painel(PL_*.55,2.3,.5),.10,2.6)
    # mesa baixa: teclado, telefone, caneca, caderno
    mesa_baixa(S,-1.42,4.42)
    # embaixo da janela: baú com livros, planta; na parede esquerda, estante e mais rascunhos
    bau_livros(S,-2.20,5.95)
    with S.nome('planta'): planta_redonda(S,-2.33,5.72,alt=1.22,r=.17,h=.34,fr=.095,larg=.42,mat='cyg_planta',vaso='cyg_papel')
    cacto_pequeno(S,-1.32,FUNDO-.06,y0)
    varal_papeis(S,(-2.5,4.10,5.75),(.95,4.35,6.10),papel=PAP)
    estante_livros(S,ESQ,3.0)
    for i in range(6): rascunho_parede(S,ESQ+.012,1.55+(i%2)*.52,4.35+(i//2)*.42,i*3+1,-90,PAP)
    moveis.porta_parede(S,-.6,FRENTE,180,mat='cyg_madeira',batente='cyg_parede',nome='porta'); S.controles['hora']=lambda v:{'relogio':dict(hora=v)}
    # o ar da sala: poeira que desce devagar na luz da luminária e o vapor da caneca (só com a luz acesa)
    NP=9 if H_['foco'] and poeira else 0; NV=3 if H_['foco'] else 0
    for i in range(NP):
        with S.nome(f'po{i}'): S.caixa(CIRC[0]-.95+1.75*((i*4%NP)+.6*acaso('px',i))/NP,0,4.55+acaso('pz',i)*.75,.021,.021,.01,'cyg_papel',tex=lambda q,i=i:fx(q,tudo(q),'cyg_papel',i%2),sombra=False)
    for i in range(NV):
        with S.nome(f'vapor{i}'): S.caixa(-1.97,.61,4.44,.022,.05,.01,'cyg_papel',tex=lambda q,i=i:fx(q,tudo(q),'cyg_papel',0),sombra=False)
    def vida(v):
        r={'painel':dict(t=round(v*4)/4),'relogio':dict(t=float(int(v)))}
        for i in range(NP): u=(round(v*6)/6*(.045+.03*acaso('pv',i))+acaso('pf',i))%1; r[f'po{i}']=dict(visivel=.06<u<.94,x=round(.10*np.sin(u*9+i)*60)/60,y=round((2.15-1.95*u)*60)/60)
        for i in range(NV): u=(round(v*6)/6*.42+i/NV)%1; r[f'vapor{i}']=dict(visivel=u<.86,x=round(.035*np.sin(u*7+i*2)*57)/57,y=round(u*.34*57)/57)
        return r
    S.controles['vida']=vida; S.controles['virgula']=lambda v:{'painel':dict(virgula=v)}; S.controles['conserto']=lambda v:{'painel':dict(v=v,virgula=1. if v>0 else 0.)}
    if extra: extra(S)
    return S
for _n,_h in (('cygana','tarde'),('cygana_noite','noite'),('cygana_amanhecer','amanhecer'),('cygana_apagada','apagada')): ambiente(_n)(lambda h=_h:estudio_cygana(h))
def _det(u,i,d,hz=160): c=no_painel(u,1,d); return dict(x=c[0],z=c[2],y=linha_y(i)+.05,giro=PG,hz=hz)
CAMERAS={      # Plano('cygana', camera=CAMERAS['sala_aberto'][1], estado={**CAMERAS['sala_aberto'][2], 'vida': ...})
 'sala_aberto':('cygana',dict(z=-.6),dict(hora=17.983)),
 'sala_aberto_recuado':('cygana',dict(z=-1.1),dict(hora=17.983)),
 'sala_medio':('cygana',dict(z=.9,x=.25,y=1.35,hz=172),dict(hora=18.)),
 'sala_close':('cygana',dict(z=1.75,x=-.12,y=.62,hz=165),{}),
 'sala_por_tras':('cygana',dict(x=-1.5,z=2.2,y=.55,giro=PG,hz=248),dict(foco=dict(visivel=False))),
 'sala_mesa':('cygana_noite',dict(z=1.9,x=-1.15,y=1.2,hz=165),dict(hora=2.2)),
 'sala_pes':('cygana',dict(z=2.35,x=-.12,y=.16,hz=196),{}),
 'sala_amanhecer':('cygana_amanhecer',dict(z=1.35,x=-.30,y=1.1,hz=165),dict(hora=6.1)),
 'sala_detalhe':('cygana',_det(1.0,LINHA,1.584),{}),
 'sala_escura':('cygana_apagada',dict(z=2.0,x=.55,y=1.05,hz=170),{}),
 'sala_escura_alto':('cygana_apagada',dict(z=2.0,x=.70,y=1.45,hz=160),{}),
}
if formato.HORIZONTAL: CAMERAS={n:(l,{**c,'f':252,'hz':c['hz']-25} if 'hz' in c else c,e) for n,(l,c,e) in CAMERAS.items()}      # a tela é 50 px mais baixa: o assunto continua a meia altura, na lente em que cada quadro foi feito
LUGAR_DE={     # (x, z) no chão; três números = (x, y, z)
 'cygana':dict(luz=(-.18,3.75),direita_da_luz=(1.12,4.0),atras_da_mesa=(-1.22,4.95),frente_do_painel=tuple(no_painel(1.75,0,1.6)[i] for i in (0,2)),
   mesa=(-1.42,.50,4.42),teclado=(-1.46,.53,4.32),telefone=(-.96,.53,4.40),parapeito=(-1.70,JAN[1],FUNDO-.12),na_face_do_painel=no_painel(1.55,.92,.03),virgula=ONDE_VIRGULA(),porta=(ESQ,2.0)),
}
