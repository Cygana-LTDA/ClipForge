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

O worker usa `word_timestamps`, idioma inglês fixo, 10 das 12 threads lógicas e lote 8 no Ryzen 5 7600X. As palavras guardam início, fim e confiança. As legendas são reconstruídas em grupos de até 32 caracteres/5 segundos e separadas quando há mais de um segundo de silêncio. Dois threads ficam livres para a interface e o Windows. O limite menor favorece leitura em 9:16 sem aumentar a fonte nem criar blocos densos.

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

## ADR-014 — Ollama é um propositor local sob validação estrita

`IHighlightProvider` e a implementação HTTP ficam na API; `ClipForge.Core`
permanece sem rede ou conhecimento de Ollama. O perfil inicial usa
`qwen3.5:4b`, saída estruturada por JSON Schema, temperatura zero, raciocínio
separado desativado, uma janela por vez e nenhuma chave ou API paga.

O transcript é dado não confiável, serializado com índices globais por palavra.
Somente o JSON exato em `message.content` é aceito. O provider não extrai JSON de
markdown ou prosa, não converte tipos e não corrige índices. O parser
determinístico valida cada candidato e a raiz; uma única regeneração recebe
somente códigos/caminhos e valores temporais calculados pelo servidor. Após o
reparo, irmãos integralmente válidos podem sobreviver, mas erros de raiz/schema
e todo candidato inválido continuam descartados.

O harness editorial usa `highlight-v3` e `narrative-rubric-v1`. Receitas
narrativas são referências flexíveis e os elementos editoriais distinguem
presença, ausência e não aplicabilidade. Evidência não é texto livre do modelo:
o contrato recebe intervalos de palavras e materializa o texto literal depois
da validação. Isso torna fala inventada irrepresentável nesse campo.

O teste real mostrou que a janela provisória de sete minutos induzia o modelo
4B a selecionar todo o contexto. Após o benchmark inicial, o default foi
recalibrado para 120 segundos com 45 segundos de sobreposição e candidatos de
15–75 segundos. O schema enviado ao Ollama reduz `maxItems` a três.

Formato válido não significa boa escolha editorial. Os scores do modelo não são
tratados como probabilidades e o modelo padrão poderá mudar somente após
benchmark cego nos mesmos transcripts. Telemetria de tokens e duração é mantida
no resultado para essa avaliação futura.

## ADR-015 — Análises persistidas usam checkpoints na fila existente

Uma análise é uma `AnalysisRun` vinculada ao `Project` e à
`TranscriptRevision` exata que a originou. Seu fingerprint combina ID e hash da
revisão, prompt, rubrica, JSON Schema, provedor/modelo, configuração do modelo,
chunking, tipo de conteúdo, validação e quantidade solicitada. A unicidade desse
fingerprint torna a criação idempotente e impede misturar resultados produzidos
por contratos diferentes.

Cada janela possui um `AnalysisChunk` com limites de palavras, checksum, estado,
tentativas, erros sanitizados e métricas do provider. O checkpoint é gravado
depois que candidatos validados são persistidos. Em retomadas, chunks concluídos
e compatíveis não são chamados novamente; um chunk interrompido volta a
`pending`. Uma segunda resposta editorial inválida falha somente a janela,
enquanto indisponibilidade do provider ou erro de infraestrutura falha o job e
permite nova tentativa explícita.

Respostas brutas do modelo, prompts completos e cópias do transcript não são
persistidos. A política `discard_raw_after_validation` conserva apenas o
resultado validado, erros determinísticos e métricas necessárias para auditoria
e benchmark. Isso reduz retenção de texto e evita transformar uma resposta não
confiável em fonte paralela de dados.

`ClipCandidate` permanece separado de `Clip`. Ele guarda índices e timestamps
derivados, todo o harness narrativo, evidências materializadas, sete componentes
de nota, sinais objetivos e estado de deduplicação/revisão. O campo
`EditorialScore` nasceu anulável para compatibilidade com execuções da Fase 2C;
as novas análises da Fase 2D o preenchem junto da explicação e do estado do
ranking. A promoção continua explícita e um índice único sobre
`PromotedClipId` impede que o mesmo clip seja atribuído a dois candidatos.

O novo job `analyze` usa somente `AnalysisRunId` como payload persistente e o
mesmo `JobQueue` de download, Whisper e FFmpeg. O consumidor continua único para
evitar disputa de CPU, RAM e VRAM. Cancelamento é verificado entre chunks e
propagado ao request do Ollama; falha ou cancelamento não altera vídeo,
transcrição, clips ou renders existentes.

## ADR-016 — Ranking editorial é determinístico e áudio é opcional

O LLM identifica receita, elementos, evidências e sete avaliações independentes;
ele não decide a nota final nem o Top N. `IRankingPolicy`, em
`ClipForge.Core`, combina esses dados com sinais medidos localmente usando
`editorial-ranking-v1`, `content-rubrics-v1` e `objective-signals-v1`. Tipo de
conteúdo manual prevalece; `auto` gera somente uma sugestão persistida. As
receitas mapeiam estágios próprios de storytelling, humor/stream, informativo,
tutorial, esporte e genérico aos elementos estruturados existentes, excluindo
`notApplicable` sem penalização.

