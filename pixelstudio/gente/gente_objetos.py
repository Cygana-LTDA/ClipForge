"""O que se carrega na mão e o que se veste por cima. Peças em 3D simples (blocos e tubos) no referencial do corpo: valem para todas as vistas."""
import numpy as np
from math import sin,cos,pi,radians
from gente_tela import RAMPA,hexs,Tela,X0,Y0
from gente_corpo import _ry,_rx,_rz,_quadros
DUAS=set()
def _cor(h): return hexs(h)[0]
def bloco(T,E,C,med,ramp,yaw=0,pitch=0,roll=0,det=None,sombra=.12,claro=0.):
    """Caixa de centro C (corpo) e medidas (l, y, f). det(face, uv) desenha por cima: uv(u, v) leva 0..1 à tela."""
    m=np.array(med,float)/2; R=lambda v:_ry(_rx(_rz(v,roll),pitch),yaw); g=E.g
    P=lambda v: E.tela(np.asarray(C)+_ry(R(np.array(v)*m),g)); fs=[]
    for nome,n,q in (('frente',(0,0,1),[(-1,1,1),(1,1,1),(1,-1,1),(-1,-1,1)]),('tras',(0,0,-1),[(1,1,-1),(-1,1,-1),(-1,-1,-1),(1,-1,-1)]),('esq',(-1,0,0),[(-1,1,-1),(-1,1,1),(-1,-1,1),(-1,-1,-1)]),('dir',(1,0,0),[(1,1,1),(1,1,-1),(1,-1,-1),(1,-1,1)]),('cima',(0,1,0),[(-1,1,-1),(1,1,-1),(1,1,1),(-1,1,1)]),('baixo',(0,-1,0),[(-1,-1,1),(1,-1,1),(1,-1,-1),(-1,-1,-1)])):
        a=[P(v) for v in q]; pts=np.array([p for p,_ in a]); z=np.mean([w for _,w in a]); nv=_ry(R(np.array(n,float)),g); ar=np.sum(pts[:,0]*np.roll(pts[:,1],-1)-np.roll(pts[:,0],-1)*pts[:,1])*E.esp
        if ar>.4: fs.append((z,nome,pts,nv))
    fs.sort(key=lambda f:f[0])
    for i,(z,nome,pts,nv) in enumerate(fs):
        o,_=E.tela(np.zeros(3)); d=E.tela(nv*10)[0]-o; ny=nv[1]; nx=d[0]/10
        t=.14-.20*max(ny,0)+.22*max(-ny,0)+.16*nx-claro
        T.poli([tuple(p) for p in pts],ramp,t,anc=(round(pts[:,0].mean()-44),round(pts[:,1].mean()-60)),sombra=sombra if i==len(fs)-1 else 0,queda=.22)
        if det:
            def uv(u,v,p=pts): return tuple(p[0]*(1-u)*(1-v)+p[1]*u*(1-v)+p[2]*u*v+p[3]*(1-u)*v)
            det(nome,uv)
def bola(T,p,r,ramp,sh=0.,ry=None,sombra=.12):
    n=14; ry=ry or r; T.poli([(p[0]+r*cos(2*pi*i/n),p[1]+ry*sin(2*pi*i/n)) for i in range(n)],ramp,sh,anc=(round(p[0]-44),round(p[1]-60)),sombra=sombra)
def bastao(T,a,b,w,ramp,sh=0.): T.tubo([np.array(a),np.array(b)],[(0,w),(1,w)],ramp,sh,sombra=.1)
def _papel(T,linhas=(.25,.42,.59),cor='#7A737A',titulo=None):
    def d(face,uv):
        if face in('frente','cima','tras'):
            for v in linhas: T.risca([uv(.18,v),uv(.82,v)],_cor(cor),novo=False)
            if titulo: T.risca([uv(.2,.12),uv(.6,.12)],_cor(titulo),novo=False)
    return d
