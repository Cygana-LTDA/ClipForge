# Arquitetura

## Componentes

### Frontend

React 19 + TypeScript + Vite. Interface responsiva escura com dashboard, upload
ou importação por URL, consulta de metadados, progresso/cancelamento, player,
transcrição, formulário manual de cortes, revisão de candidatos, prévia e
exportação. A área editorial cria/reutiliza análises, mostra o histórico e os
componentes explicáveis e controla o mesmo player original para preview sem
renderização. Comunica-se somente com a API local em `127.0.0.1:5187`.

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

`IRankingPolicy` também pertence ao núcleo puro. `editorial-ranking-v1` aplica
rubricas e receitas versionadas para podcast/entrevista, tutorial, vlog,
stream, esporte e conteúdo genérico. Scores do LLM e sinais medidos permanecem
componentes separados; pesos disponíveis são normalizados, elementos
`notApplicable` são excluídos e limiares explícitos podem rejeitar contexto,
clareza ou conclusão insuficientes. O resultado inclui nota absoluta de 0 a
10, componentes, pesos efetivos, notas e códigos de rejeição; não calcula
percentil nem probabilidade de viralização.

`ICandidateParserValidator` define o contrato JSON fechado e versionado que será
compartilhado por qualquer provedor de highlights. Ele rejeita markdown, texto
adicional, campos desconhecidos/duplicados, timestamps sugeridos, tipos errados
e índices fora do chunk. Título, gancho, receita, elementos narrativos,
justificativa e componentes editoriais são obrigatórios; o gancho precisa
existir próximo ao início nas palavras reais. Evidências usam intervalos de
palavras e são materializadas localmente. Duração e cobertura de fala são
calculadas pelo núcleo. Erros de raiz/schema invalidam toda a resposta; erros
de candidato mantêm apenas irmãos integralmente verificados disponíveis para o
provider. Todos devolvem caminhos JSON determinísticos para reparo.

### Provedor local de highlights

`IHighlightProvider` pertence à camada da API e mantém a integração de rede fora
do núcleo determinístico. `OllamaHighlightProvider` usa `/api/tags` para health
check e descoberta do modelo e `/api/chat` para análise sequencial. URL, modelo,
timeout, contexto, saída, temperatura e modo de raciocínio são configuráveis.

O prompt `highlight-v3` e a rubrica `narrative-rubric-v1` são incorporados,
versionados e identificados por SHA-256 junto do JSON Schema v2.
Cada palavra do chunk mantém seu índice global e o transcript é delimitado como
dado não confiável. A chamada usa o JSON Schema v2 no campo `format`; somente
`message.content` é aceito. O parser do núcleo continua sendo a autoridade:
nenhum JSON é extraído de prosa, nenhum tipo é convertido e nenhum índice é
limitado silenciosamente. Uma falha permite uma regeneração com códigos/caminhos
de validação. Depois dela, apenas irmãos que passaram integralmente pela
validação podem sobreviver; erros de raiz/schema e candidatos inválidos nunca
são aceitos. Evidências são intervalos
de palavras materializados localmente como texto verbatim. As janelas padrão
usam até 120 segundos com 45 segundos de sobreposição; candidatos ficam entre
15 e 75 segundos e o prompt fornece um guia determinístico de boundaries.

Falhas após a regeneração carregam tentativas, tokens e durações acumuladas no
erro tipado. Assim, o checkpoint e o benchmark mantêm telemetria de chamadas
inválidas sem reter a resposta bruta.

### Orquestração da análise

`AnalysisService` lê somente a revisão atual compatível, cria o fingerprint e
os checkpoints antes do enqueue e usa `IHighlightProvider` de forma sequencial.
`POST /api/projects/{id}/analyses` cria ou reutiliza idempotentemente a execução;
`GET /api/projects/{id}/analyses` lista o histórico; `GET /api/analyses/{id}`
expõe progresso agregado; e `GET /api/analyses/{id}/candidates` retorna os
candidatos com a indicação de pertencerem ou não à revisão atual.

Depois da validação do provider, boundaries são refinados contra a mesma
snapshot e a deduplicação temporal/textual é aplicada ao conjunto persistido.
O score médio usado para escolher o representante do grupo duplicado continua
interno. Em seguida, `IRankingPolicy` calcula sinais objetivos, aplica a rubrica
do tipo manual ou sugerido, rejeita mínimos editoriais e seleciona o Top N de
forma determinística. A identificação narrativa continua vindo do LLM; a
decisão de ranking pertence ao sistema.

`IAudioSignalAnalyzer` é independente do ranking. A implementação FFmpeg cria
PCM mono de 8 kHz temporário, calcula RMS em janelas de 100 ms, normaliza pelos
percentis 10/95 do próprio vídeo e persiste apenas o envelope versionado. O
cache evita nova extração em análises seguintes. Energia, pico e silêncio nas
bordas são auxiliares opcionais; falha acústica é registrada e nunca falha a
análise editorial.

Quando o provider já devolveu um resultado validado, candidatos, métricas e o
checkpoint concluído são confirmados com cancelamento localmente não
interrompível. O token volta a ser observado antes da próxima janela. Isso
impede que um cancelamento tardio transforme trabalho concluído em chunk falho
e cause nova chamada ao modelo na retomada.

### Harness de benchmark

