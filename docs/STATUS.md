# Status — 11 de novembro de 2026

## Implementado

- Fluxo completo importar → transcrever → selecionar → renderizar → visualizar → baixar.
- API local com todos os endpoints principais da Fase 1.
- SQLite para projetos, cortes e jobs.
- Migrations EF Core compatíveis com o SQLite legado e `TranscriptRevision`
  imutável com hash, fingerprint, modelo/configuração e revisão atual.
- Retranscrição atômica em diretório novo; falha ou cancelamento preserva a
  revisão anterior.
- Backfill dos projetos existentes sem Whisper e classificação explícita de
  transcripts legados sem timestamps por palavra.
- Biblioteca pura `ClipForge.Core` para leitura/validação de revisões,
  chunking com sobreposição e índices globais, mapeamento palavra → timestamp,
  refinamento determinístico/idempotente e deduplicação temporal/textual.
- Defaults de chunking recalibrados para 120 segundos/45 segundos de
  sobreposição, candidatos de 15–75 s, limites conjuntos de duração/tokens e
  fingerprint da configuração.
- `ICandidateParserValidator` com JSON Schema v2 fechado, índices obrigatórios,
  timestamps derivados, gancho verificável, receitas/elementos narrativos,
  evidências materializadas de intervalos de palavras, limites de duração,
  densidade de fala e erros estruturados para reparo.
- Provedor local Ollama desacoplado por `IHighlightProvider`, health check,
  saída estruturada, timeout/cancelamento, uma tentativa de reparo e telemetria.
- Harness editorial `highlight-v3`/`narrative-rubric-v1`, com guia de
  boundaries, rejeição explícita e zero candidatos permitido, sem pesos ou
  ranking antecipados da Fase 2D.
- Fase 2C concluída: `AnalysisRun`, `AnalysisChunk` e `ClipCandidate`
  persistidos, migration própria, fingerprint completo, checkpoints
  idempotentes e endpoints de criação/consulta.
- Harness da Fase 2B persistido integralmente por candidato: receita, estados
  narrativos, evidências materializadas, sete notas e sinais objetivos; tokens,
  durações, tentativas e erros sanitizados ficam por chunk.
- Job de análise integrado ao consumidor único, com cancelamento no request do
  Ollama, retomada somente de chunks pendentes, isolamento de falha inválida e
  nenhuma renderização automática.
- Fase 2D concluída: `IRankingPolicy` puro e substituível, rubricas/receitas
  versionadas para seis tipos de conteúdo, sugestão automática substituível por
  seleção manual, nota absoluta explicável, rejeição editorial e Top N
  determinístico após deduplicação.
- Sinais objetivos locais de duração, cobertura/densidade, confiança, pausas e
  repetição; `IAudioSignalAnalyzer` opcional com envelope RMS mono 8 kHz
  cacheado por vídeo, normalização por percentis e reponderação em falhas.
- Política, rubricas, receitas, pesos, limiares e sinais objetivos incluídos no
  fingerprint; candidatos preservam componentes, explicação, estado e posição
  sem promoção automática para `Clip`.
- Fase 2E concluída: área React de candidatos com tipo de conteúdo, histórico,
  ranking/componentes/evidências, descartes, staleness, preview no vídeo
  original, aprovação, rejeição e ajuste temporal ancorado em palavras.
- Promoção explícita e idempotente cria exatamente um `Clip` `draft`, bloqueia
  revisões antigas e mantém renderização, SRT e download como ações posteriores
  do fluxo existente; o formulário manual continua independente do Ollama.
- Harness reproduzível da Fase 2F compara modelos no mesmo corpus, preserva
  telemetria também em respostas inválidas, gera pacote cego e agrega métricas
  editoriais sem guardar respostas brutas no repositório.
- Protocolo editorial `phase2f-benchmark-v2` com preflight de diversidade,
  tipos e momentos esperados; o pacote cego mede recall de cada momento mesmo
  sem candidatos e exige completude, payoff e motivo de rejeição por candidato.
  Por padrão o comando `run` não inicia inferência enquanto o corpus não for
  comparável; uma exceção exploratória explícita continua inelegível para o
  gate automático.
- Scorer v2 agrega aceitação/média de completude e payoff, motivos de rejeição
  e recall/boundaries dos momentos esperados, mantendo leitura do pacote v1.
