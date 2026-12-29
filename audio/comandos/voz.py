"""As vozes gravadas: no vídeo, com trilha e efeitos, ou com toque de robô. Um áudio por fala, com o id no nome: <id>.wav.
  python -m audio mixar <video.mp4> <tempos.json> <pasta dos áudios> <saida.mp4> [--trilha x.wav] [--volume-trilha dB] [--efeitos lista.json] [--cama]
  python -m audio robo <entrada.wav> <saida.wav> --dose 0.25
mixar usa o arquivo de tempos que o render do vídeo grava ao lado do mp4.
lista.json: [{"som": "gaivota:duas", "plano": 4, "em": 0.3}, {"arquivo": "porta.wav", "em": 3.2, "volume_db": -6}, {"trilha_some": [20.1, 21.4]},
  {"fala": "x-f03", "volume_db": 4}, {"personagem": "grilo", "voz": {"lugar": "rua", "distancia": "longe", "lado": -0.4}}, {"fala": "x-f07", "voz": {"lugar": "ouvido"}}]
  som é do acervo (python -m audio listar --tipo som), gerado na hora; arquivo é um WAV, relativo à própria lista. Com plano, em conta do começo do plano.
  Tudo o que uma linha aceita (presa a uma fala, repetida, fundo, cede_db, silencio) está em audio/editar/pista.py. trilha_some cala a música naquele trecho;
  fala sobe ou desce só aquela gravação. Nada é igualado sozinho: uma fala bem mais alta ou mais baixa que as outras vira aviso, com a linha pronta, e quem decide é quem ouve,
  porque sussurro e grito são assim de propósito.
  voz põe a gravação num lugar (audio/tratar/lugar.py): ouvido, sala pequena, sala média, rua ou estação; perto, média, longe ou metros; lado de -1 a 1. Vale para o personagem, e a fala
  que diz o lugar vence; "lugar": "nenhum" a deixa como foi gravada. Sem voz na lista, o som é o de sempre. O eco passa do fim da fala, e nada muda de tempo.
--cama: a música foi composta para este vídeo e os volumes da lista foram acertados com ela (python -m audio compor): as duas andam juntas, na força da voz, e
  descem 10 dB embaixo de cada fala. Sem --cama, a trilha é uma faixa qualquer: repete se for curta, e só ela desce. Vídeo sem voz: escreva - no lugar da pasta dos áudios.
robo põe um toque de robô na voz (audio/tratar/robo.py). A dose vai de 0 a 1: 0.25 é leve, 0.45 é médio.
Nada é sobrescrito."""
import sys,argparse
from audio.base.erros import Erro
from audio.editar.mistura import ALVO,mixar
from audio.tratar.voz import robo
NOMES=('mixar','robo')
def main(argv=None):
    for f in (sys.stdout,sys.stderr):
        if hasattr(f,'reconfigure'): f.reconfigure(encoding='utf-8',errors='replace')      # o console do Windows não conhece «−» nem todo acento
    p=argparse.ArgumentParser(prog='python -m audio',description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); s=p.add_subparsers(dest='comando',required=True)
    q=s.add_parser('mixar',help='põe vozes, trilha e efeitos no vídeo, sem mexer na imagem'); q.add_argument('video'); q.add_argument('tempos',help='o -tempos.json gravado junto com o mp4'); q.add_argument('audios',help='pasta com <id>.wav; - num vídeo sem voz'); q.add_argument('saida',help='mp4 novo; não sobrescreve'); q.add_argument('--trilha',help='música; abaixa embaixo da voz'); q.add_argument('--volume-trilha',type=float,default=0.,metavar='dB',help='mais (6) ou menos (-6) música que o padrão'); q.add_argument('--efeitos',metavar='lista.json',help='efeitos sonoros e pausas da trilha'); q.add_argument('--cama',action='store_true',help='a trilha e a lista foram feitas uma para a outra (python -m audio compor)'); q.add_argument('--alvo',type=float,default=ALVO,metavar='LUFS',help='volume final (padrão -14)')
    q=s.add_parser('robo',help='toque de robô numa gravação'); q.add_argument('entrada'); q.add_argument('saida',help='wav novo; não sobrescreve'); q.add_argument('--dose',type=float,required=True,help='de 0 a 1; 0.25 é leve, 0.45 é médio')
    a=p.parse_args((sys.argv[1:] if argv is None else argv) or ['-h'])
    try:
        if a.comando=='robo': robo(a.entrada,a.saida,a.dose)
        else: mixar(a.video,a.tempos,a.audios,a.saida,a.trilha,a.volume_trilha,a.efeitos,a.cama,a.alvo)
    except Erro as e: print(f'erro: {e}',file=sys.stderr); return 2
    return 0
