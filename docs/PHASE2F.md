# Fase 2F — calibração, regressão e avaliação editorial

Data da repetição calibrada: 10 de novembro de 2026.
Continuação do harness sem nova inferência: 10 de novembro de 2026.

A continuação da Fase 2F recuperou cobertura sem aceitar palavras, hooks,
evidências ou índices inventados. O gate editorial continua reprovado: a
qualidade ficou desigual entre modelos e o corpus ainda tem uma única fonte
independente. A Fase 2G permanece bloqueada.

## Causa dos 17/18 chunks rejeitados

A execução anterior pedia até cinco candidatos e tratava a resposta como uma
unidade atômica. Um único candidato curto, com hook não literal ou índice
inválido descartava também seus irmãos já verificados. A tentativa de reparo
frequentemente repetia o mesmo padrão. Duração curta foi dominante em
`qwen3.5:4b` e `gemma3:4b`; hook não literal dominou em `qwen3:8b`.

A calibração explícita fez quatro mudanças versionadas:

- `highlight-v3` inclui um guia determinístico de `start`, `minEnd` e `maxEnd`,
  exige hook copiado literalmente e orienta o modelo a omitir extras fracos;
- a janela passou de 90/30 para 120/45 segundos, mantendo mais conclusão dos
  momentos nas bordas;
- o máximo caiu de cinco para três candidatos por chunk;
- o validador preserva irmãos válidos apenas quando todos os erros restantes
  pertencem a outros candidatos. Erros de raiz/schema continuam fatais, e
  nenhum candidato com falha é retornado ou persistido.

O intervalo permitido também ficou mais estrito no limite superior: 15–75 s,
antes 15–90 s. JSON Schema v2, palavras reais, índices globais, hook literal,
evidência dentro do candidato, mínimo de palavras e densidade de fala não foram
afrouxados. Prompt, chunking e configuração continuam no fingerprint.

## Corpus e limitação de diversidade

Foram repetidos exatamente os mesmos 506 s e cinco recortes da execução
anterior:

| Item | Tipo | Intervalo avaliado |
| --- | --- | ---: |
| `sport-football` | esporte | 150 s |
| `vlog-skating` | vlog | 89 s |
| `tutorial-cooking` | tutorial | 89 s |
| `tutorial-shopify` | tutorial | 89 s |
| `sport-basketball` | esporte | 89 s |

Os cinco MP4 vêm do mesmo vídeo autorizado. A auditoria local encontrou outro
projeto com transcript, mas seu `source.mp4` tem o mesmo SHA-256 do primeiro
(`763E264C35F28559334EEF3002C47BCCC123DAB6EBE2FB792D997B10239765CC`);
o terceiro vídeo local é um timer público sem fala/transcrição. Portanto não
há segunda fonte local autorizada e editorialmente utilizável. O manifesto
agora aceita `sourceTranscript` e `independentSourceId` por item para ampliar o
corpus quando novas fontes autorizadas existirem, mas esta execução registra
honestamente uma fonte, três tipos e seis chunks por modelo.

A auditoria de continuação repetiu os hashes dos arquivos locais: os dois
projetos com transcrição por palavra continuam apontando para MP4s idênticos
(`763E264C35F28559334EEF3002C47BCCC123DAB6EBE2FB792D997B10239765CC`).
Uma consulta SQLite somente-leitura confirmou que ambos mantêm o registro de
autorização exigido na importação (`Domínio público` e `Outra`); isso registra
a declaração local, sem reclassificar ou ampliar direitos de uso.
O único outro vídeo-fonte é o timer público de cinco minutos, sem fala ou
transcrição editorial utilizável. Os cinco MP4 do corpus são recortes do
primeiro arquivo, não fontes independentes. Nenhuma nova diversidade foi
contabilizada e o benchmark de modelos não foi repetido.

## Protocolo editorial v2 preparado

O harness agora separa cobertura de momentos esperados da avaliação dos
candidatos. O manifesto `phase2f-benchmark-v2` registra intervalos absolutos,
tipo e descrição de cada momento revisado previamente. O caso já conhecido e
confirmado no corpus atual ficou explícito como
`nolan-confidence-to-miss`, de 72,06 s a 88,26 s: preparação, escalada e a fala
de que o alvo foi perdido atravessam as janelas sobrepostas e devem formar uma
unidade autossuficiente.

