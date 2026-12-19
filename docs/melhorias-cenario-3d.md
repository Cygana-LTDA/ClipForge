# Melhorias do Cenário 3D

Plano de implementação pedido pelo usuário em 19/12/2026, a partir das pesquisas sobre como
adicionar, tirar e mexer em objetos de uma sala (fases A a D) e sobre os renders auxiliares
da sala: clean plate, máscara de oclusão e medição de luz (fases E a H), e sobre as pendências do
recorte, da gravação real, da sombra, dos avisos, do catálogo, dos kits e da câmera (fases I a P).
O contrato e as regras atuais estão em `docs/index.html#cenario-3d-documento`; os comandos de
hoje, na Skill `clipforge-scene3d`.
As decisões que ainda faltam estão no fim e em `docs/pendencias.md`.

## O que a pesquisa concluiu

O desenho atual não está errado. Ele já tem o que as ferramentas profissionais têm:

- contrato fechado e versionado;
- validação antes de gravar;
- revisões numeradas;
- diff pelo id;
- cache pelo conteúdo da sala resolvida.

Faltam duas camadas por cima dele:

- **verbos de edição por id, com cascata e lote**;
- **composição**: uma sala-base por braço, reaproveitada com variantes, em vez de uma cópia
  inteira da sala em cada vídeo.

### Problemas medidos nas provas

| Problema | Exemplo |
|---|---|
| Não há «adicionar». | Pôr um prop exige `set --path props/<tamanho da lista>` (o `props/28` da prova de oclusão). |
| «Tirar» não leva as referências. | O `--remove` deixa para trás os eventos que apontam para o objeto (`target`) e os filhos dele (`parent`); o validador recusa e o agente limpa à mão. |
| Não há lote. | Cada `set` ou `event` vira uma revisão: oito eventos são oito comandos. |
| Ids implícitos. | Prop sem `id` leva o nome do asset; eventos não têm id e só se acham pelo índice. Renomear um procedural muda os pixels dele, porque a semente da bagunça usa o id. |
| Sem composição. | Corrigir a sala de um braço não chega aos vídeos; variações (dia ou noite, bancada limpa ou bagunçada, aparelho em destaque) não têm nome. |
| Geometria pobre. | Escala só uniforme e nenhuma primitiva: a prova esticou um aparador até 3,47 m para ter um balcão. |
| Validação de um ponto só. | O validador confere o `at` do prop, não a caixa: um objeto atravessando a parede passa sem aviso. |
| A pessoa fora do documento. | A camada da pessoa no `edit.json` só se edita à mão, sem revisão nem diff. |
| Nada lista a sala. | Para saber o que existe, o agente lê o JSON. |

O modelo das propostas vem das ferramentas de cena consolidadas: as references e os variant
sets do OpenUSD, os prefab variants do Unity, o Level Instance do Unreal, o JSON Patch
(RFC 6902, com `test` e falha atômica) e o strategic merge patch do Kubernetes (listas
juntadas por uma chave, aqui o `id`).

## Fases

### Fase A: verbos por id com cascata e lote

Comandos novos no `scene3d.author`, sem mudar o contrato:

```powershell
& $py -m scene3d.author ls --document cena/scene.json --room bancada
& $py -m scene3d.author prop add --document cena/scene.json --room bancada --id roteador `
    --asset wifi_router_01 --at "[0.3, 0.97, -1.1]" --rotation 15
& $py -m scene3d.author prop move --document cena/scene.json --room bancada --id mesa --by "[-0.2, 0, 0]"
& $py -m scene3d.author prop remove --document cena/scene.json --room rack --id rack --cascade
& $py -m scene3d.author apply --document cena/scene.json --ops noite-baguncada.ops.json
& $py -m scene3d.author layer --edit edit.json --take R1 --scale 0.505 --x 113 --y 740
```

- `ls` mostra cada objeto com id, tipo, posição, tamanho e quem aponta para ele.
- `prop add|remove|move|rename`, `light add|remove` e `event remove` editam por id.
  - O `add` exige id explícito e único.
  - O `remove` sem `--cascade` recusa e lista o que mais sairia. Com `--cascade`, tudo sai e
    aparece no diff, nunca em silêncio.
  - O `rename` avisa que um procedural muda de pixels.
- `apply` aplica uma lista de operações por id numa revisão só, tudo ou nada. Um `test`
  recusa o lote se a sala não estiver como ele supõe.
- `layer` dá revisão e diff à camada da pessoa no `edit.json`, usando só campos que o
  `clipforge.vertical-ad-edit` v2 já tem.

| Parte | Muda? |
|---|---|
| Contrato | Não. |
| Validador | Não: o lote é validado uma vez, no fim. |
| Cache | Não: o hash é da sala resolvida. |
| Documentos antigos | Funcionam como hoje; props antigos não ganham id explícito (mudaria o hash). |

Arquivos: `scene3d/author/` (motor novo `ops.py` sobre `set_field` e `add_event`, que já
existem), testes, `references/documento.md` da Skill e `#cenario-3d-anuncio`.
Esforço: 1 a 1,5 dia.

### Fase D: avisos de limite e colisão

O validador e o N0 passam a calcular a **caixa** de cada prop (tamanho do catálogo ou do
registro, escala, rotação em Y e o pai) e a avisar:

