# Roteiro para animação com personagens

Conteúdo:

- [1. Elenco fixo, no topo do roteiro](#1-elenco-fixo-no-topo-do-roteiro)
- [2. Cenário e objetos que importam](#2-cenário-e-objetos-que-importam)
- [3. Por cena: plano e foco](#3-por-cena-plano-e-foco)
- [4. Ações amarradas a palavras da narração](#4-ações-amarradas-a-palavras-da-narração)
- [5. Quem fala e o que vai no balão](#5-quem-fala-e-o-que-vai-no-balão)
- [6. O que o corpo faz](#6-o-que-o-corpo-faz)
- [7. Continuidade entre cortes](#7-continuidade-entre-cortes)
- [8. Texto na tela separado da fala](#8-texto-na-tela-separado-da-fala)
- [9. Tabela por cena](#9-tabela-por-cena)
- [10. Palco ou personagem novo](#10-palco-ou-personagem-novo)

Use este formato quando a história é **encenada por personagens**, e não só
narrada sobre diagramas, dados ou B-roll.

**O que o motor já tem.** Uma pessoa em pixel art, em cadeira de rodas:
`character.client`, com `who: "pixel-person"`, só na vertical. Fica preocupada,
ouvindo ou aliviada, fala nas palavras marcadas e entra nas cenas em perspectiva
e nas cinco salas filmadas, onde chega ao objeto e o mostra
([`elements-characters.md`](../../clipforge-animation-engine/references/elements-characters.md)).

**O que continua sem personagem.** Uma segunda pessoa, portanto conversa entre
dois; outro corpo ou outra roupa; animal; peça horizontal; e ação como sentar, se
apoiar, carregar objeto ou ficar de costas. Se a história precisa disso, avise o usuário antes de
escrever: ou ela vai para a Skill
[`clipforge-story-animation`](../../clipforge-story-animation/SKILL.md), que tem
elenco próprio, ou depende de um personagem novo, em pixel art.

O formato complementa o
[método de narrativa](narrative-method.md): a estrutura é a que foi aprovada, e o
roteiro ganha o que o motor precisa para encenar. Quantidades aqui são ponto de
partida para caber na tela do celular; o estilo do canal decide.

## 1. Elenco fixo, no topo do roteiro

- Cada personagem: **papel** (dono, cliente, fornecedor, técnico), **visual**
  (roupa, acessório marcante como boné ou crachá) e **rótulo** quando a peça precisa nomear o papel
  («INTERNET»).
- Quantos falam: acima de 4, fica difícil acompanhar no celular; avise.
- O mesmo elenco do começo ao fim. Personagem novo no meio da história precisa
  de uma entrada (andando, surgindo).

## 2. Cenário e objetos que importam

- Quantos lugares: cada cenário novo é trabalho novo no motor; diga o custo.
- Liste os objetos que a história usa (caixa, relógio, fila, telefone,
  roteador) e em que cena um objeto muda de estado («parado» → «funcionando»).

## 3. Por cena: plano e foco

- **Plano:** geral (todo mundo), médio (dois personagens) ou close (um rosto ou
  um objeto).
- **Em cena:** quem está visível e quem é o foco.
- **Câmera:** mexe ou não, e por quê.

## 4. Ações amarradas a palavras da narração

O tempo nunca vem em segundos: cada gesto é ancorado numa **palavra da fala**
(«aponta em *sistema*», «dá de ombros em *formatar*»). O documento converte a
palavra no índice da transcrição da narração, que é a autoridade temporal
([`narration.md`](narration.md)).

As ações e expressões possíveis são as do elemento no manifesto. Ação fora da
lista é trabalho novo no motor (nova versão do elemento, com teste e golden):
marque-a no roteiro como **nova** para o usuário decidir.

## 5. Quem fala e o que vai no balão

- A voz é sempre a da narração. Marque se a frase é
  **narração** ou **fala de personagem**: na fala, a boca do personagem mexe
  nas palavras dela e aparece o balão.
- Balão, se houver: curto o bastante para ler enquanto aparece («É o
  sistema.»). Frase longa fica na narração.

## 6. O que o corpo faz

- Escreva, por cena, a ação física e o estado emocional de cada um; é isso que
  faz a história andar sem depender do texto. Uma cena quieta também se escreve.

## 7. Continuidade entre cortes

Escreva o que **persiste** de uma cena para a outra: hora do relógio, tamanho
da fila, quem está irritado, posição da câmera. O estado inicial de uma cena
repete o final da anterior; sem isso a fila de 7 pessoas da cena 5 some na 6.

## 8. Texto na tela separado da fala

Diga quais o estilo usa: sobretítulo, legenda (e se destaca palavra), rótulos de
papéis ou objetos, balão. O que está no balão não se repete na legenda.

## 9. Tabela por cena

Acrescente estas colunas à tabela do [método](narrative-method.md#3-formato-do-narrativejson):

| Cena | Papel | Narração / fala | Quem fala | Plano | Personagens e ações (palavra-âncora) | Expressões | Balão | Texto na tela | Estado que continua |
|---|---|---|---|---|---|---|---|---|---|
| 03 | Escalada | «O sistema diz que é o computador.» | Sistema | médio: Sistema e Técnico | Sistema aponta para o Técnico em *computador*; o Técnico recua | Sistema convencido, Técnico surpreso | «É o computador.» | pílula «computador» | relógio 18:05, fila 2 |

## 10. Palco ou personagem novo

Segue [`new-template.md`](../../clipforge-animation-engine/references/new-template.md). Personagem novo é só em pixel art.
