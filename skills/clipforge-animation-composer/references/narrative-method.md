# Método de narrativa para animação

Conteúdo:

- [1. Escolher a estrutura](#1-escolher-a-estrutura)
- [2. Números de referência](#2-números-de-referência)
- [3. Formato do `narrative.json`](#3-formato-do-narrativejson)
- [4. Ritmo da voz](#4-ritmo-da-voz)
- [5. Escrever a narração (TTS e Whisper)](#5-escrever-a-narração-tts-e-whisper)
- [6. Checklist por cena (reprove a cena se alguma resposta for “não”)](#6-checklist-por-cena-reprove-a-cena-se-alguma-resposta-for-não)
- [7. O que vale em qualquer estilo](#7-o-que-vale-em-qualquer-estilo)

Vídeo a 30 fps, vertical (1080 × 1920) ou horizontal (1920 × 1080), narrado, cujo tempo vem da transcrição da
narração. Cores, fontes, tom e templates que servem vêm do guia
`GET /api/animation/brands/{marca}/guide`, que você lê antes de escrever. A
estrutura vem do estilo aprovado do canal ([passo comum](../../../canais/README.md)).

## 1. Escolher a estrutura

Nenhuma é o padrão. Escolha com o usuário, combine ou crie outra:

| Estrutura | Como anda | Combina com |
|---|---|---|
| Conflito e solução | Um objeto em apuros, a situação piora, alguém age, o mesmo desenho volta resolvido | Problema do dia a dia |
| Pergunta e resposta | A pergunta abre, as pistas entram uma a uma, a resposta fecha | Curiosidade, ciência |
| Passo a passo | O resultado primeiro ou por último, e as etapas na ordem | Tutorial, processo |
| Lista ou contagem | Itens com o mesmo peso ou em ordem de força | Comparação, seleção |
| Antes e agora, um × outro | Dois lados na tela, um critério por cena | Dados, produto, história |
| Observação | Um processo mostrado inteiro, com pouca fala e tempo para olhar | Contemplação, bastidor |

Ferramentas da animação, para usar ou não conforme o estilo:

- **Um objeto acompanhado** do começo ao fim (um chamado, um cabo, um número)
  dá continuidade sem personagem.
- **Uma ação com causa visível** (cursor que segue um traço, seleção que crava no
  defeito, carimbo, linha que fecha o circuito) mostra a mudança em vez de dizê-la.
- **Texto na tela** pode repetir a fala, completá-la (número, rótulo) ou não existir.
  Conte ao usuário que a peça sem legenda perde quem assiste sem som.
- **Final**: no auge, com pergunta, com chamada, com logotipo aprovado ou emendando no
  primeiro quadro.

## 2. Números de referência

São medidas de amostras de vídeo curto, não regra; servem para conversar sobre as
opções (`docs/index.html#animacao-convencoes`): texto no primeiro quadro em 20 de
22 Shorts e 22 de 23 Reels; gancho em 2 s (Meta) a 6 s (TikTok); cortes secos
predominam; cena de 3–5 s em gráficos e 0,8–4 s em explicativos; loop em vídeos de até
7 s, +18,7% de replays; fala nos 3 primeiros segundos, ~+25% de retenção aos 10 s
(Emplifi).

## 3. Formato do `narrative.json`

Um arquivo só serve à tabela de aprovação (`composer.py table`), à cadeia de
narração (`composer.py narrate`) e ao alinhamento de palavras
(`composer.py align`).

```json
{
  "title": "Título da peça",
  "language": "pt-BR",
  "audience": "Pessoas curiosas",
  "targetSeconds": 22,
  "brand": "pixel",
  "wordsPerSecond": 2.7,
  "voice": { "modelId": "voxcpm2-design", "voice": "voxcpm2:designed-ptbr" },
  "pace": { "openingSeconds": 3, "sceneSeconds": null, "totalSeconds": [20, 60] },
  "glossary": [{ "term": "Nome", "pronunciation": "como se fala" }],
  "sources": [{ "id": "s1", "title": "Título da página", "url": "https://…", "accessedAt": "2026-12-15" }],
  "claims": [{ "id": "c1", "text": "O fato, com o número e a unidade da fonte.",
               "evidence": [{ "source": "s1", "excerpt": "trecho curto da fonte, no idioma dela" }] }],
  "scenes": [
    { "name": "Nome único da cena",
      "beat": "O papel desta cena na estrutura escolhida",
      "narration": "Frase exatamente como será falada. Outra frase.",
      "visual": "O que se move e por quê; que informação nova entra.",
      "onScreenText": "Texto da cena, ou vazio",
      "template": "<id do manifesto> v1",
      "claims": ["c1"] }
  ]
}
```

- Quebra e pausa da fala, cena sem fala e fonte sem página são campos opcionais, logo
  abaixo. Sem eles, o pedido à API é o de sempre: um parágrafo por frase, sem pausa.
- `name` é único (até 80 caracteres): os ajustes são pedidos por ele e o
  documento usa o mesmo nome.
- `claims` de uma cena viram afirmações `verified` da pesquisa e os parágrafos
  dessa cena ficam `factual`; cena sem `claims` vira `editorial`. Uma frase que
  afirma um fato precisa de claim com evidência: sem fonte, reescreva a frase.
- `beat` é obrigatório e livre: o `composer.py` só confere se há texto.
- `voice`: a voz combinada ([como escolher](narration.md#escolher-a-voz)).
- `pace` (opcional): as referências que a tabela usa nos avisos, nunca regras.
  `openingSeconds` é a primeira frase (3), `sceneSeconds` a cena sem evento novo (6),
  `totalSeconds` a duração (`[15, 45]`) e `variedSentences` o aviso de frases iguais.
  `null` (ou `false` no último) desliga o aviso que o estilo não quer.
- `sectionKind` (opcional): sem ele, o roteiro sai em estrutura livre, com uma seção
  por cena. Só quem quer a estrutura em quatro partes usa `hook`, `development`,
  `payoff` e `conclusion`; basta uma cena com `sectionKind` para ela valer, e as
  cenas sem o campo são preenchidas pela posição.
- `glossary` só quando a pronúncia precisa de ajuda; teste, pois um glossário
  ruim piora a transcrição.

### Onde a voz quebra e quanto espera

No lugar de `narration`, a cena pode trazer `paragraphs`. A pausa entra depois do item:

```json
"paragraphs": [
  { "text": "Pedir ajuda, fazer uma pausa, guardar o celular.", "pauseAfterMilliseconds": 800 },
  "Tudo isso conta."
]
```

- Um texto simples é um parágrafo sem pausa. A pausa vai de 0 a 10000 ms.
- `"seed": 7` no item fixa a semente só daquele parágrafo, nas vozes de GPU.
- **Frases de até três palavras: junte com vírgula.** A voz de GPU gera cada frase
  sozinha, mesmo no mesmo parágrafo: ponto não junta, e a pausa não melhora o som. Na
  prova com `voxcpm2:designed-ptbr` (28/12/2026), «Parou tudo.» sozinha saiu com 29 s de
  ruído numa semente; com vírgulas, o ruído não apareceu e mais frases foram reconhecidas.
  O começo é o ponto fraco: «Parou» e «Respire» saíram errados em todas as tomadas quando
  abriam a fala, e as cinco frases saíram certas quando «Beba água» veio antes. Leia o
  `speech-check.json` e a transcrição; se preciso, mude a ordem ou
  [refaça só o trecho](narration.md#refazer-um-trecho-e-voltar-à-tomada-anterior).
- `narration` e `paragraphs` na mesma cena são recusados.
- O número de parágrafos entra no limite de 400 do roteiro.

### Peça ou cena sem fala

`durationSeconds` no lugar de `narration` faz a cena sem fala. No meio de uma peça
falada, ela ocupa a pausa: ponha essa espera no `pauseAfterMilliseconds` do parágrafo
anterior (o `table` avisa se faltar), e a peça falada não abre com cena sem fala.

Se nenhuma cena tem fala, não há `narrate`: o `align narrative.json` (sem transcrição)
dá o `durationFrames` de cada cena, o documento sai sem `audio.narration` e a primeira
gravação cria o projeto: `save document.json --new-project "Nome"`. Se a peça tem
asset, crie o projeto por `asset <arquivo> --new-project "Nome"` e grave depois sem ele.

### Fonte que não é página da internet

```json
{ "id": "s2", "title": "Ata de fundação", "origin": "document",
  "note": "Livro 1, página 2, arquivo da empresa", "accessedAt": "2026-12-28" }
```

`origin` é `document` (arquivo, livro, papel) ou `calculation` (conta própria), e `note`
diz qual documento e onde está, ou mostra a conta. Ela entra no lugar de `url`. Vale igual em
`data[].source` do documento, onde a série pode então ter um ponto só.

## 4. Ritmo da voz

O ritmo é da voz e do público. Sem medida, `wordsPerSecond: 2.7` é uma estimativa
**conservadora**, contando os números por extenso: as narrações pt-BR medidas foram
de 2,5 a 3,5 palavras/s, e frases curtas saem mais rápidas. Com a voz escolhida,
meça a amostra (palavras ÷ segundos), grave o valor e diga ao usuário a faixa, não
um número só: 100 palavras dão 37 s a 2,7 e 29 s a 3,5. Para criança ou
assunto difícil, o alívio vem de frases curtas, menos ideias por cena e cenas sem
fala, porque as vozes de GPU não mudam de velocidade; confira a amostra com alguém
do público. Se a primeira narração fugir da faixa de duração que a
história pede, ajuste o texto (não a velocidade: vozes de GPU não aceitam
`speed ≠ 1`) e gere outra. A duração é do estilo; o
motor avisa acima de 90 s e recusa acima de 180 s na vertical; na horizontal, só
recusa acima de 20 min.

## 5. Escrever a narração (TTS e Whisper)

1. Escreva **exatamente o que será falado**. O normalizador lê número, data, hora,
   moeda e porcentagem em algarismos, mas não lê sinais (`×`, `÷`, `/`, `=`, `−`, `²`):
   esses vão por extenso («três vezes quatro»). Na dúvida, escreva por extenso. A legenda mostra o que o Whisper **ouviu**, e ele
   pode escrever "8" para "oito"; isso é aceito, o que não pode é uma palavra
   trocada.
2. Uma ideia por frase e tamanhos variados soam mais naturais no TTS; frase
   muito longa perde a respiração. O resto da escrita é do estilo.
3. A ênfase natural cai **no fim da frase**: ponha ali a palavra que importa, se
   ela tiver destaque na tela.
4. Termine cada cena em **fim de frase**: cortar no meio de uma palavra dá
   `scene.narration.does_not_fit`.
5. Na voz de GPU, as frases de um mesmo parágrafo têm de 150 a 300 ms entre elas. Entre
   parágrafos a pausa é zero, e o `narration` faz um parágrafo por frase: para a voz
   esperar, use [`paragraphs`](#onde-a-voz-quebra-e-quanto-espera).
6. Nomes de marca e termos estrangeiros precisam de teste de pronúncia e de
   conferência na transcrição; se saiu errado, mude a grafia do texto do TTS ou
   outra tomada (seed), não a transcrição.
7. Uma frase que **afirma um fato** cita um fato com fonte. O que for hipótese,
   consequência ou ilustração diz que é (“se… então…”, “imagine…”).

## 6. Checklist por cena (reprove a cena se alguma resposta for “não”)

| Campo | Pergunta |
|---|---|
| Nome | É único e diz o que a cena mostra? |
| Papel | Que lugar tem na estrutura aprovada? |
| Narração | Exata, com sinais e contas por extenso, termina em fim de frase? |
| Palavras e duração | Quantas palavras e segundos? Cabe no ritmo aprovado? |
| Visual | O que se vê, o que muda e por quê? |
| Texto na tela | Segue o estilo aprovado e dá tempo de ler? |
| Fonte | Cada número ou fato tem arquivo ou URL e data? O ilustrativo está marcado? |
| Marca | Cores e fontes só por token, contraste, logo só do arquivo aprovado? |
| Template | Qual template ou elemento do manifesto cobre a cena, com quais props? Se nenhum, o que falta (e o guia `new-template.md`)? |

Para a peça inteira: ela é a opção que o usuário escolheu, ou escorregou para outra?

## 7. O que vale em qualquer estilo

1. **Nada de dado inventado nem arredondado sem dizer.** Número entra com fonte
   (`data[]` com publicador, URL e data; nota de fonte visível quando o template
   tem; senão cite a fonte no texto da cena). Cenário ilustrativo é marcado.
2. **Imagem gerada por IA** só se a ficha do canal permitir. Sem resposta, pergunte;
   até lá, use diagrama do motor, mídia do projeto ou foto real autorizada.
3. **Logo** só do arquivo aprovado, sem efeito.
4. **Específico.** Nome, lugar, número ou situação que só aquele assunto tem. Se a
   peça servir a qualquer canal trocando o logo, mostre isso ao usuário antes de seguir.
5. **Texto que soa a máquina** («revolucione», «no mundo de hoje», «jornada»,
   exclamações em série) sai, a não ser que o canal fale assim.