- Candidatos são isolados após o reparo: apenas irmãos integralmente validados
  sobrevivem; erros de raiz/schema e qualquer item inválido continuam fatais
  para o conteúdo afetado.
- Checkpoint de chunk validado agora é confirmado antes de respeitar um
  cancelamento tardio, evitando repetir uma chamada de modelo já concluída.
- O benchmark grava checkpoint completo após cada modelo e usa o timeout
  versionado do provider, sem o limite implícito de 100 s do `HttpClient`.
- O contrato compartilhado de timestamps tolera jitter regressivo de até 50 ms
  tanto na inspeção da API quanto na leitura do núcleo; regressões maiores
  continuam rejeitadas.
- Fila persistente com um trabalho pesado por vez e recuperação de jobs interrompidos.
- faster-whisper `small.en/cpu/int8`, JSON e SRT.
- Timestamps e confiança por palavra; retranscrição de projetos existentes.
- Perfil CPU otimizado para Ryzen 5 7600X: 10 threads, lote 8 e idioma inglês.
- FFmpeg 1080×1920 H.264/AAC, fundo desfocado, áudio preservado e legendas gravadas.
- Interface React responsiva e mensagens de erro/status.
- Registro obrigatório de confirmação de autorização.
- Scripts de setup e inicialização.
- Importação do YouTube via yt-dlp com consulta prévia de metadados, seleção de qualidade, MP4, deduplicação, progresso contínuo e cancelamento.
- Diagnóstico de yt-dlp, FFmpeg, ffprobe, Deno e Node na API/interface.
- Fase 1.5 concluída: criadores e canais monitorados, descoberta sem download,
  Atom/RSS entre reconciliações limitadas do yt-dlp, auditoria, backoff e
  recuperação do agendamento após reinício.
- Aprovação manual de descobertas integrada ao mesmo coordenador, `JobQueue` e
  downloader da importação por URL, com unicidade por ID externo e reserva
  mínima de 5 GB de espaço livre.
- Área de monitoramento no React com canais, filtros, prioridade editorial,
  aprovar/ignorar/tentar novamente, progresso e cancelamento do download.

## Validado

- Build .NET e frontend sem avisos; lint do frontend aprovado.
- Build atual da solução, incluindo `ClipForge.Core`, aprovado sem avisos.
- 89 testes atuais da API aprovados, incluindo jitter pequeno de timestamps,
  isolamento de irmãos inválidos,
  revisão e promoção concorrente,
  o provedor Ollama simulado,
  migrations sobre schema legado,
  descoberta parcial, metadados ausentes, cancelamento, backoff, upsert,
  isolamento da pipeline, ordenação compatível com SQLite, unicidade de
  importação e todas as regressões anteriores de mídia, transcrição e yt-dlp.
- 89 testes xUnit do núcleo determinístico aprovados: fixtures atual/legada,
  hash, schema, timestamps, índices, golden de sobreposição, história entre
  janelas, budgets, boundaries, idempotência, IoU/cobertura/Jaccard, contrato
  JSON estrito, hooks, evidências, receitas, durações, densidade de fala,
  ranking das seis rubricas, critérios não aplicáveis, rejeição, reponderação e
  isolamento seguro de candidatos. Com os 89 testes da API, totalizam 178
  testes .NET aprovados.
- 6 testes xUnit adicionais do protocolo de benchmark aprovados: readiness
  honesta de corpus pequeno, identidade de fonte obrigatória, intervalo de
  momento esperado, completude/payoff/rejeições, recall, timeout delegado ao
  provider e compatibilidade v1. O total atual é 184 testes .NET.
- 5 testes Python aprovados, cobrindo SRT, agrupamento por palavras, pontuação e quebras de legenda.
- Build e lint atuais do frontend aprovados; 5 regressões Python atuais
  aprovadas sem executar Whisper.
- Migration validada primeiro numa cópia byte a byte do SQLite real e depois no
  banco de trabalho: `integrity_check` aprovado, nenhuma violação de chave
  estrangeira e contagens preservadas (3 projetos, 1 corte e 5 jobs).
- As migrations da Fase 1.5 também foram aplicadas numa nova cópia do SQLite
  real: 4 migrations registradas, 3 projetos preservados e as tabelas
  `Creators`, `MonitoredChannels`, `DiscoveredMedia` e `DiscoveryPolls` criadas.
