"""Mãos grandes: a mão do close (`Close(quem, mao='queixo')`) e a mão solta em primeiro plano (`mao_solta`). Uso: ROSTO.md, «Mãos».

A mão é montada em coordenadas próprias (pulso em (0, 0), dedos para cima, polegar à esquerda) e só então posta, girada e espelhada:
a luz é calculada depois, na tela, por isso vem sempre da esquerda e de cima.
"""
import numpy as np
from functools import lru_cache
from rosto_traco import Tela,hexs
from gente_cores import PELE,RAMPA
from gente_elenco import ELENCO

# dedos: (pontos da base à ponta, largura). A ordem é a de pintar: o último fica por cima.
_IND,_MED,_ANU,_MIN=(-7.6,-21),(-2.4,-23),(2.8,-22.4),(7.6,-19.6)
def _reto(b,comp,abre): return [b,(b[0]+abre*.45,b[1]-comp*.5),(b[0]+abre,b[1]-comp)]
_PALMA=[(-7,1),(-10,-7),(-10.6,-16),(-9.8,-23),(-3,-25.4),(4,-24.6),(10,-21),(10.6,-12),(8,-3),(7,1)]
_PUNHO=[(-7,1),(-10,-7),(-10.6,-15),(-9,-20),(0,-21.6),(8.6,-19.4),(10.4,-11),(8,-3),(7,1)]
_CURTOS=[([(7.2,-9),(7.4,-17.5)],5.2),([(2.6,-9),(2.7,-19.6)],5.6),([(-2.4,-9),(-2.5,-20.4)],5.8),([(-7.2,-9),(-7.4,-19.2)],5.8)]
GESTOS={
 'aberta':dict(palma=_PALMA,dedos=[(_reto(_MIN,17,6.4),4.8),(_reto(_ANU,21.6,3.),5.4),(_reto(_MED,23.6,-.6),5.6),(_reto(_IND,21,-4.6),5.6),([(-8,-5),(-15,-12),(-19.4,-21)],6.2)],linhas=[[(-7,-8),(0,-12),(7,-11)],[(-6,-17.4),(1,-18.6),(7,-15.6)]]),
 'plana':dict(palma=_PALMA,dedos=[(_reto(_MIN,16.4,.2),4.8),(_reto(_ANU,20.6,0),5.4),(_reto(_MED,22.4,-.2),5.6),(_reto(_IND,20,-.2),5.6),([(-8,-5),(-13.4,-13),(-13.2,-22)],5.8)],unhas=True),
 'punho':dict(palma=_PUNHO,dedos=[*_CURTOS,([(-9,-4),(-7,-10),(1.6,-11.4)],5.8)]),
 'aponta':dict(palma=_PUNHO,dedos=[(_reto((-7.2,-17),25,-.4),5.8),*_CURTOS[:3],([(-9,-4),(-7,-10),(1.6,-11.4)],5.8)]),
 # pensando: o indicador sobe pela bochecha e o polegar passa por baixo do queixo
 'pensa':dict(palma=_PUNHO,dedos=[(_reto((-7.2,-17),24,1.6),5.6),([(7.6,-12),(5.6,-18),(-.6,-17.6)],5.),([(5.4,-15),(2.6,-21),(-4,-20)],5.4),([(-7,-9),(-13.6,-15),(-21,-15.4)],5.8)]),
 # segurando algo em pé (haste, celular, copo): os dedos dão a volta pela frente
 'segura':dict(palma=[(-2,1),(-3,-10),(-2,-24),(4,-28),(10.6,-24),(11.4,-12),(9,-3),(8,1)],dedos=[([(9.4,-5.6),(2,-6),(-6.4,-6)],5.4),([(10,-11.8),(2,-12.2),(-8,-12.2)],5.8),([(10,-18.2),(2,-18.8),(-8.2,-18.6)],5.8),([(8.6,-24.4),(2,-25.2),(-7.4,-25)],5.6)],atras=[([(6,-22),(-1,-30),(-6,-34)],6.)]),
 # segurando algo pequeno e chato (cartão, foto, papel): polegar na frente, dedos atrás
 'pinca':dict(palma=[(-6,1),(-8.6,-7),(-8,-15),(-2,-19),(5,-19),(9.6,-13),(8.6,-4),(7,1)],atras=[([(6,-14),(7,-22),(3.6,-28)],5.2),([(2,-16),(2,-25),(-1.6,-31)],5.4)],dedos=[([(7.4,-11),(6.4,-16.6),(1.4,-17.6)],5.),([(-6.6,-6),(-8,-15),(-4.6,-24)],6.2)],unhas='polegar'),
}
# onde a mão fica no close: gesto, pulso, ângulo (graus, + gira para a direita) e cotovelo, para a mão da direita da tela. Origem no meio dos olhos;
# 'corpo' não acompanha a cabeça. `lado='esq'` é o mesmo desenho virado.
POSES={
 'queixo':dict(gesto='pensa',pulso=(31,51),ang=-3,cotovelo=(66,140),lado_pose=dict(pulso=(6,57),cotovelo=(34,140),ang=-6)),
 'silencio':dict(gesto='aponta',pulso=(15,62),ang=-16,cotovelo=(62,142),lado_pose=dict(pulso=(-16,64),cotovelo=(30,142),ang=-14)),
 'peito':dict(gesto='plana',pulso=(34,99),ang=-70,cotovelo=(70,142),corpo=True,k=1.08,lado_pose=dict(pulso=(24,101),cotovelo=(46,144))),
 'boca':dict(gesto='plana',pulso=(35,35),ang=-72,cotovelo=(66,136),lado_pose=dict(pulso=(8,38),cotovelo=(36,138))),
 'testa':dict(gesto='plana',pulso=(33,8),ang=-60,cotovelo=(68,126),k=1.08,lado_pose=dict(pulso=(8,8),cotovelo=(40,126))),
 'telefone':dict(gesto='segura',pulso=(43,23),ang=-8,cotovelo=(70,130),objeto='telefone',lado_pose=dict(pulso=(12,24),cotovelo=(38,134))),
 'mostra':dict(gesto='pinca',pulso=(48,70),ang=-6,cotovelo=(68,142),objeto='cartao',lado_pose=dict(pulso=(-40,72),cotovelo=(6,144))),
 'segura':dict(gesto='segura',pulso=(34,102),ang=-12,cotovelo=(70,144),objeto='caneca',corpo=True,lado_pose=dict(pulso=(-22,102),cotovelo=(20,146))),
 'aceno':dict(gesto='aberta',pulso=(58,42),ang=8,cotovelo=(70,134),lado_pose=dict(pulso=(-46,46),cotovelo=(-6,140),ang=-6)),
 'aponta':dict(gesto='aponta',pulso=(54,48),ang=-4,cotovelo=(70,136),lado_pose=dict(pulso=(-46,50),cotovelo=(-4,142),ang=-8)),
 'punho':dict(gesto='punho',pulso=(48,70),ang=-6,cotovelo=(68,142),lado_pose=dict(pulso=(-40,72),cotovelo=(4,144))),
}
OBJETOS={}      # nome -> f(M): desenha na mão M, entre a palma e os dedos. O vídeo pode registrar os seus com @objeto('nome')
def objeto(*nomes):
    def d(f): OBJETOS.update(dict.fromkeys(nomes,f)); return f
    return d

