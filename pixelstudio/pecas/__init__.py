"""Peças que nasceram dentro de vídeos e servem para outros: lugares, móveis, efeitos, desenhos e poses. Uma por assunto; veja acervo.json.
Importar o módulo já registra o que ele traz:   from pecas import padaria      -> sala('padaria_pronta'), padaria.forno(S, ...)
Quem quer tudo de uma vez (o acervo, os testes) chama pecas.todas()."""
import os,importlib
def nomes(): return sorted(f[:-3] for f in os.listdir(os.path.dirname(os.path.abspath(__file__))) if f.endswith('.py') and not f.startswith('_'))
def todas(): return {n:importlib.import_module('pecas.'+n) for n in nomes()}