| Aviso | Quando |
|---|---|
| `prop.box_out_of_room` | A caixa atravessa parede, chão ou teto; diz se a parte de fora aparece em algum quadro. |
| `prop.overlap` | Duas caixas se cruzam (teste do eixo separador no plano XZ mais a faixa de altura). |
| `prop.person_overlap` | Um prop ocupa o lugar da pessoa (cilindro na marca, com a altura do `cast[]`). |
| `prop.hides_person` | Um prop fica entre a câmera e a cabeça da pessoa. |

- Ficam fora: pai e filho, filhos encaixados pelo pai e objetos apoiados (tolerância de
  ~2 cm).
- São **avisos**, não erros: a prova de oclusão atravessou a parede de propósito, fora do
  quadro.
- Contrato e cache não mudam; documentos antigos podem ganhar avisos novos.
- Antes de ligar os avisos, medir os falsos positivos no piloto, na sala do rack e na sala da
  prova.

Arquivos: `scene3d/lint/` (generalizar `placements` e `corners` de `text.py` para os
procedurais), `scene3d/validate/`, fixtures e a tabela do N0 em `#cenario-3d-lint`.
Esforço: ~1 dia.

### Fase C: balcão, bancada e caixa por código

Procedurais paramétricos `balcao`, `bancada` e `caixa`, com tamanho por eixo e material do
catálogo:

```powershell
& $py -m scene3d.author prop add --document cena/scene.json --room bancada --id balcao `
    --procedural balcao --dims "[2.0, 0.6, 0.97]" --surface wood_table_001 --at "[-0.4, 0, -1.0]"
```

- Campos aditivos na v1: `dims` e `surface`, aceitos só nos paramétricos.
- A textura vai em metros, então nada estica. Por isso a escala por eixo **não** entra
  para os modelos do catálogo: ela estica ripas e puxadores e quebra a conferência de
  tamanho do construtor.
- O balcão precisa de bisel, rodapé e material bom, ou a sala ganha cara de maquete.
- O construtor muda o que desenha, então sobe o `BUILDER_VERSION` e refaz todo o cache.
  Isso só deixa de valer se o usuário aceitar a exceção «tipo novo que nenhum documento
  antigo usa».
- E2E na RX, pela fila.

Arquivos: `scene3d/validate/registry.py`, `scene3d/builder/` (`equipment.py` e materiais),
validador, fixtures e `#cenario-3d-procedurais`. Esforço: 1,5 a 2 dias.
Pode ficar menor se o usuário escolher balcões do catálogo na vitrine de balcões; a `caixa`
vale de qualquer jeito.

### Fase B1: sala-base com variantes, copiada na criação

Cada braço ganha um arquivo de sala-base (contrato novo `clipforge.scene3d-room` v1) com:

- kit, tamanho, superfícies, props, luzes e a marca da pessoa;
- lugares nomeados (por exemplo `destaque`, para o aparelho da vez);
- **variantes** como listas de operações da Fase A.

```json
{
  "schema": "clipforge.scene3d-room", "version": 1,
  "id": "shiva-bancada", "brand": "shiva-labs", "kit": "escritorio-pequeno",
  "variants": {
    "periodo": {"dia": [], "noite": [{"op": "set", "path": "lights/teto/preset", "value": "luz-pratica-teto"}]},
    "bancada": {"limpa": [], "baguncada": [{"op": "add", "prop": {"id": "cabos-soltos", "procedural": "cabos-chao", "at": [0.2, 0, -1.6]}}]}
  }
}
```

```powershell
& $py -m scene3d.author new --edit edit.json --out cena/scene.json --brand shiva-labs `
    --room bancada:@shiva-bancada:R1 --variant periodo=noite --variant bancada=baguncada `
    --hero destaque=wifi_router_01 --cast R1=leon
```

- O `new` resolve a base e as variantes e grava um documento v1 comum. O contrato do
  documento não muda.
- O cabeçalho da revisão diz de onde a sala veio: base, SHA-256 e variantes.
- Variantes de conjuntos diferentes aplicam numa ordem fixa. Conflito é erro, nunca
  resolvido em silêncio.
- Os dois `starters` atuais migram para esse formato.

Depende da Fase A (motor de operações). Esforço: 1,5 a 2 dias.

### Fase B2: sala-base referenciada e presa por hash

Só quando vários vídeos do mesmo braço precisarem receber uma correção da base.

- A sala do documento passa a poder dizer
  `"base": {"room": "shiva-bancada", "sha256": "…", "variants": {…}}` mais `overrides` por id.
  É uma mudança aditiva na v1, como foi a fonte `scene3d` no edit v2.
- O `author rebase` troca o hash de forma explícita. Um vídeo antigo nunca muda sozinho, e
  a aprovação cai quando a sala muda.
- O cache não muda, porque o hash é da sala resolvida. Antes de começar, um teste confirma
  que a mesma sala dá o mesmo hash em B1 e em B2.

Depende de B1. Esforço: mais ~2 dias.

## Renders auxiliares da sala (fases E a H)

