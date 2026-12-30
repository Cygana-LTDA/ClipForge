# gente.py: personagens de corpo inteiro

Pessoas e gato em pixel art, no estilo 2 aprovado, com esqueleto articulado, mais a `cygana`, que é um olho com mãos e pés soltos. São 59 ações (e mais 22 em arquivos à parte), 4 vistas mais a de cima, 41 objetos e 20 personagens. Só numpy.

```python
from gente import desenha, em, ACOES, PASSO, OBJETOS
d=desenha('lotus',vista='lado',acao='andar',t=.25,boca=2,espelho=True)
d['img'], d['m']      # cor (float 0..1) e máscara
d['ancora']           # (coluna, linha) do chão entre os pés
d['maos']             # onde estão as mãos, para encostar algo nelas
```

O resultado vem de cache: **não escreva em cima dele, copie**. Em `estudio.py`, o `Ator` já chama tudo isto: calcula a fase do passo pela distância andada, escolhe vista e espelho e suaviza a troca de ação.

## Parâmetros

| Nome | O que é |
|---|---|
| `quem` | um id da tabela do elenco |
| `vista` | `frente`, `lado`, `3q_costas`, `costas`. `lado` e `3q_costas` olham para a ESQUERDA; `espelho=True` olha para a direita. `cima`: o corpo visto de cima, com `girar` para o rumo |
| `acao`, `t` | nome da tabela e segundos dentro dela. Quem repete dá a volta sozinho; quem é «uma vez» segura a última pose |
| `boca` | 0 a 3 |
| `olhar` | (x, y) de −1 a 1 |
| `piscar` | `True`, `False` ou `'auto'` |
| `expressao` | `neutro`, `feliz`, `preocupado`, `surpreso`, `bravo`, `cansado`, `confiante`, `desconfiado`, `rindo`, `segurando_riso`, `emocionado`, `faroeste`, `culpado`: as mesmas do close |
| `objeto` | um nome da lista de objetos; `'nenhum'` tira o objeto da pose aprovada (chave da Shiva, notebook da Pixel) |
| `escala` | 1,0 = 63 px por metro. Testado de 0,6 a 2,0. Entre 0,97 e 1,03 vale 1,0 |

### Extras

| Nome | Para quê |
|---|---|
| `camisa=0,1,2` | camisa e boné do `fornecedor`: cinza, verde-musgo, bege. Aqui, em `desenha`, o nome antigo `cor` também vale; no `Ator`, `cor` é a tinta de luz |
| `mostra=True` ou 1 a 4 | o objeto de uma mão sai maior (`True` = 1,8 vez), desenhado de novo com mais detalhe e com a mão por cima; também em `abracar_objeto` |
| `bigode='caido'` | bigode com as pontas para baixo da boca (`zelador`, `encanador`, `estoquista_b`): não se confunde com um sorriso; vale também no close |
| `roupa='paleto'`, `'gravata'`, `'avental'` | paletó do `florista`, gravata-borboleta do `encanador`, avental de padaria em qualquer pessoa |
| `farinha=0..1` | respingos de farinha |
| `fone`, `capacete`, `arnes` = `True` | fone de atendimento, capacete e cinto de segurança (AtomX no alto) |
| `lupa=True` ou `'baixa'` | lupa de cabeça da Shiva, erguida ou sobre os olhos |
| `capuz='baixo'` | `crianca` sem o capuz, com os cachos à mostra |
| `sem_flor=True` | `florista` depois que a flor cai |
| `objeto2='maleta'` | segundo objeto, na outra mão (com `objeto='escada'` no ombro, por exemplo) |
| `itens='pao'` ou `'shiva'` | o que está na bandeja ou assadeira; `'shiva'` = três bolachas e o dinossauro |
| `rosto=1` | em `vista='cima'`: cabeça erguida, rosto para a câmera |
| `para` | em `apontar`: `lado`, `frente`, `cima`, `baixo`, `outro` |
| `altura`, `assento` | altura em metros da mesa (0,75) e do assento (0,45) |
| `alto=True` | em `na_escada`, braço erguido |
| `mao='e'` ou `'d'`, `andando=True` | em `telefone`: a mão; e falar andando |
| `cabeca_vista`, `cabeca_espelho`, `cabeca_baixa`, `girar` | virar só a cabeça, baixar a cabeça, girar o corpo alguns graus |
| `de=(acao,t)`, `mix=0..1` | mistura com outra ação (a função `em` faz isto) |
| gato: `treme`, `sobe`, `salto` | tremor na caixa, quanto sai dela, altura do salto |

Argumento que nada no desenho lê é erro, com o nome parecido (`altrua=` sugere `altura=`). O que uma ação de vídeo lê com `x.get('nome')` já vale.

## Ações

«Passo» = metros por ciclo do `lotus`; as outras pessoas estão na tabela seguinte. Em `subir_escada` é altura.

