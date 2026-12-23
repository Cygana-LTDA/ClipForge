"""Com um coco na mão: sentar no monte, tomar, oferecer, telefonar, espiar embaixo e procurar o canudo. Importar já registra as ações, o coco e a boia:
from acervo.acoes import coco. Onde a ação tem `objeto`, ele pode ser outro: Ator('padeira', acao='estender_coco', objeto='caneca')."""
from gente_poses import _senta_base,_vivo,acao,chaves,lerp,onda,sua,volta
from acervo.acoes.falar import telefone
from acervo.acoes.parado import em_pe
from acervo.acoes.pegar import estender
from acervo.objetos import na_mao_coco      # registra o coco
from acervo.objetos.vestir import TAM_BOIA
FICHAS=[
 {'id':'sentado_coco','nome':'sentado com o coco','resumo':'sentado num monte, de boia, toma o coco; boia=False tira a boia','canal':'livre'},
 {'id':'tomar_coco','nome':'tomar o coco','resumo':'leva o canudo à boca aos 0,5 s e dá dois goles','canal':'livre'},
 {'id':'estender_coco','nome':'oferecer o coco','resumo':'oferece o coco com canudo, de cotovelo ainda dobrado','canal':'livre'},
 {'id':'telefone_coco','nome':'telefone e coco','resumo':'fala ao telefone com um coco na outra mão; erga=segundo em que ele sobe','canal':'livre'},
 {'id':'olhar_embaixo','nome':'olhar embaixo','resumo':'curva o corpo e espia embaixo de algo, com o coco na mão','canal':'livre'},
 {'id':'procurar_canudo','nome':'procurar onde pôr o canudo','resumo':'leva o coco de um lado para o outro, na altura do rosto','canal':'livre'},
]
@acao('sentado_coco',3.2,True,nota='sentado no alto da montanha, de boia, com o coco de canudo; toma um gole entre 1,2 e 2,2 s. assento = altura dele (0,45); as pernas caem pela encosta')
def sentado_coco(t,c,x):
    P,k,s,f,y=_senta_base(c,x); P.update(pe=(-9,max(0.,s-34*k),17*k),pd=(9,max(0.,s-36*k),20*k),pea=-8.,pda=-6.,abe=22.,abd=20.,je=.35,jd=.35,inc=-3.,cur=2.); p=t%3.2; K=chaves(p,[(0,dict(md=(12.,-19.,14.),cab=(0,0),cabv=0)),(1.0,dict(md=(12.,-18.5,14.))),(1.3,dict(md=(5.,-11.2,12.2),cab=(0,-1))),(2.1,dict(md=(5.,-11.2,12.2),cab=(0,-1))),(2.5,dict(md=(12.,-19.,14.),cab=(0,0)))]); P.update(K); P.update(cd=(.9,-.8,-.4),hd='segura',fd=2,obj=x.get('objeto') or 'coco_canudo',boia=(0.,11.,2.,TAM_BOIA,2.,0.)); P.update(we=1.,Me=(-14.,s+21,17.),ce=(-1,-.5,-.5),he='plana',fe=2); return _vivo(t,P,.7)
@acao('telefone_coco',3.2,True,nota='telefone numa orelha e UM coco na outra mão, erguido na hora do «um»: erga=segundo em que ele sobe')
def telefone_coco(t,c,x):
    P=telefone(t,c,{**x,'mao':'d'}); e=x.get('erga'); u=0. if e is None else sua((t-float(e))/.25); y=P.get('omb',(0,0)); P.update(obj2=x.get('objeto2') or 'coco',he='segura',fe=1,me=lerp((-10.5,-18.,15.),(-13.5,-8.,18.),u),ce=(-.8,-1.,-.4)); return P
@acao('estender_coco',1.,False,nota='oferece o coco com canudo; no fim o braço fica à frente, com o cotovelo ainda dobrado')
def estender_coco(t,c,x):
    P=estender(t,c,{**x,'objeto':x.get('objeto') or 'coco_canudo'}); P['folga']=.93; return P
@acao('olhar_embaixo',1.6,False,nota='curva o corpo e espia embaixo da boia, com o coco na mão; segura no fim')
def olhar_embaixo(t,c,x):
    P=em_pe(0,c,x); K=chaves(t,[(0,dict(inc=1.5,cur=0,q=(0,0,0),md=(10.5,-17.5,16),wj=0.,cabv=0,pesc=0.)),(.18,dict(inc=-2)),(.75,dict(inc=27.,cur=26.,q=(0,-12.,-9.),md=(13.,-11.,19.),wj=1.,cabv=1,pesc=-6.),volta),(1.6,dict(inc=28.))]); w=K.pop('wj'); P.update(K); k=c.get('alt',1.); P.update(we=w,Me=(-9.5,35.5*k,5.),ce=(-1,.3,-.5),he='plana',ve=None,fe=1,hd='segura',cd=(.9,-.8,-.3),fd=1,obj=x.get('objeto') or 'coco_canudo',pe=(-8,0,-5),pd=(8,0,3),je=.15,jd=.15); return P
@acao('tomar_coco',2.4,False,nota='desiste e toma ele mesmo: o canudo chega à boca aos 0,5 s; dois goles')
def tomar_coco(t,c,x):
    P=em_pe(0,c,x); v=x['vista']=='lado'; b=(4.4,-12.4,11.6) if v else (1.5,-11.6,13.); P.update(chaves(t,[(0,dict(md=(10.5,-17.5,16),cab=(0,0),inc=1.5,cabv=0)),(.5,dict(md=b,cab=(0,-1),inc=4.)),(1.9,dict(md=b,cab=(0,-1),inc=4.)),(2.4,dict(md=(9.,-18.5,15),cab=(0,0),inc=0.))])); P.update(cd=(.9,-.9,-.3),hd='segura',fd=2 if .2<t<2.2 else 1,obj=x.get('objeto') or 'coco_canudo'); return _vivo(t,P,.5)
@acao('procurar_canudo',2.,True,nota='leva o coco para um lado e para o outro, procurando onde o olho usaria o canudo')
def procurar_canudo(t,c,x):
    P=em_pe(0,c,x); a=onda(t,2.); P.update(md=(6+5*a,-13+1.5*onda(t,1.),25),cd=(.8,-1,-.4),hd='segura',fd=1,obj=x.get('objeto') or 'coco_canudo',inc=8,cab=(round(a),-1),cabi=3*a,me=(-13.5,-31.,4),ce=(-1,.05,-.45),he='punho'); return _vivo(t,P,.4)