def _viz(m,d): 
    a,b=d; r=np.zeros_like(m); r[max(b,0):len(m)+min(b,0),max(a,0):m.shape[1]+min(a,0)]=m[max(-b,0):len(m)+min(-b,0),max(-a,0):m.shape[1]+min(-a,0)]; return r
class Mao:
    """Uma mão posta na tela T. `peca` pinta uma forma com luz na borda de cima e da esquerda, sombra na de baixo e da direita e contato no que está atrás."""
    def __init__(s,T,pele,x,y,ang=0.,k=1.,vira=False,base=(0,0)):
        s.T,s.S,s.z=T,PELE[pele] if isinstance(pele,str) else pele,T.z; s.k=k; a=np.radians(ang); c,n=np.cos(a),np.sin(a); e=-1 if vira else 1
        def f(p): u,v=p[:,0]*k,p[:,1]*k; return np.stack([(e*(x+u*c-v*n)+base[0]),y+u*n+v*c+base[1]],1)*T.z
        s.f=f; s.usa()
    def usa(s): s.T.f=s.f; s.T.u=1.
    def peca(s,m,r,n=3,contato=True,luz=True):
        T=s.T; m=np.asarray(m); q=max(1,int(round(s.z*.8)))
        if not m.any(): return m
        if contato:
            v=np.zeros_like(m)
            for d in ((q,0),(0,q),(q,q)): v|=_viz(m,d)
            v&=~m&T.m; T.img[v]=T.img[v]*.55+r[0]*.12; v=(_viz(m,(-1,0))|_viz(m,(0,-1)))&~m&T.m; T.img[v]=T.img[v]*.5+r[1]*.5
        T.pinta(m,r[n])
        if luz:
            esc=m&~(_viz(m,(-q,0))&_viz(m,(0,-q))); esc2=m&~(_viz(m,(-2*q,0))&_viz(m,(0,-2*q))); cla=m&~(_viz(m,(q,0))&_viz(m,(0,q)))
            T.pinta(esc2,r[max(n-1,0)]); T.pinta(cla&~esc2,r[min(n+1,4)]); T.pinta(esc&~cla,r[max(n-2,0)])
        return m
    def bola(s,x,y,r,ry=None): t=np.linspace(0,2*np.pi,12,False); return s.T.mask(np.stack([x+r*np.cos(t),y+(ry or r)*np.sin(t)],1))
    def dedo(s,p,w,unha=False):
        T=s.T; p=np.asarray(p,float); L=np.linspace(w*1.06,w*.86,len(p)); m=T.fita(p,L)|s.bola(*p[-1],w*.43)|s.bola(*p[0],w*.5); s.peca(m,s.S)
        if unha:
            d=p[-1]-p[-2]; d=d/max(np.hypot(*d),1e-6); u=s.bola(*(p[-1]+d*w*.06),w*.24,w*.3)&m; T.pinta(u,s.S[4]*.7+.3*hexs('#F6E4D2')[0])
    def braco(s,cot,manga=None,ate=.30):
        """Antebraço do pulso ao cotovelo (coordenadas da mão); manga = rampa do pano que o cobre a partir de `ate`."""
        T=s.T; c=np.asarray(cot,float); w=lambda a,b,l0,l1:T.fita([c*a,c*(a+b)/2,c*b],[l0,(l0+l1)/2,l1],False)
        def cilindro(m,r,l):
            # luz por faixas, da borda que está à esquerda ou acima na tela para a outra
            s.peca(m,r,3,luz=False); A,B=T.tr([(0,0),c]); d=(B-A)/max(np.hypot(*(B-A)),1e-6); n=np.array([d[1],-d[0]]); n=n if n@[-.8,-.6]>0 else -n; u=((T.xx-A[0])*n[0]+(T.yy-A[1])*n[1])/(l/2*s.k*s.z); T.pinta(m,r[np.digitize(u,(-.62,-.12,.74))+1])
        cilindro(w(-.02,1.,13.4,21.)|s.bola(*c,10.4),s.S,18.)
        if manga is not None:
            m=w(ate,1.,19.,28.)|s.bola(*c,14.); cilindro(m,manga,24.); n=np.array([-c[1],c[0]])/max(np.hypot(*c),1e-6)
            for u,l in ((ate+.045,8.6),(ate+.32,5.),(ate+.5,7.)): T.pinta(T.fita([c*u-n*l,c*(u+.03),c*u+n*l],[.6,1.3,.6]),manga[1],m)
    def desenha(s,gesto,obj=None):
        g=GESTOS[gesto]; T=s.T
        for p,w in g.get('atras',()): s.dedo(p,w)
        s.peca(T.mask(g['palma']),s.S)
        if obj is not None: s.usa(); obj(s); s.usa()
        n=len(g['dedos'])
        for i,(p,w) in enumerate(g['dedos']): s.dedo(p,w,g.get('unhas') is True and i<n-1 or bool(g.get('unhas')) and i==n-1)
        for l in g.get('linhas',()): T.traco(l,s.S[2],None)

