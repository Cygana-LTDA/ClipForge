"""O som do ClipForge, todo por código. O que mora em cada pasta e quem pode usar o quê: docs/index.html#audio.

Quem é de fora usa só três portas: as funções daqui, `audio.oficina` (para escrever som) e os comandos, `python -m audio <comando>`.
Cada nome só abre o arquivo dele quando é pedido: ler o tempo de uma fala não carrega os motores de música."""
import importlib

_PORTA = {
    "Erro": "base.erros",          # o que toda função daqui levanta quando recusa um pedido
    "SR": "base.sinal",            # amostras por segundo de todo som daqui
    "le_som": "base.ffmpeg",       # qualquer áudio, em amostras
    "util": "analisar.fala",       # onde a fala começa e acaba numa gravação
    "cortar": "editar.corte",      # um bloco de voz separado por fala
}
__all__ = list(_PORTA)


def __getattr__(nome):
    if nome not in _PORTA:
        raise AttributeError(f"audio não tem {nome!r}; a porta tem {', '.join(_PORTA)}")
    return getattr(importlib.import_module(f"audio.{_PORTA[nome]}"), nome)
