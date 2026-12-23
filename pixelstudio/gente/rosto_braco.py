"""O braço do close: ombro, cotovelo e punho com comprimento fixo. Só geometria, sem desenhar: quem pinta é rosto_mao.py. Uso: ROSTO.md, «Mãos».

Unidades: pixels do busto a partir da âncora (base do pescoço); x para a direita, y para baixo, z para quem olha. Tudo é resolvido para o braço da
direita da tela; o da esquerda é o mesmo, virado. O desenho é a projeção reta (x, y): o braço que vem para a frente encurta, e nunca estica.
As medidas saem do corpo inteiro (gente_corpo.BRACO) e da manga que o busto já desenha em repouso (rosto_gente, rosto_lado).
"""
import numpy as np
from functools import lru_cache
from gente_corpo import BRACO
from rosto_gente import GENTE
K=3.7                      # um pixel do corpo inteiro no busto (rosto.K)
CRESCE=(1.65,1.4)          # braço e antebraço: o tronco do busto é mais largo que o do corpo inteiro, e o braço acompanha; o de cima mais, porque aqui se vê que ele é o osso comprido
FLEXAO=146.                # o cotovelo dobra até aqui; esticado é 0
PUNHO_LADO,PUNHO_FRENTE=38.,72.      # quanto a mão dobra para os lados e para a frente ou para trás
OMBRO_REDONDO=[(54.8,41.2),(58.,41.7),(60.8,43.6),(62.7,46.2),(63.6,49.),(57.5,51.),(54.,46.)]      # a ladeira do pescoço ao braço, igual à do busto em repouso
# ombro, e largura do pano no ombro, no cotovelo e no punho; a pele (manga curta) no cotovelo, no meio do antebraço e no punho
FORMA={'frente':dict(ombro=(59.3,48.8),pano=(9.,7.6,6.),pele=(6.2,6.4,4.5)),'lado':dict(ombro=(48.,47.),pano=(11.2,8.8,6.6),pele=(7.4,7.4,5.))}
def _u(v): v=np.asarray(v,float); return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
def leva(quem,p):
    """Do corpo para o busto: a mesma conta de rosto.Corpo, com a largura e a altura de cada pessoa."""
    kx,ky=GENTE[quem].get('corpo',(1,1)); x=(p[0]-44)*K; x=x*(1-(1-kx)*.45) if abs(x)<22 else np.sign(x)*(22*(1-(1-kx)*.45)+(abs(x)-22)*kx); return np.array([x,(p[1]-39)*K*ky])
def medidas(quem,vista):
    """Ombro, comprimento do braço e do antebraço, larguras e tamanho da mão de cada pessoa. Nada aqui depende da pose."""
    kx,ky=GENTE[quem].get('corpo',(1,1)); f=FORMA[vista]; return dict(ombro=np.array([*leva(quem,f['ombro']),0.]),braco=BRACO[0]*K*CRESCE[0]*ky,antebraco=BRACO[1]*K*CRESCE[1]*ky,pano=tuple(w*K*kx for w in f['pano']),pele=tuple(w*K*kx for w in f['pele']),mao=1.1*kx**.5)
REPOUSO={'frente':(_u((.16,1.,0.)),_u((-.55,0.,.83))),'lado':(_u((0.,1.,0.)),_u((-1.,0.,.12)))}      # para onde vai o braço solto, e para onde o antebraço dobra
SOLTO=6.                   # o cotovelo do braço solto nunca está de todo reto
def _giro(a,b,s):
    """Da direção a para a b pelo caminho mais curto."""
    a,b=_u(a),_u(b); w=np.arccos(np.clip(a@b,-1,1)); return a if w<1e-6 else (np.sin((1-s)*w)*a+np.sin(s*w)*b)/np.sin(w)
