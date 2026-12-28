"""Personagens de corpo inteiro em pixel art. Nomes, ações, exemplos e limites em GENTE.md.

    from gente import desenha, ACOES, PASSO, em
    d=desenha('lotus',vista='lado',acao='andar',t=.25,boca=2,espelho=True)   # d['img'], d['m'], d['ancora'], d['maos']
"""
import os,sys
import numpy as np
from collections import OrderedDict
from gente_tela import Tela,RAMPA,hexs,Y0
from gente_corpo import BASE,TETA,mao,dedos_na_borda,Esq,entre,monta_pessoa,desenha_tronco,cos_cinto,INK,CX
from gente_cabeca import desenha_cabeca,PARECIDA
from gente_elenco import ELENCO,PROPRIOS,registra_proprio
from gente_poses import A as _A,NOMES,SEGURA,lerp,sua,respira,em_pe,segundo,_cruza,um,dois,_vivo
import gente_objetos as go, gente_elenco, gente_poses
from gente_veste import VESTE,canais,vestido,desenha_vestes
from gente_gato import desenha_gato
CASA=('lotus','pixel','atomx','shiva','irisac','lotus_b')
QUEM=()      # todo mundo: as pessoas e quem tem desenho próprio (_atualiza)
VISTAS=('frente','lado','costas','3q_costas')
DE_CIMA='cima'      # a quinta vista: gente_cima.py. Fica fora de VISTAS porque nem toda peça de roupa e enfeite a tem
EXPRESSOES=('neutro','feliz','preocupado','surpreso','bravo','cansado','confiante','desconfiado','rindo','segurando_riso','emocionado','faroeste','culpado')      # as mesmas do close
def expressoes():
    """As de agora: a da história, que diz em gente_cabeca.PARECIDA com qual das de casa o rosto pequeno se parece, vale como as outras."""
    return (*EXPRESSOES,*(e for e in PARECIDA if e not in EXPRESSOES))
ACOES={'parado':dict(dur=3.2,repete=True,nota='a pose aprovada de cada um (t=0 difere do desenho original em 2 a 10 pixels)'),**{k:dict(dur=v['dur'],repete=v['repete'],nota=v['nota']) for k,v in _A.items()}}
ACOES_GATO={'parado':dict(dur=3.,repete=True),'andar':dict(dur=.8,repete=True),'correr':dict(dur=.5,repete=True),'sentado':dict(dur=6.6,repete=True),'deitado':dict(dur=3.4,repete=True),'dormindo':dict(dur=3.4,repete=True),'pular':dict(dur=.75,repete=False),'caixa':dict(dur=3.,repete=True),'susto':dict(dur=.5,repete=True)}
def _passo(acao,quem): return round(_A[acao]['passo']*ELENCO[quem].get('alt',1.),3)
# metros por ciclo de cada pessoa e ação; velocidade = PASSO/ACOES[acao]['dur']
PASSO={q:{a:_passo(a,q) for a,v in _A.items() if v['passo']} for q in ELENCO}
def _atualiza():
    """Ação ou pessoa registrada depois daqui (outro arquivo do acervo, ou o vídeo) entra nas mesmas listas."""
    global QUEM; QUEM=(*ELENCO,*PROPRIOS); PASSO.update({q:v['passo'] for q,v in PROPRIOS.items()})
    for k,v in _A.items(): ACOES.setdefault(k,dict(dur=v['dur'],repete=v['repete'],nota=v['nota']))
    for q in ELENCO:
        for a,v in _A.items():
            if v['passo']: PASSO.setdefault(q,{}).setdefault(a,_passo(a,q))
gente_elenco.AO_REGISTRAR.append(_atualiza); gente_poses.AO_REGISTRAR.append(_atualiza)
def _gato(vista,acao,t,boca,olhar,piscar,expressao,objeto,escala,espelho,x):
    if acao not in ACOES_GATO: raise ValueError(f'o gato não faz {acao}: {tuple(ACOES_GATO)}')
    T=Tela(escala); desenha_gato(T,acao,t,x,espelho,piscar); img,m,a,o=T.recorta(); return dict(img=img,m=m,ancora=a,maos={},cabeca=None)
