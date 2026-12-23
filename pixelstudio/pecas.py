"""O nome antigo do acervo: `from pecas import padaria` continua valendo nos vídeos já escritos. Vídeo novo usa `from acervo.lugares import padaria`."""
import importlib
_ONDE={**{n:'lugares.'+n for n in ('casa','computador','escritorio','floricultura','galpao','oficina','padaria','quarto','recepcao','rua_lojas','terraco')},
 'cartaz':'objetos.cartaz','flores':'objetos.flores','efeitos_extra':'efeitos.extras','poses_extra':'acoes.extras'}
def nomes(): return sorted(_ONDE)
def todas(): return {n:__getattr__(n) for n in _ONDE}
def __getattr__(n):
    if n not in _ONDE: raise AttributeError(f'pecas não tem {n}; veja comandos/acervo.py listar')
    return importlib.import_module('acervo.'+_ONDE[n])
