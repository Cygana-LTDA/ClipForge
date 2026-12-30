"""O que cada um leva para as férias, na mão, e os telefones do «alô». Importar já registra: from acervo.objetos import na_mao_fim_de_ano.
    Ator('lotus', acao='segurar', objeto='chaves')      variações: gelo_derretido, panetone_notebook (abre=0..1), trena_e_cadeira (fita=comprimento), baloes_4, caixa_som (toca=1)
    as ações de acervo/acoes/com_item.py (levar, acenar_com, murchar) mexem no item; monofone e fone_de_fio também valem no close: mao=dict(pose='telefone', objeto='monofone')
    Solto(cadeira_aberta(), ...) e Solto(poca_de_gelo(), ...) põem no chão a cadeira que se abriu e a água do gelo."""
import numpy as np
from math import sin,cos,pi
from gente_tela import RAMPA,rampa as _rampa
from gente_corpo import _ry
from gente_objetos import bloco,bola,duas,mao
from gente_poses import SEGURA,dois,um
import rosto_mao
FICHAS=[
 {'id': 'mao_chaves', 'nome': 'molho de chaves na mão', 'resumo': 'molho de chaves com chaveiro vermelho, na mão de um personagem', 'canal': 'livre', 'codigo': 'chaves'},
 {'id': 'mao_gelo', 'nome': 'saco de gelo na mão', 'resumo': 'saco de gelo cheio, na mão de um personagem', 'canal': 'livre', 'codigo': 'gelo'},
 {'id': 'mao_gelo_derretido', 'nome': 'gelo derretido na mão', 'resumo': 'saco de gelo já derretido, pingando, na mão de um personagem', 'canal': 'livre', 'codigo': 'gelo_derretido'},
 {'id': 'mao_panetone', 'nome': 'panetone nas mãos', 'resumo': 'caixa de panetone com laço dourado, nas duas mãos', 'canal': 'livre', 'codigo': 'panetone'},
 {'id': 'mao_panetone_notebook', 'nome': 'panetone com notebook', 'resumo': 'notebook aberto em cima da caixa de panetone; abre=0 a 1', 'canal': 'livre', 'codigo': 'panetone_notebook'},
 {'id': 'mao_cadeira_praia', 'nome': 'cadeira de praia na mão', 'resumo': 'cadeira de praia listrada, fechada, na mão de um personagem', 'canal': 'livre', 'codigo': 'cadeira_praia'},
 {'id': 'mao_trena_e_cadeira', 'nome': 'trena e cadeira de praia', 'resumo': 'trena numa mão, com fita=comprimento, e cadeira de praia na outra', 'canal': 'livre', 'codigo': 'trena_e_cadeira'},
 {'id': 'mao_mala', 'nome': 'mala de rodinhas na mão', 'resumo': 'mala de rodinhas vermelha, na mão de um personagem', 'canal': 'livre', 'codigo': 'mala'},
 {'id': 'mao_caixa_som', 'nome': 'caixa de som nas mãos', 'resumo': 'caixa de som portátil, nas duas mãos; toca=1 mexe os alto-falantes', 'canal': 'livre', 'codigo': 'caixa_som'},
 {'id': 'mao_pave', 'nome': 'pavê nas mãos', 'resumo': 'travessa de pavê em camadas, nas duas mãos', 'canal': 'livre', 'codigo': 'pave'},
 {'id': 'mao_baloes', 'nome': 'balões na mão', 'resumo': 'cinco balões vermelhos, brancos e escuros, na mão de um personagem', 'canal': 'livre', 'codigo': 'baloes'},
 {'id': 'mao_baloes_4', 'nome': 'quatro balões na mão', 'resumo': 'os balões depois que um estourou, na mão de um personagem', 'canal': 'livre', 'codigo': 'baloes_4'},
 {'id': 'mao_planta', 'nome': 'vaso de planta nas mãos', 'resumo': 'vaso branco com folhas compridas, nas duas mãos', 'canal': 'livre', 'codigo': 'planta'},
 {'id': 'mao_monofone', 'nome': 'monofone vermelho na mão', 'resumo': 'monofone de telefone de mesa vermelho, na mão de um personagem', 'canal': 'livre', 'codigo': 'monofone'},
 {'id': 'mao_fone_de_fio', 'nome': 'fone de telefone antigo', 'resumo': 'fone preto e comprido de telefone de fio, na mão de um personagem', 'canal': 'livre', 'codigo': 'fone_de_fio'},
 {'id': 'desenho_cadeira_aberta', 'nome': 'cadeira de praia aberta', 'resumo': 'cadeira de praia aberta, de lado, para deixar no chão', 'canal': 'livre', 'codigo': 'cadeira_aberta', 'exemplo': {'chama': []}},
 {'id': 'desenho_poca_de_gelo', 'nome': 'poça de gelo derretido', 'resumo': 'poça de água de gelo derretido, para deixar no chão', 'canal': 'livre', 'codigo': 'poca_de_gelo', 'exemplo': {'chama': []}},
]
for n,c in dict(it_verm=('#4A0A12','#7A121C','#BE1622','#DC3A3C','#F47A70'),it_ouro=('#5A3A16','#8E6420','#C8962E','#EAC254','#FBE69A'),it_gelo=('#3E5E78','#6E96AE','#A2C8D6','#CDE6EA','#F6FDFB'),it_folha=('#0E2A22','#1C4A34','#2F6E44','#4E9658','#86C07A'),it_couro=('#22140F','#40261A','#643E28','#8A5A3A','#B48258')).items(): _rampa(n,*c)
P2=lambda *v:[tuple(np.floor(q)) for q in v]