registra_proprio('gato',corpo=_gato,acoes=ACOES_GATO,passo={'andar':.172,'correr':.291},corre=.45)
def existe(quem): return quem in ELENCO or quem in PROPRIOS      # pergunta na hora: um vídeo pode pôr gente direto em ELENCO, sem passar pelo registro que refaz QUEM
def acoes_de(quem):
    """As ações que este personagem faz: {nome: dict(dur, repete)}."""
    return PROPRIOS[quem]['acoes'] if quem in PROPRIOS else ACOES
def __getattr__(n):
    if n=='OBJETOS': return tuple(sorted(SEGURA))      # na hora: um arquivo de objetos na mão pode chegar depois
    raise AttributeError(n)
SO_DE_LADO={'engatinhar'}
SENTA_FRENTE=.30   # em 'sentar' a pessoa começa em pé esta distância (m) à frente da âncora; em 'levantar', termina nela
_PARADO={'belt':lambda:dict(me=(-3.,-29.5,12),ce=(-1,-.1,-.3),he='plana',fe=1),'laptop':lambda:dict(me=(-12.5,-27,11),ce=(-.9,-.4,-.9),he='segura',fe=1,obj='notebook',obj_L='e'),'cross':lambda:dict(_cruza(),cruzado=True),
 'tool':lambda:dict(me=(-22,-3,9),ce=(-.7,-1,-.4),he='segura',fe=1,obj='chave_fenda',obj_L='e')}
def _pose(quem,c,acao,t,x):
    acao=NOMES.get(acao,acao)
    if acao=='parado':
        P=em_pe(t,c,x); ob=x.get('objeto')
        if ob and ob!='nenhum': P=_A['segurar']['f'](t,c,x)
        elif not ob and c.get('pose') in _PARADO: P.update(_PARADO[c['pose']]())
    else:
        if acao not in _A: raise ValueError(f'ação desconhecida: {acao}. Existem: {", ".join(sorted(ACOES))}')
        v=_A[acao]; t=max(t,0.); P=v['f'](t if v['repete'] else min(t,v['dur']+max(0,t-v['dur'])),c,x)
    if x.get('objeto2'): P=segundo(P,x['objeto2'])
    return canais({**BASE,**P},x)
