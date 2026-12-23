"""Peças prontas para vestir quem aparece em close: cores, roupa, cabelo e chapéus, de frente e de perfil. Quem usa cada uma está em acervo/personagens."""
import numpy as np
from rosto_traco import hexs
import rosto_gente as G, rosto_lado as L
from rosto_gente import PELE,PANO,CABELO,GENTE,TRONCO,DOBRAS,_braco_dir,_braco_esq,_perfil
PELE.update(escura=hexs('#1C1018','#3A2022','#5A3429','#7A4C36','#966548'),rosada=hexs('#40242E','#824B46','#B0745F','#D3A184','#E6C2A0'),oriental=hexs('#3C2630','#7C5042','#B08058','#D6AC82','#E8C8A0'))
PANO.update(azulclaro=hexs('#2B3044','#4E5A74','#7788A0','#A3B2BC','#C6CEC6'),mostarda=hexs('#38201C','#6A4020','#9C6726','#C28F36','#D9B257'),verde=hexs('#0E1A1A','#1B322C','#2E4E3E','#486B4F','#6E8A62'),
 oliva=hexs('#16160F','#2C2C1C','#46452A','#64623A','#86824F'),creme=hexs('#4A3C40','#83706A','#B9A48A','#D8C7A2','#E8DDBC'),terra=hexs('#2E1C1E','#4C2E26','#6E4632','#8C6042','#A98058'),
 amarelo=hexs('#4A2A1E','#8A5A22','#C08A2A','#E0B13C','#F0CF6A'),limao=hexs('#4E4038','#94804E','#CDB86A','#E6D68E','#F2E8B4'),menta=hexs('#25343A','#466458','#739A7C','#A2C29A','#C8DCB8'),
 cinzac=hexs('#33313C','#5A5862','#85838A','#AEABA6','#CBC7BA'),musgo=hexs('#141C18','#2A3626','#465234','#647046','#879060'),bege=hexs('#3C2E30','#6E5648','#A0836A','#C4A888','#DCC6A4'),azulesc=hexs('#0A0E1C','#141E38','#20305A','#32487C','#52699A'))
CABELO.update(grisalho=('#2E2A34','#4E4852','#7A747A','#A49E9C','#C8C2B8'),branco=('#5A5560','#8A858A','#B8B2AE','#D8D2C6','#ECE6D8'),acaju=('#1C0C10','#38181A','#5E2A20','#8A4430','#AC6440'),castanho=('#170E10','#2C1A18','#4A2E22','#6E4A30','#8E6A46'),
 negro=('#08070C','#121017','#201D28','#363240','#524C5C'),cacheado2=('#0A070A','#181012','#2A1C1C','#46302A','#62483C'),trancas=('#0B080B','#1C1214','#34221E','#523829','#745238'))
RED=PANO['red']
def _vira(y): return y
# ---------- roupa de frente
def _gola(c,cor,a=-.18,b=-.02):
    c.pano([(39.2,36.6),(37.8,37.4),(35.8,40.4),(37.6,44.6),(41,48.4),(43,47.4),(44.4,46.8),(41.2,43),(39.4,39.4)],cor,a); c.pano([(49.4,36.6),(50.8,37.4),(52.6,40.4),(51,44.6),(48,48.4),(46.2,47.4),(44.8,46.8),(47.6,43),(49,39.4)],cor,b)
def _xadrez(c,m,cor):
    """Xadrez grande e discreto: um tom abaixo nas listras, dois no cruzamento."""
    T=c.T; r=PANO[cor]; x=(T.xx-T.ox)*T.e; y=T.yy-T.oy; v=(np.floor(x)%13)<4; h=(np.floor(y)%13)<4; fv=(np.floor(x)%13)==8; fh=(np.floor(y)%13)==8
    for n in range(4,0,-1):
        k=m&(np.abs(T.img-r[n]).sum(2)<1e-3); T.img[k&(v|h)]=r[n-1]; T.img[k&(fv|fh)&~v&~h]=r[min(n+1,4)]
def camisa(c,cor,manga='curta',gola=True,botao=True,larg=5.2,xadrez=False):
    T=c.T; _braco_dir(c,cor,manga); _braco_esq(c,cor,manga); c.pesco(larg,47)
    c.pano([(38,40),(40,43),(44.6,48),(48.6,43),(51,40),(56,41),(60,47),(59.4,60),(58,76),(31.4,76),(30.8,60),(30,47),(34,41)] if gola else [(39,39.8),(41,42.6),(44.4,43.8),(47.6,42.6),(49.6,39.8),(56,41),(60,47),(59.4,60),(58,76),(31.4,76),(30.8,60),(30,47),(34,41)],cor,.04,DOBRAS)
    if botao:
        T.traco([(44.7,47.6),(44.8,56),(44.8,76)],PANO[cor][1],.3)
        for y in(52,58,64): T.ponto(45.6,y,PANO[cor][4]); T.ponto(45.6,y+.27,PANO[cor][0])
    if xadrez:   # só o pano, nunca a pele
        r=PANO[cor]; m=np.zeros_like(T.m)
        for n in range(5): m|=T.m&(np.abs(T.img-r[n]).sum(2)<1e-3)
        _xadrez(c,m,cor)
    if gola: _gola(c,cor)
    else: T.traco([(38.6,39.8),(41,42.9),(44.4,44.1),(47.6,42.9),(50,39.8)],PANO[cor][1],.5)
