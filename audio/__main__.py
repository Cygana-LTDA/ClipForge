"""Os comandos de som: `python -m audio <comando>`, da raiz do repositório. Sem comando, mostra todos."""
import importlib
import os
import sys

for _k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_k, "1")      # antes do numpy: cada linha de execução que ele abre reserva memória

GRUPOS = ("acervo", "sons", "climas", "voz")      # audio/comandos/<grupo>.py; cada um diz em NOMES os comandos que atende


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    grupos = [importlib.import_module(f"audio.comandos.{g}") for g in GRUPOS]
    for g in grupos:
        if argv and argv[0] in g.NOMES:
            return g.main(argv)
    for f in (sys.stdout, sys.stderr):
        if hasattr(f, "reconfigure"):
            f.reconfigure(encoding="utf-8", errors="replace")
    if argv and argv[0] not in ("-h", "--help"):
        print(f"erro: não há o comando {argv[0]!r}; há {', '.join(n for g in grupos for n in g.NOMES)}", file=sys.stderr)
        return 2
    print("\n\n".join(g.__doc__ for g in grupos))
    return 0


if __name__ == "__main__":
    sys.exit(main())