As provas da pessoa atrás do balcão e da pessoa no apagão mostraram que o módulo precisa de
imagens auxiliares da mesma sala, além do render final. As pesquisas de 19/12 propõem tratar
todas como **variantes do render** da mesma sala: `sala` (a de hoje), `limpa` (a clean plate,
sem a pessoa e sem o shadow proxy), `mascara` (onde um móvel cobre a pessoa) e `sonda` (a luz
que chega ao lugar da pessoa). `mascara` e `sonda` rodam sobre a `limpa`.

Vocabulário: **clean plate** é a sala sem a pessoa e sem os auxiliares dela; **shadow proxy**
é o plano invisível, cortado pelo alfa do recorte, que projeta a sombra da pessoa no chão 3D
(`scene3d/builder/person.py`).

### Fase E: clean plate e o painel cinza do N1/N2

- **`--clean-plate` no comando de render.** O código já faz quase tudo: com a lista de
  pessoas vazia, o construtor não cria o shadow proxy, e o hash da sala sem pessoa já é o
  mesmo de uma sala sem gravação. Falta a opção, um campo opcional `cleanPlate` no resultado
  do render e a recusa da opção no N7, na aprovação e no build do anúncio, para nunca sair
  uma peça sem a pessoa por engano. Não cria chave de cache nova.
- **Esconder o shadow proxy no Workbench.** O Workbench ignora a visibilidade por raio e
  desenha o plano como um painel cinza no lugar da pessoa em toda prévia N1/N2 com gravação.
  Muda o que o construtor desenha, então sobe o `BUILDER_VERSION`.

Complexidade baixa nas duas. Não dependem de decisão do usuário.

### Fase F: máscara de oclusão (pessoa atrás de um móvel)

A prova de 19/12 mostrou que a pessoa fica atrás do balcão com um corte limpo e as mãos
inteiras, compondo no FFmpeg (`maskedmerge`) a própria sala por cima da pessoa onde a
máscara é branca. A máscara da prova saiu da diferença de dois renders e teve 17% de buracos.

Das dez formas de gerar a máscara comparadas (Object Index, Cryptomatte, holdout, view layer
com material branco, Workbench com cor por objeto, AOV, alfa, diferença de renders,
profundidade com limiar, projeção da geometria em Python), a recomendada é:

- **Workbench com cor por objeto, luz `FLAT` e mundo preto**, um quadro por take (câmera e
  móveis parados; a máscara não depende da luz), em 1080 em todos os perfis, sem o AgX e sem
  a exposição que o `run.py` aplica. É a única com hash exato, não liga o compositor (o módulo
  mantém `use_compositing=False`; a API do compositor mudou no 5.0), não troca materiais e
  serve à sala renderizada em EEVEE ou Cycles. Custo de ~0,15 s por take.
- **O corte no tampo pela geometria real:** uma linha 2D calculada com `world_to_camera_view`
  no vértice do tampo (a caixa do asset errou 2 px na prova), ou um objeto «tampo» separado
  quando o tampo for inclinado.
- **Reserva:** se a borda do Workbench divergir mais de ~0,5 px da do EEVEE ou do Cycles,
  uma view layer com emissão branca e mundo preto, com tolerância no lugar do hash exato.

O que muda: um campo no documento que marca o objeto da frente (`props[].front` ou outro),
a passada da máscara no construtor (`BUILDER_VERSION`), um campo opcional no resultado do
render, o passo `maskedmerge` no build do anúncio sem mudar o `edit.json`, a checagem
legenda × rosto descontando a máscara, as pranchas, um aviso do N0 para a faixa do tampo e
os itens da ficha de gravação. Complexidade média.

A faixa do tampo é o limite físico do método: entre a borda de trás e a da frente do tampo,
o mesmo pixel pode ser a mão (que deve aparecer) ou o quadril (que deveria sumir). A prova
teve 85 px de calça sobre um tampo de 0,74 m com a câmera a 1,35 m. Diminuem a faixa: tampo
raso (0,40 a 0,60 m), câmera mais baixa (1,0 a 1,2 m) ou uma mesa coberta com o pano do fundo
na gravação, 1 a 2 cm mais alta que a bancada 3D.

### Fase G: a pessoa acompanha a luz da sala

Decisão do usuário de 18/12: num apagão em lugar fechado, sem luz, a pessoa some; com pouca
luz, ela fica escura, mas visível. A recomendação é medir a luz por **estado de luz** (não
por quadro) com uma sonda cinza no lugar da pessoa, renderizada sobre a clean plate e cortada
no retângulo dela, calibrada contra um cálculo em Python das luzes da sala. O anúncio aplica
um fator por quadro na camada da pessoa. Descartado: o Light Probe Volume do EEVEE (bake
estático, sem leitura por Python). Depende da Fase E e do formato no documento
(`cast[].relight` ou outro), que é decisão do usuário. Complexidade média.

### Fase H: sombra num passe separado (depois)

Hoje a sombra da pessoa vai dentro do render da sala, então trocar a gravação refaz a sala
inteira (cerca de 10 min a cada 100 quadros no Cycles 1080). Separar a sombra (razão entre a
sala com e sem o shadow proxy, ou um passe de sombra) deixaria a sala limpa sempre em cache
e refaria só a sombra. É a solução certa para esse custo, mas a mais complexa e provavelmente
muda o contrato do anúncio; a sombra de contato, que hoje deixa a pessoa «flutuando», também
pode mudar de desenho. Fica depois de E, F e G, começando por um teste de ruído da razão no
Cycles HIP com OIDN.

