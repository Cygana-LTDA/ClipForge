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

## Validado

- Build .NET e frontend sem avisos; lint do frontend aprovado.
- 36 testes .NET aprovados, incluindo migrations sobre schema legado, backfill/classificação de revisões, promoção atômica, validação de URL, metadados JSON, erro do yt-dlp, progresso estruturado, cancelamento e compatibilidade com o pipeline de transcrição.
- 5 testes Python aprovados, cobrindo SRT, agrupamento por palavras, pontuação e quebras de legenda.
- Migration validada primeiro numa cópia byte a byte do SQLite real e depois no
  banco de trabalho: `integrity_check` aprovado, nenhuma violação de chave
  estrangeira e contagens preservadas (3 projetos, 1 corte e 5 jobs).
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

O núcleo funcional da Fase 1 está validado pelo usuário. Para continuar, escolher entre:

1. Hardening da Fase 1: editor/revisão de legendas, visualização por cue/palavra, progresso contínuo também para transcrição/renderização e edição de cortes.
2. Iniciar Fase 2: Ollama, chunking da transcrição, candidatos estruturados, validação de timestamps e deduplicação.

Não trocar o modelo de transcrição antes de criar um benchmark comparável. Os candidatos futuros para inglês são `distil-large-v3.5` e `large-v3-turbo`, preferencialmente com aceleração AMD Vulkan/ROCm.

## Como continuar

1. Execute `scripts/setup.ps1` uma vez.
2. Execute `scripts/start.ps1`.
3. Consulte `README.md`, `ARCHITECTURE.md` e este arquivo.
4. Rode as três validações descritas no README após alterações. Se o Defender bloquear o xUnit com `0x800711C7`, registre o bloqueio e valide build/API sem desativar a proteção.
5. Preserve os dados em `data/`; eles contêm o benchmark real e a transcrição aprovada pelo usuário.
