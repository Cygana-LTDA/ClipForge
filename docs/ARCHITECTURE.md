# Arquitetura

## Componentes

### Frontend

React/Vite oferece importação, monitoramento, player, transcrição, criação
manual de cortes, histórico de candidatos, preview, revisão, promoção e
renderização. Na área editorial, baixa o pacote da revisão atual, importa um
arquivo de candidatos e distingue lotes externos de históricos. A interface
não possui formulário ou health check de modelo local. O P3 acrescenta
avaliações humanas e relatório por coorte; o P4 acrescenta editor visual com
timeline, waveform, revisões e cues; o P5 acrescenta preparação aprovada de
lotes e importação manual de desempenho.

### API

ASP.NET Core coordena SQLite, filesystem, yt-dlp, worker Python e FFmpeg. A API
não possui provider de LLM nem cria jobs de análise editorial. O intercâmbio
usa `GET /api/projects/{id}/analysis-package` e
`POST /api/projects/{id}/candidate-imports`; ambos são operações síncronas de
arquivo e não acessam o GPT.

Os endpoints de leitura de `AnalysisRun` e `ClipCandidate`, revisão e promoção
continuam ativos para dados históricos. O endpoint que criava uma análise foi
removido.

### Núcleo determinístico

`ClipForge.Core` permanece uma biblioteca pura, sem banco, rede, FFmpeg,
Whisper ou provider editorial. Ela contém:

- leitura e validação de snapshots de transcrição;
- chunking com sobreposição e índices globais de palavras;
- contrato e validação estrita de candidatos;
- conversão de intervalos de palavras em timestamps medidos;
- refinamento idempotente de boundaries;
- deduplicação temporal e textual;
- ranking determinístico e explicável.

O P1 reutiliza esse núcleo no fluxo de exportação/importação. O envelope
`clipforge.candidate-import` v2 fixa projeto, revisão, hash e proveniência da
Skill/rubrica e contém um
`candidateDocument` no schema v2 existente. A validação do envelope é atômica;
erros restritos a candidatos permitem persistir somente irmãos que passaram
integralmente pelo contrato, com seus diagnósticos originais. A v1 permanece
aceita sem proveniência inventada.

### Intercâmbio externo

```text
TranscriptRevision atual + snapshot validada
        ↓
clipforge.analysis-package v1
        ↓ arquivo manual
GPT + Skill editorial (fora do runtime do ClipForge)
        ↓ arquivo manual
clipforge.candidate-import v2 + producer + candidateDocument v2
        ↓
identidade/hash → validação por palavra → tempos locais → boundaries → dedup
        ↓
AnalysisRun provider=gpt-file-import + ClipCandidate pending
```

O pacote inclui timestamps das palavras porque eles são medições locais da
revisão. O contrato de retorno não aceita timestamps: somente índices globais
podem determinar as bordas. Falhas de identidade/raiz ou um documento inválido
sem candidatos utilizáveis encerram a operação sem escrita; uma lista vazia
válida continua representável. O fingerprint torna a reimportação idempotente.

### Skill editorial

`skills/clipforge-editorial-selection` é um artefato versionado e externo ao
runtime. A versão atual 1.2.0 aceita somente `clipforge.analysis-package` v1 e
produz `clipforge.candidate-import` v2 com proveniência e `candidateDocument`
v2. A primeira passagem cobre cronologicamente todas as palavras em blocos e
extrai um pool provisório; a segunda compara o pool completo, ajusta limites por
índices oficiais, remove redundância, aumenta diversidade e ordena o conjunto
final. A versão 1.0.0 está arquivada para comparação e compatibilidade. O
backend ainda executa validação, mapeamento temporal, refinamento e
deduplicação determinísticos antes de persistir.

A rubrica exige intervalos contíguos, gancho literal e evidências por índices,
rejeita candidatos incompletos, redundantes, inventados ou dependentes de
contexto ausente e permite lista vazia. Pesquisa externa só pode conferir
contexto factual material: não vira evidência da transcrição nem previsão de
viralização. Fixtures positivas são validadas pelo mesmo parser do produto;
casos negativos documentam decisões editoriais que não devem ser transferidas
para regras determinísticas do backend.

### Qualidade editorial

`CandidateReviewEvent` registra cada transição e ajuste de boundaries de forma
append-only. `EditorialQualityEvaluation` registra notas humanas versionadas,
coorte, avaliador, redundância, motivos e observações sem derivá-las dos scores
da Skill. Relatórios usam a avaliação mais recente por candidato/avaliador,
preservam o histórico e só chamam uma comparação de pareada quando versões
compartilham revisões de transcrição.

### Editor não destrutivo

`EditRevision` guarda `clipforge.edit-document` v1 imutável e encadeado. O
`Clip` aponta para a revisão atual; undo/redo move esse ponteiro. Browser e
FFmpeg consomem o mesmo documento para intervalo, crop, escala, posição,
volume, fades e cues. Jobs de render fixam `EditRevisionId`, evitando que um
resultado de revisão antiga substitua a edição corrente.