## Recorte, gravação real, sombra, avisos, catálogo, kits e câmera (fases I a P)

Pesquisa de 19/12 sobre as pendências do módulo que não dependem do usuário. Estas fases não
refazem as A a H: onde uma delas já cobre o problema, só há a remissão.

### Fase I: recorte (`matte.py`)

**Problema.** O modelo e o cache ficam dentro da checkout (diferentes em cada worktree), o
SHA-256 só é conferido no download, `--start` e `--end` são obrigatórios, a troca de 24 para 30 fps
duplica quadros sem aviso e a rede roda de novo em cada um, o recorte avulso não passa pelo
agendador, e nada diz que existe recorte feito com outro modelo.

**Solução.**
- Modelo em `%USERPROFILE%\.cache\clipforge\rvm\` e cache em `...\vertical-ad\`, com o caminho
  antigo só como leitura de reserva. As variáveis `CLIPFORGE_RVM_MODEL` e `CLIPFORGE_VA_CACHE_DIR`
  continuam valendo.
- Tabela de modelos conhecidos (SHA-256) conferida ao carregar. Modelo fora da tabela é erro, com
  opção explícita para teste.
- `--start` e `--end` opcionais (padrão: o arquivo inteiro).
- **Quadro de entrada idêntico reaproveita a saída anterior**, sem passar pela rede: o estado
  recorrente não avança numa cópia, e a borda deixa de tremer (~20 % de CPU a menos numa
  fonte de 24 fps). Escolhido em vez de recortar no fps nativo, que mudaria o `matte.json`, o
  build e o render.
- `matte.json` ganha, de forma aditiva, a conversão de fps e o número de quadros duplicados.
- Quando o `"auto"` não achar recorte, o render lista os que existem para o mesmo trecho com outro
  modelo.
- `python -m scene3d.checks.matte <pasta>` (relatório e avisos de uma pasta avulsa, com a borda de
  baixo para corpo inteiro e lendo o `feather` da camada) e `matte.py --preview [--compare PASTA]`
  (vídeo sobre xadrez e cinza e uma prancha).
- Tipo `matte` no `job-resources.json` e a CLI pedindo vaga com `render_turn`. **Por último e
  combinado com quem cuida do agendador**: é o mesmo arquivo.

| Parte | Muda? |
|---|---|
| Contrato | `matte.json`: campos aditivos. |
| `MATTE_VERSION` | Sobe (o resultado muda). |
| `BUILDER_VERSION` | Não. |

Arquivos: `skills/clipforge-vertical-ad/scripts/` (`matte.py`, `media_cache.py`,
`job-resources.json`), `scene3d/person/footage.py`, `scene3d/checks/matte.py`, testes, Skill e
`#cenario-3d-pessoa`. Esforço: ~1,5 dia. Depende de nada. Complexidade baixa a média.

### Fase J: gravação real na sala

**Problema.** `scene3d.person.pilot` só aceita o boneco sintético. Encaixar a camada na marca do
chão é conta à mão. Não há modo «take sem fala». O `build.py` quebra com take mudo
(`loudnorm measured_I -inf`) sem dizer o motivo. As pranchas não dão o N6 limpo com a pessoa. A
checagem legenda × cabeça acusa alarme falso com barba e braço levantado.

**Solução.**
- `pilot --recording VIDEO [--matte PASTA] [--start S --end E] [--edit edit.json]`, por dentro com
  o `attach`, que já grava revisão do edit.
- **`python -m scene3d.person fit`**: mede o alfa (mediana do topo, dos pés e do centro ao longo do
  take) e calcula `scale`, `x` e `y` para a altura bater com a do `cast[]` e os pés caírem na
  projeção da marca; grava pelo `author layer` da Fase A. Com os pés fora do quadro, recusa e pede
  `--scale`. Escolhido em vez de marcador na gravação (ArUco), que exigiria filmar fora da ficha.
  Aviso novo do N0: pés do recorte longe da marca.
- `--words synthetic`: palavras espaçadas pelo texto, gravadas com `synthetic: true`. O N7 e a
  aprovação recusam palavras sintéticas.
- Take mudo: o build detecta silêncio (pico abaixo de -70 dB) e falha cedo com «o take R1 não tem
  som», ou pula a normalização com aviso.
- `--video` das pranchas grava também o N6 limpo com a pessoa (rotulado «composição aproximada»),
  pelo `composite.py`.
- Legenda × cabeça: limitar a caixa da cabeça pela altura da **silhueta** (~1/7 a 1/8), não pela do
  quadro; usar o detector de rosto do anúncio (`capface.py`) como segunda opinião; marcar na prancha
  quando a caixa é estimativa.
- `--help` do `author` e do `--matte` completos (o `--matte` só troca o recorte de um take que já
  aponta para aquela gravação).

| Parte | Muda? |
|---|---|
| Contrato | Não. O `edit` v2 e o documento já têm os campos. `words.json` ganha `synthetic` (aditivo). |
| `BUILDER_VERSION` | Não. |

