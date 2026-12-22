"""Transições, efeitos e letreiros em pixels, por cima da cena. Tudo na grade 180x320, com cor chapada e sorteio fixo (acaso): o mesmo
desenho sempre sai igual. Para criar um efeito: def nome(img, t, d, pt, info, **k) -> img e EFEITOS['nome']=nome, onde t é o segundo
desde o começo, d a duração, pt = (col, lin, profundidade) do ponto `em` e info traz cam, prof (profundidade por pixel) e fora (céu)."""
import numpy as np, fonte, logo
from motor import W,H,acaso,acaso_v,hexs,CORTES,desenho
YY,XX=np.mgrid[0:H,0:W]
def C(h): return hexs(h)[0]
PRETO,CREME=C('#111219'),C('#F3ECD6')
def cola(img,i,m,x0,y0,z=None,info=None):
    """Cola o desenho (i, m) com o canto em (x0, y0). Com z e info, só onde nada está na frente."""
    h,w=m.shape; a,b,c,d=max(y0,0),min(y0+h,H),max(x0,0),min(x0+w,W)
    if a>=b or c>=d: return img
    k=m[a-y0:b-y0,c-x0:d-x0]
    if z and info and info.get('prof') is not None: k=k&(info['prof'][a:b,c:d]>z-.05)
    img[a:b,c:d][k]=(i[a-y0:b-y0,c-x0:d-x0][k] if isinstance(i,np.ndarray) and i.ndim==3 else i); return img
def pontos(img,x,y,cor,z=None,info=None,tam=1):
    x=np.floor(np.atleast_1d(x)).astype(int); y=np.floor(np.atleast_1d(y)).astype(int)
    for dx in range(tam):
        for dy in range(tam):
            a,b=x+dx,y+dy; k=(a>=0)&(a<W)&(b>=0)&(b<H)
            if z and info and info.get('prof') is not None: k[k]=info['prof'][b[k],a[k]]>z-.05
            img[b[k],a[k]]=cor if np.ndim(cor)==1 else np.asarray(cor)[k]
    return img
def reta(img,x0,y0,x1,y1,cor,**k): n=int(max(abs(x1-x0),abs(y1-y0)))+1; u=np.linspace(0,1,n+1); return pontos(img,x0+(x1-x0)*u,y0+(y1-y0)*u,cor,**k)
def simplifica(img,n=1):
    """Fundo de close: some a miudeza (cor mais comum em volta) e escurece em degrau, sem mudar o tamanho do pixel."""
    k=(np.round(img*255).astype(np.int64)@np.array([65536,256,1])); P=np.pad(k,2,'edge'); v=np.stack([P[2+dy:H+2+dy,2+dx:W+2+dx] for dy in (-2,-1,0,1,2) for dx in (-2,-1,0,1,2) if abs(dx)+abs(dy)<3],-1)
    v.sort(-1); q=np.zeros(v.shape,np.int8); q[...,0]=1
    for i in range(1,v.shape[-1]): q[...,i]=np.where(v[...,i]==v[...,i-1],q[...,i-1]+1,1)
    f=np.take_along_axis(v,q.argmax(-1)[...,None],-1)[...,0]; o=np.stack([f>>16&255,f>>8&255,f&255],-1)/255.; return (o*np.array([.68,.66,.74]) if n==1 else o*np.array([.40,.38,.46])).astype(np.float32)

