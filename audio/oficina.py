"""A porta de quem escreve som: um efeito, uma música ou a trilha de uma história.

    from audio.oficina import B, C, P, arquivo, notas

B = sinal, volume e WAV; C = os motores de música; P = a lista de efeitos no tempo do vídeo; notas = como se escreve uma partitura;
arquivo('sons/hd') = um arquivo do acervo, para usar as funções dele com outros valores."""
from audio.acervo import arquivo  # noqa: F401
from audio.base import sinal as B  # noqa: F401
from audio.compor import instrumentos, notas, pecas  # noqa: F401
from audio.compor import partitura as C  # noqa: F401
from audio.editar import pista as P  # noqa: F401