### Desempenho e preparação segura

`clipforge.performance-import` v1 vincula observações reais a `Clip` existente
por arquivo fechado, atômico e idempotente. A origem inclui referência de conta
e autorização. Clips promovidos mantêm relação com candidato e versão da Skill.

A preparação editorial lista projetos elegíveis e só produz um ZIP de pacotes
quando a solicitação confirma aprovação humana. Ela não chama GPT, não baixa e
não publica mídia. Integrações diretas e publicação continuam desativadas até
existirem provedor, conta, escopo e autorização específicos.

### Persistência e compatibilidade

SQLite armazena `Project`, `TranscriptRevision`, `Clip`, `Job`, monitoramento e
as entidades históricas `AnalysisRun`, `AnalysisChunk`,
`AnalysisInferenceAttempt` e `ClipCandidate`, além dos registros aditivos de
qualidade, edição e desempenho.

Migrations e o modelo dessas entidades são preservados para abrir bancos
existentes sem perda. `Job.AnalysisRunId`, o valor legado `analyze` e os campos
de provider/modelo também permanecem como dados históricos; nenhum deles
aciona inferência.

No startup, jobs legados `analyze` ainda pendentes são marcados como
`cancelled`, e a execução correspondente recebe o mesmo estado. Registros
concluídos, candidatos, revisões e clips não são alterados.

### Fila

`JobQueue` despacha jobs persistidos para três lanes independentes:

```text
download (1) ────────────────────────────────────────────────
transcrição (1) ──┐
                  ├─ orçamento pesado: 2 slots
renderização (2) ─┘
```

Com a configuração padrão, dois renders podem coexistir; uma transcrição
reserva um slot e pode coexistir com um render, mas nunca com dois. Transcrição
em espera tem precedência no próximo slot para evitar starvation. Download tem
limite próprio e não bloqueia as lanes de CPU. Jobs `running` voltam a `queued`
no startup, cancelamentos são persistidos e IDs duplicados não são novamente
despachados. Os limites ficam em `JobQueue` no `appsettings.json` e são
restringidos aos máximos seguros 1/1/2.

### Transcrição

O worker Python usa faster-whisper com timestamps e confiança por palavra. O
áudio exato de entrada é PCM s16le mono/16 kHz, armazenado no cache do projeto
sob o SHA-256 completo do vídeo-fonte. Manifesto, hash do áudio e ffprobe são
revalidados após reinicializações; mudança da fonte cria outra identidade e
remove apenas caches antigos gerenciados. Uma retranscrição escreve uma nova
revisão em diretório próprio; só depois de validada ela se torna atual. Falha de
worker ou validação preserva a revisão anterior e o cache de áudio.

### Mídia e download

FFmpeg/ffprobe inspecionam, extraem áudio, criam SRT e renderizam com libx264
medium/CRF 20, AAC 192k, 1080×1920 e 60 fps. Antes da promoção atômica do MP4,
o validador confere arquivo/tamanho, duração, decodificação de vídeo e áudio,
orientação, codecs e o ASS que materializa legendas e caption style. yt-dlp usa
contratos JSON e entrega fontes novas em `Clips/Originais`; caminhos antigos em
`videos/` continuam reconhecidos sem movimentação automática.

### Pipeline de produção e métricas

Cada item de um lote recebe número, metadados, `Clip` e `Job` em um commit
próprio. Só então é enfileirado, permitindo sobrepor o primeiro render à
preparação dos itens seguintes. `requestId` gera `ProductionKey` estável para
repetições idempotentes; falhas posteriores são relatadas por item. Aprovação
explícita e dry-run permanecem no helper da Skill.

`Job.StageTimingsJson` mede espera, preparação, extração/cache, transcrição,
render e validação. `AnalysisRun.StageTimingsJson` mede importação/seleção e o
ZIP editorial registra o tempo de preparação no manifesto e no header HTTP.

## Fluxos atuais

```text
Upload ou YouTube autorizado
        ↓
Project + mídia original
        ↓
TranscriptRevision por Whisper
        ↓
Criação manual de Clip
        ↓
Preview, SRT e renderização FFmpeg
```

Compatibilidade editorial:

```text
AnalysisRun histórico + ClipCandidate
        ↓
Preview e ajuste ancorado em palavras
        ↓
Aprovação explícita
        ↓
Promoção idempotente para Clip draft
        ↓
Renderização manual existente
```

## Limites de confiança

- o vídeo original é imutável;
- timestamps confiáveis vêm das palavras da revisão local;
- candidatos nunca sobrescrevem transcrições;
- revisão antiga não pode ser promovida contra uma transcrição atual diferente;
- promoção aprovada agenda render automaticamente, sem autorizar publicação;
- mídia só é baixada após autorização explícita.
