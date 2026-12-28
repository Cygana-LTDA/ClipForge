"""Nomes errados que só apareceriam no desenho, ou nem lá: efeito, transição, moldura, câmera, estado da sala. `planos` recusa o vídeo com eles.
Só monta a sala e lê as funções; não desenha nada."""
import difflib,inspect,types
from movimento_ import SUAVE,valor,_eh_chaves
GERAIS=('x','y','z','giro','incl','tomba','visivel','tom','luz','cores','tela','v')      # chaves que valem para qualquer peça (Sala._aplica e as telas)
def quis(n,ha):
    """O fim da mensagem: o nome parecido, se houver, e todos os que existem."""
    ha=sorted(map(str,ha)); p=difflib.get_close_matches(str(n),ha,1,.6); return (f' Quis dizer {p[0]!r}?' if p else '')+f" Há: {', '.join(ha) or 'nenhum'}."
def parametros(f,fixos):
    """(nomes que a função aceita, aceita qualquer nome). Um `**k` do acervo só engole o que o motor passa; o `**k` de uma função do vídeo é escolha de quem a escreveu."""
    try: S=inspect.signature(f).parameters.values()
    except (TypeError,ValueError): return [],True
    N=[q.name for q in S if q.kind in (q.POSITIONAL_OR_KEYWORD,q.KEYWORD_ONLY)][fixos:]; return N,any(q.kind==q.VAR_KEYWORD for q in S) and not (getattr(f,'__module__','') or '').startswith('acervo.')
def _palavras(f,visto,fundo=0):
    """Os textos escritos no código de uma textura e no que ela chama: entre eles está cada chave de estado que ela lê (q.est.get('hora'))."""
    if fundo>5 or id(f) in visto: return set()
    visto.add(id(f)); R=set()
    if isinstance(f,types.CodeType):
        for c in f.co_consts: R|={c} if isinstance(c,str) else _palavras(c,visto,fundo) if isinstance(c,types.CodeType) else {q for q in c if isinstance(q,str)} if isinstance(c,tuple) else set()
        return R
    if isinstance(f,types.MethodType): f=f.__func__
    if isinstance(f,types.FunctionType):
        R=_palavras(f.__code__,visto,fundo); L=[c.cell_contents for c in f.__closure__ or () if c.cell_contents is not f]+[f.__globals__.get(n) for n in f.__code__.co_names]+list(f.__defaults__ or ())
        for q in L: R|=_palavras(q,visto,fundo+1) if isinstance(q,(types.FunctionType,types.MethodType)) else set()
    elif hasattr(f,'func'): R=_palavras(f.func,visto,fundo+1)      # functools.partial
    return R
def _estado(S,est,diz):
    """Confere um estado já resolvido no tempo, do mesmo jeito que Sala._aplica o lê."""
    def abre(n,v):
        if n in ('luz','sol'): return
        if not isinstance(v,dict):
            if n not in S.controles:
                diz(f'estado {n!r}: '+('esta peça recebe um dict, como dict(giro=20)' if n in S.grupos else 'não existe nesta sala.'+quis(n,{*S.grupos,*S.controles,'luz','sol'}))); return
            try: v=S.controles[n](v)
            except Exception as e: diz(f'estado {n!r}: o controle não aceita {v!r} ({type(e).__name__}: {e})'); return
            if any(k in S.grupos for k in v): [abre(a,b) for a,b in v.items()]; return
        if n not in S.grupos: diz(f'estado {n!r}: não existe nesta sala.'+quis(n,{*S.grupos,*S.controles,'luz','sol'})); return
        fora=[k for k in v if k not in GERAIS]
        if fora:
            sabe=set(); visto=set()
            for p in S.grupos[n].pecas: sabe|=_palavras(p.tex,visto) if p.tex else set()
            for k in fora:
                if k not in sabe: diz(f'estado {n!r}: a peça não usa {k!r}.'+quis(k,GERAIS+tuple(sorted(s for s in sabe if s.isidentifier() and difflib.SequenceMatcher(None,s,k).ratio()>.6))))
    for n,v in est.items(): abre(n,v)