def _original(T,quem,c,t,espelho,boca,olhar,piscar,expr):
    """Os polígonos do desenho aprovado, na mesma ordem. Só o que respira se move: ombros, braços e cabeça sobem 1 px."""
    s=-1 if espelho else 1; b=respira(t)>.5; b2=respira(t-.16)>.5; u=1/T.E
    def V(x,y): k=(1. if y<62 else 0.) if b else 0.; return (CX+s*(x-CX),y-k*u)
    N=lambda pts:[V(*p) for p in pts]
    def part(pts,r,sh=0.,folds=(),lift=0.): return T.poli(N(pts),r,sh,[N(f) for f in folds],lift)
    def px(pts,cor): T.px([tuple(np.floor(np.array(V(a+.5,l+.5))+1e-6)) for a,l in pts],cor)
    top,pele,pa=c['top'],c['skin'],c['pants']; S=RAMPA[pele]; longa=c['sleeve']=='long'; pose=c['pose']; k=c['kind']
    part([(45,72),(56,72),(57,90),(56.5,104),(56,120),(47.5,120),(47.5,104),(45,88)],pa,.24,[[(49,96),(53,94)],[(49,99),(54,98)],[(50,113),(54,112)],[(49,117),(54,117)],[(47,80),(52,77)]])
    part([(33,72),(46,72),(46,86),(43,104),(41,120),(32.5,120),(32,104),(32.5,90)],pa,0,[[(34,95),(38,97)],[(35,99),(40,98)],[(34,113),(38,114)],[(33,117),(39,117)],[(40,80),(44,77)],[(44,78),(45,86)]])
    part([(48,120),(56,120),(58.5,124),(59,128),(47,128),(47,124)],c['shoe'],.12); part([(33,120),(41,120),(41.5,128),(26,128),(26,126),(31,123)],c['shoe'],0)
    sola=RAMPA['shoe'][0] if c['shoe']!='sneak' else RAMPA['red'][2]
    for a,z in((26,42),(47,59)):
        x0,x1=sorted((V(a,127)[0],V(z,127)[0])); T.risca([(x0+.01,128-u*.5),(x1-u*.5,128-u*.5)],sola)
    if pose in('belt','laptop','tool'):
        if longa: part([(55,41),(60,42),(64,46),(65,50),(66.5,62),(66,76),(60,76),(59,62),(57,52)],top,.34,[[(60,58),(65,56)],[(60,61),(66,61)],[(61,70),(65,69)]])
        else: part([(59,54),(65,54),(66,64),(64.5,76),(60.5,76),(59.5,66)],pele,.34); part([(55,41),(60,42),(64,46),(65.5,50),(66,57),(58,57)],top,.34,[[(60,50),(65,49)]])
        part([(60,76),(65,76),(65.5,80),(64,84),(61,84),(59.5,80)],pele,.18); px([(63,y) for y in range(80,84)],S[1])
    part([(39,34),(49,34),(50,41),(38,41)],pele,.30)
    E=type('E',(),dict(c=c,esp=s,P=dict(BASE)))(); desenha_tronco(T,E,'frente',V)
    if k=='polo':
        for x_ in range(25,33):
            q=np.floor(np.array(V(x_+.5,57.5))+1e-6); l,cc=int((q[1]+.5+34)*T.E),int((q[0]+.5+46)*T.E)
            if T.m[l,cc] and T.img[l,cc,0]<.2: px([(x_,57)],RAMPA['red'][2])
        px([(x_,56) for x_ in range(58,66)],RAMPA['red'][1])
    if k in('polo','tee'):
        px([(x_,y) for x_ in range(33,36) for y in(74,75)],RAMPA['shoe'][3]); px([(x_,y) for x_ in range(36,57) for y in(74,75)],RAMPA['shoe'][1]); px([(x_,y) for x_ in(43,44,45) for y in(74,75)],hexs('#8A8069')[0])
    if pose=='belt':
        if longa: part([(32,40),(37,42),(35,52),(30,60),(40,66),(40,72),(28,68),(23.5,61),(26,50)],top,-.02,[[(26,58),(31,61)],[(27,62),(32,63)],[(33,66),(34,70)]])
        else: part([(26,54),(32,55),(31,60),(41,66),(40,71),(28,67),(24,61)],pele,-.04,[[(27,64),(33,66)]]); part([(32,40),(37,42),(35,52),(33,58),(24.5,56),(27,48)],top,-.02,[[(27,51),(32,52)]])
        part([(38,65),(44,66),(45,70),(43,73),(38,72)],pele,-.05); px([(x_,71) for x_ in range(40,44)],S[1])
    if pose=='tool':
        part([(32,40),(37,42),(35,52),(32,61),(27,66),(22,62),(25,50)],top,-.02,[[(26,52),(32,54)],[(25,58),(31,60)]]); part([(23,62),(29,66),(27,54),(25,48),(20,49),(21,56)],top,-.10,[[(21,55),(26,55)]])
        px([(21,y) for y in range(31,43)],hexs('#C9C4B0')[0]); px([(22,y) for y in range(31,43)],hexs('#8A877C')[0]); part([(20,42),(24,42),(24,48),(20,48)],'red',-.1); part([(19,44),(25,43.5),(26,49),(20,50)],pele,-.08); px([(x_,46) for x_ in range(20,25)],S[1]); part([(20.5,50),(23.5,50),(23.5,53),(20.5,53)],'red',.1)
    if pose=='laptop':
        part([(20,58),(38,55),(39,69),(21,72)],'grey',-.08); part([(21.5,59.5),(36.8,57),(37.5,67.5),(22.5,70)],'slate',.1); px([(29,62),(30,62),(29,63),(30,63)],RAMPA['red'][3])
        part([(26,54),(32,55),(30,66),(36,69),(35,74),(25,71),(23.5,62)],pele,-.04); part([(32,40),(37,42),(35,52),(33,58),(24.5,56),(27,48)],'white',-.02,[[(27,51),(32,52)]]); part([(33,68),(38,67),(39,71),(36,74),(33,73)],pele,-.1)
    if pose=='cross': bracos_cruzados(T,V,c)
    if quem=='lotus':
        px([(61,59),(62,60),(63,59),(61,62),(62,63),(63,64),(64,61),(61,66),(63,67),(62,69),(61,71),(63,71),(62,73)],INK); px([(x_,y) for x_ in range(60,65) for y in(74,75)],hexs('#A9A595')[0]); px([(62,74),(62,75)],RAMPA['shoe'][1])
    if quem=='lotus_b':
        g=np.random.default_rng(11); g.random((136,88)); px([tuple(q) for q in g.integers([60,58],[65,76],(26,2))],INK*.8); px([(28,62),(29,64),(31,64),(33,66),(35,66),(30,66),(37,68),(32,63)],INK)
    if quem=='pixel': px([(26,60),(27,62),(25,63),(27,65),(26,67),(28,68)],INK)
    y=36-(u if b2 else 0.); desenha_cabeca(T,quem,c,44.5 if T.E!=1 or not espelho else 44.5,y,'frente',boca,olhar,piscar,expr,espelho=espelho)
    f=lambda a,l: T.tela(*V(a,l)); return dict(V=V,cabeca=np.array([44.5,y]),maos={'e':np.array(V(*{'belt':(42,69),'laptop':(36,70),'cross':(37,57),'tool':(22,47)}[pose])),'d':np.array(V(*((60,59) if pose=='cross' else (62.5,80))))})