| Ação | Duração (s) | | Passo (m) | Observação |
|---|---|---|---|---|
| `abracar` | 0.90 | uma vez | · | fecha os braços à frente e fica; ponha a outra pessoa 0,28 m à frente, virada para esta |
| `acenar` | 1.20 | repete | · | tchau |
| `agachado` | 3.20 | repete | · | de cócoras, parado |
| `agachado_mexer` | 1.20 | repete | · | mexe em algo a 0,20 m do chão à frente (`altura` em metros) |
| `agachado_telefone` | 3.20 | repete | · | escondido, agachado, telefone no ouvido |
| `agachar` | 0.90 | uma vez | · | de cócoras; termina em `agachado` |
| `ajoelhar` | 1.10 | uma vez | · | desce num joelho e estende o `objeto` com as duas mãos; segura no fim |
| `andar` | 0.83 | repete | 1.02 | 10 desenhos; com `objeto` os braços carregam |
| `andar_devagar` | 1.17 | repete | 0.80 | passo pesado, de quem chega como herói |
| `apoiar_mesa` | 3.20 | repete | · | mãos apoiadas na mesa de 0,75 m, corpo inclinado |
| `apontar` | 1.10 | uma vez | · | `para` = 'lado' | 'frente' | 'cima' | 'baixo' | 'outro'; segura no fim |
| `bracos_alto` | 1.40 | repete | · | procura sinal: `objeto` (celular, tablet, leitor) no alto, na ponta dos pés |
| `cabeca_na_mesa` | 1.40 | uma vez | · | desaba de cansaço sobre o balcão de 0,95 m (`altura`), braços esticados |
| `cocar_cabeca` | 1.80 | repete | · | dúvida; melhor de frente |
| `comemorar` | 1.00 | repete | · | pula com os punhos para o alto |
| `correr` | 0.67 | repete | 1.90 | 8 desenhos, com voo |
| `cruzar_bracos` | 0.80 | uma vez | · | fecha os braços e fica (respira) |
| `dar_de_ombros` | 1.20 | uma vez | · | «não sei»; com `piscar=True` vira «e agora?» |
| `desanimar` | 1.40 | uma vez | · | ombros caem, cabeça baixa, suspiro |
| `desviar_pes` | 1.60 | repete | · | levanta um pé, depois o outro, olhando para o chão |
| `digitar` | 1.00 | repete | · | em pé, balcão ou mesa de 0,75 m a 0,30 m à frente; `altura` muda |
| `digitar_sentado` | 1.00 | repete | · | mesa de 0,75 m |
| `duelo` | 2.40 | repete | · | mão perto do cinto, dedos mexendo, pernas abertas |
| `em_pe` | 3.20 | repete | · | braços soltos, respira; é a pose neutra de todos |
| `empurrar_porta` | 1.40 | uma vez | · | empurra com a mão direita, corpo entra junto; de lado ou de costas |
| `encostar_ouvido` | 1.20 | uma vez | · | inclina e escuta algo sobre a bancada, a 0,95 m |
| `engatinhar` | 1.00 | repete | 0.55 | só de lado e 3/4 de costas |
| `enxugar_olho` | 2.20 | repete | · | passa o `objeto` (guardanapo) ou a mão no olho; expressao=preocupado ou feliz |
| `esconder_mao` | 0.70 | uma vez | · | leva a mão direita para trás das costas e fica |
| `estender` | 1.00 | uma vez | · | entrega o `objeto` à frente; no fim o braço fica esticado |
| `facepalm` | 1.70 | uma vez | · | mão na testa, ombros caem, cabeça baixa |
| `falar` | 3.40 | repete | · | gestos calmos; use boca= para a fala |
| `falar_forte` | 2.40 | repete | · | conta nos dedos e bate a mão; para bronca, venda, urgência |
| `levantar` | 1.15 | uma vez | · | o contrário de sentar; termina em pé 0,30 m à frente da âncora |
| `levantar_objeto` | 1.60 | uma vez | · | ergue o `objeto` como troféu com a mão direita; segura no fim |
| `mao_cintura` | 3.20 | repete | · | mãos na cintura, orgulho ou impaciência |
| `mao_peito` | 2.00 | uma vez | · | mão no peito, comovido |
| `mao_queixo` | 3.20 | repete | · | pensando |
| `morder` | 2.00 | uma vez | · | leva o `objeto` à boca aos 0,5 s, morde, mastiga (boca= alterna sozinha) |
| `na_escada` | 3.20 | repete | · | parado no degrau (0,25 m do chão), uma mão segura; `objeto` na outra |
| `nao` | 1.00 | repete | · | faz que não |
| `olhar_em_volta` | 2.80 | repete | · | procura algo dos dois lados |
| `palmas` | 0.50 | repete | · |  |
| `parado` | 3.20 | repete | · | a pose aprovada de cada um (t=0 difere do desenho original em 2 a 10 pixels) |
| `pegar` | 1.50 | uma vez | · | pega da mesa (0,75 m) à frente; a partir de 0,65 s o `objeto` está na mão |
| `pegar_chao` | 1.90 | uma vez | · | agacha, pega do chão com as duas mãos e levanta; de lado fica melhor |
| `puxar` | 0.90 | uma vez | · | agachado, arranca algo do chão num puxão (termina em pé de braço alto) |
| `sacar` | 0.60 | uma vez | · | puxa o aparelho do cinto e ergue ao lado da cabeça (nunca apontado para alguém); `objeto` leitor ou tablet |
| `segurar` | 3.20 | repete | · | parado com o objeto de `objeto` |
| `sentado` | 3.20 | repete | · | assento de 0,45 m (`assento` muda); âncora = embaixo do quadril |
| `sentado_falar` | 3.00 | repete | · | gestos calmos, sentado |
| `sentar` | 1.25 | uma vez | · | começa em pé 0,30 m à frente da âncora (os pés não saem do lugar) e termina em `sentado` |
| `sim` | 1.00 | repete | · | faz que sim |
| `sovar` | 1.10 | repete | · | sova na mesa de 0,75 m (`altura` muda) à frente |
| `subir_escada` | 1.00 | repete | 0.57 | escada de mão à frente (de costas ou de lado); PASSO aqui é a ALTURA por ciclo |
| `susto` | 1.10 | uma vez | · | encolhe, salta para trás e congela; expressao=surpreso |
| `telefone` | 3.20 | repete | · | telefone no ouvido; use boca= para falar. `mao`='e' troca a mão |
| `telefone_dois` | 1.60 | repete | · | um celular em cada orelha, corpo indo de um para o outro |
| `vibrar` | 0.90 | repete | · | comemora sem pular: braços no alto, balança (para o alto de escada, cadeira, grupo) |

