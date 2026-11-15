# Status — 15 de novembro de 2026

## Estado atual

P0, P1 e P2 permanecem entregues. O P3 agora possui infraestrutura completa de
avaliação, proveniência e métricas; a coorte real com 4 vídeos e 10 candidatos
está preparada, mas ainda precisa de notas
humanas. O P4 entregou o editor básico não destrutivo. O P5 entregou contratos
seguros para desempenho real, um provedor sintético local e preparação de
lotes; integrações de produção e publicação continuam aguardando definição
explícita de provedor e conta.

## Produção automática de cortes

- aprovar um candidato já cria o corte e agenda seu render assíncrono;
- cortes manuais aceitam criação unitária ou lotes de até 100 itens;
- revisões salvas, undo e redo agendam novamente a revisão atual sem promover
  um resultado obsoleto;
- cada corte recebe número sequencial, título e descrição derivados da
  transcrição quando necessário;
- o render gera ASS com entrada animada, karaoke por palavra, badge numerado e
  barra de progresso;
- saídas ficam em `Clips\{Nome do Projeto}\{Número} - {Título}.mp4`;
- o importador aceita vídeos do YouTube e VODs/clips da Twitch, mantendo a
  confirmação explícita de autorização.
- a fila tem lanes 1/1/2 para download/transcrição/render e orçamento de CPU
  que permite dois renders ou Whisper junto de um render;
- lotes persistem e enfileiram cada item individualmente, com `requestId`
  idempotente, sobreposição entre preparação/render e falhas parciais;
- MP4 só é promovido após validação de duração, decodificação, 1080×1920/60,
  H.264/AAC e do ASS/style solicitado;
- áudio Whisper PCM mono/16 kHz é reutilizado por SHA-256 da fonte.

## Entregue no P3

- `clipforge.candidate-import` v2 exige Skill e rubrica versionadas; v1 continua
  aceita como `unreported-v1`;
- a Skill atual é 1.2.0 com rubrica 1.0.0; ela faz cobertura cronológica em
  blocos e consolidação global, e a 1.0.0 permanece arquivada;
- cada revisão gera `CandidateReviewEvent` append-only com estado e boundaries
  anteriores e novos;
- avaliações humanas usam contrato 1, coorte, avaliador, quatro notas de 1 a 5,
  redundância, motivos fechados e observações;
- relatórios calculam decisão, completude, gancho, payoff, bordas, redundância e
  deslocamentos, por versão da Skill;
- comparações pareadas exigem revisões de transcrição compartilhadas e amostras
  pequenas recebem aviso;
- a interface coleta avaliações sem preencher notas automaticamente.
- a amostra `p3-pilot-v1` foi preparada no banco real com 4 vídeos, 10
  candidatos e todas as avaliações humanas pendentes.

## Entregue no P4

- `EditRevision` imutável e encadeada, com ponteiro atual em `Clip`;
- timeline com playhead, waveform local, zoom e região ajustável;
- edição de início/fim e cues de legenda sem alterar a transcrição Whisper;
- crop normalizado, escala, posição, volume e fades;
- preview e FFmpeg derivados do mesmo `clipforge.edit-document` v1;
- undo/redo persistente por troca de revisão;
- jobs fixam `EditRevisionId` e não promovem saída obsoleta se a edição mudar.

## Entregue no P5 sem integração externa

- `clipforge.performance-import` v1 fechado, atômico e idempotente;
- `sandbox-test` gera métricas sintéticas determinísticas e idempotentes somente
  após confirmação explícita, sem credenciais, rede ou publicação;
- métricas reais são vinculadas a `Clip` e, quando disponível, ao candidato e à
  versão da Skill que o originou;
- referências de conta e autorização são obrigatórias em cada lote;
- projetos elegíveis são sugeridos e até 20 pacotes podem ser preparados em ZIP
  somente após aprovação humana explícita;
- nenhuma chamada GPT, download, publicação ou aprendizado automático foi
  introduzido;
- conectores de produção, visão computacional e publicação ficaram documentados
  como gates dependentes de decisão do usuário.

## Intercâmbio e compatibilidade preservados

- `clipforge.analysis-package` v1 mantém projeto, revisão, SHA-256, contexto,
  limites e palavras indexadas;
- candidatos externos continuam sem timestamps e passam por validação,
  mapeamento temporal, refinamento e deduplicação locais;
- `AnalysisRun`, chunks, tentativas, candidatos, jobs legados e migrations
  históricas continuam auditáveis;
- jobs `analyze` antigos pendentes são cancelados no startup sem inferência nem
  exclusão;
- upload, YouTube/Twitch via yt-dlp, descoberta, faster-whisper, criação em
  lote, preview, ASS/SRT, FFmpeg e download continuam disponíveis.

## Migrations aditivas

- `AddEditorialQualityEvaluation` cria eventos de revisão e avaliações humanas;
- `AddNonDestructiveEditRevisions` cria revisões de edição e fixa a revisão no
  job de render;
- `AddClipPerformanceObservations` cria lotes e observações de desempenho.
- `AddAutomaticClipProductionMetadata` adiciona número sequencial e descrição,
  preenchendo a sequência dos cortes históricos antes do índice único.
- `AddResourceAwarePipeline` adiciona idempotência de produção e telemetria de
  etapas sem remover colunas existentes.

Nenhuma migration apaga ou reescreve dados históricos.

## Validação

- solução .NET compilada sem avisos;
- 105 testes da API aprovados, incluindo as treze migrations, política de
  recursos, cache/invalidação, pipeline idempotente, render FFmpeg/ASS, Twitch,
  desempenho e o provedor sandbox;
- 96 testes do núcleo aprovados, incluindo contratos v1/v2, Skill e performance;
- 7 testes Python de SRT e agrupamento por palavras aprovados;
- build e lint do frontend aprovados;
- smoke test no banco real criou 1 observação `sandbox-test` e a repetição
  retornou o mesmo lote sem duplicação;
- render sintético validou 1080×1920/60 fps, H.264, áudio, crop/layout, fades,
  decodificação e caption style;
- startup em banco temporário aplicou as treze migrations e respondeu health;
- faster-whisper, FFmpeg e yt-dlp continuam fora das superfícies editoriais
  externas.

## Dependências humanas e externas

- assistir e avaliar os 10 candidatos já preparados na coorte `p3-pilot-v1`
  para fechar o conjunto humano e decidir qualquer mudança de rubrica;
- informar provedor/conta/formato de métricas se o `sandbox-test` ou a
  importação manual forem substituídos por conector de produção;
- informar plataforma, conta e política de aprovação antes de qualquer fluxo de
  publicação;
- detecção de cenas/rostos permanece apenas candidata a sinal auxiliar.

Whisper, palavras e mídia original continuam sendo fontes locais imutáveis.
Arquivos externos nunca alteram a transcrição nem fornecem timestamps de corte.
