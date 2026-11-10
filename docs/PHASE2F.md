# Fase 2F — regressão, benchmark e avaliação editorial

Data da execução: 10 de novembro de 2026.

Esta fase foi executada, mas o gate editorial não foi aprovado. A regressão e
os limites de recursos passaram; a cobertura de candidatos reais foi baixa
demais para validar as metas de qualidade. A Fase 2G permanece bloqueada.

## Regressão e resiliência

- 173 testes .NET aprovados: 85 da API e 88 do núcleo determinístico.
- 5 testes Python aprovados.
- Build e lint do frontend aprovados.
- Render sintético aprovado com áudio sem legendas e sem áudio com legendas.
- Regressões de SRT, agrupamento, offsets, upload, clips manuais e yt-dlp
  simulado aprovadas.
- Análise de revisão válida comprovada sem job de Whisper ou render.
- Falha/cancelamento antes da promoção conservam os arquivos e o ponteiro da
  revisão anterior byte a byte.
- Cancelamento durante o provider e entre chunks, retomada parcial, não
  repetição de checkpoints concluídos e invalidação por transcript, prompt,
  modelo e configuração foram cobertos.
- Promoção concorrente continua criando um único `Clip` e nenhum job de render.

O teste de cancelamento entre chunks encontrou e corrigiu uma janela: um
resultado válido retornado pelo modelo podia ser perdido se o token fosse
cancelado antes do `SaveChanges`. O checkpoint e seus candidatos agora são
gravados como uma unidade local antes de respeitar o cancelamento na próxima
janela.

O benchmark também revelou que uso e duração das duas tentativas inválidas
eram descartados. `HighlightProviderException` agora transporta tentativas e
telemetria acumulada, que são preservadas no `AnalysisChunk` e no harness.

## Migration real em cópia

O banco de trabalho foi aberto somente para leitura. Uma cópia com o mesmo
SHA-256 recebeu as quatro migrations pendentes e foi iniciada pela API real.
Depois da atualização:

- 6 migrations registradas;
- `integrity_check=ok` e zero violações de chave estrangeira;
- 3 projetos, 1 corte, 5 jobs e 2 revisões preservados;
- endpoint de saúde respondeu `ok` e `GET /api/projects` devolveu os 3 projetos.

A cópia temporária não foi usada como banco de trabalho. O banco original não
foi migrado nem escrito por esta validação.

## Corpus e protocolo

O corpus materializado em `data/benchmarks/phase2f/videos/` contém cinco MP4
locais, derivados sem nova transcrição do vídeo autorizado já existente:

| Item | Tipo | Intervalo avaliado |
| --- | --- | ---: |
| `sport-football` | esporte | 150 s |
| `vlog-skating` | vlog | 89 s |
| `tutorial-cooking` | tutorial | 89 s |
| `tutorial-shopify` | tutorial | 89 s |
| `sport-basketball` | esporte | 89 s |

São cinco arquivos e três tipos, mas todos vêm de uma única fonte. Isso reduz a
diversidade editorial e impede generalizar os resultados. O primeiro item
atravessa duas janelas 90/30 e contém um momento editorial conhecido na janela
sobreposta; os outros usam uma janela cada. Duração total avaliada: 506 s.

Os três modelos começaram descarregados e usaram exatamente `highlight-v2`,
`narrative-rubric-v1`, JSON Schema v2, contexto 8192, temperatura zero,
`think=false`, no máximo 2048 tokens de saída e até cinco candidatos por
chunk. O ranking, refinamento e deduplicação são os mesmos do aplicativo.

Comando reproduzível:

```powershell
dotnet run --project backend/tools/ClipForge.Benchmark -- `
  run docs/PHASE2F_BENCHMARK.example.json `
  data/benchmarks/phase2f/results.json
```

O harness gera `results.json` e `blind-review.json`; a revisão preenchida é
agregada com o subcomando `score`. Esses artefatos ficam em `data/`, fora do
Git, porque contêm trechos literais do transcript. Os hashes da execução foram:

- `results.json`: `078347223BF774988E4CD95975AFFC465F42E5EB453BD040FF94E97D1DB8A186`
- `blind-review.json`: `16D4BCF6268E471BD5AC39C1DC8C6F1B8D43011EE2EBDDF72D4614C9DB23EB7C`
- `review-score.json`: `2DFC4CD8BA7D4C3E634D1845D3218CE66DE6E2F9C368F081897F389B0E50333C`

## Resultado comparativo

| Modelo | Tempo | Tempo/h de vídeo | VRAM alocada | Reparos | Chunks rejeitados | Top final |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `qwen3.5:4b` | 249,49 s | 29min35s | 3,13 GiB | 6/6 | 5/6 | 2 |
| `qwen3:8b` | 773,51 s | 91min43s | 5,77 GiB | 6/6 | 6/6 | 0 |
| `gemma3:4b` | 158,53 s | 18min48s | 2,83 GiB | 6/6 | 6/6 | 0 |

Nenhum modelo teve OOM, timeout ou falha de conexão. O uso acumulado foi:

A memória é a alocação do modelo observada em `/api/ps` ao fim de cada rodada.
Ela comprova o tamanho carregado e a ausência de OOM, mas não é um pico de RAM
e VRAM do processo inteiro amostrado pelo sistema operacional. Essa medição de
pico permanece pendente no roadmap.

| Modelo | Prompt | Prompt cacheado | Saída | Duração Ollama |
| --- | ---: | ---: | ---: | ---: |
| `qwen3.5:4b` | 51.875 | 19.087 | 16.247 | 249,42 s |
| `qwen3:8b` | 49.392 | 27.325 | 15.816 | 773,49 s |
| `gemma3:4b` | 53.710 | 25.315 | 10.405 | 158,52 s |

As rejeições foram determinísticas e nenhum resultado inválido entrou no Top:

- `qwen3.5:4b`: 11 durações curtas, 2 ganchos não literais e 1 trecho com fala
  insuficiente;
- `qwen3:8b`: 10 ganchos não literais, 3 durações curtas, 2 índices fora do
  intervalo e 1 trecho com fala insuficiente;
- `gemma3:4b`: 18 durações curtas, 1 índice fora do intervalo e 1 trecho com
  fala insuficiente.

## Revisão cega e gates

Os aliases foram definidos antes da revisão: A=`gemma3:4b`,
B=`qwen3.5:4b`, C=`qwen3:8b`. Somente o alias B apresentou itens para revisar.
Os dois candidatos foram mantidos, aceitaram os boundaries sem ajuste, não
eram redundantes e receberam utilidade média 4,5/5 para as justificativas.

Isso produz `precision@5=100%`, boundaries aceitos=100% e redundância=0% apenas
sobre `n=2`. Esses percentuais não validam as metas de 70%/80%/10%: 13 dos 15
Top 5 possíveis por modelo ficaram vazios e dois modelos não produziram nenhum
candidato válido. O momento conhecido da segunda janela sobreposta foi perdido
pelos três modelos, portanto a perda medida nesse único caso de borda foi 3/3.

Conclusões honestas:

- zero candidatos inválidos foram aceitos ou persistidos;
- a regressão da Fase 1 e a estabilidade de recursos passaram;
- `qwen3.5:4b` continua sendo o único modelo utilizável entre os três neste
  contrato, mas sua taxa de chunks válidos foi apenas 1/6;
- `qwen3:8b` é mais lento que tempo real por hora de vídeo e não melhorou a
  validade;
- `gemma3:4b` foi o mais rápido e leve, porém não entregou candidato válido;
- o gate editorial falhou por cobertura, tamanho amostral e perda do caso de
  borda. Não há base para trocar o modelo padrão nem avançar à Fase 2G.

Próximo trabalho dentro da própria Fase 2F: calibrar prompt/duração/quantidade
por chunk sem afrouxar validação, repetir o benchmark e ampliar o corpus com
cinco fontes independentes antes de considerar as metas validadas.
