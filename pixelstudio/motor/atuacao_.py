"""Quem está em cena no segundo t de um plano: o que cada um faz, que desenho vira e onde cai na tela, de corpo inteiro (Ator) ou de perto (Close), e a câmera.
Tudo sai do plano (`p`), do segundo (`t`) e do Ator ou Close (`a`, `c`): nada aqui depende do vídeo. As memórias são só para não desenhar duas vezes a mesma coisa."""
import bisect
import numpy as np, formato, efeitos, caixas
from motor import W,H,acaso,reescala
from salas_ import sala
from movimento_ import QPS,valor,_eh_chaves,_na_grade
# corpo e rosto: gente.py e rosto.py -----------------------------------------------------------------------------------
def _gente():
    import gente; return gente
_CACHE={}
def _guarda(k,f,maxi=600):
    if k not in _CACHE:
        if len(_CACHE)>maxi: _CACHE.clear()
        _CACHE[k]=f()
    return _CACHE[k]
ANDAM=('parado','em_pe','falar','andar','andar_devagar','correr','engatinhar')
def _alto(g,quem):
    try: return g.PASSO[quem]['andar']/1.02
    except Exception: return 1.
def corpo(quem,e,**k):
    """Personagem na escala e, pela gente.py (0.6 a 2.0, ou o que ele registrou) e reescalado fora disso."""
    g=_gente(); lo,hi=g.PROPRIOS.get(quem,{}).get('escalas',(.6,2.)); q=min(max(e,lo),hi); q=round(q*40)/40; chave=('corpo',quem,q,repr(sorted(k.items())))
    muda=abs(e/q-1)>.02
    if muda and k.get('boca_nitida') and quem not in g.PROPRIOS: k=dict(k,boca_nitida='depois'); chave=(*chave,'depois')
    d=_guarda(chave,lambda:g.desenha(quem,escala=q,**k))
    if muda:
        r=round(e/q*50)/50
        def f():
            i,m=reescala(d['img'],d['m'],r)
            if d.get('face'): import gente_face; i=gente_face.desenha(i,m,d['face'],r)
            return dict(img=i,m=m,ancora=(d['ancora'][0]*r,d['ancora'][1]*r),cabeca=d.get('cabeca') and tuple(c*r for c in d['cabeca']),maos={a:p and (p[0]*r,p[1]*r) for a,p in (d.get('maos') or {}).items()},caixa=d.get('caixa') and tuple(c*r for c in d['caixa']))
        return _guarda((*chave,r),f)
    return d
_PISCA={}      # {(quem, semente): os segundos do vídeo em que ele pisca}: contar do começo a cada desenho custaria mais quanto mais longe no vídeo
def _piscada(quem,t,semente=0):
    """0 aberto, 1 meio, 2 fechado; a cada 2 a 4,5 s, em hora própria de cada um."""
    L=_PISCA.setdefault((quem,semente),[])
    while not L or L[-1]<=t: L.append((L[-1] if L else 0.)+2.+2.5*acaso(quem,semente,len(L)))
    j=bisect.bisect_right(L,t)-1; d=(t-L[j])*QPS if j>=0 else 3
    return (1,2,1)[int(d)] if d<3 else 0
def _extra(a,t,p):
    """Os argumentos a mais do Ator ou do Close no instante t; mandam nos que o estúdio calcula (piscar=True, por exemplo). Cada mão, pé e acessório de uma lista também anda no tempo."""
    k=valor(a.extra,t,p)
    for n in ('mao','maos','pes','acessorio'):
        if isinstance(k.get(n),list): k[n]=[valor(q,t,p) for q in k[n]]
    return k
def _tomba(i,m,pts,lado):
    """Um quarto de volta exato, sem refazer pixel: a cabeça vai para a direita ('dir') ou para a esquerda. pts = pontos (coluna, linha), que giram junto."""
    h=len(m); i,m=np.rot90(i,-1),np.rot90(m,-1); P=[q and (h-1-q[1],q[0]) for q in pts]
    if lado=='esq': i,m=i[:,::-1],m[:,::-1]; P=[q and (h-1-q[0],q[1]) for q in P]
    return i,m,P
