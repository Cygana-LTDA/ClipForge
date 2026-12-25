"""Transições, efeitos e letreiros em pixels, por cima da cena. Tudo na grade da tela (motor/formato.py), com cor chapada e sorteio fixo (acaso): o mesmo
desenho sempre sai igual. Para criar um efeito: def nome(img, t, d, pt, info, **k) -> img e EFEITOS['nome']=nome, onde t é o segundo
desde o começo, d a duração, pt = (col, lin, profundidade) do ponto `em` e info traz cam, prof (profundidade por pixel) e fora (céu)."""
import numpy as np, fonte, logo, formato
from types import SimpleNamespace
from motor import W,H,acaso,acaso_v,hexs,CORTES,desenho,dobra
YY,XX=np.mgrid[0:H,0:W]
TRANSICOES,EFEITOS,MOLDURAS={},{},{}      # nome -> função; cada arquivo de acervo/efeitos põe os seus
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
def simplifica(img,n=1,inteiro=None):
    """Fundo de close: some a miudeza (cor mais comum em volta) e escurece em degrau, sem mudar o tamanho do pixel.
    inteiro = máscara do que só escurece, sem perder os fios (o lustre, que sem eles vira pedaços soltos)."""
    k=(np.round(img*255).astype(np.int64)@np.array([65536,256,1])); P=np.pad(k,2,'edge'); v=np.stack([P[2+dy:H+2+dy,2+dx:W+2+dx] for dy in (-2,-1,0,1,2) for dx in (-2,-1,0,1,2) if abs(dx)+abs(dy)<3],-1)
    v.sort(-1); q=np.zeros(v.shape,np.int8); q[...,0]=1
    for i in range(1,v.shape[-1]): q[...,i]=np.where(v[...,i]==v[...,i-1],q[...,i-1]+1,1)
    f=np.take_along_axis(v,q.argmax(-1)[...,None],-1)[...,0]; f=f if inteiro is None else np.where(inteiro,k,f); o=np.stack([f>>16&255,f>>8&255,f&255],-1)/255.; return (o*np.array([.68,.66,.74]) if n==1 else o*np.array([.40,.38,.46])).astype(np.float32)
def _bola(img,x,y,r,cores,z,info):
    if r<.6: return
    d=np.hypot(XX-x,YY-y); m=d<r
    if z and info.get('prof') is not None: m&=info['prof']>z-.05
    luz=(-(XX-x)*.6-(YY-y)*.8)/max(r,1); img[m]=cores[1]; img[m&(luz>.35)]=cores[2]; img[m&(luz<-.45)]=cores[0]

INCLINA=.16; FOLGA_DIAG=int(H/2*INCLINA)+1      # quanto a divisória 'diag' anda para o lado a cada linha, e o que ela invade do quadro vizinho nas pontas
def janelas(n,tipo,centros):
    """Por quadro da tela dividida: (dx, dy, a, b) = quanto a cena corre para a esquerda e para cima, e a faixa que ela ocupa (colunas, ou linhas em 'h')."""
    r=[]
    for i in range(n):
        if tipo=='h': a,b=H*i//n,H*(i+1)//n; c=centros[i] if formato.HORIZONTAL or centros[i]!=90 else 150; r.append((0,int(np.clip(c-(b-a)/2,0,H-(b-a)))-a,a,b))
        else: a,b=W*i/n,W*(i+1)/n; k=formato.escolhe(12,-FOLGA_DIAG) if tipo=='diag' else 0; r.append((int(round(np.clip(centros[i],(b-a)/2-k,W-(b-a)/2+k)-(a+b)/2)),0,a,b))
    return r