Apelidos aceitos: `carregar` (= `andar` com objeto), `neutro` (= `em_pe`), `ajoelhar_estender`, `abraçar`, `coçar_cabeça`, `cruzar_braços`, `aplaudir`, `comemorar_parado`.

### Ações em arquivo à parte

O vídeo as importa: `from acervo.acoes import deitar, abracar`.

| Ação | Vista | Observação |
|---|---|---|
| `deitado` | `lado` | de costas, pés à esquerda; a âncora é o meio do corpo e a altura do colchão vai em `Ator(y=.5)`. `ergue=0..1` senta, `joelho=0..1` dobra as pernas, `maos='barriga'`, `'lado'` ou `'nuca'` |
| `deitado_brucos` | `lado` | apoiado nos braços; `ergue=` levanta o peito, `joelho=1` balança os pés no ar |
| `abracar_objeto` | todas | aperta no peito o que está em `objeto`; `forca=0..1`. Objeto pequeno: junte `mostra=2` |
| `abracar_movel` | `lado` é a melhor | braços em volta de algo da sala, à frente da pessoa; `altura=` e `larg=` em metros. De lado, peito e rosto encostam, o braço de cá dobra na face da frente e, se alcançam (como em `abracar_em_volta`), os dedos do de lá aparecem na borda; `perto=` é a distância do meio da pessoa à face de cá (0,2): encoste a pessoa no móvel |
| `abracar_em_volta` | `lado` | abraço fechado em poste, armário ou pilha de caixas: o braço de cá passa pela frente e os dedos da outra mão aparecem na borda de lá. `larg=` é a largura que a câmera vê, `perto=` a distância do meio da pessoa à face de cá (0,22) e `altura=`, em metros. Os dedos só aparecem se o braço chega lá: `perto + larg` até uns 0,68 m no adulto e 0,43 m na criança |
| `ponta_dos_pes`, `dedo_congelado`, `apertar_botao`, `recolher_dedo`, `dedo_preso` | `lado` | em `botao.py`. O dedo e um botão; `alvo=(distância, altura)` em metros é o mesmo nas cinco, então o dedo não pula na troca |
| `vestir_boia`, `andar_boia`, `parado_boia`, `abracar_pato` | todas | em `boia.py`. Já vestem a boia; nas ações seguintes ela fica com `boia=True`. `vestir_boia` com `vem_de=-.4` começa curvado, puxando a boia de quem está ao lado |
| `sentado_coco`, `tomar_coco`, `estender_coco`, `telefone_coco`, `olhar_embaixo`, `procurar_canudo` | todas | em `coco.py`. `objeto=` troca o coco |
| `baixar_oculos` | `frente` | em `oculos.py`. Desce os óculos escuros até a ponta do nariz; depois, `escuros=1.` |
| `soterrado` | `frente` | em `soterrado.py`. Só a cabeça e um braço para fora; `no_monte(x, z)` devolve o `Ator` na altura do monte de cocos |

`Ator(deita='dir')` vira qualquer desenho de pé um quarto de volta, com a cabeça para esse lado: quem dorme visto de cima, com `piscar=True`. `vista='cima'` serve a qualquer ação; com `rosto=1` a pessoa ergue a cabeça e o rosto aparece, com todas as expressões e a boca da fala.

### Começar no meio e emendar

`acao=('levantar_objeto', .4)` começa 0,4 s adiantada. `acao=[(0,'puxar'), (1.,('levantar_objeto','emenda'))]` começa no ponto em que braços e quadril estão mais perto de onde a ação anterior os deixou: o braço não desce e sobe de novo. `emenda` procura nos primeiros 70% da ação; ação sem pose parecida continua dando um salto pequeno, que a passagem suaviza. No primeiro meio segundo, ombro e cotovelo giram direto da pose de antes para a nova, sem o impulso que a ação tem quando começa de braço baixo.