MAO={}; NAS_DUAS={}      # nome -> desenho; cada arquivo acervo/objetos/na_mao_*.py põe os seus, e a pegada em SEGURA
def mao(*nomes):
    """@mao(nome, ...): objeto de uma mão. f(l, y, z) = ponto da tela a partir da mão H (cm do corpo); s = lado; ex = espelho; lado = de perfil; P = a pose."""
    def d(f): MAO.update(dict.fromkeys(nomes,f)); return f
    return d
def duas(*nomes):
    """@duas(nome, ...): objeto entre as duas mãos. M = o meio delas; m(l, y, f) = ponto do corpo a partir dali; kk = tamanho (criança é menor)."""
    def d(f): NAS_DUAS.update(dict.fromkeys(nomes,f)); DUAS.update(nomes); return f
    return d
def na_mao(T,E,nome,L,h2,c2,t,P):
    """Objeto de uma mão, desenhado antes da mão (que fecha por cima)."""
    O,C,H=E.br[L]; H=np.array(H); s=-1 if L=='e' else 1; ex=E.esp; f=lambda l,y,z=0.:E.tela(H+_ry(np.array([l*s,y,z],float),E.g))[0]; lado=abs(E.teta-90)<30
    if nome in MAO: MAO[nome](T,E,nome,H,s,ex,f,lado,t,P)
def vezes(mostra):
    """mostra=True ou um número de 1 a 4 -> quantas vezes maior sai o objeto de uma mão; 0 = do tamanho de sempre."""
    if mostra is True: return 1.8
    if not mostra or mostra==1: return 0
    if not 1<=float(mostra)<=4: raise ValueError(f'mostra={mostra!r}: use True ou um número de 1 a 4')
    return float(mostra)
def maior(T,h2,k,desenha):
    """O objeto de uma mão k vezes maior, no pixel da cena: é desenhado numa tela mais fina, e não esticado, então ganha detalhe."""
    F=Tela(T.E*k); desenha(F); l,c=np.where(F.m)
    if not len(l): return
    l0,c0=l.min(),c.min(); i,m=F.img[l0:l.max()+1,c0:c.max()+1],F.m[l0:l.max()+1,c0:c.max()+1]
    y=int(round((h2[1]-Y0)*T.E-(h2[1]-Y0)*F.E+l0)); x=int(round((h2[0]-X0)*T.E-(h2[0]-X0)*F.E+c0)); a,b=max(-y,0),max(-x,0); i,m=i[a:a+max(T.h-y-a,0),b:b+max(T.w-x-b,0)],m[a:a+max(T.h-y-a,0),b:b+max(T.w-x-b,0)]; y+=a; x+=b
    q=T.img[y:y+len(m),x:x+m.shape[1]]; q[m]=i[m]; T.m[y:y+len(m),x:x+m.shape[1]]|=m
def no_peito(T,E,nome,onde,t,P,k=0):
    """O objeto de uma mão preso ao peito, e não à mão: abraço. onde = (lado, altura, frente) a partir do pescoço."""
    H=E.N+E.R1(np.array(onde,float)*(1. if E.k>.7 else .72)); f=lambda l,y,z=0.:E.tela(H+_ry(np.array([l,y,z],float),E.g))[0]
    poe=lambda F: MAO[nome](F,E,nome,H,1,E.esp,f,abs(E.teta-90)<30,t,P)
    if nome in MAO: maior(T,E.tela(H)[0],k,poe) if k else poe(T)
def nas_duas(T,E,nome,t,P):
    """Objeto grande, entre as duas mãos."""
    A,B=np.array(E.br['e'][2]),np.array(E.br['d'][2]); M=(A+B)/2 if not P.get('abraca') else E.N+E.R1(np.array(P['abraca'],float)); m=lambda l,y,f: M+_ry(np.array([l,y,f],float),E.g); kk=1. if E.k>.7 else .7
    if nome in NAS_DUAS: NAS_DUAS[nome](T,E,nome,M,m,kk,t,P)
