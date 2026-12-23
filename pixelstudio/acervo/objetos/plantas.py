"""Planta e vaso redondos; torno faz qualquer peça de revolução."""
from motor import *
import motor
from moveis import _escala
FICHAS=[
 {'id': 'torno', 'resumo': 'vaso, garrafa ou qualquer peça torneada', 'canal': 'livre', 'exemplo': {'args': [0, 0, 3, [[0, 0.1], [0.12, 0.16], [0.26, 0.08], [0.32, 0.1]], 'vermelho']}},
 {'id': 'vaso_redondo', 'resumo': 'vaso bojudo vazio', 'canal': 'livre'},
 {'id': 'planta_redonda', 'resumo': 'planta de folhas redondas em vaso', 'canal': 'livre'},
]
EXEMPLOS={      # uma chamada que funciona, para copiar (comandos/acervo.py exemplo ID) e para a folha
 'vaso_redondo': {'args': [0, 3]}, 'planta_redonda': {'args': [0, 3]},
}

def torno(S,x,y,z,perfil,mat,tom=0.,tex=None,sombra=True):
    """Peça de torno: perfil = [(altura, raio), ...] de baixo para cima."""
    with S.junto():
        for (a,r0),(b,r1) in zip(perfil,perfil[1:]): S.cilindro(x,y+a,z,r0,b-a,mat,tom,tex,r2=r1,sombra=sombra)
def vaso_redondo(S,x,z,y=0.,r=.2,h=.34,mat='alvo'): torno(S,x,y,z,[(0,r*.55),(h*.12,r*.80),(h*.30,r*.97),(h*.5,r),(h*.70,r*.93),(h*.88,r*.76),(h*.93,r*.72)],mat,-.04); S.cilindro(x,y+h*.93,z,r*.78,h*.07,mat,.10); S.cilindro(x,y+h-.004,z,r*.62,.01,'nogueira',-.2)
LEQUE=[(-78,.80,0),(74,.82,0),(-30,1.0,0),(22,1.06,0),(-54,.98,0),(50,.98,0),(-4,.92,1),(-64,.60,1),(62,.58,1),(-34,.70,1),(34,.72,1),(6,.62,2),(-20,.42,2),(24,.36,2)]
def _redonda(e,L_,fr,larg,leque,mat):
    L=L_*e; m0=int(L*1.1+fr*e)+3; t=Tela(2*m0+1,m0+int(fr*e)+3); cx,cy=m0+.5,m0+.5; yy,xx=np.mgrid[0:t.h,0:t.w]+.5; R=max(2.5,fr*e); PL=motor.PAL[NOMES.index(mat)]
    for cam in (0,1,2):
        F=[(np.radians(a*larg),c*L) for a,c,k in leque if k==cam]
        for a,c in F:
            for j in range(60): v=j/59; b=a*(.45+.55*v); t.ponto(cx+np.sin(b)*c*v,cy-np.cos(b)*c*v,mat,(1,2,3)[cam])
        for a,c in F:
            px,py=cx+np.sin(a)*c,cy-np.cos(a)*c; dx,dy=xx-px,yy-py; b=a*1.15; u=dx*np.sin(b)-dy*np.cos(b); v=dx*np.cos(b)+dy*np.sin(b); q=R*(.92+.06*cam); m=np.hypot(u,v/.80)/q<1; luz=(-dx*.7-dy)/q; base=(.40,.50,.58)[cam]-.08*(a>.5)
            n=np.digitize(np.where(luz>.42,base+.17,np.where(luz<-.55,base-.17,base)),CORTES)
            if R>4: n=np.where((np.abs(v)<.55)&(u<q*.45),np.maximum(n-1,0),n)
            f=(np.hypot(dx-1,dy-1)/q<1.02)&~m&t.m; t.img[f]=PL[1 if cam else 0]; t.img[m]=PL[n][m]; t.m|=m
    return t.img,t.m,(cx,cy)
def planta_redonda(S,x,z,y=0.,alt=1.2,r=.2,h=.34,fr=.10,larg=1.,leque=LEQUE,mat='verde',vaso='alvo'):
    """Folhas redondas em vaso bojudo; redesenhada quando a câmera chega perto."""
    vaso_redondo(S,x,z,y,r,h,vaso); e=_escala(S,x,y,z); f=lambda k:_redonda(e*k,alt-h,fr,larg,leque,mat); i,m,a=f(1.); S.recorte(i,m,x,y+h+.01,z-.001,a,refaz=f)