### Andar sem escorregar

Velocidade = `PASSO[quem][acao] / ACOES[acao]['dur']`. Se a velocidade for outra, mude o `t`, não a posição: `t = distancia / PASSO * dur`.

| id | andar | andar_devagar | correr |
|---|---|---|---|
| `lotus` | 1.02 | 0.80 | 1.90 |
| `pixel` | 1.02 | 0.80 | 1.90 |
| `atomx` | 1.02 | 0.80 | 1.90 |
| `shiva` | 1.02 | 0.80 | 1.90 |
| `irisac` | 1.02 | 0.80 | 1.90 |
| `lotus_b` | 1.02 | 0.80 | 1.90 |
| `padeira` | 0.90 | 0.70 | 1.67 |
| `fornecedor` | 1.02 | 0.80 | 1.90 |
| `zelador` | 1.05 | 0.82 | 1.96 |
| `dona_gato` | 0.97 | 0.76 | 1.80 |
| `estoquista_a` | 0.90 | 0.70 | 1.67 |
| `estoquista_b` | 1.10 | 0.86 | 2.05 |
| `mae` | 0.97 | 0.76 | 1.80 |
| `crianca` | 0.59 | 0.46 | 1.10 |
| `florista` | 1.02 | 0.80 | 1.90 |
| `namorada` | 0.96 | 0.75 | 1.79 |
| `encanador` | 0.97 | 0.76 | 1.80 |
| `gato` | 0.17 | · | 0.29 |
| `cygana` | 0.44 | · | 0.84 |

Medido: o pé de apoio desliza até 0,3 px nas pessoas da casa e até 1,1 px no elenco de apoio.

### Sentar e levantar

A âncora de quem está sentado fica embaixo do quadril. `sentar` começa em pé 0,30 m à frente dela e `levantar` termina ali (`gente.SENTA_FRENTE`). Pare a pessoa 0,30 m à frente da cadeira e troque a posição para a cadeira no mesmo desenho em que começa `sentar`.

### Abraçar

As duas pessoas usam `abracar`, uma com `espelho=True`, a cerca de 0,37 m entre as âncoras (adulto com criança: 0,48 m).

### Gato

Só de lado e quase de frente quando sentado; `espelho` vira. `gato` também é um objeto, para ficar no colo.

| Ação | Duração (s) | |
|---|---|---|
| `parado` | 3.00 | repete |
| `andar` | 0.80 | repete |
| `correr` | 0.50 | repete |
| `sentado` | 6.60 | repete |
| `deitado` | 3.40 | repete |
| `dormindo` | 3.40 | repete |
| `pular` | 0.75 | uma vez |
| `caixa` | 3.00 | repete |
| `susto` | 0.50 | repete |

### Personagem sem esqueleto de gente

O `gato` e a `cygana` registram o próprio desenho com `registra_proprio(id, corpo=, acoes=, close=, passo=, ...)` (`gente_elenco.py`). Daí em diante valem como os outros em `Ator`, `Close`, legenda, `confere` e `acervo.py`: o estúdio só consulta esse registro, sem condição por nome.

**Cygana** (`from acervo.personagens import cygana` no `video.py`; só quem importa a carrega). O corpo é a linha do símbolo oficial e **nunca é espelhado**: `espelho=True` troca o lado das mãos, dos pés, do olhar e do pendor. Só visto de costas ele aparece ao contrário.

- Ações: `parado`, `falar`, `andar`, `correr`, `frear`, `susto`, `panico`, `desconfiar`, `cansado`, `satisfeito`, `apontar`, `avisar`, `nao` (com o dedo), `digitar`, `digitar_dormindo`, `piscar`, `empurrar_arco`, `boiar`. As 13 expressões das pessoas mudam só a linha. `espelho` não vale em `empurrar_arco`, que depende da ponta solta do símbolo.
- Lado, igual às pessoas: `vista='lado'` olha para a esquerda e `espelho=True`, para a direita. O mesmo vale para `andar`, `correr` e `frear` em qualquer vista. De frente, `apontar` e `avisar` usam a mão da direita da tela; `espelho=True` usa a outra.
- Fala: não tem boca. O arco e o corpo se mexem um pouco no tempo das palavras, o mesmo da legenda, e param quando ela ouve.
- Partes soltas: `corpo=False`, `maos=False`, `pes=False`; `maos=[None,'aviso']` diz [esquerda, direita] pela pose; `maos=[dict(p=(-8,30,0),ang=30,pose='junta'),None]` diz também o lugar, em pixels a partir do chão. Poses em `cygana.POSES`.
- Encaixes: `reflexo='botao'` dentro do anel (`('botao',0.)` = apagado), `acessorio='boia'` preso ao corpo, `objeto='caneca'` na mão. O vídeo registra os dele com `@cygana.reflexo(nome)`, `@cygana.acessorio(nome, onde=, raio=)` e `@cygana.na_mao(nome)`.
- Já prontos em `from acervo.objetos import no_olho`: acessórios `pato`, `pato_dir`, `oculos` (lente translúcida), `virgula` (e `virgula_media`, `virgula_pequena`) e `bilhete`, `frasco` na mão e reflexos `botao_dedo` e `patinho`. Em lista, cada item de `acessorio`, `maos` e `pes` pode andar no tempo: `acessorio=['pato', dict(nome='oculos', dy=[(0,0.),(.6,14.)])]`.
- Linha à mão, por cima da ação: `fecha` (0 a 1), `arco`, `furo`, `ponta`, `gira`, `pende`, `estica`, `pulo`, `treme`. `mesa=False` tira a mesa de `digitar`.
- `Close('cygana', reflexo=, mao='aviso', acao=, pes=True)`: sem `mao` nem `acao`, só o corpo. O desenho é refeito no tamanho do close, sem ampliar pixel.
- Ela pisca sozinha como as pessoas, e a piscada passa por cima de `fecha`: em cena de olhar, `piscar=False`. Com fala, `parado` vira `falar`, que move a mão direita: para ela ficar onde está, dê a mão inteira em `maos`.
- `acabamento='luz'` (padrão provisório) ou `'linha'`, uma cor chapada.
- Ela é vermelha e vazada: em parede cheia ou vermelha some. Prefira fundo liso atrás do anel.

