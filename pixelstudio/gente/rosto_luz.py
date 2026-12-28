"""De onde vem a luz no rosto de perto: Close('florista',luz_de='baixo'), 'dir' ou 'esq' (a de sempre, do alto à esquerda da tela).

'baixo' = lanterna no chão, vela na mesa: outros planos no rosto, no nariz e no pescoço, sem mudar a cor. A tinta é à parte (o efeito luz_de_baixo_close do acervo, ou luz=(r, g, b)).
'dir'   = o mesmo desenho com a luz do outro lado, no cabelo, na roupa e na mão também.
A mão e o braço na frente do rosto seguem 'dir', mas não 'baixo': neles a luz continua vindo do alto."""
import numpy as np
LADOS=('esq','dir','baixo')
def confere(quem,de,proprio=False):
    if de not in LADOS: raise ValueError(f'luz_de={de!r}: use {", ".join(map(repr,LADOS))}')
    if proprio and de!='esq': raise ValueError(f'luz_de={de!r}: o close de {quem} tem desenho próprio e só conhece a luz de sempre')
def vira(d):
    """O desenho espelhado e tudo o que se mede nele. Quem é desenhado ao contrário e depois virado fica no lugar certo, com a luz trocada de lado."""
    w=d['img'].shape[1]; c=lambda b:(w-b[2],b[1],w-b[0],*b[3:]) if len(b)>=4 else b; r=dict(d,img=d['img'][:,::-1],m=d['m'][:,::-1],ancora=(w-d['ancora'][0],d['ancora'][1]),maos=tuple(c(b) for b in d['maos']))
    if d.get('rosto'): r['rosto']=c(d['rosto'])
    return r
def de_baixo(s): return s.x.get('luz_de')=='baixo'
def tom(s,m,cx,cy,rx,ry,pal):
    """O de Cabeca.tom, com a luz embaixo."""
    c=s.T.tr([(cx,cy)])[0]; u=(s.T.xx-c[0])/rx/s.T.z; v=(s.T.yy-c[1])/ry/s.T.z; z=np.sqrt(np.clip(1-u*u*.8-v*v*.5,0,1))
    t=.34*z+.62*v-.16*np.abs(u); pal=s.S if pal is None else pal; n=np.digitize(t,(-.55,-.24,.14,.60))
    if s.suf=='_lado' and s.g.get('fem'): n=np.minimum(n,3)      # na mandíbula lisa o tom mais claro virava uma faixa solta
    s.T.pinta(m,pal[n]); return m
def nariz(s):
    T,S=s.T,s.S; s.cam(1.4); c=s.cara; w=s.g.get('nariz',0)
    fem=s.g.get('fem'); esc=np.asarray(S[2]) if not fem else np.asarray(S[2])*.4+np.asarray(S[3])*.6      # no rosto feminino a luz é macia: nada de olheira nem de nariz riscado
    T.pinta(T.mask([(-3.4,-1 if fem else -7),(3.4,-1 if fem else -7),(4.4,4),(4.6+w,9.6),(3,9.4),(0,8),(-3,9.4),(-4.6-w,9.6),(-4.4,4)]),esc,c)      # o alto do nariz fica na sombra
    T.pinta(T.mask([(-6-w,12.4),(-3,10.4),(0,9.8),(3,10.4),(6+w,12.4),(4+w,16),(0,17),(-4-w,16)]),S[4],c)           # e a base, acesa
    T.pinta(T.mask([(-3.6,13.6),(-1.6,13.2),(-1.8,14.8),(-3.4,15)]),S[1],c); T.pinta(T.mask([(1.6,13.2),(3.6,13.6),(3.4,15),(1.8,14.8)]),S[1],c)
    if fem: return
    s.cam(1.15)      # a maçã do rosto faz sombra para cima
    for x0 in(-14.,13.): T.pinta(T.mask([(x0-6,5.),(x0,6.2),(x0+6,5.),(x0+4,7.4),(x0,8.2),(x0-4,7.4)]),S[2],c)
def nariz_lado(s):
    T,S=s.T,s.S; s.cam(1); c=s.cara; n=s.g.get('nariz',0)
    T.pinta(T.mask([(-28.6,-3),(-25,-2),(-26,6),(-29,11),(-33.6-n,10.4),(-30,3)]),S[2],c); T.pinta(T.mask([(-34.4-n,12),(-29,11.6),(-26.4,13.6),(-28.4,16.6),(-33,15.6)]),S[4],c); T.traco([(-25.6,9.4),(-24.2,12),(-25.4,15.4)],S[1],None,c)
    if s.g.get('fem'): return
    T.pinta(T.mask([(-22,4.4),(-15,5.4),(-11,7),(-15,8.),(-21,7.2)]),S[2],c)
def pescoco(c):
    """Depois da roupa: embaixo do queixo, a luz chega primeiro."""
    T,S=c.T,c.S; m=getattr(c,'mp',None)
    if m is None: return
    k=m&np.logical_or.reduce([np.abs(T.img-S[n]).sum(2)<1e-3 for n in range(4)]); cx=T.tr([(44,39)])[0][0]; T.pinta(k,S[3]); T.pinta(k&(np.abs(T.xx-cx)>13),S[2])
