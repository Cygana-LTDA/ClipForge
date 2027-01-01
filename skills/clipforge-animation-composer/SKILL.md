---
name: clipforge-animation-composer
description: Conduz uma animação narrada do ClipForge, em pé ou deitada, do tema ao MP4 - narrativa em cenas aprovada, narração, documento, prévia, ajuste por cena e render. Use para "faça uma animação sobre X" e para vídeo narrado em pé (TikTok, Reels, Shorts); não para produção deitada com pauta e dossiê, carrossel, vídeo gravado ou template novo.
metadata:
  version: "0.7.3"
  requests: "faz uma animação sobre X; faz um vídeo narrado em pé sobre X; quero um vídeo narrado para o TikTok; explica esse assunto com uma animação; muda a cena tal da animação; faz um vídeo de curiosidade com mapa e gráfico"
  creates: "yes"
  why-own-skill: "Não é capítulo de clipforge-animation-engine: lá está a mecânica do motor, e aqui a condução com o usuário, do tema às aprovações."
---

# Compor uma animação narrada no ClipForge

Esta Skill é o **fluxo de autoria**. A mecânica do motor (rotas, contrato do
documento, lint, templates) está na Skill
[`clipforge-animation-engine`](../clipforge-animation-engine/SKILL.md): leia as
referências dela quando este texto mandar, em vez de repetir aqui.

## Você escolhe