@mao('chaves')
def _chaves(T,E,nome,H,s,ex,f,lado,t,P):
    b=1.2*sin(t*5); g=1 if T.E<1.3 else 2; c=np.array(f(0,-2.5,2)); n=12; T.risca([tuple(c+[2.6*cos(2*pi*i/n),2.6*sin(2*pi*i/n)]) for i in range(n+1)],RAMPA['it_ouro'][3],g)
    for dx,l,r in ((-3.4,8,'metal'),(0,9.5,'it_ouro'),(3.2,7.5,'metal')): q=c+[dx+b,3+l]; T.risca([tuple(c+[dx*.4,2]),tuple(q)],RAMPA[r][4 if r=='metal' else 3],g); T.px(P2(q+[1,-1],q+[1,-3]),RAMPA[r][3])
    T.poli([tuple(c+q) for q in ((3,2),(7,3),(6.4,9),(2.8,8))],'it_verm',-.1)
SEGURA.update(chaves=(lambda:um('d',13,-13,15),'e'))
@mao('gelo','gelo_derretido')
def _gelo(T,E,nome,H,s,ex,f,lado,t,P):
    m=nome=='gelo_derretido'; c=np.array(f(0,-3,1)); k=.62 if m else 1.; h=20*k+(4 if m else 0); w=9.5*(.8 if m else 1)
    T.poli([tuple(c+q) for q in ((-1.6,-3),(1.6,-3),(2.2,3),(w*.8,6),(w,h*.6),(w*.86,h),(-w*.86,h),(-w,h*.6),(-w*.8,6),(-2.2,3))],'it_gelo',-.12,sombra=.12); T.poli([tuple(c+q) for q in ((-w*.9,h*.45),(w*.9,h*.45),(w*.95,h*.72),(-w*.95,h*.72))],'it_verm',-.05)
    if not m:
        for x,y in ((-5,7.5),(1,6.4),(5,8),(-3,17),(3,16.6)): T.poli([tuple(c+[x+a,y+b]) for a,b in ((-1.7,-1.5),(1.7,-1.5),(1.7,1.5),(-1.7,1.5))],'it_gelo',-.34)
    else: y=(t*22)%16; T.px(P2(c+[1,h+1+y],c+[1,h+2+y]),RAMPA['it_gelo'][4])
SEGURA.update(gelo=(lambda:um('d',17,-29,8),'e'),gelo_derretido=(lambda:um('d',17,-24,10),'e'))
def _caixa_panetone(T,E,m,y=7.5):
    def d(n,uv):
        if n in('frente','tras','esq','dir'): T.poli([uv(.40,0),uv(.60,0),uv(.60,1),uv(.40,1)],'it_ouro',-.1); T.poli([uv(0,.72),uv(1,.72),uv(1,.86),uv(0,.86)],'it_ouro',.0)
        elif n=='cima': T.poli([uv(.40,0),uv(.60,0),uv(.60,1),uv(.40,1)],'it_ouro',-.15); T.poli([uv(0,.4),uv(1,.4),uv(1,.6),uv(0,.6)],'it_ouro',-.15)
    bloco(T,E,m(0,y,2),(19,18,17),'it_verm',det=d,claro=.10)
@duas('panetone')
def _panetone(T,E,nome,M,m,kk,t,P):
    _caixa_panetone(T,E,m); c=np.array(E.tela(m(0,17.6,2))[0])
    for s in (-1,1): T.poli([tuple(c+q) for q in ((0,0),(s*3,-4.4),(s*7,-4),(s*6.4,-.4))],'it_ouro',-.12*s)
