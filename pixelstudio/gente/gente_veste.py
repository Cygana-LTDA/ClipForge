"""O que se veste por cima da pessoa sem fazer parte da ficha dela, e o pano estampado. Quatro registros, vazios na base: cada arquivo do acervo põe os seus.

    @veste('boia', valor=f)               corpo inteiro: f(T, i, fase, v, P) desenha em 'atras', 'cabeca' ou 'frente' do corpo, então uma coisa pode ter costas e frente
    @no_close('escuros', lado=g)          rosto grande: f(cabeca, v) de frente e g(cabeca, v) de lado, por cima do cabelo
    corte('malha_larga', f)               corte de roupa novo, para kind='malha_larga' na ficha: f(T, E, vista, V) desenha o tronco; braco= e perna=, se a manga ou a calça forem outras
    estampa('florida', cores, ...)        pano com desenho: acompanha tronco, braço e close, e a luz e a dobra continuam valendo

O nome registrado vira argumento de Ator (`boia=True`) e do Close (`escuros=[(0,0.),(.6,1.)]`), e canal que uma ação pode mover (P['boia']=...).
Aqui, e não em memória, porque duas histórias que trocassem a mesma função do estúdio desenhariam uma por cima da outra."""
import numpy as np
from gente_tela import RAMPA,CORTES,X0,Y0,rampa
from gente_cores import PANO
VESTE={}; NO_CLOSE={}; ESTAMPA={}; CORTE={}
DE_FABRICA=('polo','tee','open','vest','hood','jacket','camisa','colete','suspensorio','moletom','capa','capinha','avental','vestido','macacao')      # os que gente_corpo.py desenha
def _tem(v): return v is not None and v is not False
def veste(nome,valor=None,ordem=0):
    """valor(pedido, da_acao) -> o canal da pose; sem ele, vale o que o vídeo pediu ou, se não pediu, o da ação. `None` = sem a coisa.
    ordem: quem tem o número menor é desenhado antes, qualquer que seja a ordem dos imports."""
    def d(f): VESTE[nome]=dict(f=f,valor=valor or (lambda v,p:p if v is None else None if v is False else v),ordem=ordem); return f
    return d
def no_close(nome,lado=None):
    def d(f): NO_CLOSE[nome]=(f,lado or f); return f
    return d
def corte(nome,tronco,braco=None,perna=None):
    """tronco(T, E, vista, V): V leva um ponto do corpo em repouso à curva do tronco, e a cor vem de E.c (a ficha).
    braco(comum, T, E, L, shade, parte) e perna(comum, T, E, L, shade): `comum` é a função de sempre, para desenhar por cima dela ou no lugar."""
    if nome in DE_FABRICA or nome in CORTE and CORTE[nome]['tronco'].__module__!=tronco.__module__: raise ValueError(f'já existe um corte de roupa com o nome {nome!r}')
    CORTE[nome]=dict(tronco=tronco,braco=braco,perna=perna)
def canais(P,x):
    """Junta à pose o que o vídeo pediu para vestir."""
    for n,q in VESTE.items():
        if n in x: P[n]=q['valor'](x[n],P.get(n))
    return P
def vestido(x): return any(_tem(x.get(n)) for n in VESTE)
def desenha_vestes(T,i,fase,P):
    for n,q in sorted(VESTE.items(),key=lambda k:k[1]['ordem']):
        if _tem(P.get(n)): q['f'](T,i,fase,P[n],P)
def cola(T,i,m,a,p,sob=None):
    """Põe um desenho pronto (img, m) na tela do corpo, com a âncora `a` dele no ponto p (unidades do corpo). sob = máscara do tamanho dele: só onde ela deixa."""
    x,y=int(round((p[0]-X0)*T.E-a[0])),int(round((p[1]-Y0)*T.E-a[1])); h,w=m.shape; A,B,C,D=max(y,0),min(y+h,T.h),max(x,0),min(x+w,T.w)
    if A>=B or C>=D: return
    k=m[A-y:B-y,C-x:D-x].copy()
    if sob is not None: k&=sob[A-y:B-y,C-x:D-x]
    T.img[A:B,C:D][k]=i[A-y:B-y,C-x:D-x][k]; T.m[A:B,C:D]|=k; T.r[A:B,C:D][k]=-1
# pano estampado -------------------------------------------------------------------------------------------------------------
def estampa(pano,cores,pequena,grande,tintas):
    """Registra o pano `pano` (cinco tons, da sombra à luz) com uma estampa. pequena e grande = (linhas do desenho, passo, salto): a do corpo inteiro e a do close;
    passo e salto são a largura e a altura da repetição. tintas = {letra do desenho: nome de um pano}: o motivo usa os cinco tons dele. '.' = o próprio pano.
    A manga vira o pano `<pano>_m` (use manga= na ficha): com nome próprio, a estampa acompanha o braço, e não o tronco."""
    rampa(pano,*cores); rampa(pano+'_m',*cores); L=list(tintas)
    def grade(D,passo,salto):
        g=np.zeros((salto,passo),int)
        for j,q in enumerate(D[:salto]):
            for i,c in enumerate(q[:passo]):
                if c!='.': g[j,i]=L.index(c)+1
        return g
    ESTAMPA[pano]=dict(pequena=grade(*pequena),grande=grade(*grande),panos=[tintas[c] for c in L])
def _casa(g,x,y):
    """Que motivo cai em (x, y): linhas alternadas andam meia repetição, para a estampa não virar xadrez."""
    salto,passo=g.shape; l=np.floor_divide(y,salto); return g[np.mod(y,salto).astype(int),np.mod(x+(l%2)*(passo//2)+(l%3)*2,passo).astype(int)]
def no_corpo(T,pano,nome,ancora,vira=1,fim=None):
    """Troca de rampa os pontos do pano `nome` que caem num motivo; o tom fica, então luz, dobra e sombra continuam valendo. fim = nome que o resto do pano toma."""
    if nome not in T.nomes: return
    k=T.nomes.index(nome); m=T.r==k
    if m.any():
        q=max(1,int(round(T.E))); l,c=np.nonzero(m); ax,ay=int(round((ancora[0]-X0)*T.E)),int(round((ancora[1]-Y0)*T.E)); e=_casa(ESTAMPA[pano]['pequena'],np.floor_divide((c-ax)*vira,q)+60,np.floor_divide(l-ay,q)+50)
        for n,r in enumerate(ESTAMPA[pano]['panos'],1): s=e==n; T.r[l[s],c[s]]=T._id(r); T.img[l[s],c[s]]=RAMPA[r][np.digitize(T.t[l[s],c[s]],CORTES)]
    if fim: T.r[T.r==k]=T._id(fim)
def no_rosto(T,m,pano,ancora,z=1.):
    """A mesma estampa, grande, no pano do close. m = onde o pano pode estar."""
    r=PANO[pano]; q=max(1,int(round(1.6*z))); n=np.full(m.shape,-1)
    for j in range(5): n[m&(np.abs(T.img-r[j]).sum(2)<1e-3)]=j
    l,c=np.nonzero(n>=0)
    if not len(l): return
    e=_casa(ESTAMPA[pano]['grande'],np.floor_divide((c-int(ancora[0]))*T.e,q)+300,np.floor_divide(l-int(ancora[1]),q)+300)
    for k,nome in enumerate(ESTAMPA[pano]['panos'],1): s=e==k; T.img[l[s],c[s]]=PANO[nome][n[l[s],c[s]]]