Para cada modelo, inclusive quando ele não produz candidato, o pacote cego
agora cria uma observação separada do momento esperado. O revisor registra
`recovered` e, somente quando recuperado, o ajuste total de boundaries. Isso
substitui no protocolo novo o antigo `edgeMomentMissed` por candidato, que não
conseguia representar corretamente um momento totalmente ausente.

Cada candidato do pacote cego v2 também exige:

- completude de 1 a 5, com âncoras para setup isolado, unidade parcial e
  unidade autossuficiente;
- indicação explícita de aplicabilidade do payoff e, quando aplicável, nota de
  1 a 5 para resolução;
- motivo categórico para toda rejeição (`incomplete`, `missing_payoff`,
  `abrupt_ending`, `context_dependency`, `weak_editorial_value`,
  `inaccurate_justification`, `redundant` ou `other`).

O agregador passa a informar aceitação e média de completude/payoff,
distribuição dos motivos de rejeição e recall/boundaries dos momentos
esperados por modelo. Revisões legadas continuam pontuáveis como schema v1;
os novos campos são obrigatórios apenas no schema v2. O JSON Schema dos
candidatos continua na versão 2, e prompt, palavras, índices, hooks,
evidências e validação factual não foram alterados.

Antes de chamar qualquer modelo, o comando abaixo valida estrutura, arquivos,
identidades independentes e cobertura do corpus:

```powershell
dotnet run --project backend/tools/ClipForge.Benchmark -- `
  validate docs/PHASE2F_BENCHMARK.example.json
```

No corpus atual ele retorna manifesto estruturalmente válido, mas gate
inapto: `1/5` fontes independentes, `3/3` tipos e `1/5` momentos esperados.
Cada nova fonte deverá trazer ao menos um momento esperado revisado; nomes de
arquivo ou recortes nunca contam como diversidade por inferência. O subcomando
`run` recusa iniciar inferência enquanto esse preflight estiver reprovado. O
score também marca as métricas como inelegíveis para o gate quando o corpus não
está pronto, a revisão não usa o protocolo v2, algum modelo tem menos de cinco
candidatos revisados ou menos de cinco observações de momentos esperados.

## Protocolo reproduzível

Os modelos `qwen3.5:4b`, `qwen3:8b` e `gemma3:4b` foram descarregados antes de
cada rodada e receberam os mesmos dados, `highlight-v3`,
`narrative-rubric-v1`, JSON Schema v2, contexto 8192, temperatura zero,
`think=false`, até 2048 tokens de saída e até três candidatos por chunk.
Refinamento, deduplicação e ranking foram os mesmos do aplicativo.

```powershell
dotnet run --project backend/tools/ClipForge.Benchmark -- `
  run docs/PHASE2F_BENCHMARK.example.json `
  data/benchmarks/phase2f-calibrated/results.json
