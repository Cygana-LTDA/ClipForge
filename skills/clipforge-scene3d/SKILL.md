---
name: clipforge-scene3d
description: Conduz uma peça do Cenário 3D do ClipForge (salas 3D realistas montadas por código no Blender, com a pessoa filmada recortada por cima) do roteiro aprovado ao anúncio vertical montado - documento clipforge.scene3d-document escrito pelos comandos scene3d.author, validação e lint N0, ficha de gravação, escada de prévias N1-N7 com os dois portões, ajuste por sala como revisão, aprovação com a frase literal do usuário e a sala no edit.json do anúncio pela fonte scene3d. Use quando o usuário pede uma peça com cenário 3D, quer ajustar uma sala ("take 2, quadro 3") ou quer ver as prévias de uma cena. Não use para editar o anúncio em si (Skill clipforge-vertical-ad), para animações em HTML do motor de animação, para baixar assets ou para publicar.
metadata:
  version: "1.0.1"
  contracts: "clipforge.scene3d-document/v1, clipforge.scene3d-approval/v1, clipforge.vertical-ad-edit/v2 (fonte scene3d)"
---

# Peça do Cenário 3D

Esta Skill é o **fluxo de autoria**. O escopo, as regras e os contratos do módulo
estão em `docs/index.html` (seção «Cenário 3D»); as pendências, em
`docs/pendencias.md`; os comandos, em `scene3d/README.md`. O anúncio vertical termina o vídeo
(legenda, trilha, capa, volume) pela Skill
[`clipforge-vertical-ad`](../clipforge-vertical-ad/SKILL.md).

Referências desta Skill:

- [`references/documento.md`](references/documento.md): o documento de cena
  pelos comandos `scene3d.author` (salas iniciais, eventos presos à palavra,
  ajuste por sala, revisões e diferença) e os limites de memória e de licença.
- [`references/escada.md`](references/escada.md): a escada de prévias N0–N7,
  o que olhar em cada nível, as checagens automáticas e os dois portões.
- [`references/integracao.md`](references/integracao.md): a sala no `edit.json`
  do anúncio (fonte `scene3d`), o build, a entrega N7, a narração sem gravação
  e como trocar o cenário ou a voz depois sem refazer a peça.
- [`references/benchmarks.md`](references/benchmarks.md): os números da F0
  (tempo por nível, memória de vídeo, determinismo).

## Regras que não mudam

- **Portão do roteiro.** Nada de documento, ficha ou render antes de o usuário
  aprovar o roteiro (a fala de cada take e o que cada sala mostra). Aprovação é
  uma mensagem dele; silêncio ou «pode seguir» de outro agente não contam.
- **O usuário nunca edita o JSON.** O documento sai dos comandos
  `python -m scene3d.author` (`new`, `event`, `set`, `attach`). Cada comando
  valida antes de gravar, guarda a versão anterior em `revisoes/` e mostra a
  diferença. Erro do validador é corrigido no pedido, nunca contornado.
- **O tempo vem do `edit.json`.** A sala dura o take; o evento cai numa palavra
  do take (`event --word`), nunca num segundo digitado. O `words.json` do build
  do anúncio, que vem da transcrição, dá o tempo das palavras.
- **Comentário vira revisão.** «Take 2, quadro 3: a mesa mais para a esquerda»
  muda só a sala daquele take (`set --room`), grava uma revisão nova e mostra a
  diferença. Se o comentário mexe na fala ou no corte, a mudança vai para o
  `edit.json`, que é a autoridade de tempo.
- **Aprovação só com a frase literal do usuário.** Registre com
  `python -m scene3d.approval record … --phrase "<o que ele disse>"`, sem
  resumir, sem inventar, sem simular. Nenhum outro agente aprova por ele. A
  entrega N7 só roda com a aprovação da peça (`--piece`, nível N6) valendo para
  todas as salas; mudar uma sala ou a gravação derruba a aprovação dela.
- **Aprovar não autoriza publicar.** `authorizesPublication` é sempre falso. A
  publicação é do usuário, fora do ClipForge.
- **Só CC0.** Asset fora do catálogo (`scene3d/library/library.json`) ou sem
  licença aceita não entra na cena. Por decisão do usuário, só CC0 por
  enquanto. Nada de marca de terceiros, logotipo ou produto reconhecível; nas
  telas da cena, só dados fictícios.
- **Sem downloads.** Assets e Blender ficam em `%USERPROFILE%\.cache\clipforge\`;
  baixar só com `python -m scene3d.library fetch --download` e o OK do usuário.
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
preto), quem aparece e onde. O anúncio tem de 30 a 50 s e 4 ou 5 takes (gancho,
escalada, ação, conclusão, CTA). Mostre e espere a aprovação.

### 2. Documento

```powershell
& $py -m scene3d.author new --edit edit.json --out cena/scene.json --brand pixel `
    --look sala-servidor-fria --room rack:sala-servidor:R1 --cast R1=leon
& $py -m scene3d.author event --document cena/scene.json --room rack --do flicker `
    --target teto-fluorescente --word esbarra
```

Sem gravação ainda, o `edit.json` tem os takes com a fala do roteiro e a duração
prevista; ele é refeito com os tempos da gravação ou da narração (passo 5).
Detalhes, salas iniciais e limites: [`references/documento.md`](references/documento.md).

### 3. Validação e N0

```powershell
& $py -m scene3d.validate document cena/scene.json
& $py -m scene3d.lint cena/scene.json --words <work>/words.json
```

O N0 chega ao usuário como lista de checagens: erros (bloqueiam) e avisos
(pessoa fora da área segura, legenda sobre a cabeça, velocidade da câmera, luz
diferente da ficha). Aviso mantido é dito, nunca escondido.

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

Cada comentário do usuário vira um `set` (ou `event`) numa sala, com a
diferença mostrada; refaça só o nível e o take tocados (o cache refaz só a sala
que mudou). A partir da 2ª rodada, as pranchas vêm com antes e depois
(`--before`).

### 7. Peça montada no anúncio (N6) e aprovação

```powershell
& $py -m scene3d.author attach --document cena/scene.json --edit edit.json --profile N6
& $py skills/clipforge-vertical-ad/scripts/build.py edit.json --work <work>
```

O build renderiza a sala pela fonte `scene3d` e monta o anúncio com legenda,
trilha e tela final. Mostre o MP4 do N6 montado. Se o usuário aprovar a peça,
registre com a frase literal dele (`scene3d.approval record --piece --level N6`).

### 8. Entrega (N7)

Só com a aprovação da peça valendo. Troque o perfil da fonte para N7
(`attach … --profile N7`) e rode o build: a sala sai em Cycles 1080×1920, render
novo do mesmo documento (nunca ampliado do rascunho), e o render recusa rodar se
alguma sala diferir da aprovada. A entrega de 40 s leva cerca de 2 h na RX.

### 9. Relatório

Diga o que foi feito, os caminhos dos MP4 e das pranchas, as revisões do
documento, os avisos mantidos, a frase de aprovação do usuário (quando houver)
e as pendências. Aprovação registrada não é autorização para publicar.
