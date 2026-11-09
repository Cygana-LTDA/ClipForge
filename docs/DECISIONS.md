# Decisões técnicas

## ADR-001 — ASP.NET coordena processos locais

O backend mantém banco, arquivos e jobs; Python fica restrito à IA e FFmpeg à mídia. Isso reduz duplicação e permite substituir modelos sem alterar os contratos HTTP.

## ADR-002 — Processos com contratos por arquivo

Para o MVP, Python é iniciado como processo local e produz JSON/SRT. É simples de depurar no Windows e não exige servidor Python persistente.

## ADR-003 — CPU como padrão

Whisper usa `small.en`, `cpu`, `int8`, pois o conteúdo-alvo atual é inglês. Não presumimos CUDA/ROCm na GPU AMD. Aceleração Vulkan/ROCm e modelos `distil-large-v3.5`/`large-v3-turbo` permanecem candidatos futuros, após benchmark no hardware real.

## ADR-004 — SQLite com EnsureCreated no MVP

O esquema inicial usou `EnsureCreated`. Esta decisão foi substituída pela ADR-012 antes da Fase 2.

## ADR-005 — Imagem completa com fundo desfocado

Sem visão computacional, cortar o centro pode remover pessoas ou texto. O MVP preserva o quadro inteiro e preenche 9:16 com fundo desfocado.

## ADR-006 — Pin de PyAV abaixo da versão 19

`faster-whisper 1.2.1` usa o argumento `metadata_errors`, removido pelo PyAV 19. `av>=11,<19` fica fixado até uma versão publicada do faster-whisper incorporar a compatibilidade.

## ADR-007 — Sem fontes ou serviços web no frontend

O frontend usa fontes do Windows e assets locais para continuar funcional sem internet.

## ADR-008 — Timestamps por palavra e CPU em lote

O worker usa `word_timestamps`, idioma inglês fixo, 10 das 12 threads lógicas e lote 8 no Ryzen 5 7600X. As palavras guardam início, fim e confiança. As legendas são reconstruídas em grupos de até 38 caracteres/5 segundos e separadas quando há mais de um segundo de silêncio. Dois threads ficam livres para a interface e o Windows.

## ADR-009 — yt-dlp pela CLI com contratos JSON

O ClipForge reutiliza o yt-dlp instalado no `.venv` e não incorpora código de extração. A CLI mantém o componente atualizável de forma independente e é apropriada ao backend .NET. Metadados usam `--dump-single-json`; progresso usa `--progress-template %(progress)j`. A saída humana normal nunca é usada como protocolo.

## ADR-010 — Download converge para `Project`

Um download nasce como `Project` provisório mais `Job` e, depois do ffprobe, preenche o mesmo contrato de um upload. Isso evita um segundo pipeline de mídia. O payload do download fica em arquivo dentro da pasta única do projeto, sem migração destrutiva do banco atual. Falhas e cancelamentos removem o projeto provisório e seus arquivos; jobs permanecem para diagnóstico.

## ADR-011 — Deno preferido, Node como fallback explícito

Deno 2+ é a recomendação upstream e a primeira opção. Como o frontend já requer Node, o backend o habilita explicitamente com `--js-runtimes node` quando Deno não está disponível. A instalação Python usa o extra `yt-dlp[default]` para manter `yt-dlp-ejs` compatível.

## ADR-012 — Migrations e revisões imutáveis de transcrição

O startup usa `MigrateAsync`. Uma migration-base idempotente adota bancos criados por `EnsureCreated` sem recriar ou apagar tabelas; migrations seguintes passam a evoluir o schema normalmente. Antes da primeira aplicação no banco real, uma cópia byte a byte foi validada e um backup com integridade verificada foi preservado.

Cada transcript passa a ter uma `TranscriptRevision` imutável. Os ponteiros JSON/SRT de `Project` permanecem durante a transição, mas só mudam junto com o indicador de revisão atual, dentro de uma transação. Novas retranscrições são escritas em diretórios próprios e precisam validar palavras e timestamps antes da promoção. Transcrições legadas são importadas sem Whisper e podem ser marcadas como incompatíveis com análise por palavra.

## ADR-013 — Núcleo de seleção determinístico como biblioteca pura

Leitura/validação de revisões, chunking, conversão de índices em timestamps,
refinamento de boundaries e deduplicação pertencem a `ClipForge.Core`. A
biblioteca não conhece banco, API, fila, mídia, rede nem provedor de LLM. O
contrato temporal usa índices globais de palavras e nunca timestamps sugeridos
por modelo.

As janelas usam limites conjuntos de duração e tokens, sobreposição e preferência
por pontuação. O refinamento usa apenas palavras, pontuação e pausas, precisa ser
idempotente, e a deduplicação inicial combina métricas temporais com Jaccard
textual. Esses algoritmos devem continuar determinísticos para que fingerprints,
goldens e retomadas futuras sejam reproduzíveis.

O contrato de candidatos também pertence ao núcleo. Ele é um JSON fechado,
versionado e atômico: exige índices, textos editoriais e componentes de nota,
rejeita timestamps e qualquer propriedade não prevista e não libera resultados
parciais quando há erros. Isso permite trocar ou reparar provedores sem mudar as
regras de verdade temporal nem permitir que uma resposta ambígua chegue à
persistência.