Arquivos: `scene3d/person/` (`pilot.py`, `placement.py`, `fit.py` novo), `scene3d/checks/caption.py`,
`scene3d/boards/`, `skills/clipforge-vertical-ad/scripts/build.py` (áudio mudo e palavras
sintéticas: fora do módulo, combinar). Esforço: ~2 dias. Depende da Fase A (`author layer`). O
`feather` e a borda de baixo da checagem de recorte ficam na I (mesmo arquivo).

### Fase K: sombra de contato 2D

**Problema.** A pessoa «flutua»: a sombra vem do plano invisível, que começa onde o plano começa,
e o `cast` não tem campo de sombra. O usuário decidiu (18/12) que a sombra sob os pés tem de valer
para qualquer gravação, sem ajuste manual.

**Solução.** Somar à sombra do plano uma **sombra de contato 2D calculada do alfa**, quadro a
quadro, no passo de composição (`composite.py` e a etapa `base` do anúncio), fora do Blender:
1. achar a linha das solas (última linha do alfa, por percentil, para não seguir ruído do
   recorte);
2. uma mancha curta e escura sob cada pé, com raio vindo da largura do pé;
3. uma faixa dos pés achatada e desfocada, na direção da luz, para o comprimento.
- A intensidade acompanha a luz do chão (e o fator da Fase G, quando existir).
- Checagem nova «pés × sombra»: a distância entre a sola e o começo da sombra, contra a marca
  projetada pelo N0.
- A ficha continua pedindo os dois pés na linha da marca como boa prática, não como requisito.

Escolhida em vez de só a mancha (dá o encosto, não o comprimento), de só o plano de sombra (não
corrige o começo nas solas) e do passe de sombra da Fase H (refaz a sala a cada gravação). A H pode
vir depois sem desfazer esta.

| Parte | Muda? |
|---|---|
| Contrato | Possível campo aditivo `cast[].contactShadow` (ligado por padrão em modo camada). |
| `BUILDER_VERSION` | Não: a sombra nasce na composição, fora do render da sala. |

Arquivos: `scene3d/person/composite.py`, `scene3d/checks/` (`feet.py` novo), a etapa `base` do
`build.py`, pranchas, `#cenario-3d-pessoa`. Esforço: ~2 dias, com um N4 de comparação antes e
depois. Depende da Fase E (esconder o painel cinza) para o teste visual.

### Fase L: avisos do N0 e legibilidade do texto

**Problema.** `prop.brand_legible` ignora a rotação (girar o extintor 160° mudou 8,2 para 8,1 px);
nada avisa de prop fora do quadro; os 6 px de `TEXT_MAX_GLYPH_PX` e o `text.glyph` de 10 modelos
são números de planejamento.

**Solução.**
- Campo opcional **`text.facing`** no catálogo (aditivo na v1): o eixo local para onde o texto
  aponta. A conta usa a largura da letra projetada vezes o cosseno do ângulo com a câmera; texto de
  costas ou rasante conta como ilegível. Sem `facing`, o aviso diz que a rotação foi ignorada.
- **`prop.out_of_frame`**: nenhum canto da caixa (da Fase D) no quadro, com margem, em nenhum
  quadro do take. Distingue «fora» de «cortado pela borda».
- **Prancha de calibração do texto**: um cartaz de teste com maiúsculas de 4 a 24 px em N4, lido por
  uma pessoa e, como referência, por OCR local (opcional, fora do caminho do build). Fixa dois
  limites: o que o OCR lê (aviso) e o que uma pessoa lê no celular (erro para marca de terceiros).
  Referência do OCR: altura do «x» de 20 a 30 px; abaixo de 10 px quase não lê. Os 6 px ficam como
  estão até a medida.
- Medir de perto os modelos ainda sem `text` (`tool_cart`, `standing_chalkboard_01`,
  `power_box_01`).

| Parte | Muda? |
|---|---|
| Contrato | `clipforge.scene3d-library` v1: `text.facing` aditivo. |
| Validador | `brand_legible` muda a conta: um documento antigo pode ganhar ou perder o erro. |
| `BUILDER_VERSION` | Não. |

Arquivos: `scene3d/lint/` (`text.py`, `geometry.py`), `scene3d/validate/document.py`,
`scene3d/library/catalog.py`, fixtures e a tabela do N0. Esforço: ~1,5 dia. O `out_of_frame` depende
da Fase D; o resto não depende de nada. A calibração roda o Blender pela fila.

### Fase M: pranchas, legenda e tempos das prévias

**Problema.** `preview/frames.py` não propõe o quadro de gesto, o da cabeça mais alta nem as
palavras-chave da legenda. O agrupamento de 3 palavras deixa «e» sozinha. A previsão do EEVEE ficou
em 31 s para ~55 s medidos, e o N5 levou 7,5 s por quadro contra 6,1 s. A fixture do N5
(`sala-servidor.json`) reenquadra a sala e não tem câmera: sai sem matte e sem sombra.

**Solução.**
- **Quadros**: gesto (maior largura do alfa) e cabeça mais alta por métrica sobre o alfa, com
  distância mínima entre quadros. Palavras-chave e trocas de grupo vêm de um `captions.json` que a
  etapa `words` do `build.py` grava (a prancha lê, não repete a regra de agrupamento). Os de maior
  oclusão e de maior ângulo do cartão ficam para a F e a F4.