@duas('panetone_notebook')
def _panetone_nb(T,E,nome,M,m,kk,t,P):
    _caixa_panetone(T,E,m,-3.); tela=lambda n,uv:(T.poli([uv(.06,.08),uv(.94,.08),uv(.94,.92),uv(.06,.92)],'it_gelo',-.3) if n=='tras' else T.poli([uv(.42,.40),uv(.58,.40),uv(.58,.62),uv(.42,.62)],'it_verm',-.2) if n=='frente' else None)
    bloco(T,E,m(0,7.,1.),(21,1.6,14),'metal'); ab=float(P.get('abre',1.)); ab>.08 and bloco(T,E,m(0,7.6+5.8*ab,9.),(20,11.5*ab,1.3),'metal',pitch=-10,det=tela if ab>.6 else None,claro=.05)
SEGURA.update(panetone=(lambda:dois(9.5,-26,17),''),panetone_notebook=(lambda:dict(dois(8.5,-15,12),he='solta',hd='solta'),''))
def _cadeira(T,E,H,s,l=0.,alt=-4.):
    """Cadeira de praia fechada, listrada, em pé ao lado do corpo."""
    c=H+_ry((s*1.5+l,alt,0),E.g)
    def faixas(n,uv):
        if n in('esq','dir','frente','tras'):
            for k in range(4): a=.10+k*.22; T.poli([uv(.10,a),uv(.90,a),uv(.90,a+.11),uv(.10,a+.11)],'white',-.1)
    bloco(T,E,c,(4.5,37,17),'it_verm',pitch=6,det=faixas,claro=.05)
    for z in (-8.6,8.6): a,b=E.tela(c+_ry((0,21,z),E.g))[0],E.tela(c+_ry((0,-22.5,z),E.g))[0]; T.tubo([np.array(a),np.array(b)],[(0,.9),(1,.9)],'metal',-.1)
@mao('cadeira_praia')
def _cadeira_praia(T,E,nome,H,s,ex,f,lado,t,P): _cadeira(T,E,H,s)
@mao('trena_e_cadeira')
def _trena_e_cadeira(T,E,nome,H,s,ex,f,lado,t,P):
    O=np.array(E.br['e' if s>0 else 'd'][2]); _cadeira(T,E,O,-s); q=np.array(f(0,3,2)); alt=float(P.get('fita',22)); T.risca([tuple(q),tuple(q+[0,-alt])],RAMPA['it_ouro'][4],2 if T.E<1.3 else 3)
    for k in range(4,int(alt),4): T.px(P2(q+[0,-k]),RAMPA['shoe'][0])
    T.px(P2(q+[0,-alt],q+[1,-alt],q+[2,-alt]),RAMPA['metal'][4]); bloco(T,E,H+_ry((0,3,1),E.g),(6.5,7,6),'it_verm',claro=.1,det=lambda n,uv:T.poli([uv(.25,.25),uv(.75,.25),uv(.75,.75),uv(.25,.75)],'it_ouro',-.1) if n in('frente','esq','dir') else None)
SEGURA.update(cadeira_praia=(lambda:um('d',18.5,-24,4,polo=(1.,-.6,-.4)),'e'),trena_e_cadeira=(lambda:dict(um('d',17,6,14,polo=(.9,-.8,-.2)),**um('e',18.5,-24,4,polo=(1.,-.6,-.4))),''))
@mao('mala')
def _mala(T,E,nome,H,s,ex,f,lado,t,P):
    c=H+_ry((s*2.,-19,-1),E.g); a,b=[E.tela(c+_ry((0,y,0),E.g))[0] for y in (12,19)]
    for z in (-3.4,3.4): p,q=E.tela(c+_ry((0,12,z),E.g))[0],E.tela(c+_ry((0,19.4,z),E.g))[0]; T.tubo([np.array(p),np.array(q)],[(0,.8),(1,.8)],'metal',.0)
    bloco(T,E,c,(11,27,20),'it_verm',det=lambda n,uv:([T.poli([uv(u,.04),uv(u+.10,.04),uv(u+.10,.96),uv(u,.96)],'it_verm',.24) for u in (.12,.44,.76)] if n!='cima' else None),claro=.04)
    for z in (-7,7): bola(T,np.array(E.tela(c+_ry((0,-15,z),E.g))[0]),1.7,'shoe',.0)
