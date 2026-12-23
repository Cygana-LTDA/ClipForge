"""Abraço em coisa; importar já registra: from acervo.acoes import abracar; Ator('crianca', acao='abracar_objeto', objeto='dinossauro').
abracar_objeto: o que está em `objeto` fica apertado no peito, com os dois braços por cima. forca=0..1 aperta (sobe ombros e baixa a cabeça).
abracar_movel: braços em volta de algo que está na sala, à frente de quem abraça (saco, computador, tronco, geladeira): altura= em metros, larg= em metros.
abracar_em_volta: o abraço fechado, de lado: o peito encosta, o braço de cá passa pela frente e os dedos da outra mão aparecem dobrados na borda de lá.
perto= é a distância do meio da pessoa à face de cá (0,22 m) e larg=, o que a câmera vê de largura; acima de MAX_VOLTA a mão não dá a volta e fica escondida."""
import gente_poses as gp
FICHAS=[
 {'id': 'abracar_objeto', 'nome': 'abraçar o objeto', 'resumo': 'aperta contra o peito o que está em objeto=; forca=0..1', 'canal': 'livre'},
 {'id': 'abracar_movel', 'nome': 'abraçar um móvel', 'resumo': 'abraça algo da sala à frente; altura= e larg= em metros', 'canal': 'livre'},
 {'id': 'abracar_em_volta', 'nome': 'abraçar em volta', 'resumo': 'de lado, os dedos da outra mão aparecem na borda de lá; altura=, larg= e perto= em metros', 'canal': 'livre', 'vistas': ['lado']},
]
GRANDES={'caixa','cobertor','gato','pilha','computador','assadeira','bandeja','placa'}
def abracar_objeto(t,c,x):
    o=x.get('objeto'); P=gp.em_pe(0,c,x); P=gp._vivo(t,P,.8); f=float(x.get('forca',1.)); q=gp.sua(min(1.,t/.35)); b=.5+.5*gp.onda(t,2.4); a=f*q
    P.update(gp.dois(8,-20,12)) if not o else gp.com_objeto(P,o)
    g=o in GRANDES; y=-19 if g else -15; z=17 if g else 13
    me=(5+a,-24+.5*b,z+1) if not g else (7+1.5*a,y+3+.5*b,z); md=(-5-a,-19+.5*b,z+2) if not g else (-7-1.5*a,y-4+.5*b,z+2)
    P.update(me=me,md=md,ce=(-1.,-.55,.1),cd=(1.,-.55,.1),he='plana',hd='plana',ve=None,vd=None,fe=1,fd=1,inc=2+3*a,cur=3*a,omb=(1.8*a+.6*b,1.8*a+.6*b),cabv=1 if a>.6 else 0,rol=1.4*gp.onda(t,4.8)*a,abraca=(0,y-(9 if not g else 0),z-4 if g else z-2)); return P
gp.acao('abracar_objeto',2.4,True,nota='aperta contra o peito o que está em objeto=; forca=0..1')(abracar_objeto)
def abracar_movel(t,c,x):
    k=c.get('alt',1.); h=63*float(x.get('altura',.95)); l=31.5*float(x.get('larg',.5)); q=gp.sua(min(1.,t/.4)); b=gp.onda(t,1.8); P=gp.em_pe(0,c,x)
    P.update(we=1.,wd=1.,Me=(-(l+6-5*q),h-4+.6*b,24),Md=(l+6-5*q,h+3+.6*b,24),ce=(-1,-.2,.1),cd=(1,-.2,.1),he='plana',hd='plana',fe=1,fd=1,inc=4+12*q,cur=4*q,rol=1.2*b,cabv=1 if q>.6 else 0,cab=(0,-1 if q>.6 else 0)); return P
gp.acao('abracar_movel',1.8,True,nota='abraça algo da sala à frente; altura= e larg= em metros')(abracar_movel)
MAX_VOLTA=.6
def abracar_em_volta(t,c,x):
    h=63*float(x.get('altura',1.12)); l=63*float(x.get('larg',.45)); d=63*float(x.get('perto',.22)); q=gp.sua(min(1.,t/.4)); b=gp.onda(t,1.8); P=gp.em_pe(0,c,x); f=d+max(l*.62,8)*q
    P.update(q=(0,0,3*q),we=1.,wd=1.,Me=(-7.,h+.6*b,f),Md=(7.,h+.6*b,f),ce=(-1,-.3,.1),cd=(1,-.3,.1),he='plana',hd='plana',fe=1,fd=1,inc=2+5*q,cur=3*q,rol=1.*b,cabv=1 if q>.6 else 0,cab=(1 if q>.6 else 0,-1 if q>.6 else 0))
    if x.get('vista')=='lado': P['volta']=(h+7+.6*b,d+l) if q>.5 and l<=63*MAX_VOLTA else ()
    return P
gp.acao('abracar_em_volta',1.8,True,nota='abraço fechado em algo da sala, de lado: a outra mão aparece na borda de lá; altura=, larg= e perto= em metros')(abracar_em_volta)