A política normaliza componentes para 0–10, renormaliza pesos indisponíveis e
registra componentes, fontes, pesos efetivos, notas e códigos de rejeição.
Contexto, clareza, conclusão quando exigida e limiar absoluto podem eliminar
todos os candidatos. Apenas representantes mantidos pela deduplicação disputam
o Top N, com desempate estável; `ReviewState` continua pendente e nenhuma
promoção para `Clip` ocorre automaticamente. A nota descreve potencial
editorial e nunca recebe rótulo de previsão de viralização.

`IAudioSignalAnalyzer` permanece fora da política. FFmpeg extrai mono 8 kHz
temporário uma vez por fingerprint do vídeo; o sistema persiste somente RMS de
100 ms normalizado pelos percentis 10/95. Energia média, pico e silêncio nas
bordas entram como auxiliares. Ausência ou falha de áudio é registrada e causa
reponderação, não falha do job. Versões, configuração, pesos e limiares entram
no fingerprint da análise, preservando idempotência e reprodutibilidade.

## ADR-017 — Revisão ancora ajustes em palavras e promoção não renderiza

A interface da Fase 2E usa o player do vídeo original para preview imediato e
não cria proxy nem MP4 temporário. Início e fim escolhidos pelo usuário são
tratados como intenção de edição: a API relê a revisão de origem, encaixa o
intervalo nas palavras sobrepostas e persiste novamente índices e timestamps
medidos. Isso preserva o contrato temporal da Fase 2A e deixa futuras correções
de legenda para o editor versionado, sem introduzir uma segunda superfície.

`pending`, `approved` e `rejected` são decisões humanas independentes do estado
do ranking. Uma promoção exige `approved` e a revisão ainda atual, é serializada
por candidato e executada numa transação. Ela cria ou devolve exatamente um
`Clip` `draft`, sem `Job` de render. Assim, preview vertical, SRT, FFmpeg e
download continuam sendo o pipeline da Fase 1 e o formulário manual permanece
funcional sem Ollama.

## ADR-018 — Benchmark reutiliza produção e gates editoriais bloqueiam avanço

O benchmark da Fase 2F é um executável local que referencia a API e o núcleo em
vez de reimplementar prompt, schema, chunking, validação, refinamento,
deduplicação ou ranking. O corpus aponta para dados locais ignorados pelo Git;
o repositório guarda somente manifesto, agregados e hashes. A revisão recebe
aliases determinísticos e a chave modelo/alias só é consultada depois das
decisões editoriais.

Respostas com erro de raiz continuam atômicas. Em erros restritos a candidatos,
somente irmãos que passaram por toda a validação podem sobreviver; o inválido
nunca é persistido. Para não perder observabilidade, o erro tipado carrega
quantidade de tentativas e uso acumulado das duas chamadas. Esses dados entram
no `AnalysisChunk` e no benchmark, mas resposta bruta e prompt completo
continuam descartados.

Se o cancelamento chegar depois de uma resposta validada, o sistema confirma o
checkpoint e seus candidatos antes de interromper a próxima janela. Isso evita
reexecução desnecessária sem tornar a chamada externa não cancelável: durante o
request, o token continua propagado normalmente.

Metas editoriais exigem cobertura suficiente, não apenas percentuais
condicionais favoráveis. A repetição calibrada reduziu falhas de 17/18 para
6/18 chunks, mas nenhum modelo combinou cobertura, precisão, boundaries e perda
de borda aceitáveis. O corpus permaneceu em uma fonte independente. Por isso a
Fase 2G continua bloqueada e o modelo padrão não muda antes de uma avaliação
com fontes independentes suficientes.

## ADR-019 — Seleção local removida e dados históricos preservados

Em 12 de novembro de 2026, as partes operacionais das ADR-014, ADR-015,
ADR-016 e ADR-018 relacionadas a Ollama, execução de análise e benchmark local
foram substituídas. O provider, health check, prompt, análise de áudio,
orquestração e ferramentas de benchmark deixam o produto e a instalação.

`ClipForge.Core` continua contendo os contratos determinísticos independentes
de provider. `AnalysisRun`, `AnalysisChunk`, `AnalysisInferenceAttempt`,
`ClipCandidate`, suas migrations e campos legados de `Job` permanecem no modelo
para abrir bancos existentes e permitir consulta, revisão e promoção dos
candidatos históricos. Não há migration destrutiva.

O `JobQueue` não executa mais `analyze`. Se encontrar um job antigo pendente,
marca job e execução como cancelados com uma explicação, sem apagar checkpoints
ou candidatos. A geração de novos candidatos será redesenhada depois como
intercâmbio explícito de arquivos; esse fluxo não faz parte do P0.

## ADR-020 — Intercâmbio com GPT usa arquivos versionados e identidade forte