A forma vem de `animation/src/brand/logos.data.ts` e fica copiada no item. `tests/test_cygana.py` falha se as duas se afastarem ou se o desenho em repouso mudar 1 pixel do aprovado (`tests/cygana.json`).

## Objetos

`assadeira`, `bandeja`, `bolacha`, `buque_girassois`, `buque_rosas`, `cabo`, `caixa`, `caixa_anel`, `caneca`, `caneta`, `cartao`, `celular`, `chave_fenda`, `chave_inglesa`, `cobertor`, `computador`, `convite`, `dinossauro`, `escada`, `folha`, `fone`, `gato`, `guardanapo`, `lanterna`, `leitor`, `maleta`, `medidor`, `notebook`, `pao`, `pao_queijo`, `pastas`, `pilha`, `pinca`, `placa`, `prancheta`, `rolo_massa`, `tablet`, `trena`.

`escada` vai no ombro. `cobertor` é o computador enrolado no cobertor xadrez, com a tomada pendurada. `pilha` são as três pastas juntas.

## Exemplos

```python
desenha('mae','lado','correr',t,objeto='cobertor',espelho=True,expressao='preocupado',boca=2)
desenha('fornecedor','frente','apontar',.8,cor=1,para='lado',objeto='prancheta')
desenha('atomx','lado','andar_devagar',t,objeto='escada',objeto2='maleta')
desenha('atomx','costas','na_escada',t,capacete=True,arnes=True)
desenha('florista','lado','ajoelhar',t,objeto='buque_rosas',roupa='paleto')
desenha('shiva','frente','segurar',t,objeto='bandeja',itens='shiva',lupa=True)
desenha('gato','lado','caixa',t,treme=True)

# sequência com troca suave (sem `estudio.py`)
r=[(0,'andar'),(1.,'pegar',dict(objeto='caneca')),(2.6,'falar')]
desenha('lotus','lado',**em(r,t))
```

## Limites: o que evitar

- **`engatinhar`** só em `lado` e `3q_costas`; de frente e de costas dá erro de propósito, como as ações deitadas.
- **`vista='cima'`** foi feita para a câmera com `incl` perto de -60 e serve de -45 a -80. Sem `rosto=1` não tem expressão nem boca. Com ele, dá para falar e reagir olhando para a câmera, até uns 60° de giro; de lado e de costas para o alto da tela o rosto some, como deve.
- **`cabeca_na_mesa`** só de lado; de frente parece que a pessoa caiu.
- **`encostar_ouvido`** é debruçar para escutar: a cabeça não deita na peça. O gesto exato pede o close.
- **`sovar`**, `morder`, `ajoelhar`, `estender`, `sacar`, `puxar`, `pegar_chao`: de lado se entende melhor.
- **`apontar` de lado**: use `para='frente'` (o padrão nessa vista). `para='lado'` com `vista='lado'` aponta para a câmera e não se lê.
- **Escada no ombro**: de lado é ótima; de frente fica curta.
- **Objetos pequenos** (`cartao`, `celular`, `bolacha`, `lanterna`, `pinca`) somem em parte atrás da mão, de frente e em escala 1. Se o objeto é a piada, use `mostra=`, close (`Close(mao=dict(pose='mostra', objeto=...))`), `cartelas.py` ou escala 1,6.
- **Bigode branco** (`zelador`, `encanador`) parece um sorriso em escala pequena. Em cena de medo ou tristeza, `bigode='caido'` resolve.
- **Braço para o alto** ocupa cerca de 0,4 m acima da cabeça: deixe espaço no quadro.
- Fora da escala 1,0 a cabeça é ampliada com contorno refeito e muda um pouco. Evite zoom contínuo cruzando 1,0 no meio de um plano parado.
- **Boca que some de longe:** abaixo da escala 1,0 o rosto é o desenho grande reduzido, e a boca vira pontos soltos. `Ator(..., boca_nitida=True)` desenha olhos e boca no tamanho em que a pessoa sai. É opção: muda o rosto de quem já foi aprovado. Vale para quem tem esqueleto de gente.
- `sim` e `nao` são discretos no corpo inteiro (1 a 2 px); para valerem como resposta, use close.

