"""A Cygana: o olho feito só da linha do símbolo oficial, com mãos e pés soltos. Não usa o esqueleto das pessoas: registra o próprio desenho (GENTE.md, «Personagem sem esqueleto de gente»).

    from acervo.personagens import cygana
    Ator('cygana',pos=(0,3.6),acao='avisar',expressao='desconfiado')      Close('cygana',reflexo='botao',mao='aviso')

O corpo é a linha central do símbolo mais a meia espessura dela. Em repouso as contas devolvem o contorno oficial; para atuar, só a linha central se mexe e a espessura fica igual.
O símbolo nunca é espelhado: `espelho` troca o lado das mãos, dos pés, do olhar e do pendor. Só visto de costas ele aparece ao contrário, porque é uma linha vazada."""
import re
import numpy as np
from gente_elenco import registra_proprio
from gente_volume import F,NOME,Tela,Junta,material,hexs,rx,ry,rz,cone,caixa,elipse,une
FICHAS=[
 {'id': 'cygana', 'nome': 'Cygana', 'resumo': 'personagem principal do canal: o olho do símbolo, com mãos e pés soltos', 'canal': 'cygana', 'vistas': ['frente', 'lado', '3q_costas', 'costas'], 'acoes': ['parado', 'em_pe', 'falar', 'andar', 'correr', 'frear', 'susto', 'panico', 'desconfiar', 'cansado', 'satisfeito', 'apontar', 'avisar', 'nao', 'digitar', 'digitar_dormindo', 'piscar', 'empurrar_arco', 'boiar']},
]
ACABAMENTO='luz'      # 'linha' (uma cor chapada) ou 'luz' (um degrau de luz em cima e um de sombra embaixo). O padrão é a escolha do usuário («com luz», 24/12/2026); 'linha' continua como opção.

# a forma: o contorno de animation/src/brand/logos.data.ts, guardado aqui para o estúdio não depender do motor. tests/test_cygana.py falha se um dos dois mudar sozinho.
QUADRO='88.805 194.974 257.455 161.509'
CONTORNO=('M317.197 286.629C270.693 234.11 169.183 219.972 104.92 292.798C100.22 288.845 95.506 284.873 90.805 280.921C147.044 207.32 275.374 196.974 344.259 286.938C341.01 290.727 '
 '337.839 294.83 334.26 298.533C306.62 327.145 273.431 345.013 233.775 350.176C200.672 354.483 173.386 333.729 172.532 303.069C171.961 282.525 181.002 266.709 199.194 257.1'
 '01C217.152 247.625 235.102 249.105 251.371 261.133C268.487 273.786 274.055 291.45 270.647 312.185C270.292 314.328 269.675 316.426 269.124 318.768C282.412 315.473 306.567 '
 '299.223 317.197 286.635L317.197 286.629ZM251.528 301.235C251.476 284.808 238.371 271.511 222.181 271.464C205.924 271.418 192.538 284.761 192.563 300.972C192.583 317.13 20'
 '6.207 330.729 222.194 330.545C239.474 330.348 251.581 318.248 251.528 301.229L251.528 301.235Z')
def oficial(quadro=QUADRO,contorno=CONTORNO):
    """(viewBox, [contornos]) do símbolo: o de fora e o furo."""
    C=[]; segs=[]; p=None
    for c,a in re.findall(r'([MLCZ])([^MLCZ]*)',contorno):
        v=np.array([float(x) for x in re.findall(r'-?[\d.]+',a)]).reshape(-1,2)
        if c=='M': p=v[0]; segs=[]; C.append(segs)
        elif c=='L':
            for q in v: segs.append(np.array([p,q])); p=q
        elif c=='C':
            for i in range(0,len(v),3): segs.append(np.vstack([p,v[i:i+3]])); p=v[i+2]
    return [float(v) for v in quadro.split()],C
def curva(g,n=60):
    t=np.linspace(0,1,n)[:,None]
    if len(g)==2: return g[0]+(g[1]-g[0])*t
    a,b,c,d=g; return a*(1-t)**3+3*b*t*(1-t)**2+3*c*t*t*(1-t)+d*t**3
