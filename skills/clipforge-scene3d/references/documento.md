# Documento de cena pelos comandos `scene3d.author`

Conteúdo:

- [Comandos](#comandos)
- [`new`: o primeiro documento](#new-o-primeiro-documento)
- [`ls`, `prop` e `light`: a sala pelo id](#ls-prop-e-light-a-sala-pelo-id)
- [`event`: luz na palavra certa](#event-luz-na-palavra-certa)
- [`set`: comentário vira revisão](#set-comentário-vira-revisão)
- [`apply`: várias mudanças numa revisão](#apply-várias-mudanças-numa-revisão)
- [`layer`: a camada da pessoa no anúncio](#layer-a-camada-da-pessoa-no-anúncio)
- [Limites](#limites)

O documento (`clipforge.scene3d-document` v1) é dado, nunca código. O contrato
completo está em `docs/index.html#cenario-3d-documento`, e as fixtures em `scene3d/fixtures/documents/` mostram uma regra por
arquivo. Aqui fica o jeito de escrever sem editar JSON à mão.

## Comandos

| Comando | Para quê |
|---|---|
| `new` | Primeiro documento: salas presas aos takes do `edit.json`, `timing`, visual, câmera e o lugar da pessoa em cada take com gravação. |
| `ls` | O que existe na sala: id, posição, tamanho e quem aponta para cada objeto, luz e evento. |
| `prop add\|move\|remove\|rename` | Um objeto da sala, pelo id. |
| `light add\|move\|remove\|rename` | Uma luz da sala, pelo id. |
| `event` | Evento de luz preso a uma palavra do take (`--word`), ou a segundos do início numa sala sem fala (`--at`); `event remove` tira um. |
| `set` | Uma mudança dentro de uma sala (`--room`), ou num campo global (`--global`: câmera, visual, marca). |
| `apply` | Várias operações por id numa revisão só, tudo ou nada. |
| `layer` | A camada da pessoa no `edit.json` (escala, posição, recorte), com revisão e diferença. |
| `diff` | Diferença entre duas revisões, com as salas, os objetos, as luzes e os eventos pelo nome. |
| `revisions` | Lista as revisões guardadas de um documento. |
| `attach` | Põe a cena no `edit.json` do anúncio como fonte `scene3d` ([integracao.md](integracao.md)). |

`python -m scene3d.author <comando> --help` explica cada opção. Todos validam o resultado com o validador do módulo (`scene3d/validate`) antes de
gravar. Com erro, nada é gravado, e a saída traz o código, o caminho JSON e a
mensagem do validador (código de saída 2). Os avisos aparecem depois da
diferença e nunca são escondidos.

Cada gravação guarda o conteúdo anterior, sem mudar, em
`<pasta>/revisoes/<nome>.rNNN.json`, numerado em ordem e nunca sobrescrito. O
arquivo atual é sempre a revisão mais nova. Vale também para o `edit.json`
quando o `attach` ou o `layer` muda.

## `new`: o primeiro documento

```powershell
& $py -m scene3d.author new --edit edit.json --out cena/scene.json --brand pixel `
    --look sala-servidor-fria --room rack:sala-servidor:R1 --cast R1=leon `
    --title "Pixel: o escritório onde tudo quebra"
```

- `--room id:kit:TAKE` prende a sala a um take; `--room id:kit:1.5s` é uma sala
  sem fala, que dura 1,5 s (o corredor entre duas salas do deslize). As salas
  ficam na ordem dos `--room`, e a cena cobre os takes do primeiro ao último
  preso a uma sala (`timing.takes`), sem buraco.
- `--cast TAKE=slot` põe a pessoa no take, no modo camada, na marca da sala
  inicial. A imagem dela é a primeira camada com `matte` daquele take no
  `edit.json` (`takes[].layers`).
- `--rig static` (padrão) ou `dolly-lateral` (o deslize com pilastra que esconde
  o corte entre salas). `orbit` (órbita curta em volta de `pivot`) entra por
  `author set --global --path camera`, com o corte entre salas seco. Ponha o eixo
  na marca da pessoa (`pivot` = z da marca, `x` perto do x dela), senão o chão
  corre sob os pés (`docs/index.html#cenario-3d-movimentos`). `push-in`
  (aproximação lenta, `travel` em metros, padrão 0,35) entra do mesmo jeito: a
  pessoa em camada cresce com a sala, e o N0 diz quanto. Não aceita móvel com
  `front` (`docs/index.html#cenario-3d-aproximacao`).
- Vídeo na tela do `carrinho-monitor`: `props[].screen` com `video`, `start`,
  `end` e `brightness`, **só com dados fictícios**
  (`docs/index.html#cenario-3d-tela`).
- Móvel na medida exata: `balcao`, `bancada` e `caixa` com `dims` em metros e
  `surface`, um material do catálogo, sem esticar a textura
  (`docs/index.html#cenario-3d-parametricos`).
- Pessoa atrás de um balcão: ponha o móvel entre a marca e a câmera e marque-o com
  `author set --room SALA --path props/<id>/front --value true`. Vale para `balcao` e `caixa` no
  chão, com câmera parada; a `bancada` é vazada e o validador a recusa, como os modelos do catálogo.
  O que tem `parent` no móvel cobre a pessoa junto; `front: false` num filho (um papel sob as mãos)
  o deixa atrás dela. Tampo de 0,40 a 0,60 m e câmera de 1,0 a 1,2 m deixam a faixa do tampo
  pequena (`docs/index.html#cenario-3d-frente`).
- Pessoa que acompanha a luz da sala: o `new` já grava `relight: true` no `cast[]`. Num documento
  antigo, `author set --room SALA --path cast/<lugar>/relight --value true` (a aprovação do take cai).
  Regras em `docs/index.html#cenario-3d-luz-pessoa`.
- Sem `--replace`, o `new` não substitui um documento que já existe; ajuste com
  os outros comandos.

**Salas-base** (`scene3d/rooms/*.room.json`, revisadas no Git; formato em
`docs/index.html#cenario-3d-salas-base`): com o roteiro na mão, `author kits --brand MARCA`
mostra para que cena cada uma serve, o que cabe e o que aparece ao fundo; escolha por ali.
`author rooms` confere os arquivos. Sem variante, `rack:sala-servidor:R1` basta; com elas:

```powershell
& $py -m scene3d.author new --edit edit.json --out cena/scene.json --brand shiva-labs `
    --look escritorio-noite --room bancada:@minha-sala:R1 --variant periodo=noite `
    --hero destaque=wall_clock --cast R1=leon
```

O documento é uma cópia: mudar a sala-base não muda cenas prontas, e
`author revisions` diz de qual ela veio. Duas variantes que mexem no mesmo objeto
são erro. A sala de um braço da Lotus é decisão do usuário: não crie uma sem ele.
A `sala-servidor` é a sala do rack do piloto (o rack aberto e os equipamentos
desenhados por código, os «props procedurais») e a `escritorio-pequeno` é o
escritório do teste do deslize da F3, ambas já calibradas na RX. Elas só poupam
digitação: cada valor é um campo comum do documento e passa pelo validador.
A `bancada-tecnica` é a da Shiva Labs (`--variant bancada=fundo` ou `bancada=lado`,
`--hero destaque=OBJETO`). Aprovada em 22/12/2026, com as duas variantes.

Ao escrever uma sala-base, diga o lugar dos objetos por regra (`position`: `against_wall`,
`on_surface`, `facing`, `clear_of_mark`; `docs/index.html#cenario-3d-regras-posicao`): o que
atravessa outro objeto, a parede ou a pessoa vira erro ali, e não um aviso no N0. Dê a ela um
`seed`, para a bagunça do kit ser a mesma em toda cena, e o `about`, que o `author kits` lista.
Kit, visual, preset de luz e ação de evento novos são mudança de código
(`scene3d/validate/registry.py` e o construtor), nunca do documento.

## `ls`, `prop` e `light`: a sala pelo id

```powershell
& $py -m scene3d.author ls --document cena/scene.json --room bancada
& $py -m scene3d.author prop add --document cena/scene.json --room bancada --id chaleira `
    --asset vintage_electric_kettle --at "[0.3, 0.97, -1.1]" --rotation 15
& $py -m scene3d.author prop move --document cena/scene.json --room bancada --id mesa --by "[-0.2, 0, 0]"
& $py -m scene3d.author prop remove --document cena/scene.json --room rack --id rack --cascade
```

- O `add` pede um id novo e único. `--parent` pendura o objeto em outro (com `--slot`, na
  prateleira ou na U do rack), e `--at` passa a ser o deslocamento a partir dele.
- O `remove` recusa quando outro objeto está pendurado nele ou um evento aponta para ele, e
  lista o que mais sairia. Com `--cascade` sai tudo junto, e cada item aparece na diferença:
  mostre ao usuário.
- O `rename` leva os filhos e os eventos. Num equipamento por código ele **muda os pixels**
  (a semente dos cabos, LEDs e etiquetas usa o id): só renomeie se precisar.
- Um objeto sem id responde pelo nome do asset, do tipo ou do preset.

## `event`: luz na palavra certa

```powershell
& $py -m scene3d.author event --document cena/scene.json --room rack `
    --do off --target teto-fluorescente --word para
```

A palavra é procurada no `text` do take sem caixa, acento nem pontuação («manhã.»
casa com `manha`). Palavra que não existe ou que aparece mais de uma vez é erro
com a lista de índices; escolha com `--nth 2`. O documento guarda o índice da
palavra, e o tempo vem do `words.json` do build do anúncio (a transcrição). Ações:
`flicker`, `off`, `on` (com `--target`, o preset ou o id da luz) e `blackout`
(sem alvo). O piscar respeita a regra de flash do motor de animação (no máximo
3 por segundo); o render avisa no manifesto se passar.

## `set`: comentário vira revisão

```powershell
& $py -m scene3d.author set --document cena/scene.json --room rack --path props/carrinho/at --value "[-0.9, 0.0, -2.25]"
& $py -m scene3d.author set --document cena/scene.json --room rack --path lights/0/at --value "[0.0, 2.6, -1.9]"
& $py -m scene3d.author set --document cena/scene.json --global --path camera/focal --value 28
```

- O caminho é um JSON Pointer dentro da sala; a barra inicial é opcional (no Git
  Bash, escreva sem ela, porque o MSYS troca `/props` por um caminho do disco).
  Em `props`, `lights` e `cast`, o id ou o slot servem no lugar do índice.
- `--value` é JSON (`3.8`, `"texto"`, `[0, 1, 2]`); `--remove` tira o campo.
- O id da sala não muda por `set` (aprovações e histórico usam o id).
- `--global` muda todos os takes: use só quando o comentário for da peça inteira
  (lente, visual). A aprovação de cada sala cai.
- Coordenadas em metros, Y para cima, na referência da própria sala: x para a
  direita, z para a câmera, z = 0 na parede aberta.

Se o comentário mexe na fala, no corte ou na duração, a mudança vai para o
`edit.json` (Skill do anúncio), e a sala acompanha o take.

## `apply`: várias mudanças numa revisão

```powershell
& $py -m scene3d.author apply --document cena/scene.json --room rack --ops noite.ops.json
```

```json
[
  {"op": "test", "path": "lights/teto-fluorescente/preset", "value": "teto-fluorescente"},
  {"op": "set", "path": "lights/teto-fluorescente/preset", "value": "luz-pratica-teto"},
  {"op": "remove", "prop": "carrinho", "cascade": true},
  {"op": "add", "event": {"do": "off", "target": "teto-rack", "word": "para"}},
  {"op": "set", "global": true, "path": "look/preset", "value": "escritorio-noite"}
]
```

Tudo ou nada: a validação roda uma vez, no fim. O `test` recusa o lote se a sala não estiver
como ele supõe (`value`, ou `exists: true|false`). As operações são as dos comandos por id
(`add`, `remove`, `move`, `rename`, `set`, `unset`); `apply --help` mostra uma de cada, e o
contrato está em `docs/index.html#cenario-3d-operacoes`.

## `layer`: a camada da pessoa no anúncio

```powershell
& $py -m scene3d.author layer --edit edit.json --take R1 --scale 0.505 --x 113 --y 740
```

Muda só campos que o `edit.json` v2 já tem (`takes[].layers`), pela única camada com recorte do
take; com mais de uma, escolha com `--index`. O validador do anúncio confere antes de gravar.
A sombra da pessoa na sala segue a camada, então a sala daquele take é refeita e a aprovação
dela cai.

Não calcule `scale`, `x` e `y` à mão: `python -m scene3d.person fit --document cena/scene.json --take R1`
mede o recorte e põe os pés na marca, com a altura do `cast[]`. Rode quando o N0 avisar
`person.feet_off_mark` (`docs/index.html#cenario-3d-encaixe`). Ele também grava no `cast[]` a largura da
gravação original (`recordedWidth`): sem ela, o aviso `person.enlarged` supõe 1080 px e uma gravação mais
estreita passa sem aviso. O campo não muda a sala nem derruba a aprovação.

## Limites

- **Cena nova só com CC0 ou objeto próprio.** Decisão do usuário (22/12/2026): asset pago ou CC BY serve só de
  referência para desenhar um nosso, sem copiar malha, textura ou marca. O resto deste item vale para cenas antigas.
- **Licença.** Só assets do catálogo com licença aceita: CC0 (Poly Haven e
  ambientCG) e, desde 19/12/2026, CC BY 4.0 ou 3.0 com o crédito (`attribution`)
  no catálogo, que vai na descrição do post. CC BY-SA, «uso
  editorial», NC e ND estão fora. O título de um modelo pode mentir («[CC0]» com
  licença CC BY): vale o campo oficial, que o catálogo grava. Asset novo pede
  download explícito com o OK do usuário. Os do Sketchfab (os balcões, por exemplo)
  o usuário baixa à mão com o login dele: `python -m scene3d.library fetch` diz a
  página, o formato e onde pôr cada arquivo, e confere o SHA-256 depois.
- **Balcões.** 12 no catálogo desde 19/12/2026, com o tampo, a profundidade e o lado
  fechado na `notes` de cada um; vários têm a frente fechada para −z no glTF e
  pedem `rotation` 180 (ou 90) para a frente ficar para a câmera. Leia a `notes`
  antes de pôr a pessoa atrás de um. Na dúvida sobre a frente, a altura do tampo ou as
  peças de qualquer modelo, rode `python -m scene3d.library inspect <asset> --out <pasta>`
  e abra a prancha (frente, fundo, de cima), em vez de renderizar a sala para descobrir. Num material,
  o mesmo comando mostra a parede com uma pessoa, 50 cm de perto e o chão.
- **Escala e peso de um modelo novo.** `python -m scene3d.library estimate --asset ID --ruler altura=1.10` compara o modelo com uma medida real que você conhece e calcula o peso dele para o catálogo. Use duas réguas: se elas discordam em mais de 15%, o comando avisa.
- **Tamanho dos objetos.** `python -m scene3d.library sheet --out <pasta> [--asset ID]` põe os assets ao lado de
  uma pessoa de 1,75 m. Escala errada se corrige com uma entrada nova (`rescales`), nunca na antiga: use a
  corrigida em sala nova (`vintage_microwave_65`, não `vintage_microwave`).
- **Crédito do CC BY.** `python -m scene3d.library credits cena/scene.json --out
  creditos.txt` mostra o texto pronto para a descrição do post (título, autor,
  link, licença). O validador e o N0 avisam `asset.credit_required` quando a cena usa um; é aviso, não recusa. O render grava `<saída>.creditos.txt` e o build do anúncio grava
  `<entrega>.creditos.txt` ao lado do MP4; cena só de CC0 não gera arquivo. Diga
  ao usuário que o crédito está pendente: publicar é dele.
- **Memória de vídeo por sala.** 64 equivalentes 2k de textura e 4 M de
  triângulos (aviso em 48 e 3 M; uma tela viva conta como textura), medidos na F0 para os 8 GB da RX com folga
  para o resto da máquina. O EEVEE pode derrubar o driver sem aviso quando a
  memória acaba; o limite existe por isso.
- **Tamanho.** Até 12 salas, 64 props, 8 luzes, 32 eventos e 4 pessoas por sala;
  tamanhos dentro da faixa de cada kit.
- **Quadro.** 1080×1920 a 30 fps, nada acima.
- **Pessoa.** Sempre filmada: nada de pessoa ou personagem 3D. O modo camada é o
  padrão; o cartão é só com a câmera parada (teste da F2) até a F4.
