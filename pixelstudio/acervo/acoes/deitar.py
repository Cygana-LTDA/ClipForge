"""Pessoa deitada, de lado para a câmera; importar já registra: from acervo.acoes import deitar; Ator('zelador', acao='deitado', vista='lado', y=.5).
deitado: de costas, pés à esquerda (espelho=True: à direita). A âncora é o meio do corpo e y, a altura do colchão. ergue=0..1 senta o corpo com as pernas esticadas;
joelho=0..1 dobra as pernas; maos='barriga', 'lado' ou 'nuca'. Fechar os olhos: piscar=True.
deitado_brucos: de bruços, apoiado nos braços; ergue= levanta o peito, joelho=1 balança os pés no ar. Para quem dorme de frente para a câmera ou é visto de cima na cama, use Ator(deita='dir')."""
import gente, gente_poses as gp
FICHAS=[
 {'id': 'deitado', 'resumo': 'deitado de costas; ergue= senta na cama, joelho= dobra as pernas', 'canal': 'livre', 'vistas': ['lado']},
 {'id': 'deitado_brucos', 'nome': 'deitado de bruços', 'resumo': 'deitado de bruços, apoiado nos braços; ergue= levanta o peito, joelho= sobe os pés', 'canal': 'livre', 'vistas': ['lado']},
]
MAOS={'barriga':dict(me=(-4,-26,9.5),md=(4,-22,10.5),ce=(-1,-.2,-.3),cd=(1,-.2,-.3),he='plana',hd='plana',ve=172,vd=168),'lado':dict(me=(-16,-37.5,2),md=(16,-37.5,2),ce=(-.6,-.1,-1.),cd=(.6,-.1,-1.),he='solta',hd='solta'),
 'nuca':dict(me=(-6,5,-2.5),md=(6,5,-2.5),ce=(-1.,.6,.4),cd=(1.,.6,.4),he='plana',hd='plana')}
def deitado(t,c,x):
    k=c.get('alt',1.); e=min(max(float(x.get('ergue',0.)),0.),1.); j=min(max(float(x.get('joelho',0.)),0.),1.); b=gp.respira(t); m=x.get('maos','barriga')
    if m not in MAOS: raise ValueError(f"deitado: maos={m!r}; use {', '.join(MAOS)}")
    a=-90+82*gp.sua(e); P=dict(gp.em_pe(0,c,x)); P.update(MAOS[m] if e<.5 or m=='nuca' else dict(me=(-15,-36,-8),md=(15,-36,-8),ce=(-.6,-.1,-1.),cd=(.6,-.1,-1.),he='plana',hd='plana'))
    f=(57.6-34.6*j)*k; P.update(qy=7.5+.4*b,q=(0,0,-2*k),inc=a,cur=0,rol=0,tor=0,gir=0,pe=(-4.2*k,0,f),pd=(4.2*k,0,f-(7*j+1)*k),pea=-78*(1-j),pda=-74*(1-j),abe=8,abd=8,pol=(1.,.25),omb=(.8*b,.8*b),cabi=-a*.94*1.,pesc=a*.2,cab=(1.5*(1-e),-1.5*(1-e)),cabv=0)
    if x.get('objeto'): gp._obj_livre(P,x)
    return P
def deitado_brucos(t,c,x):
    k=c.get('alt',1.); e=min(max(float(x.get('ergue',.35)),0.),1.); b=gp.respira(t); P=dict(gp.em_pe(0,c,x)); a=90-52*gp.sua(e); j=min(max(float(x.get('joelho',0.)),0.),1.); s=3*gp.onda(t,1.6)*j
    P.update(qy=7.5,q=(0,0,-4*k),inc=a,cur=-4,pe=(-4.6*k,(26*j)*k,(-74+33*j+s)*k),pd=(4.6*k,(22*j)*k,(-73+28*j-s)*k),pea=88,pda=86,abe=6,abd=6,pol=(-1.,.0),we=1.,wd=1.,Me=(-9*k,3.,(38+3*e)*k),Md=(9*k,3.,(42+3*e)*k),ce=(-.6,-1,-.6),cd=(.6,-1,-.6),he='plana',hd='plana',omb=(.6*b,.6*b),cabi=-min(a,70)*.35,pesc=-a*.55,cab=(1.,0))
    return P
for _n,_f,_o in (('deitado',deitado,'deitado de costas (vista lado); ergue=, joelho=, maos='),('deitado_brucos',deitado_brucos,'de bruços, apoiado nos braços (vista lado); ergue=')):
    gp.acao(_n,3.2,True,nota=_o)(_f); gente.SO_DE_LADO.add(_n)