def _mao(ang): a=np.radians(ang); return np.array([np.sin(a),-np.cos(a),0.])
def _entre(a,b): return (a-b+180)%360-180
def rumo(v): return float(np.degrees(np.arctan2(v[0],-v[1])))      # 0 = para cima, + = para a direita, como o ângulo da mão
@lru_cache(maxsize=4096)
def final(quem,vista,punho,ang,z,cotovelo):
    """A pose pronta: (ombro->cotovelo, cotovelo->punho, dobra do punho para o lado). punho = (x, y) onde ele tem de chegar; z = (de, até) à frente do ombro.
    De todos os cotovelos possíveis fica o mais natural: baixo, perto do corpo, sem entrar no tronco e com o punho quase reto. Longe demais, o braço só estica até onde dá.
    cotovelo = quanto ele se afasta do corpo ou, quando o gesto pede um lugar certo, (x, y) a partir do ombro."""
    M=medidas(quem,vista); O,a,b=M['ombro'],M['braco'],M['antebraco']; e=b/(BRACO[1]*K*CRESCE[1]); mi=np.sqrt(a*a+b*b-2*a*b*np.cos(np.radians(180-FLEXAO))); ma=(a+b)*.995
    zs=np.linspace(z[0],z[1],13)*e; P=np.stack([np.full(13,punho[0]),np.full(13,punho[1]),zs],1)-O; n=np.linalg.norm(P,axis=1); falta=np.maximum(0,mi-n)+np.maximum(0,n-ma); m=np.clip(n,mi,ma); d=P/np.maximum(n,1e-6)[:,None]
    c=(a*a+m*m-b*b)/(2*a*m); h=a*np.sqrt(np.maximum(0,1-c*c)); f=np.radians(np.arange(0,360,3)); y=np.array([0,1.,0]); p=_u(y-d*(d@y)[:,None]+1e-6); q=np.cross(d,p)
    J=(d*(a*c)[:,None])[:,None]+h[:,None,None]*(np.cos(f)[None,:,None]*p[:,None]+np.sin(f)[None,:,None]*q[:,None]); A=(d*m[:,None])[:,None]-J; u,v=J/a,A/b
    lado=np.abs(_entre(ang,np.degrees(np.arctan2(v[...,0],-v[...,1])))); prof=np.degrees(np.arcsin(np.clip(np.abs(v[...,2]),0,1))); C=J+O; plano=np.hypot(v[...,0],v[...,1])
    custo=falta[:,None]*4+.05*np.maximum(0,lado-8)**2*np.clip(plano,.35,1)+3*np.maximum(0,lado-PUNHO_LADO+3)+3*np.maximum(0,prof-PUNHO_FRENTE+12)+26*np.maximum(0,.72-plano)+60*np.maximum(0,.5-np.hypot(u[...,0],u[...,1]))
    if isinstance(cotovelo,tuple): custo+=1.3*np.hypot(C[...,0]-O[0]-cotovelo[0]*e,C[...,1]-O[1]-cotovelo[1]*e); i=np.unravel_index(np.argmin(custo),custo.shape); return tuple(u[i]),tuple(v[i]),float(_entre(ang,rumo(v[i])))
    lateral=cotovelo; custo+=44*(1-u[...,1])+.9*np.maximum(0,O[1]+6-C[...,1])                                       # cotovelo baixo; acima do ombro, só se não houver outro jeito
    if vista=='frente': custo+=.55*np.maximum(0,np.abs(C[...,0]-O[0]-lateral*e)-6*e)+5*np.maximum(0,O[0]+4*e-C[...,0])+1.*np.maximum(0,-C[...,2]-26*e)
    else: custo+=.7*np.abs(C[...,2]-8*e)+.4*np.maximum(0,C[...,0]-O[0]-lateral*e)
    i=np.unravel_index(np.argmin(custo),custo.shape); return tuple(u[i]),tuple(v[i]),float(_entre(ang,rumo(v[i])))
def junta(quem,vista,punho,ang,z,cotovelo=10.,sobe=1.,resp=0.,nivela=False):
    """O braço no meio da subida (sobe = 0 solto, 1 na pose): cotovelo e ombro giram, nada desliza. Devolve ombro, cotovelo e punho (3D), o ângulo da mão na tela,
    quanto ela encurta e as dobras de cotovelo e punho. nivela: o punho vai compensando o giro do braço, para o que está na mão não tombar."""
    M=medidas(quem,vista); u1,v1,d1=final(quem,vista,punho,ang,z,cotovelo); u1,v1=np.array(u1),np.array(v1); s=min(max(sobe,0.),1.); O=M['ombro']-(0,resp*.7,0)
    u0,n0=REPOUSO[vista]; f1=np.degrees(np.arccos(np.clip(u1@v1,-1,1))); n1=_u(v1-u1*(u1@v1)); u=_giro(u0,u1,s); n=_giro(n0,n1,s); n=_u(n-u*(n@u)); f=np.radians(SOLTO+(f1-SOLTO)*s); v=np.cos(f)*u+np.sin(f)*n
    C=O+u*M['braco']; H=C+v*M['antebraco']; plano=float(np.hypot(v[0],v[1])); lado=d1*s
    if nivela: k=min(1.,s/.3); lado=float(np.clip(_entre(ang,rumo(v)),min(d1,-PUNHO_LADO),max(d1,PUNHO_LADO)))*k*k*(3-2*k)
    return dict(O=O,C=C,H=H,ang=rumo(v)+lado,curta=max(.62,plano+(1-plano)*s),flexao=float(np.degrees(f)),lado=lado,frente=float(np.degrees(np.arcsin(min(1.,abs(v[2])))))*s,medidas=M,alvo=punho)