- A migration da Fase 2C foi reaplicada numa cópia atual do SQLite real: 5
  migrations registradas, 3 projetos, 1 corte, 5 jobs e 2 revisões preservados,
  com `AnalysisRuns`, `AnalysisChunks` e `ClipCandidates` criadas.
- A migration `AddEditorialRanking` foi aplicada numa nova cópia do SQLite
  real: 6 migrations, `integrity_check` aprovado, nenhuma violação de chave
  estrangeira e 3 projetos, 1 corte, 5 jobs e 2 revisões preservados.
- Backfill real criou 2 revisões sem Whisper: uma compatível com 3.498 palavras
  e uma legada explicitamente incompatível com 0 palavras.
- Teste real solicitado com `https://www.youtube.com/watch?v=qgnDbQ1aM54`:
  - metadados: `5 Minute Timer`, 309 segundos, qualidades até 1080p;
  - download selecionado em 360p: 5.438.280 bytes, 640×360, H.264/AAC, MP4;
  - endpoint de vídeo respondeu HTTP 206 com range;
  - segundo download bloqueado com HTTP 409;
  - job de transcrição foi criado para o projeto baixado e o cancelamento real terminou em `cancelled`.
- Teste ponta a ponta pela API com vídeo e voz sintéticos:
  - importação e ffprobe;
  - download/cache do modelo (~464 MB);
  - transcrição em CPU;
  - render com legendas;
  - resultado de 1080×1920, H.264, AAC, yuv420p, 5 segundos;
  - inspeção visual de frame exportado.
- Teste real de 30 segundos do vídeo importado: 81 palavras sincronizadas em 5,93 segundos com `small`; o `small.en` processou a inferência em 2,69 segundos após o download inicial.
- O Defender bloqueou um novo artefato de execução da API com `0x800711C7`; a API ponta a ponta foi iniciada com o assembly já aprovado produzido pela execução dos testes, sem desativar a proteção.
- Na validação do núcleo, tentativas iniciais voltaram a encontrar o bloqueio
  `0x800711C7`. Sem criar exceção nem desativar proteção, a execução final em um
  diretório novo de artefatos foi aceita pelo WDAC e aprovou os 33 testes novos
  e as 36 regressões existentes.
- Teste integrado real do Ollama aprovado com `qwen3.5:4b`: um candidato válido
  na primeira tentativa, 3.877 tokens de prompt, 400 de saída e 44,9 s. O
  `ollama ps` confirmou contexto 8192 e execução `100% GPU` na RX 9060 XT.
- Regressão da Fase 2F aprovada: análise sem Whisper/render, preservação byte a
  byte da revisão anterior, cancelamento durante e entre chunks, retomada sem
  repetir checkpoints, invalidação de fingerprints, render com/sem
  áudio/legendas e ausência de promoção/render automáticos.
- Migration atual ensaiada numa cópia byte a byte do banco real: 6 migrations,
  `integrity_check` aprovado, zero violações de FK e 3 projetos, 1 corte, 5 jobs
  e 2 revisões preservados; a API retornou os três projetos após o upgrade.
- Benchmark calibrado executado nos mesmos 506 s e seis chunks por modelo:
  `qwen3.5:4b` 189,18 s/7 Top, `qwen3:8b` 246,19 s/11 Top e `gemma3:4b`
  144,47 s/1 Top. Não houve OOM, timeout ou falha de conexão.
- Revisão cega: `qwen3.5:4b` 71,4% de precisão e boundaries (`n=7`),
  `qwen3:8b` 45,5%/45,5% (`n=11`) e `gemma3:4b` 100%/100% (`n=1`).
  A fonte única e a desigualdade de qualidade impedem validar as metas.
- Auditoria de continuação: os dois projetos com transcript por palavra têm o
  mesmo SHA-256 de vídeo; o terceiro vídeo é um timer sem fala. O benchmark não
  foi repetido. O preflight v2 registrou `1/5` fontes independentes, `3/3`
  tipos e `1/5` momentos esperados, mantendo o gate reprovado.

## Benchmark real mais recente

### Seleção editorial — Fase 2F

- Corpus exploratório: oito itens, quatro tipos, quatro fontes independentes,
  751,202 s e quatro momentos esperados.
