"""A narração por IA: isolada do resto de `audio/`, porque roda em outro ambiente Python, com PyTorch e pesos próprios.

Duas portas (docs/index.html#audio). A API chama o programa `narrate.py`, no ambiente da narração. A bancada de vozes importa daqui os
nomes de baixo. O resto é de dentro.
Só biblioteca padrão neste arquivo, e cada nome só abre o arquivo dele quando é pedido: a bancada lê os normalizadores em ambientes
que não têm o numpy."""
import importlib
import sys
from pathlib import Path

_SOLTOS = ("normalize_en", "normalize_ptbr", "textprep")               # o que a narração faz com o texto
_VOICEBASE = ("blind", "evaluate", "importer", "manifest", "metrics")  # medir e comparar a referência da voz
__all__ = [*_SOLTOS, *_VOICEBASE]


def __getattr__(nome):
    if nome in _VOICEBASE:
        return importlib.import_module(f"audio.narracao.voicebase.{nome}")
    if nome not in _SOLTOS:
        raise AttributeError(f"audio.narracao não tem {nome!r}; a porta tem {', '.join(__all__)}")
    # Os arquivos do motor se importam pelo nome solto, porque `python narrate.py` põe a pasta deles no sys.path. Pelo nome de
    # pacote haveria dois módulos do mesmo arquivo. No fim da lista: nada daqui fica na frente dos módulos de quem chama.
    pasta = str(Path(__file__).resolve().parent)
    if pasta not in sys.path:
        sys.path.append(pasta)
    return importlib.import_module(nome)
