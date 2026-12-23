"""Ações: cada função devolve a pose num instante t (segundos). Medidas em px da escala 1 (63 por metro), eixos do corpo (l, y, f) de gente_corpo.

Regras de animação usadas aqui: antecipação antes da ação forte, quadril que manda, braço e cabelo atrasados, olho que chega primeiro e pausa no fim.
'm?' = mão no referencial do peito (origem na base do pescoço); 'M?' = mão no mundo (chão); 'w?' escolhe entre os dois.
"""
import numpy as np
from math import sin,cos,pi,radians
OMBRO=(14.7,-7.5); LB=(16.2,15.4)
def sua(u): u=min(max(u,0.),1.); return u*u*(3-2*u)
def volta(u,k=1.5): u=min(max(u,0.),1.)-1; return 1+u*u*((k+1)*u+k)           # passa do ponto e volta
def entra(u): u=min(max(u,0.),1.); return u*u*u
def onda(t,T,f=0.): return sin(2*pi*(t/T+f))
def lerp(a,b,u):
    if a is None or b is None or isinstance(a,(str,bool)) or isinstance(b,(str,bool)): return b if u>=.5 else a
    if isinstance(a,tuple): return tuple(x+(y-x)*u for x,y in zip(a,b))
    return a+(b-a)*u
def chaves(t,lista,atraso=None):
    """lista = [(tempo, {canal: valor}, suavização)]. Canal ausente segura o último valor. atraso = {canal: segundos}."""
    canais={k for _,d,*_ in lista for k in d}; out={}
    for c in canais:
        tt=t-(atraso or {}).get(c,0.); ant=None; prox=None
        for it in lista:
            if c in it[1]:
                if it[0]<=tt: ant=it
                elif prox is None: prox=it
        if ant is None: out[c]=prox[1][c]
        elif prox is None: out[c]=ant[1][c]
        else: f=prox[2] if len(prox)>2 else sua; out[c]=lerp(ant[1][c],prox[1][c],f((tt-ant[0])/(prox[0]-ant[0])))
    return out
def fk(L,balanco,abre,cotovelo,dentro=0.):
    """Mão por ângulos: balanço do ombro (frente positivo), abertura e dobra do cotovelo. Devolve canais da pose."""
    s=-1 if L=='e' else 1; a,b,e=radians(balanco),radians(abre),radians(cotovelo); u=np.array([s*sin(b),-cos(b)*cos(a),cos(b)*sin(a)]); ab=a+e; d=radians(dentro)
    v=np.array([s*sin(b)*.5-s*sin(d),-cos(ab)*cos(d),sin(ab)*cos(d)]); v/=np.linalg.norm(v); O=np.array([s*OMBRO[0],OMBRO[1],0]); C=O+LB[0]*u; H=C+LB[1]*v; p=C-(O+H)/2
    if np.linalg.norm(p)<.8: p=np.array([s*.4,-.1,-1.])
    return {'m'+L:tuple(H),'c'+L:tuple(p/np.linalg.norm(p))}
def perna_px(c): k=c.get('alt',1.); return 49.2*k,(8. if k>.7 else 5.76)
def alto(c): a,b=perna_px(c); return (a+b)*.996
def respira(t,T=3.2):
    b=max(0.,onda(t,T,-.25)*.5+.5); b=sua(b); return b
def passinho(v,q=.5): return round(v/q)*q
def _vivo(t,P,forca=1.):
    """Respiração e um balanço lento de peso, somados a qualquer pose parada."""
    b=respira(t)*forca; o=P.get('omb',(0,0)); P['omb']=(o[0]+.9*b,o[1]+.9*b); c=P.get('cab',(0,0)); P['cab']=(c[0],c[1]+passinho(.8*respira(t-.18)*forca,1.)); q=P.get('q',(0,0,0)); P['q']=(q[0]+.6*onda(t,6.4)*forca,q[1]-.25*abs(onda(t,6.4)),q[2]); return P
# braços que seguram -----------------------------------------------------------------------------------------------------
def dois(l,y,f,d=.0): return dict(me=(-l,y+d,f),md=(l,y-d,f),ce=(-.8,-1.,-.5),cd=(.8,-1.,-.5),he='segura',hd='segura',fe=1,fd=1)
def um(L,l,y,f,kind='segura',polo=(.6,-1.,-.5),v=None):
    s=-1 if L=='e' else 1; return {'m'+L:(s*l,y,f),'c'+L:(s*polo[0],polo[1],polo[2]),'h'+L:kind,'v'+L:v}
SEGURA={}      # objeto -> (canais dos braços, mão que fica livre); cada arquivo acervo/objetos/na_mao_*.py põe os seus
def com_objeto(P,obj):
    if obj and obj in SEGURA: P.update(SEGURA[obj][0]()); P['obj']=obj
    return P
LIVRE_E={'parado','em_pe','andar','correr','segurar'}
# ----------------------------------------------------------------------------------------------------------------------------
A={}
def acao(nome,dur,repete,passo=None,nota=''):
    """@acao(nome, segundos, repete): registra a pose. passo = metros por ciclo, só para quem anda."""
    def d(f):
        A[nome]=dict(f=f,dur=dur,repete=repete,passo=passo,nota=nota)
        for g in AO_REGISTRAR: g()
        return f
    return d