def divide(Q,tipo,centros,cor,t,d,entra=.25):
    """Junta 2 ou 3 cenas. 'v' = lado a lado (cada uma mostra a faixa em volta do seu `centro`, uma coluna da tela), 'h' = uma em cima da outra
    (centro = linha), 'diag' = lado a lado com o corte inclinado. A divisória entra correndo no começo."""
    n=len(Q); J=janelas(n,tipo,centros); e=1-(1-min(1,t/entra))**2; o=np.empty((H,W,3),np.float32)
    if tipo=='h':
        for q,(_,y0,a,b) in zip(Q,J): o[a:b]=q[y0+a:y0+b]
        for i in range(1,n): y=H*i//n; m=(np.abs(YY-y)<2)&(XX<W*e); o[m]=cor; o[(np.abs(YY-y)==2)&(XX<W*e)]=CREME
        return o
    inc=(YY-H/2)*(INCLINA if tipo=='diag' else 0)
    for i,(q,(x0,_,a,b)) in enumerate(zip(Q,J)): m=(XX+inc>=a if i else True)&(XX+inc<b if i<n-1 else True); o=np.where(np.broadcast_to(m,(H,W))[...,None],np.take(q,np.clip(np.arange(W)+x0,0,W-1),1),o)
    for i in range(1,n): p=XX+inc-W*i/n; m=(np.abs(p)<2)&(YY<H*e); o[m]=cor; o[(np.abs(p)>=2)&(np.abs(p)<3)&(YY<H*e)]=CREME
    return o

# letra na tela -----------------------------------------------------------------------------------------------------
# 'p' e 'g' são tamanhos para quem vê, não para a grade: num celular deitado a tela tem metade da altura, e a mesma letra é desenhada maior para ser lida igual.
LETRA=formato.escolhe(dict(p='p',g='g'),dict(p='g',g='gg'))
# linha = altura de cada linha; acento = folga a mais quando a de baixo tem maiúscula acentuada, e em cima da placa; sobe = do alto da linha ao alto do desenho; lado = folga da placa
MEDIDA=formato.escolhe(dict(g=SimpleNamespace(linha=20,acento=6,placa=4,sobe=6,lado=6),p=SimpleNamespace(linha=11,acento=3,placa=0,sobe=2,lado=6)),
 dict(g=SimpleNamespace(linha=32,acento=5,placa=0,sobe=4,lado=11),p=SimpleNamespace(linha=22,acento=3,placa=0,sobe=2,lado=9)))
# a legenda: cabe = largura do texto; esp = entre palavras; alto = da maiúscula; passo = entre linhas; cima, baixo e lado = folga da placa; bx, by = folga do bloco da palavra;
# nome = altura da plaquinha de quem fala; x, y = onde fica; area = até onde ela vai quando o plano a põe em outro lugar
LEG=SimpleNamespace(**formato.escolhe(dict(cabe=123,esp=5,alto=7,passo=12,cima=4,baixo=5,lado=5,bx=2,by=2,nome=11,x=79,y=188,area=formato.LEGENDA),
 dict(cabe=296,esp=10,alto=14,passo=22,cima=7,baixo=7,lado=8,bx=4,by=3,nome=20,x=formato.LEGENDA.cx,y=formato.LEGENDA.y0+7,area=formato.TEXTO)))
def _leg(p): return fonte.escreve(p,LETRA['p'])
def placa(img,x0,y0,x1,y1,cor,borda=None):
    m=(XX>=x0)&(XX<x1)&(YY>=y0)&(YY<y1); canto=((XX==x0)|(XX==x1-1))&((YY==y0)|(YY==y1-1)); m&=~canto; img[m]=cor
    if borda is not None: img[m&((XX==x0)|(XX==x1-1)|(YY==y0)|(YY==y1-1))]=borda
def _larguras(L): return [sum(m.shape[1] for m in l)+LEG.esp*(len(l)-1) for l in L]
def caixa_legenda(linhas,xc,y):
    """O retângulo (x0, y0, x1, y1) que a legenda vai ocupar, sem desenhar."""
    w0=max(_larguras([[_leg(p) for p in l] for l in linhas])); q=LEG.area; f=2*LEG.lado; x0=xc-w0//2-LEG.lado; x0=int(np.clip(x0,q.x0,q.x1-w0-f)) if w0<=q.larg-f else q.x0; return x0,y-LEG.cima,x0+w0+f,y+LEG.alto+(len(linhas)-1)*LEG.passo+LEG.baixo