- Somente o modelo mais promissor anterior foi repetido: `qwen3.5:4b`.
- Execução: 2.018,813 s (33min39s), 9 chunks, 8 reparos, 1 falha,
  16 candidatos verificados e 14 Top.
- Revisão cega: precisão 71,4%, boundaries 71,4%, redundância 0%, completude
  64,3%, payoff 42,9% e utilidade 3,29/5.
- Nenhum dos quatro momentos esperados foi recuperado como unidade completa.
- Resultado: regressão e recursos aprovados; gate editorial reprovado por
  qualidade. Veja
  `docs/PHASE2F.md` e `docs/PHASE2F_RESULTS.json`.

### Transcrição

- Projeto: `407a3c6a-020a-41e3-8fea-ec6ff0f93684` (`MrBeast Teste 1`).
- Vídeo: 1.347,338 s (22min27s), H.264/AAC, 640×360.
- Execução anterior, `small` sem lote/timestamps por palavra: 5min44s.
- Execução atual, `small.en`, 10 threads e lote 8: 2min12s.
- Ganho medido: 2,6×; aproximadamente 10× mais rápido que o tempo real.
- Resultado: 3.498 palavras, 155 abaixo de 50% de confiança e 32 abaixo de 25%.
- SRT: 540 cues, duração máxima de 4,6 s, nenhum cue acima de 5 s ou iniciado por pontuação anexada.
- JSON atual: `data/projects/407a3c6a020a41e38feaec6ff0f93684/transcript/transcript.json`.

## Avaliação de qualidade

- O texto comum ficou bom e é suficiente para localizar/criar cortes.
- Melhorias observadas: `Feeding Britain`, `proof on the screen` e `beat a pro` passaram a ser reconhecidos corretamente.
- Erros restantes concentram-se em nomes próprios: `Erling Hall/Holland` por Erling Haaland, `Alyssa Liu` por Alysa Liu, variações de CarryMinati e `Somomo` por Simone Biles.
- Contexto/hotwords foi discutido e considerado útil, mas não é necessário para continuar agora.

## Limitações e pendências

- O frontend ainda não corrige a transcrição nem edita/deleta projetos e cortes.
- O frontend apresenta os 36 segmentos grandes do pipeline em lote; as 3.498 palavras estão no JSON, mas ainda não há visualização por cue/palavra.
- Transcrição e renderização ainda usam percentual por etapa; download usa bytes/velocidade/ETA contínuos.
- O endpoint de cancelamento funciona para todos os jobs, mas a interface o expõe somente durante downloads.
- A recuperação recomeça o job de modo seguro; não retoma o processo no ponto exato.
- A prévia de MOV/MKV depende dos codecs aceitos pelo navegador.
- Sem detecção de rosto, sinais visuais ou métricas de redes sociais.
- A base agora contém quatro fontes independentes e revisão v2 real. O gargalo
  principal passou a ser editorial: momentos longos são encurtados ou
  fragmentados, mesmo quando os candidatos isolados parecem aproveitáveis.

## Próxima tarefa recomendada

A Fase 2F foi repetida, mas não aprovada editorialmente. O próximo passo
continua dentro da 2F: ajustar seleção/refinamento para preservar o encerramento
e evitar fragmentar histórias entre candidatos, depois repetir os quatro
momentos atuais. Uma quinta fonte melhora a confiança, mas não resolve o 0% de
recall observado. A Fase 2G permanece bloqueada.

O hardening independente da Fase 1 continua disponível: editor/revisão de
legendas, visualização por cue/palavra, progresso contínuo para
transcrição/renderização e edição de cortes.

Não trocar o modelo de transcrição antes de criar um benchmark comparável. Os candidatos futuros para inglês são `distil-large-v3.5` e `large-v3-turbo`, preferencialmente com aceleração AMD Vulkan/ROCm.

## Como continuar

1. Execute `scripts/setup.ps1` uma vez.
2. Execute `scripts/start.ps1`.
3. Consulte `README.md`, `ARCHITECTURE.md` e este arquivo.
4. Rode as três validações descritas no README após alterações. Se o Defender bloquear o xUnit com `0x800711C7`, registre o bloqueio e valide build/API sem desativar a proteção.
5. Preserve os dados em `data/`; eles contêm o benchmark real e a transcrição aprovada pelo usuário.