- **Palavra solta**: palavra curta de ligação (artigo, preposição, conjunção de uma a duas letras)
  nunca fecha nem abre sozinha um grupo: junta-se ao vizinho, com teto de `maxWords + 1`. Opção
  `captions.joinShort`, desligada nos vídeos já aprovados.
- **Tempos**: cada render já mede segundos por quadro; guardar a mediana por (perfil, faixa de
  triângulos, faixa de texturas) no cache do render e usar a tabela da F0 só como ponto de partida.
  Rever a tabela da F0 com as salas reais do piloto, do rack e dos balcões.
- **Fixture do N5**: câmera e pessoa na fixture (ou `sala-servidor-n5.json`) e um teste que confirma
  matte e sombra.

| Parte | Muda? |
|---|---|
| Contrato | `captions.json` novo, só de leitura entre o build e a prancha (versionado e com fixture). |
| `BUILDER_VERSION` | Não. |

Arquivos: `scene3d/preview/frames.py`, `scene3d/boards/`, `scene3d/render/` (tempos),
`scene3d/fixtures/e2e/`, `skills/clipforge-vertical-ad/scripts/build.py` (agrupamento: fora do
módulo, combinar). Esforço: ~1,5 dia. Depende de nada.

### Fase N: catálogo

**Problema.** Um mesmo glTF não entra em duas entradas (`modular_electric_cables` e
`mounted_fluorescent_lights` entram inteiros). O `exclude` acha o nó pelo nome do Blender, que
muda com nome repetido. Não há como vistoriar um asset sem script. A escala dos modelos sem
unidade vem de uma régua só. `tile`, `scale` e `size` dos assets sem `nodes` nem mapas não entram
no hash do take.

**Solução.**
- **Entradas por peça** que dividem o arquivo: várias entradas do catálogo no mesmo glTF, com
  `nodes` diferentes, valendo que o SHA e a licença sejam os mesmos e que a soma dos `nodes` não
  repita nó. A escolha da peça no documento (`props[].part`) fica para quando alguém precisar
  variar a peça por vídeo.
- **`exclude` robusto**: antes de importar, o construtor tira do caminho (renomeia com prefixo
  reservado) qualquer objeto com o nome de um nó do glTF, e confere o conjunto de objetos novos
  com o JSON do glTF (`gltfinfo`), com erro claro se o número não bater.
- **`python -m scene3d.library inspect <asset>`**: vista de frente, de fundo e de cima e alturas
  das superfícies horizontais, pela fila.
- **Escala por duas réguas**: além do tampo, uma segunda (profundidade ou porta); o `estimate`
  avisa se divergirem mais de ~15 %.
- **Hash**: `scale`, `size`, `tile` e `text` de **todo** asset entram no `assetDraw`, e um teste
  falha quando o catálogo ganha um campo que não entra no hash nem na lista de exceções.
- Limpeza: uma `license_message()` no catálogo, no lugar da regra repetida em quatro lugares.

| Parte | Muda? |
|---|---|
| Contrato | Catálogo v1 sem campo novo. Documento sem mudança. |
| `BUILDER_VERSION` | **Sobe** (o `exclude` e o hash invalidam o cache). Junto do bump de outra fase da trilha do construtor, nunca sozinho. |

Arquivos: `scene3d/library/` (`catalog.py`, `gltfinfo.py`, `__main__.py`), `scene3d/builder/assets.py`,
`scene3d/validate/resolve.py`, testes e `#cenario-3d-catalogo`. Esforço: ~2 dias. Depende de nada;
as conferências visuais rodam o Blender pela fila.

### Fase O: kits por roteiro e objetos por braço

**Problema.** Faltam kits (escritório, reunião, recepção, copa, depósito, sala, loja, corredor), a
Skill não leva o roteiro a salas, objetos e eventos, e os objetos do kit mudam de lugar a cada sala
(a semente inclui o `room_id`).

**Solução.**
- **Kits como dados**: cada kit novo é uma sala-base `*.room.json` da B1, com um conjunto pequeno de
  regras resolvidas por código determinístico (`against_wall`, `facing`, `clear_of_mark`,
  `on_surface`), as mesmas que a Fase D confere. Escolhido em vez de um solver geral de restrições
  (Infinigen Indoors usa busca por *simulated annealing*: poderoso, mas pesado e estocástico) e de
  mais kits em Python.
- **Tabela de kits com etiquetas** (para que cena serve, o que cabe, o que aparece ao fundo) e
  `author kits` que a lista. O agente que lê o roteiro escolhe; não há LLM em tempo de execução.
- **Objetos por braço**: procedurais com `dims` e `surface` da Fase C (bancada técnica, headset,
  telefone IP, ponto de acesso, testador de cabo, painel perfurado, lupa com anel de luz,
  gabinete aberto, escada de encosto, vidro), e modelos do catálogo quando houver CC0.
- **Semente do kit** separada da da sala: `seed` opcional na sala-base, com o `room_id` só como
  padrão. Documentos antigos não mudam.

| Parte | Muda? |
|---|---|
| Contrato | `clipforge.scene3d-room` (B1): `seed` e as regras de posição. |
| `BUILDER_VERSION` | Sobe se um procedural novo ou regra nova mudar o que o construtor desenha. |

