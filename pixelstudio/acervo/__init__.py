"""O que já existe para reusar: personagens, lugares, objetos, ações, efeitos, técnicas, sons e músicas. Um arquivo por assunto, com o desenho (ou o som) e a ficha dele (FICHAS) juntos.
Importar um arquivo registra o que ele traz:   from acervo.lugares import padaria      -> sala('padaria_pronta'), padaria.forno(S, ...)
Sem saber o arquivo, pelo id:   from acervo import traz; capacho=traz('capacho')      -> capacho(S,0,3), já com as cores do assunto
Arquivo novo entra sozinho na lista de `comandos/acervo.py` e nos testes: não há índice para editar."""
import os,sys,ast,functools,importlib
import estudio      # abre motor/ e gente/, de onde quer que o acervo seja chamado
TIPOS={'personagem':'personagens','lugar':'lugares','objeto':'objetos','acao':'acoes','efeito':'efeitos','tecnica':'tecnicas','som':'sons','musica':'musicas'}      # tipo do item -> pasta
_A=os.path.dirname(os.path.abspath(__file__))
def arquivos(pasta): return sorted(f[:-3] for f in os.listdir(os.path.join(_A,pasta)) if f.endswith('.py') and f!='__init__.py')
@functools.cache
def _listas(a):
    """[(nome, valor ainda por ler)] das FICHAS e dos EXEMPLOS de um arquivo, lido como texto, sem importar nada. Uma vez por processo: analisar o acervo inteiro é a maior parte do que um comando curto demora."""
    with open(os.path.join(os.path.dirname(_A),*a.split('/')),encoding='utf-8') as f: return [(x.targets[0].id,x.value) for x in ast.parse(f.read()).body if isinstance(x,ast.Assign) and getattr(x.targets[0],'id','') in ('FICHAS','EXEMPLOS')]
def _escrito(a,nome):
    """Os valores de NOME={...} ou [...] num arquivo, novos a cada chamada: quem recebe pode mudar os seus."""
    return [ast.literal_eval(v) for n,v in _listas(a) if n==nome]
def exemplos():
    """{(tipo, id): exemplo}: uma chamada que funciona para cada item. Vem de EXEMPLOS={id: {...}}, ao lado de FICHAS, ou do `exemplo` da ficha:
    args e kw = o que a função recebe depois de S; funcao={parâmetro: nome} = função do próprio arquivo; camera, sala (o cômodo em volta; [] = nenhum) e lugar = só para a imagem do item."""
    E={(t,i):e for t,p in TIPOS.items() for n in arquivos(p) for x in _escrito(f'acervo/{p}/{n}.py','EXEMPLOS') for i,e in x.items()}
    return {**{(d['tipo'],d['id']):d['exemplo'] for d in fichas() if 'exemplo' in d},**E}
def fichas():
    """Todas as fichas, por tipo e arquivo. FICHAS é lida como texto, sem importar nada: por isso ela só pode ter valores escritos por extenso."""
    R=[]
    for tipo,pasta in TIPOS.items():
        for n in arquivos(pasta):
            a=f'acervo/{pasta}/{n}.py'
            L=_escrito(a,'FICHAS')
            if len(L)!=1: raise ValueError(f'{a}: precisa de uma lista FICHAS (tem {len(L)})')
            for d in L[0]: R.append({'id':d['id'],'tipo':tipo,**d,'arquivo':a})
    return R
def cores_de(d):
    """A função que registra as cores do item ('padaria.tinge'), do arquivo de objetos ou do de lugares, pronta para chamar; None se ele não tem."""
    if not d.get('cores'): return None
    n,f=d['cores'].split('.'); g=next(getattr(m,f) for p in ('objetos','lugares') if os.path.exists(os.path.join(_A,p,n+'.py')) for m in [importlib.import_module(f'acervo.{p}.{n}')] if hasattr(m,f)); return functools.partial(g,'pronta') if d['cores']=='padaria.tinge' else g
def traz(id,tipo=None):
    """Um item do acervo pelo id, sem importar o arquivo dele: a função, no caso de móvel e desenho; o nome a usar, no caso de personagem, lugar, ação, efeito e objeto que vai na mão.
        capacho=traz('capacho')                 # no alto do arquivo do vídeo; dentro do lugar, capacho(S,0,3), e as cores do assunto entram sozinhas
        Ator('zelador',objeto=traz('mao_coco'))
    Chame fora de função: o cache do vídeo só sabe refazer o que muda num arquivo que já estava aberto quando o desenho começou."""
    L=[d for d in fichas() if d['id']==id and tipo in (None,d['tipo'])]
    if not L: import difflib; p=difflib.get_close_matches(id,[d['id'] for d in fichas()],3,.6); raise ValueError(f"não há {id!r} no acervo{f' como {tipo}' if tipo else ''}."+(f" Parecidos: {', '.join(p)}." if p else '')+' Veja: comandos/acervo.py listar')
    if len(L)>1: raise ValueError(f"{id!r} é mais de um item; diga qual: {', '.join('tipo='+repr(d['tipo']) for d in L)}")
    d=L[0]; n=d['arquivo'][:-3].replace('/','.')
    if d['tipo'] in ('som','musica','tecnica'): raise ValueError(f"{id!r} é {d['tipo']}, e não se traz para o desenho: veja comandos/acervo.py exemplo {id}")
    if n not in sys.modules and sys._getframe(1).f_code.co_name!='<module>': raise RuntimeError(f"traz({id!r}) dentro de uma função: chame no alto do arquivo, fora de def, e use aqui o que ela devolveu; assim o cache sabe que o vídeo depende de {d['arquivo']}")
    m=importlib.import_module(n); c=d.get('codigo',d['id'])
    if d['tipo']!='objeto' or d['id'].startswith('mao_'): return c
    f=getattr(m,c); cor=cores_de(d)
    if cor is None: return f
    @functools.wraps(f)
    def com_cores(*a,**k): cor(); return f(*a,**k)
    return com_cores
def todas(*pastas):
    """Importa tudo (ou só as pastas dadas) e devolve {'pasta/arquivo': módulo}."""
    return {f'{p}/{n}':importlib.import_module(f'acervo.{p}.{n}') for p in pastas or TIPOS.values() for n in arquivos(p)}
