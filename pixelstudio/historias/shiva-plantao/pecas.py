"""Peças próprias de «Plantão»: poses novas, objetos de mão refeitos, desenhos de detalhe (dinossauro, mãos, pinça) e efeitos.
Nada aqui muda o estúdio: as trocas são feitas em memória, só neste vídeo."""
import os,hashlib
import numpy as np, motor, efeitos, gente, gente_poses as gp, gente_objetos as go, gente_elenco, gente_cabeca
from math import sin,cos,pi,exp
from functools import lru_cache
from gente_tela import Tela as TelaG, RAMPA, rampa as rampa_g, hexs
from efeitos import C,cola,pontos,reta
from acervo.acoes.extras import conta_dedos, culpa_sentado, de_quatro, mao_apoiada as mao_no_paciente, puxa_manga, varrer
from acervo.efeitos.de_perto import _ator, _tela_mao, cola_a
from acervo.efeitos.extras import guarda_chuva as e_guarda_chuva, plim as e_plim
from acervo.objetos.consultorio_de_perto import bolacha, dino, tomada
from acervo.objetos.maos import _manga, _sai, mao_borda
# muda a cor invisível da marca quando este arquivo muda: refaz só o cache deste vídeo
VERSAO='#'+hashlib.sha1(open(os.path.abspath(__file__),'rb').read()).hexdigest()[:6]
rampa_g('pc','#4A4550','#8A827C','#BDB3A2','#DDD3BC','#F0E8D2')
rampa_g('listrado','#1E2A4A','#36507E','#6282AE','#9AB4CC','#D2DEDC')
rampa_g('manta','#101C3C','#1E3568','#2F5296','#4A76BC','#7BA3D6')

# elenco: o menino em casa, de moletom listrado e sem a capa --------------------------------------------------------------
if 'crianca_casa' not in gente_elenco.ELENCO:
    d=dict(gente_elenco.ELENCO['crianca']); d.update(kind='tee',top='listrado',sleeve='long',pants='mostarda',shoe='sneak',cabeca='mae',cap=None,dino=None,larg=.66)
    gente_elenco.ELENCO['crianca_casa']=d; gente.PASSO['crianca_casa']=gente.PASSO['crianca']

# poses novas ---------------------------------------------------------------------------------------------------------
def _nova(nome,dur,repete,f,nota=''): gp.A[nome]=dict(f=f,dur=dur,repete=repete,passo=None,nota=nota); gente.ACOES[nome]=dict(dur=dur,repete=repete,nota=nota)
_nova('de_quatro',1.6,True,de_quatro,'de quatro, parado, uma mão pode ir à frente; só de lado')
_nova('varrer',1.0,False,varrer,'limpa a bancada com o braço')
def lupa_mao(t,c,x):
    """Leva a mão à testa e desce (ou sobe) a lupa."""
    P=gp.em_pe(0,c,x); P.update(gp.chaves(t,[(0,{'md':(16,-30,8),'cd':(.8,-1,-.2),'cab':(0,0)}),(.28,{'md':(7,17,12),'cab':(0,1)},gp.volta),(.42,{'md':(7,11,13),'cab':(0,0)}),(.8,{'md':(15,-28,9)})])); P.update(hd='segura',fd=2); return P
_nova('lupa_mao',.8,False,lupa_mao)
_nova('mao_no_paciente',3.2,True,mao_no_paciente)
_nova('conta_dedos',2.1,True,conta_dedos)
_nova('puxa_manga',2.2,True,puxa_manga)
_nova('culpa_sentado',3.2,True,culpa_sentado)
def abraca_mesa(t,c,x):
    """Criança: abraça o computador que está na bancada (braços altos, rosto encostado)."""
    P=gp.em_pe(0,c,x); b=gp.onda(t,.9); P.update(gp.chaves(t,[(0,{'me':(-12,-14,14),'md':(12,-14,14),'inc':0}),(.25,{'me':(-15,6,17),'md':(15,6,17),'inc':8,'cur':4},gp.volta)])); P.update(ce=(-1,-.5,0),cd=(1,-.5,0),he='plana',hd='plana',fe=1,fd=1,rol=1.5*b,pea=18,pda=18,q=(0,2.5,0)); return P
_nova('abraca_mesa',1.8,True,abraca_mesa)