AO_REGISTRAR=[]      # gente.py refaz as listas dele quando chega ação nova
D_ANDA=.60
def _anda(t,c,x,T,passo,estilo=1.,br=1.):
    p=(t/T)%1.; k=c.get('alt',1.); D=passo; ap=D_ANDA*D; f0=ap*.47; P={}; lat=3.2 if x['vista'] in('frente','costas') else 3.
    for L,s,ph in(('e',-1,p),('d',1,(p+.5)%1)):
        if ph<D_ANDA:
            f=f0-D*ph; y=0.; a=-20*(1-sua(ph/.10)) if ph<.10 else 0.
            if ph>.36: u=(ph-.36)/(D_ANDA-.36); a=42*u**1.5
        else:
            u=(ph-D_ANDA)/(1-D_ANDA); f=(f0-ap)+(ap)*sua(u)*1.0; y=(5.2*sin(pi*min(1,u*1.05))**1.0)*(k*.5+.5); a=42*(1-sua(u/.55)) if u<.55 else -20*sua((u-.55)/.45)
        P['p'+L]=(s*lat*k**.5,y,f); P['p'+L+'a']=a
    ps=(p-D_ANDA/2)*2*pi*2; P['q']=(-1.3*cos(2*pi*(p-D_ANDA/2)),(-2.1+1.35*cos(ps))*(k*.7+.3)*estilo,0); P['gir']=5.5*cos(2*pi*p); P['tor']=-9*cos(2*pi*(p-.04)); P['rol']=1.6*cos(2*pi*(p-D_ANDA/2)); P['inc']=4.*estilo; P['cur']=-1.
    P['abe']=P['abd']=7.
    for L,ph in(('e',p+.5),('d',p)): b=cos(2*pi*(ph-.06)); b2=cos(2*pi*(ph-.13)); P.update(fk(L,2+21*b*br,5,14+11*max(0,b2)+6*b2))
    P['cab']=(0,.5*(P['q'][1]*-1-1.6)); P['mecha']=0; return P
def _gesto(t,c,x,chs,T,base=None):
    P=dict(base or em_pe(0,c,x)); P.update(chaves(t%T,chs,dict(cab=.0,ce=0,cd=0))); return _vivo(t,P,.6)
def _obj_livre(P,x):
    """Com objeto numa mão, só a outra gesticula."""
    o=x.get('objeto')
    if o and o in SEGURA: q=SEGURA[o][0](); P.update(q); P['obj']=o
    return P
def _agacha(c): k=c.get('alt',1.); return dict(qy=20*k+6,q=(0,0,-10*k),inc=16,cur=10,pe=(-8.5*k**.5,0,-9*k),pd=(8.5*k**.5,0,4*k),pea=34,pda=0,je=.55,jd=.55,abe=22,abd=20)
def segundo(P,o):
    """Outro objeto, na mão 'e' (escada no ombro + maleta, por exemplo)."""
    q=SEGURA[o][0](); P.update(me=(-abs(q['md'][0]),*q['md'][1:]),ce=(-abs(q['cd'][0]),*q['cd'][1:]),he='segura',fe=1,obj2=o); return P
NOMES={'coçar_cabeça':'cocar_cabeca','coçar_cabeca':'cocar_cabeca','cruzar_braços':'cruzar_bracos','neutro':'em_pe','abraçar':'abracar','pegar_mesa':'pegar','aplaudir':'palmas','ajoelhar_estender':'ajoelhar','carregar':'andar','desanimado':'desanimar','comemorar_parado':'vibrar'}

# o que já existe pronto; cada arquivo usa o que está acima, por isso entra no fim
from acervo.acoes.parado import _cruza,apoiar_mesa,cruzar_bracos,duelo,em_pe,encostar_ouvido,esconder_mao,mao_cintura,mao_queixo,olhar_em_volta,sacar,segurar
from acervo.acoes.andar import SOBE,andar,andar_devagar,correr,desviar_pes,empurrar_porta,engatinhar,na_escada,subir_escada
from acervo.acoes.falar import AB_D,AB_E,SO_D,SO_E,_dir_aponta,_palmas_fora,acenar,apontar,dar_de_ombros,falar,falar_forte,mao_peito,nao,sim,telefone,telefone_dois
from acervo.acoes.pegar import _outra,enxugar_olho,estender,levantar_objeto,morder,pegar,pegar_chao,puxar
from acervo.acoes.sentado import COLO,FRENTE_SENTA,_senta_base,digitar_sentado,levantar,sentado,sentado_falar,sentar
from acervo.acoes.agachado import agachado,agachado_mexer,agachado_telefone,agachar,ajoelhar
from acervo.acoes.emocao import abracar,bracos_alto,cabeca_na_mesa,cocar_cabeca,comemorar,desanimar,facepalm,palmas,susto,vibrar
from acervo.acoes.trabalho import digitar,sovar