def erros(v):
    """A lista de nomes errados do vídeo, com o nome certo quando dá para adivinhar."""
    import efeitos,salas,curvas as C; from motor import Camera
    def curva_errada(n):
        if n in SUAVE: return None
        try: C.ler(n)
        except C.CurvaInvalida as e: return str(e) if '(' in n else f'não conheço a curva {n!r}.'+quis(n,[*SUAVE,*C.SIMPLES])
    v.monta(); R=[]; CAM={*Camera.__slots__,'mira','na_tela','treme','encaixa'}
    for p in v.planos:
        for q in [p]+list(p.quadros or []):
            diz=lambda m:R.append(f'plano {p.i+1}: {m}')
            def curvas(x,onde):
                if _eh_chaves(x): [diz(f'{onde}: {m}') for k in x if len(k)>2 for m in [curva_errada(k[2])] if m]; [curvas(k[1],onde) for k in x]
                elif isinstance(x,dict): [curvas(b,f'{onde}, {a!r}') for a,b in x.items()]
            def resolve(x,onde):
                """O valor no começo, no meio e no fim do plano; [] se nem dá para calcular."""
                try: return [valor(x,t,q) for t in (0.,q.dur/2,max(q.dur-.01,0))]
                except Exception as e: diz(f'{onde}: {type(e).__name__}: {e.args[0] if e.args else e}'); return []
            for x,onde in [(q.camera,'câmera'),(q.estado,'estado')]+[(f.k,f'efeito {f.tipo!r}') for f in q.efeitos]+[(a.__dict__,a.nome) for a in list(q.atores)+list(q.close)]: curvas(x,onde)
            if isinstance(q.legenda,dict): [diz(f'a legenda não tem {k!r}.'+quis(k,('x','y','nome','muda'))) for k in q.legenda if k not in ('x','y','nome','muda')]
            for f in q.efeitos:
                if f.tipo not in efeitos.EFEITOS: diz(f'o efeito {f.tipo!r} não existe.'+quis(f.tipo,efeitos.EFEITOS)); continue
                N,tudo=parametros(efeitos.EFEITOS[f.tipo],5)
                if not tudo: [diz(f'o efeito {f.tipo!r} não tem o parâmetro {k!r}.'+quis(k,N)) for k in f.k if k not in N]
                if isinstance(f.em,str) and not any(a.nome.startswith(f.em) for a in list(q.atores)+list(q.close)): diz(f'o efeito {f.tipo!r} está preso a {f.em!r}, que não está no plano.'+quis(f.em,[a.nome for a in list(q.atores)+list(q.close)]))
            if q.moldura and q.moldura not in efeitos.MOLDURAS: diz(f'a moldura {q.moldura!r} não existe.'+quis(q.moldura,efeitos.MOLDURAS))
            if q.entra:
                if q.entra[0] not in efeitos.TRANSICOES: diz(f'a transição {q.entra[0]!r} não existe.'+quis(q.entra[0],efeitos.TRANSICOES))
                elif len(q.entra)>2:
                    N,tudo=parametros(efeitos.TRANSICOES[q.entra[0]],5)
                    if not tudo: [diz(f'a transição {q.entra[0]!r} não tem o parâmetro {k!r}.'+quis(k,N)) for k in q.entra[2] if k not in N]
            for c in resolve(q.camera or {},'câmera')[:1]: [diz(f'a câmera não tem {k!r}.'+quis(k,CAM)) for k in c if k not in CAM]
            if q.sala in salas.AMBIENTES and q.estado:
                E=resolve(q.estado,'estado')
                if E: S=salas.sala(q.sala); [_estado(S,e,diz) for e in E]
    return list(dict.fromkeys(R))