Arquivos: `scene3d/author/` (`starters.py`, `kits`), `scene3d/builder/` (`kits.py`, `plan.py`,
`equipment.py`), `scene3d/rooms/`, a Skill. Esforço: ~1 dia por kit depois do primeiro (~3 dias).
Depende das fases B1, C e D. Sob demanda: um kit por pauta, não a lista inteira de uma vez.

### Fase P: câmera e telas

**Problema.** Os rigs de aproximação lenta e de órbita curta entram no registro com
`camera.rig_not_available`, e uma tela dentro da cena só mostra imagem parada.

**Solução.**
- **Rigs por quadro em Python**, sem `Follow Path` nem `Track To`: a posição e a rotação de cada
  quadro vêm de uma função (aproximação retilínea com suavização no início e no fim; órbita de no
  máximo ~20° em torno do alvo), como o dolly lateral já faz. A velocidade passa pela mesma
  regra do lint (`camera.speed_high`). Sem pilastra: a troca de sala nesses rigs é corte seco, ou
  uma sala só.
- **Tela viva por sequência de PNG** extraída do MP4 do motor de animação ou do modelo de demo (só
  dados fictícios), trocando o arquivo da textura a cada quadro dentro do laço do render, sem
  depender do `frame_offset` do Blender (os relatos mostram divergência entre EEVEE e Cycles). O
  hash do take inclui o SHA-256 dos quadros. Tela emissiva com brilho calibrado; o N0 trata a tela
  como evento de luz na previsão de flash; moiré é risco a medir (filtrar a textura e usar
  resolução maior que a ocupada no quadro).

| Parte | Muda? |
|---|---|
| Contrato | Documento v1: `props[].screen` aditivo (MP4 de origem e intervalo). Rigs sem mudança de campo. |
| `BUILDER_VERSION` | Sobe. |

Arquivos: `scene3d/builder/` (`camera.py`, `equipment.py`, `materials.py`), `scene3d/validate/registry.py`
e `document.py`, `scene3d/lint/` (flash e dolly), `scene3d/render/` (hash dos quadros), E2E na RX pela
fila. Esforço: rigs ~1,5 dia; telas ~2 dias. Depende de nada, mas está na trilha do construtor.

## Ordem e paralelismo

```
Trilha 1:  A ──────────► B1 ──────────► B2 (quando houver vários vídeos por braço)
Trilha 2:  D
Trilha 3:  C (depois da escolha dos balcões e da regra do BUILDER_VERSION)
Trilha 4:  E ──────────► F (depois das decisões da máscara)
              └────────► G (depois do formato da luz no documento) ───► H (depois)
Trilha 5:  I          (recorte; o tipo `matte` do agendador por último)
Trilha 6:  J (depois de A) ───► K (depois de E; G opcional)
Trilha 7:  L (o `out_of_frame` depois de D)     M
Trilha 8 (construtor): N + P + parte de O, junto de C, E, F, G e H (um bump só)
           O (depois de B1, C e D; um kit por pauta)
```

| Fase | Depende de | Arquivos principais | Pode rodar junto com |
|---|---|---|---|
| A | — | `scene3d/author/` | D, C |
| D | — | `scene3d/lint/`, `scene3d/validate/` (avisos) | A, C |
| C | decisões do usuário | `scene3d/validate/registry.py`, `scene3d/builder/` | A, D |
| B1 | A | `scene3d/author/`, contrato novo da sala-base | C, se C já tiver terminado o registro |
| B2 | B1 | `scene3d/validate/`, `scene3d/render/` (resolução) | — |
| E | — | `scene3d/render/`, `scene3d/builder/person.py` | A, D |
| F | E e decisões do usuário | `scene3d/builder/`, `scene3d/validate/`, build do anúncio | A, D |
| G | E e decisão do usuário | `scene3d/builder/`, `scene3d/render/`, build do anúncio | A, D |
| H | E, F e G | `scene3d/builder/`, `scene3d/render/`, anúncio | — |
| I | — | `skills/clipforge-vertical-ad/scripts/matte.py`, `media_cache.py`, `scene3d/person/footage.py`, `scene3d/checks/matte.py` | todas, menos o `job-resources.json` (combinar com o agendador) |
| J | A | `scene3d/person/`, `scene3d/checks/caption.py`, `build.py` (áudio) | I, D, L, M, N |
| K | E (G opcional) | `scene3d/person/composite.py`, `scene3d/checks/feet.py`, etapa `base` do `build.py` | I, D, L, M, N |
| L | D (só o `out_of_frame`) | `scene3d/lint/`, `scene3d/validate/document.py`, `scene3d/library/catalog.py` | I, J, K, M |
| M | — | `scene3d/preview/`, `scene3d/boards/`, `scene3d/render/` (tempos), fixtures, `build.py` (agrupamento) | I, J, K, L, N |
| N | — | `scene3d/library/`, `scene3d/builder/assets.py`, `scene3d/validate/resolve.py` | I, J, K, L, M; **com bump comum** às outras da trilha do construtor |
| O | B1, C e D | `scene3d/author/`, `scene3d/builder/kits.py`, `scene3d/rooms/` | I, J, K, L, M |
| P | — | `scene3d/builder/camera.py`, `equipment.py`, `scene3d/validate/registry.py` | I, J, K, L, M |