def _alcas(c,cor,l=2.6):
    c.pano([(36.4,40),(39,39.4),(39.8,54),(39.4,76),(36.8,76),(37,54)],cor,-.05); c.pano([(50.4,39.4),(53,40),(52.2,54),(52,76),(49.6,76),(49.4,54)],cor,.12)
def _bib(c,cor,y=53,s=0.):
    c.pano([(36.4,y),(44.4,y+.6),(52.6,y),(55.4,y+9),(56.6,76),(32.6,76),(33.4,y+9)],cor,.02+s,[[(38,64),(41,67),(45,68)]]); c.T.traco([(36.4,y+.3),(44.4,y+.9),(52.6,y+.3)],PANO[cor][4],.45); c.T.traco([(36.6,y+1.4),(44.4,y+2),(52.4,y+1.4)],PANO[cor][1],.27)
def _colete(c,cor,ziper=True):
    T=c.T; c.pano([(35.6,40.4),(38,45),(41.4,51),(43,57),(43,76),(31.4,76),(31,60),(30.6,48),(33,42)],cor,-.04,[[(33,69),(37,70.4),(42,70)]]); c.pano([(53,40.4),(51,45),(48,51),(46.6,57),(46.6,76),(58,76),(59,60),(59.2,48),(56,42)],cor,.14,[[(48,70),(52,70.4),(57,69)]])
    T.traco([(35.8,41),(38.2,45.4),(41.6,51.2),(43,57),(43,76)],PANO[cor][4],.3); T.traco([(52.8,41),(50.8,45.4),(48,51.2),(46.8,57),(46.8,76)],PANO[cor][3],.3)
PANO['metal2']=PANO['cinzac']; PANO['paleto']=hexs('#120F16','#231E26','#3A3138','#54464A','#70605C')
def _paleto(c,cor='paleto'):
    T=c.T; _braco_dir(c,cor,'longa'); _braco_esq(c,cor,'longa')
    c.pano([(37.4,38.4),(38.4,45),(40.8,54),(42.4,64),(42,76),(31,76),(30.6,60),(30,47),(33.6,41)],cor,-.02,[[(33,60),(35.6,62.4),(39,63.4)]]); c.pano([(51.4,38.4),(50.4,45),(48,54),(46.6,64),(46.8,76),(58.6,76),(59.6,60),(60,47),(55.4,41)],cor,.14,[[(51.6,57),(54,59),(57.4,60)]])
    c.pano([(38.4,37),(35.6,40),(35,47),(37.4,48),(36.6,50),(42.2,62),(41.6,54),(39.6,46),(38.6,41)],cor,-.2,suave=False); c.pano([(50.2,37),(53.4,40),(54,47),(51.6,48),(52.4,50),(46.8,62),(47.4,54),(49.2,46),(50,41)],cor,.0,suave=False)

# ---------- cabelos e chapéus de frente
LADOCAB=[(-29,-16),(-31,-12),(-30.4,-4),(-28.4,2),(-26.8,-4),(-25,-12)],[(28,-16),(35.4,-16),(37,-6),(34.6,3),(30.6,3),(29.6,-6),(27,-12)]
def _lados(s,crespo=False):
    for p,n in zip(LADOCAB,(2,1)):
        m=s.T.mask(p); s.T.pinta(m,s.pal[n])
        if crespo: s.cachos(m,4.,2.6,3)
    if not crespo:
        for p,l,n in(([(-29,-15),(-30,-8),(-28.6,0)],2.6,2),([(33,-15),(35,-7),(33.4,1)],3.,1),([(30,-15),(31.4,-8),(31.4,0)],2.6,1)): s.mecha(p,l,n)
def _luzpano(s,m,r,cx,rx,aj=0.):
    T=s.T; c=T.tr([(cx,-26)])[0]; u=(T.xx-c[0])/rx/T.z; v=(T.yy-c[1])/26/T.z; T.pinta(m,r[np.digitize(.56-.52*u-.22*v+aj,(.14,.36,.64,.96))])