## Quanto da tela a pessoa ocupa

Alguém de 1,70 m, com a câmera em `z=0`; a distância é o `z` do `Ator` menos o da câmera.

| Distância | Vertical, `f=252` | Horizontal, `f=335` (marcas e lugares fechados) | Horizontal, `f=252` (lugares abertos) |
|---|---|---|---|
| 1,6 m | 92% da altura, 1,1 m de largura | 147%, 2,3 m | 110%, 3,0 m |
| 2,1 m | 71%, 1,5 m | 111%, 3,0 m | 84%, 4,0 m |
| 2,6 m | 58%, 1,9 m | 90%, 3,7 m | 69%, 5,0 m |
| 3,6 m | 41%, 2,6 m | 65%, 5,2 m | 49%, 6,9 m |
| 4,5 m | 34%, 3,2 m | 52%, 6,4 m | 40%, 8,6 m |

Altura = da cabeça aos pés sobre a tela; largura = quanto de cena cabe naquela distância. O corpo é desenhado até a escala 2,0; mais perto (2,0 m com `f=252`, 2,7 m com `f=335`) o pixel é ampliado e aparece maior que o da sala: use `Close`.

## Elenco e cores (rampa: da sombra à luz)

As cores estão numa tabela só, `gente/gente_cores.py`, que o corpo e o close leem. Cor nova: `rampa('nome', 5 tons)` para pano e pele, `cabelo('nome', 5 tons)` para cabelo e barba; as duas valem nos dois tamanhos. O que cada um usa está no arquivo dele em `acervo/personagens/`. Os personagens são chamados sempre pelo id.
- Da casa, cada um preso à sua marca: `lotus`, `lotus_b`, `pixel`, `atomx`, `shiva`, `irisac`. Visual aprovado: não mude.
- **Equipe da Lotus** (`from acervo.personagens import equipe`): quatro pessoas, A a D, com três roupas cada, só para os canais da casa. O id é `equipe_<a a d>_<roupa>`: `a_linho`, `a_polo`, `a_moletom`, `b_blusa`, `b_polo`, `b_jardineira`, `c_verde`, `c_polo`, `c_blazer`, `d_marrom`, `d_polo` e `d_vestido`. Roupa nova é mais uma linha `_poe(...)`. O campo `mechas` do corpo desenha cabelo comprido, que cai por cima do ombro; `vista='cima'` ainda mostra o cabelo curto.
- De apoio, inventados, livres para qualquer canal: a tabela.

