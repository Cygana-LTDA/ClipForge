# Status — 9 de novembro de 2026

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
- Defaults de chunking em 7 minutos/75 segundos de sobreposição, limites
  conjuntos de duração/tokens e fingerprint da configuração.
- `ICandidateParserValidator` com JSON Schema v1 fechado, índices obrigatórios,
  timestamps derivados, gancho literal verificável, limites de duração,
  densidade de fala e erros estruturados para reparo futuro.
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
- 50 testes atuais da API aprovados, incluindo migrations sobre schema legado,
  descoberta parcial, metadados ausentes, cancelamento, backoff, upsert,
  isolamento da pipeline, ordenação compatível com SQLite, unicidade de
  importação e todas as regressões anteriores de mídia, transcrição e yt-dlp.
- 70 testes xUnit do núcleo determinístico aprovados: fixtures atual/legada,
  hash, schema, timestamps, índices, golden de sobreposição, história entre
  janelas, budgets, boundaries, idempotência, IoU/cobertura/Jaccard, contrato
  JSON estrito, hooks, durações, densidade de fala e atomicidade. Com as 36
  regressões atuais da API, totalizando 120 testes .NET aprovados.
- 5 testes Python aprovados, cobrindo SRT, agrupamento por palavras, pontuação e quebras de legenda.
- Build e lint atuais do frontend aprovados; 5 regressões Python atuais
  aprovadas sem executar Whisper.
- Migration validada primeiro numa cópia byte a byte do SQLite real e depois no
  banco de trabalho: `integrity_check` aprovado, nenhuma violação de chave
  estrangeira e contagens preservadas (3 projetos, 1 corte e 5 jobs).
- As migrations da Fase 1.5 também foram aplicadas numa nova cópia do SQLite
  real: 4 migrations registradas, 3 projetos preservados e as tabelas
  `Creators`, `MonitoredChannels`, `DiscoveredMedia` e `DiscoveryPolls` criadas.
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
- Na validação do parser, os 70 testes do núcleo foram aceitos em artefatos
  novos. O WDAC bloqueou inicialmente o assembly inalterado da API; as 36
  regressões foram executadas pelo artefato já aprovado e passaram sem alterar
  a proteção.

## Benchmark real mais recente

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
- Sem detecção de rosto, IA de seleção, lotes ou métricas.

## Próxima tarefa recomendada

O contrato determinístico de candidatos da Fase 2A está pronto. O próximo passo
da trilha de IA é iniciar a Fase 2B com `IHighlightProvider` e o provedor local
Ollama, usando o JSON Schema v1 e os erros estruturados já definidos.
Persistência, fila e interface de candidatos continuam fora desta etapa.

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
