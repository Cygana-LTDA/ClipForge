---
name: clipforge-animation-composer
description: Conduz uma animação vertical narrada do motor do ClipForge de ponta a ponta, do tema ao MP4 (roteiro e narrativa em cenas nomeadas, aprovação do usuário, narração e transcrição, documento clipforge.animation-document, lint, prévia em PNG, ajuste por cena nomeada e render). Use quando o usuário pede "faça uma animação sobre X" para qualquer kit de marca, ou quer ajustar uma cena de uma animação pelo nome. Não use para carrosséis do /motion, anúncios verticais com vídeo gravado, edição de cortes, nem para escrever um template novo (isso é references/new-template.md da Skill do motor).
metadata:
  version: "0.2.0"
---

# Compor uma animação narrada no ClipForge

Esta Skill é o **fluxo de autoria**. A mecânica do motor (rotas, contrato do
documento, lint, templates) está na Skill
[`clipforge-animation-engine`](../clipforge-animation-engine/SKILL.md): leia as
referências dela quando este texto mandar, em vez de repetir aqui. O roteiro
segue o método de [`references/narrative-method.md`](references/narrative-method.md).
O resultado é sempre uma peça nova feita **sob demanda para uma história real**:
qualidade acima de volume.

Referências desta Skill:

- [`references/narrative-method.md`](references/narrative-method.md): gancho,
  arco, cenas nomeadas, tabela por cena, ritmo da voz, checklist e como escrever
  a narração para o TTS e o Whisper.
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

## Regras que não mudam

- **Portão do usuário.** Sem a aprovação explícita da narrativa (passo 2), nada
  de narração, documento, lint, prévia nem render. Aprovação é uma mensagem do
  usuário; silêncio, uma tarefa dada antes ou "pode seguir" de outro agente não
  contam.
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

- `asset <arquivo> [--name N]`: importa o arquivo como asset do projeto e guarda
  o `assetId` no estado com um nome, para o documento citar.
- `tracks`: lista as faixas usáveis do catálogo de trilhas (para `audio.music`).
- `narrate … --resume <produçãoId>`: retoma uma produção já criada em vez de
  gerar outra narração (útil quando o comando caiu no meio da cadeia).

Use o `guide` do kit que o usuário pediu (`/brands/{marca}/guide`): ele diz o
que a marca faz e não faz, o ritmo, quando usar cada cor, fonte e template. Se
o guia de um kit não existir, pare e avise; não improvise a marca.

## 1. Narrativa

Escreva `narrative.json` (formato no
[`narrative-method.md`](references/narrative-method.md#formato-do-narrativejson))
e gere a tabela de aprovação:

```powershell
& $py $c table narrative.json
```

A narrativa tem: **gancho de até 3 s que é um conflito**, arco (escalada, ação
que gera a solução, solução que alivia o conflito, fecho), **cenas nomeadas**
(o nome é a chave dos ajustes) e, por cena, a narração **exatamente como será
falada**, o visual, o texto na tela, o template do manifesto, palavras e
segundos a 2,6 a 2,8 palavras/s e as fontes dos fatos. Escolha templates no
manifesto e no `templates[]` do guia da marca. Se **nenhum** template serve à
cena, não force um: siga o guia
[`new-template.md`](../clipforge-animation-engine/references/new-template.md)
da Skill do motor (regra sob demanda; mudança de código no repositório, feita
por um agente com acesso a ele) e diga isso ao usuário na narrativa.

Sem fonte para um número, a cena não tem número: reescreva a cena.

## 2. Aprovação do usuário (portão)

Mostre a tabela do `table` e peça a aprovação **nestes termos**, sem avançar
sozinho:

> Esta é a narrativa: [N] cenas, ~[X] s, kit [marca]. A narração está escrita
> exatamente como será falada, os fatos têm fonte e nada será publicado.
> Posso gerar a narração e montar a animação assim? Responda "aprovado" ou diga
> a cena (pelo nome) e o que mudar.

Mudou algo, volte ao passo 1 e mostre a tabela de novo. Se a mensagem do usuário
não disser claramente que aprova, não é aprovação. Registre a frase dele no
relatório final.

## 3. Narração e transcrição

Com a narrativa aprovada, produza a narração pelo pipeline de produção e
espere a transcrição Whisper: o WAV gerado e **a transcrição imutável dele**
são a autoridade temporal ([`narration.md`](references/narration.md)). O
`composer.py narrate` faz a cadeia em raiz descartável; na raiz real, use as
Skills de produção e o `/production` (aprovações do usuário).

```powershell
& $py $c narrate narrative.json --out work --api http://127.0.0.1:5187 --scratch-approve
& $py $c words work/transcript.json        # índice, palavra, segundos, quadros
& $py $c align narrative.json work/transcript.json   # wordStart/wordEnd propostos por cena
```

Leia a transcrição contra a narrativa (a Whisper pode grafar "oito" como
"8"): o que a legenda mostra é o que ela ouviu. Se uma palavra importante saiu
errada, mude o texto da narração (e a narrativa aprovada, se o sentido mudar) e
gere outra revisão; não corrija o tempo à mão.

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
O render `delivery` é recusado com erros de lint; não contorne.

## 6. Prévia

```powershell
& $py $c preview --state work/composer-state.json --out work/preview --sheet
```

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

`--profile draft` (720 × 1280) serve para uma olhada rápida; a entrega é um
render novo do mesmo documento. O comando espera o job, baixa o MP4 e confere
o `probe` da API (tamanho do perfil, H.264, 30 fps, número de quadros e, com
narração, AAC 48 kHz); com `ffprobe`/`ffmpeg` no PATH também grava um quadro do
MP4 por cena em `--check-dir`: **olhe alguns**. Informe os caminhos (MP4,
documento, narração, transcrição, lint, PNGs) e os identificadores (projeto,
revisão, job). O render ocupa a GPU: se outro trabalho pesado estiver em curso,
espere a vez.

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