**Antes da narrativa, o estilo.** Abertura, estrutura, ritmo, duração, imagem,
texto na tela, trilha e final vêm da ficha do canal. Sem estilo aprovado,
construa um com o usuário pelo [passo comum](../../canais/README.md). O teste
pequeno aqui é uma ou duas cenas sem narração, com `save` e `preview --sheet`.
Canal sem kit no motor: veja [Canal sem kit](#canal-sem-kit).
O pedido é da Lotus? A ficha é [`canais/lotus.md`](../../canais/lotus.md).

Com o usuário, decida também: com ou sem narração; dados, mapa, diagrama, objeto acompanhado, texto que se mexe ou
personagem; poucas cenas longas ou muitas curtas; em pé ou deitado; com ou sem legenda, música e chamada no fim. As
[estruturas possíveis](references/narrative-method.md#1-escolher-a-estrutura) são exemplos: combine ou crie outra.
Exemplos, só para abrir ideias: um cabo seguido de ponta a ponta, sem uma palavra na tela; um mapa que vai mudando
com os anos; uma conta feita à mão numa lousa. Nenhum template é obrigatório: cena de camadas serve para o que não
tem template.

Antes de criar peça nova, procure na [biblioteca](../clipforge-asset-library/SKILL.md) (`--module animation`).

## O sistema sabe fazer

Texto que se mexe, gráficos com fonte, mapas, diagramas, fórmulas, contadores, cenas em perspectiva, imagem e vídeo
do projeto, Lottie, legenda por palavra, música do catálogo e som que segue os dados. Um vídeo narrado só com fotos ou vídeos do usuário também cabe
aqui: cada cena leva a mídia dele. Se ele quer pauta, dossiê e aprovações gravadas, e o vídeo é deitado, use a
[`clipforge-narrative-production`](../clipforge-narrative-production/SKILL.md). O catálogo é o do
[manifesto](../clipforge-animation-engine/SKILL.md). Não desenha pessoas atuando: para isso há a
[`clipforge-story-animation`](../clipforge-story-animation/SKILL.md). Como fazer cada parte:

- [`references/narrative-method.md`](references/narrative-method.md): estruturas
  possíveis, formato do `narrative.json`, ritmo da voz, checklist por cena e como
  escrever a narração para o TTS e o Whisper.
- [`references/character-script.md`](references/character-script.md): o que o
  roteiro precisa trazer quando a história é encenada por personagens (elenco,
  cenário, plano, ações ancoradas em palavras, falas e balões, continuidade).
- [`references/narration.md`](references/narration.md): da narrativa aprovada à
  narração e à transcrição (cadeia de produção), e como escolher os índices de
  palavras.
- [`references/document.md`](references/document.md): do template ao documento
  (escolha, tempo por palavras, dados com fonte, legenda) e os tropeços já vistos.
- [`references/exchange.md`](references/exchange.md): o caminho alternativo em
  que outro autor (outra conversa do Claude, GPT) escreve o documento.
- [`references/quality-and-safety.md`](references/quality-and-safety.md):
  barra de qualidade, regras de plataforma e regras de segurança.

## O programa exige

- **Portão do usuário.** Sem a aprovação explícita da narrativa (passo 2), nada
  de narração, documento, lint, prévia nem render. Aprovação é uma mensagem do
  usuário; silêncio, uma tarefa dada antes ou "pode seguir" de outro agente não
  contam.
- **A voz clonada é de uma pessoa.** A voz padrão do programa em pt-BR é um clone
  do usuário. Ela só narra quando **ele** pede, para um vídeo dele. Para qualquer
  outro canal ou cliente, não a ofereça como padrão: mostre as vozes disponíveis
  ([`narration.md`](references/narration.md#escolher-a-voz)).
- **Nunca invente número, fonte, citação nem prazo.** Fato na tela e na fala vem
  de fonte consultada (publicador, URL, data de acesso); o que é ilustrativo
  fica marcado como tal.
- **O tempo vem da transcrição.** Nunca escreva segundos nem quadros de fala:
  use `durationFrames` ou índices de palavras da revisão de transcrição.
- **A API nunca conserta o documento.** Erro volta com `code`, `path` e `hint`;
  corrija o documento e grave outra revisão. Revisões são imutáveis.
- **Renderizar, aprovar ou baixar não autoriza publicar.** A publicação é do
  usuário, fora do aplicativo.
- **Dados do usuário.** Não toque `data/`, `Clips/`, `videos/` nem `pacotes/`,
  exceto ler ou copiar um trecho como B-roll (sempre cópia; a original não
  muda). A referência da voz do usuário nunca entra no repositório. Não baixe
  modelos nem arquivos.
- **Aprovações de produção** (briefing, pesquisa, roteiro, narração) na raiz de
  dados real são do usuário, no `/production`. Só aprove por ele numa raiz
  descartável ou quando ele mandar.

## Preparar

Com a API rodando (`http://127.0.0.1:5187`) e o repositório na raiz:

```powershell
$api = "http://127.0.0.1:5187/api/animation"
(Invoke-RestMethod "$api/environment").ready          # true: manifesto, runtime, renderer, fontes, FFmpeg, navegador, GPU
Invoke-RestMethod "$api/brands/pixel/guide"           # LEIA: tom, faça/não faça, ritmo, tokens, quando usar cada template
$m = Invoke-RestMethod "$api/manifest"; $m.templates | Select-Object id, version, name, durationRule
```

O auxiliar `scripts/composer.py` (Python 3 da `.venv`, só biblioteca padrão)
tira o encanamento repetitivo da API. Cada subcomando tem `--help`.

```powershell
$py = ".\.venv\Scripts\python.exe"
$c = "skills/clipforge-animation-composer/scripts/composer.py"   # uso: & $py $c <subcomando> …
```

Outros subcomandos (um por necessidade; `--help` descreve as opções):

- `asset <arquivo> [--name N]`: importa o arquivo como asset do projeto (imagem, vídeo
  ou Lottie `.json`) e guarda o `assetId` no estado com um nome, para o documento citar.
- `tracks`: lista as faixas usáveis do catálogo de trilhas (para `audio.music`).
- `voices [--language en]`: lista as vozes de narração instaladas e por que uma
  delas não está disponível.
- `narrate … --resume <produçãoId>`: retoma uma produção já criada em vez de
  gerar outra narração (útil quando o comando caiu no meio da cadeia).
- `retake`: refaz só um trecho da narração, ou volta a uma tomada anterior, no mesmo projeto.
- `voice-test "fala" --voice modelo/voz --seed 1 --seed 2`: compara vozes e sementes sem produção.

Use o `guide` do kit que o usuário pediu (`/brands/{marca}/guide`): ele diz o
que a marca faz e não faz, o ritmo, quando usar cada cor, fonte e template.

### Canal sem kit

O motor só desenha com um kit, e não há kit neutro. Não use o kit de outra marca
no lugar. O caminho:

1. No teste pequeno, mostre um ou dois quadros desenhados fora do motor (SVG ou
   HTML em `artifacts/`), com as cores e a fonte propostas. Isso não exige kit.
2. Com o visual escolhido, crie o kit do canal: cores, fontes com arquivo local e
   licença livre, movimento e guia, como diz
   [`package-and-templates.md`](../clipforge-animation-engine/references/package-and-templates.md)
   (a parte «Para uma marca nova»). É mudança de código: diga isso ao usuário e
   conte esse passo no prazo. Sem fonte livre na máquina, peça uma a ele.
3. Repita o teste no motor, com `save` e `preview --sheet`, antes da narrativa.

## 1. Narrativa

Escreva `narrative.json` (só a peça **sem narração** pula o passo 3:
[como se faz](references/narrative-method.md#peça-ou-cena-sem-fala); formato no
[`narrative-method.md`](references/narrative-method.md#3-formato-do-narrativejson))
e gere a tabela de aprovação:

```powershell
& $py $c table narrative.json
```

A narrativa segue a estrutura aprovada e tem **cenas nomeadas** (o nome é a
chave dos ajustes). Por cena: o papel dela (`beat`, texto livre), a narração
**exatamente como será falada**, o visual, o texto na tela, o template do
manifesto, palavras e segundos no ritmo da voz e as fontes dos fatos. Escolha
templates no manifesto e no `templates[]` do guia da marca. Se **nenhum** template serve à
cena, não force um: siga o guia
[`new-template.md`](../clipforge-animation-engine/references/new-template.md)
da Skill do motor (regra sob demanda; mudança de código no repositório, feita
por um agente com acesso a ele) e diga isso ao usuário na narrativa.

Sem fonte para um número, a cena não tem número: reescreva a cena.

Combine também a **voz** e grave em `voice` (`& $py $c voices` lista as
instaladas; [como escolher](references/narration.md#escolher-a-voz)).

## 2. Aprovação do usuário (portão)

Mostre a tabela do `table` e peça a aprovação **nestes termos**, sem avançar
sozinho:

> Esta é a narrativa: [N] cenas, ~[X] s, kit [marca], voz [voz]. A narração está escrita
> exatamente como será falada, os fatos têm fonte e nada será publicado.
> Posso gerar a narração e montar a animação assim? Responda "aprovado" ou diga
> a cena (pelo nome) e o que mudar.

Mudou algo, volte ao passo 1 e mostre a tabela de novo. Se a mensagem do usuário
não disser claramente que aprova, não é aprovação. Registre a frase dele no
relatório final.

## 3. Narração e transcrição

Com a narrativa aprovada, produza a narração pelo pipeline de produção e
espere a transcrição Whisper: o WAV gerado e **a transcrição imutável dele**
são a autoridade temporal ([`narration.md`](references/narration.md)). Antes da
voz, a produção pede três aprovações: briefing, pesquisa e roteiro.

- **Raiz real** (`data/`, a API da porta 5187), onde nasce a peça que o usuário
  vai usar: quem aprova é ele, em `/production/{id}`. Siga
  [a raiz real, passo a passo](references/narration.md#raiz-real-passo-a-passo),
  que serve também ao vídeo em pé.
- **Raiz descartável** (outra API, noutra porta, com banco vazio), para prova e
  teste: [como abrir](references/narration.md#raiz-de-dados-descartável-provas-e-testes).
  Ali o `narrate` faz a cadeia inteira.

`--scratch-approve` aprova as três etapas sozinho. Na raiz real, só quando o
usuário disser que você pode aprovar essas etapas por ele. O «aprovado» do passo 2
é da narrativa e não é essa ordem.

```powershell
# raiz descartável, na porta 5199; na raiz real, --scratch-approve só com ordem dita pelo usuário
& $py $c narrate narrative.json --out work --api http://127.0.0.1:5199 --scratch-approve
& $py $c words work/transcript.json        # índice, palavra, segundos, quadros
& $py $c align narrative.json work/transcript.json   # wordStart/wordEnd propostos por cena
```

O `narrate` mostra o que o trabalho espera na fila e, no fim, lista os trechos que
podem ter saído errados (`speech-check.json`). Leia a transcrição contra a narrativa (o Whisper pode grafar "oito" como
"8"). Palavra só escrita errado: [`captionFixes`](references/narration.md#corrigir-o-que-a-legenda-escreve),
que o `narrate` já preenche com a grafia do roteiro. Palavra **dita** errado: `retake` do
trecho. Não corrija o tempo à mão.

## 4. Documento

Escreva `document.json` (`clipforge.animation-document` v2) com o bloco
`audio.narration` (`work/audio-narration.json`) e uma cena por cena da
narrativa, **com o mesmo nome**, tempo por `wordStart`/`wordEnd` e séries
`data[]` com fonte para qualquer número. Receitas, props de cada template e
tropeços: [`document.md`](references/document.md); contrato e códigos de erro:
[`document-contract.md`](../clipforge-animation-engine/references/document-contract.md).

```powershell
& $py $c save document.json --state work/composer-state.json
```

Numa peça com muitas cenas ou várias revisões, gere o `document.json` por um
script (índices de palavra por texto, cenas como tabela): veja
[`document.md`](references/document.md#documento-a-partir-de-código).

`save` valida (com o contexto do projeto), mostra todas as issues e só então
grava a revisão (usa o `currentRevisionId` como `expectedCurrentRevisionId`).
Documento inválido não grava nada: corrija tudo de uma vez.

## 5. Lint

```powershell
& $py $c lint --state work/composer-state.json --out work/lint.json
```

Exigência: **0 erros**. Explique **cada aviso** ao usuário no relatório (o que
é, por que ficou, o que seria preciso para sumir); os códigos e as correções
estão em [`lint.md`](../clipforge-animation-engine/references/lint.md). Erro:
corrija o documento, grave outra revisão e rode o lint de novo. Alguns
erros dependem do quadro medido (por exemplo, o carimbo de um template de
história): veja a tabela de tropeços em [`document.md`](references/document.md#tropeços-já-vistos).
O lint espera a vez na fila da máquina, e o comando espera por ele. O render
`delivery` confere o lint primeiro e é recusado com erros; não contorne.

## 6. Prévia

```powershell
& $py $c preview --state work/composer-state.json --out work/preview --sheet
```

Antes do primeiro render, veja também a folha de quadros do documento
([barra de qualidade](references/quality-and-safety.md)).

Grava o PNG do quadro do meio de cada cena (`NN-nome-fQUADRO.png`) e a folha
de contato. **Abra as imagens e olhe**: texto cortado, área segura (cabe numa
tela de celular?), contraste, cena errada, número sem fonte visível, palavra
grafada errado. Prévia não vista não conta.

## 7. Ajuste por cena nomeada

O usuário pede "na cena *Escalada*, troque X". Mude **só essa cena**:

1. Edite a cena no `document.json` (pelo `name`); mexa em outra cena só se o
   usuário pedir.
2. `& $py $c save document.json --state … --only-scene "Escalada — mito do ao vivo"`
   (recusa se outra cena, o áudio ou os dados também mudaram; `diff antigo.json
   novo.json` mostra o que mudou).
3. `lint`, e `preview --scene "Escalada — mito do ao vivo"`; olhe o PNG.
4. Se a mudança alterou a **fala**, volte ao passo 3 (nova narração, nova
   transcrição, novos índices) e diga ao usuário que a narração muda.

Cada ajuste é uma revisão nova; a anterior continua disponível.

## 8. Render e conferência

```powershell
& $py $c render --state work/composer-state.json --profile delivery --out work/peca.mp4 --check-dir work/mp4-frames
```

`--profile draft` (dois terços do tamanho: 720 × 1280, ou 1280 × 720 na horizontal) serve para uma olhada rápida; a entrega é um
render novo do mesmo documento. O comando espera o job, baixa o MP4 e confere
o `probe` da API (tamanho do documento no perfil, H.264, 30 fps, número de quadros e, com
narração, AAC 48 kHz), diz por que o trabalho espera e o que foi feito no áudio (fontes e volume); com `ffprobe`/`ffmpeg` no PATH também grava um quadro do
MP4 por cena em `--check-dir`: **olhe alguns**. Informe os caminhos (MP4,
documento, narração, transcrição, lint, PNGs) e os identificadores (projeto,
revisão, job). O render ocupa a GPU: se outro trabalho pesado estiver em curso,
espere a vez.

Se o render caiu, falhou ou foi cancelado, peça de novo a mesma revisão no mesmo
perfil: ele continua dos trechos prontos por até 7 dias. Se foi a API que caiu, basta
abri-la: ela põe o mesmo job na fila de novo. Documento mudado é outra
revisão e começa do zero. Com `environment.disk_space`, libere o espaço que a
mensagem diz e peça de novo. Estimativa da entrega horizontal: cerca de 6 min para
10 min de vídeo e 12 min para 20; cenas pesadas demoram mais. O lint vem antes e
leva mais ou menos o mesmo: 5 min 14 s num vídeo de 10 min 24 s. Acerte antes um trecho curto do vídeo, com os
mesmos layouts, e passe o longo inteiro só no fim (`--timeout` maior que esse tempo).

Se a peça vai entrar numa produção narrativa, ela sai sem legenda e com o pé livre:
[peça deitada numa cena](../clipforge-narrative-production/references/materiais.md#peça-deitada-do-clipforge).

## Caminho alternativo: autor externo

Para o documento ser escrito fora (outra conversa, GPT), exporte o pacote
(`POST /projects/{id}/package`), receba um `clipforge.animation-import`, confira
com `…/imports/preview` e grave com `…/imports/apply`. Os passos de narrativa,
aprovação, lint, prévia e render são os mesmos:
[`exchange.md`](references/exchange.md).

## Relatório final

Entregue ao usuário: a frase de aprovação, a tabela final, os caminhos e IDs,
o resultado do lint (erros e **cada** aviso explicado), as fontes, o que foi
ajustado por cena, o que não pôde ser verificado (por exemplo ouvir a voz) e
os próximos passos que são dele (ouvir a narração, aprovar, publicar).