| id | pele | cabelo (escuro, meio, claro) | barba | íris | roupa de cima | outras | como é |
|---|---|---|---|---|---|---|---|
| `padeira` | `tan` #33202B #643B34 #90583F #B5805A #CC9C72 | `prata` #5A5560 #8E888C #C4BEB4 | #6E6668 #8E888C | #2A1812 | `mostarda` #38201C #6A4020 #9C6726 #C28F36 #D9B257 | calça/perna `tan` #33202B #643B34 #90583F #B5805A #CC9C72; sapato `brown`; baixo `white` #38333F #665F68 #9A9189 #C2B89E #DAD0B0; lenco `creme` #4A3C40 #83706A #B9A48A #D8C7A2 #E8DDBC; batom #A03C34; bolinha #B4402E | ~55 anos, baixa e forte; coque grisalho com lenço creme de bolinhas vermelhas; vestido mostarda até o joelho, avental branco, tamanco marrom |
| `fornecedor` | `rosada` #40242E #824B46 #B0745F #D3A184 #E6C2A0 | `castanho` #221618 #43291F #6E4A30 | #3A2620 #553A2A | #2E1C14 | `claro` #34343E #5C5E68 #8A8D90 #B2B3AC #CFCBBB | calça/perna `slate` #0B0E14 #171C25 #26303B #374450 #505A5C; sapato `brown` | ~40 anos; boné da cor da camisa; `cor=0` cinza, `1` verde-musgo, `2` bege; calça ardósia; cabelo castanho curto, barba por fazer |
| `zelador` | `escura` #1C1018 #3A2022 #5A3429 #7A4C36 #966548 | `branco` #8A8480 #BDB7AC #E2DDCE | #B4AEA4 #DCD6C8 | #1C1010 | `claro` #34343E #5C5E68 #8A8D90 #B2B3AC #CFCBBB | calça/perna `grey` #201F28 #3C3B45 #5C5B60 #7F7C76 #9C9682; sapato `shoe`; baixo `verde` #0E1A1A #1B322C #2E4E3E #486B4F #6E8A62 | ~62 anos, magro e alto; cabelo e bigode brancos; camisa cinza-clara de manga comprida, colete verde-escuro, chaves no cinto |
| `dona_gato` | `browns` #2B1A26 #54302C #7C4933 #9E6A47 #B88659 | `escuro` #140E12 #2A1C1C #4C342C | #1C1416 #33241F | #1C1010 | `amarelo` #3E2A1A #80581E #BE8E2C #E2B646 #F2D578 | calça/perna `pijama` #22263C #40486A #66749A #92A0B8 #BCC4CC; sapato `sneak`; batom #96403A; oculos #4E3428; bolinha #C0443A | ~32 anos; tranças presas no alto, óculos redondos escuros; moletom amarelo grande, calça de pijama azul xadrez, uma meia e uma pantufa |
| `estoquista_a` | `rosada` #40242E #824B46 #B0745F #D3A184 #E6C2A0 | `acaju` #2A1418 #552A20 #8A4C30 | #4A2A24 #6A3E2C | #4A5A3A | `creme` #4A3C40 #83706A #B9A48A #D8C7A2 #E8DDBC | calça/perna `brown` #120C12 #2A1A22 #452B28 #5C3D2B #7A5932; sapato `shoe`; baixo `verde` #0E1A1A #1B322C #2E4E3E #486B4F #6E8A62; batom #A85048; bolinha #4E8A62 | ~25 anos, baixinha; sardas, rabo de cavalo ruivo-escuro; camiseta creme, colete verde, calça marrom, bota |
| `estoquista_b` | `tan` #33202B #643B34 #90583F #B5805A #CC9C72 | `black` #0C0B11 #1C1A22 #34313A | #16141A #282428 | #2A1812 | `xadrez` #1C1210 #3E261C #694430 #8E6444 #B08A60 | calça/perna `slate` #0B0E14 #171C25 #26303B #374450 #505A5C; sapato `brown`; chapeu `palha` #3C2A1E #7A5A34 #B08A4E #D0AC68 #E8CD90 | ~48 anos, bem alto; bigode preto grosso, chapéu de palha; camisa xadrez marrom, suspensório escuro |
| `mae` | `escura` #1C1018 #3A2022 #5A3429 #7A4C36 #966548 | `escuro` #140E12 #2A1C1C #4C342C | #1C1416 #33241F | #1C1010 | `capa` #25343A #466458 #739A7C #A2C29A #C8DCB8 | calça/perna `pants` #07080B #0F1117 #181B22 #242830 #34363A; sapato `sneak`; baixo `white` #38333F #665F68 #9A9189 #C2B89E #DAD0B0; batom #8E3430; listra #3A4A6A | ~38 anos; cachos curtos volumosos; capa de chuva verde-clara aberta, camisa branca de listra azul, tênis claro |
| `crianca` | `escura` #1C1018 #3A2022 #5A3429 #7A4C36 #966548 | `escuro` #140E12 #2A1C1C #4C342C | #1C1416 #33241F | #1C1010 | `amarelo` #3E2A1A #80581E #BE8E2C #E2B646 #F2D578 | calça/perna `slate` #0B0E14 #171C25 #26303B #374450 #505A5C; sapato `petroleo`; dino `dino` #1A2A1C #32502C #55803A #7DA64C #A8C66E | 6 anos, corpo próprio; mesma pele e cachos da mãe; capa amarela com capuz de dinossauro (crista verde), bota azul-petróleo |
| `florista` | `rosada` #40242E #824B46 #B0745F #D3A184 #E6C2A0 | `castanho` #221618 #43291F #6E4A30 | #3A2620 #553A2A | #4A5A3A | `creme` #4A3C40 #83706A #B9A48A #D8C7A2 #E8DDBC | calça/perna `slate` #0B0E14 #171C25 #26303B #374450 #505A5C; sapato `brown`; baixo `oliva` #16160F #2C2C1C #46452A #64623A #86824F; oculos #4A3024; flor #DE5262 | ~30 anos; cachos castanhos com flor rosa, óculos marrons; camisa creme de manga dobrada, avental verde-oliva; `roupa='paleto'` = paletó por cima |
| `namorada` | `oriental` #3C2630 #7C5042 #B08058 #D6AC82 #E8C8A0 | `black` #0C0B11 #1C1A22 #34313A | #16141A #282428 | #2A1812 | `amareloclaro` #4E4038 #94804E #CDB86A #E6D68E #F2E8B4 | calça/perna `oriental` #3C2630 #7C5042 #B08058 #D6AC82 #E8C8A0; sapato `red`; batom #B03A3E; brinco #E8CD90 | ~30 anos; cabelo preto na altura do queixo, brinco dourado grande; vestido amarelo-claro |
| `encanador` | `tan` #33202B #643B34 #90583F #B5805A #CC9C72 | `branco` #8A8480 #BDB7AC #E2DDCE | #B4AEA4 #DCD6C8 | #2A1812 | `claro` #34343E #5C5E68 #8A8D90 #B2B3AC #CFCBBB | calça/perna `macacao` #0A0E1C #141E38 #22305A #354A7C #55709A; sapato `brown`; baixo `macacao` #0A0E1C #141E38 #22305A #354A7C #55709A | ~62 anos, barrigudo; bigode branco enorme, boné e macacão azul-escuros, camiseta cinza-clara; `roupa='gravata'` = gravata-borboleta vermelha |
| `apressado` | `rosada` #40242E #824B46 #B0745F #D3A184 #E6C2A0 | `mel` #1C0F0C #3A2015 #64381E #96592C #C48646 | por fazer | #4A3218 | `florida` #0C2A30 #155058 #237F82 #3FAAA2 #7CCFBE | calça/perna `caqui` #2C2220 #5A4634 #8E7250 #B89A6C #D8BE8E; sapato `sneak` | ~28 anos, magro; topete; camisa verde-mar de flores claras, aberta em V. Importe de `acervo.personagens.praia` |
| `vendedor_coco` | `tan` #33202B #643B34 #90583F #B5805A #CC9C72 | `prata`, no close `grisalho_claro` #3A3640 #65606A #968F8E #C2BBB0 #E4DED0 | cavanhaque da cor do cabelo | #2A1812 | `sol` #4A2E14 #94661C #D09A2A #F0C444 #FAE284 | calça/perna `brim` #0E1420 #1A2536 #2A3A50 #3E526A #5E748A; sapato `brown`; baixo `lona_clara` #4A444E #8A8286 #C0B8AC #E4DCCA #F8F2E2; chapeu `palha` | ~55 anos, largo; chapéu de palha, camiseta amarela, avental claro. Importe de `acervo.personagens.praia` |