# a câmera e o que cada um faz ----------------------------------------------------------------------------------------
def camera(p,t,S=None):
    S=S or sala(p.sala); c0=S.abertura; c=valor(p.camera,t,p); c={**c}; mira=c.pop('mira',None); na=c.pop('na_tela',formato.escolhe((90,150),(W//2,120))); tr=c.pop('treme',0.); solta=c.pop('encaixa',True); cam=c0.com(**c); zref=4.
    if mira is not None:
        if isinstance(mira,str): a=_ator(p,mira); x,z=a.onde(t,p); mira=(x,valor(a.y,t,p)+1.1,z)
        X,Y,z=cam.ve(mira); cam=cam.mais(cx=na[0]-X if 'cx' not in c else 0,hz=na[1]-Y if 'hz' not in c else 0); zref=max(z,.6)
    if solta: cam=cam.encaixa(zref)
    if tr: k=int(t*QPS); cam=cam.mais(cx=round((acaso('tx',k)*2-1)*tr),hz=round((acaso('ty',k)*2-1)*tr))
    return cam
def _ator(p,n):
    for a in list(p.atores)+list(p.close):
        if a.nome==n or a.quem==n: return a
    raise KeyError(f'ator {n!r} não está no plano; há {[a.nome for a in p.atores]}')
def _boca(p,t,a):
    for F,u in p.falando(t):
        if F.quem in (a.quem,a.nome): return F.boca(u),True
    return 0,False
def nome_acao(x): return x[0] if isinstance(x,tuple) else x
def _acao(p,a,t):
    """(nome da ação no instante t, segundos em que ela começou adiantada)."""
    x=a.acao; ch=x if _eh_chaves(x) else None
    if ch is None or not any(isinstance(k[1],tuple) for k in ch): x=valor(x,t,p); return (x or 'parado',0.) if not isinstance(x,tuple) else (x[0],_adianta(p,a,x,None,0.))
    i=max([j for j,k in enumerate(ch) if p.quando(k[0])<=t+1e-6] or [0]); x=ch[i][1]; return (nome_acao(x) or 'parado',_adianta(p,a,x,ch[:i],p.quando(ch[i][0])))
def _adianta(p,a,x,antes,ini):
    if not isinstance(x,tuple): return 0.
    if len(x)!=2 or not (x[1]=='emenda' or isinstance(x[1],(int,float)) and x[1]>=0): raise ValueError(f"acao={x!r}: use (nome, segundos) ou (nome, 'emenda')")
    if x[1]!='emenda': return float(x[1])
    if not antes: return 0.
    de,u=_parou(p,a,antes,ini); k={q:v for q,v in _extra(a,ini,p).items() if q not in ('de','mix','segue')}
    return _guarda(('emenda',a.quem,de,round(u,3),x[0],repr(sorted(k.items())),valor(a.objeto,ini,p)),lambda:_gente().emenda(a.quem,de,u,x[0],objeto=valor(a.objeto,ini,p),**k))
def _parou(p,a,antes,ini):
    """(ação, segundo dela) em que o ator estava quando a de agora entrou, em `ini`."""
    return nome_acao(antes[-1][1]) or 'parado',max(ini-p.quando(antes[-1][0]),0.)+_adianta(p,a,antes[-1][1],antes[:-1],p.quando(antes[-1][0]))
def _segue(p,a,t):
    """(ação de antes, segundo em que ela parou, segundos desde a troca) enquanto o braço passa de uma ação para a outra com 'emenda'; None fora disso."""
    ch=a.acao
    if not _eh_chaves(ch): return None
    i=max([j for j,k in enumerate(ch) if p.quando(k[0])<=t+1e-6] or [0]); x=ch[i][1]; ini=p.quando(ch[i][0])
    if not i or not isinstance(x,tuple) or x[1]!='emenda' or t-ini>=_gente().PASSA: return None
    return (*_parou(p,a,ch[:i],ini),round(t-ini,3))
def _desde(p,x,t):
    """Começo da ação atual: ações de uma vez contam do quadro-chave."""
    if not _eh_chaves(x): return 0.
    r=0.
    for k in x:
        q=p.quando(k[0])
        if q<=t+1e-6: r=q
    return max(r,0.)
def atua(p,a,t,giro):
    """(acao, segundos dentro dela, vista, espelho) do ator no instante t. Ao andar, a fase vem da distância: o pé não patina."""
    g=_gente(); dt=1/QPS; x1,z1=a.onde(min(t+dt,p.dur),p); x0,z0=a.onde(max(t-dt,0),p); h=min(t+dt,p.dur)-max(t-dt,0); vx,vz=(x1-x0)/h,(z1-z0)/h; v=np.hypot(vx,vz); acao,adianta=_acao(p,a,t); vista=valor(a.vista,t,p); esp=valor(a.espelho,t,p); pr=g.PROPRIOS.get(a.quem); vy=0.
    if acao=='subir_escada': vy=abs(valor(a.y,min(t+dt,p.dur),p)-valor(a.y,max(t-dt,0),p))/h
    if (v>.12 and acao in ANDAM) or vy>.05:
        d=0.; N=max(1,int(t*QPS*2)); f=(lambda u:(valor(a.y,u,p),0.)) if vy>.05 else (lambda u:a.onde(u,p)); q=f(0)
        for i in range(1,N+1): r=f(t*i/N); d+=np.hypot(r[0]-q[0],r[1]-q[1]); q=r
        if acao in ('parado','em_pe','falar'): acao=a.anda if v<(pr['corre'] if pr else 1.9*min(1.,_alto(g,a.quem))) else 'correr'
        P=g.PASSO.get(a.quem,{}) if isinstance(g.PASSO,dict) else {}; passo=P.get(acao,P.get('andar',.9))*a.escala; ta=d/passo*g.acoes_de(a.quem).get(acao,{}).get('dur',.8)
        r=np.radians(giro); lado=vx*np.cos(r)-vz*np.sin(r); fund=vx*np.sin(r)+vz*np.cos(r)
        if vista is None and vy<=.05: vista='lado' if abs(lado)>abs(fund)*(.75 if fund<0 else 1.4) else 'frente' if fund<0 else '3q_costas' if abs(lado)>fund*.3 else 'costas'
        if esp is None and vista in ('lado','3q_costas'): esp=lado>0      # os desenhos de gente.py olham para a esquerda
    else:
        ta=t-(p.quando(a.t0) if a.t0 is not None else _desde(p,a.acao,t))+adianta
        if _boca(p,t,a)[1] and a.fala and not valor(a.objeto,t,p) and vista!='costas': f={'parado':'falar','em_pe':'falar','sentado':'sentado_falar'}.get(acao,acao); acao=f if not pr or f in pr['acoes'] else acao
    return acao,round(ta*48)/48,vista or 'frente',bool(esp)
# o desenho e o lugar dele na tela -----------------------------------------------------------------------------------
def _rumo(p,a,t,giro):
    """Para onde a pessoa vista de cima olha: o rumo em que anda ou, parada, o último em que andou."""
    for i in range(int(t*QPS)+2):
        u=max(t-i/QPS,0.); (x0,z0),(x1,z1)=a.onde(max(u-1/QPS,0),p),a.onde(min(u+1/QPS,p.dur),p); vx,vz=x1-x0,z1-z0
        if np.hypot(vx,vz)>.02: r=np.radians(giro); return float(round(np.degrees(np.arctan2(-(vx*np.cos(r)-vz*np.sin(r)),-(vx*np.sin(r)+vz*np.cos(r))))/5)*5)
    return 0.
def _pose(p,a,t,giro):
    """(argumentos de gente.desenha, vista, está falando) do ator no instante t. A sombra projetada (sombra_.py) desenha com os mesmos."""
    boca,falando=_boca(p,t,a) if a.fala else (0,False); acao,ta,vista,esp=atua(p,a,t,giro); k=dict(vista=vista,acao=acao,t=ta,boca=boca,olhar=tuple(round(q,1) for q in valor(a.olhar,t,p)),piscar=_piscada(a.nome,p.ini+t)==2,expressao=valor(a.expressao,t,p),objeto=valor(a.objeto,t,p),espelho=esp); k.update(_extra(a,t,p))
    if vista=='cima' and 'girar' not in k: k['girar']=_rumo(p,a,t,giro)
    pr=_gente().PROPRIOS.get(a.quem)
    if (not pr or pr['passagem']) and 'de' not in k:      # ação nova na mesma vista: três desenhos de passagem, sem salto
        for i in (1,2,3):
            if t-i/QPS<-1e-6: break
            q=atua(p,a,t-i/QPS,giro)
            if q[2:]!=(vista,esp): break
            if q[0]!=acao: k.update(de=(q[0],q[1]),mix=round((i-.35)/3,2)); break
    q=_segue(p,a,t) if not pr and 'segue' not in k else None
    if q and acao==_acao(p,a,t)[0]: k['segue']=q
    return k,vista,falando
def resolve_ator(p,a,t,cam):
    """Escolhe vista, ação e desenho; devolve o dict que o motor compõe."""
    if not valor(a.visivel,t,p): return None
    x,z=a.onde(t,p); y=float(valor(a.y,t,p)); X,Y,prof=cam.ve((x,y,z))
    if prof<.35: return None
    k,vista,falando=_pose(p,a,t,cam.giro); e=cam.f/prof/63.*a.escala; d=corpo(a.quem,e,**k); r=dict(img=d['img'],m=d['m'],ancora=d['ancora'],p=(x,y,z),ppm=cam.f/prof,sombra=valor(a.sombra,t,p),elipse=True,cabeca=d.get('cabeca'),caixa=d.get('caixa'),vista=vista,entra_em_cena=a.entra_em_cena,quem=a.quem,nome=a.nome,dz=a.dz,cor=a.cor if a.luz is None else a.luz,maos=d.get('maos'),fala=falando)
    if a.deita: M=r['maos'] or {}; r['img'],r['m'],(c_,*q)=_tomba(r['img'],r['m'],[r['cabeca'],*M.values()],a.deita); r.update(cabeca=c_,caixa=None,maos=dict(zip(M,q)),ancora=(r['m'].shape[1]/2,r['m'].shape[0]))      # a âncora vira o meio de baixo do corpo deitado
    if a.deita or vista=='cima': r['apoio']=y      # visto de cima, o chão em que ele está não corta o desenho
    return r
def _onde_close(p,c,t):
    """(x, y, escala) do Close no instante t. Deitada: um rosto ocupa meia largura; dois dividem a tela; de três em diante, e na faixa baixa da divisão 'h', o rosto é menor."""
    X,Y,e=_na_grade(c.x,valor(c.x,t,p)),_na_grade(c.y,valor(c.y,t,p)),valor(c.escala,t,p)
    if None not in (X,Y,e): return X,Y,e
    A=caixas._pedaco(p,t); L=[q for q in p.close if q.x is None]; n=max(len(L),1); baixa=A.alt<H
    if e is None: e=1.5 if A.larg/n>=150 and not baixa else 1. if A.alt>=120 else .75
    if X is None: X=A.x0+A.larg*(2*(L.index(c) if c in L else 0)+1)/(2*n)-(48*e if c.deitado=='dir' else -48*e if c.deitado=='esq' else 0)      # deitado, quem fica no meio é o rosto, e não o pescoço
    if Y is None: Y=A.y0+(A.alt*.45 if c.deitado else min(A.alt*.88,110*e) if baixa else 184+(e-1.5)*97)      # o alto da cabeça sempre na mesma linha e o queixo acima da área da legenda
    return X,Y,e
def _busto(p,c,t):
    """(img, m, coluna, linha, {'maos', 'rosto'} em pixels da tela) do Close no instante t. O dict vem vazio quando não há mão nem corpo deitado."""
    import rosto
    boca,fal=_boca(p,t,c) if c.fala else (0,False); k=dict(vista=valor(c.vista,t,p),boca=boca,olhar=tuple(round(q,1) for q in valor(c.olhar,t,p)),piscar=_piscada(c.nome,p.ini+t),expressao=valor(c.expressao,t,p),cabeca=tuple(int(round(q)) for q in valor(c.cabeca,t,p)),t=round(t*QPS)/QPS,espelho=c.espelho,falando=fal); k.update(_extra(c,t,p))
    if c.deitado and k.get('mao'): k['mao']=[{'lado':'esq' if c.vista=='frente' and not c.espelho else 'dir',**(dict(pose=q) if isinstance(q,str) else q)} for q in (k['mao'] if isinstance(k['mao'],(list,tuple)) else [k['mao']]) if q]      # deitado, gesticula o braço que está por cima
    X,Y,e=_onde_close(p,c,t); e=round(e*50)/50
    if _gente().PROPRIOS.get(c.quem,{}).get('close'): k['perto']=k.get('perto',1.)*e; e=1.      # quem se desenha em qualquer escala não tem o pixel ampliado
    chave=('rosto',c.quem,repr(sorted(k.items()))); d=_guarda(chave,lambda:rosto.busto(c.quem,**k),120); i,m,(ax,ay)=d['img'],d['m'],d['ancora']
    if abs(e-1)>.01: i,m=_guarda((*chave,e),lambda:reescala(i,m,e),120); ax,ay=ax*e,ay*e
    luz=c.cor if c.luz is None else valor(c.luz,t,p); mede={}
    if luz is not None and len(luz): i=np.clip(i*np.array(luz,float),0,1)
    cx=[tuple(q*e for q in b) for b in ((d['rosto'],*d['maos']) if d.get('rosto') else ())]
    if formato.HORIZONTAL and not cx and not c.deitado: b=max(int(ay-8*e),1); o=np.where(m[:b].any(0))[0]; cx=[(o.min(),np.where(m.any(1))[0][0],o.max(),b)] if len(o) else []      # do cabelo ao queixo, na escala em que saiu
    if c.deitado:
        if not cx: l,o=np.where(m); n=l.min()+int(70*e); o=o[l<n]; cx=[(o.min(),l.min(),o.max(),n)]
        falta=int(np.ceil((X if c.deitado=='dir' else W-X)+ay-len(m)))+2      # o corpo sai pelo lado oposto ao da cabeça
        if falta>0: i=np.concatenate([i,i[-1:].repeat(falta,0)]); m=np.concatenate([m,m[-1:].repeat(falta,0)])
        i,m,q=_tomba(i,m,[(ax,ay)]+[v for b in cx for v in (b[:2],b[2:])],c.deitado); (ax,ay),q=q[0],q[1:]; cx=[(min(u[0],v[0]),min(u[1],v[1]),max(u[0],v[0]),max(u[1],v[1])) for u,v in zip(q[::2],q[1::2])]
    x0,y0=int(round(X-ax)),int(round(Y-ay))
    if cx: cx=[(b[0]+x0,b[1]+y0,b[2]+x0,b[3]+y0) for b in cx]; mede=dict(rosto=cx[0],maos=cx[1:])
    if c.deitado: return i,m,x0,y0,mede
    if y0+len(m)<H: k_=H-y0-len(m); i=np.concatenate([i,i[-1:].repeat(k_,0)]); m=np.concatenate([m,m[-1:].repeat(k_,0)])      # o busto acaba antes da tela: continua a roupa
    return i,m,x0,y0,mede
def onde_estao(p,t):
    """Quem está em cena no instante t e onde, com a mesma forma do info de cena(), sem desenhar o lugar."""
    t=min(max(t,0),p.dur-1e-6)
    if p.quadros: return dict(quadros=[onde_estao(q,t) for q in p.quadros],janelas=efeitos.janelas(len(p.quadros),p.divisao,[caixas._centro(q,t) for q in p.quadros]))
    info=dict(atores=[],cam=None)
    if p.sala is not None: S=sala(p.sala); info['cam']=cam=camera(p,t,S); info['atores']=[q for q in (resolve_ator(p,a,t,cam) for a in p.atores) if q]
    for c in p.close:
        if valor(c.visivel,t,p): _,m,x0,y0,mede=_busto(p,c,t); info['atores'].append(dict(nome=c.nome,close=True,tela=(x0,y0,m),**mede))
    return info