# coisas grandes na mão ---------------------------------------------------------------------------------------------------
def _pano(n): return RAMPA[n]
def _ret(M,x0,y0,x1,y1,r=1.6): return M.T.mask([(x0+r,y0),(x1-r,y0),(x1,y0+r),(x1,y1-r),(x1-r,y1),(x0+r,y1),(x0,y1-r),(x0,y0+r)],False)
@objeto('celular','telefone')
def _celular(M): M.peca(_ret(M,-9,-37,7,-2),_pano('shoe'),1); M.T.pinta(_ret(M,-7.4,-34.6,5.4,-5),_pano('slate')[2])
@objeto('celular_aceso')
def _aceso(M):
    M.peca(_ret(M,-9,-37,7,-2),_pano('shoe'),1); t=_ret(M,-7.4,-34.6,5.4,-5); M.T.pinta(t,hexs('#CFE3E4')[0])
    for y,a in ((-30,4),(-26,-1),(-21,3)): M.T.traco([(-5.4,y),(a,y)],hexs('#6E8F98')[0],1.4,t)
@objeto('caneca')
def _caneca(M):
    r=_pano('white'); T=M.T; M.peca(_ret(M,-22,-34,5,-2,2.4),r,3); T.pinta(_ret(M,-2,-32,4,-3),r[2]); M.peca(T.mask([(-22,-34),(-8.5,-37.4),(5,-34),(-8.5,-30.8)]),r,4); T.pinta(T.mask([(-19.6,-34),(-8.5,-36.2),(2.6,-34),(-8.5,-31.8)]),hexs('#4A2A20')[0])