def legenda(img,linhas,marca,xc,y,E,nome=None):
    """Placa escura com até 2 linhas; a palavra atual fica num bloco da cor da marca. y = linha da tela onde começa a primeira
    maiúscula (LEG.y se o plano não disser: 188 = y 1128 de 1920 na vertical). Devolve o retângulo (x0, y0, x1, y1)."""
    L=[[_leg(p) for p in l] for l in linhas]; k=fonte.VEZES[LETRA['p']]; w=_larguras(L); w0=max(w); x0,y0,x1,y1=caixa_legenda(linhas,xc,y)
    placa(img,x0,y0,x1,y1,E['placa'])
    if nome: m=_leg(nome); placa(img,x0,y0-LEG.nome,x0+m.shape[1]+8*k,y0,E['bloco']); cola(img,E['sobre'],m,x0+4*k,y0-LEG.nome-formato.escolhe(1,3))
    for j,(l,q) in enumerate(zip(L,marca)):
        x=x0+LEG.lado+(w0-w[j])//2; yy=y+j*LEG.passo
        for m,at in zip(l,q):
            if at: placa(img,x-LEG.bx,yy-LEG.by,x+m.shape[1]+LEG.bx,yy+LEG.alto+LEG.by,E['bloco'])
            cola(img,E['sobre'] if at else E['letra'],m,x,yy-fonte.TOPO*k); x+=m.shape[1]+LEG.esp
    return x0,y0,x1,y1
def _equilibra(s,larg,tam,negrito=False):
    """Quebra na menor largura que dá o mesmo número de linhas: nenhuma palavra sobra sozinha embaixo."""
    L=fonte.quebra(s,larg,tam,negrito)
    for w in range(int(larg)-6,0,-6):
        q=fonte.quebra(s,w,tam,negrito)
        if len(q)>len(L) or max(fonte.largura(p,tam,negrito) for p in s.split())>w: break
        L=q
    return L
def _linhas(s,tam,negrito,larg):
    """(linhas do título, quanto cada uma desce pelo acento, altura do bloco)."""
    P=s.split(); M=MEDIDA[tam]; L=[' '.join(P[i] for i in l) for l in formato.escolhe(fonte.quebra,_equilibra)(s,larg,LETRA[tam],negrito)] if '|' not in s else s.split('|'); ac=[any(c in 'ÁÀÂÃÉÊÍÓÔÕÚÜ' for c in l) for l in L]; desce=np.cumsum([0]+[M.acento*k for k in ac[1:]]); return L,desce,M.linha*len(L)+int(desce[-1]),ac
def tamanho_texto(s,tam='g',negrito=False,larg=formato.escolhe(150,400)):
    """(largura, altura) que o título ocupa, sem desenhar."""
    L,_,h,_=_linhas(s,tam,negrito,larg); return max(fonte.largura(l,LETRA[tam],negrito) for l in L),h