def escada_ombro(T,E,t,longe=False):
    """Escada carregada de lado sobre o ombro 'dir'. longe=True desenha só a parte que passa por trás da cabeça."""
    O=np.array(E.od); g=lambda y,f: E.tela(O+_ry(np.array([4.5,y,f],float),E.g))[0]
    for y,r in((8.5,-.05),(-2.5,.12)): T.tubo([g(y,-46),g(y,46)],[(0,1.35),(1,1.35)],'ambar',r,sombra=.12)
    for f in range(-42,46,12): T.tubo([g(7.4,f),g(-1.6,f)],[(0,1.),(1,1.)],'ambar',.18)
# vestir por cima ----------------------------------------------------------------------------------------------------------
def enfeites(T,info,quem,c,x,vista,espelho):
    """fone, lupa, capacete e farinha, presos à cabeça e ao tronco."""
    H=info['cabeca']; s=-1 if espelho else 1; q=lambda x_,y_: np.array([H[0]+s*x_,H[1]+y_]); g=1 if T.E<1.3 else 2
    if x.get('fone'):
        if vista=='lado': T.risca([q(-1.5,-21.5),q(.5,-22),q(2.,-20),q(2.4,-13)],RAMPA['white'][3],g); bola(T,q(1.6,-9.5),2.6,'red',-.08,3.4); T.risca([q(0,-7),q(-5,-3.5),q(-9,-3.5)],RAMPA['shoe'][3]); T.risca([q(-9.5,-3.5),q(-8.5,-3.5)],RAMPA['red'][3])
        elif vista=='frente': T.risca([q(-9.3,-13),q(-9.,-18),q(-5,-22.3),q(3,-22.3),q(7.5,-19),q(8.6,-13)],RAMPA['white'][3],g); bola(T,q(8.6,-9.8),2.2,'red',.1,3.2); bola(T,q(-9.2,-9.8),1.6,'red',-.1,3.); T.risca([q(-9.5,-7),q(-7.5,-3.2),q(-4.5,-3)],RAMPA['shoe'][3])
        else: T.risca([q(-9.3,-11),q(-9.,-17),q(-5,-22.3),q(4,-22.3),q(8,-17),q(8.6,-11)],RAMPA['white'][3],g); bola(T,q(8.4,-9.6),1.9,'red',.1,3.); bola(T,q(-9.4,-9.6),1.9,'red',-.1,3.)
    if x.get('lupa'):
        y=-15.5; bx=x['lupa']=='baixa'
        if vista=='lado': T.risca([q(-8,y),q(8.4,y-1)],RAMPA['shoe'][2],2*g); T.poli([q(-11,(-13.5 if bx else -20.5)),q(-7.,(-13.5 if bx else -20.5)),q(-7.,(-8.5 if bx else -15.5)),q(-11,(-8.5 if bx else -15.5))],'azulclaro',-.2)
        elif vista=='frente':
            T.risca([q(-7.6,y),q(8.4,y)],RAMPA['shoe'][2],2*g); y0=-13.5 if bx else -21.; T.poli([q(-7.4,y0),q(5.6,y0),q(5.2,y0+5.2),q(-7.,y0+5.2)],'shoe',-.05); T.poli([q(-6.4,y0+1),q(-1.6,y0+1),q(-1.6,y0+4.2),q(-6.2,y0+4.2)],'azulclaro',-.22); T.poli([q(-.4,y0+1),q(4.6,y0+1),q(4.4,y0+4.2),q(-.4,y0+4.2)],'azulclaro',-.16)
        else: T.risca([q(-8,y),q(8,y)],RAMPA['shoe'][2],2*g)
    if x.get('capacete'):
        T.poli([q(-9.5,-14.5),q(-9.2,-18),q(-6.5,-22),q(-1.5,-24.2),q(3.5,-23.8),q(7.6,-20.5),q(9.2,-14.5)],'white',-.12); b=(-13 if vista=='lado' else -11.) if vista in('frente','lado') else -9.6; T.poli([q(b,-15.2),q(9.6,-15.2),q(9.6,-13.6),q(b,-13.4)],'white',-.05); T.risca([q(-1.5,-24),q(-1.5,-19)],RAMPA['white'][2],novo=False)
    if x.get('arnes'):
        V=info['V']; r=RAMPA['ambar']; w=2 if T.E<1.3 else 3
        for a,b in (((36,41),(40,74)),((53,41),(49,74))) if vista=='frente' else (((44,41),(44,74)),) if vista=='lado' else (((36,41),(52,74)),((53,41),(37,74))): T.risca([V(*a),V(*b)],r[3 if a[0]<45 else 2],w,novo=False)
        T.risca([V(33,56),V(56,56)],r[2],w,novo=False); T.risca([V(33,73),V(57,73)],r[3],w,novo=False)
    if quem=='crianca' and x.get('capuz')=='baixo':
        V=info['V']; a,b=(V(30,41),V(58,41)) if vista!='lado' else (V(43,43),V(56,41)); T.tubo([a,b],[(0,3.),(1,3.4)],'amarelo',.12,sombra=.12) if vista!='frente' else (T.tubo([V(33,42),V(41,45)],[(0,2.8),(1,1.8)],'amarelo',.0),T.tubo([V(56,42),V(48,45)],[(0,2.8),(1,1.8)],'amarelo',.25))
    if x.get('farinha'):
        r=np.random.default_rng(4); V=info['V']; f=x['farinha'] if x['farinha'] is not True else 1.
        for i in range(int(46*f)):
            a,b=r.uniform(33,56),r.triangular(42,70,76); p=np.floor(np.array(V(a,b))); T_=T.m[int((p[1]+34)*T.E),int((p[0]+46)*T.E)]
            if T_: T.px([tuple(p)],RAMPA['white'][4 if i%3 else 3])
        for a,b in((-6,-6.5),(-5,-5.8),(4,-7.),(-2,-15.5),(3,-18)): 
            if vista=='frente': T.px([tuple(np.floor(q(a,b)))],RAMPA['white'][4])
