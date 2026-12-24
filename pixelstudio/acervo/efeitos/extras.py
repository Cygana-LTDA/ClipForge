"""Efeitos e molduras a mais, usados pelo nome depois de importar: from acervo.efeitos import extras; Efeito('contra', quem='x').
Luz no personagem: luz_em (um lado claro), contra (contorno de luz). Lanterna: ofusca, facho. Ambiente: sombra_de_cima, claraboia, poeira_luz, sol,
raio_ceu (pisca o céu das janelas). Tempo e coisas que passam: vidro_molhado, guarda_chuva, vento, bolha. Pequenos: farelo, plim, onda_ap (anel de sinal).
Molduras de Plano(moldura=...): faixa (só os olhos aparecem) e faixa_fecha."""
import numpy as np, efeitos, formato
from math import sin,cos,pi
from efeitos import EFEITOS,XX,YY,C,W,H,cola,pontos,reta
from motor import acaso,acaso_v
from acervo.efeitos.clima import _na_mesma_densidade,_solto
from gente_tela import RAMPA
FICHAS=[
 {'id': 'luz_em', 'resumo': 'luz de um lado: divide o personagem em claro e escuro', 'canal': 'livre', 'exemplo': {'kw': {'quem': 'florista', 'borda': '#F8CF72'}}},
 {'id': 'contra', 'resumo': 'contraluz: a silhueta riscada de luz', 'canal': 'livre', 'exemplo': {'kw': {'quem': 'florista'}}},
 {'id': 'ofusca', 'resumo': 'lanterna apontada para a câmera', 'canal': 'livre', 'exemplo': {'kw': {'quem': 'florista'}}},
 {'id': 'facho', 'resumo': 'facho de lanterna que sai da mão', 'canal': 'livre', 'exemplo': {'kw': {'quem': 'florista'}}},
 {'id': 'raio_ceu', 'nome': 'raio no céu', 'resumo': 'relâmpago no céu das janelas', 'canal': 'livre', 'exemplo': {'sem_imagem': True}},
 {'id': 'vidro_molhado', 'resumo': 'gotas no vidro na frente da câmera', 'canal': 'livre'},
 {'id': 'sombra_de_cima', 'resumo': 'a cena some no escuro em volta de um ponto', 'canal': 'livre'},
 {'id': 'claraboia', 'resumo': 'facho de sol que desce do teto, com poeira', 'canal': 'livre', 'exemplo': {'kw': {'c': [0.3, 3.4], 'teto': 3.2, 'meia': [0.7, 0.5]}}},
 {'id': 'poeira_luz', 'resumo': 'poeira que flutua num volume da sala', 'canal': 'livre', 'exemplo': {'kw': {'z': [2, 4.5], 'x': [-1.4, 1.4], 'n': 70}}},
 {'id': 'bolha', 'resumo': 'bola de plástico-bolha que rola pelo chão', 'canal': 'livre', 'exemplo': {'kw': {'x': [1, -1], 'z': [4, 4]}}},
 {'id': 'onda_ap', 'resumo': 'anel de sinal que se abre no ar', 'canal': 'livre', 'exemplo': {'kw': {'p': [0, 2.0, 3.4], 'raio': 1.5}}},
 {'id': 'guarda_chuva', 'resumo': 'guarda-chuva aberto na mão de quem passa', 'canal': 'livre', 'exemplo': {'kw': {'quem': 'florista'}}},
 {'id': 'farelo', 'resumo': 'farelos que caem de um ponto', 'canal': 'livre'},
 {'id': 'vento', 'resumo': 'rajada de vento em riscos', 'canal': 'livre'},
 {'id': 'plim', 'resumo': 'brilho curto, de coisa que caiu no lugar', 'canal': 'livre'},
 {'id': 'sol', 'resumo': 'raios de sol inclinados na tela', 'canal': 'livre'},
 {'id': 'moldura_faixa', 'resumo': 'só a faixa dos olhos aparece', 'canal': 'livre', 'codigo': 'faixa'},
 {'id': 'moldura_faixa_fecha', 'resumo': 'as faixas se fecham até sobrar os olhos', 'canal': 'livre', 'codigo': 'faixa_fecha'},
]
EXEMPLOS={'raio_ceu': {'kw': {'v': 1.0}, 'lugar': 'terraco'}}
def _mascara_de(quem,info):
    """Pixels visíveis de um ator ou close, já com o que está na frente descontado."""
    m=np.zeros((H,W),bool)
    for a in info['atores']:
        if a['nome']!=quem: continue
        if a.get('close'): x0,y0,q=a['tela']; z=None
        else: X,Y,z=info['cam'].ve(a['p']); z+=a.get('dz',0.); q=a['m']; x0,y0=int(round(X-a['ancora'][0])),int(round(Y-a['ancora'][1]))
        h,w=q.shape; a0,b0,c0,d0=max(y0,0),min(y0+h,H),max(x0,0),min(x0+w,W)
        if a0<b0 and c0<d0: m[a0:b0,c0:d0]=q[a0-y0:b0-y0,c0-x0:d0-x0]
        if z is not None: m&=np.abs(info['prof']-z)<1e-3
    return m
