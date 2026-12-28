# Template DataSound ("If X Had Sound")

Conteúdo:

- [Dois templates, o mesmo desenho](#dois-templates-o-mesmo-desenho)
- [O que cada métrica faz](#o-que-cada-métrica-faz)
- [Zonas (`layout`)](#zonas-layout)
- [Passo a passo](#passo-a-passo)
- [Exemplo](#exemplo)
- [Conferir quadros](#conferir-quadros)
- [Sonify (opcional, documento v2)](#sonify-opcional-documento-v2)

Como um agente monta um documento DataSound. Formato medido nos vídeos de
referência (`docs/index.html#animacao-catalogo`): 24–25 s, 5 a 7 métricas de
~3,3–4 s cada (de 2 a 6 s), sem intro, corte seco entre métricas, fundo
preto. Elementos usados por dentro: `elements-data.md`. Contrato do
documento: `document-contract.md` e `docs/index.html#animacao-documento`.

## Dois templates, o mesmo desenho

| Template | Quando usar | Duração |
|---|---|---|
| `data-sound.sequence` v4 | Vídeo inteiro numa cena, tempo fixo por métrica. É a estrutura `perItem` do §8.4. | `perItem` sobre `metrics`: n × 60 a n × 180 quadros. A cena é dividida igualmente (métrica k em `[⌊k·D/n⌋, ⌊(k+1)·D/n⌋)`). |
| `data-sound.metric` v4 | Uma cena por métrica, quando cada métrica precisa seguir a narração (`timing` por índices de palavras) ou ter duração própria. | `range` 60–180 quadros por cena. |

**Versões.** Use a **v4**: a v3 com `safe` inteiro dentro da área conservadora, o título sem palavra sozinha na segunda linha e
`baby-neutral` entre os ícones. A v3 é a v2 com `surface`, o fundo do kit da marca. Sem ela vale `dark`, com os quadros da v2; em outro
fundo, número, eixo, pílula e fonte usam a tinta dele, e a métrica sem `color` sai no destaque da marca. As cores `data.*`
foram feitas para o escuro. A v2 é igual à v1 em props, duração e desenho, só o `layout` padrão é `safe`. A v1 continua no catálogo com `reference` como
padrão, para as revisões salvas renderizarem como antes; uma v1 com
`"layout": "safe"` desenha os mesmos quadros que a v2 sem `layout`.

Os dois usam o mesmo componente de métrica: uma métrica com as mesmas props e
o mesmo quadro local sai idêntica nos dois (teste "the sequence and one scene
per metric draw the same frames"). No `data-sound.metric`, a paginação vem de
`page` e `pageCount` (o template não enxerga as outras cenas); no
`sequence`, é automática.

## O que cada métrica faz

1. Corte seco: cor nova, ícone fantasma novo, gráfico zerado, contadores
   recomeçando.
2. A linha se desenha da esquerda para a direita com tempo linear em x,
   puxada por um ponto branco brilhante.
3. O eixo Y é fixo na métrica inteira (`yScale: "fixed"`, padrão): a linha
   começa na altura real do primeiro valor, sobe e desce com o dado e só
   chega ao topo no pico da série; a escala (o máximo) aparece no canto
   superior esquerdo do gráfico e não muda. `yScale: "rescale"` volta ao
   visual das referências: o topo acompanha o pico visível, então a cabeça
   fica presa no topo enquanto a série bate recordes (para quem quiser o
   formato exato dos vídeos; fica estranho como leitura de gráfico).
4. O ano e o valor seguem a cabeça da linha.
5. A linha chega à borda direita 4 quadros antes do fim da métrica; então
   corta para a próxima.

No quadro 0 já há pílula, título, ano, valor e fonte (gancho com texto no
primeiro quadro).

## Zonas (`layout`)

| Zona | `reference` (§8.4; padrão da v1) | `safe` (padrão da v2) |
|---|---|---|
| Pílula branca, texto preto, 65% da largura | y 192 (10%) | 192 |
| Título da métrica, caixa alta na cor | 346 (18%) | 330 |
| Paginação | 422 (22%) | 400 |
| Gráfico (ícone fantasma centrado, 30% da largura) | 518–1478 (27–77%) | 462–1262 |
| Marcas de ano | 1488 (~77%) | 1270 |
| Ano, na cor da métrica | 1632 (85%) | 1344 |
| Valor, branco bold | 1692 (88%) | 1410 |
| Fonte, letra miúda (até 2 linhas) | topo 1762 (92–95%) | topo 1494 |

**Decidido em 15/12/2026:** em `reference`, ano, valor e fonte ficam abaixo de
y 1580, dentro da margem mínima de base (340 px) que o lint de área segura
bloqueia (§6.10): a entrega fica bloqueada. Por isso a v2 usa `safe` por padrão
(todo texto acima de 1580, gráfico mais baixo). `reference` continua como opção
para prévias que imitam a referência, sabendo que não passa no lint de entrega.

**Na tela deitada** (v3 em diante): título, valor e ano à esquerda, gráfico à direita e fonte embaixo. `safe` termina acima da
faixa da legenda; `reference` é para vídeo sem legenda e desce o gráfico até a fonte. A unidade vai embaixo do número,
menos `%`.

## Passo a passo

1. **Séries com fonte.** Para cada métrica, uma série em `data[]`: `id`
   (slug), `label` (vira o título se a métrica não tiver `title`), `unit`
   (descritiva), `curve` (`linear` ou `step`), `points` `[[ano, valor], …]`
   com x estritamente crescente (2 a 2000 pontos) e `source` com `publisher`,
   `url`, `accessedAt` (AAAA-MM-DD) e `title` opcional. Dado real precisa de
   fonte verificável e da revisão do usuário; nunca invente número. O rodapé
   mostra "Source: publisher — title".
2. **Quantidade e duração.** 5 a 7 métricas; 24–25 s no total. Com o
   `sequence`, `durationFrames` = soma desejada (6 × 120 = 720 = 24 s;
   7 × 107 ≈ 750 = 25 s). Com cenas por métrica, 100–120 quadros cada, ou
   o intervalo de palavras da narração.
3. **Cores.** Uma cor saturada diferente por métrica, na ordem que quiser:
   `data.cyan`, `data.pink`, `data.purple`, `data.orange`, `data.green`,
   `data.red`. Não repita cor em métricas seguidas.
4. **Ícones.** Um ícone fantasma por métrica, coerente com o tema (`people`
   para população, `heart` para saúde, `car`, `plane`, `factory`, `phone`,
   `tree`, `globe`, `coin`, `drop`, `wheat`, `ship`, `skull`, `baby`, `book`,
   `house`, `lightning`, `flame`, `chart`, `person`) ou `none`. `ghostTint`
   `metric` (padrão) ou `gray`.
5. **Valor.** `notation` `compact` (157M, 8.1B) ou `plain` (3,530); `decimals`
   `auto` ou fixo (`"1"` para "29.0 YEARS"); `unit` ("YEARS", "km²", "%",
   "km/h"; em caixa alta quando for palavra, como nas referências); `prefix`
   ("$"). Ano e números seguem `lang` (`en`: 1,234.5 e K/M/B; `pt-BR`:
   1.234,5 e mil/mi/bi).
6. **Variantes.** `fill: true` para a área translúcida; `curve: "step"` (ou
   série com `curve: "step"`) para recordes que só mudam em saltos.
7. **Cabeçalho e escala.** `pillText` (padrão "If History Had Sound", até 32
   caracteres), `pillIcon` `sound` ou `none`. `yScale` `fixed` (padrão) ou
   `rescale` (veja "O que cada métrica faz", item 3). Ficam iguais na cena
   inteira (no `sequence`, valem para todas as métricas).
8. **Validar.** O documento passa no validador TypeScript (Studio) e no C#
   (API). Erros típicos: `props.data_ref.not_found` (série inexistente),
   `props.enum.invalid` (ícone ou cor fora da lista), `duration_rule.violation`
   (métricas demais para a duração, ou de menos).

## Exemplo

`animation/examples/data-sound-demo.json`: 6 métricas, 720 quadros (24 s),
com dados **PLACEHOLDER** (marcados no `label` e na `source`; não são dados
reais e não podem ir para publicação). Resumo do formato:

```json
{
  "contract": "clipforge.animation-document", "version": 2,
  "width": 1080, "height": 1920, "fps": 30, "brand": "pixel",
  "data": [
    { "id": "population", "label": "World population", "unit": "people", "curve": "linear",
      "points": [[1800, 980000000], [1900, 1650000000], [2025, 8200000000]],
      "source": { "publisher": "…", "title": "…", "url": "https://…", "accessedAt": "2026-12-10" } }
  ],
  "scenes": [
    { "id": "d5000000-0000-4000-8000-000000000001", "name": "DataSound", "kind": "template",
      "template": { "id": "data-sound.sequence", "version": 3 },
      "timing": { "durationFrames": 720 },
      "props": {
        "pillText": "If History Had Sound", "lang": "en",
        "metrics": [
          { "dataRef": "population", "color": "data.cyan", "icon": "people" },
          { "dataRef": "life-expectancy", "color": "data.pink", "icon": "heart", "notation": "plain", "decimals": "1", "unit": "YEARS" },
          { "dataRef": "speed-record", "color": "data.purple", "icon": "plane", "curve": "step", "notation": "plain", "decimals": "0", "unit": "km/h" }
        ]
      } }
  ]
}
```

A mesma métrica como cena própria:

```json
{ "kind": "template", "template": { "id": "data-sound.metric", "version": 4 },
  "timing": { "wordStart": 0, "wordEnd": 11 },
  "props": { "dataRef": "population", "color": "data.cyan", "icon": "people", "page": 1, "pageCount": 6 } }
```

## Conferir quadros

- Estrutura e pureza: `npm test` (`tests/data-sound.test.ts`).
- Pixels: `npm run test:golden` renderiza quadros do demo no
  chrome-headless-shell (modo software), confere que o mesmo quadro sai igual
  em ordens de seek diferentes e compara com
  `tests/golden/data-sound.hashes.json` quando o ambiente é o mesmo. A suíte
  `data-sound-v1` renderiza o mesmo demo na v1 (layout `reference`) contra
  `data-sound-v1.hashes.json`, os hashes da F2: prova que a v1 não mudou.
  `node tests/golden/run.ts --suite data-sound --out <pasta> --frames 0,60,119`
  grava PNGs para olhar (`--out`, `--frames`, `--doc` e `--update` exigem
  `--suite`; sem ela o comando confere todas as suítes). Sem navegador instalado, o teste é pulado.
  O harness pega o lock de render pesado
  (`%USERPROFILE%\.cache\clipforge\animation-f0\heavy-measure.lock`, dono em
  `CLIPFORGE_LOCK_OWNER`) só enquanto o navegador está aberto.
- Ouvir: com `audio.sonify` (documento v2), cada métrica soa um tom que segue
  a cabeça da linha e recomeça no corte. O demo
  `animation/examples/data-sound-demo-sonify.json` é o mesmo documento com
  Sonify ligado; renderize um `draft` e ouça.

## Sonify (opcional, documento v2)

```json
"version": 2,
"audio": { "sonify": { "enabled": true, "waveform": "triangle" } }
```

- O nível de cada quadro vem da mesma conta do gráfico (cabeça da linha,
  pausa de 4 quadros no fim, degraus com antecipação). Com `scale: "series"`
  (padrão), o tom sobe e desce com o valor, que é a altura desenhada no
  gráfico `yScale: "fixed"` (padrão): `series` ≡ gráfico fixo. `scale:
  "screen"` segue a altura desenhada no gráfico `rescale`, que fica no topo
  enquanto a série só sobe.
- Na sequência, cada fatia da métrica é um trecho próprio; o corte reinicia o
  tom com fade curto, sem clique.
- Faixa padrão 220–880 Hz (duas oitavas). Parâmetros, música e mix em
  [`audio.md`](audio.md).