def bracos_cruzados(T,V,c):
    """Os braços cruzados do desenho aprovado."""
    top,pele=c['top'],c['skin']; S=RAMPA[pele]; longa=c['sleeve']=='long'; N=lambda pts:[V(*p) for p in pts]; an=np.round(np.array(V(44.5,56))-np.array([44.5,56])); curta='black' if c['kind']=='vest' else top; lt=top if longa else pele
    def part(pts,r,sh=0.,folds=()): return T.poli(N(pts),r,sh,[N(f) for f in folds],anc=tuple(an))
    def px(pts,cor): T.px([tuple(np.floor(np.array(V(a+.5,l+.5))+1e-6)) for a,l in pts],cor)
    part([(55,41),(60,42),(63,45),(65,52),(65,60),(60,64),(54,63),(55,54)],top if longa else curta,.28,[[(60,56),(64,58)]]); part([(35,41),(30,42),(27,45),(25,52),(24.5,60),(29,64),(36,63),(35,54)],top if longa else curta,-.02,[[(26,55),(31,57)]])
    part([(33,58),(52,53),(56,56),(55,60),(36,64)],lt,.16,[[(40,60),(50,57)]]); part([(28,57),(33,56),(52,60),(58,59),(59,63),(54,66),(34,66),(27,63)],lt,-.02,[[(34,63),(44,65)],[(48,62),(55,63)]])
    part([(33,54.5),(37,53.5),(39,58),(35,60)],pele,-.12); part([(56,57),(61,54),(63,57),(61,62),(57,63)],pele,.02); px([(x,58) for x in range(58,61)],S[1]); px([(x,60) for x in range(58,61)],S[1])
    if not longa: T.risca(N([(28,64),(36,66),(54,66)]),S[1])