- A, D e C mexem em pastas diferentes e podem ir em agentes paralelos, cada um numa
  worktree, com commit por fase.
- O ponto de contato é o `scene3d/validate/`: D só acrescenta avisos, e C só acrescenta os
  campos `dims` e `surface`. O merge entre os dois é por união e precisa de revisão.
- C, E, F, G e H rodam o Blender (o E2E pela fila). E, F, G e H tocam o construtor e o
  `BUILDER_VERSION`: um agente por vez nessa trilha, ou juntar os bumps num só.
- F e G mexem no build do anúncio (`skills/clipforge-vertical-ad`), que é fora do módulo:
  combinar com quem estiver trabalhando nele.
- I, J, K, L e M não mexem no construtor e podem ir em paralelo com A, D e C, cada uma numa
  worktree. Os pontos de contato: `scene3d/checks/` (I fica com `matte.py`, J com `caption.py`, K
  com `feet.py` novo); o `build.py` do anúncio (J no áudio, K na etapa `base`, M no agrupamento:
  três mudanças em trechos diferentes, a combinar com quem estiver nele); e o
  `job-resources.json`, que o agente do agendador também edita (a parte do `matte` da I vai por
  último).
- N, P e a parte de O que desenha coisa nova tocam o construtor: entram na trilha única das fases
  C, E, F, G e H, com um bump do `BUILDER_VERSION` por lote. O N também corrige o hash do take
  (campos antigos do catálogo), que só pode mudar junto de um bump.
- Cada fase atualiza a sua seção do `docs/index.html`, a Skill `clipforge-scene3d` (versão e
  CHANGELOG) e os testes. O `scripts/check_skills.py` precisa passar.

## O que fica de fora

- Escala por eixo nos modelos do catálogo.
- JSON Merge Patch nos overrides, porque troca listas inteiras.
- JSON Patch por índice, que repete o problema de hoje.
- Guardar a sala como `.blend` ou glTF com `extras`: ninguém valida esses dados, e eles não
  se compõem.
- Library overrides do Blender como modelo de edição: pesados para um fluxo de agente.

## Decisões do usuário antes de começar

1. A ordem A → D → B1 (com C quando couber) → B2, ou outra prioridade.
2. Onde ficam as salas-base: no Git, revisadas como os `starters` e o catálogo
   (`scene3d/rooms/*.room.json`), ou fora dele.
3. Quais variantes cada braço precisa. O ponto de partida são as salas propostas para
   Shiva Labs, AtomX, Pixel e Cygana.
4. Balcões: procedural (C), catálogo (vitrine de balcões) ou os dois. E se um procedural novo
   sobe o `BUILDER_VERSION` ou vale a exceção «tipo que nenhum documento antigo usa».
5. Se os avisos de D ficam só como aviso, ou qual caso vira erro (por exemplo, prop
   atravessando parede visível no quadro).
6. Para B2, quando chegar a hora: contrato aditivo na v1 (recomendado) ou uma v2.
7. Máscara (F): a solução (recomendada: Workbench com cor por objeto, com a view layer de
   reserva), o campo que marca o objeto da frente (aditivo na v1 ou v2), a tolerância de
   borda (sugestão: 0,5 px no 1080), se o N1/N2 mostra a máscara ou só do N3 em diante, e se
   bancada vazada ou de vidro é caso suportado (o Workbench enche os vãos).
8. Luz na pessoa (G): o formato no documento (`cast[].relight` ou outro), aditivo na v1 ou v2.
9. Sombra (H): manter a sombra dentro da sala, separá-la num passe ou desenhar uma sombra de
   contato sob os pés.
10. Recorte (I): se o ResNet50 (0,30 s por quadro) substitui o MobileNetV3 (0,20 s). A fase só
    precisa do hash do modelo escolhido na tabela.
11. Sombra de contato (K): aceitar que a pessoa ganhe uma mancha 2D sob os pés, somada à sombra do
    plano (mudança visível em todo vídeo com a pessoa em camada), e se ela vale também para os
    vídeos já aprovados ou só para os novos. A decisão de H (item 9) não bloqueia esta.
12. Texto legível (L): depois de ver a prancha de calibração, qual é o limite de «legível» (o OCR
    lê; uma pessoa lê no celular). Muda quais salas recebem aviso ou erro.
13. Legenda (M): a regra que junta a palavra solta ao grupo vizinho vale só para vídeos novos
    (recomendado) ou também para os aprovados, que mudariam.
14. Catálogo (N): autorizar o download do `cabinet_base_four_drawers` em 1k (de 21 para ~5
    equivalentes 2k), com nome, origem e tamanho na hora do pedido. E, se um dia precisar variar
    uma peça por vídeo, se a escolha da peça entra no documento (aditivo na v1).
15. Kits e rigs (O e P): quais kits da lista entram primeiro (um por pauta) e quais rigs de câmera
    valem agora (aproximação lenta, órbita curta), sabendo que sem pilastra a troca de sala neles
    é corte seco. E se uma tela dentro da cena pode mostrar o demo do produto (sempre com dados
    fictícios).