@objeto('cartao')
def _cartao(M):
    r=_pano('white'); m=_ret(M,-20,-48,14,-24,.8); M.peca(m,r,3); T=M.T
    for y,a,b in ((-42,-15,2),(-37.6,-15,8),(-33.2,-15,5)): T.traco([(a,y),(b,y)],hexs('#8A7F84')[0],1.2,m)
@objeto('papel')
def _papel(M):
    r=_pano('white'); m=_ret(M,-22,-60,14,-16,.8); M.peca(m,r,3); T=M.T
    for i,b in enumerate((8,3,9,6,-2)): T.traco([(-17,-54+i*6.4),(b,-54+i*6.4)],hexs('#8A7F84')[0],1.2,m)
@objeto('flores')
def _flores(M):
    T=M.T; v=_pano('capa') if 'capa' in RAMPA else hexs('#1E2C20','#2E4630','#456A44','#6C9460','#9CBC84')
    for x,y in ((-14,-46),(-4,-54),(8,-50),(16,-42),(2,-40)): M.peca(T.fita([(-1,0),(x*.4,y*.5),(x,y)],[2.2,2.,1.6]),v,2,luz=False)
    for x,y,a in ((-18,-38,-.6),(18,-34,.6),(-6,-36,-.2),(9,-38,.3)): M.peca(T.mask([(x-5,y),(x,y-6),(x+6,y-1),(x,y+4)]),v,2)
    p=hexs('#6E1F33','#A33047','#D2506A','#EC8396','#F8C2C4')
    for x,y,q in ((-14,-48,6.6),(8,-52,6.8),(17,-42,6.),(-3,-57,7.),(2,-42,6.6)): M.peca(M.bola(x,y,q),p,2); M.peca(M.bola(x-.6,y-.6,q*.55),p,3,contato=False); T.pinta(M.bola(x,y,q*.2),p[1])
    M.peca(T.mask([(-9,-26),(8,-26),(5,2),(-6,2)],False),_pano('white'),3)
@objeto('chave')
def _chave(M):
    r=_pano('ambar'); T=M.T; m=M.bola(-3,-36,7)&~M.bola(-3,-36,3.4); M.peca(m,r,3); M.peca(T.fita([(-3,-29),(-3,-10)],3.2,False),r,3); M.peca(_ret(M,-3,-16,4,-12,.3),r,2)

def _manga(quem):
    c=ELENCO[quem]; n='black' if c.get('kind')=='vest' else c.get('manga') or c['top']
    if 'cores' in c and not c.get('manga'): n=c['cores'][0]
    return (RAMPA[n] if c.get('sleeve')=='long' else None)