def avental_extra(T,V,vista,ramp='white'):
    N=lambda pts:[V(*p) for p in pts]; A=RAMPA[ramp]
    if vista=='frente': T.risca(N([(37.5,39.5),(38.5,50)]),A[3]); T.risca(N([(51.5,39.5),(50.5,50)]),A[2]); T.poli(N([(37.5,49),(51.5,49),(53,60),(57.4,63),(57.6,90),(32,90),(32,63),(36,60)]),ramp,-.0,[N([(36,82),(39,87)]),N([(50,80),(53,87)]),N([(34,66),(40,69)])],sombra=.14); T.risca(N([(38,72),(51.5,72)]),A[1]); T.risca(N([(38,72),(38,80),(51.5,80),(51.5,72)]),A[1])
    elif vista=='lado': T.poli(N([(37.4,49),(41,49),(42,60),(47,63),(47,90),(34,90),(34.4,62),(34.4,54)]),ramp,-.02,[N([(38,80),(41,87)])],sombra=.12); T.risca(N([(40.5,49),(43,40)]),A[3]); T.risca(N([(46.5,64),(52.6,64.5)]),A[3])
    else: T.risca(N([(38,40),(44.5,50)]),A[3]); T.risca(N([(51,40),(44.5,50)]),A[3]); T.risca(N([(32,63.5),(58,63.5)]),A[3]); T.risca(N([(43,64),(41,73)]),A[3]); T.risca(N([(46,64),(48,72)]),A[2])

# o que já existe pronto; cada arquivo usa o que está acima, por isso entra no fim
from acervo.objetos import na_mao_tecnica,na_mao_papel,na_mao_comida,na_mao_presente