def junta(*g): p=np.vstack(g); k=np.r_[True,np.linalg.norm(np.diff(p,axis=0),axis=1)>1e-6]; return p[k]
def passo(p,n):
    """n pontos igualmente espaçados na linha p."""
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; u=np.linspace(0,s[-1],n); return np.stack([np.interp(u,s,p[:,k]) for k in (0,1)],1)
VB,_C=oficial(); _f,_h=_C
FORA=junta(*[curva(g) for g in _f]); FURO=junta(*[curva(g) for g in _h])
def _tang(c): t=np.gradient(c,axis=0); return t/np.maximum(np.linalg.norm(t,axis=1),1e-9)[:,None]
def _local(c,h): t=_tang(c); n=np.stack([-t[:,1],t[:,0]],1); return np.stack([(h*t).sum(1),(h*n).sum(1)],1)
def _mundo(c,l): t=_tang(c); n=np.stack([-t[:,1],t[:,0]],1); return l[:,:1]*t+l[:,1:]*n
# arco: a curva de dentro (1º trecho, da direita para a esquerda) e a de fora (3º), da ponta esquerda para a direita
NA=61; _de=passo(curva(_f[0])[::-1],NA); _fo=passo(curva(_f[2]),NA); AC=(_de+_fo)/2; AL=_local(AC,(_fo-_de)/2)
# volta: da ponta direita até encostar no anel. Por fora vai até o pé do anel; por dentro segue escondida dentro do próprio anel.
_ini=_f[0][0]; _vf=junta(*[curva(g) for g in _f[3:5]]); _fim=_vf[-1]; _dd=junta(curva(_f[-2])[::-1]) if len(_f[-2])==4 else None
CENTRO=np.array([(FURO[:,0].min()+FURO[:,0].max())/2,(FURO[:,1].min()+FURO[:,1].max())/2]); RF=(np.ptp(FURO[:,0])+np.ptp(FURO[:,1]))/4
_enc=_dd[-1]; _a0,_a1=[np.arctan2(*(q-CENTRO)[::-1]) for q in (_enc,_fim)]; _r0=np.linalg.norm(_enc-CENTRO); _k=np.linspace(0,1,40)[1:]
_esc=np.stack([CENTRO[0]+(_r0+(RF+3-_r0)*_k)*np.cos(_a0+(_a1-_a0)*_k),CENTRO[1]+(_r0+(RF+3-_r0)*_k)*np.sin(_a0+(_a1-_a0)*_k)],1)
NV=61; _vd=passo(junta(_dd,_esc),NV); _vf=passo(_vf,NV); VC=(_vd+_vf)/2; VL=_local(VC,(_vf-_vd)/2)
# anel: raio de fora por ângulo, o do desenho oficial no trecho que é só dele, fechado com um círculo no resto
_so=junta(*[curva(g) for g in _f[5:-2]]); _q=_so-CENTRO; _an=np.arctan2(_q[:,1],_q[:,0]); TH=np.linspace(-np.pi,np.pi,181); _o=np.argsort(_an); RFORA=np.interp(TH,_an[_o],np.linalg.norm(_q,axis=1)[_o],period=2*np.pi)
_q=FURO-CENTRO; _an=np.arctan2(_q[:,1],_q[:,0]); _o=np.argsort(_an); RDENTRO=np.interp(TH,_an[_o],np.linalg.norm(_q,axis=1)[_o],period=2*np.pi)
MEIO=np.array([VB[0]+VB[2]/2,VB[1]+VB[3]/2]); X0,X1=AC[0,0],AC[-1,0]
S=lambda u:np.clip(u,0,1)**2*(3-2*np.clip(u,0,1))
def _fechada(x,fundo=27.): s=np.clip((x-X0)/(X1-X0),0,1); return AC[0,1]+(AC[-1,1]-AC[0,1])*s+fundo*np.sin(np.pi*s)**.85
def pecas(fecha=0.,arco=1.,tilt=0.,olhar=(0.,0.),furo=1.,grosso=1.,ponta=0.,mapa=None):
    """[(contorno)...] do arco, da volta, do anel e do furo, e a linha central do arco. mapa = giro, esticão e perspectiva, aplicado só às linhas centrais (a espessura não muda)."""
    M=mapa or (lambda p:p); f=float(np.clip(fecha,0,1)); gx,gy=olhar
    s=(AC[:,0]-X0)/(X1-X0); a=AC.copy(); base=AC[0,1]+(AC[-1,1]-AC[0,1])*s; a[:,1]=base+(a[:,1]-base)*arco-tilt*26*(s-.45)*np.sin(np.pi*np.clip(s,0,1))
    a[:,1]+= (_fechada(a[:,0])-a[:,1])*f; a[:,1]-=ponta*np.clip(1-s/.62,0,1)**2      # ponta: a da esquerda é solta, sobe (+) e cai (-)
    d=np.array([gx*(30. if gx>0 else 46.),-gy*20.+(4 if gx>0 else 12)*gx*gx]); d[1]-=26*f**2.2*(1 if f>.5 else f/.5); c=CENTRO+d
    v=VC.copy(); w=S(np.linspace(0,1,NV)*1.15)[:,None]; v=v+d*w; v[:,1]+=(_fechada(v[:,0])-v[:,1])*(f**4)
    al=AL.copy(); vl=VL.copy(); h=np.abs(AL[NA//2,1])
    if f>0: al[-12:]+=(np.array([0,np.sign(AL[NA//2,1])*h])-al[-12:])*min(f*1.4,1)*np.linspace(.4,1,12)[:,None]
    ma,mv=M(a),M(v); ha,hv=_mundo(ma,al),_mundo(mv,vl)
    k=S(1-np.arange(NV)/20.)[:,None]; muda=np.linalg.norm(ma[-1]-AC[-1])+f+abs(arco-1)+abs(tilt)+abs(ponta)>1e-6
    if muda: hv=hv*(1-k)+ha[-1]*k      # a ponta é uma só: a volta sai com o mesmo corte do arco
    P=[np.vstack([ma+ha,(ma-ha)[::-1]]),np.vstack([mv+hv,(mv-hv)[::-1]])]
    u=np.stack([np.cos(TH),np.sin(TH)],1); meio=(RFORA+RDENTRO)/2; esp=(RFORA-RDENTRO)/2; rd=RDENTRO*furo; rf=RFORA*grosso; mm=((rd+rf)/2)[:,None]; ee=((rf-rd)/2)[:,None]
    an=M(c+u*mm); t=_tang(np.vstack([an[-2],an,an[1]]))[1:-1]; n=np.stack([t[:,1],-t[:,0]],1); return P+[an+n*ee,an-n*ee],ma,M(c[None])[0]

# da forma para o pixel -----------------------------------------------------------------------------------------------
def enche(p,w,h,ss=5):
    """Quanto de cada pixel o contorno p (em pixels) cobre."""
    W,H=w*ss,h*ss; q=p*ss; a,b=q,np.roll(q,-1,0); D=np.zeros((H,W+1),np.int32)
    for (x0,y0),(x1,y1) in zip(a,b):
        if y0==y1: continue
        s=1 if y1>y0 else -1
        if s<0: x0,y0,x1,y1=x1,y1,x0,y0
        l=np.arange(max(int(np.ceil(y0-.5)),0),min(int(np.ceil(y1-.5)),H))
        if l.size: x=x0+(l+.5-y0)*(x1-x0)/(y1-y0); np.add.at(D,(l,np.clip(np.ceil(x-.5),0,W).astype(int)),s)
    return (np.cumsum(D,1)[:,:W]!=0).reshape(h,ss,w,ss).mean((1,3))
def viz(a,dx,dy,v=False):
    r=np.full_like(a,v); h,w=a.shape; r[max(dy,0):h+min(dy,0),max(dx,0):w+min(dx,0)]=a[max(-dy,0):h+min(-dy,0),max(-dx,0):w+min(-dx,0)]; return r
def limpa(m,n=2):
    """Tira o dente de um pixel que sobra na borda e tapa o buraco de um pixel que falta."""
    for _ in range(n):
        L=[viz(m,1,0),viz(m,0,1),viz(m,-1,0),viz(m,0,-1)]; s=sum(x.astype(int) for x in L); m=(m&(s>1))|(~m&(s>2))
    return m
def linha(w,h,ox,oy,e,corta=True,**k):
    """Máscara do corpo num quadro w×h: o meio do símbolo cai em (ox, oy), com e pixels por unidade do SVG."""
    P,arco,c=pecas(**k); px=lambda p:(p-MEIO)*e+np.array([ox,oy]); A,V,F,D=[enche(px(p),w,h) for p in P]
    anel=np.clip(F-D,0,1); vb=np.clip(V-D,0,1) if k.get('furo',1.)>=.999 else V*(D<.5)
    if k.get('fecha',0)>0 or k.get('tilt',0) or k.get('arco',1)!=1 or k.get('ponta',0):       # o arco é a pálpebra: o que do anel fica acima dele some
        q=px(arco); x=np.arange(w)+.5; o=np.argsort(q[:,0]); yy=np.interp(x,q[o,0],q[o,1]); some=np.arange(h)[:,None]+.5<yy[None]; anel=np.where(some,0,anel); vb=np.where(some&(x[None]<px(c[None])[0,0]+60*e),0,vb)
    if k.get('fecha',0)>=.97: anel=anel*0
    m=np.maximum(np.maximum(A,vb),anel)>=.5; return limpa(m),px(c[None])[0]

# mãos, pés e tintas ------------------------------------------------------------------------------------------------------------
# medidas em unidades do corpo dela: x = lado (+ = direita da tela), y = altura do chão, z = frente; PORTE px por unidade na escala 1
PORTE=1.2; LARG=69.; EB=LARG/VB[2]; ALTURA=36.5; MAO_X=34.; PE_X=9.
CORES={1:['#BE1622']*3,2:['#7E0F1A','#BE1622','#E8585E']}      # sombra, linha, luz. O do meio é sempre o Vermelho Cygana.
material('couro','#0C0D14 #191B25 #2B2E3B #42465A #626880 #AEB6C8',.975,1.1,.06)
material('meia','#4A4350 #7C7480 #ADA49E #D3C8B4 #E8DEC8 #F4EEDC',2.,1.,.05)
material('listra','#3A0A14 #6A101C #96141E #BE1622 #D8383C #EE7068',2.,1.,.05)
material('borracha','#0A0B11 #161822 #262936 #3A3E4E #545A6E #7C849A',2.,1.1,.06)
material('liso','#BE1622 #BE1622 #BE1622 #BE1622 #BE1622 #BE1622')
material('lona','#3A3444 #6A6270 #9C948F #CFC6B6 #EAE2D2 #FBF6EA',2.,1.,.08)
material('faixa','#10131D #1C2130 #2C3346 #414A62 #5C6782 #8A95AE',2.,1.,.08)
# quatro valores por dedo, do indicador ao mínimo (a mão tem três: o anular fica de fora). dedos=(abre, dobra1, dobra2, dobra3) em graus; polegar=(direção1, direção2)
POSES={
 'solta':dict(dedos=[(8,6,16,10),(2,10,20,12),(-5,15,24,14),(-12,20,28,16)],polegar=((.62,.72,.38),(.30,.86,.42))),
 'aberta':dict(dedos=[(15,2,4,2),(4,0,2,2),(-8,2,4,2),(-21,6,6,4)],polegar=((.88,.44,.12),(.78,.62,.05))),
 'para':dict(dedos=[(5,-4,2,0),(1,-5,2,0),(-4,-4,2,0),(-9,-2,4,0)],polegar=((.86,.46,.16),(.60,.80,.10))),
 'punho':dict(dedos=[(2,86,98,58),(0,88,100,60),(-2,88,100,60),(-4,88,100,60)],polegar=((.38,.62,.70),(-.80,.42,.42))),
 'aponta':dict(dedos=[(2,0,3,2),(0,84,100,60),(-2,88,100,60),(-4,88,100,60)],polegar=((.42,.62,.66),(-.78,.42,.46))),
 'joinha':dict(dedos=[(2,84,98,58),(0,86,100,60),(-2,86,100,60),(-4,86,100,60)],polegar=((.96,.26,.10),(.985,-.10,-.14))),
 'segura':dict(dedos=[(3,46,52,34),(0,48,54,36),(-3,50,54,36),(-6,52,56,36)],polegar=((.52,.30,.80),(-.05,.42,.90))),
 'digita':dict(dedos=[(8,32,40,24),(2,34,42,26),(-5,34,42,26),(-12,34,40,24)],polegar=((.74,.56,.36),(.22,.84,.50))),
 'digita2':dict(dedos=[(8,52,44,26),(2,20,34,22),(-5,46,44,26),(-12,26,36,22)],polegar=((.74,.56,.36),(.22,.84,.50))),
 'tensa':dict(dedos=[(19,-8,40,34),(5,-10,42,36),(-9,-8,42,36),(-24,-4,40,34)],polegar=((.90,.36,.24),(.42,.86,.28))),
 'junta':dict(dedos=[(1,6,8,6),(0,6,8,6),(-1,6,8,6),(-2,8,8,6)],polegar=((.50,.84,.22),(.24,.95,.18))),
 'conta':dict(dedos=[(9,0,3,2),(-3,0,3,2),(-2,88,100,60),(-4,88,100,60)],polegar=((.36,.62,.70),(-.80,.40,.44))),
}
def mistura(a,b,u):
    a,b=(POSES[p] if isinstance(p,str) else p for p in (a,b)); L=lambda p,q:tuple(x+(y-x)*u for x,y in zip(p,q))
    return dict(dedos=[L(p,q) for p,q in zip(a['dedos'],b['dedos'])],polegar=tuple(L(p,q) for p,q in zip(a['polegar'],b['polegar'])))
POSES['aviso']=dict(POSES['aponta'],polegar=((.52,.70,.48),(-.30,.80,.52)))
def giro_da_mao(ang=0,gira=0,incl=0):
    """ang: para onde os dedos apontam na tela (0 = cima, + = direita). gira: volta em torno do eixo dos dedos (0 = palma para quem olha, 180 = dorso). incl: + tomba os dedos para quem olha."""
    return rz(-ang)@rx(incl)@ry(gira)
def ossos(g,pose):
    """Pontos de cada dedo, na ordem: indicador..., polegar."""
    p=POSES[pose] if isinstance(pose,str) else pose; R=[]; n_=lambda v:np.asarray(v,F)/np.linalg.norm(v)
    for i,(x,y) in enumerate(g['nos']):
        a,*c=p['dedos'][i if len(g['nos'])==4 else (0,1,3)[i]]; a=a*g.get('abre',1.); q=np.array([x,y,0],F); pts=[q]; t=0
        for k,l in enumerate(g['ossos']):
            t+=c[k]; L=l*g['comp'][i]; q=q+L*np.array([np.sin(np.radians(a))*np.cos(np.radians(t)),np.cos(np.radians(a))*np.cos(np.radians(t)),np.sin(np.radians(t))],F); pts.append(q)
        R.append(pts)
    q=np.array(g['base_polegar'],F); d1,d2=p['polegar']; a=q+n_(d1)*g['polegar'][0]; R.append([q,a,a+n_(d2)*g['polegar'][1]]); return R
# a mão é feita de traços: três dedos e o polegar, cada um com a espessura da linha; a palma é a única massa
MAO=dict(nos=[(4.5,8.4),(.0,9.2),(-4.5,8.2)],comp=[1.,1.08,.94],ossos=[4.9,3.6,2.4],r=1.86,rp=1.95,base_polegar=(3.4,3.2,.6),polegar=(5.0,4.6))
PALMA=[((-3.2,1.6,0),2.5),((2.6,1.6,0),2.5),((4.1,7.4,0),2.25),((-4.1,7.2,0),2.25)]
MAOS0=lambda:[dict(p=(-MAO_X,25,4),ang=170,gira=205,pose='solta'),dict(p=(MAO_X,25,4),ang=-170,gira=-205,pose='solta')]
PES0=lambda:[dict(p=(-PE_X,0,0)),dict(p=(PE_X,0,0))]
def pe(P,cheio=False):
    """Pé simples, uma massa só: bico redondo, sola reta e tornozelo cortado. A sola tem três frisos vazados. Ponta para +z."""
    x,y,z=P.T; c=une(np.minimum(cone(P,(0,2.3,-2.2),(0,2.3,6.),3.1,3.2),elipse(P,(0,2.3,6.2),(4.3,3.7,4.8))),cone(P,(0,3.,-2.6),(0,13.,-2.9),2.5,2.35),1.6); c=np.maximum(np.maximum(c,-y),y-10.4)
    if not cheio: return c
    b=(y<.12)&(np.abs(x)<1.7)&((np.abs(z+2.6)<.42)|(np.abs(z-.6)<.42)|(np.abs(z-5.2)<.42)|(np.abs(z-7.6)<.42)); return Junta(len(P)).poe(c,'liso',np.where(b,20,0),np.where(b,9.,np.nan)).sai(True)
# partes: cada uma vira (máscara, profundidade), com os riscos entre os dedos vazados -------------------------------------
def parte(f,c,raio,R,w,h,ox,oy,e,grossa):
    T=Tela(w,h,ox,oy,e); T.peca(f,c,raio,R,grupo=1); m=T.mat>=0
    if not m.any(): return m,T.z
    L=np.where(m,T.lin,-1); corte=m&(T.tom>10)
    for n in range(1,grossa+1):
        for d in ((n,0),(-n,0),(0,n),(0,-n)):
            a,b,zz=viz(L,*d,-1),viz(m,*d),viz(T.z,*d,-1e4); outro=m&b&(a!=L); corte|=outro&(zz>T.z+.55); corte|=outro&(np.abs(zz-T.z)<=.55)&(d in ((n,0),(0,n)))&(L%100>0)&(a%100>0)
    m=m&~corte; s=sum(viz(m,*d).astype(int) for d in ((1,0),(-1,0),(0,1),(0,-1))); return m&(s>0),T.z
def _tiras(px,py,pts,r,comz=False):
    d=np.full(px.shape,1e3); Z=np.zeros(px.shape)
    zs=[p[2] if len(p)>2 else 0. for p in pts]; pts=[p[:2] for p in pts]; k=0
    for (x0,y0),(x1,y1) in zip(pts[:-1],pts[1:]):
        ux,uy=x1-x0,y1-y0; n=max(ux*ux+uy*uy,1e-6); t=np.clip(((px-x0)*ux+(py-y0)*uy)/n,0,1); q=np.hypot(px-x0-t*ux,py-y0-t*uy); j=q<d; Z[j]=(zs[k]+t*(zs[k+1]-zs[k]))[j]; d=np.minimum(d,q); k+=1
    return (d-r,Z) if comz else d-r
def mao_de_tracos(pose,c,R,espelha,w,h,ox,oy,e,g):
    """(máscara, profundidade) da mão: a palma e, por cima ou por baixo dela, um traço por dedo, com um vão de g pixels entre eles."""
    E=np.array([-1 if espelha else 1,1,1],F); O=ossos(MAO,pose); cx,cy=round(ox+c[0]*e),round(oy-c[1]*e); j,i=np.mgrid[0:h,0:w]; px,py=i+.5-cx,j+.5-cy
    pr=lambda p:(R@(np.asarray(p,F)*E)); D2=lambda p:(p[0]*e,-p[1]*e)
    Q=[(pr(p),r) for p,r in PALMA]; pal=np.full((h,w),1e3)      # casco dos quatro cantos da palma
    pts=[(D2(q),r*e) for q,r in Q]; pal=np.minimum.reduce([_tiras(px,py,[a[0],b[0]],min(a[1],b[1])) for a in pts for b in pts])
    v=np.array([p for p,_ in pts]); o=np.argsort(np.arctan2(*(v-v.mean(0)).T[::-1])); v=v[o]; ins=np.ones((h,w),bool); sg=0
    for k in range(4): a,b=v[k],v[(k+1)%4]; cr=(b[0]-a[0])*(py-a[1])-(b[1]-a[1])*(px-a[0]); ins&=cr>=0
    pal=np.where(ins,np.minimum(pal,-1),pal); mp=pal<=0; zp=np.mean([q[2] for q,_ in Q]); m=np.zeros((h,w),bool); L=[]; ZD=[]; zz=np.full((h,w),-1e4)
    if abs(R[2,2])<.30: g=0      # de perfil os dedos se cobrem: um risco entre eles viraria sujeira
    for n,p in enumerate(O):
        q=[pr(a) for a in p]; r=(MAO['rp'] if n==len(O)-1 else MAO['r'])*e; d,zd=_tiras(px,py,[(*D2(a),a[2]) for a in q],r,True); ZD.append(zd+r/e); T2=np.array(D2(q[-1])); em=np.hypot(px-T2[0],py-T2[1])<1; dob=(em&mp).any() or np.hypot(*(T2-D2(q[0])))<5.2*e; L.append((max(a[2] for a in q[2:] or q[1:])-q[0][2] if dob else 0.,np.mean([a[2] for a in q[1:]]),n,d,D2(q[0]),r))
    atras=[a for a in L if a[0]<1.2]; frente=[a for a in L if a[0]>=1.2]
    for _,_,n,d,b,r in sorted(atras,key=lambda a:a[1]): m&=~((d<=g)); m|=d<=0; zz=np.where(d<=0,ZD[n],zz)
    m|=mp; zz=np.where(mp,zp+1.8,zz)
    for _,_,n,d,b,r in sorted(frente,key=lambda a:a[1]):
        solto=np.hypot(px-b[0],py-b[1])>r*(1.05 if n<len(L)-1 else 1.5); m&=~((d<=g)&(solto|(n<len(L)-1)&(d>0)&~mp)); m|=d<=0; zz=np.where(d<=0,ZD[n],zz)
    m=limpa(m,1); s=sum(viz(m,*d).astype(int) for d in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1),(1,-1),(-1,1))); m&=s>1
    return m,np.where(m,c[2]+np.where(zz>-1e3,zz,zp),-1e4)
def gorda(m,n):
    for i in range(n): m=m|viz(m,1,0)|viz(m,-1,0)|viz(m,0,1)|viz(m,0,-1)|((viz(m,1,1)|viz(m,-1,1)|viz(m,1,-1)|viz(m,-1,-1)) if i%2 else False)
    return m
LUZ2=np.array([-.50,-.866])
def tons(m,n):
    """0 sombra, 1 linha, 2 luz: faixa de n pixels nas bordas que olham para cima e para baixo."""
    b=m.astype(np.float32); k=n+2; q=np.pad(b,k)
    for _ in range(2):
        for ax in (0,1): q=np.apply_along_axis(lambda v:np.convolve(v,np.ones(2*(k//2)+1)/(2*(k//2)+1),'same'),ax,q)
    gy,gx=np.gradient(q); gx,gy=-gx[k:-k,k:-k],-gy[k:-k,k:-k]; l=np.maximum(np.hypot(gx,gy),1e-6); c=(gx*LUZ2[0]+gy*LUZ2[1])/l
    den=m
    for _ in range(n): den=den&viz(den,1,0)&viz(den,-1,0)&viz(den,0,1)&viz(den,0,-1)
    t=np.ones(m.shape,int); bd=m&~den; t[bd&(c>.45)]=2; t[bd&(c<-.45)]=0
    for _ in range(2):         # degrau solto não fica
        v=[viz(t,*d,1)*np.where(viz(m,*d),1,0)+np.where(viz(m,*d),0,9) for d in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1),(1,-1),(-1,1))]; ig=sum((a==t).astype(int) for a in v); t[(t!=1)&(ig<2)]=1
    return t
# regularidade dos degraus: escolhe o encaixe na grade em que a curva não fica com dente
def degraus(y):
    """Inclinação de cada degrau de uma borda y(x) que só sobe ou só desce."""
    r=[];x0=0
    for x in range(1,len(y)):
        if y[x]!=y[x-1]: r.append(abs(y[x]-y[x-1])/(x-x0)); x0=x
    return np.array(r[1:])
def feio(y):
    s=np.log(np.maximum(degraus(y),1e-3)); 
    if len(s)<3: return 0.
    d=np.diff(s); return min(np.maximum(d,0).sum(),np.maximum(-d,0).sum())
def bordas(m):
    c=np.nonzero(m.any(0))[0]; t=m[:,c].argmax(0); b=m.shape[0]-1-m[::-1][:,c].argmax(0); return t,b
def quarto(m):
    t,b=bordas(m); i,j=int(np.median(np.nonzero(t==t.min())[0])),int(np.median(np.nonzero(b==b.max())[0])); return feio(t[:i+1])+feio(t[i:])+feio(b[:j+1])+feio(b[j:])
_fase={}
def fase(e):
    """Encaixe na grade em que a curva em repouso fica mais regular nesta escala."""
    k=round(e,4)
    if k not in _fase:
        if abs(e-1)<.02: _fase[k]=(.25,.125)
        elif e>2.6: _fase[k]=(.25,.125)
        else:
            P,_,_=pecas(); w,h=int(84*e)+4,int(60*e)+4; me=None
            for ox in np.arange(0,1,.25):
                for oy in np.arange(0,1,.25):
                    Q=[enche((p-MEIO)*EB*e+[w//2+ox,h//2+oy],w,h,4)>=.5 for p in P]; t,_=bordas(Q[0]); i=int(np.median(np.nonzero(t==t.min())[0])); y,x=np.nonzero(Q[3]); q=Q[3][y.min():y.max()+1,x.min():x.max()+1]; n=feio(t[5:i+1])+feio(t[i:-3])+quarto(Q[2])+1.3*quarto(Q[3])+.15*((q!=q[:,::-1]).sum()+(q!=q[::-1]).sum())/e
                    if me is None or n<me[0]: me=(n,ox,oy)
            _fase[k]=me[1:]
    return _fase[k]
# o que entra em cena com ela: três registros. Um vídeo põe o seu com @reflexo, @na_mao ou @acessorio, sem mexer aqui ------------------
REFLEXOS={}; OBJETOS={}; ACESSORIOS={}
def reflexo(nome):
    """@reflexo(nome): f(img, m, cx, cy, r, forca) pinta dentro do anel, sem encostar na linha. (cx, cy) = centro e r = raio do furo, em pixels; forca vai de 0 (apagado) a 1."""
    return lambda f:REFLEXOS.setdefault(nome,f)
def na_mao(nome):
    """@na_mao(nome): forma de volume (gente_volume.py) no espaço da mão: punho na origem, dedos para +y, palma para +z, polegar em +x."""
    return lambda f:OBJETOS.setdefault(nome,f)
def acessorio(nome,onde=(0.,0.,0.),raio=34.,gira=0.,tomba=0.,armacao=None):
    """@acessorio(nome): forma de volume presa ao corpo. onde = distância do meio do símbolo; gira = quanto acompanha o pendor dele (0 a 1);
    tomba = graus para quem olha ver por cima, quando a própria cena não é vista de cima.
    armacao = o nome de outro acessório igual a este, só que sem a lente: a lente fica translúcida e a linha do símbolo aparece tingida por baixo dela."""
    def d(f): ACESSORIOS[nome]=dict(f=f,onde=onde,raio=raio,gira=gira,tomba=tomba,armacao=armacao); return f
    return d
@reflexo('botao')
def _botao(im,m,cx,cy,r,forca=1.):
    """Um botão de emergência visto de frente: cúpula e base."""
    h,w=m.shape; y,x=np.mgrid[0:h,0:w]; u,v=(x+.5-cx)/r,(y+.5-cy)/r
    base=(np.abs(u)<.56)&(v>.20)&(v<.46); pe_=(np.abs(u)<.40)&(v>=.52)&(v<.62); cup=(u*u/.40**2+(v-.12)**2/.50**2<1)&(v<.12); br=((u+.15)**2/.012+(v+.16)**2/.020<1)&cup; q=~m
    for k,c in ((base,'#8790A2'),(pe_,'#5C6478'),(cup,'#EB7B88' if forca>.5 else '#9C3A48'),(br,'#FFE3DC')): j=k&q; im[j]=hexs(c)[0]; m|=j
@na_mao('caneca')
def _caneca(P,cheio=False):
    """No espaço da mão: em pé quando o polegar está para cima."""
    q=P-np.array([2.2,8.2,6.2],F); x,y,z=q.T; r=np.hypot(y,z); c=np.maximum(r-5.2,np.abs(x)-6.6); c=np.maximum(c,-np.maximum(r-4.2,-(x-4.6))); al=np.maximum(np.hypot(np.hypot(x+.3,y-5.8)-3.5,z)-1.1,-(y-4.6))
    if not cheio: return np.minimum(c,al)
    m=np.where((r<4.25)&(x<5.6),NOME['couro'],np.where(np.abs(x-3.4)<.9,NOME['listra'],NOME['meia'])); t=np.where((r<4.25)&(x<5.6),1.,np.nan); return Junta(len(P)).poe(c,m,1,t).poe(al,'meia',2).sai(True)
@acessorio('boia',onde=(0.,-14.5,0.),raio=34.,tomba=16.)      # não inclina com o corpo: quem segura o nível é a água
def _boia(P,cheio=False):
    """Boia de cintura, listrada, deitada. Origem no meio dela."""
    x,y,z=P.T; r=np.hypot(x,z); d=np.hypot(r-25.,y)-6.2
    if not cheio: return d
    a=np.mod(np.arctan2(z,x)/(2*np.pi)*8+.5,1)<.36; return Junta(len(P)).poe(d,np.where(a,NOME['faixa'],NOME['lona']),1).sai(True)
def mesa(P,cheio=False):
    """Bancada estreita com teclado. Origem no chão, embaixo do meio dela."""
    x,y,z=P.T; t=caixa(P,(0,15,0),(27,1.3,9),.5); pe=np.minimum(caixa(P,(-24,7.,0),(1.3,7.1,6.5),.4),caixa(P,(24,7.,0),(1.3,7.1,6.5),.4)); tc=caixa(P,(0,17.1,1.),(14.5,.9,5.2),.4,rx(5))
    if not cheio: return np.minimum.reduce([t,pe,tc])
    n=len(P); v=np.full(n,np.nan,F); cima=(y>17.4); l=np.floor((z+4.2)/2.6); k=cima&(np.mod(x+.8*l,2.6)>.55)&(np.mod(z+4.2,2.6)>.6)&(np.abs(x)<13.7)&(np.abs(z-1)<4.6); m=np.full(n,NOME['borracha'],np.int16); m[k]=NOME['meia']; v[k]=(2+(np.mod(np.floor((x+.8*l)/2.6)*7+l*3,5)<2))[k]; r=k&(np.abs(x-11.5)<1.6)&(l==1); m[r]=NOME['listra']; v[r]=4
    return Junta(n).poe(t,'couro',1).poe(pe,'couro',2).poe(tc,m,3,v).sai(True)
# desenho de um estado --------------------------------------------------------------------------------------------------------
NEUTRO=dict(fecha=0.,arco=1.,tilt=0.,olhar=(0.,0.),furo=1.,grosso=1.,ponta=0.,gira=0.,pende=0.,estica=1.,vista=0.,pulo=0.,x=0.,reflexo=None,corpo=True,maos=None,pes=None,objetos=(),acessorio=(),camera=0.)
def _lista(x): return [] if x is None else [x] if isinstance(x,(str,dict)) else list(x)
def traca(acab,estado=None,*a,**k):
    """O estado desenhado inteiro, como em _traca, com a lente de quem tem `armacao` translúcida: ela é o que muda entre o acessório inteiro e a armação vazia."""
    d=_traca(acab,estado,*a,**k); L=_lista((estado or {}).get('acessorio')); n=lambda x:x['nome'] if isinstance(x,dict) else x; troca=lambda x:ACESSORIOS[n(x)].get('armacao')
    if not any(map(troca,L)): return d
    b=_traca(acab,{**estado,'acessorio':[x if not troca(x) else {**x,'nome':troca(x)} if isinstance(x,dict) else troca(x) for x in L]},*a,**k)
    q=b['img']; verm=(q[...,0]>.45)&(q[...,1]<.40)&(q[...,2]<.42)&(q[...,0]-q[...,1]>.28); w=d['m']&b['m']&verm&(np.abs(d['img']-q).sum(-1)>.02); o=d['img'].copy(); o[w]=q[w]*.80+d['img'][w]*.20; return {**d,'img':o}
def _traca(acab,estado=None,escala=1.,tam=(150,120),chao=14):
    """O estado (NEUTRO) desenhado inteiro -> dict(img, m, ancora, maos, caixa). acab: 1 ou 'linha', 2 ou 'luz'. fecha: o arco desce (1 = uma curva só, fechado); olhar: o anel anda (y positivo sobe);
    furo e grosso: o susto; ponta: a ponta solta do arco sobe ou cai; gira e pende: o pendor; vista: graus de volta (até uns 38, e 180 de costas); camera: graus de cima."""
    acab={'linha':1,'luz':2}.get(acab,acab)
    if acab not in (1,2): raise ValueError(f"cygana: acabamento={acab!r}: use 'linha' ou 'luz'")
    s={**NEUTRO,**(estado or {})}; e=escala*PORTE; w,h=int(tam[0]*escala),int(tam[1]*escala); w+=w%2; ox,oy=w/2,float(int(h-chao*escala)); im=np.zeros((h,w,3),F); m=np.zeros((h,w),bool); Z=np.full((h,w),-1e4,F); C=rx(s['camera']); grossa=max(1,int(round(escala*.95)))
    B=caixa_=None
    if s['corpo']:      # a linha: sempre de frente para quem olha, no plano z = 0
        g=np.radians(s['gira']); v=abs(np.cos(np.radians(s['vista']))); es=s['estica']; pz=np.tan(np.radians(s['pende'])); Rz=np.array([[np.cos(g),-np.sin(g)],[np.sin(g),np.cos(g)]]); costas=np.cos(np.radians(s['vista']))<0
        def mapa(p,M=MEIO):
            q=p-M; q=np.stack([q[:,0]*es**-.5*v-pz*q[:,1],q[:,1]*es],1); return q@Rz.T+M
        neutro=not(s['gira'] or s['vista'] or s['pende'] or es!=1.); fx,fy=fase(escala); cx=int(round(ox+s['x']*e))+fx; cy=int(round(oy-(ALTURA+s['pulo'])*e))+fy
        B,(ax,ay)=linha(w,h,cx,cy,EB*escala,fecha=s['fecha'],arco=s['arco'],tilt=s['tilt'],olhar=s['olhar'],furo=s['furo'],grosso=s['grosso'],ponta=s['ponta'],mapa=None if neutro else mapa)
        if costas:      # por trás, uma linha vazada é ela mesma espelhada
            i=2*int(round(cx))-1-np.arange(w); B=np.where((i>=0)&(i<w),B[:,np.clip(i,0,w-1)],False); ax=2*round(cx)-ax
        # de 3/4 a linha é uma fita: aparece um fio da lateral, no tom de sombra (só no acabamento com luz)
        lado=np.zeros_like(B); n=int(round(abs(np.sin(np.radians(s['vista'])))*2.2*escala))
        if n and acab==2 and not costas:
            for k in range(1,n+1): lado|=viz(B,-k if s['vista']>0 else k,0)
            lado&=~B
        l,c=np.nonzero(B); caixa_=(int(c.min()),int(l.min()),int(c.max())+1,int(l.max())+1) if l.size else None
    pecas=[]; palmas=[]
    for i,q in enumerate(MAOS0() if s['maos'] is None else s['maos']):
        if not q: palmas.append(None); continue
        x,y,z=q['p']; c=C@np.array([x+s['x'],y,z],F); R=C@giro_da_mao(q.get('ang',0),q.get('gira',0),q.get('incl',0)); esp=(i==1)!=bool(q.get('troca')); pecas.append((*mao_de_tracos(q.get('pose','solta'),c,R,esp,w,h,ox,oy,e,grossa),1)); o=c+R@np.array([0,6,0],F); palmas.append((float(ox+o[0]*e),float(oy-o[1]*e)))
        if q.get('obj'): sx=-1 if i==1 else 1; T=Tela(w,h,ox,oy,e); fo=OBJETOS[q['obj']]; T.peca(lambda P,c_=False:fo(P*np.array([sx,1,1],F),c_),c,26,R,grupo=20); pecas.append((T,None,0))
    for i,q in enumerate(PES0() if s['pes'] is None else s['pes']):
        if q: x,y,z=q['p']; pecas.append((*parte(pe,C@np.array([x+s['x'],y,z],F),18,C@ry(q.get('gira',(-52,52)[i]))@rx(q.get('bico',0)),w,h,ox,oy,e,grossa),1))
    objs=list(s['objetos'])
    for a in _lista(s['acessorio']):
        a=a if isinstance(a,dict) else dict(nome=a); d=ACESSORIOS[a['nome']]; dx,dy=a.get('dx',0.),a.get('dy',0.); objs.append((d['f'],(d['onde'][0]+s['x']+dx,ALTURA+s['pulo']+d['onde'][1]+dy,d['onde'][2]),rz(-s['gira']*d['gira']-a.get('gira',0.))@rx(max(0.,d['tomba']-s['camera'])),d['raio']))
    for fo,p,R,r in objs: T=Tela(w,h,ox,oy,e); T.peca(fo,C@np.asarray(p,F),r,C@R,grupo=8); pecas.append((T,None,0))
    pal=hexs(*CORES[acab])
    def poe(k,t,z):
        im[k]=pal[t[k]] if acab==2 else pal[1]; m[k]=True; Z[k]=z if np.ndim(z)==0 else z[k]
    if B is not None:
        if lado.any(): im[lado]=pal[0]; m|=lado; Z[lado]=0
        poe(B,tons(B,grossa),0.)
        if s['reflexo'] and s['fecha']<.9 and not costas: n,f=s['reflexo'] if isinstance(s['reflexo'],tuple) else (s['reflexo'],1.); REFLEXOS[n](im,m,ax,ay,RF*EB*escala*s['furo'],f); Z[m]=0
    for a,z,linhas in pecas:
        if linhas:       # em volta do que está na frente fica um vão: a linha não gruda na linha
            t=tons(a,grossa); cheia=gorda(a,1)&~a; cheia=a|(sum(viz(a,*d).astype(int) for d in ((1,0),(-1,0),(0,1),(0,-1)))>=2); halo=gorda(cheia,grossa)&~a; zz=np.where(cheia,np.maximum(z,-900),-1e4); zz=np.maximum.reduce([zz]+[viz(zz,dx*grossa,dy*grossa,-1e4) for dx in (-1,0,1) for dy in (-1,0,1)]); fr=a&(z>Z); ap=halo&m&(zz>Z); im[ap]=0; m[ap]=False; Z[ap]=-1e4
            tr=gorda(m&(Z>np.where(a,z,1e5)),grossa)&a; fr&=~tr; poe(fr,t,z)
        else:
            i2,m2=a.pinta(); k=m2&(a.z>Z); im[k]=i2[k]; m[k]=True; Z[k]=a.z[k]
    return dict(img=im,m=m,ancora=(ox,oy),maos=dict(zip(('esq','dir'),palmas)),caixa=caixa_)
# posturas: o corpo, as mãos e os pés de cada uma, voltados para a direita. As da folha aprovada em 23/12/2026 -----------------------------
X,A,PX=MAO_X,ALTURA,PE_X
_quadril=lambda i:dict(p=((-1,1)[i]*41,A-14,9),ang=(1,-1)[i]*118,gira=(1,-1)[i]*180,pose='solta')
_caida=lambda i,dx=0,dy=0:dict(p=((-1,1)[i]*(X+dx),25+dy,4),ang=(1,-1)[i]*170,gira=(1,-1)[i]*205,pose='solta')
_teclas=lambda a,b,dy=0.:[dict(p=(-10,25.+dy,12),ang=-8,incl=112,pose=a),dict(p=(10,25.5-dy,12),ang=8,incl=112,pose=b)]
MESA=[(mesa,(0,0,26),np.eye(3,dtype=F),36)]
POSTURA={
 'neutro':{},
 'desconfiado':dict(fecha=.52,tilt=-.5,ponta=16,olhar=(.75,0.),gira=4,maos=[_quadril(0),_quadril(1)],pes=[dict(p=(-PX,0,0)),dict(p=(PX+4,0,3),gira=62,bico=-20)]),
 'panico':dict(arco=1.38,ponta=12,olhar=(0.,.12),furo=.42,grosso=1.04,estica=1.05,pulo=9,maos=[dict(p=(-X-5,A+4,8),ang=-16,gira=8,pose='tensa'),dict(p=(X+5,A+4,8),ang=16,gira=-8,pose='tensa')],pes=[dict(p=(-PX-6,5,2),gira=-52,bico=-24),dict(p=(PX+6,3,2),gira=52,bico=-14)]),
 'cansado':dict(fecha=.58,ponta=-24,olhar=(-.12,-.1),gira=-5,pulo=-4,maos=[_caida(0,2,-7),dict(p=(X+13,A-18,14),ang=-86,gira=158,pose='segura',obj='caneca')],pes=[dict(p=(-PX+1,0,0),gira=-30),dict(p=(PX-1,0,1),gira=-44)]),
 'satisfeito':dict(fecha=.20,arco=1.08,olhar=(.12,.05),gira=-4,pulo=1,maos=[_quadril(0),dict(p=(X+7,A-12,12),ang=-90,gira=180,pose='joinha')]),
 'apontando':dict(olhar=(.8,.0),gira=-3,x=-6,maos=[_caida(0),dict(p=(X+3,A-10,12),ang=86,gira=180,pose='aponta',troca=True)],pes=[dict(p=(-PX-1,0,0)),dict(p=(PX+3,0,4),gira=66)]),
 'avisei':dict(fecha=.46,olhar=(.05,0.),gira=3,maos=[_quadril(0),dict(p=(X+7,A-12,12),ang=6,gira=-10,pose='aviso')],pes=[dict(p=(-PX,0,0)),dict(p=(PX+2,0,2),bico=-16)]),
 'teclado':dict(fecha=.26,olhar=(.0,-.12),camera=15,pulo=15,maos=_teclas('digita','digita2'),pes=[dict(p=(-PX,0,0),gira=-75),dict(p=(PX,0,0),gira=75)],objetos=MESA),
 'dormindo':dict(fecha=1.,gira=8,camera=15,pulo=8,maos=_teclas('digita2','digita'),pes=[dict(p=(-PX+2,0,0),gira=-75),dict(p=(PX,0,0),gira=75)],objetos=MESA),
 'segurando':dict(fecha=.40,ponta=34,tilt=-.5,olhar=(.15,-.05),gira=0,maos=[dict(p=(-30,A-20,10),ang=6,gira=176,pose='junta'),_caida(1)]),
 'boia':dict(fecha=.42,tilt=.2,olhar=(-.3,0.),gira=4,pulo=-9,camera=16,maos=[dict(p=(-37,22,12),ang=158,gira=180,pose='junta'),dict(p=(33,40,8),ang=16,gira=-6,pose='aberta')],pes=[None,None],acessorio='boia'),
 'freia':dict(gira=-11.,vista=14.,ponta=16.,olhar=(.6,.0),pulo=-3,estica=.94,maos=[dict(p=(-34,A-6,10),ang=-24,gira=10,pose='para'),dict(p=(40,A-4,12),ang=10,gira=-10,pose='para')],pes=[dict(p=(-5,0,5),gira=78,bico=-24),dict(p=(16,0,-5),gira=78,bico=-24)]),
}
# expressão: só o olho; mãos e pés são da ação. Os mesmos nomes das pessoas
EXPR={'neutro':{},'feliz':dict(fecha=.20,arco=1.08,gira=-4),'preocupado':dict(arco=1.14,tilt=.5,furo=.78,ponta=-10),'surpreso':dict(arco=1.38,ponta=12,furo=.42,grosso=1.04,estica=1.05),'bravo':dict(fecha=.46,tilt=-1.1,ponta=24,furo=.85),
 'cansado':dict(fecha=.58,ponta=-24,gira=-5),'confiante':dict(fecha=.26,tilt=-.3,ponta=10,gira=-3),'desconfiado':dict(fecha=.52,tilt=-.5,ponta=16,gira=4),'rindo':dict(fecha=.62,arco=1.1,ponta=14,gira=-5),'segurando_riso':dict(fecha=.56,ponta=8,furo=.9),
 'emocionado':dict(arco=1.2,tilt=.4),'faroeste':dict(fecha=.62),'culpado':dict(fecha=.34,tilt=.5,ponta=-20,olhar=(-.5,-.35))}
# sem boca, quem fala é o arco: um degrau por sílaba, com o corpo subindo junto; as mãos soltas ficam. Mesmas bocas 0 a 4 da gente (rosto_fala.py): 0 calado ou lábio fechado
FALA={0:(0,0.),1:(1,.03),2:(2,.10),3:(1,.07),4:(0,-.05)}
# ações: função do segundo t (e da vista) -> estado voltado para a direita. No segundo 0, as da folha aprovada são o desenho aprovado -------------------
QPS=12
_su=lambda u:float(S(np.float64(u)))
_vivo=lambda t,w,fase=0.:min(t/.5,1.)*np.sin(w*t-fase)      # balanço que começa do zero
_treme=lambda t:0 if t<=0 else (1 if int(t*QPS+.5)%2 else -1)
def _mexe(maos,f): return [m and {**m,'p':tuple(a+b for a,b in zip(m['p'],f(i)))} for i,m in enumerate(maos)]
def _flutua(s,t,a=.9): return {**s,'maos':_mexe(s.get('maos') or MAOS0(),lambda i:(0,a*_vivo(t,2.1,.5*i),0))}
ACOES={}
def acao(nome,dur,repete,passo=None,perfil=False,vira=True):
    """@acao(nome, segundos, repete): passo = metros por ciclo, de quem anda; perfil = a pose já é de lado; vira=False: não troca de lado, porque depende da ponta solta do símbolo."""
    def d(f): ACOES[nome]=dict(f=f,dur=dur,repete=repete,passo=passo,perfil=perfil,vira=vira); return f
    return d
@acao('parado',3.,True)
@acao('em_pe',3.,True)
def _parado(t,v): return _flutua({},t)
@acao('falar',2.4,True)
def _falar(t,v):
    k=max(0.,_vivo(t,2.6)); s=_flutua({},t); m=vai_mao(MAOS0()[1],dict(p=(X+7,A-17,12),ang=95,gira=-200,pose='aberta'),.6*k); s['maos'][1]=m; return s
PA=11.; PW=7.; AP=.6      # meia passada da corrida e do andar, e a parte do ciclo com o pé no chão (na corrida, metade): o pé apoiado anda para trás na velocidade em que o corpo vai para a frente
_bico=lambda b:9.*np.sin(np.radians(max(b,0.)))      # quanto subir o pé para o bico, que desce ao girar, não furar o chão
@acao('correr',.5,True,passo=4*PA*PORTE/63,perfil=True)
def _correr(t,v):
    f=(t/.5)%1; pes=[]; maos=[]
    if v in ('frente','costas'):
        for i in (0,1): u=(f+.5*i)%1; a=0. if u<.5 else np.sin(np.pi*(u-.5)*2); pes.append(dict(p=((-1,1)[i]*(PX-1),8.5*a+_bico(24*a)*.5,0),bico=24*a)); g=np.sin(2*np.pi*(f+.5*i)); maos.append(dict(p=((-1,1)[i]*(X-1),A-14+7*g,12),ang=(12,-12)[i],gira=180,pose='punho'))
        return dict(ponta=6+9*np.sin(4*np.pi*f-1.2),gira=3*np.sin(2*np.pi*f),pulo=round(1+4*abs(np.sin(2*np.pi*f))),pes=pes,maos=maos)
    for i in (0,1):
        u=(f+.5*i)%1
        if u<.5: x,y,b=PA*(1-4*u),0.,0
        else: w=(u-.5)*2; x,y,b=-PA*np.cos(np.pi*w),9.*np.sin(np.pi*w)**.8,30*np.cos(np.pi*w*.85)
        pes.append(dict(p=(x-1,y,(5,-5)[i]),gira=78,bico=b)); g=np.sin(2*np.pi*(f+.5*i)-.9+np.pi); maos.append(dict(p=((-27,27)[i]+9*g,A-20+4*g*(-1,1)[i],(16,-16)[i]),ang=(20,62)[i]+18*g,gira=180,incl=0,pose='punho',troca=i==1))
    return dict(olhar=(.5,0.),gira=9.,vista=24.,ponta=6+9*np.sin(4*np.pi*f-1.2),pulo=round(1+4*abs(np.sin(2*np.pi*f))),pes=pes,maos=maos)
@acao('andar',.8,True,passo=2*PW/AP*PORTE/63,perfil=True)
def _andar(t,v):
    f=(t/.8)%1; pes=[]; frente=v in ('frente','costas')
    for i in (0,1):
        u=(f+.5*i)%1; w=max(0.,(u-AP)/(1-AP)); x,y,b=(PW*(1-2*u/AP),0.,0.) if u<AP else (-PW*np.cos(np.pi*w),4.6*np.sin(np.pi*w),20*np.cos(np.pi*w*.8)); y+=_bico(b)
        pes.append(dict(p=((-1,1)[i]*(PX-1),y*1.15,0),bico=b) if frente else dict(p=(x-1,y,(5,-5)[i]),gira=78,bico=b))
    g=np.sin(2*np.pi*f-.7); maos=_mexe(MAOS0(),lambda i:(0 if frente else (-1,1)[i]*5*g*(-1,1)[i],1.6*abs(g),(-1,1)[i]*4*g))
    return dict(pulo=round(1.4*abs(np.sin(2*np.pi*f))),gira=1.5*np.sin(2*np.pi*f) if frente else 3.,pes=pes,maos=maos,**({} if frente else dict(vista=16.,olhar=(.35,0.))))
@acao('frear',.8,False,perfil=True)
def _frear(t,v): return POSTURA['freia'] if t<=.5 else entre(POSTURA['freia'],dict(vista=10.,olhar=(.35,0.)),min((t-.5)/.26,1.4))
def _pousa(s,k): return {**s,'pes':[{**p,'p':(p['p'][0],p['p'][1]*k,p['p'][2]),'bico':p['bico']*k} for p in s['pes']]}
@acao('panico',2.,True)
def _panico(t,v): s=POSTURA['panico']; tr=_treme(t); k=1-_su((t-.12)/.12); s=_pousa(s,k); return {**s,'pulo':3+round(6*k),'olhar':(.07*tr,.12),'maos':_mexe(s['maos'],lambda i:(0,tr*(1,-1)[i],0))}
@acao('susto',1.1,False)
def _susto(t,v):
    """Um pulo só, com mãos e pés um desenho atrás do corpo."""
    h,h2=[56*u*(1-u) if 0<u<1 else 0. for u in (t/.5,(t-1/QPS)/.5)]; tr=_treme(t) if t<1.1 else 0; s=POSTURA['panico']; k=1-_su((t-.5)/.1); s=_pousa(s,k); s['pes']=[{**p,'p':(p['p'][0],p['p'][1]+h2*.8,p['p'][2])} for p in s['pes']]
    return {**s,'pulo':3+round(6*k)+round(h),'olhar':(.07*tr,.12),'maos':_mexe(s['maos'],lambda i:(0,h2*.7+tr*(1,-1)[i],0))}
@acao('desconfiar',2.,True)
def _desconfiar(t,v): s=_flutua(POSTURA['desconfiado'],t,.6); a,b=s['pes']; s['pes']=[a,{**b,'bico':-20 if t%.5<.25 else 0}]; return s      # bate o pé
@acao('cansado',3.,True)
def _cansado(t,v): s=_flutua(POSTURA['cansado'],t,.7); return {**s,'pulo':-4+round(1.3*_vivo(t,2.1)),'fecha':.58 if t%6<4.6 else .66}
@acao('satisfeito',2.4,True)
def _satisfeito(t,v): s=_flutua(POSTURA['satisfeito'],t,.7); return {**s,'pulo':1+round(1.2*_vivo(t,2.6))}
@acao('apontar',1.6,True)
def _apontar(t,v): s=POSTURA['apontando']; d=3.2*np.exp(-5*t)*np.sin(16*t); return {**s,'maos':[_flutua(s,t,.7)['maos'][0],_mexe(s['maos'],lambda i:(d,0,0))[1]]}
@acao('avisar',2.4,True)
def _avisar(t,v): s=POSTURA['avisei']; d=1.4*_vivo(t,5.2); return {**s,'maos':_mexe(s['maos'],lambda i:(0,i*d,0))}
@acao('nao',.5,True)
def _nao(t,v):
    """«Não» com o dedo: meio segundo por vaivém."""
    s=POSTURA['avisei']; w=np.sin(2*np.pi*t/.5)*min(t/.2,1); m=s['maos'][1]; m={**m,'ang':m['ang']+18*w,'p':(m['p'][0]-3*w,*m['p'][1:])}; return {**s,'maos':[s['maos'][0],m],'pulo':1 if t>0 and np.sin(4*np.pi*t/.5)>1e-6 else 0}
def _tecla(t): k=int(t*QPS/2+1e-6); return k%2,(0.,1.6,-.8,.8,-1.6)[k%5]
@acao('digitar',2.,True)
def _digitar(t,v): k,d=_tecla(t); return {**POSTURA['teclado'],'maos':_teclas(*(('digita','digita2'),('digita2','digita'))[k],d),'olhar':(.10*round(1.4*_vivo(t,1.7)),-.12)}
@acao('digitar_dormindo',4.2,True)
def _digitar_dormindo(t,v):
    """O corpo dorme e cabeceia; as mãos não perceberam. Uma vez por ciclo ele acorda, vê a tela e cai de novo."""
    s=POSTURA['dormindo']; k,d=_tecla(t); s={**s,'maos':_teclas(*(('digita2','digita'),('digita','digita2'))[k],d)}; c=t%4.2
    if 3.0<=c<3.6: return {**s,'fecha':.5 if c<3.12 else .2 if c<3.4 else .62,'gira':0. if c<3.4 else 4.,'pulo':13 if c<3.4 else 10}
    return {**s,'gira':8+3*np.sin(np.pi*min(c,3.)/3.),'pulo':8-round(2.*np.sin(np.pi*min(c,3.)/3.))}
@acao('piscar',.42,False)
def _piscar(t,v): k=int(t*QPS+1e-6); return {**_flutua({},t),'fecha':(.5,1.,1.,.4)[k] if k<4 else 0.}
@acao('empurrar_arco',2.4,True,vira=False)
def _empurrar_arco(t,v):
    """O arco quer fechar e a mão, por baixo da ponta solta, o devolve. A mão sobe e desce o mesmo tanto que a ponta."""
    s=POSTURA['segurando']; u=max(0.,np.sin(2*np.pi*t/2.4))**1.5; q=.7*_treme(t)*(u>.3); p=34-22*u; d=(p-34)*EB/PORTE*.8+q; a,b=_flutua(s,t,.7)['maos']; m=s['maos'][0]; return {**s,'ponta':p+q,'fecha':.40+.20*u,'maos':[{**m,'p':(m['p'][0],m['p'][1]+d,m['p'][2])},b],'pes':[{**x,'bico':0.} for x in PES0()]}
@acao('boiar',3.2,True)
def _boiar(t,v): s=POSTURA['boia']; w=2*np.pi/3.2; d=round(1.6*_vivo(t,w)); return {**s,'pulo':-9+d,'gira':4+2.5*_vivo(t,w,.9),'maos':_mexe(s['maos'],lambda i:(0,d*.8+(i*1.2*_vivo(t,w,.6)),0))}
# passagem entre dois estados ---------------------------------------------------------------------------------------------
def vai(a,b,u):
    if u<=0: return a
    if u>=1: return b
    if isinstance(a,dict) and isinstance(b,dict): return mistura(a,b,u) if 'dedos' in a else {k:vai(a[k],b[k],u) if k in a and k in b else a.get(k,b.get(k)) for k in {**a,**b}}
    if isinstance(a,(tuple,list)) and isinstance(b,(tuple,list)) and len(a)==len(b): return type(a)(vai(x,y,u) for x,y in zip(a,b))
    if isinstance(a,(int,float)) and not isinstance(a,bool) and isinstance(b,(int,float)): return a+(b-a)*u
    return b if u>.5 else a
def _pronta(i,m):
    """A mão com tudo escrito e o ângulo contado pelo lado de fora: ela dá a volta sem cruzar o corpo."""
    if not m: return m
    m={**dict(ang=0,gira=0,incl=0,troca=False,obj=None),**m}; m['pose']=POSES[m['pose']] if isinstance(m.get('pose','solta'),str) and 'pose' in m else m.get('pose',POSES['solta'])
    if i==0 and m['ang']>60: m['ang']-=360
    if i==1 and m['ang']<-60: m['ang']+=360
    return m
def vai_mao(a,b,u): return vai(_pronta(1,a),_pronta(1,b),u) if u>0 else a
def _inteiro(s): s={**NEUTRO,**s}; return {**s,'maos':[_pronta(i,m) for i,m in enumerate(s['maos'] or MAOS0())],'pes':[p and {**dict(bico=0,gira=(-52,52)[i]),**p} for i,p in enumerate(s['pes'] or PES0())]}
def entre(a,b,u):
    """De uma ação para outra: o corpo sai na frente; mãos e pés vêm um desenho atrás."""
    a,b=_inteiro(a),_inteiro(b); r=vai(a,b,_su(u)); d=_su(u-.33); return {**r,'maos':vai(a['maos'],b['maos'],d),'pes':vai(a['pes'],b['pes'],d)}
def firme(f): return 0. if f<.05 else .18 if f<.18 else 1. if f>.80 else min(f,.66)      # entre um degrau e outro a linha grudaria nela mesma
def _vira(s):
    """O mesmo estado para o outro lado. O símbolo não é espelhado: mudam olhar, pendor, mãos e pés."""
    v=lambda q,ks:q and {**q,'p':(-q['p'][0],*q['p'][1:]),**{k:-q[k] for k in ks if k in q}}; s={**NEUTRO,**s}; x,y=s['olhar']
    r={**s,'olhar':(-x,y),**{k:-s[k] for k in ('gira','pende','vista','x')}}
    for k,ks in (('maos',('ang','gira')),('pes',('gira',))):
        if s[k] is not None: r[k]=[v(q,ks) for q in s[k][::-1]]
    return r
def _nas_costas(s,ang):
    """Quem se afasta: mãos e pés dão a volta com o corpo."""
    s={**NEUTRO,**s}; M=[q and {**q,'p':(q['p'][0],q['p'][1],-q['p'][2]),'gira':q.get('gira',0)+180} for q in s['maos'] or MAOS0()]; P=[p and {**p,'p':(p['p'][0],p['p'][1],-p['p'][2]),'gira':180-p.get('gira',(-52,52)[i])} for i,p in enumerate(s['pes'] or PES0())]
    return {**s,'vista':float(ang),'maos':M,'pes':P}
# a interface do estúdio ----------------------------------------------------------------------------------------------------
_NUM=('fecha','arco','tilt','furo','grosso','ponta','gira','pende','estica','pulo','camera')
OPCOES=(*_NUM,'vira','corpo','maos','pes','mao','reflexo','acessorio','acabamento','mesa','treme')
def _parte(nome,dada,tem,poses=False):
    """Mãos ou pés pedidos no vídeo por cima dos da ação: False ou None = sem; um item None = sem aquele; dict muda só o que diz; nome = só a pose."""
    if dada is None or dada is False: return [None,None]
    if dada is True: return tem
    if not isinstance(dada,(list,tuple)) or len(dada)!=2: raise ValueError(f'cygana: {nome}={dada!r}: use False ou [esquerda, direita]')
    return [None if q is None or q is False else t if q is True else {**(t or (MAOS0 if poses else PES0)()[i]),**(dict(pose=q) if isinstance(q,str) else q)} for i,(q,t) in enumerate(zip(dada,tem))]
def _confere(s):
    for m in s['maos'] or ():
        if m and isinstance(m.get('pose'),str) and m['pose'] not in POSES: raise ValueError(f"cygana: pose de mão {m['pose']!r} não existe; há {tuple(POSES)}")
        if m and m.get('obj') and m['obj'] not in OBJETOS: raise ValueError(f"cygana: objeto {m['obj']!r} não existe; há {tuple(OBJETOS)} (@cygana.na_mao registra outro)")
    for a in _lista(s['acessorio']):
        n=a.get('nome') if isinstance(a,dict) else a
        if n not in ACESSORIOS: raise ValueError(f'cygana: acessório {n!r} não existe; há {tuple(ACESSORIOS)}')
    r=s['reflexo']; r=r[0] if isinstance(r,tuple) else r
    if r and r not in REFLEXOS: raise ValueError(f'cygana: reflexo {r!r} não existe; há {tuple(REFLEXOS)}')
    return s
def estado(vista='frente',acao='parado',t=0.,boca=0,olhar=(0,0),piscar=0,expressao='neutro',objeto=None,espelho=False,**x):
    """O estado que traca() desenha, a partir do que um Ator ou um Close diz."""
    if vista not in ('frente','lado','3q_costas','costas'): raise ValueError(f"cygana: vista={vista!r}: há 'frente', 'lado', '3q_costas' e 'costas' (ela é uma linha: de cima não aparece)")
    def pose(n,q):
        if n not in ACOES: raise ValueError(f'cygana não faz {n!r}: {tuple(ACOES)}')
        return ACOES[n]['f'](max(float(q),0.),vista)
    s=pose(acao,t); a=ACOES[acao]
    if x.get('de') and x.get('mix',1.)<1: s=entre(pose(*x['de']),s,float(x['mix']))
    s={**NEUTRO,**s}; s.update(EXPR[expressao])
    if objeto=='nenhum': s['maos']=[({**_caida(i),**(dict(obj=None))} if m and m.get('obj') else m) for i,m in enumerate(s['maos'] or MAOS0())]
    elif objeto: s['maos']=[(s['maos'] or MAOS0())[0],{**POSTURA['cansado']['maos'][1],'obj':objeto}]
    if x.get('mesa') is False: s['objetos']=()
    if vista=='lado' and not a['perfil']: s['vista']=24.; s['pes']=[p and {**p,'gira':78,'p':(p['p'][0]*.8,*p['p'][1:])} for p in s['pes'] or PES0()] if not s['objetos'] else s['pes']; s['olhar']=s['olhar'] if s['olhar'][0] else (.45,s['olhar'][1])
    if vista in ('costas','3q_costas'): s=_nas_costas(s,180 if vista=='costas' else 152)
    # o que o vídeo escreveu manda na ação; posições contadas com ela voltada para a direita
    s.update({k:x[k] for k in _NUM if x.get(k) is not None}); 
    if 'corpo' in x: s['corpo']=bool(x['corpo'])
    if x.get('reflexo') is not None: s['reflexo']=x['reflexo'] or None
    if 'acessorio' in x: s['acessorio']=x['acessorio'] or ()
    if x.get('maos',True) is not True: s['maos']=_parte('maos',x['maos'],s['maos'] or MAOS0(),True)
    if x.get('pes',True) is not True: s['pes']=_parte('pes',x['pes'],s['pes'] or PES0())
    if a['vira'] and (vista in ('lado','3q_costas') or a['perfil'])!=bool(espelho): s=_vira(s)
    if x.get('vira'): s['vista']+=float(x['vira'])
    ox,oy=olhar; s['olhar']=(float(ox),-float(oy)) if (ox,oy)!=(0,0) else s['olhar']      # como nas pessoas: x positivo é a direita da tela, y positivo é para baixo
    dy,da=FALA[int(boca)]; s['pulo']+=dy; s['arco']+=da
    if x.get('treme'): k=_treme(max(t,1e-3))*float(x['treme']); s['olhar']=(s['olhar'][0]+.06*k,s['olhar'][1]); s['ponta']+=2*k
    s['fecha']=max(s['fecha'],(0.,.5,1.)[2 if piscar is True else int(piscar)]); s['fecha']=firme(s['fecha']); s['gira']=round(s['gira']/1.5)*1.5 if s['gira']%1 else s['gira']
    return _confere(s)
def _corta(d,folga=0):
    """Só a parte desenhada; âncora, mãos e caixa andam junto."""
    l,c=np.nonzero(d['m']); 
    if not l.size: return dict(d,img=d['img'][:1,:1],m=d['m'][:1,:1],caixa=None)
    y0,y1,x0,x1=l.min(),l.max()+1,c.min(),c.max()+1; leva=lambda p:p and (p[0]-x0,p[1]-y0); q=d['caixa']; im=np.pad(d['img'][y0:y1,x0:x1],((0,folga),(0,0),(0,0))); m=np.pad(d['m'][y0:y1,x0:x1],((0,folga),(0,0))); im[~m]=0
    return dict(img=im,m=m,ancora=leva(d['ancora']),maos={k:leva(v) for k,v in d['maos'].items()},caixa=q and tuple(map(float,(q[0]-x0,q[1]-y0,q[2]-x0,q[3]-y0))))
def corpo(vista,acao,t,boca,olhar,piscar,expressao,objeto,escala,espelho,x): return {**_corta(traca(x.get('acabamento') or ACABAMENTO,estado(vista,acao,t,boca,olhar,piscar,expressao,objeto,espelho,**x),escala,(190,160),24)),'cabeca':None}
PERTO=2.2; PESCOCO=62      # escala do close e quantos pixels abaixo do meio do símbolo fica o (x, y) do Close: o mesmo lugar em que as pessoas têm o rosto
def close(vista='frente',boca=0,olhar=(0,0),piscar=0,expressao='neutro',cabeca=(0,0),t=0.,espelho=False,giro=0,perto=1.,mao=None,acao=None,**x):
    """O olho de perto: o mesmo desenho, em escala maior. Sem `acao` nem `mao`, só o corpo; `mao` = pose, dict ou lista de dois; `acao` traz as mãos dela, e pes=True os pés."""
    e=round(PERTO*float(perto)*40)/40; maos=x.pop('maos',None); pes=x.pop('pes',False)
    if mao is not None and mao is not False: L=list(mao) if isinstance(mao,(list,tuple)) else [None,mao]; maos=[q and {**dict(p=((-1,1)[i]*27,A-35,14),ang=(-8,8)[i],gira=(10,-10)[i],pose='aberta'),**(dict(pose=q) if isinstance(q,str) else q)} for i,q in enumerate(L)]
    elif maos is None: maos=True if acao else False
    s=estado(vista,acao or 'parado',t,boca,olhar,piscar,expressao,x.pop('objeto',None),espelho,maos=maos,pes=pes,**x); s['gira']+=giro
    d=_corta(traca(x.get('acabamento') or ACABAMENTO,s,e,(190,160),24),1); ax,ay=d['ancora']; r=9*e; q=d['caixa']
    return dict(img=d['img'],m=d['m'],ancora=(ax-cabeca[0],round(ay-ALTURA*PORTE*e)+PESCOCO-cabeca[1]),maos=tuple((c-r,l-r,c+r,l+r) for c,l in filter(None,d['maos'].values())),rosto=q or (0,0,d['m'].shape[1],d['m'].shape[0]))
registra_proprio('cygana',corpo=corpo,close=close,acoes={k:dict(dur=v['dur'],repete=v['repete']) for k,v in ACOES.items()},passo={k:round(v['passo'],4) for k,v in ACOES.items() if v['passo']},corre=1.,passagem=True,escalas=(.5,6.),opcoes=OPCOES)