def mao_de(quem,info,lado='dir'):
    for a in info['atores']:
        if a['nome']==quem and a.get('maos') and a['maos'].get(lado): X,Y,z=info['cam'].ve(a['p']); c,l=a['maos'][lado]; return X-a['ancora'][0]+c,Y-a['ancora'][1]+l
def luz_em(img,t,d,pt,info,quem=None,de=(1.,0.),claro=(1.,1.,1.),escuro=(.50,.43,.64),corte=.1,borda=None,larg=2,forca=.7,alcance=None,**_):
    """Luz de um lado: divide o personagem em claro, meio e escuro e risca a borda virada para a luz. `de` aponta PARA a luz, em pixels de tela."""
    m=_mascara_de(quem,info)
    if not m.any(): return img
    l,c=np.where(m); cx,cy=(c.min()+c.max())/2,l.min()+min(l.max()-l.min(),110)*.42; R=max(12.,(c.max()-c.min())/2); n=np.hypot(*de); dx,dy=de[0]/n,de[1]/n
    u=((XX-cx)*dx+(YY-cy)*dy)/R+.10*np.sin(YY*.21)+.05*np.sin(YY*.53+1); E,K=np.array(escuro),np.array(claro); mul=np.where((u>corte+.38)[...,None],K,np.where((u>corte-.22)[...,None],E+(K-E)*.5,E)); img[m]=np.clip(img[m]*mul[m],0,1)
    if borda is not None:
        b=np.zeros_like(m)
        for k in range(1,larg+1): b|=m&~np.roll(m,(int(round(-dy*k)),int(round(-dx*k))),(0,1))
        img[b]=img[b]+(C(borda)-img[b])*forca
    return img
def contra(img,t,d,pt,info,quem=None,cor='#F8CF72',larg=1,forca=.8,**_):
    """Contraluz: a silhueta toda riscada de luz (menos a base)."""
    m=_mascara_de(quem,info); e=m&~(np.roll(m,larg,1)&np.roll(m,-larg,1)&np.roll(m,larg,0)); img[e]=img[e]+(C(cor)-img[e])*forca; return img
def ofusca(img,t,d,pt,info,quem=None,v=1.,r=26,cor='#FFF3CF',mao='dir',dx=0,dy=0,**_):
    """A lanterna aponta para a câmera: miolo branco, dois halos em degrau e uma cruz de brilho."""
    p=mao_de(quem,info,mao)
    if p is None or v<=.02: return img
    x,y=p[0]+dx,p[1]+dy; q=np.hypot(XX-x,YY-y); co=C(cor)
    for a,f in((r*2.6*v,.14),(r*1.55*v,.24),(r*.85*v,.45)): m=q<a; img[m]=img[m]+(co-img[m])*f
    for L,g in((r*2.9*v,.6),(r*1.6*v,1.6)): m=((np.abs(YY-y)<g)&(np.abs(XX-x)<L))|((np.abs(XX-x)<g)&(np.abs(YY-y)<L*.7)); img[m]=img[m]+(co-img[m])*.7
    img[q<r*.34*v+1]=C('#FFFBEA'); return img