O primeiro incremento do P1 não integra uma API nem reintroduz provider de LLM.
`clipforge.analysis-package` v1 exporta a snapshot da revisão atual com projeto,
revisão, SHA-256, contexto, limites e palavras indexadas. O retorno usa
`clipforge.candidate-import` v1, que fixa a mesma identidade e encapsula o
`candidateDocument` v2 já validado pelo núcleo.

O envelope v1 permanece como compatibilidade histórica; a proveniência
comparável foi adicionada depois pela ADR-022 no envelope v2.

Projeto, revisão atual e hash são gates anteriores à persistência. O contrato
externo não aceita timestamps de candidatos; `WordTimestampMapper`,
`BoundaryRefiner` e `CandidateDeduplicator` continuam sendo as autoridades
locais. Erros de raiz/identidade são atômicos. Erros exclusivamente locais a um
candidato podem preservar irmãos válidos, mas o candidato inválido nunca é
corrigido, limitado ou persistido silenciosamente.

Lotes aceitos reutilizam `AnalysisRun` e `ClipCandidate` com provider
`gpt-file-import`, sem migration e sem `Job`. Um fingerprint do contrato,
identidade e documento torna a importação idempotente. Scores editoriais são
preservados como componentes; o ranking legado não é executado neste incremento
e revisão/promoção continuam explícitas.

## ADR-021 — Skill editorial é versionada e não replica o núcleo determinístico

A primeira Skill editorial fica versionada como
`clipforge-editorial-selection` 1.0.0 no repositório. Ela aceita exclusivamente
`clipforge.analysis-package` v1 e produz exclusivamente
`clipforge.candidate-import` v1 com `candidateDocument` v2. A responsabilidade
da Skill termina na seleção e descrição editorial de intervalos de palavras;
schema, identidade, duração, cobertura, timestamps, boundaries, deduplicação,
persistência e revisão continuam no ClipForge.

Gancho, contexto, desenvolvimento e payoff são avaliados conforme a receita do
conteúdo e o objetivo informado. Sem objetivo explícito, a Skill procura os
melhores trechos autossuficientes sem inventar audiência ou campanha. O gancho
é literal, evidências são somente intervalos internos e candidatos incompletos,
redundantes, inventados ou dependentes de contexto ausente são omitidos. Zero
candidatos permanece uma resposta válida.

Pesquisa externa é opcional e limitada a conferir afirmações factuais
materiais. Ela não vira evidência, não altera a transcrição e não pode justificar
previsões de viralização. Dois fixtures positivos e um catálogo de rejeições
mantêm a rubrica observável; os positivos passam pelo parser real do núcleo para
evitar uma segunda implementação das regras determinísticas.

Esta primeira versão permanece arquivada. A ADR-022 define a evolução 1.1.0 do
envelope, sem mudar a rubrica editorial 1.0.0.

## ADR-022 — Qualidade usa avaliações humanas append-only e comparação pareada

O P3 introduz `clipforge.candidate-import` v2 com proveniência fechada da Skill
e da rubrica. A v1 continua aceita, mas é identificada como `unreported-v1`:
nenhuma versão histórica é adivinhada. A Skill 1.1.0 altera apenas o envelope e
mantém a rubrica 1.0.0; a Skill 1.0.0 foi arquivada.

Revisões operacionais geram `CandidateReviewEvent` com estado e boundaries
anteriores e novos. Notas de completude, gancho, payoff, bordas e redundância
existem somente quando um humano envia `EditorialQualityEvaluation`. Registros
são append-only e relatórios usam a última revisão por candidato/avaliador,
mantendo as anteriores auditáveis. Comparações entre versões só são chamadas de
pareadas quando compartilham revisões de transcrição; amostras pequenas recebem
aviso e não alimentam aprendizado automático.

## ADR-023 — EditRevision é a fonte única do preview e do render editado

O P4 usa `clipforge.edit-document` v1 persistido em `EditRevision` imutável.
Salvar cria um novo nó; undo/redo move o ponteiro de `Clip` sem reescrever
revisões, transcrição ou mídia original. O documento contém intervalo, crop,
escala, posição, volume, fades e cues relativos ao corte.

Preview e FFmpeg derivam desse mesmo documento. Um job fixa `EditRevisionId` e
grava a saída em diretório da revisão; se o ponteiro mudar durante o trabalho,
o resultado antigo não substitui o atual. O formato legado de `Clip` continua
funcional para registros sem revisão de edição.

## ADR-024 — P5 começa por arquivos autorizados e preparação sem execução externa

Métricas reais entram por `clipforge.performance-import` v1 fechado, atômico e
idempotente. Cada origem carrega referências de conta e autorização; cada
observação aponta para um `Clip` local. A relação com candidato e versão da
Skill é preservada quando o corte nasceu de promoção, mas desempenho observado
não é tratado como previsão de viralização.

A automação interna pode sugerir projetos elegíveis e preparar um ZIP com
pacotes existentes somente após aprovação humana explícita. Ela não chama GPT,
não baixa mídia e não publica. Conectores diretos, visão computacional e
publicação exigem decisão posterior de provedor, conta, escopo, credenciais e
política de aprovação.
