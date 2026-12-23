"""O vídeo final de uma história, com a vez na máquina: não roda ao lado de um render que não cabe junto.
  python comandos/final.py <pasta>/video.py [procs=5] [saida=arquivo.mp4]
Pede a vaga `pixelstudio-final` ao agendador (scheduler/), espera dizendo por quê e chama `video.py final` com o que vier depois do caminho.
A trava do estúdio, que `video.py final` já toma, continua valendo por dentro."""
import os,sys,subprocess
from pathlib import Path
RAIZ=Path(__file__).resolve().parents[2]
TIPO='pixelstudio-final'      # a linha do scheduler/job-resources.json
def final(video,resto=()):
    """Roda o final do vídeo dentro da vez e devolve o código de saída dele."""
    sys.path.insert(0,str(RAIZ/'scheduler'))
    try: import scheduler
    finally: sys.path.pop(0)
    video=Path(video).resolve()
    if not video.is_file(): raise ValueError(f'não achei {video}')
    with scheduler.machine_turn(TIPO,f'{video.parent.name}: final do pixel art') as vez:
        return subprocess.run([sys.executable,str(video),'final',*resto],env={**os.environ,scheduler.HELD_ENV:vez.ticket}).returncode
def main(argv=None):
    for f in (sys.stdout,sys.stderr):
        if hasattr(f,'reconfigure'): f.reconfigure(encoding='utf-8',errors='replace')
    a=list(sys.argv[1:] if argv is None else argv)
    if not a or a[0] in ('-h','--help'): print(__doc__); return 0 if a else 2
    try: return final(a[0],a[1:])
    except ValueError as e: print(f'erro: {e}',file=sys.stderr); return 2
if __name__=='__main__': sys.exit(main())
