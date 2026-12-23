"""O que já existe para reusar: personagens, lugares, objetos, ações e efeitos. Um arquivo por assunto, com o desenho e a ficha dele (FICHAS) juntos.
Importar um arquivo registra o que ele traz:   from acervo.lugares import padaria      -> sala('padaria_pronta'), padaria.forno(S, ...)
Arquivo novo entra sozinho na lista de `comandos/acervo.py` e nos testes: não há índice para editar."""
import os,ast,importlib
import estudio      # abre motor/ e gente/, de onde quer que o acervo seja chamado
TIPOS={'personagem':'personagens','lugar':'lugares','objeto':'objetos','acao':'acoes','efeito':'efeitos'}      # tipo do item -> pasta
_A=os.path.dirname(os.path.abspath(__file__))
def arquivos(pasta): return sorted(f[:-3] for f in os.listdir(os.path.join(_A,pasta)) if f.endswith('.py') and f!='__init__.py')
def fichas():
    """Todas as fichas, por tipo e arquivo. FICHAS é lida como texto, sem importar nada: por isso ela só pode ter valores escritos por extenso."""
    R=[]
    for tipo,pasta in TIPOS.items():
        for n in arquivos(pasta):
            a=f'acervo/{pasta}/{n}.py'
            with open(os.path.join(_A,pasta,n+'.py'),encoding='utf-8') as f: L=[x.value for x in ast.parse(f.read()).body if isinstance(x,ast.Assign) and getattr(x.targets[0],'id','')=='FICHAS']
            if len(L)!=1: raise ValueError(f'{a}: precisa de uma lista FICHAS (tem {len(L)})')
            for d in ast.literal_eval(L[0]): R.append({'id':d['id'],'tipo':tipo,**d,'arquivo':a})
    return R
def todas(*pastas):
    """Importa tudo (ou só as pastas dadas) e devolve {'pasta/arquivo': módulo}."""
    return {f'{p}/{n}':importlib.import_module(f'acervo.{p}.{n}') for p in pastas or TIPOS.values() for n in arquivos(p)}
