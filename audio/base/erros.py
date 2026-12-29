"""O que todo o módulo de som recusa do mesmo jeito, e o corte entre som curto e longo."""
from audio.base.sinal import SR

CURTO = SR * 180      # até 3 minutos o som é medido inteiro e não entra na fila da máquina, como sempre foi: o das histórias já feitas não muda


class Erro(Exception):
    """Pedido ou arquivo que não dá para usar. A frase é para quem pediu: os comandos a mostram e saem com 2."""
