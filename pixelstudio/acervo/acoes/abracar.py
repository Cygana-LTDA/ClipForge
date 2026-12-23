"""Abraço em coisa; importar já registra: from acervo.acoes import abracar; Ator('crianca', acao='abracar_objeto', objeto='dinossauro').
abracar_objeto: o que está em `objeto` fica apertado no peito, com os dois braços por cima. forca=0..1 aperta (sobe ombros e baixa a cabeça).
abracar_movel: braços em volta de algo que está na sala, à frente de quem abraça (saco, computador, tronco, geladeira): altura= em metros, larg= em metros."""
import gente_poses as gp
FICHAS=[
 {'id': 'abracar_objeto', 'nome': 'abraçar o objeto', 'resumo': 'aperta contra o peito o que está em objeto=; forca=0..1', 'canal': 'livre'},
 {'id': 'abracar_movel', 'nome': 'abraçar um móvel', 'resumo': 'abraça algo da sala à frente; altura= e larg= em metros', 'canal': 'livre'},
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