# transições: f(A, B, u, cor, n, **k); u vai de 0 a 1 e o corte de verdade cai em 0,5 -------------------------------------
def t_corte(A,B,u,cor,n,**k): return A if u<.5 else B
def t_chicote(A,B,u,cor,n,dir=1,**k):
    """A câmera chicoteia para o lado: as duas cenas correm juntas e viram riscos."""
    e=4*u**3 if u<.5 else 1-(2-2*u)**3/2; v=(12*u*u if u<.5 else 3*(2-2*u)**2)/3; fita=np.concatenate([A,B] if dir>0 else [B,A],1); x=int(round((e if dir>0 else 1-e)*W)); L=max(1,int(v*46))
    c=np.arange(W)[None]+x; j=(acaso_v(np.arange(H)//2,7)*L).astype(int)[:,None]; c=(c+j)//L*L-j+L//2; return fita[np.arange(H)[:,None],np.clip(c,0,2*W-1)]
def t_iris(A,B,u,cor,n,em=(90,150),fundo=PRETO,**k):
    v=1-2*u if u<.5 else 2*u-1; r=v**1.3*np.hypot(max(em[0],W-em[0]),max(em[1],H-em[1])); d=np.hypot(XX-em[0],YY-em[1]); o=(A if u<.5 else B).copy(); o[d>=r]=fundo; o[(d>=r)&(d<r+3)]=cor if r>0 else fundo; return o
def t_porta(A,B,u,cor,n,**k):
    v=min(1,2.3*u) if u<.5 else min(1,2.3*(1-u)); w=int(round((1-(1-v)**2)*W/2)); o=(A if u<.5 else B).copy(); esc=cor*.62
    for m,b in ((XX<w,w-1),(XX>=W-w,W-w)): o[m]=cor; o[m&(np.abs(XX-b)<2)]=esc; o[m&(np.abs(np.abs(XX-b)-9)<1)]=esc
    if w>4: o[(np.abs(YY-160)<9)&((np.abs(XX-(w-6))<2)|(np.abs(XX-(W-w+5))<2))]=CREME
    return o
def t_blocos(A,B,u,cor,n,lado=15,semente=1,**k):
    b=acaso_v(XX//lado,YY//lado,semente)*.55+((XX//lado)/(W/lado)*.5+(YY//lado)/(H/lado)*.5)*.45; o=A.copy(); q=b*.86+.02; k_=u>q; o[k_]=B[k_]; f=k_&(u<q+.12); o[f]=cor; f2=f&((XX%lado==0)|(YY%lado==0)); o[f2]=cor*.7; return o
def t_linha(A,B,u,cor,n,larg=5,**k):
    """A linha da marca varre a tela na diagonal e revela a cena nova."""
    e=u*u*(3-2*u); p=XX+(YY-H/2)*.35; x=-W*.35-larg+(W*1.7+2*larg)*e; o=np.where((p<x)[...,None],B,A); o[np.abs(p-x)<larg]=cor; o[(np.abs(p-x)>=larg)&(np.abs(p-x)<larg+1)]=CREME; return o
def t_empurra(A,B,u,cor,n,dir='cima',**k):
    e=u*u*(3-2*u); d=int(round(e*(H if dir in('cima','baixo') else W))); 
    if dir=='cima': return np.concatenate([A,B],0)[d:d+H]
    if dir=='baixo': return np.concatenate([B,A],0)[H-d:2*H-d]
    return np.concatenate([A,B],1)[:,d:d+W] if dir=='esquerda' else np.concatenate([B,A],1)[:,W-d:2*W-d]
def t_escurece(A,B,u,cor,n,**k): v=abs(2*u-1); return (A if u<.5 else B)*(np.ceil(v*4)/4)
def t_clarao(A,B,u,cor,n,**k): v=1-abs(2*u-1); o=(A if u<.5 else B); return o+(CREME-o)*(np.round(v*4)/4)
TRANSICOES=dict(corte=t_corte,chicote=t_chicote,iris=t_iris,porta=t_porta,blocos=t_blocos,linha=t_linha,empurra=t_empurra,escurece=t_escurece,clarao=t_clarao)

# efeitos ---------------------------------------------------------------------------------------------------------
def e_chuva(img,t,d,pt,info,forca=1.,vento=.18,so_fora=False,cor='#A9B4B8',longe=None):
    """Três camadas de riscos. so_fora=True chove só no céu visto pela janela; longe=z chove só além de z metros."""
    m=np.ones((H,W),bool)
    if so_fora and info.get('fora') is not None: m=info['fora']
    if longe and info.get('prof') is not None: m=info['prof']>longe
    c=C(cor); o=img
    for cam,(n,comp,vel,al) in enumerate(((70,4,330,.35),(46,7,470,.55),(20,12,640,.8))):
        i=np.arange(int(n*forca)); x=acaso_v(i,cam,3)*(W+60); y=(acaso_v(i,cam,5)*(H+40)+vel*t)%(H+40)-20
        for k in range(comp): a=np.floor(x-(y+k)*vento).astype(int)%W; b=np.floor(y+k).astype(int); q=(b>=0)&(b<H); q[q]=m[b[q],a[q]]; o[b[q],a[q]]=o[b[q],a[q]]*(1-al)+c*al
    return o
def e_respingo(img,t,d,pt,info,y0=210,y1=318,n=26,cor='#D3DAD8'):
    """Gotas batendo no chão entre as linhas y0 e y1 da tela."""
    k=int(t*12); i=np.arange(n); f=(k+(acaso_v(i,1)*4).astype(int))//4; q=(k+(acaso_v(i,1)*4).astype(int))%4; x=acaso_v(i,f,2)*W; y=y0+acaso_v(i,f,4)*(y1-y0); c=C(cor)
    for a,b in (((-1,0),1),((1,0),1),((0,-1),0),((-2,-1),2),((2,-1),2)): m=q==b; pontos(img,x[m]+a[0],y[m]+a[1],c)
    return img
def _bola(img,x,y,r,cores,z,info):
    if r<.6: return
    d=np.hypot(XX-x,YY-y); m=d<r
    if z and info.get('prof') is not None: m&=info['prof']>z-.05
    luz=(-(XX-x)*.6-(YY-y)*.8)/max(r,1); img[m]=cores[1]; img[m&(luz>.35)]=cores[2]; img[m&(luz<-.45)]=cores[0]
def e_fumaca(img,t,d,pt,info,n=9,larg=8,sobe=34,r=5,cores=('#5F575A','#8F8783','#C2B89E')):
    c=[C(q) for q in cores]; V=1.3
    for i in range(n):
        u=((t/V)+i/n)%1
        if t<V and u>t/V: continue
        _bola(img,pt[0]+(acaso('f',i)*2-1)*larg*(.4+u)+np.sin(t*3+i)*1.5,pt[1]-u*sobe,r*(.5+.9*u)*(1-u**3),c,pt[2],info)
    return img
def e_poeira(img,t,d,pt,info,n=8,cores=('#6E6470','#9A9189','#CEC3B2'),forca=1.):
    """Baforada no chão: passo pesado, freada, coisa caindo."""
    u=min(t/.55,1); c=[C(q) for q in cores]
    if u<1:
        for i in range(n): a=(i/(n-1)*2-1); _bola(img,pt[0]+a*(4+16*u**.6)*forca,pt[1]-2-abs(np.cos(a*1.5))*7*u*forca,(3.6*(1-u)+.4)*(1.1-abs(a)*.4)*forca,c,pt[2]-.3,info)
    return img
def e_particulas(img,t,d,pt,info,n=26,cor='#F0CC88',x0=0,y0=40,x1=180,y1=260):
    """Poeirinha boiando na luz."""
    i=np.arange(n); x=x0+(acaso_v(i,1)*(x1-x0)+t*(2+4*acaso_v(i,2))+np.sin(t*.8+i)*3)%(x1-x0); y=y0+(acaso_v(i,3)*(y1-y0)-t*(1+3*acaso_v(i,4)))%(y1-y0); m=np.sin(t*2+i*1.7)>-.3; return pontos(img,x[m],y[m],C(cor))
def e_faisca(img,t,d,pt,info,n=14,forca=1.,cores=('#FFF8E2','#F8CF72','#C9493A'),repete=.45):
    k=int(t/repete); u=(t/repete)%1
    for i in range(n): a=acaso('s',k,i)*2*np.pi; v=(10+24*acaso('v',k,i))*forca; x=pt[0]+np.cos(a)*v*u; y=pt[1]+np.sin(a)*v*u*.8+22*u*u*forca; c=C(cores[min(2,int(u*3))]); pontos(img,[x,x-np.cos(a)],[y,y-np.sin(a)],c,z=pt[2]-.3 if pt[2] else None,info=info) if acaso('q',k,i)>u*.8 else None
    if u<.25: reta(img,pt[0]-4,pt[1],pt[0]+4,pt[1],C(cores[0])); reta(img,pt[0],pt[1]-4,pt[0],pt[1]+4,C(cores[0]))
    return img
def e_linhas(img,t,d,pt,info,n=30,livre=62,cor='#F3ECD6',lado=False):
    """Linhas de velocidade: para o centro (susto, zoom) ou, com lado=True, correndo na horizontal."""
    k=int(t*12); c=C(cor); x0,y0=(pt[0],pt[1]) if pt else (90,140)
    for i in range(n):
        if lado: y=acaso('l',k,i)*H; x=acaso('x',k,i)*W; reta(img,x,y,x+18+30*acaso('c',k,i),y,c)
        else: a=(i+acaso('a',k,i))/n*2*np.pi; r=livre*(1+.5*acaso('r',k,i)); q=190; reta(img,x0+np.cos(a)*r,y0+np.sin(a)*r*1.5,x0+np.cos(a)*q,y0+np.sin(a)*q*1.5,c)
    return img
def _sinal(texto,cor_,borda='#F3ECD6'):
    m=fonte.escreve(texto,'g'); l=np.where(m.any(1))[0]; m=m[l[0]:l[-1]+1]; k=fonte.contorna(m); return m,k
SINAIS={'!':'.aaaa.\naaaaaa\naaaaaa\naaaaaa\naaaaaa\n.aaaa.\n.aaaa.\n.aaaa.\n..aa..\n......\n.aaaa.\n.aaaa.\n.aaaa.','?':'.aaaaaa.\naaaaaaaa\naaa..aaa\naa...aaa\n....aaaa\n...aaaa.\n...aaa..\n...aaa..\n........\n...aaa..\n...aaa..\n...aaa..'}
def e_exclama(img,t,d,pt,info,texto='!',cor='#C9303A',dy=-7):
    """Sinal que pula em cima da cabeça: '!', '?', '!?' ou qualquer texto curto."""
    if all(c in SINAIS for c in texto):
        M=[np.array([[c=='a' for c in l] for l in SINAIS[q].split('\n')]) for q in texto]; h=max(map(len,M)); m=np.concatenate([np.pad(q,((h-len(q),0),(0,1))) for q in M],1); k=fonte.contorna(m)
    else: m,k=_sinal(texto,cor)
    s=int(round(5*np.exp(-t*7)*abs(np.cos(t*20)))) if t>.1 else 8; x0=int(round(pt[0]-m.shape[1]/2)); y0=int(round(pt[1]+dy-m.shape[0]))-s; b=fonte.contorna(k); cola(img,PRETO,b,x0-2,y0-2); cola(img,CREME,k,x0-1,y0-1); return cola(img,C(cor),m,x0,y0)
ESTRELA='..a..\n..a..\naabaa\n..a..\n..a..'; ESTP='.a.\naba\n.a.'
def e_brilho(img,t,d,pt,info,n=4,raio=12,cor='#FDEFC6'):
    for i in range(n):
        k=int(t*3+i*.7); u=(t*3+i*.7)%1; x=pt[0]+(acaso('bx',i,k)*2-1)*raio; y=pt[1]+(acaso('by',i,k)*2-1)*raio
        for l in (ESTP if u<.25 or u>.7 else ESTRELA,): L=l.split('\n'); h=len(L)//2; [pontos(img,x+a-h,y+b-h,C(cor)) for b,q in enumerate(L) for a,c in enumerate(q) if c!='.']
    return img
CORACAO='.aa.aa.\nabaaaaa\naaaaaaa\n.aaaaa.\n..aaa..\n...a...'
def _sobem(img,t,pt,des,cores,n,raio,vel):
    for i in range(n):
        a=t-i*.28
        if a<0 or a>1.4: continue
        x=pt[0]+(acaso('h',i)*2-1)*raio+np.sin(a*5+i)*2; y=pt[1]-a*vel
        for b,l in enumerate(des.split('\n')): [pontos(img,x+c-3,y+b-3,C(cores[ch])) for c,ch in enumerate(l) if ch!='.']
    return img
def e_coracao(img,t,d,pt,info,n=5,raio=10,vel=22): return _sobem(img,t%2.6,pt,CORACAO,{'a':'#DA4A61','b':'#F6A9A2'},n,raio,vel)
def e_nota(img,t,d,pt,info,n=4,raio=12,vel=18): return _sobem(img,t%2.2,pt,'..aaa\n..a.a\n..a.a\naaa.a\naa.aa\n...aa',{'a':'#F3ECD6'},n,raio,vel)
def e_zzz(img,t,d,pt,info): 
    for i in range(3): u=(t*.6+i/3)%1; m=fonte.escreve('z' if u<.5 else 'Z'); cola(img,CREME,m,int(pt[0]+4+u*14),int(pt[1]-10-u*26))
    return img
def e_gota(img,t,d,pt,info,lado=1):
    u=(t*1.6)%1; x=pt[0]+lado*11; y=pt[1]+6+u*12
    for b,l in enumerate('.a.\n.a.\naba\naba\n.a.'.split('\n')): [pontos(img,x+c,y+b,C({'a':'#94B2BE','b':'#DCE8E0'}[ch])) for c,ch in enumerate(l) if ch!='.']
    return img
def e_confete(img,t,d,pt,info,n=90,cores=('#DA4A61','#F3ECD6','#E6A53A','#6189A6','#5E744A')):
    for i in range(n):
        v=60+90*acaso('v',i); x=int(acaso('x',i)*W+np.sin(t*4+i)*4); y=int(-10-acaso('y',i)*90+v*t); w,h=((3,1),(2,2),(1,3),(2,2))[int(t*8+i)%4]; cola(img,C(cores[i%len(cores)]),np.ones((h,w),bool),x,y)
    return img
def e_feixe(img,t,d,pt,info,para=None,abre=16,cor='#FDEFC6',forca=.22):
    """Facho visível de lanterna, de `em` até para=(col, lin), em dois degraus. A luz no chão é o foco do Plano (focos=)."""
    a=np.arctan2(para[1]-pt[1],para[0]-pt[0]); an=np.degrees(np.abs(np.angle(np.exp(1j*(np.arctan2(YY-pt[1],XX-pt[0])-a))))); r=np.hypot(XX-pt[0],YY-pt[1]); L=np.hypot(para[0]-pt[0],para[1]-pt[1])
    for g,f in ((abre,.5),(abre*.55,.5)): m=(an<g)&(r<L)&(r>2); img[m]=img[m]+(C(cor)-img[m])*forca*f*np.where(r[m]<L*.6,1.,.6)[:,None]
    return img
def e_tremor(img,t,d,pt,info,px=2): k=int(t*12); f=1-t/max(d,.1); return np.roll(img,(int(round((acaso('a',k)*2-1)*px*f)),int(round((acaso('b',k)*2-1)*px*f))),(0,1))
def e_clarao(img,t,d,pt,info,cor='#FFF8E2',forca=1.): v=np.ceil(max(0,1-t/max(d,.05))*4)/4*forca; return img+(C(cor)-img)*v
def e_escuro(img,t,d,pt,info,r=70,cor='#0B0B12'): x,y=(pt[0],pt[1]) if pt else (90,150); q=np.hypot(XX-x,(YY-y)*.8); o=img; c=C(cor); o[q>r]=o[q>r]*.45+c*.55; o[q>r*1.35]=o[q>r*1.35]*.4+c*.6; return o
def e_onda(img,t,d,pt,info,cor='#5ED07E',n=3):
    """Arcos de sinal saindo do ponto."""
    q=np.hypot(XX-pt[0],YY-pt[1]); a=np.degrees(np.arctan2(pt[1]-YY,XX-pt[0]))
    for i in range(1+int(t*5)%(n+1)): img[(np.abs(q-4-i*4)<.75)&(np.abs(a-90)<48)]=C(cor)
    return img
def e_sinal(img,t,d,pt,info,v=0,dy=-6,cor='#5ED07E',sem='#5C5B60'):
    """Barrinhas de sinal: v = quantas acesas (0 a 4); 0 mostra um x vermelho."""
    v=int(round(v)); x0=int(round(pt[0]))-8; y0=int(round(pt[1]+dy)); m=np.ones((13,18),bool); m[[0,0,-1,-1],[0,-1,0,-1]]=False; cola(img,PRETO,m,x0-1,y0-12)
    for i in range(4): h=3+i*2; cola(img,C(cor if i<v else sem),np.ones((h,3),bool),x0+1+i*4,y0-1-h)
    if v==0:
        for k in range(5): pontos(img,[x0+1+k,x0+5-k],[y0-10+k,y0-10+k],C('#DE7A55'))
    return img
EFEITOS=dict(chuva=e_chuva,respingo=e_respingo,fumaca=e_fumaca,poeira=e_poeira,particulas=e_particulas,faisca=e_faisca,linhas=e_linhas,exclama=e_exclama,brilho=e_brilho,coracao=e_coracao,nota=e_nota,zzz=e_zzz,gota=e_gota,confete=e_confete,feixe=e_feixe,tremor=e_tremor,clarao=e_clarao,escuro=e_escuro,onda=e_onda,sinal=e_sinal)

# molduras e tela dividida ------------------------------------------------------------------------------------------
def lembranca(img,t):
    """Quadro de lembrança: borda clara de blocos com canto redondo e cor puxada para o quente."""
    o=np.clip(img*np.array([1.06,.98,.86])+np.array([.05,.03,.02]),0,1); b=np.minimum(np.minimum(XX,W-1-XX),np.minimum(YY,H-1-YY)); s=(acaso_v(XX//4,YY//4,int(t*4))*4).astype(int); q=np.minimum(XX,W-1-XX)+np.minimum(YY,H-1-YY)
    k=(b<5+(s>1)*4)|(q<18+(s>2)*4); o[k]=C('#F7F0D8'); o[(b<9+(s>2)*4)&~k]=C('#E8DDBC'); return o.astype(np.float32)
def cinema(img,t,h=34): img=img.copy(); img[:h]=PRETO; img[-h:]=PRETO; return img
MOLDURAS=dict(lembranca=lembranca,cinema=cinema)
def janelas(n,tipo,centros):
    """Por quadro da tela dividida: (dx, dy, a, b) = quanto a cena corre para a esquerda e para cima, e a faixa que ela ocupa (colunas, ou linhas em 'h')."""
    r=[]
    for i in range(n):
        if tipo=='h': a,b=H*i//n,H*(i+1)//n; c=centros[i] if centros[i]!=90 else 150; r.append((0,int(np.clip(c-(b-a)/2,0,H-(b-a)))-a,a,b))
        else: a,b=W*i/n,W*(i+1)/n; k=12 if tipo=='diag' else 0; r.append((int(round(np.clip(centros[i],(b-a)/2-k,W-(b-a)/2+k)-(a+b)/2)),0,a,b))
    return r
def divide(Q,tipo,centros,cor,t,d,entra=.25):
    """Junta 2 ou 3 cenas. 'v' = lado a lado (cada uma mostra a faixa em volta do seu `centro`, coluna 0..180), 'h' = uma em cima da outra
    (centro = linha), 'diag' = lado a lado com o corte inclinado. A divisória entra correndo no começo."""
    n=len(Q); J=janelas(n,tipo,centros); e=1-(1-min(1,t/entra))**2; o=np.empty((H,W,3),np.float32)
    if tipo=='h':
        for q,(_,y0,a,b) in zip(Q,J): o[a:b]=q[y0+a:y0+b]
        for i in range(1,n): y=H*i//n; m=(np.abs(YY-y)<2)&(XX<W*e); o[m]=cor; o[(np.abs(YY-y)==2)&(XX<W*e)]=CREME
        return o
    inc=(YY-H/2)*(.16 if tipo=='diag' else 0)
    for i,(q,(x0,_,a,b)) in enumerate(zip(Q,J)): m=(XX+inc>=a if i else True)&(XX+inc<b if i<n-1 else True); o=np.where(np.broadcast_to(m,(H,W))[...,None],np.take(q,np.clip(np.arange(W)+x0,0,W-1),1),o)
    for i in range(1,n): p=XX+inc-W*i/n; m=(np.abs(p)<2)&(YY<H*e); o[m]=cor; o[(np.abs(p)>=2)&(np.abs(p)<3)&(YY<H*e)]=CREME
    return o

# letra na tela -----------------------------------------------------------------------------------------------------
def placa(img,x0,y0,x1,y1,cor,borda=None):
    m=(XX>=x0)&(XX<x1)&(YY>=y0)&(YY<y1); canto=((XX==x0)|(XX==x1-1))&((YY==y0)|(YY==y1-1)); m&=~canto; img[m]=cor
    if borda is not None: img[m&((XX==x0)|(XX==x1-1)|(YY==y0)|(YY==y1-1))]=borda
def legenda(img,linhas,marca,xc,y,E,nome=None):
    """Placa escura com até 2 linhas; a palavra atual fica num bloco da cor da marca. y = linha da tela onde começa a primeira
    maiúscula (188 = y 1128 de 1920). Devolve o retângulo (x0, y0, x1, y1)."""
    L=[[fonte.escreve(p) for p in l] for l in linhas]; w=[sum(m.shape[1] for m in l)+5*(len(l)-1) for l in L]; w0=max(w); n=len(L); x0=xc-w0//2-5; x0=int(np.clip(x0,10,146-w0-10)) if w0<=126 else 10; x1=x0+w0+10; y0=y-4; y1=y+7+(n-1)*12+5
    placa(img,x0,y0,x1,y1,E['placa'])
    if nome: m=fonte.escreve(nome); placa(img,x0,y0-11,x0+m.shape[1]+8,y0,E['bloco']); cola(img,E['sobre'],m,x0+4,y0-12)
    for j,(l,q) in enumerate(zip(L,marca)):
        x=x0+5+(w0-w[j])//2; yy=y+j*12
        for m,at in zip(l,q):
            if at: placa(img,x-2,yy-2,x+m.shape[1]+2,yy+9,E['bloco'])
            cola(img,E['sobre'] if at else E['letra'],m,x,yy-fonte.TOPO); x+=m.shape[1]+5
    return x0,y0,x1,y1
def texto(img,s,x,y,tam='g',cor=CREME,fundo=None,t=9.,entra='letras',negrito=False,larg=150,contorno=True):
    """Título centrado em (x, y). entra: 'letras' (aparece letra a letra), 'cai', 'corta'. Maiúscula com acento ganha folga em cima."""
    P=s.split(); L=[' '.join(P[i] for i in l) for l in fonte.quebra(s,larg,tam,negrito)] if '|' not in s else s.split('|'); g=tam=='g'; passo=20 if g else 11; ac=[any(c in 'ÁÀÂÃÉÊÍÓÔÕÚÜ' for c in l) for l in L]; desce=np.cumsum([0]+[(6 if g else 3)*k for k in ac[1:]]); sobe=4 if g and ac[0] else 0; h=passo*len(L)+int(desce[-1]); tot=sum(map(len,L)); mostra=tot if entra!='letras' else int(t*28)+1; dy=0 if entra!='cai' else -int(round(40*max(0,1-t*5)**2)); M=[fonte.escreve(l,tam,negrito) for l in L]
    if fundo is not None: w=max(m.shape[1] for m in M); placa(img,int(x-w/2)-6,int(y-h/2)-4-sobe+dy,int(x+w/2)+6,int(y+h/2)+4+dy,fundo)
    for j,(l,m) in enumerate(zip(L,M)):
        x0=int(round(x-m.shape[1]/2)); y0=int(round(y-h/2+j*passo+desce[j]-(6 if tam=='g' else 2)))+dy; n=max(0,min(len(l),mostra)); mostra-=len(l)
        if n<=0: continue
        k=m if n==len(l) else np.pad(q:=fonte.escreve(l[:n],tam,negrito),((0,0),(0,m.shape[1]-q.shape[1])))
        if fundo is None and contorno: cola(img,PRETO,fonte.contorna(k),x0-1,y0-1); cola(img,PRETO,k,x0+1,y0+2)
        cola(img,cor,k,x0,y0)
    return img
def balao(img,s,pt,t,falta=9.,dx=0,dy=-8,tipo='fala',larg=92):
    """Balão claro com contorno escuro e rabicho até o ponto. tipo 'fala', 'pensa' (bolinhas) ou 'grito' (pontas)."""
    if pt is None: return img
    L=[' '.join(s.split()[i] for i in l) for l in fonte.quebra(s,larg)]; M=[fonte.escreve(l) for l in L]; w=max(m.shape[1] for m in M)+12; h=len(L)*11+9; e=min(1,(t+1/24)/.17); w1,h1=max(8,int(w*e)),max(8,int(h*e)); X=int(np.clip(pt[0]+dx,w/2+4,W-w/2-4)); Y=int(np.clip(pt[1]+dy-h/2-5,h/2+4,H-h/2-10)); x0,y0,x1,y1=X-w1//2,Y-h1//2,X-w1//2+w1,Y-h1//2+h1; claro=C('#F6F0E0')
    def forma(f):
        a=np.maximum(np.maximum(x0-XX,XX-x1+1),0); b=np.maximum(np.maximum(y0-YY,YY-y1+1),0); r=5; qx=np.maximum(np.maximum(x0+r-XX,XX-(x1-1-r)),0); qy=np.maximum(np.maximum(y0+r-YY,YY-(y1-1-r)),0); m=np.hypot(qx,qy)<=r+.3+f
        if tipo=='grito': m=(np.maximum(a,b)<=f+2*((XX+YY)%6<3))
        return m
    borda=forma(1); dentro=forma(0); px=int(np.clip(pt[0],x0+8,x1-9)); alvo=(int(pt[0]),int(pt[1]-2))
    if tipo=='pensa':
        for u,r in ((.35,2.4),(.8,1.5)): d=np.hypot(XX-(px+(alvo[0]-px)*u),YY-(y1+(alvo[1]-y1)*u)); borda|=d<r+1; dentro|=d<r
    elif e>=1 and alvo[1]>y1:
        u=np.clip((YY-y1+1)/max(alvo[1]-y1+1,1),0,1); k=(YY>=y1-2)&(YY<=alvo[1]); c=px+(alvo[0]-px)*u; borda|=k&(np.abs(XX-c)<4.2*(1-u)+1); dentro|=k&(YY<alvo[1])&(np.abs(XX-c)<4.2*(1-u))
    img[borda]=PRETO; img[dentro]=claro
    if e>=1:
        for j,m in enumerate(M): cola(img,PRETO,m,X-m.shape[1]//2,y0+5+j*11-fonte.TOPO+1)
    return img
def nome_escrito(nome,larg=164):
    """Máscara com o nome do canal na maior letra que couber, em até 3 linhas."""
    for tam,neg,linhas in (('g',True,3),('g',False,3),('p',True,9)):
        L=fonte.quebra(nome,larg,tam,neg); P=nome.split(); M=[fonte.escreve(' '.join(P[i] for i in l),tam,neg) for l in L]; passo=24 if tam=='g' else 13
        if len(M)<=linhas and max(m.shape[1] for m in M)<=larg: break
    w=max(m.shape[1] for m in M); o=np.zeros((passo*(len(M)-1)+M[0].shape[0],w),bool)
    for j,m in enumerate(M): x=(w-m.shape[1])//2; o[j*passo:j*passo+m.shape[0],x:x+m.shape[1]]|=m
    return o
def logotipo(marca,cor,t=9.,larg=None,nome=None):
    """(img, m) do logotipo oficial em pixels, montado linha a linha nos primeiros 0,5 s. Quem não tem vetor no repositório sai com o nome escrito."""
    if logo.tem(marca): m=logo.completo(marca,larg or dict(pixel=124,atomx=112,shiva=120,irisac=100).get(marca,112))
    elif nome or marca!='lotus': m=nome_escrito(nome or marca.upper())
    else: a,b=fonte.escreve('LOTUS','g',True),fonte.escreve('SQUAD','g'); w=max(a.shape[1],b.shape[1]); m=np.zeros((42,w),bool); m[:24,(w-a.shape[1])//2:(w-a.shape[1])//2+a.shape[1]]=a; m[18:42,(w-b.shape[1])//2:(w-b.shape[1])//2+b.shape[1]]|=b
    v=min(1,(t+.08)/.45); m=m&((np.arange(m.shape[0])[:,None]*7+np.arange(m.shape[1])[None])/(m.shape[0]*7+m.shape[1])<=v); return np.zeros((*m.shape,3),np.float32)+C(cor),m