def normaliza(mao):
    """'queixo', dict(pose=..., lado=..., x=, y=, ang=, k=, objeto=, sobe=) ou uma lista deles -> tupla que serve de chave."""
    if not mao: return ()
    L=mao if isinstance(mao,(list,tuple)) else [mao]; R=[]
    for q in L:
        q=dict(pose=q) if isinstance(q,str) else {k:v for k,v in q.items() if v is not None}; fora=set(q)-{'pose','gesto','lado','x','y','ang','k','objeto','sobe'}
        if fora: raise ValueError(f"mao: não conheço {sorted(fora)}; use pose, gesto, lado, x, y, ang, k, objeto, sobe")
        if q.get('pose') not in POSES: raise ValueError(f"mao={q.get('pose')!r} não existe; há {', '.join(POSES)}")
        if q.get('gesto') not in (None,*GESTOS): raise ValueError(f"gesto {q['gesto']!r} não existe; há {', '.join(GESTOS)}")
        if q.get('objeto') not in (None,False,'nenhum',*OBJETOS): raise ValueError(f"objeto na mão do close: {q['objeto']!r} não existe; há {', '.join(sorted(OBJETOS))}. Registre o seu com @rosto_mao.objeto('nome')")
        if q.get('lado','dir') not in ('dir','esq'): raise ValueError("mao: lado é 'dir' ou 'esq' (lado da tela, sem espelho)")
        R.append(tuple(sorted((k,round(float(v),2) if isinstance(v,(int,float)) and not isinstance(v,bool) else v) for k,v in q.items())))
    return tuple(R)
def poe(img,m,org,z,quem,maos,vista='frente',cab=(0,0),espelho=False):
    """Desenha as mãos por cima do busto pronto (img, m). org = âncora do busto. Devolve (img, m, caixas das mãos em pixels de img)."""
    T=Tela(m.shape[1],m.shape[0],org[0],org[1],espelho); T.z=z; T.img=img.copy(); T.m=m.copy(); C=[]; crianca=ELENCO[quem].get('alt',1.)<.8
    for q in map(dict,maos):
        P=dict(POSES[q['pose']]); P.update(P.get('lado_pose',{}) if vista=='lado' else {}); vira=q.get('lado','dir')=='esq'; corpo=P.get('corpo')
        k=P.get('k',1.)*(.80 if crianca else 1.)*q.get('k',1.); base=(-3+(0 if corpo else cab[0]),-43+(7 if crianca else 0)+(0 if corpo else cab[1])); px,py=P['pulso']; f=1-min(max(q.get('sobe',1.),0.),1.)
        px+=q.get('x',0.)*(-1 if vira else 1); py+=q.get('y',0.); cx,cy=P['cotovelo']; cx+=q.get('x',0.)*(-1 if vira else 1); cy+=q.get('y',0.); d=(cx-px,cy-py); n=np.hypot(*d); px+=d[0]/n*150*f; py+=d[1]/n*150*f
        ang=P['ang']+q.get('ang',0.); M=Mao(T,ELENCO[quem]['skin'],px,py,ang,k,vira,base); a=np.radians(-ang); c=((d[0]*np.cos(a)-d[1]*np.sin(a))/k*1.02,(d[0]*np.sin(a)+d[1]*np.cos(a))/k*1.02); M.braco(c,_manga(quem),.22)
        o=q.get('objeto',P.get('objeto')); antes=T.m.copy(); marca=T.img.copy(); M.desenha(q.get('gesto') or P['gesto'],OBJETOS[o] if o and o!='nenhum' else None); l,co=np.where((T.img!=marca).any(-1)|(T.m&~antes))
        if len(l): C.append((int(co.min()),int(l.min()),int(co.max())+1,int(l.max())+1))
    return T.img,T.m,tuple(C)
@lru_cache(maxsize=256)
def _solta(quem,gesto,ang,k,vira,obj,braco):
    T=Tela(260,260,130,130); M=Mao(T,ELENCO[quem]['skin'],0,0,ang,k,vira)
    if braco: M.braco((0,braco),_manga(quem),.28)
    M.desenha(gesto,OBJETOS[obj] if obj else None); l,c=np.where(T.m); s=(slice(l.min(),l.max()+1),slice(c.min(),c.max()+1)); i,m=T.img[s],T.m[s]; i.setflags(write=False); m.setflags(write=False); return i,m
def mao_solta(quem,gesto='aponta',ang=0,k=1.4,lado='dir',objeto=None,braco=70):
    """Só a mão, na pele e na manga da pessoa, para `Sobre`: dedo que aponta para um rosto, mão que entrega, mão que segura. Devolve (img, m)."""
    if gesto not in GESTOS: raise ValueError(f"gesto {gesto!r} não existe; há {', '.join(GESTOS)}")
    return _solta(quem,gesto,float(ang),float(k),lado=='esq',objeto,braco)