SEGURA.update(mala=(lambda:um('d',19,-32,3,polo=(1.,-.6,-.4)),'e'))
@duas('caixa_som')
def _caixa_som(T,E,nome,M,m,kk,t,P):
    v=1+.16*max(0,sin(t*2*pi*2)) if P.get('toca') else 1.
    def d(n,uv):
        if n!='frente': return
        for u in (.24,.76): c=np.array(uv(u,.52)); bola(T,c,4.2*v,'metal',.10,sombra=0); bola(T,c,3.1*v,'shoe',.05,sombra=0); bola(T,c,1.2,'it_verm',-.1,sombra=0)
        T.poli([uv(.42,.18),uv(.58,.18),uv(.58,.34),uv(.42,.34)],'it_verm',-.2)
    bloco(T,E,m(0,3.5,3),(29,13.5,9),'slate',det=d,claro=.06); a,b=[np.array(E.tela(m(x,10,3))[0]) for x in (-9,9)]; T.risca([tuple(a),tuple(a+[1,-4]),tuple(b+[-1,-4]),tuple(b)],RAMPA['metal'][3],1 if T.E<1.3 else 2)
SEGURA.update(caixa_som=(lambda:dois(13.5,-23,15),''))
@duas('pave')
def _pave(T,E,nome,M,m,kk,t,P):
    def d(n,uv):
        if n!='cima':
            for a,r,q in ((.10,'creme',-.1),(.34,'it_couro',.0),(.52,'creme',-.05),(.76,'it_couro',.05)): T.poli([uv(.05,a),uv(.95,a),uv(.95,a+.20),uv(.05,a+.20)],r,q)
        else:
            for u,v in ((.2,.3),(.5,.3),(.8,.3),(.35,.7),(.65,.7)): c=np.array(uv(u,v)); bola(T,c,1.5,'it_verm',-.12,1.1,sombra=0)
    bloco(T,E,m(0,3.6,3),(25,9.5,15),'it_gelo',det=d,claro=.10)
SEGURA.update(pave=(lambda:dois(12.6,-26,17),''))
@mao('baloes','baloes_4')
def _baloes(T,E,nome,H,s,ex,f,lado,t,P):
    c=np.array(f(0,2,1)); L=[(-8,-46,'it_verm'),(5,-56,'white'),(18,-46,'it_verm'),(-4,-34,'slate'),(10,-31,'white')]; L=[q for i,q in enumerate(L) if nome=='baloes' or i!=2]
    for i,(x,y,r) in enumerate(L): p=c+[x+1.4*sin(t*2+i),y+1.*sin(t*1.6+i*2)]; T.risca([tuple(c),tuple(c+(p-c)*.5+[x*.12,2]),tuple(p+[0,8])],RAMPA['metal'][3])
    for i,(x,y,r) in enumerate(L): p=c+[x+1.4*sin(t*2+i),y+1.*sin(t*1.6+i*2)]; bola(T,p,7.2,r,-.05,8.6,sombra=.16); T.poli([tuple(p+q) for q in ((0,8),(-1.8,10.6),(1.8,10.6))],r,.1); T.px(P2(p+[-3,-4],p+[-3,-3],p+[-2,-5]),RAMPA['white'][4])
SEGURA.update(baloes=(lambda:um('d',15,-7,13),'e'),baloes_4=(lambda:um('d',15,-7,13),'e'))
@duas('planta')
def _planta(T,E,nome,M,m,kk,t,P):
    c=np.array(E.tela(m(0,9,2))[0]); b=.8*sin(t*2.2)
    for i,(x,h,w) in enumerate(((-9,17,3.2),(9,16,3.2),(-5,24,3.4),(5.4,25,3.4),(0,30,3.8))): p=c+[x+b,-h]; T.poli([tuple(q) for q in (c+[x*.25-1.6,1],c+[x*.62-w,-h*.45],p,c+[x*.62+w,-h*.45],c+[x*.25+1.6,1])],'it_folha',-.10+.10*(i%2),sombra=.12); T.risca([tuple(c+[x*.3,-1]),tuple(c+[x*.66,-h*.5]),tuple(p+[0,4])],RAMPA['it_folha'][4])
    q=c; T.poli([tuple(q+v) for v in ((-8,0),(8,0),(6.4,14),(-6.4,14))],'white',.02,sombra=.14); T.poli([tuple(q+v) for v in ((-9,-2),(9,-2),(9,2),(-9,2))],'white',-.12); T.poli([tuple(q+v) for v in ((-7.4,6),(7.4,6),(7.,9),(-7.,9))],'it_verm',-.1)
SEGURA.update(planta=(lambda:dois(7.4,-29,17),''))