`backend/tools/ClipForge.Benchmark` é um executável local e reproduzível. Ele
recorta snapshots em memória sem executar Whisper, usa o provider e os
componentes determinísticos de produção e processa modelos sequencialmente. O
resultado inclui tempo por hora de vídeo, tokens, reparos, falhas, RAM/VRAM
reportadas pelo Ollama, candidatos, deduplicação e ranking.

O pacote de revisão troca modelos por aliases determinísticos e omite a chave
durante a avaliação. O subcomando `score` exige todos os campos editoriais e
calcula `precision@5`, aceitação de boundaries, redundância, perda de borda e
utilidade das justificativas. Resultados detalhados ficam em `data/`, ignorado
pelo Git; somente configuração, agregados, hashes e conclusões entram em
`docs/PHASE2F.md`.

### Revisão e promoção

`CandidateReviewService` persiste `pending`, `approved` ou `rejected` e ajusta
o intervalo somente após reler a `TranscriptRevision` de origem. Tempos
informados pela interface são encaixados nas palavras reais e novamente
validados pelo contrato de clips. `PUT /api/candidates/{id}/review` registra a
decisão; `POST /api/candidates/{id}/promote` exige aprovação e revisão atual.

A promoção é serializada por candidato e transacional. Repetições retornam o
mesmo `Clip`; chamadas concorrentes criam exatamente um registro `draft`.
Nenhum job é criado nessa operação. O corte promovido entra no fluxo já
existente, no qual renderização e download continuam explícitos.

### Persistência

Entity Framework Core + SQLite, evoluído por migrations. Entidades principais:
`Project`, `TranscriptRevision`, `AnalysisRun`, `AnalysisChunk`,
`ClipCandidate`, `Clip` e `Job`. `Project` mantém temporariamente os ponteiros
JSON/SRT para compatibilidade; a revisão imutável registra hash, fingerprint da
origem, schema, modelo/configuração e compatibilidade com análise por palavra.

`AnalysisRun` fixa projeto, revisão, provider/modelo, versões do prompt, rubrica
e schema, configuração e fingerprints. `AnalysisChunk` é o checkpoint por
janela e preserva checksum, tentativas, métricas e erro sanitizado.
`ClipCandidate` guarda o resultado validado e refinado, o harness editorial,
evidências materializadas, sinais objetivos, nota/componentes explicáveis,
posição/estado do ranking e estados de deduplicação/revisão. `AnalysisRun`
também fixa tipo solicitado/efetivo, origem manual/automática e versões e
fingerprint da política, rubricas e sinais.
Ele não é um `Clip`; `PromotedClipId` é opcional e único. Estado de revisão e
boundaries ajustados permanecem no candidato, enquanto o `Clip` promovido é a
entrada para o fluxo de produção atual. Respostas brutas do modelo e cópias do
transcript não são armazenadas. A Fase 2E reutiliza as colunas já criadas na
Fase 2C/2D e não requer nova migration.

O download guarda seu payload de recuperação em `download-request.json`. Jobs
mantêm os estados `queued`, `running`, `completed`, `failed` e `cancelled`. Ao
iniciar, jobs deixados em `running` voltam para `queued` e são processados
novamente.

### Fila

`JobQueue` é um `BackgroundService` com `Channel<Guid>` e leitor único. Isso
serializa download, transcrição, análise Ollama e renderização. O job `analyze`
carrega `AnalysisRunId`; a execução processa chunks sequencialmente, persiste
cada checkpoint e não repete os concluídos numa retomada compatível. Uma segunda
resposta inválida falha somente o chunk; falhas do provider encerram o job para
nova tentativa explícita. Cada job em execução possui um
`CancellationTokenSource`; o endpoint de cancelamento encerra processos ou
requests externos e a fila persiste o estado terminal.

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
4. A fila baixa a mídia, extrai áudio/inicia o worker Python, analisa uma revisão
   válida por chunks no Ollama ou inicia a renderização.
5. Uma análise valida índices contra palavras reais, refina boundaries,
   deduplica, mede sinais, ranqueia e persiste candidatos separados de `Clip`;
   nenhum candidato é promovido ou renderizado automaticamente.
6. O resultado e o estado são persistidos no SQLite; transcrições legadas
   ganham uma revisão inicial sem executar Whisper, e as que não possuem
   palavras ficam explicitamente incompatíveis com análise automática.
7. O frontend consulta jobs, revisa candidatos sobre o player original e
   persiste aprovação, rejeição ou boundaries ajustados.
8. Somente “Transformar em corte” promove um candidato atual e aprovado para
   um único `Clip`; renderização continua sendo uma ação separada.

## Segurança local

- API vinculada a `127.0.0.1`.
- CORS somente para hosts locais.
- Extensões permitidas: MP4, MOV e MKV.
- Limite padrão de upload: 10 GiB, configurável.
- Arquivos recebem nomes controlados dentro da raiz de dados.
- `AppPaths.SafeUnderRoot` bloqueia path traversal.
- Vídeos e textos não são enviados por padrão a serviços remotos de
  processamento. A importação por URL acessa diretamente YouTube/Google Video
  via yt-dlp; downloads iniciais de modelos acessam Hugging Face e Ollama. A
  seleção envia somente o chunk do transcript ao endpoint Ollama configurado,
  local por padrão. Alterar `Ollama:BaseUrl` para um host remoto muda essa
  premissa e é responsabilidade explícita da instalação.