# objetos grandes refeitos: trouxa (com a mesma manta das outras cenas) e computador claro -----------------------------------
_nas_duas=go.nas_duas
def nas_duas(T,E,nome,t,P):
    if nome not in('cobertor','computador'): return _nas_duas(T,E,nome,t,P)
    A_,B=np.array(E.br['e'][2]),np.array(E.br['d'][2]); M=(A_+B)/2; m=lambda l,y,f: M+go._ry(np.array([l,y,f],float),E.g)
    if nome=='computador':
        S=RAMPA['pc']; ink=RAMPA['shoe']
        def d(n,uv):
            if n in('frente','tras'):
                T.poli([uv(.06,.22),uv(.30,.22),uv(.30,.78),uv(.06,.78)],'metal',.1); T.risca([uv(.09,.5),uv(.27,.5)],ink[1])
                for u in(.42,.49,.56): T.risca([uv(u,.2),uv(u,.8)],S[1])
                T.poli([uv(.68,.25),uv(.92,.25),uv(.92,.75),uv(.68,.75)],'shoe',.2); T.px([tuple(np.floor(uv(.36,.3)))],C('#5ED07E'))
            if n in('esq','dir'):
                for v in(.35,.5,.65): T.risca([uv(.25,v),uv(.75,v)],S[1],novo=False)
            if n=='cima': go.bola(T,uv(.5,.5),4.2,'metal',.05,2.6,sombra=0)
        return go.bloco(T,E,m(0,5,2),(27,13,21),'pc',det=d)
    c0=np.array(E.tela(m(0,5,1))[0]); lado=abs(E.teta-90)<30; rx,ry=(14.5,10.5) if lado else (16,10.5)
    if P.get('itens')!='sem_fio':
        b=sin(2*pi*t/.83); q=np.array([c0[0]+5*E.esp,c0[1]+8]); s1=q+[1.5*b,12]; s2=q+[3.*sin(2*pi*(t/.83-.12)),25]; T.risca([q,q+[.6*b,6],s1,s2],RAMPA['shoe'][2],1 if T.E<1.3 else 2); T.poli([s2+[-2,-1],s2+[2,-1],s2+[2,4],s2+[-2,4]],'pc',-.1); T.risca([s2+[-1,4],s2+[-1,6.5]],RAMPA['metal'][4]); T.risca([s2+[1.2,4],s2+[1.2,6.5]],RAMPA['metal'][4])
    # quina de caixa por baixo da manta: o volume é o de um computador, não o de uma pessoa
    r=lambda x,y: tuple(c0+[x*rx*E.esp,y*ry]); pts=[r(*p) for p in[(-1,-.35),(-.92,-.82),(-.3,-.98),(.45,-.92),(.98,-.80),(1.04,-.1),(1.,.72),(.5,.95),(-.2,.90),(-.92,.86),(-1.05,.2)]]
    mk,cx=T.poli(pts,'manta',.0,[[r(-.85,-.45),r(-.2,-.55),r(.9,-.5)],[r(-.3,-.5),r(-.45,.2),r(-.35,.85)],[r(.55,-.4),r(.5,.3),r(.62,.8)]],anc=tuple(np.round(c0-[44,60])),sombra=.16)
    yy=np.arange(cx[0].start,cx[0].stop)[:,None]-int(round((c0[1]+34)*T.E)); xx=np.arange(cx[1].start,cx[1].stop)[None]-int(round((c0[0]+46)*T.E)); p=int(round(7*max(T.E,.8))); l=max(1,int(round(2.2*T.E)))
    im=T.img[cx]; f=mk&(((xx%p)<l)|((yy%p)<l)); im[f]*=.72; f=mk&((xx%p==l+1)|(yy%p==l+1)); im[f]=im[f]*.4+C('#EFE3C4')*.6*np.clip(im[f].max(-1,keepdims=True)*1.5+.25,.4,1); g=mk&((xx%(2*p)==0)|(yy%(2*p)==0)); im[g]=im[g]*.35+C('#D8584E')*.65*np.clip(im[g].max(-1,keepdims=True)*1.5+.25,.4,1)
if getattr(go.nas_duas,'__name__','')!='nas_duas' or go.nas_duas.__module__!=__name__: go.nas_duas=nas_duas