E o `gato`: caramelo, gordinho; pelo `pelegato` #3A1C14 #7A4020 #B86E2E #DC9A4A #F0C27C, olhos #6FB24A, focinho #C87A6A.

## Arquivos

Em `gente/`: `gente.py` (interface), `gente_poses.py` (ferramentas das ações), `gente_corpo.py` (esqueleto e roupa), `gente_cabeca.py` com `gente_grades.py` e `gente_grades_apoio.py` (cabeças), `gente_elenco.py` (registro), `gente_objetos.py` (ferramentas do que vai na mão), `gente_veste.py` (o que se veste por cima e o pano estampado), `gente_cima.py` (o corpo visto de cima), `gente_gato.py`, `gente_volume.py` (formas de volume com luz, para mão, pé e objeto da Cygana), `gente_tela.py` (pintura), `traco.py` (fios de cabelo e barba). `e2.py` e `heads2.py` guardam os seis da casa como foram aprovados, para as salas e para a comparação. Em `acervo/`: `personagens/` (cada pessoa, corpo e close), `acoes/` e `objetos/na_mao_*.py`.

`tests/test_desenho.py` guarda o hash de cada personagem em várias vistas. Ação nova: olhe a sequência inteira, não um desenho só; braço que cobre o rosto e mão que troca de lado só aparecem em movimento. Mostre-a num vídeo de teste e use `folha passo=1`.

## Criar algo novo

Sempre num arquivo de `acervo/`, com a ficha ao lado; não é preciso editar nada em `gente/`.

- **Ação** (`acervo/acoes/`): função com `@acao(nome, duração, repete)`, devolvendo a pose (`chaves` interpola quadros-chave).
- **Objeto na mão** (`acervo/objetos/na_mao_*.py`): função com `@mao(nome)` ou `@duas(nome)` e a pegada em `SEGURA`.
- **Pessoa** (`acervo/personagens/`): `registra(id, corpo=, cabeca=, medida=, rosto=)`, com gradinhas de frente, lado e costas (a de 3/4 sai das costas se faltar). Pele, cabelo, íris e batom do close são os do corpo, a não ser que `rosto` diga outros. O que só aquela cabeça tem (óculos na gradinha, sorriso de dentes, sardas, barba longa) vai em `medida=dict(traco=dict(...))`; as opções estão em `TRACO`, no `gente_cabeca.py`. `medida=dict(fios=número)` é a semente dos fios do cabelo; sem ela saem das letras do id, e mudar o id muda o cabelo. `familia.py` é um bom exemplo.
- **Corte de roupa novo** (no arquivo da pessoa): `corte('bata', tronco, braco=None, perna=None)`, de `gente_veste`, e `corpo=dict(kind='bata')`. `tronco(T, E, vista, V)` desenha a roupa; braço e perna sem função saem como os de sempre. Nome repetido é erro, e `kind` que ninguém registrou também. Exemplo: `moradora.py`.
- **O que se veste por cima** (`gente/gente_veste.py`): `@veste('boia')` no corpo, com o que fica atrás e na frente dele, e `@no_close('escuros', lado=)` no rosto grande. O nome vira argumento de `Ator` e `Close` e vale para toda pessoa e ação: depois de `from acervo.objetos import vestir`, `Ator('florista', acao='andar', boia=True, escuros=.5)`. `estampa('florida', cores, ...)` é o pano com desenho.
- **Quem não é gente** (`acervo/personagens/`): `registra_proprio(...)`, em «Personagem sem esqueleto de gente». `cygana.py` é o exemplo.
