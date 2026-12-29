---
name: clipforge-scene3d
description: Conduz peças do Cenário 3D do ClipForge (salas 3D por código no Blender, com a pessoa filmada recortada), com roteiro aprovado, documento por scene3d.author, prévias N0–N7, ajuste por sala, aprovação literal e a sala no anúncio. Use para criar ou ajustar uma sala 3D ou ver suas prévias; o anúncio em si é da clipforge-vertical-ad.
metadata:
  version: "1.22.1"
  requests: "quero uma sala 3D atrás de mim; muda a mesa de lugar no take 2; faz a luz piscar quando eu falo X; mostra a prévia da sala; põe essa pessoa numa sala de servidores"
  creates: "yes"
  why-own-skill: "Não é capítulo de clipforge-vertical-ad: a sala tem documento, prévias, aprovação e fila próprios, e serve a mais de um anúncio."
  contracts: "clipforge.scene3d-document/v1, clipforge.scene3d-approval/v1, clipforge.vertical-ad-edit/v2 (fonte scene3d)"
---

# Peça do Cenário 3D

Esta Skill é o **fluxo de autoria**. O escopo e as regras do módulo estão em
`docs/index.html#cenario-3d-regras`; o documento, em `#cenario-3d-documento`; o render,
em `#cenario-3d-render`; a pessoa, em `#cenario-3d-pessoa`; a escada, em
`#cenario-3d-escada` (leia só a seção da âncora). As pendências estão em
`docs/pendencias.md`; os comandos, em `scene3d/README.md`. O anúncio vertical termina o vídeo
(legenda, trilha, capa, volume) pela Skill
[`clipforge-vertical-ad`](../clipforge-vertical-ad/SKILL.md).

## Você escolhe

O estilo vem da ficha do canal. Sem um aprovado, construa com o usuário pelo [passo comum](../../canais/README.md),
antes do roteiro. O teste pequeno aqui é uma prancha N3 de uma sala com poucos objetos.

- quantos takes, quanto dura cada um, em que ordem, e se há mesmo uma chamada no fim;
- uma sala só ou várias; realista, limpa, vazia ou cheia; o visual, as luzes, as cores e a hora do dia;
- a câmera parada, chegando, saindo ou deslizando de uma sala para outra;
- o que acontece na sala, em que palavra, ou nada acontecer;
- a pessoa inteira, de meio corpo, só a voz, ou ninguém.

Exemplos, só para abrir ideias: um take único de 15 s numa sala que se apaga aos poucos; três salas ligadas pela
mesma câmera, uma para cada parte da explicação; uma oficina parada, com uma narração por cima. O kit e o visual de
fábrica são um começo: `prop`, `light` e `set` mudam o resto.

Antes de pedir um objeto ou material novo, procure na [biblioteca](../clipforge-asset-library/SKILL.md) (`--module scene3d`).

## O sistema sabe fazer

Salas a partir de um kit, objetos, luzes, câmera, telas com dados fictícios, eventos presos à palavra, a pessoa
filmada dentro da sala, prévias do rascunho à entrega e troca do cenário depois de pronto. Não faz pessoa modelada
em 3D, marca de terceiros nem imagem deitada: a sala sai em 1080 × 1920. O detalhe de cada parte:

- [`references/documento.md`](references/documento.md): o documento de cena
  pelos comandos `scene3d.author` (salas iniciais, objetos e luzes por id, eventos
  presos à palavra, lote, camada da pessoa, revisões e diferença) e os limites de memória e de licença.
- [`references/escada.md`](references/escada.md): a escada de prévias N0–N7,
  o que olhar em cada nível, as checagens automáticas e os dois portões.
- [`references/integracao.md`](references/integracao.md): a sala no `edit.json`
  do anúncio (fonte `scene3d`), o build, a entrega N7, a narração sem gravação
  e como trocar o cenário ou a voz depois sem refazer a peça.
- [`references/benchmarks.md`](references/benchmarks.md): os números da F0
  do render (tempo por nível, memória de vídeo, determinismo); os da pessoa recortada, em
  [`references/benchmarks-recorte.md`](references/benchmarks-recorte.md).