def bone(cor):
    def f(s):
        T=s.T; r=PANO[cor] if cor!='roupa' else PANO[s.g['cor']]; _lados(s)
        T.pinta(T.mask([(-28,-17),(0,-19),(32,-17),(30,-10.6),(0,-12.4),(-26,-10.6)]),s.S[2],s.cara&(T.yy<T.tr([(0,-9)])[0][1]))
        m=T.mask([(-31,-16),(-32,-28),(-25,-39),(-10,-45.6),(4,-46.6),(20,-44),(33,-35),(38,-24),(37,-15),(20,-20),(0,-22),(-18,-20)]); _luzpano(s,m,r,3,40)
        T.traco([(1,-46),(-2,-38),(-3,-24)],r[1],None,m); T.traco([(20,-43.4),(20,-34),(17,-22)],r[1],None,m); T.pinta(T.mask([(-1,-49),(5,-49),(5.6,-45.6),(-1.6,-45.6)]),r[3]); T.traco([(-31,-19.6),(-16,-23.4),(0,-25),(18,-23.4),(36.6,-18.6)],r[1],None,m)
        a=T.mask([(-35,-15.6),(-26,-21.6),(-10,-25),(6,-25.4),(24,-22.6),(37,-16.4),(39,-12.6),(30,-14.8),(16,-17.2),(0,-18),(-16,-17.2),(-28,-14.2),(-36,-11.6)]); T.pinta(a,r[3]); b=T.tr([(20,0)])[0][0]; T.pinta(a&(T.xx>b),r[2]); T.pinta(a&~np.roll(a,-2,0),r[1]); T.traco([(-24,-21.4),(-10,-24.4),(6,-24.8)],r[4],None,a)
    return f
def _afro(sil,passo,r,sem): return lambda s: s.cachos(s.T.mask(sil),passo,r,sem)
def flor(s,x=26,y=-30,dy=0):
    T=s.T; y+=dy; p=hexs('#8E3048','#C24A5C','#E47A7E','#F2C6B0'); 
    T.traco([(x-7,y+6),(x-12,y+9),(x-14,y+8)],PANO['verde'][3],2.4)
    for a,n in((200,2),(270,2),(340,1),(60,0),(130,1)): t=np.radians(a); cx,cy=x+5*np.cos(t),y+5*np.sin(t); T.pinta(T.mask([(cx-3.6,cy),(cx,cy-3.6),(cx+3.6,cy),(cx,cy+3.6)]),p[n]); T.ponto(cx-1,cy-1.6,p[min(n+1,3)])
    T.pinta(T.mask([(x-2.4,y),(x,y-2.4),(x+2.4,y),(x,y+2.4)]),hexs('#E0B13C')[0]); T.ponto(x-.6,y-1,hexs('#F6E3A0')[0])
def _dino(s,m):
    """Capuz: amarelo, com crista verde em cima e dois olhinhos."""
    T=s.T; r=PANO['amarelo']; _luzpano(s,m,r,4,50)

# ---------- perfil
def lb(nome,**k):
    def f(s): getattr(L,nome)(s)
    return f
def _nuca(s,crespo=False):
    m=s.T.mask([(-9,-20),(-3,-22),(30,-22),(31,-6),(26,7),(17,13),(11.6,11),(9,-5),(3,-9),(-3,-7),(-3.6,2),(-7,2)]); s.T.pinta(m,s.pal[1])
    if crespo: s.cachos(m,4.,2.6,3)
    else:
        for p,l,n in(([(24,-20),(28,-8),(24,6)],7,1),([(15,-18),(20,-6),(17,10)],7,1),([(-5,-18),(-5,-8),(-5.4,0)],3,2)): s.mecha(p,l,n)
def bone_l(cor):
    def f(s):
        T=s.T; r=PANO[cor] if cor!='roupa' else PANO[s.g['cor']]; _nuca(s); m=T.mask([(-30,-17),(-29,-30),(-19,-41),(0,-46.4),(18,-43),(30,-32),(33.4,-17),(28,-13),(0,-16)]); _luzpano(s,m,r,0,42); T.traco([(0,-46),(0,-34),(-3,-17)],r[1],None,m); T.traco([(-30,-19.6),(0,-19.4),(32,-16.6)],r[1],None,m); T.pinta(T.mask([(-2,-49),(4,-49),(5,-45.6),(-3,-45.6)]),r[3])
        a=T.mask([(-28,-20),(-40,-17.4),(-52,-12.4),(-51,-10.4),(-38,-13),(-26,-14)]); T.pinta(a,r[3 if T.e>0 else 2]); T.pinta(a&~np.roll(a,-1,0),r[1])
    return f
def _lc(*a,**k): return G._lado_corpo(*a,**k)
def _x_avental(cor):
    def f(c): c.pano([(38,52),(42.6,51),(42,62),(43,76),(35.4,76),(34.2,62),(33.6,55)],cor,0.); c.pano([(39,41),(42,40.4),(43,48),(42,53),(39,53),(38.6,47)],cor,-.05)
    return f
def _x_suspensorio(c): c.pano([(40,41),(42.6,40.4),(41,50),(39.6,62),(40,76),(37.4,76),(37,62),(38,50)],'black',0)
_ROUPA_LADO={}      # a roupa de perfil de cada um
def _r(nome,f):
    def g(c,v): return _ROUPA_LADO[nome](c) if v=='lado' else f(c,v)
    return g
B=dict(bigode_b=('#5A5560','#A8A2A2','#D0CABF','#E6E0D2','#F4EFE2'))
CABELO['bigode_branco']=B['bigode_b']
APOIO=('padeira','fornecedor','zelador','dona_gato','estoquista_a','estoquista_b','mae','crianca','florista','encanador','namorada')