def facho(img,t,d,pt,info,quem=None,para=None,abre=17,forca=.26,mao='dir',cor='#FDEFC6',v=1.,**_):
    """para=(col, lin) da tela é onde o facho acaba. Sem dizer: embaixo à esquerda na vertical; na horizontal, para baixo e para o lado da tela que tem mais sala."""
    p=mao_de(quem,info,mao)
    if p is None or v<.05: return img
    if para is None: para=formato.escolhe((60,250),(p[0]+(90 if p[0]<W/2 else -90),min(H-12,p[1]+70)))
    a=np.arctan2(para[1]-p[1],para[0]-p[0]); an=np.degrees(np.abs(np.angle(np.exp(1j*(np.arctan2(YY-p[1],XX-p[0])-a))))); r=np.hypot(XX-p[0],YY-p[1]); L=np.hypot(para[0]-p[0],para[1]-p[1])
    for g in(abre,abre*.55): m=(an<g)&(r<L)&(r>4); img[m]=img[m]+(C(cor)-img[m])*forca*.5*v*np.where(r[m]<L*.6,1.,.6)[:,None]
    return img
def raio_ceu(img,t,d,pt,info,v=0.,cor='#C9BBD6',**_):
    """O relâmpago no céu das janelas."""
    if v>.05 and info.get('fora') is not None: m=info['fora']; img[m]=img[m]+(C(cor)-img[m])*np.round(min(v,1)*4)/4*.75
    return img
