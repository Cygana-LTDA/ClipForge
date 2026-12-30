"""Poses de esforço: empurrar, puxar com o corpo todo, mergulhar de goleiro, surfar e escorar algo grande. Importar já registra."""
import gente
from gente_poses import acao,_anda,onda
from acervo.acoes.parado import em_pe
from acervo.acoes.deitar import deitado_brucos
FICHAS=[
 {'id': 'empurrar', 'resumo': 'empurra algo pesado com as duas mãos, andando', 'canal': 'livre'},
 {'id': 'puxar_forte', 'resumo': 'puxa para trás com o corpo todo e treme', 'canal': 'livre'},
 {'id': 'mergulho', 'resumo': 'voo de goleiro, na horizontal; só de lado', 'canal': 'livre', 'vistas': ['lado']},
 {'id': 'surfar', 'resumo': 'equilibra numa prancha, joelhos dobrados e braços abertos', 'canal': 'livre'},
 {'id': 'escorar', 'resumo': 'segura algo grande por cima, braços no alto; treme=', 'canal': 'livre'},
 {'id': 'escorar_costas', 'resumo': 'de costas para o que cai, braços para cima e para trás; treme=', 'canal': 'livre'},
 {'id': 'tesourar', 'nome': 'cortar com a tesoura gigante', 'resumo': 'segura a tesoura gigante nas duas mãos; abre=0 a 1 abre e fecha', 'canal': 'livre'},
]
@acao('empurrar',10/12,True,passo=.7,nota='empurra algo pesado com as duas mãos, andando')
def empurrar(t,c,x):
    P=_anda(t,c,x,10/12,63*.7*c.get('alt',1.)); P.update(me=(-9,-6,25),md=(9,-6,25),ce=(-.7,-1,-.4),cd=(.7,-1,-.4),he='aberta',hd='aberta',fe=1,fd=1,inc=22,cur=4,tor=0,gir=0,cab=(0,1)); q=P['q']; P['q']=(q[0],q[1]-4,q[2]-9); return P
@acao('puxar_forte',.5,True,nota='puxa para trás com o corpo todo; treme de esforço')
def puxar_forte(t,c,x):
    P=em_pe(0,c,x); w=int(t*12)%2; P.update(me=(-6,-9,27),md=(6,-9,27),ce=(-.7,-1,-.4),cd=(.7,-1,-.4),he='punho',hd='punho',fe=1,fd=1,q=(0,-9,-17+w),inc=-20,cur=5,pe=(-7,0,2),pd=(7,0,13),pea=0,pda=-8); return P
@acao('mergulho',.8,True,nota='voo de goleiro, na horizontal, com o objeto na mão da frente')
def mergulho(t,c,x):
    k=c.get('alt',1.); P=deitado_brucos(t,c,dict(x,ergue=0.)); s=1.5*onda(t,.8); P.update(we=0.,wd=0.,md=(8,24,9),me=(-10,14,14),cd=(.6,-.2,-1),ce=(-.6,-.2,-1),he='aberta',hd='punho',inc=82,pe=(-4.6*k,9+s,-70*k),pd=(4.6*k,3-s,-73*k)); P['obj']=x.get('objeto'); return P
gente.SO_DE_LADO.add('mergulho')
@acao('surfar',1.6,True,nota='equilibra numa prancha: joelhos dobrados e braços abertos')
def surfar(t,c,x):
    P=em_pe(0,c,x); a=onda(t,1.6); b=onda(t-.12,1.6); P.update(me=(-29,2+4*b,3),md=(29,1-4*b,5),ce=(-.2,-1,-.2),cd=(.2,-1,-.2),he='aberta',hd='aberta',q=(1.5*a,-11-a,0),rol=5*a,inc=7,pe=(-15,0,-4),pd=(15,0,5),pea=0,pda=0); return P
@acao('escorar',.5,True,nota='segura algo grande que vem por cima: braços no alto, pernas abertas; treme= para o esforço')
def escorar(t,c,x):
    P=em_pe(0,c,x); w=(int(t*12)%2)*float(x.get('treme',1.) or 0); a=float(x.get('alto_',8.)); P.update(me=(-9,a+w,22),md=(9,a+w,22),ce=(-.9,-.6,-.3),cd=(.9,-.6,-.3),he='aberta',hd='aberta',fe=1,fd=1,q=(0,-5-w*.6,-6),inc=13,pe=(-8,0,-17),pd=(8,0,8),pea=26,pda=0); return P
@acao('escorar_costas',.5,True,nota='de costas para o que cai: braços para cima e para trás, joelhos dobrados; treme= para o esforço')
def escorar_costas(t,c,x):
    P=em_pe(0,c,x); w=(int(t*12)%2)*float(x.get('treme',1.) or 0); P.update(me=(-15,19+w,-5),md=(15,19+w,-5),ce=(-1,-.2,-.2),cd=(1,-.2,-.2),he='aberta',hd='aberta',fe=1,fd=1,q=(0,-4-w*.6,0),inc=4,pe=(-10,0,-2),pd=(10,0,3)); return P
@acao('tesourar',3.2,True,nota='segura a tesoura gigante (from acervo.objetos import na_mao_fabrica); abre=0 a 1')
def tesourar(t,c,x):
    from acervo.acoes.parado import segurar
    from acervo.objetos import na_mao_fabrica
    P=segurar(t,c,{**x,'objeto':'tesourao'}); P['abre']=float(.6 if x.get('abre') is None else x['abre']); return P
