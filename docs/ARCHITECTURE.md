# Arquitetura

## Componentes

### Frontend

React 19 + TypeScript + Vite. Interface responsiva escura com dashboard, upload ou importação por URL, consulta de metadados, progresso/cancelamento de download, player, transcrição, formulário de cortes, polling de jobs, prévia e exportação. Comunica-se somente com a API local em `127.0.0.1:5187`.

### API

ASP.NET Core 10 Minimal API. Responsável por validação, armazenamento controlado, metadados, SQLite, contratos HTTP e coordenação dos processos externos. Os argumentos de FFmpeg, Python e yt-dlp são enviados por `ProcessStartInfo.ArgumentList`, sem interpolação em shell. `IExternalProcessRunner` oferece execução capturada e streaming linha a linha com cancelamento da árvore do processo.

### Núcleo determinístico

`ClipForge.Core` é uma biblioteca .NET pura, sem referência à API, Entity
Framework, FFmpeg, Whisper, Ollama, rede ou processos externos. Ela lê uma
descrição imutável compatível com `TranscriptRevision`, verifica schema, hash,
duração, contagem e timestamps, preserva transcripts legados como legíveis mas
incompatíveis com análise por palavra e atribui índices globais estáveis.

O chunker limita cada janela simultaneamente por duração e estimativa de tokens,
prefere fronteiras de frase, usa sobreposição configurável e inclui toda a
configuração em um fingerprint determinístico. O mapeador converte intervalos de
palavras em timestamps medidos e rejeita índices inválidos ou de outra janela.
O refinador expande para pontuação/pausas locais de forma idempotente. A
deduplicação agrupa por IoU, cobertura do intervalo menor, proximidade de bordas
e Jaccard textual normalizado, preservando o candidato de maior nota.

`ICandidateParserValidator` define o contrato JSON fechado e versionado que será
compartilhado por qualquer provedor de highlights. Ele rejeita markdown, texto
adicional, campos desconhecidos/duplicados, timestamps sugeridos, tipos errados
e índices fora do chunk. Título, gancho, receita, elementos narrativos,
justificativa e componentes editoriais são obrigatórios; o gancho precisa
existir próximo ao início nas palavras reais. Evidências usam intervalos de
palavras e são materializadas localmente. Duração e cobertura de fala são
calculadas pelo núcleo. A validação é atômica e devolve erros determinísticos
com caminho JSON para reparo.

### Provedor local de highlights

`IHighlightProvider` pertence à camada da API e mantém a integração de rede fora
do núcleo determinístico. `OllamaHighlightProvider` usa `/api/tags` para health
check e descoberta do modelo e `/api/chat` para análise sequencial. URL, modelo,
timeout, contexto, saída, temperatura e modo de raciocínio são configuráveis.

O prompt `highlight-v2` e a rubrica `narrative-rubric-v1` são incorporados,
versionados e identificados por SHA-256 junto do JSON Schema v2.
Cada palavra do chunk mantém seu índice global e o transcript é delimitado como
dado não confiável. A chamada usa o JSON Schema v2 no campo `format`; somente
`message.content` é aceito. O parser do núcleo continua sendo a autoridade:
nenhum JSON é extraído de prosa, nenhum tipo é convertido e nenhum índice é
limitado silenciosamente. Uma falha permite uma regeneração com códigos/caminhos
de validação; a segunda falha encerra apenas o chunk. Evidências são intervalos
de palavras materializados localmente como texto verbatim. As janelas padrão
usam até 90 segundos com 30 segundos de sobreposição, recalibradas no hardware
real.

### Persistência

Entity Framework Core + SQLite, evoluído por migrations. Entidades principais: `Project`, `TranscriptRevision`, `Clip` e `Job`. `Project` mantém temporariamente os ponteiros JSON/SRT para compatibilidade; a revisão imutável registra hash, fingerprint da origem, schema, modelo/configuração e compatibilidade com análise por palavra. O download guarda seu payload de recuperação em `download-request.json`. Jobs mantêm os estados `queued`, `running`, `completed`, `failed` e `cancelled`. Ao iniciar, jobs deixados em `running` voltam para `queued` e são processados novamente.

### Fila

`JobQueue` é um `BackgroundService` com `Channel<Guid>` e leitor único. Isso serializa download, transcrição e renderização. Cada job em execução possui um `CancellationTokenSource`; o endpoint de cancelamento encerra o processo externo e a fila persiste o estado terminal.

### Downloader

`YoutubeDownloadService` encapsula exclusivamente a CLI oficial do yt-dlp. `--dump-single-json` fornece metadados sem mídia; `--progress-template %(progress)j` fornece eventos JSON. O serviço prioriza MP4 H.264/AAC, seleciona Deno e usa Node como fallback. A URL canônica evita duplicatas. Ao concluir, ffprobe preenche o `Project`, que passa a ser indistinguível de um projeto criado por upload para o restante do pipeline.

### Worker

Python + faster-whisper. Recebe caminhos e opções validados, executa `small.en/cpu/int8` com 10 threads, lote 8, VAD e idioma inglês. Gera `transcript.json` com timestamps/confiança por palavra e um `transcript.srt` derivado das palavras. O processo é isolado: o modelo é liberado ao término do worker. Cada retranscrição escreve em um novo diretório de revisão; somente após validação dos arquivos e timestamps a API promove a revisão numa transação. Falha ou cancelamento preserva a revisão anterior.

### Mídia

`ffprobe` lê duração, dimensões, FPS, codecs e trilhas. FFmpeg extrai WAV mono 16 kHz e renderiza H.264/AAC 1080×1920, `yuv420p`, `faststart`. A imagem inteira é centralizada sobre uma versão ampliada e desfocada. Legendas são recortadas, reposicionadas no tempo e gravadas no vídeo. Cada cue usa palavras reais, até 38 caracteres e no máximo 5 segundos; lacunas acima de 1 segundo iniciam outro cue.

## Fluxo

1. Upload multipart é copiado para `data/projects/{id}`; alternativamente, a URL é consultada sem download e um job yt-dlp é criado.
2. O download produz `source.mp4`; ffprobe valida downloads e uploads.
3. A API devolve HTTP 202 para operações assíncronas.
4. A fila baixa a mídia, extrai áudio/inicia o worker Python ou inicia a renderização.
5. O resultado e o estado são persistidos no SQLite; transcrições legadas ganham uma revisão inicial sem executar Whisper, e as que não possuem palavras ficam explicitamente incompatíveis com análise automática.
6. O frontend consulta o job e atualiza o projeto ao concluir.

## Segurança local

- API vinculada a `127.0.0.1`.
- CORS somente para hosts locais.
- Extensões permitidas: MP4, MOV e MKV.
- Limite padrão de upload: 10 GiB, configurável.
- Arquivos recebem nomes controlados dentro da raiz de dados.
- `AppPaths.SafeUnderRoot` bloqueia path traversal.
- Vídeos e textos não são enviados pelo ClipForge a serviços remotos de processamento. A importação por URL acessa diretamente o YouTube/Google Video via yt-dlp; os downloads iniciais de modelos acessam Hugging Face e Ollama. A seleção da Fase 2B envia somente o transcript ao servidor Ollama configurado, local por padrão.