def _spec(quem,x):
    c=dict(ELENCO[quem])
    if 'cores' in c: c['top']=c['cores'][int(x.get('camisa',x.get('cor',0)))%3]
    r=x.get('roupa')
    if r=='paleto': c.update(paleto=True,sleeve='long',manga='jacket')
    if r=='gravata': c.update(gravata=True)
    if r=='avental': c.update(avental=True)
    if quem=='crianca' and x.get('capuz')=='baixo': c.update(cabeca='mae',cap=None,dino=None)
    if x.get('sem_flor'): c['sem_flor']=True
    if x.get('boca_nitida'): c['nitido']=True
    if x.get('bigode') not in (None,'caido'): raise ValueError(f"bigode={x['bigode']!r}: use 'caido' ou None")
    if x.get('bigode'): from gente_cabeca import bigode_caido; c['cabeca']=bigode_caido(c.get('cabeca',quem))
    return c
def _palavras(c):
    """Os nomes escritos entre aspas num código e no que há dentro dele."""
    for v in c.co_consts:
        if isinstance(v,str) and v.isidentifier(): yield v
        elif isinstance(v,(tuple,frozenset)): yield from (w for w in v if isinstance(w,str) and w.isidentifier())
        elif hasattr(v,'co_consts'): yield from _palavras(v)
_SABE=[0,frozenset()]
def conhecidos():
    """Os nomes que o desenho lê de **extra. Saem do próprio código (corpo, objetos, gato e cada ação, também a de um vídeo): ação nova não precisa de lista."""
    if _SABE[0]!=len(_A):
        fs=[f for n in ('gente','gente_corpo','gente_cabeca','gente_cima','gente_objetos','gente_poses','gente_gato') if n in sys.modules for f in vars(sys.modules[n]).values()]
        mods={getattr(v['f'],'__module__',None) for v in _A.values()}; fs+=[v['f'] for v in _A.values()]+[f for n in mods if n in sys.modules for f in vars(sys.modules[n]).values()]
        _SABE[:]=len(_A),frozenset(w for f in fs if hasattr(f,'__code__') for w in _palavras(f.__code__))
    return _SABE[1]
def _confere_extra(quem,x):
    sabe=PROPRIOS.get(quem,{}).get('opcoes'); sabe=conhecidos()|VESTE.keys() if sabe is None else {*sabe,'de','mix'}
    if quem in PROPRIOS and 'boca_nitida' in x: raise ValueError(f'boca_nitida: {quem} tem desenho próprio, e a boca é a dele')
    for k in x:
        if k not in sabe:
            import difflib; q=difflib.get_close_matches(k,sorted(sabe|{'vista','acao','expressao','olhar','objeto','escala','espelho','pos','visivel','sombra','fala','anda','deita','luz'}),1,.7)
            raise ValueError(f"{quem}: argumento desconhecido: {k}={x[k]!r}. {f'Você quis dizer {q[0]}=?' if q else 'Nenhuma ação, roupa ou objeto o lê.'}")
_CACHE=OrderedDict(); LIMITE=400      # uns quatro planos de duas pessoas: num vídeo longo, guardar mais só ocupa memória em cada processo que desenha
def _chave(v):
    if isinstance(v,dict): return tuple(sorted((k,_chave(z)) for k,z in v.items()))
    if isinstance(v,(list,tuple)): return tuple(_chave(z) for z in v)
    if isinstance(v,(float,np.floating)): return round(float(v),3)
    return v
def desenha(quem,vista='frente',acao='parado',t=0.,boca=0,olhar=(0,0),piscar=False,expressao='neutro',objeto=None,escala=1.,espelho=False,**extra):
    """Um desenho. Devolve dict(img, m, ancora, maos, cabeca); coordenadas (coluna, linha) dentro de img; ancora = chão entre os pés.
    O resultado vem de cache: não escreva em cima dele, copie."""
    if .97<=escala<=1.03: escala=1.   # perto de 1 vale o desenho aprovado, pixel a pixel (erro de até 3 px na altura)
    k=_chave((quem,vista,acao,t,boca,olhar,piscar,expressao,objeto,escala,espelho,extra))
    if k in _CACHE: _CACHE.move_to_end(k); return _CACHE[k]
    if extra: _confere_extra(quem,extra)
    r=_desenha(quem,vista,acao,float(t),boca,olhar,piscar,expressao,objeto,float(escala),espelho,extra); _CACHE[k]=r
    if len(_CACHE)>LIMITE: _CACHE.popitem(last=False)
    return r