```

O pacote cego foi preenchido sem consultar a chave de aliases e depois
agregado pelo subcomando `score`. Os artefatos detalhados permanecem ignorados
pelo Git porque contêm trechos literais do transcript. Hashes SHA-256:

- `results.json`: `94B4939CBE1661D50D02A3993F528362FF133577745CF78C2B7CEDD6F635FD63`
- `blind-review.json`: `6DAA86CC0CB4A6D74AB3AA3B952FDF5209974F2B61309402D1C86F5BF8F594B9`
- `review-score.json`: `C88C3D74C1E4293E2B22452967DEA2224364CEAF97F6D6F37A078261183DEA63`

## Cobertura, tempo e recursos

| Modelo | Tempo | Tempo/h de vídeo | Reparos | Falhas | Chunks c/ candidato | Verificados | Top |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `qwen3.5:4b` | 189,18 s | 22min26s | 6/6 | 1/6 | 5/6 | 9 | 7 |
| `qwen3:8b` | 246,19 s | 29min12s | 6/6 | 0/6 | 6/6 | 14 | 11 |
| `gemma3:4b` | 144,47 s | 17min08s | 6/6 | 5/6 | 1/6 | 1 | 1 |

Frente à execução anterior, as falhas caíram de 17/18 para 6/18 chunks. Todos
os chunks ainda precisaram de reparo. Não houve OOM, timeout nem falha de
conexão. O uso acumulado foi:

| Modelo | Prompt | Prompt cacheado | Saída | Duração Ollama |
| --- | ---: | ---: | ---: | ---: |
| `qwen3.5:4b` | 58.885 | 22.799 | 11.696 | 189,09 s |
| `qwen3:8b` | 55.786 | 31.415 | 9.978 | 246,17 s |
| `gemma3:4b` | 61.276 | 30.061 | 9.351 | 144,46 s |

Um sampler independente consultou todos os processos do Ollama e o contador
`GPU Process Memory/Dedicated Usage` do Windows a cada 750 ms:

| Modelo | Amostras | Pico working set | Pico private | Pico VRAM real | Alocação `/api/ps` |
| --- | ---: | ---: | ---: | ---: | ---: |
| `qwen3.5:4b` | 106 | 4,93 GiB | 3,58 GiB | 4,09 GiB | 3,13 GiB |
| `qwen3:8b` | 138 | 7,19 GiB | 8,96 GiB | 6,09 GiB | 5,77 GiB |
| `gemma3:4b` | 183 | 5,85 GiB | 3,88 GiB | indisponível | 2,83 GiB |

O contador de GPU retornou uma amostra inválida durante `gemma3:4b`; zero não
é tratado como pico. A RAM de processo foi medida, e a alocação final do
Ollama é registrada separadamente. O sampler foi endurecido para tolerar
falhas transitórias em execuções futuras.

## Revisão cega

A chave aberta somente após os julgamentos foi A=`qwen3.5:4b`,
B=`qwen3:8b`, C=`gemma3:4b`.

| Modelo | n | Precision@5 | Boundaries ≤2 s | Redundância | Utilidade média |
| --- | ---: | ---: | ---: | ---: | ---: |
| `qwen3.5:4b` | 7 | 71,4% | 71,4% | 0% | 3,71/5 |
| `qwen3:8b` | 11 | 45,5% | 45,5% | 9,1% | 3,09/5 |
| `gemma3:4b` | 1 | 100% | 100% | 0% | 5,00/5 |

As rejeições editoriais restantes foram principalmente setup sem payoff,
término abrupto e trechos dependentes de contexto anterior. O momento conhecido
na sobreposição do primeiro item foi recuperado apenas por `qwen3:8b`; a perda
de borda foi 2/3 modelos. O 100% do Gemma é apenas `n=1` e não valida meta.

## Regressões e decisão de gate

- 180 testes .NET aprovados: 86 da API, 89 do núcleo e 5 do protocolo de
  benchmark.
- 5 testes Python aprovados.
- build e lint do frontend aprovados.
- os testes da API incluem render sintético com/sem áudio/legendas, SRT,
  offsets, uploads, cortes manuais, yt-dlp simulado, cancelamento, retomada,
  fingerprints, promoção concorrente e ausência de Whisper/render na análise.
- zero candidatos inválidos foram aceitos ou persistidos.

O gate editorial permanece reprovado porque nenhum modelo comprovou ao mesmo
tempo cobertura suficiente, `precision@5 ≥ 70%`, boundaries `≥ 80%`,
redundância `≤ 10%` e perda de borda aceitável numa amostra diversa. O corpus
tem apenas uma fonte; `qwen3.5:4b` falhou boundaries, `qwen3:8b` falhou precisão
e boundaries, e `gemma3:4b` teve cobertura insuficiente. O modelo padrão não
muda e a Fase 2G não pode começar.

Os resultados e hashes da rodada calibrada continuam sendo os anteriores; a
continuação não os reescreveu porque não apareceu base comparável nova. A
validação do protocolo também confirmou que o pacote cego v1 anterior ainda
produz as mesmas métricas agregadas de precisão, boundaries, redundância e
utilidade.

Próximo gargalo dentro da Fase 2F: obter pelo menos quatro novas fontes locais
com autorização e transcripts por palavra, registrar ao menos um caso de borda
esperado por fonte no manifesto e só então repetir a revisão v2. Depois disso,
calibrar a seleção com base nas medidas de completude e payoff, sem relaxar a
validação factual.
