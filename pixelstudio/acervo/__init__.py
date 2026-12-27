"""O que já existe para reusar: personagens, lugares, objetos, ações, efeitos, sons e músicas. Um arquivo por assunto, com o desenho (ou o som) e a ficha dele (FICHAS) juntos.
Importar um arquivo registra o que ele traz:   from acervo.lugares import padaria      -> sala('padaria_pronta'), padaria.forno(S, ...)
Arquivo novo entra sozinho na lista de `comandos/acervo.py` e nos testes: não há índice para editar."""
import os,ast,functools,importlib
import estudio      # abre motor/ e gente/, de onde quer que o acervo seja chamado
TIPOS={'personagem':'personagens','lugar':'lugares','objeto':'objetos','acao':'acoes','efeito':'efeitos','som':'sons','musica':'musicas'}      # tipo do item -> pasta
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
def todas(*pastas):
    """Importa tudo (ou só as pastas dadas) e devolve {'pasta/arquivo': módulo}."""
    return {f'{p}/{n}':importlib.import_module(f'acervo.{p}.{n}') for p in pastas or TIPOS.values() for n in arquivos(p)}