# desenhos de detalhe (escala dos closes de mesa) --------------------------------------------------------------------------
@lru_cache(64)
def mao_pinca(E=1.,fecha=1.,pele='fair',manga='black'):
    """Mão de cima, à direita, segurando a pinça. Âncora (0, 0) = ponta da pinça."""
    T=TelaG(E); a=2.4*(1-fecha); S=RAMPA[pele]
    _manga(T,[(78,-34+16),(47,-29)],12.,manga)
    T.poli([(30,-34),(44,-40),(50,-30),(46,-20),(32,-21)],pele,.0,[[(36,-25),(45,-24)]],sombra=.12)                      # costas da mão
    T.tubo([(33,-23),(25,-19),(20,-19.5)],[(0,3.4),(1,3.),(2,2.4)],pele,.10,sombra=.1)                               # dedo de baixo
    for o,c in((a,1),(-a*.6,3)): T.risca([(0+o,0-abs(o)*.2),(9+o*.8,-9),(22+o*.3,-21.5),(33,-31)],RAMPA['metal'][c],2 if E>=1 else 1)
    T.tubo([(35,-33),(26,-29),(20,-22.5)],[(0,3.6),(1,3.1),(2,2.5)],pele,-.10,sombra=.14)                              # indicador
    T.risca([(21,-24.5),(18.8,-21.6)],S[4]); T.risca([(33,-36),(27,-32)],S[1]); return _sai(T)
@lru_cache(64)
def mao_dedos(E=1.,pele='escura',manga='listrado',abre=0.):
    """Mão de criança que vem da direita, em pinça de dedos. Âncora (0, 0) = entre os dedos."""
    T=TelaG(E); S=RAMPA[pele]; _manga(T,[(62,10),(30,3)],11.,manga); T.tubo([(33,3.5),(28,3)],[(0,11.6),(1,11.2)],'mostarda' if manga=='listrado' else manga,.0)
    T.poli([(10,-6),(22,-10),(30,-6),(30,8),(20,11),(11,8)],pele,.02,sombra=.14)
    for y,x in((9,8),(6.2,6)): T.tubo([(20,y),(x+4,y+1)],[(0,3.2),(1,2.7)],pele,.16,sombra=.1)
    T.tubo([(18,5),(9,6.4),(1.5,3.+abre*3)],[(0,3.6),(1,3.2),(2,2.6)],pele,.10,sombra=.12)
    T.tubo([(19,-5),(9,-7.5),(1.5,-3.2-abre*3)],[(0,3.8),(1,3.3),(2,2.6)],pele,-.08,sombra=.14); T.risca([(3,-5.6-abre*3),(.6,-3.6-abre*3)],S[4]); return _sai(T)

