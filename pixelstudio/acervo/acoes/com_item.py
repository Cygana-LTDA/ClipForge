"""O que se faz com um objeto na mão. Importar já registra: from acervo.acoes import com_item; os objetos estão em acervo/objetos/na_mao_fim_de_ano.py.
    Ator('pixel', acao='levar', objeto='panetone_notebook', abre=[(0,0),(.4,1)])      treme= e encolhe= (0 a 1) são o medo de quem leva
    correr_maca empurra a maca de 'pesadelo_maca'; ao_fone e no_monofone falam ao telefone de fio e ao de mesa."""
from gente_poses import acao,com_objeto
from acervo.acoes.falar import acenar,telefone
from acervo.acoes.andar import correr
from acervo.objetos import na_mao_fim_de_ano      # monofone e fone_de_fio
FICHAS=[
 {'id': 'acenar_com', 'nome': 'acenar com o objeto', 'resumo': 'acena com uma mão e segura o objeto com a outra', 'canal': 'livre'},
 {'id': 'no_monofone', 'resumo': 'fala no monofone vermelho do telefone de mesa', 'canal': 'livre'},
 {'id': 'murchar', 'resumo': 'desanima com o objeto na mão', 'canal': 'livre'},
 {'id': 'levar', 'resumo': 'segura o objeto e mexe nele; pode tremer e se encolher de medo', 'canal': 'livre'},
 {'id': 'ao_fone', 'resumo': 'fala no fone de um telefone antigo de fio', 'canal': 'livre'},
 {'id': 'correr_maca', 'nome': 'correr com a maca', 'resumo': 'corre empurrando uma maca com as duas mãos', 'canal': 'livre'},
]

@acao('acenar_com',1.2,True,nota='acena com uma mão e segura o objeto com a outra; objeto de duas mãos fica só nas mãos')
def acenar_com(t,c,x): P=acenar(t,c,x); return com_objeto(P,x.get('objeto'))
@acao('no_monofone',3.2,True,nota='o monofone vermelho no ouvido')
def no_monofone(t,c,x): P=telefone(t,c,x); P['obj']='monofone'; return P
@acao('murchar',1.4,False,nota='desanimar com o item na mão')
def murchar(t,c,x):
    from acervo.acoes.emocao import desanimar
    P=desanimar(t,c,x); o=x.get('objeto'); return com_objeto(P,o) if o else P
@acao('levar',3.2,True,nota='segura o item e mexe nele: fita= (trena), abre= (notebook), toca= (caixa de som); treme=0..1 de medo; encolhe=0..1')
def levar(t,c,x):
    from acervo.acoes.parado import segurar,em_pe
    P=segurar(t,c,x) if x.get('objeto') else em_pe(t,c,x); tr=float(x.get('treme') or 0); e=float(x.get('encolhe') or 0); q=P.get('q',(0,0,0))
    P['q']=(q[0]+tr*.8*(int(t*12)%2),q[1]-3.5*e,q[2]); P['inc']=P.get('inc',0)+5*e; a=P.get('omb',(0,0)); P['omb']=(a[0]+2.5*e,a[1]+2.5*e)
    P.update({k:x[k] for k in ('fita','abre','toca') if x.get(k) is not None}); return P
@acao('ao_fone',3.2,True,nota='o fone de fio no ouvido; mao= troca a mão')
def ao_fone(t,c,x): P=telefone(t,c,x); P['obj']='fone_de_fio'; return P
@acao('correr_maca',8/12,True,passo=1.90,nota='corre com as duas mãos na maca')
def correr_maca(t,c,x): P=correr(t,c,x); P.update(me=(-17,-25,13),md=(15,-25,13),ce=(-1,-.3,-.3),cd=(1,-.3,-.3),he='punho',hd='punho',tor=0,gir=0); return P
