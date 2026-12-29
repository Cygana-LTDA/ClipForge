# Áudio: como usar e onde entra cada coisa nova

Todo o som feito e tratado por código, para qualquer módulo. Só Python, numpy e FFmpeg: sem amostra e sem download; WAV não entra no Git.
As portas, a ordem das pastas e o que não entra aqui: `docs/index.html#audio`.

| Onde | O que tem |
|---|---|
| `base/` | o sinal, o WAV, o som comprido em arquivo provisório, o FFmpeg, o erro comum |
| `analisar/` | o volume e onde a fala começa e acaba |
| `tratar/` | o lugar da voz e o toque de robô |
| `compor/` | instrumentos, notas e os motores que tocam uma partitura |
| `acervo/` | `sons/` (com as listas de efeitos aprovadas) e `musicas/`, um arquivo por assunto |
| `editar/` | a lista de efeitos no tempo do vídeo, o corte de um bloco de voz e a mistura |
| `comandos/` | o que se chama por `python -m audio` |
| `narracao/` | a narração por IA, à parte: outro ambiente Python, com PyTorch e pesos próprios |

## Onde entra cada coisa nova

| O que é | Onde entra |
|---|---|
| Efeito sonoro ou música | **arquivo novo** (ou o do mesmo assunto) em `acervo/sons/` ou `acervo/musicas/`; peça de síntese que serve a vários, em `compor/pecas.py` |
| Só de um vídeo | na pasta da história, com `from audio.oficina import …` |
| O que conhece roteiro, falas ou tela | no módulo do vídeo, que chama `audio` |
| Voz gerada por modelo | `narracao/`, que não importa as outras pastas nem é importada por elas (`docs/index.html#audio-narracao`) |

## Comandos

Na raiz do repositório, com o Python do `.venv`. `python -m audio` sem mais nada lista todos.

```
python -m audio listar --tipo som --busca telefone
python -m audio ouvir patinho:triste                 # ou gerar <pasta> <ids>
python -m audio compor <música> <tempos.json> musica.wav      # grava também musica-quebras.json
python -m audio pista <lista.json> <tempos.json> efeitos.wav --musica musica.wav      # só para ouvir os efeitos sozinhos
python -m audio mixar <video.mp4> <tempos.json> <vozes ou -> saida.mp4 --trilha musica.wav --efeitos <lista.json> --cama
python -m audio robo entrada.wav saida.wav --dose 0.45
```

- A lista de efeitos (formato no começo de `editar/pista.py`) prende cada som a um plano ou a uma fala. Mudou a duração das vozes, componha e misture de novo com o `-tempos.json` novo: a lista não muda. As duas listas
  aprovadas, em `acervo/sons/listas/`, servem de exemplo.
- **Lugar da voz (opção, desligada):** `{"personagem": "grilo", "voz": {"lugar": "rua", "distancia": "longe", "lado": -0.4}}` na lista de `mixar` vale para todas as falas dele; `{"fala": "x-f03", "voz": {"lugar": "ouvido"}}` vence numa fala.
  Lugares: `ouvido`, `sala pequena`, `sala média`, `rua`, `estação`, e `nenhum`, a voz como foi gravada. Distância: `perto` (padrão), `média`, `longe` ou metros. Lado: de -1 a 1, só se percebe no fone. A fala que não diz o lugar completa o do
  personagem. O eco passa do fim da fala; boca, legenda e as outras falas não mudam de tempo, e o nível da música continua o da voz gravada.
  Por isso uma fala longe pode sumir embaixo de música ou chuva: `mixar` avisa qual e quanto falta. Os números de cada lugar estão em `tratar/lugar.py`.
- `--cama` mantém a relação de volume entre a música e os efeitos que foram acertados com ela. Sem `--cama`, a trilha é uma faixa qualquer.
- A mistura anda de dez em dez segundos, com o som em arquivos provisórios: a memória não cresce com o vídeo, e a pasta temporária precisa de uns 45 MB por minuto de vídeo com música, 70 com `--cama`. Um vídeo com mais de 3 minutos espera a vez da máquina.
- Música composta com mais de 3 minutos espera a vez da máquina, como a mistura. Dez minutos levam de 7 a 10 minutos para compor, com cerca de 450 MB de memória, e pedem até 4,6 GB livres na pasta temporária do Windows enquanto compõem.
  O comando confere o espaço antes de começar e apaga os provisórios no fim, também se for cancelado.
- **Efeito novo:** uma função `nome(rng)` que devolve `(som, segundo do ataque)`, com a ficha ao lado: `semente`, `ataque`, `dura`, `volume_db`, `soa` (fraco, médio ou forte nesse volume, conferido por teste) e `direitos`, ou `variantes` com esses números para cada uma. `cena` diz onde ele cabe, quando o resumo não basta. `fundo` é laço.
  Depois, `python audio/tests/test_sons.py grava` e `python audio/tests/test_acervo_do_som.py grava`, que recusam mudança em som já aprovado: para mudar um, crie uma variante.
- **Escolher música:** leia a ficha antes (`python -m audio ficha <música>`): gênero, clima, energia, tom, andamento, instrumentos, cada trecho com a cena para que serve, e como reusar. Quem escolhe não ouve; a ficha diz.
- **Música nova:** um arquivo com `partitura()`, em notas (`compor/notas.py`), presa aos planos e às falas da história, e `tema(segundos)`, para outro vídeo da mesma marca. `python -m audio provar` simula falas mais curtas e mais longas antes de gerar som. Música sem ficha completa
  não entra: `descricao` é de quem lê a partitura, `reuso` diz como usar de novo, e `medido` sai de `python -m audio medido <música> <tempos.json>` e é conferido por teste.
- `aprovacao` na ficha só com as palavras literais do usuário. Quem gera não ouve: mede, e diz isso.
- **Vídeo que dá a volta:** `compor` apaga os últimos 0,45 s da música, e a volta ficaria com um buraco. Sem fala, a história mistura a própria trilha num anel, em que a cauda do fim entra no começo: `pixelstudio/historias/shiva-hd-por-dentro/trilha.py` serve de exemplo.
- **Toque de robô (opção, desligada):** a mesma voz com a altura presa numa nota e um brilho de metal, por cima da original, que continua clara. `--dose` vai de 0 a 1: 0.25 é leve, 0.45 é médio. Duração e força não mudam. A conta está em `tratar/robo.py`.