def pisca(t,semente=0):
    """Piscar natural: a cada 2,5 a 4 s, por 2 desenhos."""
    p=(t+semente*1.37)%6.7; return p<.17 or 2.9<p<3.07 or 3.25<p<3.36
def _desenha(quem,vista,acao,t,boca,olhar,piscar,expr,objeto,E,espelho,x):
    if vista not in (*VISTAS,DE_CIMA): raise ValueError(f'vista desconhecida: {vista}')
    if expr not in (EXPRESSOES if quem in PROPRIOS else expressoes()): raise ValueError(f'expressão desconhecida: {expr}')
    if piscar=='auto': piscar=pisca(t,sum(map(ord,quem))%5)
    acao=NOMES.get(acao,acao)
    if quem in PROPRIOS: return PROPRIOS[quem]['corpo'](vista,acao,t,boca,olhar,piscar,expr,objeto,E,espelho,x)
    T=Tela(E)
    if quem not in ELENCO: raise ValueError(f'não conheço {quem}: {QUEM}')
    if objeto and objeto!='nenhum' and objeto not in SEGURA: raise ValueError(f'objeto desconhecido: {objeto}. Existem: {tuple(sorted(SEGURA))}')
    if acao in SO_DE_LADO and vista not in('lado','3q_costas',DE_CIMA): raise ValueError(f"{acao} só existe em vista='lado' (de frente o corpo encobre a si mesmo)")
    c=_spec(quem,x); y=dict(x,vista=vista,objeto=None if objeto=='nenhum' else objeto)
    pose_px=dict(y,objeto=objeto); acima=np.array([0,-10.])
    orig=vista=='frente' and acao=='parado' and quem in CASA and not objeto and not any(x.get(k_) for k_ in('de','girar','roupa','objeto2')) and not vestido(x)
    if orig:
        info=_original(T,quem,c,t,espelho,boca,olhar,piscar,expr); 
        go.enfeites(T,info,quem,c,x,'frente',espelho)
    else:
        P=_pose(quem,c,acao,t,pose_px if acao=='parado' else y)
        if x.get('de'):  # mistura com outra ação: transição sem salto
            a0,t0=x['de']; u=sua(float(x.get('mix',1.))); Q=_pose(quem,c,a0,t0,dict(pose_px)); P={k:(lerp(Q.get(k,BASE.get(k)),P.get(k,BASE.get(k)),u) if k in Q or k in P else None) for k in set(P)|set(Q)}
            H=(Q.get('qy') is None)!=(P.get('qy') is None)
            if u<1 and ((_pose(quem,c,a0,t0,pose_px).get('qy') is None)!=(_pose(quem,c,acao,t,y).get('qy') is None)):
                from gente_poses import alto; q0=_pose(quem,c,a0,t0,pose_px)['qy']; q1=_pose(quem,c,acao,t,y)['qy']; P['qy']=lerp(alto(c) if q0 is None else q0,alto(c) if q1 is None else q1,u)
        if x.get('segue') and x['segue'][2]<PASSA: P['rumos']=passa(quem,c,acao,t,x,y)
        P['teta']=0. if vista==DE_CIMA else TETA[vista] if not (vista=='frente' and acao in('andar','andar_devagar','correr')) else 8.
        if x.get('girar'): P['teta']+=x['girar']
        if P.get('bo') is not None and not boca: boca=P['bo']
        if P.get('olh') is not None and tuple(olhar)==(0,0): olhar=P['olh']
        for k_ in('cabeca_vista',): 
            if x.get(k_): P['vista_cab']=x[k_]
        if 'cabeca_espelho' in x: P['esp_cab']=x['cabeca_espelho']
        if P.get('vira_cab') and 'cabeca_espelho' not in x: P['esp_cab']=True
        if x.get('cabeca_baixa') is not None: P['cabv']=x['cabeca_baixa']
        if espelho: olhar=olhar
        P['itens']=x.get('itens'); ob=P.get('obj'); L_ob=P.get('obj_L') or 'd'; info={}; meio=P.get('abraca'); atras=vista in('costas','3q_costas'); grande=go.vezes(x.get('mostra')); espera=[]
        def na_mao(L,h2,c2,e):
            n,quem_=(ob,L in L_ob) if ob and ob not in go.DUAS and ob!='escada' and L in L_ob else (P.get('obj2'),L=='e')
            if not n or not quem_ or meio and n==ob: return
            if grande and not atras and vista!=DE_CIMA: espera.append((n,L,h2,c2,e)); return      # maior que o normal: sai por último, com a mão por cima
            go.na_mao(T,e,n,L,h2,c2,t,P)
        def gancho(fase,i):
            info.update(i); e=i['E']
            if P.get('volta') is not None:      # abraço em volta: o braço de lá está atrás do que ele abraça; dele só se veem os dedos na borda
                L=min('ed',key=lambda q:e.tela(e.br[q][0])[1])
                if fase=='fundo': i['pula']={L}
                if fase=='frente' and P['volta'] and P['volta'][1]-e.br[L][0][2]<=sum(e.lb)+PALMA*e.fp: i['maos'][L]=dedos_na_borda(T,e,*P['volta'],c['skin'])
            if fase=='corpo' and c.get('avental') and vista!=DE_CIMA: go.avental_extra(T,i['V'],vista if vista in('frente','lado') else 'costas')
            if ob in go.DUAS and fase==('atras' if vista in('costas','3q_costas') else 'frente' if ob=='gato' else 'corpo'):
                go.nas_duas(T,e,ob,t,P)
                if ob=='gato': h2,c2=e.tela(e.br['d'][2])[0],e.tela(e.br['d'][1])[0]; mao(T,e,h2,c2,'segura',c['skin'],.14)
            if ob=='escada' and fase==('cabeca' if vista!='lado' else 'corpo'): go.escada_ombro(T,e,t)
            if ob and meio and ob not in go.DUAS and ob!='escada' and fase==('atras' if atras else 'corpo'): go.no_peito(T,e,ob,meio,t,P,grande)
            if fase=='frente':
                for n,L,h2,c2,e2 in espera: go.maior(T,h2,grande,lambda F:go.na_mao(F,e2,n,L,h2,c2,t,P)); mao(T,e2,h2,c2,'segura',c['skin'],.05)
            if vista==DE_CIMA: return
            if fase=='cabeca': go.enfeites(T,i,quem,c,x,vista,espelho)
            if fase=='corpo' and P.get('cruzado') and vista=='frente' and c.get('alt',1.)>.9 and c.get('larg',1.)>=.95: bracos_cruzados(T,i['V'],{**c,'top':c.get('manga',c['top'])}); i['pula']={'e','d'}
            desenha_vestes(T,i,fase,P)
            if fase=='frente' and P.get('so_de_cima') is not None: T.m[max(0,int(round((i['cabeca'][1]+P['so_de_cima']-Y0)*T.E))):]=False      # soterrado, na água: some o que está abaixo desta altura, contada do pé da cabeça
        c['_mao']=na_mao
        if vista==DE_CIMA: from gente_cima import monta_cima; P['rosto_cima']=float(x.get('rosto') or 0.); monta_cima(T,quem,c,P,espelho,piscar,expr,gancho,boca)
        else: monta_pessoa(T,quem,c,P,vista,espelho,boca,olhar,piscar,expr,gancho)
        if abs(P['cabi'])>60: g_=np.radians(P['cabi']*info['E'].esp); acima=np.array([10*np.sin(g_),-10*np.cos(g_)])      # deitado: o meio do rosto fica ao lado do pescoço, e não em cima
    img,m,a,o=T.recorta(); f=lambda p:(float((p[0]+46)*E-o[0]),float((p[1]+34)*E-o[1])); M=info['maos']; F=getattr(T,'face',None); mais={}
    if F:      # boca_nitida: 'depois' = quem vai reduzir o desenho põe a face no fim, no tamanho final (gente_face.py)
        q=lambda v:(v[0]-o[0],v[1]-o[1],*v[2:]); F=dict(F,olhos=[q(v) for v in F['olhos']],boca=F['boca'] and q(F['boca']))
        if x['boca_nitida']=='depois': mais['face']=F
        else: import gente_face; img=gente_face.desenha(img,m,F)
    return dict(**mais,img=img,m=m,ancora=a,maos={'esq':f(M['e']) if 'e' in M else None,'dir':f(M['d']) if 'd' in M else None},cabeca=f(info['cabeca']+acima))