- [Para quem muda o módulo](#para-quem-muda-o-módulo), no fim deste arquivo: as
  regras do código do construtor, do render e das checagens, e os testes E2E.

## O programa exige

- **Portão do roteiro.** Nada de documento, ficha ou render antes de o usuário
  aprovar o roteiro (a fala de cada take e o que cada sala mostra). Aprovação é
  uma mensagem dele; silêncio ou «pode seguir» de outro agente não contam.
- **O usuário nunca edita o JSON.** O documento sai dos comandos
  `python -m scene3d.author` (`ls`, `new`, `prop`, `light`, `event`, `set`, `apply`,
  `layer`, `attach`). Cada comando valida antes de gravar, guarda a versão anterior em `revisoes/` e mostra a
  diferença. Erro do validador é corrigido no pedido, nunca contornado.
- **O tempo vem do `edit.json`.** A sala dura o take; o evento cai numa palavra
  do take (`event --word`), nunca num segundo digitado. O `words.json` do build
  do anúncio, que vem da transcrição, dá o tempo das palavras.
- **Comentário vira revisão.** «Take 2, quadro 3: a mesa mais para a esquerda»
  muda só a sala daquele take (`prop move --room`), grava uma revisão nova e mostra a
  diferença. Se o comentário mexe na fala ou no corte, a mudança vai para o
  `edit.json`, que é a autoridade de tempo.
- **Aprovação só com a frase literal do usuário.** Registre com
  `python -m scene3d.approval record … --phrase "<o que ele disse>"`, sem
  resumir, sem inventar, sem simular. Nenhum outro agente aprova por ele. A
  entrega N7 só roda com a aprovação da peça (`--piece`, nível N6) valendo para
  todas as salas; mudar uma sala ou a gravação derruba a aprovação dela.
- **Aprovar não autoriza publicar.** `authorizesPublication` é sempre falso. A
  publicação é do usuário, fora do ClipForge.
- **Cena nova só com CC0 ou objeto próprio.** Asset fora do catálogo (`scene3d/library/library.json`)
  ou sem licença aceita não entra na cena. Por decisão do usuário,
  asset pago ou CC BY serve só de referência para um objeto nosso; o CC BY das cenas antigas
  continua com o crédito na descrição do post ([`references/documento.md`](references/documento.md)).
  Nada de marca de terceiros, logotipo ou produto reconhecível; nas telas da
  cena, só dados fictícios.
- **Sem downloads.** Assets e Blender ficam em `%USERPROFILE%\.cache\clipforge\`;
  baixar só com `python -m scene3d.library fetch --download` e o OK do usuário; os do
  Sketchfab o usuário baixa à mão, e o `fetch` só confere o SHA-256.
  Validação, input do construtor e render nunca baixam.
- **Memória de vídeo.** O validador recusa sala acima de 64 equivalentes 2k ou
  4 M de triângulos (aviso em 48 e 3 M). Nunca afrouxe o limite para caber;
  troque o asset ou divida a sala.
- **GPU pela fila.** Todo render vai pelo comando de render (`scene3d.render`,
  `scene3d.boards` ou o build do anúncio), que entra na fila da máquina. Nunca
  chame o Blender direto. Render e prévias só no desktop com a RX 9060 XT; nos
  notebooks, só autoria e validação.
- **Dados do usuário.** Brutos, recortes, aprovações, gravações e espaços de
  trabalho ficam fora do Git. Não toque `data/`, `Clips/`, `videos/`, `pacotes/`
  nem `voices/`.

## Fluxo

Trabalhe numa pasta fora do Git (por exemplo
`%USERPROFILE%\.cache\clipforge\scene3d-<peça>\` ou `artifacts/scene3d/<peça>/`),
com o `edit.json` do anúncio e a cena em `cena/scene.json`. Rode tudo da raiz do
repositório com `& .venv/Scripts/python.exe`.

### 1. Roteiro aprovado

Uma tabela por take: a fala (o `text` do take), a sala (kit e visual), o que
acontece na sala e em qual palavra (luz que pisca, apaga, volta, corte para
preto), quem aparece e onde. Duração, número de takes e estrutura são os do estilo
aprovado. Mostre e espere a aprovação.

### 2. Documento

```powershell
& $py -m scene3d.author new --edit edit.json --out cena/scene.json --brand pixel `
    --look sala-servidor-fria --room rack:sala-servidor:R1 --cast R1=leon
& $py -m scene3d.author event --document cena/scene.json --room rack --do flicker `
    --target teto-fluorescente --word esbarra
```

Sem gravação ainda, o `edit.json` tem os takes com a fala do roteiro e a duração
prevista; ele é refeito com os tempos da gravação ou da narração (passo 5).
Escrito à mão, leva `"color": "bt709"` em `overlay`: o MP4 sai com a cor pedida na
interface. É opcional, e não entra em anúncio já aprovado sem pedido.
Detalhes, salas iniciais e limites: [`references/documento.md`](references/documento.md).

### 3. Validação e N0

```powershell
& $py -m scene3d.validate document cena/scene.json
& $py -m scene3d.lint cena/scene.json --words <work>/words.json
```

O N0 chega ao usuário como lista de checagens: erros (bloqueiam) e avisos
(pessoa fora da área segura, legenda sobre a cabeça, velocidade da câmera, objeto que
atravessa a parede, outro objeto ou o lugar da pessoa, luz diferente da ficha). Aviso mantido é dito, nunca escondido.

### 4. Ficha de gravação

```powershell
& $py -m scene3d.sheet cena/scene.json --provisorio
```

O usuário leva a ficha para a gravação: altura e distância da câmera, lente,
luz, marca no chão, fundo e fala de cada take. Pessoa e sala só combinam se
forem filmadas como a ficha pede. Sem gravação de vídeo, veja «Narração sem
gravação» em [`references/integracao.md`](references/integracao.md).

### 5. Rascunho por sala

Com a gravação (ou a narração) no `edit.json` e o `words.json` do build do
anúncio (`build.py edit.json --work <work> --stages words`, pela fila do
Whisper), suba a escada: N1, N3 e N4 por pranchas, depois o N6.

```powershell
& $py -m scene3d.boards --document cena/scene.json --words <work>/words.json --profile N1 --out pranchas
& $py -m scene3d.boards --document cena/scene.json --words <work>/words.json --profile N3 --out pranchas `
    --before pranchas/boards-N1.json
```

Em cada nível, o **primeiro portão** é seu: rode as checagens, abra cada
prancha, corrija o que conseguir e repita, até 3 voltas. Depois mostre ao
usuário todos os níveis, inclusive o que ainda falha. Escada, o que olhar e
custo de cada nível: [`references/escada.md`](references/escada.md).

### 6. Ajuste por sala

Cada comentário do usuário vira uma mudança numa sala (`prop`, `light`, `event`,
`set`, ou `apply` para várias numa revisão só), com a diferença mostrada; comece
pelo `ls`, que mostra o id de tudo; refaça só o nível e o take tocados (o cache refaz só a sala
que mudou). A partir da 2ª rodada, as pranchas vêm com antes e depois
(`--before`).

### 7. Peça montada no anúncio (N6) e aprovação

```powershell
& $py -m scene3d.author attach --document cena/scene.json --edit edit.json --profile N6
& $py verticalad/scripts/montagem/build.py edit.json --work <work>
```

O build renderiza a sala pela fonte `scene3d` e monta o anúncio com legenda,
trilha e tela final. Mostre o MP4 do N6 montado. Se o usuário aprovar a peça,
registre com a frase literal dele (`scene3d.approval record --piece --level N6
--render <hash>.render.json`, o manifesto da sala ao lado do vídeo no cache de mídia:
ele recusa uma sala que mudou depois do que foi visto).

### 8. Entrega (N7)

Só com a aprovação da peça valendo. Troque o perfil da fonte para N7
(`attach … --profile N7`) e rode o build: a sala sai em Cycles 1080×1920, render
novo do mesmo documento (nunca ampliado do rascunho), e o render recusa rodar se
alguma sala diferir da aprovada. A entrega de 40 s leva cerca de 2 h na RX.

### 9. Relatório

Diga o que foi feito, os caminhos dos MP4 e das pranchas, as revisões do
documento, os avisos mantidos, a frase de aprovação do usuário (quando houver)
e as pendências. Aprovação registrada não é autorização para publicar.

## Para quem muda o módulo

Valem para quem mexe no código de `scene3d/`, não para a autoria de uma peça.

- **Cache honesto.** Quem muda o que o construtor desenha sobe `BUILDER_VERSION` em
  `scene3d/validate/registry.py`: ele entra nas chaves de cache de
  quadro e de pedaço. A gravação recortada entra no hash do take só quando existe; sem ela
  o hash é o da F1 (por isso a F2 não subiu a versão). `docs/index.html#cenario-3d-render-input`.
- **Pilastra.** O deslize lateral esconde todo corte atrás da pilastra
  (`PILLAR_MIN_COVER_FRAMES`, `PILLAR_MIN_SIDE_FRAMES` e `PILLAR_MARGIN_PX` no mesmo
  `registry.py`, medidos na RX 9060 XT). Cada take renderiza na própria sessão do Blender
  e o cache por take só é honesto por causa dessa regra: não a afrouxe sem medir de novo
  (`docs/index.html#cenario-3d-pilastra`).
- **Sessões e cache.** O cache continua um pedaço MP4 por take; uma sessão do Blender pode
  renderizar vários takes seguidos que faltam (`scene3d/render/sessions.py`, com os tempos
  medidos na máquina, `docs/index.html#cenario-3d-tempos`),
  e a vez longa da fila é pedida uma vez por sessão. Render longo (N6, N7) troca a vez
  entre sessões (F3.5, `BuildTurns`): nunca interrompe uma sessão e cede no máximo 3 vezes
  seguidas (`docs/index.html#fila-recursos`).
- **Blender só no desktop**, pela fila (`render_lock.py`, `kind=` `blender-preview` para
  N1, N2, N3 e N6 e `blender-cycles` para N4, N5 e N7; o Workbench e o EEVEE declaram a RAM
  e a VRAM da sala, `registry.SCHEDULER_MODEL`), com `--gpu-backend vulkan
  --gpu-device <RX> --gpu-device-no-fallback` e `HIP_VISIBLE_DEVICES=0`.
- **Flash.** `scene3d/lint/flash.py` mantém as constantes de `animation/src/lint/motion.ts`
  (um teste compara). O resultado vai para o manifesto como aviso e nunca bloqueia o render.
  O N2 mistura o som dos takes a partir das fontes do `edit.json` (FFmpeg, conferido pelo
  ffprobe); fonte ausente é erro, nunca animatic mudo sem `--no-audio`.
- **Pessoa.** Nunca é modelada: é o recorte RVM do anúncio (`matte.py`), ligado ao elenco
  pelo `layer_plan.py` do próprio anúncio (`scene3d/person/footage.py`), nunca por uma
  cópia das regras dele. O comando de render nunca roda o RVM: camada `"auto"` sem recorte
  em cache é «sem gravação». O `clipforge.vertical-ad-edit` não muda
  (`docs/index.html#cenario-3d-pessoa`).
- **Checagens.** Acham cabeça e pescoço no alfa da pessoa, nunca pela cor da pele (madeira
  e luz âmbar passam por pele no 3D), e medem a borda do recorte no `pha.mp4` em resolução
  cheia (`docs/index.html#cenario-3d-pranchas`). Antes de haver sala, meça o recorte avulso com
  `python -m scene3d.checks.matte PASTA` (`--full-body` se os pés devem aparecer).
  «Pés × sombra» avisa quando a sola fica longe de onde a sombra da sala começa
  (`docs/index.html#cenario-3d-sombra-contato`).
- **Olhar o que vai para o Blender** sem renderizar: `python -m scene3d.validate plan SCENE.json --profile N3 --range 0:60 --out-dir DIR`
  escreve o input do construtor, e `python -m scene3d.validate render-input INPUT.json --check-files` confere um.
- **Testes E2E** (Blender e a GPU do desktop), quando o construtor, os perfis ou o comando
  de render mudam:

  ```powershell
  $env:CLIPFORGE_SCENE3D_E2E = "1"
  foreach ($t in "test_e2e_render", "test_budget_room", "test_screen", "test_e2e_person", "test_e2e_front",
                 "test_e2e_relight", "test_e2e_dolly", "test_e2e_cancel", "test_e2e_handover", "test_e2e_pilot",
                 "test_e2e_skill") {
    & .venv/Scripts/python.exe scripts/run_tests.py scene3d -- "scene3d/tests/$t.py" -s
  }
  ```

  «O construtor mudou durante o teste» na falha do `test_e2e_skill`: outra pessoa mexeu em `scene3d/builder`
  no meio; rode de novo com ele parado. Um arquivo por vez: cada rodada segura a máquina inteira. O piloto e a Skill passam de 15 min cada.