def vidro_molhado(img,t,d,pt,info,v=1.,n=None,corre=None,**_):
    """Gotas no vidro da frente: paradas (entortam o que está atrás) e escorrendo. v de 1 a 0 faz sumir quando a câmera atravessa."""
    n=_na_mesma_densidade(70,(W+20)*(H+20),200*340) if n is None else n; corre=_na_mesma_densidade(9,(W+20)*(H+20),200*340) if corre is None else corre
    o=img.copy(); esp=1+(1-v)*1.6
    for i in range(int(n)):
        x=W//2+(_solto('gx',i)*(W+20)-(W//2+10))*esp; y=H//2+(_solto('gy',i)*(H+20)-(H//2+10))*esp; r=(1.2+2.6*_solto('gr',i)**2)*esp
        if i<corre: y=(_solto('gy',i)*H+t*(50+70*_solto('gv',i)))%(H+20)-10; r=2.6*esp
        if _solto('gs',i)>v+.15: continue
        a,b,c,e=max(0,int(y-r-1)),min(H,int(y+r+2)),max(0,int(x-r-1)),min(W,int(x+r+2))
        if i<corre and v>.4: k=int(16*esp); ya=np.arange(max(0,int(y)-k),max(0,min(H,int(y)))); xa=int(x)+((ya//7)%2); q=(xa>=0)&(xa<W); o[ya[q],xa[q]]=o[ya[q],xa[q]]*.72+C('#D3DAD8')*.28
        if a>=b or c>=e: continue
        yy,xx=YY[a:b,c:e],XX[a:b,c:e]; m=((xx+.5-x)/r)**2+((yy+.5-y)/(r*1.15))**2<1; src=img[np.clip((2*y-yy).astype(int)+int(5*esp),0,H-1),np.clip((2*x-xx).astype(int),0,W-1)]; s=o[a:b,c:e]; s[m]=(src*.82+C('#D3DAD8')*.12)[m]
        lu=m&((xx+.5-x)+(yy+.5-y)<-r*.7); s[lu]=C('#F3ECD6'); so=m&((xx+.5-x)+(yy+.5-y)>r*.95); s[so]=s[so]*.7
    return o
def sombra_de_cima(img,t,d,pt,info,v=.5,r=120,em=None,cor='#0F0B16',**_):
    """Vinheta em degraus: o chão some no escuro em volta da lanterna."""
    # o em= de Efeito chega como pt; a vertical nunca o usou e continua assim, para nenhum vídeo dela mudar
    if em is None: em=(pt[0],pt[1]) if formato.HORIZONTAL and pt else formato.escolhe((90,150),(240,126))
    q=np.hypot((XX-em[0]),(YY-em[1])*.72); c=C(cor)
    for a,f in((1.,.30),(1.22,.35),(1.5,.4)): m=q>r*a; img[m]=img[m]+(c-img[m])*f*v*2
    return img

# ar, poeira e coisas que passam -----------------------------------------------------------------------------------------
LONA=[C(h) for h in ('#2C3140','#4B5364','#707A88','#98A2A8','#C0C6C2','#ECE8D8')]
def casco(P):
    P=sorted(map(tuple,P)); cr=lambda o,a,b:(a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    def meio(Q):
        r=[]
        for p in Q:
            while len(r)>1 and cr(r[-2],r[-1],p)<=0: r.pop()
            r.append(p)
        return r[:-1]
    return meio(P)+meio(P[::-1])
def dentro(pts):
    m=np.zeros((H,W),bool); x,y=XX+.5,YY+.5
    for (x1,y1),(x2,y2) in zip(pts,pts[1:]+pts[:1]):
        if y1!=y2: m^=((y1>y)!=(y2>y))&(x<(x2-x1)*(y-y1)/(y2-y1)+x1)
    return m
def claraboia(img,t,d,pt,info,teto=6.6,c=(0.,5.),meia=(1.55,1.25),forca=.13,n=46):
    """O facho de sol que desce da claraboia, com a poeira dentro. c = (x, z) onde ele toca o chão. A direção é a do sol do lugar galpao."""
    cam=info['cam']; pr=info['prof']; dx,dz=-.36*teto,.30*teto; cor=C('#FFE3A6'); zs=[]
    for a,b in ((-1,-.36),(-.30,.30),(.36,1)):
        P=[cam.ve((c[0]+meia[0]*s+(dx if y else 0),y,c[1]+meia[1]*k+(dz if y else 0))) for s in (a,b) for k in (-1,1) for y in (0,teto)]
        if min(p[2] for p in P)<.35: continue
        zs.append(min(p[2] for p in P)); m=dentro(casco([p[:2] for p in P])); m&=pr>np.mean([p[2] for p in P])+.45; img[m]=img[m]+(cor-img[m])*forca
    i=np.arange(n); u=(acaso_v(i,1)*2-1)*meia[0]; v=(acaso_v(i,2)*2-1)*meia[1]; y=(acaso_v(i,3)*4.2-t*(.05+.10*acaso_v(i,4)))%4.2; u=u+.10*np.sin(t*.9+i); f=y/teto
    for k in range(n):
        X,Y,z=cam.ve((c[0]+u[k]+dx*f[k],y[k],c[1]+v[k]+dz*f[k]))
        if z>.4 and 0<=X<W and 0<=Y<H and pr[int(Y),int(X)]>z and np.sin(t*2.2+k*1.9)>-.5: img[int(Y),int(X)]=C('#FFF1C4') if k%3 else C('#E2C08A')
    return img
def poeira_luz(img,t,d,pt,info,n=40,x=(-1.8,1.8),y=(.1,3.),z=(6.,17.),cor='#FFE3A6'):
    """Poeira do mundo na luz do portão."""
    cam=info['cam']; pr=info['prof']
    for k in range(n):
        q=(x[0]+(x[1]-x[0])*acaso('a',k)+.15*np.sin(t+k),y[0]+((y[1]-y[0])*acaso('b',k)+t*(.05+.1*acaso('d',k)))%(y[1]-y[0]),z[0]+(z[1]-z[0])*acaso('c',k)); X,Y,zz=cam.ve(q)
        if zz>.4 and 0<=X<W and 0<=Y<H and pr[int(Y),int(X)]>zz and np.sin(t*2.+k*1.7)>-.4: img[int(Y),int(X)]=C(cor)
    return img
def bolha(img,t,d,pt,info,x=(1.4,-1.6),z=(5.7,5.7),r=.17,pula=.10,ini=0.,fim=None):
    """Bola de plástico-bolha rolando como arbusto de faroeste: gira, dá pulinhos e faz sombra."""
    fim=d if fim is None else fim; u=(t-ini)/max(fim-ini,.01)
    if not -.02<=u<=1.02: return img
    X=x[0]+(x[1]-x[0])*u; Z=z[0]+(z[1]-z[0])*u; L=np.hypot(x[1]-x[0],z[1]-z[0]); an=-np.sign(x[1]-x[0])*L*u/r; y=pula*abs(np.sin(u*L*2.2)); cam=info['cam']; cx,cy,zz=cam.ve((X,y+r,Z)); R=r*cam.f/zz; pr=info['prof']
    if zz<.4: return img
    _,fy,_=cam.ve((X,0,Z)); k=(((XX-cx-2)/(R*1.15))**2+((YY-fy)/(max(1.5,R*.28)))**2<1)&(pr>zz-.15); img[k]=img[k]*np.array([.62,.60,.70])
    dx,dy=(XX+.5-cx)/R,(YY+.5-cy)/R; a=np.arctan2(dy,dx); q=np.hypot(dx,dy); borda=1+.07*np.sin(a*5+an*5)+.05*np.sin(a*3-1+an*3); m=(q<borda)&(pr>zz-.2)
    c,s=np.cos(an),np.sin(an); p1,p2=dx*c-dy*s,dx*s+dy*c; luz=-dx*.55-dy*.75; n=np.clip(np.floor(3.1+luz*1.7),1,5).astype(int); tab=np.array(LONA); cor=tab[n]
    g=.30; i,j=np.floor(p1/g+.5*np.mod(np.floor(p2/g),2)),np.floor(p2/g); fu,fv=np.mod(p1/g+.5*np.mod(j,2),1)-.5,np.mod(p2/g,1)-.5; bo=np.hypot(fu,fv); cor=np.where((bo<.36)[...,None],tab[np.minimum(n+1,5)],cor); cor=np.where(((bo<.18)&(acaso_v(i,j,3)>.35))[...,None],LONA[5],cor)
    dob=np.abs(np.sin(p1*3.1+p2*1.7+.6*np.sin(p2*4)))<.13; cor=np.where((dob&(q<.92))[...,None],tab[np.maximum(n-1,1)],cor); cor=np.where((q>borda-1.3/R)[...,None],LONA[1],cor); img[m]=cor[m]; return img
def onda_ap(img,t,d,pt,info,p=(0,4.6,5.),raio=5.,dur=.75,cor='#A6F0A8'):
    """Anel de sinal que se abre no ar, no plano do ponto de Wi-Fi."""
    cam=info['cam']
    for at,co in ((0.,cor),(.16,'#5ED07E')):
        u=(t-at)/dur
        if not 0<=u<1: continue
        r=raio*(1-(1-u)**2); Q=[cam.ve((p[0]+r*np.cos(a),p[1],p[2]+r*np.sin(a))) for a in np.linspace(0,2*np.pi,49)]
        for i,(A,B) in enumerate(zip(Q,Q[1:])):
            if A[2]>.4 and B[2]>.4 and (u<.6 or i%2==0) and max(abs(A[0]),abs(B[0]),abs(A[1]),abs(B[1]))<900: reta(img,A[0],A[1],B[0],B[1],C(co))
    return img
def _ator(info,nome): return next((a for a in info['atores'] if a['nome']==nome),None)
def guarda_chuva(img,t,d,pt,info,quem=None,cor='vinho',r=.62):
    """Guarda-chuva aberto na mão de quem passa ao fundo."""
    a=_ator(info,quem)
    if a is None: return img
    X,Y,z=info['cam'].ve(a['p']); e=info['cam'].f/z; ty=Y-a['ancora'][1]; b=round(.8*sin(t*7)); x=X+.02*e; y=ty-.20*e+b; R=r*e; S=RAMPA[cor]; H,W=img.shape[:2]; yy,xx=np.mgrid[0:H,0:W]; ok=info['prof']>z-.05
    p=(np.abs(xx-x)<.6)&(yy>y)&(yy<ty+.62*e)&ok; img[p&(yy<ty)]=RAMPA['metal'][2]
    w=(xx-x)/R; f=((w*w+((yy-y)/(R*.62))**2)<1)&(yy<y+np.abs(np.cos(w*2.5*pi))*.05*e)&ok; g=np.clip(((w+1)/2*4.4).astype(int),0,4); img[f]=S[np.clip(4-g,1,4)][f]
    for k in(-.5,0,.5): c=f&(np.abs(w-k*(1-((y-yy)/(R*.62))**2*.55))<.5/R*1.2); img[c]=S[0]
    top=(np.abs(xx-x)<.6)&(yy<y-R*.60)&(yy>y-R*.60-.09*e)&ok; img[top]=RAMPA['shoe'][2]; return img
def farelo(img,t,d,pt,info,n=9,cai=70,cores=('#AB623E','#C98855','#E2B07A'),larg=5,tam=2):
    """Farelos que caem de um ponto."""
    for i in range(n):
        a=t-i*.07
        if a<0: continue
        y=pt[1]+.5*cai*4*a*a; x=pt[0]+(acaso('fx',i)*2-1)*larg*(1+a*2); lim=pt[1]+cai
        if y>lim: y=lim-abs(sin(min(a*9,3.1)))*2*max(0,1-(a-.7)*3); 
        pontos(img,x,min(y,lim),C(cores[i%3]),tam=tam if i%3 else 1)
    return img
def vento(img,t,d,pt,info,n=None,dir=1,cor='#F6F0E0',y0=None,y1=None,forca=1.):
    """Rajada: riscos compridos que ondulam, e folhinhas, entre as linhas y0 e y1: sem dizer, 60 a 250 na vertical e 51 a 211 na horizontal."""
    H,W=img.shape[:2]; y0=formato.escolhe(60,51) if y0 is None else y0; y1=formato.escolhe(250,211) if y1 is None else y1; n=_na_mesma_densidade(11,(W+86)*(y1-y0),266*190) if n is None else n      # 86 = o que o risco anda fora da tela
    for i in range(n):
        L=26+34*_solto('d',i); passo=formato.escolhe(1.,(180+2*L)/(W+2*L))      # o risco anda os mesmos pixels por segundo nas duas telas
        u=(t*(1.5+.8*_solto('a',i))*forca*passo+_solto('b',i))%1; y=y0+_solto('c',i)*(y1-y0); x=(-L+(W+2*L)*u); q=np.arange(int(L)); xx=x+q if dir>0 else W-x-q; pontos(img,xx,y+3*np.sin((x+q)*.09+i),C(cor))
    return img
def plim(img,t,d,pt,info,cor='#FFF8E2',r=9):
    """O brilho curto do «plim» na bandeja: anel e quatro raios."""
    if t>.34: return img
    k=t/.34; c=C(cor)
    for a in(0,45,90,135,180,225,270,315):
        q=np.radians(a); r0=r*(.5+1.1*k); r1=r*(.9+1.6*k)*(1. if a%90==0 else .75); reta(img,pt[0]+cos(q)*r0,pt[1]+sin(q)*r0*.7,pt[0]+cos(q)*r1,pt[1]+sin(q)*r1*.7,c)
    return img
def sol(img,t,d,pt,info,forca=.16,x0=None,larg=None,cor='#FFE6A8',inc=.62):
    """Raios de sol inclinados, chapados, entrando pelo alto à esquerda ou direita. x0 = coluna do primeiro raio na linha de cima; larg = a largura de cada um."""
    H,W=img.shape[:2]; yy,xx=np.mgrid[0:H,0:W]; q=xx+yy*inc; a=formato.escolhe(150,270) if x0 is None else x0; vao=formato.escolhe(22,33)      # na tela deitada os raios e os vãos são uma vez e meia mais largos
    for i,l in enumerate(formato.escolhe((26,14,34),(39,21,51)) if larg is None else larg): m=(q>a)&(q<a+l); img[m]=img[m]+(C(cor)-img[m])*forca*(1 if i!=1 else .6); a+=l+vao
    return img

# molduras: faixa de cinema para os olhos -----------------------------------------------------------------------------------
TINTA=C('#111219')
Y0,Y1=formato.escolhe((92,190),(52,199))      # a cabeça de um close, do alto do cabelo ao pescoço: na deitada, o rosto é uma vez e meia maior e o pescoço fica na linha 184 (estudio._onde_close)
def _faixa(img,a,b): img=img.copy(); img[:a]=TINTA; img[b:]=TINTA; img[a-1:a]=C('#3A3E49'); img[b:b+1]=C('#3A3E49'); return img
def faixa_fecha(img,t): u=min(1,t/.30); u=1-(1-u)**3; return _faixa(img,int(round(Y0*u)),int(round(H-(H-Y1)*u)))
def faixa(img,t): return _faixa(img,Y0,Y1)

EXTRAS=(luz_em,contra,ofusca,facho,raio_ceu,vidro_molhado,sombra_de_cima,claraboia,poeira_luz,bolha,onda_ap,guarda_chuva,farelo,vento,plim,sol)
for _f in EXTRAS: EFEITOS[_f.__name__]=_f
efeitos.MOLDURAS.update(faixa=faixa,faixa_fecha=faixa_fecha)
