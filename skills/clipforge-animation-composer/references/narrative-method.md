# Método de narrativa para animação

Conteúdo:

- [1. A estrutura traduzida para animação](#1-a-estrutura-traduzida-para-animação)
- [2. Evidências que sustentam o método](#2-evidências-que-sustentam-o-método)
- [3. Formato do `narrative.json`](#3-formato-do-narrativejson)
- [4. Ritmo da voz](#4-ritmo-da-voz)
- [5. Escrever a narração (TTS e Whisper)](#5-escrever-a-narração-tts-e-whisper)
- [6. Checklist por cena (reprove a cena se alguma resposta for “não”)](#6-checklist-por-cena-reprove-a-cena-se-alguma-resposta-for-não)
- [7. Contra o “AI slop”](#7-contra-o-ai-slop)

Vídeo vertical 1080 × 1920 a 30 fps, narrado, cujo tempo vem da transcrição da
narração. O método vale para qualquer kit de marca: o que muda de um kit para o
outro (cores, fontes, tom, quais templates servem) vem do guia
`GET /api/animation/brands/{marca}/guide`, que você lê antes de escrever. Aqui
não há fato de nenhuma marca.

## 1. A estrutura traduzida para animação

No vídeo gravado, quem carrega a história é o corpo de quem aparece. Na
animação não há corpo: quem carrega a história é **um objeto ou um sistema que o
espectador acompanha do começo ao fim** (um chamado, um cabo, uma fila, um
número). O que substitui o braço que faz algo é **um agente visível que executa
uma ação com causa e efeito na tela**: um cursor que segue um traço, uma
seleção que crava no defeito, um carimbo que bate, uma linha que fecha um
circuito.

| Batida | Na animação | O que o motor oferece (confira no manifesto e no guia) |
|---|---|---|
| **1. Gancho = conflito** (0–3 s) | O objeto já está em apuros no **quadro 0**, com texto, imagem e voz dizendo a mesma frase. Conflito entre **duas forças visíveis**: objeto × sistema, crença × fato, antes × agora. | Texto no quadro 0 (`lint.hook.empty_first_frame`), legenda alinhada à fala |
| **2. Escalada** | O mesmo desenho **piora em degraus**, com informação nova a cada 1,5–3 s: o contador sobe, a fila cresce, a crença é atacada. | Contador, chips, setas, repetição com aceleração |
| **3. Ação** | Uma **virada não óbvia**, seguida do **agente em ação**. É a única cena que pode desacelerar. | Seleção, carimbo, lápis, digitação, zoom do palco |
| **4. Solução** | **O mesmo desenho do gancho, invertido**: a cor do problema vira a cor da marca, o carimbo muda de veredito. A marca entra como prova, não como assunto. | Troca de token de cor, carimbo, linha que fecha |
| **5. Fecho** | Termina no auge, com uma frase de envio ou uma pergunta concreta e uma tela final curta (1,5–2,5 s) ou nenhuma; o último quadro pode voltar ao primeiro (loop). Anúncio: tela final com logotipo aprovado. | Texto, imagem aprovada, CTA do catálogo |

Regras de amarração:

- **Um só palco do gancho ao fecho.** O espectador entende a solução porque
  reconhece o desenho do gancho. Isso vale mais que cortar para cartões de texto.
- **A virada não pode ser adivinhável.** Se o espectador já sabe o fim no
  segundo 3, troque a pauta.
- **Re-gancho entre 8 e 12 s**: em geral a virada cai aí.
- **Texto na tela.** No gancho, texto e fala são a mesma frase (alinhamento).
  Depois, o texto é a legenda mais uma **segunda camada** (número, rótulo ou
  palavra-chave), nunca a transcrição da frase inteira. A narração não repete o
  que a imagem já mostra.
- **Peça curta cabe numa história curta**: com 2 a 4 cenas, uma batida pode
  ocupar uma cena inteira e duas batidas podem dividir uma cena (por exemplo,
  escalada e virada no mesmo carimbo).

## 2. Evidências que sustentam o método

Da documentação do motor (`docs/index.html#animacao-convencoes`) e do guia do kit; trate como
indicação, não como lei:

- texto no primeiro quadro em 20 de 22 Shorts e 22 de 23 Reels analisados;
- proposta nos 3 primeiros segundos e gancho até 6 s (TikTok), gancho em 2 s
  (Meta);
- cortes secos predominam, glitch não apareceu;
- cena de 3–5 s em gráficos e mapas, 0,8–4 s em explicativos; legenda troca a
  cada 0,3–1 s;
- loop perfeito em vídeos de até 7 s: +18,7% de replays; fala humana nos 3
  primeiros segundos: ~+25% de retenção aos 10 s (Emplifi);
- sinais de cansaço do estilo "pop em toda palavra".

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
  "glossary": [{ "term": "Nome", "pronunciation": "como se fala" }],
  "sources": [{ "id": "s1", "title": "Título da página", "url": "https://…", "accessedAt": "2026-12-15" }],
  "claims": [{ "id": "c1", "text": "O fato, com o número e a unidade da fonte.",
               "evidence": [{ "source": "s1", "excerpt": "trecho curto da fonte, no idioma dela" }] }],
  "scenes": [
    { "name": "Gancho — nome único da cena",
      "beat": "Gancho (conflito: …)",
      "narration": "Frase exatamente como será falada. Outra frase.",
      "visual": "O que se move e por quê; que informação nova entra.",
      "onScreenText": "Texto do gancho → texto da revelação",
      "template": "story.hook-reveal v1",
      "claims": ["c1"] }
  ]
}
```

- `name` é único (até 80 caracteres): os ajustes são pedidos por ele e o
  documento usa o mesmo nome.
- `claims` de uma cena viram afirmações `verified` da pesquisa e os parágrafos
  dessa cena ficam `factual`; cena sem `claims` vira `editorial`. Uma frase que
  afirma um fato precisa de claim com evidência: sem fonte, reescreva a frase.
- `sectionKind` (opcional) força o tipo da seção do roteiro (`hook`,
  `development`, `payoff`, `conclusion`); o padrão é pela posição.
- `glossary` só quando a pronúncia precisa de ajuda; teste, pois um glossário
  ruim piora a transcrição.

## 4. Ritmo da voz

Planeje a **2,6 a 2,8 palavras por segundo** (padrão `wordsPerSecond: 2,7`),
contando os números por extenso. É uma estimativa **conservadora**: as
narrações pt-BR reais com a voz padrão (VoxCPM2, clone) ficaram entre 2,5 e 3,5
palavras/s (peças de revisão da F5: 2,5 a 3,4; peça de prova desta Skill: ~3,5,
com frases curtas). Se a primeira narração fugir da faixa de duração que a
história pede, ajuste o texto (não a velocidade: vozes de GPU não aceitam
`speed ≠ 1`) e gere outra. Faixa útil de uma peça: **15 a 45 s** (a mediana de
Shorts é ~25 s; acima de 90 s a validação só avisa; acima de 180 s é erro).
Número de palavras ≈ 55 a 110 para 20 a 45 s.

## 5. Escrever a narração (TTS e Whisper)

1. Escreva **exatamente o que será falado**. Números, horas, siglas, moeda e
   unidades vão por extenso («cento e cinquenta milhões de quilômetros»): o
   normalizador não adivinha. A legenda mostra o que o Whisper **ouviu**, e ele
   pode escrever "8" para "oito"; isso é aceito, o que não pode é uma palavra
   trocada.
2. Frases de 5 a 12 palavras, uma ideia por frase; varie o tamanho de
   propósito (frases todas iguais são sinal de texto de IA). O gancho cabe em
   uma frase de até ~8 palavras (3 s).
3. A palavra de impacto vai **no fim da frase**, onde cai a ênfase natural e
   onde entra a palavra-chave da legenda.
4. Termine cada cena em **fim de frase**: cortar no meio de uma palavra dá
   `scene.narration.does_not_fit`.
5. Pausa curta antes da virada; o pipeline põe 150–300 ms entre frases.
6. Nomes de marca e termos estrangeiros precisam de teste de pronúncia e de
   conferência na transcrição; se saiu errado, mude a grafia do texto do TTS ou
   outra tomada (seed), não a transcrição.
7. Uma frase que **afirma um fato** cita um fato com fonte. O que for hipótese,
   consequência ou ilustração diz que é (“se… então…”, “imagine…”).

## 6. Checklist por cena (reprove a cena se alguma resposta for “não”)

| Campo | Pergunta |
|---|---|
| Nome | É único e diz o que a cena mostra? |
| Batida | Gancho, escalada, ação, solução ou fecho? |
| Narração | Exata, com números por extenso, termina em fim de frase? |
| Palavras e duração | Quantas palavras e quantos segundos? Cena de 1–6 s; acima de 6 s, há um evento novo no meio? |
| Visual | O que **se move** e por quê? Que informação nova entra? |
| Texto na tela | É a legenda mais uma segunda camada que não repete a fala? |
| Palavra-chave | Qual palavra ganha destaque, e a cor segue a fase (problema × solução) pelos tokens do kit? |
| Retenção | Que pergunta fica aberta, que contador corre, que degrau sobe? |
| Fonte | Cada número ou fato tem arquivo ou URL e data? O ilustrativo está marcado? |
| Marca | Cores e fontes só por token, contraste, logo só do arquivo aprovado? |
| Template | Qual template ou elemento do manifesto cobre a cena, com quais props? Se nenhum, o que falta (e o guia `new-template.md`)? |

Para a peça inteira: há conflito no quadro 0 (texto, imagem e voz juntos)? A
virada não é óbvia? O mesmo palco vai do gancho à solução? “Para quem eu
mandaria?” tem resposta? O fim está no auge, sem ressalva? Eu falaria assim com
alguém na minha frente?

## 7. Contra o “AI slop”

1. **Uma verdade, não um tema.** Nome de coisa, lugar, número ou frase que só
   aquele assunto tem. “Tecnologia para o seu negócio” não é pauta.
2. **Nada de dado inventado nem arredondado sem dizer.** Número entra com fonte
   (`data[]` com publicador, URL e data; nota de fonte visível quando o template
   tem; senão cite a fonte no texto da cena). Cenário ilustrativo é marcado.
3. **Nada de imagem gerada por IA.** O visual é diagrama do próprio motor,
   mídia do projeto ou foto real autorizada, só leitura.
4. **Movimento com causa.** Sem partícula, brilho girando, zoom sem motivo nem
   transição decorativa; corte seco. Cada movimento responde “o que mudou na
   história?”.
5. **Ritmo variado.** Frases e cenas de durações diferentes; acelere na escalada
   e desacelere na ação.
6. **Sem pop em toda palavra.** Uma palavra-chave por frase, sem emoji em série.
7. **Vocabulário da pessoa, não de IA.** Fora “revolucione”, “desbloqueie”, “no
   mundo de hoje”, “descubra como”, “jornada”, “solução completa”, exclamações em
   série e superlativos.
8. **Marca contida.** Ela aparece como quem resolveu, não como assunto; logo só
   do arquivo aprovado, sem efeitos.
9. **Feita para uma história.** Template novo só quando a história pede; não
   produza peças repetidas em série.
10. **Teste final**: se a peça pudesse ser de qualquer empresa trocando o logo,
    ela ainda é genérica: reescreva a verdade.