def texto(img,s,x,y,tam='g',cor=CREME,fundo=None,t=9.,entra='letras',negrito=False,larg=formato.escolhe(150,400),contorno=True,queda=40,progresso=None):
    """Título centrado em (x, y). entra: 'letras' (aparece letra a letra), 'cai' ou 'cai_livre' (chega de `queda` pixels acima; negativo, de baixo), 'corta'.
    progresso = quanto da queda já foi, quando o vídeo pede outra curva (estudio.Texto); None = a queda de sempre, em 0,2 s. Maiúscula com acento ganha folga em cima."""
    L,desce,h,ac=_linhas(s,tam,negrito,larg); q=MEDIDA[tam]; tam=LETRA[tam]; sobe=q.placa if ac[0] else 0; tot=sum(map(len,L)); mostra=tot if entra!='letras' else int(t*28)+1; dy=0 if entra not in ('cai','cai_livre') else -int(round(queda*max(0,1-t*5)**2)) if progresso is None else -int(np.floor(queda*(1-progresso)+.5)); M=[fonte.escreve(l,tam,negrito) for l in L]
    if fundo is not None: w=max(m.shape[1] for m in M); placa(img,int(x-w/2)-q.lado,int(y-h/2)-4-sobe+dy,int(x+w/2)+q.lado,int(y+h/2)+4+dy,fundo)
    for j,(l,m) in enumerate(zip(L,M)):
        x0=int(round(x-m.shape[1]/2)); y0=int(round(y-h/2+j*q.linha+desce[j]-q.sobe))+dy; n=max(0,min(len(l),mostra)); mostra-=len(l)
        if n<=0: continue
        k=m if n==len(l) else np.pad(r:=fonte.escreve(l[:n],tam,negrito),((0,0),(0,m.shape[1]-r.shape[1])))
        if fundo is None and contorno:
            cola(img,PRETO,c:=fonte.contorna(k),x0-1,y0-1); cola(img,PRETO,k,x0+1,y0+2)
            if tam=='gg': cola(img,PRETO,fonte.contorna(c),x0-2,y0-2); cola(img,PRETO,k,x0+2,y0+3)
        cola(img,cor,k,x0,y0)
    return img
BALAO=(110,140,170,200)      # as larguras de letra que o balão da tela deitada experimenta quando o vídeo não diz a sua
def medida_balao(s,larg):
    """(linhas, largura, altura) do balão da tela deitada com até `larg` pixels de letra."""
    P=s.split(); L=[' '.join(P[i] for i in l) for l in _equilibra(s,larg,LETRA['p'])]
    return L,max(fonte.largura(l,LETRA['p']) for l in L)+20,len(L)*20+13
