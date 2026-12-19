# Melhorias do Cenário 3D: edição das salas

Plano de implementação pedido pelo usuário em 19/12/2026, a partir da pesquisa sobre como
adicionar, tirar e mexer em objetos de uma sala. O contrato e as regras atuais estão em
`docs/index.html#cenario-3d-documento`; os comandos de hoje, na Skill `clipforge-scene3d`.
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

## Ordem e paralelismo

```
Trilha 1:  A ──────────► B1 ──────────► B2 (quando houver vários vídeos por braço)
Trilha 2:  D
Trilha 3:  C (depois da escolha dos balcões e da regra do BUILDER_VERSION)
```

| Fase | Depende de | Arquivos principais | Pode rodar junto com |
|---|---|---|---|
| A | — | `scene3d/author/` | D, C |
| D | — | `scene3d/lint/`, `scene3d/validate/` (avisos) | A, C |
| C | decisões do usuário | `scene3d/validate/registry.py`, `scene3d/builder/` | A, D |
| B1 | A | `scene3d/author/`, contrato novo da sala-base | C, se C já tiver terminado o registro |
| B2 | B1 | `scene3d/validate/`, `scene3d/render/` (resolução) | — |

- A, D e C mexem em pastas diferentes e podem ir em agentes paralelos, cada um numa
  worktree, com commit por fase.
- O ponto de contato é o `scene3d/validate/`: D só acrescenta avisos, e C só acrescenta os
  campos `dims` e `surface`. O merge entre os dois é por união e precisa de revisão.
- Só C roda o Blender (o E2E pela fila).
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