# telefones -----------------------------------------------------------------------------------------------------------------
@mao('monofone')
def _monofone(T,E,nome,H,s,ex,f,lado,t,P):
    c=H+_ry((-s*1.3,3.4,.8),E.g); bloco(T,E,c,(2.2,10.5,2.4),'it_verm',pitch=8,roll=-s*10)
    for d in (-4.6,4.6): bloco(T,E,c+_ry((s*1.2+(-s*.8 if d>0 else s*.6),d,.6),E.g),(3.2,3.,3.6),'it_verm',pitch=8,roll=-s*10)
@rosto_mao.objeto('monofone')
def _monofone_close(M):
    r=rosto_mao._ret; p=RAMPA['it_verm']; M.peca(r(M,-6,-40,4,6),p,2); M.peca(r(M,-3,-46,12,-32,4),p,2); M.peca(r(M,-3,0,12,14,4),p,2); c=[(4+3.4*np.sin(i*2.2)+i*.10,14+i*1.25) for i in range(46)]; M.T.traco(c,p[1],1.5); M.T.traco(c[1::3],p[4],.8)
@mao('fone_de_fio')
def _fone_na_mao(T,E,nome,H_,s,ex,f,lado,t,P):
    c=H_+_ry((-s*1.3,3.4,.8),E.g); bloco(T,E,c,(2.2,10.5,2.4),'shoe',pitch=8,roll=-s*10)
    for d in (-4.6,4.6): bloco(T,E,c+_ry((s*1.2+(-s*.8 if d>0 else s*.6),d,.6),E.g),(3.2,3.,3.6),'shoe',pitch=8,roll=-s*10)
@rosto_mao.objeto('fone_de_fio')
def _fone_no_close(M):
    r=rosto_mao._ret; p=rosto_mao._pano('shoe'); M.peca(r(M,-6,-40,4,6),p,1); M.peca(r(M,-3,-46,12,-32,4),p,1); M.peca(r(M,-3,0,12,14,4),p,1); M.T.pinta(r(M,9.4,-43,12,-35,1),rosto_mao._pano('ambar')[2]); M.T.pinta(r(M,9.4,3,12,11,1),rosto_mao._pano('ambar')[2])
    c=[(4+3.4*np.sin(i*2.2)+i*.10,14+i*1.25) for i in range(46)]; M.T.traco(c,p[1],1.5); M.T.traco(c[1::3],p[3],.8)
SEGURA.update(monofone=(lambda:um('d',9,-14,21),'e'),fone_de_fio=(lambda:um('d',9,-14,21),'e'))

# no chão e na mesa: para Solto, a 63 px por metro -------------------------------------------------------------------------------------
def _tela(w,h): return np.zeros((h,w,3),np.float32),np.zeros((h,w),bool),*np.mgrid[0:h,0:w][::-1]
def _risca(i,m,X,Y,a,b,e,c): a,b=np.array(a,float),np.array(b,float); d=b-a; u=np.clip(((X-a[0])*d[0]+(Y-a[1])*d[1])/(d@d),0,1); k=np.hypot(X-a[0]-u*d[0],Y-a[1]-u*d[1])<=e; i[k]=c; m[k]=True
def cadeira_aberta():
    """A cadeira de praia que se abriu sozinha, de lado."""
    i,m,X,Y=_tela(48,50); M_=RAMPA['metal']; V=RAMPA['it_verm']; B_=RAMPA['white']
    for a,b in (((6,48),(34,22)),((38,48),(12,24))): _risca(i,m,X,Y,a,b,1.1,M_[3])
    for k in range(9): u=k/9; _risca(i,m,X,Y,(10+22*u,30+1.5*u),(10+22*(u+.11),30+1.5*(u+.11)),2.2,(V[2],B_[3])[k%2])
    for k in range(9): u=k/9; _risca(i,m,X,Y,(33+10*u,30-27*u),(33+10*(u+.11),30-27*(u+.11)),2.2,(V[3],B_[4])[k%2])
    _risca(i,m,X,Y,(35,31),(46,2),.8,M_[4]); _risca(i,m,X,Y,(14,21),(36,21),1.2,M_[4]); return i,m
def poca_de_gelo():
    """Água do gelo derretido."""
    i,m,X,Y=_tela(34,9); d=np.hypot((X-17)/16.5,(Y-4.2)/(3.6+.5*np.sin(X*.7))); k=d<1; i[k]=RAMPA['it_gelo'][1]; m|=k; k=d<.74; i[k]=RAMPA['it_gelo'][2]; k=(np.abs(Y-3)<.6)&(np.abs(X-13)<5); i[k]=RAMPA['it_gelo'][4]; return i,m