def emenda(quem,de,t,acao,**x):
    """O segundo de `acao` em que os braços e o quadril estão mais perto de onde a ação `de` os deixou no segundo t dela: começando ali, o braço não desce e sobe de novo.
    Só olha os primeiros 70% da ação, para ela ainda acontecer. Empate: o mais cedo."""
    if quem in PROPRIOS: return 0.
    c=_spec(quem,x); y=dict(x,vista=x.get('vista','frente'),objeto=None if x.get('objeto')=='nenhum' else x.get('objeto')); d=ACOES[NOMES.get(acao,acao)]['dur']
    def onde(a,u):
        a=NOMES.get(a,a); e=Esq(c,_pose(quem,c,a,u,dict(y,objeto=x.get('objeto')) if a=='parado' else y),20.,False); return np.concatenate([e.br['e'][2],e.br['d'][2],.6*np.array(e.br['e'][1]),.6*np.array(e.br['d'][1]),e.Q])
    fim=onde(de,t); return min((round(float(np.linalg.norm(onde(acao,u)-fim)),2),round(float(u),3)) for u in np.arange(0,d*.7+1e-6,1/24))[1]
PALMA=6.      # do pulso à dobra dos dedos, em px do corpo
PASSA=.5
def passa(quem,c,acao,t,x,y):
    """{'e','d'}: rumo do braço e do antebraço, no referencial do tronco, enquanto uma ação continua a outra: x['segue']=(ação de antes, segundo em que ela parou, segundos desde a troca).
    Ombro e cotovelo giram direto da pose de antes para a que a nova ação tem no fim da passagem; seguir o caminho dela, feito para quem começa de braço baixo, levava a mão por cima da cabeça."""
    de,t0,u=x['segue']; r=sua(u/PASSA)
    def rumos(a,q):
        P=_pose(quem,c,NOMES.get(a,a),q,y); e=Esq(c,P,20.,False); M=np.array([e.R1(np.eye(3)[i]) for i in range(3)])
        return {L:[M@((B-A)/np.linalg.norm(B-A)) for A,B in ((O,C),(C,H))] for L,(O,C,H) in e.br.items()}
    a,b=rumos(de,t0),rumos(acao,t+PASSA-u); return {L:tuple(entre(p,q,r) for p,q in zip(a[L],b[L])) for L in a}
def em(roteiro,t,passagem=.25):
    """roteiro = [(início, ação, {opções})]. Devolve os argumentos de desenha() no instante t, com a troca de ação suavizada."""
    i=max([k for k,r in enumerate(roteiro) if r[0]<=t] or [0]); r=roteiro[i]; op=dict(r[2]) if len(r)>2 else {}; op.update(acao=r[1],t=t-r[0])
    if i and t-r[0]<passagem and op.get('vista')==(roteiro[i-1][2] if len(roteiro[i-1])>2 else {}).get('vista'): op.update(de=(roteiro[i-1][1],r[0]-roteiro[i-1][0]),mix=(t-r[0]+1/24)/passagem)
    return op
