# Estúdio: como fazer um vídeo

Histórias em pixel art para qualquer canal. 12 desenhos por segundo, num MP4 de 30 quadros por segundo: em pé, 180×320 entregue em 1080×1920;
deitado, 480×270 entregue em 1920×1080 (veja [Formato da tela](#formato-da-tela)). Só Python, numpy e FFmpeg. Personagens: `GENTE.md`. Closes: `ROSTO.md`. Exemplos que funcionam: `demo.py` (vídeo) e `exemplo_ambiente.py` (lugar novo).

| Onde | O que tem |
|---|---|
| `estudio.py` | a porta de entrada: `from estudio import *` traz tudo o que um vídeo usa. `salas.py` é só o nome antigo dos lugares |
| `motor/` | formato da tela, câmera, luz, letra, legenda, conferência e render |
| `gente/` | esqueleto, roupa, cabeça, rosto e as peças com que se monta uma pessoa |
| `acervo/` | o que já existe para reusar: `personagens`, `lugares`, `objetos`, `acoes`, `efeitos`, `sons`, `musicas` e `tecnicas`, um arquivo por assunto |
| `som/` | o motor de som: peças, instrumentos, partitura presa aos tempos do vídeo e montagem da lista de efeitos |
| `comandos/` | `novo.py`, `esqueleto.py`, `acervo.py`, `folha.py`, `voz.py`, `sons.py`, `imagens.py` (uma imagem por item, para a biblioteca) e `daqui.py` (o formato da pasta em que `acervo.py` e `imagens.py` rodam) |
| `modelos/` | os arquivos com que uma história nova começa |
| `historias/` | as fontes de cada história aprovada, uma pasta por vídeo, com `LEIA.md`: o que é preciso para gerar o vídeo de novo |

Cada arquivo de `motor/`, `gente/` e `comandos/` é importado pelo nome solto (`import fonte`, `import rosto`), depois de `import estudio`. Não crie
`__init__.py` nessas três pastas nem dois arquivos com o mesmo nome. O arquivo da história vem na frente: o daqui que teria um nome provável nela acaba em `_` (`movimento_.py`, `render_.py`). O acervo é importado pelo nome inteiro: `from acervo.lugares import padaria`.

## Onde entra cada coisa nova

| O que é | Onde entra |
|---|---|
| Personagem, lugar, objeto, objeto na mão, ação, efeito, transição, moldura ou cartela | **arquivo novo** na pasta certa de `acervo/`, ou no arquivo do mesmo assunto |
| Efeito sonoro ou música | **arquivo novo** (ou o do mesmo assunto) em `acervo/sons/` ou `acervo/musicas/`; peça de síntese que serve a vários, em `som/` |
| Só de uma história | na pasta da história, nunca no acervo nem no motor |
| Fontes de uma história **aprovada** | `historias/<canal>-<nome-curto>/` ([história aprovada](#história-aprovada)) |
| Quadro-chave, `Caminho`, `Tremor`; a curva escrita em texto | `motor/movimento_.py`; `motor/curvas.py` |
| O que a pessoa faz a cada segundo, como a ação vira desenho, onde ela cai na tela; a câmera do plano | `motor/atuacao_.py` |
| Texto, balão ou `Sobre` | `motor/letreiro_.py` (onde fica) e `motor/efeitos.py` (desenho) |
| Legenda | `motor/legenda_.py` (como a fala se divide e em que linha fica) e `motor/efeitos.py` (desenho) |
| Aviso de `confere` | `motor/render_.py`; o que não precisa do desenho pronto e a lista de planos, `motor/avisos_.py` |
| Folha de movimento | `motor/folhas_.py` |
| Sombra projetada | `motor/sombra_.py` |
| Direção da luz no close; boca e olhos no tamanho final | `gente/rosto_luz.py`; `gente/gente_face.py` |
| Um jeito de fazer (opção do estúdio que vale achar no acervo) | `acervo/tecnicas/`: a ficha diz `onde` ele mora e a `chamada` pronta |
| Peça de roupa, cabelo ou traço que serve a várias pessoas | `gente/rosto_elenco.py` (close) e `gente/gente_corpo.py` (corpo inteiro) |
| Comando | `comandos/`, com o nome no quadro acima |

Cada arquivo do acervo traz a lista `FICHAS` ao lado dos desenhos: `{'id','resumo','canal'}` e, se preciso, `nome` (quando o id não mostra o acento ou a preposição: `mae`, «mãe»), `vistas`, `codigo`, `cores` e `exemplo`. O tipo sai da
pasta. Móvel também precisa de um exemplo em `EXEMPLOS={'id': {'args': [0, 3], 'kw': {...}}}`, logo abaixo: é a chamada que `acervo.py exemplo ID` mostra e que a folha
desenha. As duas são lidas como texto, então só aceitam valores escritos por extenso. Não há índice para editar: o arquivo novo aparece sozinho em
`comandos/acervo.py listar`, e dois agentes criam ao mesmo tempo sem mexer no mesmo arquivo de desenho. Depois de criar:
`python pixelstudio/tests/test_comandos.py grava` (na raiz) põe as fichas novas em `tests/fichas.json`, uma linha cada, e recusa mudar as antigas.
`listar --novos` e `folha saida.png --novos` mostram só o que não estava na `main`; `--novos <commit>`, só o que veio depois dele. Efeito que só vale no close (`EXEMPLOS={'id': {'close': [...]}}`) aparece num close.

**Peça de uma história aprovada, ou qualquer item, pelo id:** `capacho=traz('capacho')`, com `from acervo import traz`, no alto do arquivo do vídeo. Volta a função pronta, com as cores do assunto dela, sem dizer em que arquivo mora;
de objeto que vai na mão, personagem, lugar, ação e efeito, volta o nome a usar (`Ator('zelador', objeto=traz('mao_coco'))`). Dentro de uma função é erro: o cache não saberia que o vídeo depende daquele arquivo.

- **Personagem:** `registra(id, corpo=, cabeca=, medida=, rosto=)`, ou `registra_proprio(...)` para quem não tem esqueleto de gente; veja `GENTE.md`. **Ação:** `@acao(...)`. **Objeto na mão:** `@mao(...)` ou `@duas(...)` e a pegada em `SEGURA`.
- **Lugar:** `@ambiente(...)`; os móveis dele vão em `acervo/objetos/`. **Efeito:** `EFEITOS['nome']=f`; `TRANSICOES` e `MOLDURAS` funcionam igual.
- O que `from estudio import *` já traz são os arquivos que `motor/` e `gente/` importam no fim. Arquivo novo é importado pelo vídeo que o usa: assim ele não
  refaz o cache dos outros.

Enquanto está em produção, o vídeo mora na **pasta dele, fora do repositório**: ali ficam `video.py`, `ambientes.py`, as falas, o cache, as folhas e o MP4. Aprovado,
as fontes dele vêm para `historias/`. `comandos/novo.py` cria a pasta de uma história, `comandos/esqueleto.py` escreve o rascunho do `video.py` a partir das tabelas do roteiro, `comandos/acervo.py` mostra o que já existe para reusar (`vistas <id> saida.png` faz a folha de uma pessoa sozinha, em quatro vistas e close) e `comandos/voz.py` corta, mede e mistura as vozes.
`python comandos/esqueleto.py <pasta>` lê «Elenco», «Ações por personagem», «Planos» e «Falas em ordem» de `roteiro.md` e grava `video-do-roteiro.py`, um plano por linha, que já roda em `planos` e `quadros`.
O que ele não resolve (câmera, som, peça que ainda não existe) fica em comentário, com `FALTA:`. `--falas` grava a próxima versão das falas com o texto do roteiro. Nunca escreve por cima.
`comandos/acervo.py exemplo quadro` escreve a chamada pronta, com o nome de cada argumento: a ordem deles muda de um móvel para outro, então chame pelo nome.
Na mistura, `{"fala": "x-f03", "volume_db": 4}` na lista de efeitos ajusta uma gravação só; nada é igualado sozinho, para não achatar sussurro.

### História aprovada

Quando o usuário aprova o vídeo, copie para `historias/<canal>-<nome-curto>/` o que o gera de novo, e só isso:

- **Entra:** `video.py` e os módulos que ele importa, `<nome>.falas.json`, `roteiro.md`, `tempos.json` (o `-tempos.json` do vídeo aprovado) e `LEIA.md` (canal, título, vídeo e
  data da aprovação com a frase do usuário, estúdio, como gerar). O caminho do estúdio é relativo: veja as primeiras linhas de um `video.py` daqui.
- **Não entra:** MP4, cache, folhas, prévias, áudio, prova, rascunho, o que ainda não foi aprovado, foto, nome ou traço de pessoa real, dado de cliente e caminho de computador. O repositório é público.
- **O que já está em `acervo/`** é importado de lá se for igual; se não, a história fica com o dela. Peça do vídeo que falta no acervo entra nele. A música e a lista de efeitos feitas aqui também moram no acervo, e o `LEIA.md` aponta.
- **Confira antes** que o estúdio de hoje desenha igual, em alguns quadros por plano. Se não desenhar, não mude o estúdio: escreva no `LEIA.md` o que mudou e o commit que serve.

Depois disso a pasta não acompanha o estúdio: ninguém a edita para «modernizar» o vídeo. `tests/test_historias.py` abre cada uma, sem desenhar, e cobra os tempos aprovados.

## Comandos

Rode com o Python do `.venv` da raiz e `-X utf8`, na pasta do vídeo:

```bash
python video.py planos                   # onde cada plano começa e as falas dele; avisos que não dependem de desenho; recusa nome errado
python video.py quadros                  # um quadro por plano, para aprovar antes de animar
python video.py folha 3 8 n=24           # folha de 3 s a 8 s; passo=1 mostra todos os desenhos; zoom=2
python video.py quadro 4.2               # um desenho grande
python video.py previa                   # mp4 pequeno, 720×1280 (1440×810 na horizontal), para mandar e ver no celular; `previa 0 10` faz um trecho
python video.py movimento 3 7-9          # todos os 12 desenhos por segundo desses planos, uma folha por plano
python video.py confere                  # avisos; `confere 3 7-9` olha só esses planos
python video.py final                    # mp4 1080×1920 (1920×1080 na horizontal); também grava <nome>-tempos.json para a voz
```

- `planos` termina em erro se houver nome que não existe em efeito, transição, moldura, câmera, curva ou `estado` (também parâmetro e chave), e diz o parecido: `'poera' não existe. Quis dizer 'poeira'?`. Rode-o antes de desenhar.
- `previa` diz o tamanho do arquivo no fim. `numeros=1` escreve plano e segundo no canto, para quem vê dizer onde mexer; `som=voz.wav` põe um áudio (rascunho de voz, trilha) desde o começo do vídeo; `mega=8` limita o tamanho em MB; `escala=3` a `6` muda a imagem (4 é o padrão; na horizontal, de 2 a 4, e o padrão é 3).
- `procs=` vale em todos os que desenham: padrão 2; no `final`, 5. `saida=arquivo` troca o nome.
- Antes de desenhar, o comando diz quantos desenhos faltam. O que já ficou pronto está no cache: parou no meio, continua dali. Desenho gravado pela metade (falta de luz, disco cheio) é feito de novo.
- **`movimento`** grava `<nome>-movimento-pNN.png`: uma fila por segundo, com o segundo do vídeo, o número do desenho e `=` no que é igual ao de antes. É onde se vê sombra que desliza e mão que se solta. `corte=x0,y0,x1,y1` amplia um pedaço.
- **Números de plano:** em `quadros 4 9` são o primeiro e o último; em `movimento 4 9` e `confere 4 9` são dois planos, o 4 e o 9, e `4-9` é do 4 ao 9. Os dois dizem na primeira linha quais planos olharam.
- `final` nunca escreve por cima: se `<nome>.mp4` existe, sai `<nome>-2.mp4`, e ele diz isso antes de começar. Só um `final` por vez na máquina (trava na pasta temporária), e ele pede a vez ao agendador (`docs/index.html#fila-recursos`): espera dizendo por quê.
- **`quadros`** grava `<nome>-quadros.png` (ou `-1`, `-2`... de 9 em 9 planos): número do plano, começo, duração e a fala escrita embaixo, legível no
  celular. `quadros 4 9` faz só os planos 4 a 9; `cols=2` aumenta tudo. O instante é escolhido sozinho (fala no meio, ação feita, longe da transição);
  `Plano(chave=1.2)`, `chave='50%'` ou `chave='x-f03+.4'` escolhe à mão.

### O que `confere` acusa
Vídeo fora do `alvo`; fala que não aparece; expressão, ação ou lugar que não existe; cabeça cortada e gente quase toda fora do quadro; móvel sobre o rosto
ou sobre quase todo o corpo; legenda, texto, balão ou efeito sobre rosto (luz, sombra e risco fino deixam ver embaixo e não contam); corpo que muda de lugar
numa ação que não dá passos; letra de placa que em nenhum momento do plano chega a 7 pixels de altura; texto que passa por um rosto ao cair; letra que não cabe; câmera fora do lugar; mais de 2,5 s sem nada mexer;
plano que pediu `dur` e a fala esticou; pessoa com a sombra comum e a projetada; parede da direita que não foi criada e aparece; legenda muda curta demais para ler.
O que é de propósito se cala no próprio vídeo, para o aviso que sobra ser sempre problema:
- `Ator(..., entra_em_cena=True)`: esta pessoa entra, sai ou aparece cortada;
- `Plano(..., corte_ok=True)`: detalhe de pés, mãos, por cima do ombro;
- `Plano(..., parado_ok=True)`: pausa;
- `Ator(..., desliza_ok=True)`: desliza porque algo leva (carrinho, plataforma);
- `Efeito(..., rosto_ok=True)`: é para tapar o rosto;
- `Plano(..., letra_ok=True)`: a placa é só cenário, ninguém precisa ler;
- `Plano(..., de_proposito=['fora do quadro'])`: qualquer outro aviso deste plano que tenha esse pedaço de texto. O fim diz quantos foram calados, e um pedaço que não cala mais nada vira aviso.

Ele não vê feiura nem ritmo: olhe as folhas.

## Formato da tela

| Formato | Desenho | Ampliação | Vídeo | Como pedir |
|---|---|---|---|---|
| vertical | 180×320 | 6 | 1080×1920 | nada: é o padrão, e nenhum arquivo o escreve |
| horizontal | 480×270 | 4 | 1920×1080 | `comandos/novo.py <pasta> --nome <nome> --canal <canal> --formato horizontal` |

Quem diz é o `projeto.json` da pasta da história, `{"formato": "horizontal"}`; vale também para as subpastas dela. O formato é escolhido antes do primeiro desenho e não muda:
a história que já tem desenhos ou vídeo no outro formato, ou que mistura pastas de dois formatos, é recusada. Para ter as duas versões, abra duas pastas. O cache do horizontal fica em
`cache-horizontal/`. Um processo desenha um formato só; quem importa o estúdio de fora da pasta da história define `PIXELSTUDIO_FORMATO=horizontal` antes do `import`.

O vídeo horizontal vai até 20 minutos (36.000 quadros, em `formats/formats.json`); acima disso, qualquer comando recusa antes de desenhar. O vertical não tem limite aqui.

**No código, ninguém escreve 180, 320 nem 90.** As medidas da tela estão em `motor/formato.py`, em pixels da grade, e os números vêm de `formats/formats.json`, na raiz:

```python
import formato
formato.W, formato.H, formato.ZOOM      # 180, 320, 6 ou 480, 270, 4
formato.HORIZONTAL                      # True ou False
formato.CX, formato.CY                  # o centro
formato.TEXTO, formato.LEGENDA          # áreas: .x0 .y0 .x1 .y1 .larg .alt .cx .cy
formato.escolhe(52, 40)                 # o valor da vertical, o da horizontal
```

- **O que ainda não tem arranjo na horizontal é recusado** quando o plano é montado, com tudo o que falta e o que fazer. A lista está em `FALTA`, `FALTA_EFEITO`, `FALTA_TRANSICAO`, `FALTA_MOLDURA` e
  `FALTA_DESENHO`. Quem faz o arranjo apaga a linha. Peça nova que só serve em pé entra na lista ou chama `formato.so_vertical('nome', 'o que fazer')`.
- **Efeitos, transições, molduras e desenhos de tela** (`acervo/efeitos` e `acervo/objetos/na_tela.py`) valem nos dois formatos. Na horizontal, chuva, respingo, partículas, confete, vento, gotas no vidro e linhas de velocidade
  têm mais elementos quando ninguém diz `n=`, para ficarem tão juntos quanto na vertical (um `n=` dito vale como está); o que tinha lugar fixo (`escuro`, `sombra_de_cima`, íris, `facho`, linhas, faixa dos olhos) ganha o da tela deitada;
  o celular da chamada de vídeo fica deitado; e os aviões param no meio da tela, `aviao` com o avião ainda à vista, puxando. `comandos/acervo.py folha` e `imagens.py`, que não recebem um `video.py`, desenham no
  formato da pasta em que rodam: dentro de uma história horizontal, lugares e efeitos saem deitados. A biblioteca guarda uma imagem por item, a vertical.
- **Letra, close, balão, tela dividida e cartelas têm arranjo próprio na horizontal.** O vídeo diz as mesmas coisas; o que ele não disser (`x`, `y`, `larg`, `escala`, `pos`, `centro`) é calculado para a tela deitada:
  - **Letra:** `tam='p'` e `'g'` saem com a maiúscula de 14 e 21 pixels, e não 7 e 14: num celular deitado, com 7 cm de altura, é o tamanho que a vertical tem no celular em pé. `efeitos.LETRA`, `MEDIDA` e `LEG` guardam as medidas.
  - **Legenda:** no meio, a partir da linha 189, dentro da área de legenda do formato, até duas linhas de 296 pixels. As opções são as mesmas. Sem `y`, se ali estiver o rosto de alguém durante a fala, ela vai para a linha livre.
  - **`Texto`:** sem `y`, no alto; sem `larg`, até 400 pixels e nunca além da margem. Num quadro da tela dividida, o meio e a margem são os do pedaço dele. As linhas saem parecidas em largura.
  - **`Balao`:** acha lugar ao lado do rosto, ou em cima, sem cobrir rosto, mão, letra nem a legenda, e fica parado; se a pessoa anda, vai com ela. Com `dx` ou `dy`, vale o que o vídeo disse, contado do alto da cabeça.
    Até 5 linhas de 200 pixels (uns 85 caracteres).
  - **`Close`:** rosto 1,5 vez maior, com o queixo acima da legenda. Dois ou mais no mesmo plano dividem a largura, na ordem da lista.
  - **`mira=` sem `na_tela`:** o ponto fica em (240, 120). **`Sobre` sem `pos`:** no meio ou, com legenda e cabendo, acima dela.
  - **Cartelas:** o celular fica deitado, seguro pelos dois lados (`h=160` deixa lugar para a legenda embaixo); o papel comprido vai para duas colunas; `tela_cheia` tem 392×220.
  - **O que não cabe é recusado** ao montar o plano ou a cartela, com o tamanho e o que fazer: texto maior que a área, balão de mais de 5 linhas, palavra mais larga que a legenda, papel que não cabe em duas colunas, mensagem maior que o celular.
    `confere` avisa da letra que passa da margem.
- **Câmera de um lugar na horizontal:** `S.deitada=dict(cx=240, hz=..., f=...)` na função do lugar, com as chaves de `camera=` (o que faltar é o da vertical). `S.abertura` é a câmera com que o lugar aparece no formato em uso;
  `S.cam0` continua a da vertical, porque as texturas se ancoram no que ela via. Lugar sem `deitada` aparece com o enquadramento da vertical, puxado para a esquerda, e `planos` e `confere` avisam.
- **As salas de marca têm a mesma lente:** `f=335` (`LENTE_DEITADA`, em `motor/salas_.py`) e `z=0`; `cx` e `hz` (82 a 92) variam por sala. Uma pessoa a 3,6 m ocupa cerca de 60% da altura, com os pés na tela, e não muda de
  tamanho ao trocar de sala. Meio corpo: `camera=dict(z=1.5)`.
- **Lugares fora das salas de marca:** os fechados usam `f=335`; os abertos ou altos (`praia`, `rua_*`, `galpao`, `galpao_patio`, `terraco`) e a padaria usam `f=252`, `hz=130` (142 na rua de lojas), porque de perto perdem letreiro, telhado, copa ou
  varal; neles a pessoa ocupa cerca de 45% da altura. Para ela ter o tamanho das salas: `camera=dict(f=335, hz=90)`. Em `floricultura` e `casa`, quem fica na frente do balcão ou da mesa pede `camera=dict(f=252, hz=100)`, senão os pés saem da tela.
  Em `casa`, a câmera em `z=0` e `x` perto de `.5` fica dentro da cortina da janela da frente: use `z=.3` ou mais. Em `atomx`, `x=-.5` mostra o gaveteiro cortado na borda. Os enquadramentos fechados das `CAMERAS` da Cygana cortam os pés. O efeito `aviao` cobre o rosto em plano médio.
  Móvel de primeiro plano que ficaria cortado na borda muda de lugar com `formato.escolhe(vertical, horizontal)`. `CAMERAS` da Cygana e da praia já vêm com o horizonte da tela em uso.
- **O vertical não muda.** `tests/test_vertical.py` compara desenho, legenda, chave de cache e comando do FFmpeg com o registro de antes da horizontal.

## O arquivo do vídeo

```python
import sys; sys.path.insert(0, PASTA_DO_PIXELSTUDIO)      # o video.py criado por novo.py acha sozinho
from estudio import *
import cartelas, ambientes                 # ambientes.py = os seus lugares, na sua pasta
v=Video('pixel', alvo=(35,50))             # lê pixel.falas.json da pasta do vídeo ou de ../roteiros
v.plano('pixel', falas=['pixel-f01'], camera=dict(z=[(0,0),(-.01,.6)]),
        atores=[Ator('zelador',pos=(-.3,3.4),expressao='preocupado'), Ator('pixel',pos=[(0,(2,3)),(1.5,(.6,3.2))])])
if __name__=='__main__': v.main()
```

O arquivo termina com `if __name__=='__main__': v.main()` e a variável se chama `v`. `Video(...)` é criado nele, e não num arquivo auxiliar: cada processo do render abre esse arquivo e procura por `v`; se não achar, o comando diz isso antes de desenhar. Não chame um arquivo seu de `acervo.py`: é o nome da pasta do acervo.

### Canal
`Video(marca, falas=None, nome=None, estilo=None, alvo=None)`.
- `lotus`, `pixel`, `atomx`, `shiva`, `irisac` e `cygana` já têm cores e, menos a `lotus`, logotipo.
- Qualquer outro canal: `Video('cafe', estilo=dict(cor='#2E9A8A'))`. `cor` basta; `bloco` (palavra atual), `sobre` (letra dela), `placa` e `letra` da legenda são opcionais. Sem `estilo`, sai um neutro.
- `falas='arquivo.json'` (na pasta do vídeo) ou uma lista; sem isso, procura `<nome>.falas.json` e `<marca>.falas.json`.
- `alvo=(mínimo, máximo)` em segundos: `planos` e `confere` avisam fora dele. Sem alvo, não opinam.

### Tempo
Qualquer valor pode ser fixo, `lambda t: ...` ou quadros-chave `[(quando, valor), (quando, valor, 'curva'), ...]`.
- `quando`: segundos do plano; negativo conta do fim (`-.01` = fim); `'50%'`; `'pixel-f03'` = começo da fala; `'pixel-f03.fim-.2'`.
- Curvas: `suave` (padrão), `linear`, `entra`, `sai`, `forte`, `mola`, `corta`. A posição do `Ator` é linear.
- Também vale uma curva de movimento em texto, a mesma da animação (abaixo, «Movimento»).
- Ação que troca por quadros-chave conta do instante da troca. `t0=` no `Ator` fixa o começo de TODAS as ações dele: `t0=-.5` já começa meio segundo adiantada. Uma só: `(1.2, ('acenar', .3))`, ou `('levantar_objeto', 'emenda')` para o braço continuar de onde a ação anterior o deixou.
- Texto (ação, expressão, tela) troca no instante. Dicionários podem ter chaves animadas por dentro.
- `falas=[...]` manda na duração: `antes` (.12) + falas com `pausa` (.15) + `folga` (.3). `dur=` junto vira mínimo. Mudou `dur_s` no JSON, tudo se ajusta.
- A fala passa por cima do corte com `falas=['x-f08#1/2']` num plano e `['x-f08#2/2']` no seguinte (ou `'x-f08#0-.4'`, `'x-f08#.4-1'`): quebra entre palavras.
- Quando a voz existir, ponha no JSON `dur_s` e, se tiver, `palavras: [[ini,fim],...]` (uma por palavra do texto). Legenda e boca seguem.

### Movimento (opção)
Nada disto entra sozinho: sem pedir, o vídeo sai como sempre.
- **Curva em texto** no terceiro lugar do quadro-chave (ou em `Ator(modo=...)`): `bezier(x1,y1,x2,y2)`, `speed(a,b)` (acelera até `a`, freia de `b` ao fim), `elastic(n,força)` (passa do ponto e volta), `bounce(n,altura)` (bate e quica), `ease-in`, `ease-out`, `ease-in-out`, `hold`. Sem espaços, ponto decimal, até 4 casas. `[(0,(40,100)), (.9,(40,170),'bounce(2,0.25)')]`. Com 12 desenhos por segundo, percurso curto (menos de 12 px) quase não mostra a diferença.
- **`Caminho(pontos, ini=0, fim='100%', paradas=None, curva='linear', mundo=False)`**: anda por linhas retas entre os pontos, com a mesma velocidade no comprimento. `paradas={1: .8}` = 0,8 s parado no segundo ponto. `curva` vale em cada trecho entre paradas. Pontos em pixels da tela para `Sobre`, `Close` e câmera (`c.eixo(0)` e `c.eixo(1)` para `x=` e `y=` separados); `mundo=True` = metros, para `Ator` e `Solto`. `'100%'` é o fim do plano: o último desenho ainda está a um passo da chegada; para vê-lo parado, ponha `fim=-.5`.
- **`Tremor(base, quanto, hz, semente, segura=2, maciez=1, ini=0, fim=None)`**: treme até `quanto` em volta de `base`; `hz` (vaivéns por segundo) até 1.5, ou até 3 com `segura=1`, a mão nervosa (12 desenhos por segundo não mostram mais que isso); a mesma semente dá o mesmo tremor, e desenhos com a mesma semente tremem juntos. Em metros, `mundo=True`. O `treme=` da câmera e o efeito `tremor` continuam como são.
- **`Texto(..., entra='cai', curva='elastic(1,0.2)', dura=.6)`**: outra chegada e outra duração da queda (0,2 s sem pedir). Em `cai_livre`, curva que passa do ponto é recusada.

### Câmera
`camera=dict(x, y, z, giro, incl, f, cx, hz, mira, na_tela, treme)`; o que faltar vem da câmera aprovada da sala.
- metros: x para a direita, y altura (1,63 = olho), z para dentro. `giro` + vira à direita, `incl` + olha para cima (graus).
- Movimentos: travelling = x; aproximação = z; panorâmica = giro; grua = y com incl; perseguição = `mira='pixel', na_tela=(90,150)` (segue sem girar; na horizontal, sem `na_tela`, o ponto fica em (240,120)).
- Pan mais limpo de todos: `cx` ou `hz` em pixels (o cenário corre inteiro, sem redesenhar).
- Um movimento por plano, com começo e fim. Menos de 1 pixel por desenho parece tremor: mova mais ou deixe parado.
- `f` maior = teleobjetiva; prefira chegar com z.

### Atores: `Ator(quem, pos, acao, vista, expressao, olhar, objeto, y, espelho, visivel, escala, dz, **extra)`
- `pos=(x,z)` com quadros-chave: entre lugares diferentes a pessoa anda sozinha, com o passo no ritmo do chão e a vista certa; acima de 1,9 m/s corre. Andar natural = 1 a 1,3 m/s.
- `z` de 3 a 4,5 dá corpo inteiro; abaixo de 2,4 o corpo sai do quadro. Na horizontal, com a lente de perto, os pés saem abaixo de uns 3,4.
- `acao` com quadros-chave reinicia a ação em cada troca e faz a passagem. Ações de uma vez param no fim. Lista em `GENTE.md`.
- `vista`: `frente`, `lado` (olha para a ESQUERDA; `espelho=True` olha para a direita), `costas`, `3q_costas`.
- `vista='cima'`: o corpo visto de cima, virado para onde anda (`girar=` manda), para câmera com `incl` perto de -60. `deita='dir'` ou `'esq'`: o desenho de pé, deitado. De lado, na cama: ações `deitado` e `deitado_brucos` (`GENTE.md`).
- `luz=(r, g, b)` multiplica as cores da pessoa: a tinta da luz do lugar, também no `Close`. `cor=` é o nome antigo da mesma coisa. Cor da camisa do `fornecedor`: `camisa=`.
- `mostra=True`: o objeto pequeno na mão sai maior e com mais detalhe.
- Quem tem fala no plano mexe a boca e gesticula sozinho; piscar e respirar também são sozinhos.
- Sentar: ponha a âncora no centro do assento, um dedo à frente (`z` menor .02) ou use `dz=-.1`. Subir: `acao='subir_escada'` com `y` animado.
- Móvel na frente cobre o ator pela distância de verdade. Se ele some atrás da mesa, o `z` dele é maior que o dela.

### Close: `Close(quem, vista, expressao, olhar, cabeca, x, y, fundo, **extra)`
O fundo é a própria sala, mais escura e sem miudeza (`fundo` 0, 1, 2). O corpo acompanha a legenda na altura do peito. `**rosto.gesto_close('negar', ini=.3)` para gestos. Lustre ou luminária atrás do rosto perde o fio e vira pedaços soltos: `lustre='inteiro'` guarda o fio, `lustre='sem'` tira a peça e deixa a luz. `luz_de='baixo'` ou `'dir'` muda de onde vem a luz do rosto (`ROSTO.md`). `nome='ANA_JOVEM'` é o nome pelo qual falas, legenda e efeitos acham este close, quando o desenho é de outra pessoa. `mao='queixo'` põe a mão na frente e `deitado='dir'` deita o rosto (`ROSTO.md`, «Mãos»). O `y` padrão (180) já serve: o que falta da roupa embaixo é completado, então o aviso de y=188 em `ROSTO.md` não vale aqui.

### Letra
- Legenda automática, até 2 linhas, palavra atual na cor da marca. `legenda=False`, ou `legenda=dict(y=270)` (linha da tela, 0 a 319; padrão 188; na horizontal, 0 a 269 e padrão 189), `dict(x=..., nome='Zelador')`.
- `legenda='auto'` escolhe a linha: mede rosto, mão, texto, balão e `Sobre` durante as falas do plano e fica numa linha só, a mais perto de 188 que não cobre nada, entre as linhas 26 e 265. `Video(..., legenda='auto')` vale para todo plano que não disser a sua; `dict(y='auto', x=..., nome=...)` combina. Vê também a mão do close, as placas de `letreiro` e o que se lê em telas, cartazes e folhas (`q.imagem`, `telas.Quadro.escreve`; numa textura sua, `q.ocupa(máscara, 'nome')`). Se a linha do plano anterior cobre tão pouco quanto a melhor, fica ela: a legenda não pula à toa. Tela que toma quase metade do quadro conta como fundo.
- **História sem voz (opção):** `Video(..., legenda=dict(muda=True, y='auto'))`. Nenhuma palavra acende, cada tela fica o tempo proporcional ao que tem para ler, e o nome de quem fala vai em cima. `nome={'moradora': 'ANA', 'narrador': None}` diz como escrever cada um (`None` = sem nome). `confere` acusa a fala com mais de 17 letras por segundo: aumente o `dur_s` dela no JSON. O dict do vídeo completa o de cada plano.
- `Texto('Sexta, 17h40', x, y, tam='g'|'p', cor, fundo, ini, fim, entra='letras'|'cai'|'cai_livre'|'corta')`; `|` quebra linha. `cai` desce 40 px e atravessa o que houver em cima; `cai_livre` desce só o que couber sem passar por um rosto, ou sobe de baixo, ou aparece no lugar. Letra escura em fundo claro: `contorno=False`.
- `Balao('Corre!', alvo='pixel', ini, fim, tipo='fala'|'pensa'|'grito')`: alvo é nome de ator, ponto do mundo ou pixel.
- `Sobre(desenho, pos=(col,lin))` com `cartelas.celular([(s,'eu'|'ele','texto')], titulo, cor)`, `cartelas.papel(titulo, '+ feito|- por fazer|linha', carimbo='APROVADO')`, `cartelas.recado(texto)`, `cartelas.tela_cheia('erro')`.

### Efeitos, transições, tela dividida
- `efeitos=[Efeito('chuva', forca=1.), Efeito('exclama','pixel',ini=1.2), Efeito('fumaca',em=(x,y,z))]`. Há: chuva (`so_fora`, `longe`), respingo, fumaca, poeira (forte: `forca=2, cheia=True` põe mais bolas em vez de bolas maiores), particulas, faisca, linhas (`lado=True`), exclama (`texto='?'`), brilho, coracao, nota, zzz, gota, confete, feixe (`para=(col,lin)`), tremor, clarao, escuro, onda, sinal (`v=0..4`).
- Luz numa pessoa só, com `from acervo.efeitos import luz_na_pessoa`: `Efeito('luz_de_lado', quem='pixel', de=(1,0), borda='#F8CF72')` divide em claro e sombra (`de` aponta para a luz) e `Efeito('contraluz', quem='pixel')` risca a silhueta. Fica atrás dos outros efeitos se vier antes na lista.
- `entra=('iris',.5)` no plano que chega: corte, chicote, iris (`('iris',.6,dict(em=(90,120)))`), porta, blocos, linha, empurra, escurece, clarao, fusao (`dict(lado=2)` = grão maior). Sem `entra=`, corta seco. O que cada passagem diz está na Skill `clipforge-story-animation`, em `references/direcao.md`.
- `Plano(quadros=[Plano(...),Plano(...)], divisao='v'|'h'|'diag', falas=[...])`: de 2 a 3 quadros; em cada um, `centro=` escolhe a coluna (ou a linha, em 'h') que aparece.
- `moldura='lembranca'` ou `'cinema'`.
- Fecho: `v.plano(cartao_final('pixel', linha='...', entra=('iris',.6)))`. Canal sem logotipo: `cartao_final('cafe', nome='Café da Praça', fundo='#EFE7CB', cor='#26232B')`; a cor da letra é escolhida pelo fundo se faltar. A linha fica pelo menos 0,5 s inteira na tela. Dentro da cena, a peça `placa_marca` (também aceita `nome=`).
- Em arquivo à parte: `from acervo.efeitos import pisca` traz `entra=('pisca',.4)`, o olho de quem vê fechando de um plano para o outro, e `sobre=[pisca.palpebras(f)]`, as pálpebras em volta da imagem (`f(t)`: 0 = fechado, 1 = tela inteira).
- Efeito, moldura ou transição seus: `efeitos.EFEITOS['nome']=f` no arquivo do vídeo. O cache percebe quando a função muda.

### Estado da cena: `estado={...}`
Cada peça com nome pode mudar: `{'notebook':dict(tela='erro'), 'porta':[(0,0),(.6,1)], 'rack1':dict(cores={'led':'vermelho'}), 'van':dict(x=[(0,0),(2,-5)],roda=...), 'cabo':dict(v=[(0,0),(2,1)]), 'luz':.4, 'sol':0}`.
- Por peça: `x y z giro incl tomba visivel tom luz cores tela v`. `luz` e `sol` soltos valem para a sala inteira.
- Telas (`motor/telas.py`): off, ligada, codigo, erro, azul, certo, barra, alerta, chamada, grafico, mensagens; as que crescem usam `v`.
- Luz com forma de lanterna: `focos=[dict(p=(x,y,z),alvo=(x,y,z),ang=16,forca=.7)]`, com a sala escura (`luz=.3`).

### Sombra projetada: `sombras=dict(...)` ou uma lista (opção)
A sombra comum do ator é a da sala. Esta sai de uma luz escolhida, dobra em móvel e canto e dá o passo junto com a pessoa:
`v.plano('oficina', atores=Ator('zelador', pos=..., sombra=False), sombras=dict(de='zelador', luz=(-.6,1.2,1.6), tons=2))`.
- **De quem:** `de='nome'` do ator, ou `forma=` (um desenho, com `pos=(x,y,z)`). `tam`, `espelho` e, com `de=`, qualquer opção da pose mudam a silhueta: a sombra pode não ser a de quem a faz.
- **De onde:** `luz=(x,y,z)`, ou `foco=0`, a primeira lanterna de `focos=`: aí ela tira só a luz daquela lanterna.
- **Tom:** `tons=1` escurece um nível da cor, `2` dois; `alvo=.2` leva tudo ao mesmo tom. `visivel=` liga e desliga no tempo.
- **Sombra pequena sobre objetos miúdos** se quebrava entre um e outro: `miudo=.3` a mantém inteira sobre o que está a até 30 cm da superfície.
- Quem desenha por conta própria a partir de `Sala.compoe` lê em `g['tons']` o tom de cada ponto antes da cor, e em `g['tons_sem_sombra']` o de antes desta sombra.

## Som

Efeitos e música são código, sem amostra e sem download; WAV não entra no Git.

```
python comandos/acervo.py listar --tipo som --busca telefone
python comandos/sons.py ouvir patinho:triste                 # ou gerar <pasta> <ids>
python comandos/sons.py compor <música> <tempos.json> musica.wav      # grava também musica-quebras.json
python comandos/sons.py pista <lista.json> <tempos.json> efeitos.wav --musica musica.wav      # só para ouvir os efeitos sozinhos
python comandos/voz.py mixar <video.mp4> <tempos.json> <vozes ou -> saida.mp4 --trilha musica.wav --efeitos <lista.json> --cama
```

- A lista de efeitos (formato no começo de `som/pista.py`) prende cada som a um plano ou a uma fala. Mudou a duração das vozes, componha e misture de novo com o `-tempos.json` novo: a lista não muda. As duas listas
  aprovadas, em `acervo/sons/listas/`, servem de exemplo.
- **Lugar da voz (opção, desligada):** `{"personagem": "grilo", "voz": {"lugar": "rua", "distancia": "longe", "lado": -0.4}}` na lista de `mixar` vale para todas as falas dele; `{"fala": "x-f03", "voz": {"lugar": "ouvido"}}` vence numa fala.
  Lugares: `ouvido`, `sala pequena`, `sala média`, `rua`, `estação`, e `nenhum`, a voz como foi gravada. Distância: `perto` (padrão), `média`, `longe` ou metros. Lado: de -1 a 1, só se percebe no fone. A fala que não diz o lugar completa o do
  personagem. O eco passa do fim da fala; boca, legenda e as outras falas não mudam de tempo, e o nível da música continua o da voz gravada.
  Por isso uma fala longe pode sumir embaixo de música ou chuva: `mixar` avisa qual e quanto falta. Os números de cada lugar estão em `som/espaco.py`.
- `--cama` mantém a relação de volume entre a música e os efeitos que foram acertados com ela. Sem `--cama`, a trilha é uma faixa qualquer.
- A mistura anda de dez em dez segundos, com o som em arquivos provisórios: a memória não cresce com o vídeo, e a pasta temporária precisa de uns 45 MB por minuto de vídeo com música, 70 com `--cama`. Um vídeo com mais de 3 minutos espera a vez da máquina.
- Música composta com mais de 3 minutos espera a vez da máquina, como a mistura. Dez minutos levam de 7 a 10 minutos para compor, com cerca de 450 MB de memória, e pedem até 4,6 GB livres na pasta temporária do Windows enquanto compõem.
  O comando confere o espaço antes de começar e apaga os provisórios no fim, também se for cancelado.
- **Efeito novo:** uma função `nome(rng)` que devolve `(som, segundo do ataque)`, com a ficha ao lado: `semente`, `ataque`, `dura`, `volume_db`, `soa` (fraco, médio ou forte nesse volume, conferido por teste) e `direitos`, ou `variantes` com esses números para cada uma. `cena` diz onde ele cabe, quando o resumo não basta. `fundo` é laço.
  Depois, `python tests/test_sons.py grava`, que também recusa mudança em som já aprovado: para mudar um, crie uma variante.
- **Escolher música:** leia a ficha antes (`acervo.py ficha <música>`): gênero, clima, energia, tom, andamento, instrumentos, cada trecho com a cena para que serve, e como reusar. Quem escolhe não ouve; a ficha diz.
- **Música nova:** um arquivo com `partitura()`, em notas (`som/notas.py`), presa aos planos e às falas da história, e `tema(segundos)`, para outro vídeo da mesma marca. `sons.py provar` simula falas mais curtas e mais longas antes de gerar som. Música sem ficha completa
  não entra: `descricao` é de quem lê a partitura, `reuso` diz como usar de novo, e `medido` sai de `sons.py medido <música> <tempos.json>` e é conferido por teste.
- `aprovacao` na ficha só com as palavras literais do usuário. Quem gera não ouve: mede, e diz isso.
- **Vídeo que dá a volta:** `compor` apaga os últimos 0,45 s da música, e a volta ficaria com um buraco. Sem fala, a história mistura a própria trilha num anel, em que a cauda do fim entra no começo: `historias/shiva-hd-por-dentro/trilha.py` serve de exemplo.

### Vozes: cortar um bloco e toque de robô

```
python comandos/voz.py cortar <pasta do vídeo> bloco.wav ouvido.json <quem> <pasta nova> --dose 0.25
python comandos/voz.py robo entrada.wav saida.wav --dose 0.45
```

- `cortar` separa o áudio com todas as falas de um personagem, em ordem, em `<id>.wav` e `<id>.palavras.json`, prontos para `medir`. `ouvido.json` é o que o Whisper ouviu no bloco, `[["palavra", ini, fim], ...]` em segundos.
  Palavra que não bate com o roteiro para tudo, e nada é gravado. O corte cai no silêncio mais longo entre duas falas, e silêncio curto demais vira aviso. O bloco recebe um volume só.
- **Toque de robô (opção, desligada):** a mesma voz com a altura presa numa nota e um brilho de metal, por cima da original, que continua clara. `--dose` vai de 0 a 1: 0.25 é leve, 0.45 é médio. Duração e força não mudam. A conta está em `som/robo.py`.

## As cinco salas

| sala | peças com nome | x | z da câmera | cuidado ao virar |
|---|---|---|---|---|
| lotus | quadro estante mesa cadeira cadeira2 pasta caneca luminaria planta enfeite tapete aparador porta | -1,2 a 2,8 | até 6,0 | esquerda atrás da janela é parede lisa |
| pixel | painel estante blocos mesa notebook hd cabo_hd caneca cadeira planta luminaria tapete porta | -1,5 a 1,5 | até 5,0 | direita é parede vermelha lisa |
| atomx | rack1 rack2 cabo_vermelho plugue bobina escada carretel caixa_ferramentas placa planta_baixa luminaria bancada armario porta | -1,6 a 2,1 | até 5,8 | direita é parede lisa |
| shiva | painel bancada notebook multimetro bandeja frasco luminaria gaveteiro prateleira banco estante porta | -1,9 a 1,4 | até 5,6 | direita é azulejo sem peças |
| irisac | poltrona planta sino interfone planta_balcao relogio anel tapete balcao porta | -2,0 a 2,0 | até 6,0 | não passe de 30° à esquerda nem vire de costas: a parede é vazia |

`giro` até uns 25° para cada lado fica bom em todas. Contraplano (`giro=180, z=3.2`) funciona em lotus, pixel, atomx e shiva, nos dois formatos. `confere` avisa se a câmera sai do lugar.

## Lugares em arquivo à parte

Todos em `comandos/acervo.py listar --tipo lugar`. Estes dois trazem os enquadramentos aprovados em `CAMERAS` (nome: lugar, câmera, estado) e os pontos de gente e objeto em `LUGAR_DE`. Texto é parâmetro, e `extra=` recebe
uma função que põe as peças da história.

- **Sala da Cygana** (`acervo/lugares/estudio_cygana.py`): `cygana`, `cygana_noite`, `cygana_amanhecer` e `cygana_apagada`; consertada é o estado `conserto` de 0 a 1. Outro texto no painel: `@ambiente('minha')` sobre uma função que devolve
  `estudio_cygana('noite', textos=[(0,'LINHA UM'),(1,'@')], texto='PÃO 2|50')`; `@` é a linha que o estado `painel=dict(texto=)` troca e a barra marca onde entra a vírgula.
- **Praia** (`acervo/lugares/praia.py`): `praia` e `praia_tarde`; visor e placa do quiosque por `praia(hora, visor=, placa=)` ou pelo estado.

## Lugar novo

`@ambiente('nome')` sobre uma função que monta uma `Sala` e a devolve; `from salas import *` traz tudo. Interior: `S.comodo(esq=,dir=,fundo=,teto=,mat=,mat_piso=,tex_piso=,vaos_fundo=...)`. Com `dir` de 3 m ou mais a parede da direita não é criada: `parede_dir=True` a põe (opção, porque sala já aprovada foi filmada sem ela). Exterior: `exterior(S, rua=(z0,z1))` e `fachada(S,x,z,w,h,texto=,vaos=[...])` com `interior(...)` atrás dos vãos.
- Tudo em metros; a frente das peças olha para a câmera; `giro=90` encosta na parede direita, `-90` na esquerda.
- `S.amb` e `S.forca`: dia .33 e .56; interior .27 e .56; noite .15 e .20, mais luminárias.
- Quadro ou placa na parede esquerda: `quadro(..., giro=-90, sombra=False)`. A luz da sala vem de fora dessa parede e a sombra cairia solta no piso.
- Nome em tudo o que vai mexer: `with S.nome('caixa'): caixa_papelao(S,...)`.
- Cor nova: `rampa('minha', '#escuro', ..., '#claro')` com 6 tons, dentro da função.
- `Sala(..., limpa=True)`, para lugar novo: parede lisa sem manchas de tom e fio de 1 px que não some. Sem ela o desenho é o de sempre, para lugar já aprovado não mudar. Se uma luz fraca riscar curvas grandes na parede lisa, `luz_fraca=.2` apaga a borda da luz que não chega a um tom inteiro; a luz forte continua.
- Olhe de três ângulos antes de filmar: `S.render(cam=S.abertura.mais(giro=15),estavel=True)`.

### Peças (`acervo/objetos/`; a linha de cada função diz os parâmetros)
Técnica: cabo, cabo_marca, rack, bobina, escada, caixa_ferramentas, multimetro, frasco, roteador, wifi_teto, cone, gabinete, hd.
Escritório: mesa_escritorio, mesa_redonda, cadeira_giratoria, notebook, monitor, teclado, telefone_fixo, celular, papeis, folha, caixa_papelao, bebedouro, estante_caixas, gaveteiro, prateleira, banco, poltrona, sofa, lixeira, extintor, impressora, ar_condicionado, relogio, quadro, placa_marca, balcao, porta_parede, porta_vidro, janela, janela_redonda, vaso_redondo, planta_redonda.
Luz: luminaria_tubo, lampada_pendente, luminaria_pe, anel_luz. Uma fila acende com nomes `luz0`, `luz1`... e `estado={'luz1':dict(luz=[(.5,0),(.55,1)])}`.
Praia: quiosque, guarda_sol, espreguicadeira, coqueiro, moita, isopor, prancha, castelo, basculante, montanha_cocos.
Placas e papéis, com o texto por parâmetro: placa_aviso, placa_zebrada, placa_tabuas, bilhete_preso, painel_linhas, varal_papeis, rascunho_parede.
Consultório: carrinho_pecas, bandeja_metal, cartaz_raio_x.
De volume, giram em qualquer ângulo (`volume.py`): boia_pato, coco, colirio, virgula, chiclete, botao_pedestal, chinelos, bolsa_praia, oculos_uma_lente; no ar, `solto('coco', pos=, tomba=)` e, para o que passa a 1 m da câmera, `solto_de_perto`.
Na tela, por cima da cena (`na_tela.py`): suor, gota, respingo, avião com faixa e celular em chamada.
Rua: exterior, fachada, interior, reflexos, toldo, poste, arvore, banco_praca, guarda_corpo, poca, van, caminhao, carro, palete, caixa_dagua, antena.

As peças de perto dos seis vídeos aprovados estão em `acervo/objetos/` (`maos.py`, `pao_de_perto.py`, `papel_de_perto.py`, `consultorio_de_perto.py`, `flores_de_perto.py`, `conversas.py`, `marcas.py`), `acervo/efeitos/de_perto.py` e `acervo/lugares/salas_vestidas.py` (as salas das marcas com o que a história pôs nelas; a sala aprovada não muda).

De «Como funciona um HD?», para vídeo que explica uma coisa por dentro: `hd_aberto.py` (o HD e o motor em corte, gigantes e com cada peça num grupo: quem anda é a câmera) e `fio_de_cabelo.py`. Por cima da cena, `acervo/efeitos/explica.py`
(`placa_titulo`, `painel_medida`, `etiqueta_guia`, `selo`, só na vertical, e `vao_setas`) e `acervo/efeitos/encaixe.py` (`encaixe_junta`, `anel_grande`, `estilhacos`, `volta_fita`). As cores vão em `cores(...)`, no HD e no fio, e em `cores=dict(...)`, nos efeitos.
Os efeitos de letra põem a placa e o painel no alto, em linhas fixas.

### Peça nova
Uma função `f(S,x,z,giro=0,y=0.)` com `with S.em(x,z,y,giro):` e `S.caixa(x,y,z,larg,alt,prof,'rampa',tom,tex)` ou `S.cilindro(x,y,z,raio,alt,'rampa')` (y = base). `with S.junto():` tira o contorno entre partes. Na textura `t(q)`: `q.face` (frente, topo, dir, esq, tras, lado), `q.u q.v` em metros, `q.w q.h` tamanho da face, `q.fu q.fv` = um pixel naquele ponto (linha fina: `np.abs(q.v-.3)<q.fv`), `fx(q, máscara, 'rampa', nível 0 a 5)` para cor fixa, `letreiro(q, máscara, 'TEXTO', ('papel',5), alt=.2)`.

**O que não sai de caixa nem de cilindro** (furo, canto redondo, gota, fio que faz curva): `forma(S, x, y, z, (meia larg, meia alt, meia prof), f, 'rampa')`, de `acervo/tecnicas/forma_livre.py`. `f(x, y, z)` é a distância até a peça, negativa dentro,
e se monta com `circ`, `ret`, `gota`, `setor`, `uniao`, `menos` e `grosso`. Aqui y é o meio da peça, não a base. Desenha mais devagar que uma caixa: use onde a forma aparece.

## Armadilhas
- Letra em placa só se lê com `alt*252/z >= 7` pixels (14 com `tam='g'`), e quase de frente: `confere` mede toda placa feita com `letreiro`. Logotipo na cena: `placa_marca` avisa quando está pequena.
- A `lotus` não tem símbolo em vetor no repositório: o fecho escreve só o nome. A flor existe em pixels, em 46 e 24 de largura (`acervo/objetos/flor_lotus.py`), para a placa: `placa_lotus(..., simbolo=flor_lotus())`.
- Câmera do alto (incl abaixo de -35): os personagens são recortes em pé e parecem deitar para trás. Use `vista='cima'`; móveis e plantas em recorte continuam com o defeito.
- Plantas, árvores e pessoas são recortes: sempre de frente para a câmera.
- Não use `escala` em close nem aproxime além de 1,5× da distância original nas salas aprovadas: a textura mostra blocos.
- Matrizes de `gente` e `rosto` são só para leitura: `.copy()` antes de pintar.
- `Ator(cor=)` é tinta de luz sobre a pessoa, não a cor da camisa: prefira escrever `luz=` e `camisa=`.
- Só as ações de andar movem as pernas: em outra ação, mudar `pos` faz o corpo deslizar.
- `Solto` que some com a câmera inclinada está, quase sempre, com o `y` abaixo da mesa ou da bandeja; `confere` diz quantos centímetros. `Solto(..., apoiado=True)` o põe em cima do
  que houver naquele `(x, z)` e a superfície deixa de cortar a metade da frente dele.
- `Solto` muito perto da câmera engrossa o contorno: prefira `Sobre` com o desenho no tamanho certo.
- Mudar `estudio.py`, `motor/`, `gente/`, uma das cinco salas aprovadas ou um arquivo do acervo que eles importam refaz o cache de todos os vídeos; mudar outro arquivo do acervo refaz só os vídeos que o importam; mudar um comando não refaz nada. Ambientes e desenhos do vídeo ficam na pasta dele.
- Mexeu na base? `python scripts/run_tests.py pixelstudio` (da raiz): as cinco salas, o elenco e os closes têm de sair iguais. Mudança que altere vídeo aprovado entra como opção desligada.

## Velocidade
44 s de vídeo com 15 planos: 55 s do zero, com 5 processos de uns 130 MB. Folha de 24 quadros: cerca de 6 s. Com 2 processos, um vídeo de 50 s do zero leva de 2 a 3 min.