# efeitos próprios ----------------------------------------------------------------------------------------------------
def e_tomada(img,t,d,pt,info,quem='mae',vx=2.4,T=.36,fase=0.,frente=.30,tam=1.):
    """O cabo de força pendurado da trouxa, com a tomada quicando no chão: respingo e anel de água a cada batida."""
    a=_ator(info,quem)
    if a is None or not a.get('maos'): return img
    (x1,y1,z),(x2,y2,_)=_tela_mao(info,a,'esq'),_tela_mao(info,a,'dir'); e=info['cam'].f/z; X,Y,_=info['cam'].ve(a['p']); s=1 if vx>=0 else -1
    x0,y0=(x1+x2)/2+s*.04*e,(y1+y2)/2+.02*e; u=((t+fase)/T)%1; k=int((t+fase)/T); h=.30*4*u*(1-u); px=X+s*(frente+.09*sin(2*pi*(u*.5+k*.5)))*e; py=Y+.02*e-h*e
    # batidas: a água fica no lugar em que a tomada tocou, então anda para trás na tela
    for j in range(3):
        tb=(u+j)*T; r=tb/.42
        if t-tb<-fase-T or r>=1: continue
        bx=X+s*frente*e-vx*tb*e; by=Y+.05*e; R=(.05+.30*r)*e; an=np.linspace(0,2*pi,60); an=an[(np.arange(60)//(3 if r<.5 else 5))%3>0] if r>.3 else an; pontos(img,bx+np.cos(an)*R,by+np.sin(an)*R*.30,C('#DCE8E0'),z=z,info=info)
        if r<.62:
            for i in range(9): w=(i-4)/4; q=r/.62; gx=bx+w*.26*e*q; gy=by-(.42-.22*abs(w))*e*(4*q*(1-q))*(.8+.3*((i*7)%3)); pontos(img,gx,gy,C('#F4FAF6') if i%2 else C('#B4C6C2'),tam=2 if q<.55 and e>70 else 1)
    # cabo: curva com barriga, 2 px, contorno claro de um lado para destacar no chão e na calça
    n=26; q=np.linspace(0,1,n); mx=(x0+px)/2+s*(.10+.06*sin(2*pi*u))*e; my=max(y0,py)*.45+min(y0,py)*.55; cx=(1-q)**2*x0+2*q*(1-q)*mx+q*q*px; cy=(1-q)**2*y0+2*q*(1-q)*my+q*q*py
    L=max(2,int(round(.022*e)))
    for i in range(n-1): reta(img,cx[i]+L-1,cy[i],cx[i+1]+L-1,cy[i+1],C('#5E6670'))
    for i in range(n-1): reta(img,cx[i],cy[i],cx[i+1],cy[i+1],C('#111219'),tam=L-1 or 1)
    cola_a(img,tomada(round(e/63*tam*8)/8,int(round((sin(2*pi*u)*24)/12))*12),px,py); return img
def e_farelo(img,t,d,pt,info,n=9,cai=70,cores=('#AB623E','#C98855','#E2B07A'),larg=5,tam=2):
    """Farelos que caem de um ponto."""
    for i in range(n):
        a=t-i*.07
        if a<0: continue
        y=pt[1]+.5*cai*4*a*a; x=pt[0]+(motor.acaso('fx',i)*2-1)*larg*(1+a*2); lim=pt[1]+cai
        if y>lim: y=lim-abs(sin(min(a*9,3.1)))*2*max(0,1-(a-.7)*3); 
        pontos(img,x,min(y,lim),C(cores[i%3]),tam=tam if i%3 else 1)
    return img
def e_vento(img,t,d,pt,info,n=11,dir=1,cor='#F6F0E0',y0=60,y1=250,forca=1.):
    """Rajada: riscos compridos que ondulam, e folhinhas."""
    H,W=img.shape[:2]
    for i in range(n):
        u=(t*(1.5+.8*motor.acaso('a',i))*forca+motor.acaso('b',i))%1; y=y0+motor.acaso('c',i)*(y1-y0); L=26+34*motor.acaso('d',i); x=(-L+(W+2*L)*u); q=np.arange(int(L)); xx=x+q if dir>0 else W-x-q; pontos(img,xx,y+3*np.sin((x+q)*.09+i),C(cor))
    return img
def e_pinca(img,t,d,pt,info,fecha=1.,leva=None,E=1.6,treme=0.):
    """Mão com a pinça; `em` = ponta. leva = 'bolacha' ou 'dino' pendurado nela."""
    x,y=pt[0],pt[1]+(1 if treme and int(t*12)%2 else 0)
    if leva=='dino': cola_a(img,dino(E*.9),x-2*E,y+26*E)
    if leva=='bolacha': cola_a(img,bolacha(E*.9),x-5*E,y+14*E)
    return cola_a(img,mao_pinca(E,round(fecha*2)/2),x,y)
def e_sol(img,t,d,pt,info,forca=.16,x0=150,larg=(26,14,34),cor='#FFE6A8',inc=.62):
    """Raios de sol inclinados, chapados, entrando pelo alto à esquerda ou direita."""
    H,W=img.shape[:2]; yy,xx=np.mgrid[0:H,0:W]; q=xx+yy*inc; a=x0
    for i,l in enumerate(larg): m=(q>a)&(q<a+l); img[m]=img[m]+(C(cor)-img[m])*forca*(1 if i!=1 else .6); a+=l+22
    return img
def e_dino(img,t,d,pt,info,E=1.6):
    """O dinossauro de pé num ponto do mundo, com sombra no metal."""
    H,W=img.shape[:2]; yy,xx=np.mgrid[0:H,0:W]; s=((xx-pt[0]+3*E)/(14*E))**2+((yy-pt[1]+1)/(3.2*E))**2<1; img[s]*=.62; return cola_a(img,dino(E),pt[0],pt[1])
efeitos.EFEITOS.update(dino=e_dino,tomada=e_tomada,guarda_chuva=e_guarda_chuva,farelo=e_farelo,vento=e_vento,pinca=e_pinca,plim=e_plim,sol=e_sol)
