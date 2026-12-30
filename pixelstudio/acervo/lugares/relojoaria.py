"""Relojoaria: parede de relógios, cucos, quadro de bilhetes, balcão de vidro e telefone de fio.
    estado=loja(hora=7.97, pend=-1..1, cucos=0..1, riscos=0..6, gancho=0/1, final=0/1)      gancho=1: o fone está no aparelho; final=1: aparece o bilhete do fim
    Ator('relojoeiro', pos=ELE, acao='ao_fone') atende atrás do balcão, com Efeito('fio_do_fone'); a luz do fim do dia é Efeito('luz_dourada')."""
from salas import *
from acervo.objetos.relogios import *
FICHAS=[
 {'id': 'relojoaria', 'nome': 'relojoaria de bairro', 'resumo': 'relojoaria antiga: parede de relógios, cucos, bilhetes e balcão de vidro', 'canal': 'livre'},
]

@ambiente('relojoaria')
def _():
    S=Sala(cx=90,horiz=172,olho=1.45,limpa=True); S.deitada=dict(cx=240,hz=100,f=335); S.amb,S.forca=.33,.40; cores()
    def parede(q):
        f=q.face=='frente'; q.pinta(f&(np.mod(q.x+.2,.42)<q.fu),nivel=-1); q.pinta(f&(q.y<.92),'rl_escura'); q.pinta(f&(np.abs(q.y-.92)<.022),'rl_madeira',soma=.05)
        h=q.est.get('hora',8.)
        for x,y,r,e,d in PEQUENOS:
            a,b=q.x-x,q.y-y
            if not (f&(np.abs(a)<r+.03)&(np.abs(b)<r+.03)).any(): continue
            som=np.hypot(a-.022,b+.026)<r
            if e==3 and r>.10:      # quadrado, em pé na ponta
                q.pinta(f&(np.abs(a-.02)+np.abs(b+.022)<r*1.18),nivel=-1); q.pinta(f&(np.abs(a)+np.abs(b)<r*1.18),'rl_madeira',soma=.10); mostrador(q,f,x,y,r*.72,h+d)
            else: q.pinta(f&som,nivel=-1); mostrador(q,f,x,y,r,h+d,('rl_latao','rl_madeira','rl_petroleo','rl_latao')[e])
    S.comodo(esq=-2.,dir=2.,fundo=Z,teto=4.2,mat='rl_parede',mat_piso='rl_escura',mat_teto='rl_escura',tex_fundo=parede); S.fecha(frente=-.8,mat='rl_parede')
    relogio_de_parede(S,.18,2.86,.40,fundo=.10)
    for i,(x,y) in enumerate(CUCOS): cuco(S,i,x,y)
    relogio_de_pendulo(S,-.98,3.14,'pend4'); relogio_de_pendulo(S,1.22,1.16,'pend5')
    quadro_de_bilhetes(S); balcao_de_vidro(S); luz_de_mesa(S); telefone_de_fio(S); S.lampada(.1,2.2,2.3,.22,2.6)
    S.controles['hora']=lambda v:{'relogios':dict(hora=v),'parede_fundo':dict(hora=v)}
    S.controles['pend']=lambda v:{f'pend{i}':dict(tomba=round(v*(14 if i<4 else 10)*(1 if i%2 else -1),1)) for i in range(6)}
    S.controles['cucos']=lambda v:{**{f'passaro{i}':dict(z=round(-.20*v,3)) for i in range(4)},**{f'porta_cuco{i}':dict(aberta=int(v>.02)) for i in range(4)}}
    S.controles['riscos']=lambda v:{'bilhetes':dict(riscos=v)}
    S.controles['gancho']=lambda v:{'fone_no_gancho':dict(visivel=bool(v))}
    S.controles['final']=lambda v:{'bilhete_final':dict(visivel=bool(v))}
    return S
def loja(hora=7.97,**k): return dict(dict(hora=hora,pend=0.,cucos=0.,riscos=6,gancho=0,final=0),**k)