def balao_deitado(img,s,centro,ponta,t,tipo='fala',larg=BALAO[1]):
    """O balão da tela deitada: `centro` é o do balão, `ponta` onde o rabicho acaba, para qualquer lado. Onde ele fica é de Video._lugar_balao. Os tipos são os de `balao`."""
    L,w,h=medida_balao(s,larg); e=min(1,(t+1/24)/.17); w1,h1=max(12,int(w*e)),max(12,int(h*e)); X,Y=int(round(centro[0])),int(round(centro[1])); x0,y0=X-w1//2,Y-h1//2; x1,y1=x0+w1,y0+h1; r=8; claro=C('#F6F0E0')
    if tipo=='grito':      # pontas em toda a volta
        a,b=np.maximum(x0-XX,XX-x1+1),np.maximum(y0-YY,YY-y1+1); dente=lambda q:5*np.abs((q%10)-5)/5; dentro=((a<=0)&(b<=dente(XX-x0)))|((b<=0)&(a<=dente(YY-y0)))
    else: qx=np.maximum(np.maximum(x0+r-XX,XX-(x1-1-r)),0); qy=np.maximum(np.maximum(y0+r-YY,YY-(y1-1-r)),0); dentro=np.hypot(qx,qy)<=r+.3
    if e>=1:
        bx,by=float(np.clip(ponta[0],x0+14,x1-15)),float(np.clip(ponta[1],y0+12,y1-13)); vx,vy=ponta[0]-bx,ponta[1]-by; d=max(np.hypot(vx,vy),1e-6); u=((XX-bx)*vx+(YY-by)*vy)/d/d; lado=np.abs((XX-bx)*vy-(YY-by)*vx)/d
        if tipo=='pensa':
            sai=next((q/40 for q in range(41) if not (x0<=bx+vx*q/40<x1 and y0<=by+vy*q/40<y1)),1.)      # onde a linha até a cabeça deixa o balão
            for k,raio in ((.28,4.6),(.72,2.8)): q=sai+(1-sai)*k; dentro|=np.hypot(XX-(bx+vx*q),YY-(by+vy*q))<raio
        elif not (x0<=ponta[0]<x1 and y0<=ponta[1]<y1): dentro|=(u>=0)&(u<=1)&(lado<8*(1-u))
    img[fonte.contorna(dentro)[1:-1,1:-1]&~dentro]=PRETO; img[dentro]=claro
    if e>=1:
        for j,l in enumerate(L): m=fonte.escreve(l,LETRA['p']); cola(img,PRETO,m,X-m.shape[1]//2,y0+10+j*20-6)
    return img
def balao(img,s,pt,t,falta=9.,dx=0,dy=-8,tipo='fala',larg=92):
    """O balão da tela em pé: claro, com contorno escuro e rabicho para baixo, até o ponto. tipo 'fala', 'pensa' (bolinhas) ou 'grito' (pontas)."""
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
def _dobra(m): return dobra(np.ones((*m.shape,3),np.float32),m)[1]
def nome_escrito(nome,larg=formato.escolhe(164,400)):
    """Máscara com o nome do canal na maior letra que couber, em até 3 linhas."""
    if formato.HORIZONTAL and 2*fonte.largura(nome,'gg',True)<=larg: return _dobra(fonte.escreve(nome,'gg',True))      # nome curto: ainda maior
    for tam,neg,linhas in formato.escolhe((('g',True,3),('g',False,3),('p',True,9)),(('gg',True,3),('g',True,5),('g',False,9))):
        L=fonte.quebra(nome,larg,tam,neg); P=nome.split(); M=[fonte.escreve(' '.join(P[i] for i in l),tam,neg) for l in L]; passo=dict(p=13,g=24,gg=36)[tam]
        if len(M)<=linhas and max(m.shape[1] for m in M)<=larg: break
    w=max(m.shape[1] for m in M); o=np.zeros((passo*(len(M)-1)+M[0].shape[0],w),bool)
    for j,m in enumerate(M): x=(w-m.shape[1])//2; o[j*passo:j*passo+m.shape[0],x:x+m.shape[1]]|=m
    return o
def logotipo(marca,cor,t=9.,larg=None,nome=None):
    """(img, m) do logotipo oficial em pixels, montado linha a linha nos primeiros 0,5 s. Quem não tem vetor no repositório sai com o nome escrito."""
    if logo.tem(marca): m=logo.completo(marca,larg or formato.escolhe(dict(pixel=124,atomx=112,shiva=120,irisac=100),dict(pixel=288,atomx=184,shiva=190,irisac=140)).get(marca,formato.escolhe(112,184)))
    elif nome or marca!='lotus': m=nome_escrito(nome or marca.upper())
    else: q=LETRA['g']; k=fonte.VEZES[q]; a,b=[formato.escolhe(lambda m:m,_dobra)(fonte.escreve(*u)) for u in (('LOTUS',q,True),('SQUAD',q))]; k*=formato.escolhe(1,2); w=max(a.shape[1],b.shape[1]); m=np.zeros((21*k,w),bool); m[:12*k,(w-a.shape[1])//2:(w-a.shape[1])//2+a.shape[1]]=a; m[9*k:21*k,(w-b.shape[1])//2:(w-b.shape[1])//2+b.shape[1]]|=b
    v=min(1,(t+.08)/.45); m=m&((np.arange(m.shape[0])[:,None]*7+np.arange(m.shape[1])[None])/(m.shape[0]*7+m.shape[1])<=v); return np.zeros((*m.shape,3),np.float32)+C(cor),m

# o que já existe pronto; cada arquivo usa o que está acima, por isso entra no fim
from acervo.efeitos.clima import e_chuva,e_faisca,e_fumaca,e_particulas,e_poeira,e_respingo
from acervo.efeitos.sinais import CORACAO,ESTP,ESTRELA,SINAIS,_sinal,_sobem,e_brilho,e_confete,e_coracao,e_exclama,e_gota,e_linhas,e_nota,e_onda,e_sinal,e_zzz
from acervo.efeitos.luz import e_clarao,e_escuro,e_feixe,e_tremor
from acervo.efeitos.transicoes import t_blocos,t_chicote,t_clarao,t_corte,t_empurra,t_escurece,t_iris,t_linha,t_porta
from acervo.efeitos.molduras import cinema,lembranca
