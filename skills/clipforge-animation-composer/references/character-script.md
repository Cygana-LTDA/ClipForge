# Roteiro para animação com personagens

Conteúdo:

- [1. Elenco fixo, no topo do roteiro](#1-elenco-fixo-no-topo-do-roteiro)
- [2. Cenário e objetos que importam](#2-cenário-e-objetos-que-importam)
- [3. Por cena: plano e foco](#3-por-cena-plano-e-foco)
- [4. Ações amarradas a palavras da narração](#4-ações-amarradas-a-palavras-da-narração)
- [5. Quem fala e o que vai no balão](#5-quem-fala-e-o-que-vai-no-balão)
- [6. Uma ação física por batida](#6-uma-ação-física-por-batida)
- [7. Continuidade entre cortes](#7-continuidade-entre-cortes)
- [8. Texto na tela separado da fala](#8-texto-na-tela-separado-da-fala)
- [9. Tabela por cena](#9-tabela-por-cena)
- [10. Para outros formatos com personagens](#10-para-outros-formatos-com-personagens)

Use este formato quando a história é **encenada por personagens** (o estilo
2.5D de `character.person` e `cast.counter`, ver
[`elements-character.md`](../../clipforge-animation-engine/references/elements-character.md)),
e não só narrada sobre diagramas, dados ou B-roll. Ele complementa o
[método de narrativa](narrative-method.md): a estrutura continua a mesma
(gancho com conflito, escalada, ação que gera a solução, solução que alivia o
conflito, fecho), e o roteiro ganha o que o motor precisa para encenar.

Referência aprovada pelo usuário em 15/12/2026: o protótipo das cenas 01–05 da
peça Lotus Squad 01 (`artifacts/animation-f6/lotus-characters/`, na máquina
que fez a peça).

## 1. Elenco fixo, no topo do roteiro

- Cada personagem: **papel** (dono, cliente, fornecedor, técnico), **visual**
  (preset de `look` ou a descrição de um novo: roupa, acessório marcante como
  boné ou crachá) e **rótulo** quando a peça precisa nomear o papel
  («INTERNET»).
- De 2 a 4 personagens com fala, mais figurantes. Mais que isso, no celular,
  ninguém acompanha.
- O mesmo elenco do começo ao fim. Personagem novo no meio da história precisa
  de uma entrada (andando, surgindo).

## 2. Cenário e objetos que importam

- Um lugar só por peça sempre que possível: cada cenário novo é trabalho novo
  no motor. No `cast.counter`, o balcão com o caixa.
- Liste os objetos que a história usa (caixa, relógio, fila, telefone,
  roteador) e em que cena um objeto muda de estado («parado» → «funcionando»).

## 3. Por cena: plano e foco

- **Plano:** geral (todo mundo), médio (dois personagens) ou close (um rosto ou
  um objeto).
- **Em cena:** quem está visível e quem é o foco.
- **Câmera:** mexe ou não. Câmera parada demais vira slide; mexendo em toda
  cena, cansa.

## 4. Ações amarradas a palavras da narração

O tempo nunca vem em segundos: cada gesto é ancorado numa **palavra da fala**
(«aponta em *sistema*», «dá de ombros em *formatar*»). O documento converte a
palavra no índice da transcrição da narração, que é a autoridade temporal
([`narration.md`](narration.md)).

Repertório atual do `character.person` v1:

- **Ações:** `idle`, `talk`, `point`, `shrug`, `phone`, `check-watch`,
  `facepalm`, `arms-crossed`, `hands-hips`, `tap-foot`, `recoil`,
  `thumbs-up`, `thumb`, `fist`, `palm`, `open`, `look-phone`, `sigh`, `walk`
  (e as entradas `walk-left`/`walk-right`).
- **Expressões:** `neutral`, `annoyed`, `worried`, `smug`, `surprised`,
  `tired`, `happy`.

Ação fora da lista é trabalho novo no motor (nova versão do elemento, com
teste e golden): marque-a no roteiro como **nova** para o usuário decidir.

## 5. Quem fala e o que vai no balão

- A voz é sempre a narração (a voz clonada do usuário). Marque se a frase é
  **narração** ou **fala de personagem**: na fala, a boca do personagem mexe
  nas palavras dela e aparece o balão.
- Balão curto: de 2 a 5 palavras («É o sistema.»). Frase longa fica na
  narração, não no balão.

## 6. Uma ação física por batida

- Cada batida precisa de algo acontecendo **no corpo**, não só texto mudando:
  na escalada a fila cresce e o dono cansa; na ação alguém segue o fio ou mexe
  no roteador; na solução a fila anda e o dono comemora.
- Uma ação física e um estado emocional por cena bastam para ler fácil no
  celular.

## 7. Continuidade entre cortes

Escreva o que **persiste** de uma cena para a outra: hora do relógio, tamanho
da fila, quem está irritado, posição da câmera. No `cast.counter`, o
`camera.from`, o `queue.from` e o `clock.from` de uma cena repetem o `to` da
anterior; sem isso a fila de 7 pessoas da cena 5 some na 6.

## 8. Texto na tela separado da fala

- **Sobretítulo:** 2 a 4 palavras («— CAIXA PAROU»), legível no quadro 0.
- **Legenda:** a palavra-chave da fala em pílula.
- **Rótulos:** nomes de papéis ou objetos.
- O que já está no balão não se repete na legenda.

## 9. Tabela por cena

Acrescente estas colunas à tabela do [método](narrative-method.md#3-formato-do-narrativejson):

| Cena | Batida | Narração / fala | Quem fala | Plano | Personagens e ações (palavra-âncora) | Expressões | Balão | Texto na tela | Estado que continua |
|---|---|---|---|---|---|---|---|---|---|
| 03 | Escalada | «O sistema diz que é o computador.» | Sistema | médio: Sistema e Técnico | Sistema aponta para o Técnico em *computador*; o Técnico recua | Sistema `smug`, Técnico `surprised` | «É o computador.» | pílula «computador» | relógio 18:05, fila 2 |

## 10. Para outros formatos com personagens

- Um palco reconhecível do dia a dia do público (balcão, escritório, call
  center, oficina), não um cenário genérico.
- O conflito **encenado entre personagens**, não só narrado.
- A solução como uma ação visível que alivia o corpo de todos (a fila anda, os
  ombros descem, um sorriso).
- Se o palco ou o elenco não cabem no `cast.counter`, siga
  [`new-template.md`](../../clipforge-animation-engine/references/new-template.md)
  e reaproveite o `character.person` em vez de desenhar outro boneco.
