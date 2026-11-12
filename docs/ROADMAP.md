# Roadmap do ClipForge

Atualizado em 12 de novembro de 2026 após a repetição exploratória do protocolo
editorial v2 e a auditoria de inferência local. O projeto aceitou medir `4/5`
fontes e `4/5` momentos, mas boundaries, completude, payoff e recall ainda
bloqueiam a Fase 2G. O P0 de observabilidade foi entregue e reproduziu a
regressão de decode, mas **não corrigiu o desempenho**: Flash, batch, teto de
saída e reinício apenas do Ollama não resolveram. A causa e a correção
operacional permanecem abertas.

## Legenda e princípios

- `[x]` concluído e existente no projeto.
- `[ ]` pendente.
- A Fase 2 deve consumir os dados produzidos pela Fase 1. Ela não deve criar
  uma segunda infraestrutura de transcrição, edição ou renderização.
- Uma transcrição válida deve ser reutilizada sem executar Whisper novamente.
- Um candidato de IA não é um `Clip`. Somente a aprovação do usuário promove
  o candidato ao fluxo de corte e renderização existente.
- Timestamps de candidatos são sempre derivados das palavras transcritas. O
  LLM deve indicar índices de palavras, nunca inventar timestamps.
- Notas representam potencial editorial explicável, não uma previsão de
  viralização.
- Processamento local e gratuito é o padrão. APIs pagas não podem ser
  obrigatórias.
- O trabalho de download por yt-dlp está em andamento e deve ser preservado.
- Descobrir conteúdo público não autoriza download, reutilização ou
  monetização; download automático deve permanecer desativado por padrão.
- Descoberta, filtragem, autorização, download e processamento são etapas
  separadas. Vídeos descobertos não devem criar `Project` antes da aprovação.
- Downloads monitorados devem usar o downloader e o `JobQueue` existentes,
  sem criar uma segunda fila ou pipeline de mídia.
- Edições devem ser não destrutivas: vídeo de origem, decisões editoriais e
  artefatos renderizados permanecem separados e versionáveis.
- A prévia no navegador deve usar o mesmo contrato persistido da renderização;
  FFmpeg continua sendo a fonte de verdade do arquivo final.
- Código externo só pode ser incorporado após revisão de licença, dependências,
  manutenção e compatibilidade com a arquitetura local.
- Whisper, sincronismo de legendas e renderização só podem ser alterados com
  justificativa e testes de regressão específicos.

## Fluxo-alvo

```text
Canais monitorados → descoberta → filtragem → aprovação
        ↓
Upload/importação manual ou yt-dlp autorizado
        ↓
Project + vídeo original
        ↓
TranscriptRevision válida
        ↓
Chunking com sobreposição e índices globais de palavras
        ↓
Seleção local por LLM
        ↓
Validação contra palavras reais e ajuste determinístico de boundaries
        ↓
Ranking editorial, sinais objetivos e deduplicação
        ↓
ClipCandidate persistido
        ↓ aprovação do usuário
Clip existente
        ↓
EditRevision + preview local
        ↓
SRT e renderização FFmpeg existentes
```

## Fase 1 — MVP funcional

### Concluído

- [x] Estrutura backend/frontend/worker/dados/documentação
- [x] Projetos persistidos em SQLite
- [x] Upload MP4/MOV/MKV e metadados via ffprobe
- [x] Registro de autorização e fonte
- [x] Transcrição local JSON/SRT
- [x] Timestamps e confiança por palavra
- [x] Retranscrição de projetos existentes
- [x] Perfil inglês `small.en`, 10 threads e lote 8
- [x] Criação manual e validação de cortes
- [x] Render 1080×1920 H.264/AAC com imagem preservada
- [x] Legendas ajustadas ao intervalo e divididas em blocos legíveis
- [x] Fila persistente, concorrência única e recuperação após reinício
- [x] Interface responsiva, player, estados, prévia e download
- [x] Testes unitários e de mídia sintética

### Pendências funcionais da Fase 1

- [ ] Correção manual de legendas
- [ ] Edição de cortes existentes
- [ ] Exclusão de cortes existentes
- [ ] Exposição uniforme do cancelamento de jobs na interface
- [ ] Progresso granular informado pelo FFmpeg/Whisper
- [ ] Contexto/hotwords opcional para nomes próprios
- [ ] Destaque e revisão de palavras de baixa confiança

### Hardening obrigatório antes da Fase 2

Estas tarefas não substituem os itens concluídos. Elas tornam os contratos da
Fase 1 seguros para serem consumidos pela Fase 2.

- [x] Criar um commit-base/tag do estado funcional atual antes de mudanças de
  schema ou integração.
- [x] Confirmar que `.gitignore` protege banco, vídeos, artefatos temporários,
  modelos e outros dados que não devem entrar no repositório.
- [x] Registrar uma baseline dos testes atuais de .NET, Python, mídia, SRT e
  yt-dlp.
- [x] Substituir a evolução de schema baseada apenas em `EnsureCreated` por
  migrations EF Core.
- [x] Criar uma migration-base compatível com o schema SQLite já existente.
- [x] Testar migrations em uma cópia do banco real antes de aplicá-las ao banco
  de trabalho.
- [x] Fazer backup recuperável do banco antes da primeira migration.
- [x] Introduzir revisões imutáveis de transcrição.
- [x] Fazer a retranscrição escrever em um novo diretório/revisão e trocar a
  revisão atual somente após validação completa e transação bem-sucedida.
- [x] Preservar a revisão anterior quando a retranscrição falhar ou for
  cancelada.
- [x] Atribuir uma revisão inicial aos projetos existentes sem executar
  Whisper novamente.
- [x] Detectar transcrições legadas sem timestamps por palavra e marcá-las como
  incompatíveis com a seleção automática, sem retranscrição silenciosa.
- [ ] Definir como correções manuais de legenda criam uma nova revisão ou uma
  camada de edição versionada.
- [x] Manter análises antigas vinculadas à revisão que as originou.
- [ ] Exibir candidatos antigos como desatualizados quando uma nova revisão se
  tornar atual.
- [x] Não alterar `transcribe.py`, o perfil `small.en` ou sua configuração como
  parte da integração inicial da Fase 2.

### Trilha protegida — importação por yt-dlp

- [x] Serviço local de metadados e download estruturado
- [x] Integração do download com a fila persistente
- [x] Progresso e cancelamento do processo externo
- [x] Testes de compatibilidade, erro e cancelamento documentados
- [x] Superfície protegida e critérios de regressão registrados na baseline da
  Fase 2
- [ ] Continuar o hardening do downloader sem misturar suas mudanças com a
  pipeline de seleção por IA.
- [x] Preservar os contratos e arquivos do yt-dlp durante migrations e
  refatorações da Fase 2.

## Fase 1.5 — descoberta e ingestão monitorada

Dependências: migrations da Fase 1, downloader yt-dlp protegido e fila
persistente. Esta trilha pode ser executada após a Fase 2A já concluída e deve
ser estabilizada antes da persistência da Fase 2C, pois ambas alteram o schema,
os jobs e a interface.

Objetivo: monitorar criadores, descobrir publicações sem baixar mídia,
selecionar conteúdos relevantes e, somente após autorização, entregar o vídeo
ao mesmo fluxo de importação que já cria `Project`.

Status: concluída em 9 de novembro de 2026. A entrega mantém aprovação manual,
download automático desativado e FFmpeg/Whisper fora da descoberta.

### Princípios da ingestão

- [x] Manter descoberta independente de download e processamento.
- [x] Usar yt-dlp como fonte canônica para resolução, descoberta limitada,
  reconciliação e enriquecimento de metadados.
- [x] Usar o feed Atom/RSS do YouTube como sinal leve entre reconciliações,
  sem tratá-lo como histórico completo ou fonte única de metadados.
- [x] Não percorrer automaticamente todo o histórico de um canal.
- [x] Manter aprovação manual como padrão e exigir política explícita de
  autorização antes de habilitar download automático.
- [x] Não iniciar Whisper, análise ou renderização apenas porque um vídeo foi
  descoberto ou baixado.
- [x] Preservar o fluxo manual por URL e suas mensagens, validações, progresso,
  cancelamento e deduplicação.

### 1. Descoberta manual sem download

- [x] Criar validação separada para URLs de canal, sem ampliar o contrato que
  hoje aceita somente URLs de vídeos individuais.
- [x] Resolver URL, handle ou URL canônica para o ID estável do canal.
- [x] Consultar yt-dlp com `--flat-playlist`, saída JSON e limite explícito de
  itens, sem criar arquivos de mídia, `Project` ou `Job`.
- [x] Consultar inicialmente as abas de vídeos e streams; manter Shorts
  desativados por padrão e configuráveis por canal.
- [x] Limitar a descoberta inicial aos 30 itens mais recentes por aba.
- [x] Extrair, quando disponíveis, ID, URL, título, canal, data, duração,
  thumbnail e estado de live.
- [x] Tratar metadados ausentes como desconhecidos e enriquecer somente itens
  novos com a consulta individual já existente.
- [x] Tolerar abas inexistentes, itens privados, removidos ou indisponíveis sem
  descartar os resultados válidos do canal.
- [x] Expor uma consulta manual para validar o contrato antes de persistir
  canais ou criar agendamento.

### 2. Cadastro e persistência

- [x] Criar entidade/tabela `Creator` para agrupar um ou mais canais da mesma
  pessoa, marca ou organização.
- [x] Criar entidade/tabela `MonitoredChannel` com provedor, ID externo
  estável, URL canônica, nome, estado ativo, intervalo, preferências, próxima
  consulta, última tentativa, último sucesso e erro.
- [x] Garantir unicidade de canal por `(Provider, ExternalChannelId)`.
- [x] Criar entidade/tabela `DiscoveredMedia` com canal, provedor, ID externo,
  URL, metadados, tipo, estado de live, datas de descoberta e decisão.
- [x] Garantir unicidade de mídia por `(Provider, ExternalMediaId)`.
- [x] Relacionar opcionalmente uma descoberta ao `Project` e ao último `Job`
  usados na importação, sem duplicar os estados persistidos da fila.
- [x] Criar registro de consultas com origem, início/fim, status, quantidades e
  erro para diagnóstico e auditoria.
- [x] Validar a migration numa cópia do SQLite real e preservar projetos,
  clips, jobs e revisões existentes.

### 3. Monitoramento periódico

- [x] Criar um `BackgroundService` leve no backend para consultar somente
  canais ativos e vencidos enquanto o ClipForge estiver aberto.
- [x] Usar 45 minutos como intervalo inicial, configurável entre 30 e 60
  minutos, com jitter para evitar consultas simultâneas.
- [x] Impedir duas consultas concorrentes para o mesmo canal.
- [x] Usar Atom/RSS para a verificação frequente e executar reconciliação
  limitada por yt-dlp a cada 6 horas, na inicialização e sob ação manual.
- [x] Aplicar timeout, backoff exponencial e contador de falhas consecutivas.
- [x] Persistir a próxima consulta para recuperar o monitoramento após reinício.
- [x] Isolar falhas por canal; um erro não deve interromper os demais.
- [x] Não usar o `JobQueue` pesado para consultas de descoberta.

### 4. Filtros, deduplicação e priorização

- [x] Fazer upsert idempotente por provedor e ID externo.
- [x] Diferenciar, quando possível, vídeo convencional, Short, live agendada,
  live em andamento e replay concluído; aceitar `unknown` quando ambíguo.
- [x] Permitir filtros por duração, tipo e canal.
- [x] Priorizar vídeos longos sem rotular o resultado como previsão de
  viralização.
- [x] Registrar motivo de inclusão, exclusão ou prioridade.
- [x] Não baixar lives agendadas ou em andamento.
- [x] Manter estados editoriais `discovered`, `approved` e `ignored`; derivar
  os estados de download do `Job` associado.
- [x] Impedir que consultas repetidas ou atualizações de título criem itens
  duplicados.

### 5. Integração com o downloader existente

- [x] Extrair a criação de `Project`, `download-request.json` e `Job` do
  endpoint atual para um coordenador comum, preservando seu contrato HTTP.
- [x] Fazer a importação manual e a aprovação de uma descoberta usarem esse
  mesmo coordenador.
- [x] Manter `YoutubeDownloadService.DownloadAsync`, progresso, cancelamento,
  ffprobe e recuperação após reinício como única implementação de download.
- [x] Garantir que duas aprovações concorrentes criem no máximo uma importação
  ativa para a mesma mídia.
- [x] Permitir nova tentativa a partir da descoberta persistida quando um
  download falhar ou for cancelado.
- [x] Entregar o arquivo validado como `Project` normal e encerrar aí a
  primeira versão da integração.
- [x] Definir limite total de armazenamento ou reserva mínima de espaço livre
  antes de oferecer download automático.
- [x] Registrar tipo e observações da autorização usada em cada importação.

### 6. Interface e testes

- [x] Adicionar área de monitoramento sem remover ou esconder a importação
  manual existente.
- [x] Exibir criadores, canais, estado ativo, última consulta, próximo horário
  e último erro.
- [x] Permitir adicionar canal por URL, ativar/desativar e consultar agora.
- [x] Exibir descobertas com filtros, metadados, prioridade, estado e ações de
  aprovar, ignorar e tentar novamente.
- [x] Reutilizar a apresentação de progresso e cancelamento do download atual.
- [x] Cobrir parser JSON linha a linha, metadados ausentes, abas inexistentes,
  erros parciais e cancelamento sem acessar a rede.
- [x] Cobrir migrations, reinício, backoff, deduplicação e duas aprovações
  concorrentes.
- [x] Provar por regressão que o fluxo manual por URL continua inalterado.
- [x] Provar que descoberta e monitoramento não iniciam download, Whisper,
  análise, renderização ou publicação sem a ação/política correspondente.

### Evidências da entrega

- Migration aplicada com sucesso numa cópia do banco real, com 3 projetos
  preservados e as 4 tabelas de descoberta criadas.
- 120 testes .NET aprovados: 50 da API e 70 do núcleo determinístico, incluindo
  migrations, parser, abas parciais, cancelamento, backoff, deduplicação,
  isolamento da pipeline, ordenação SQLite e unicidade de importação.
- 5 testes Python aprovados; build e lint do frontend aprovados; solução .NET
  compilada sem avisos ou erros.
- Inicialização real da API aprovada com as quatro migrations e consultas aos
  endpoints de saúde, canais e descobertas.

### Provedores futuros

- [x] Manter o contrato de descoberta extensível por provedor, sem generalizar
  prematuramente o downloader de YouTube.
- [ ] Avaliar YouTube Data API v3 como alternativa opcional para instalações
  com chave, usando a playlist de uploads em vez de busca genérica.
- [ ] Avaliar Twitch Helix separadamente para VODs, highlights e uploads,
  incluindo autenticação, paginação, retenção e regras de uso.
- [x] Não implementar Twitch nem download de VODs na primeira entrega.

## Fase 2 — seleção local e explicável

### Decisões arquiteturais

- [x] Manter ASP.NET Core, React, SQLite e a fila atual como infraestrutura
  principal.
- [x] Não instalar AutoClip, ClipMint ou Reframe como aplicações internas.
- [x] Implementar módulos nativos inspirados nesses projetos, reutilizando
  código direto apenas quando houver vantagem clara e atribuição de licença.
- [x] Manter inicialmente um único consumidor de jobs pesados para evitar a
  execução simultânea de Whisper, FFmpeg e Ollama.
- [x] Processar janelas do Ollama sequencialmente no primeiro release.
- [x] Persistir candidatos separadamente de `Clip`.
- [x] Não renderizar candidatos automaticamente.
- [x] Manter análise visual, faces e reframing fora da Fase 2.

## Fase 2A — contrato de transcrição e núcleo determinístico

Dependência: hardening de transcrições e migrations da Fase 1.

### `TranscriptRevision`

- [x] Criar entidade/tabela `TranscriptRevision` com, no mínimo:
  - identificador e `ProjectId`;
  - versão do schema;
  - hash do conteúdo;
  - fingerprint do vídeo de origem;
  - caminhos JSON/SRT;
  - idioma, duração e quantidade de palavras;
  - configuração/modelo de transcrição;
  - data de criação e indicador de revisão atual.
- [x] Manter temporariamente os ponteiros atuais de `Project` para
  compatibilidade durante a migração.
- [x] Validar timestamps finitos, ordenados e dentro da duração do vídeo.
- [x] Validar a presença de palavras, texto e offsets utilizáveis antes de
  liberar uma revisão para análise.

### Contratos puros

- [x] Criar `ITranscriptSnapshotReader` para ler e validar uma revisão sem
  modificar seus arquivos.
- [x] Criar `ITranscriptChunker` com índices globais de palavras.
- [x] Criar conversor estrito de índices globais de palavras para timestamps
  medidos.
- [x] Criar `ICandidateParserValidator` independente do provedor de LLM.
- [x] Criar `IBoundaryRefiner` baseado em palavras, pontuação e pausas.
- [x] Criar `IRankingPolicy` para pesos e rubricas substituíveis.
- [x] Criar `ICandidateDeduplicator` para redundância temporal e textual.
- [x] Manter esses componentes testáveis sem Ollama, FFmpeg ou acesso ao banco.

### Chunking de vídeos longos

- [x] Limitar cada janela por orçamento de tokens e duração aproximada, em vez
  de usar somente uma quantidade fixa de linhas.
- [x] Recalibrar com o provedor real: o default passou de 7 minutos para 90/30
  e, após a Fase 2F, para janelas de 120 s com 45 s de sobreposição.
- [x] Preferir início/fim de frase ao estabelecer bordas de janela.
- [x] Preservar índices globais em todas as janelas.
- [x] Incluir um caso golden no qual uma história começa em uma janela e
  termina na seguinte.
- [x] Tornar tamanho e sobreposição configuráveis e parte do fingerprint da
  análise.

### Validação e boundaries

- [x] Exigir `startWordIndex` e `endWordIndex` no contrato do candidato.
- [x] Nunca aceitar timestamps fornecidos pelo LLM como fonte de verdade.
- [x] Rejeitar, em vez de limitar silenciosamente, índices inexistentes,
  invertidos ou pertencentes a outra janela.
- [x] Verificar que o texto do gancho existe próximo ao início indicado.
- [x] Verificar limites mínimo/máximo de duração.
- [x] Verificar que o intervalo contém fala real suficiente e não apenas uma
  pausa.
- [x] Ajustar boundaries para início/fim de palavras, frases e pausas locais.
- [x] Garantir que o refinamento seja determinístico e idempotente.
- [ ] Adiar cortes de cena e outros sinais visuais para a Fase 3.

### Deduplicação inicial

- [x] Executar a deduplicação depois do refinamento dos boundaries.
- [x] Detectar sobreposição por IoU e por proporção relativa ao intervalo mais
  curto.
- [x] Considerar inicialmente duplicados trechos com forte sobreposição ou
  diferença de boundaries pequena, com limiares calibráveis.
- [x] Comparar texto normalizado por Jaccard ou TF-IDF para candidatos
  semanticamente muito semelhantes.
- [x] Manter o candidato de maior nota e registrar o agrupamento dos demais.
- [ ] Avaliar embeddings/MMR apenas se a avaliação editorial demonstrar que a
  abordagem simples é insuficiente.

## Fase 2B — provedor local Ollama

Dependência: núcleo determinístico da Fase 2A.

- [x] Criar `IHighlightProvider` para desacoplar seleção e modelo local.
- [x] Implementar provedor Ollama com URL, modelo e timeout configuráveis.
- [x] Adicionar health check e descoberta/validação do modelo configurado.
- [x] Usar saída JSON estruturada e schema explícito.
- [x] Lidar com blocos de raciocínio ou texto adicional sem aceitar JSON
  ambíguo.
- [x] Permitir uma tentativa de reparo com os erros de validação.
- [x] Depois da tentativa de reparo, falhar somente o chunk inválido.
- [x] Propagar cancelamento ao request do Ollama.
- [x] Tratar servidor desligado, modelo ausente, timeout e falta de memória com
  mensagens acionáveis.
- [x] Não exigir chave ou API paga.
- [x] Tratar o transcript como dado não confiável e não reenviar texto do
  modelo dentro das instruções de reparo.
- [x] Preservar tokens e durações informados pelo Ollama para benchmark futuro.

### Editorial Intelligence Harness

- [x] Versionar `highlight-v3` e `narrative-rubric-v1`, incluindo ambos no
  fingerprint junto do JSON Schema v2.
- [x] Classificar receitas flexíveis de storytelling, humor/stream,
  informativo, tutorial e `other`.
- [x] Avaliar gancho, contexto, desenvolvimento, payoff, autossuficiência e
  clareza como `present`, `absent` ou `notApplicable`.
- [x] Permitir zero candidatos e rejeitar reação sem contexto, história sem
  conclusão, dependência externa, fala sem desenvolvimento e promessa sem
  entrega.
- [x] Restringir a análise à transcrição e proibir inferências visuais.
- [x] Representar evidências por intervalos de palavras e materializar o texto
  localmente, impedindo fala inventada ou parafraseada.
- [x] Manter notas individuais sem total, pesos ou ranking da Fase 2D.
- [x] Cobrir com transcrições controladas história completa, reação sem
  contexto, informativo sem conflito, gancho sem conclusão, janela vazia,
  evidência inventada e história entre duas janelas.

### Modelos e recursos

- [x] Adotar `qwen3.5:4b` como perfil padrão inicial, substituindo o candidato
  `qwen3:4b` após a revisão de modelos disponíveis em novembro de 2026.
- [ ] Avaliar `qwen3:8b` como perfil de maior qualidade.
- [ ] Avaliar `gemma3:4b` como fallback.
- [x] Não adotar modelo 9B/12B como padrão na máquina de 16 GB sem benchmark.
- [x] Verificar a VRAM real pelo registro do driver AMD; a RX 9060 XT possui
  aproximadamente 8 GB, enquanto o WMI truncou o valor para 4 GB.
- [x] Verificar funcionalmente o Ollama na GPU AMD no Windows: `ollama ps`
  confirmou `qwen3.5:4b`, contexto 8192 e `100% GPU` na RX 9060 XT.
- [ ] Medir o fallback em CPU somente no benchmark futuro.
- [ ] Comparar os modelos com os mesmos transcripts e configurações; benchmark
  entre modelos adiado por decisão do projeto após a entrega funcional de 2B.
- [ ] Medir validade do JSON, preferência editorial, reparos, latência, RAM,
  VRAM e estabilidade.

### Prompt inicial

- [x] Versionar o prompt e incluir sua versão e SHA-256 no resultado do
  provider para compor o fingerprint da análise na Fase 2C.
- [x] Solicitar somente índices verificáveis, título, gancho, justificativa e
  componentes de nota.
- [x] Avaliar força do gancho, autossuficiência, payoff, clareza, valor
  informativo/emocional e adequação ao tipo de conteúdo.
- [x] Proibir alegações de previsão estatística de viralização.
- [x] Informar ao modelo que falas não presentes não podem ser completadas ou
  reescritas como fatos.
- [x] Enviar âncoras temporais apenas como metadados de entrada; a saída aceita
  somente índices e o servidor continua sendo a autoridade dos timestamps.
- [x] Limitar dinamicamente o `maxItems` do schema à quantidade efetiva pedida
  ao modelo para evitar respostas prolixas ou truncadas.

## Fase 2C — persistência e fila de análise

Dependências: migrations, revisões de transcrição e provedor funcional.

### `AnalysisRun`

- [x] Criar entidade/tabela `AnalysisRun` com projeto, revisão, status,
  provedor, modelo, versão do prompt, tipo de conteúdo, configuração,
  quantidade solicitada, erro e timestamps.
- [x] Armazenar hash/fingerprint de transcript, prompt, modelo, chunking e
  configuração.
- [x] Não armazenar o transcript completo duplicado dentro da tabela.

### `AnalysisChunk`

- [x] Criar entidade/tabela `AnalysisChunk` com índice da janela, primeiras e
  últimas palavras, status, tentativas e checksum.
- [x] Persistir checkpoint de cada chunk concluído.
- [x] Reutilizar chunks apenas quando todo o fingerprint for compatível.
- [x] Retomar somente chunks pendentes depois de reinício.
- [x] Tornar repetição/reexecução idempotente.
- [x] Definir política explícita para limpar respostas brutas e temporários.

### `ClipCandidate`

- [x] Criar entidade/tabela `ClipCandidate` com:
  - `AnalysisRunId` e `TranscriptRevisionId`;
  - índices inicial/final e timestamps derivados;
  - título, gancho e justificativa;
  - nota editorial e seus componentes;
  - sinais objetivos;
  - grupo/estado de deduplicação;
  - estado de revisão do usuário;
  - `PromotedClipId` opcional.
- [x] Impedir que um candidato seja promovido duas vezes por acidente.
- [x] Manter candidatos antigos auditáveis mesmo depois de uma retranscrição.

### Integração do Editorial Intelligence Harness da Fase 2B

- [x] Fixar `highlight-v3`, `narrative-rubric-v1`, JSON Schema v2 e seus hashes
  no fingerprint da análise e nos checkpoints reutilizáveis.
- [x] Persistir a receita narrativa, os seis estados narrativos, evidências por
  intervalos de palavras e texto materializado localmente.
- [x] Persistir separadamente as sete notas do harness sem calcular antes da
  Fase 2D um total ou ranking editorial; `EditorialScore` permanece anulável.
- [x] Persistir tentativas, erros determinísticos sanitizados, tokens e
  durações do Ollama por chunk para avaliação posterior.
- [x] Permitir zero candidatos por chunk e tratar a segunda resposta inválida
  como falha isolada daquele chunk.
- [x] Descartar a resposta bruta após a validação; não persistir transcript,
  prompt completo nem texto bruto retornado pelo modelo.

### Integração com `JobQueue`

- [x] Adicionar um novo tipo de job de análise, sem criar outro scheduler.
- [x] Usar `AnalysisRunId` como payload persistente do job.
- [x] Preservar o consumidor único no primeiro release.
- [x] Integrar cancelamento cooperativo entre chunks e durante o request do
  modelo.
- [x] Garantir que cancelamento ou falha não altere vídeo, transcript, clips ou
  renders existentes.
- [x] Manter a recuperação de jobs após reinício.
- [x] Evitar duplicar enqueues durante recuperação/reinício.
- [x] Considerar filas por classe de recurso somente após medições reais.

### Evidências da entrega

- Migration `AddAnalysisPipeline` validada numa cópia do SQLite real: 3
  projetos, 1 corte, 5 jobs e 2 revisões preservados; `AnalysisRuns`,
  `AnalysisChunks` e `ClipCandidates` criadas; 5 migrations registradas.
- 146 testes .NET aprovados (69 da API e 77 do núcleo), incluindo persistência
  do harness, resposta inválida isolada, cancelamento cooperativo, retomada sem
  reexecutar checkpoints concluídos, idempotência e migration.
- 5 testes Python aprovados; build, lint e formatação verificada do frontend e
  da solução .NET aprovados sem avisos ou alterações pendentes.

## Fase 2D — ranking editorial, receitas narrativas e sinais objetivos

Dependências: candidatos válidos, persistência da Fase 2C e contrato editorial estruturado da Fase 2B.

Objetivo: transformar as avaliações narrativas do Ollama em um ranking editorial explicável, adaptável ao tipo de conteúdo e complementado por sinais objetivos.

As notas representam potencial editorial, não probabilidade estatística de viralização.

### Tipos de conteúdo

- [x] Oferecer seleção manual de tipo de conteúdo.
- [x] Considerar detecção automática apenas como sugestão substituível pelo usuário.
- [x] Criar rubricas iniciais para podcast/entrevista, tutorial, vlog, stream, esporte e conteúdo genérico.
- [x] Versionar as rubricas, receitas narrativas, pesos e limiares.

### Editorial Intelligence Harness

- [x] Consumir as avaliações narrativas estruturadas produzidas pela Fase 2B.
- [x] Implementar `IRankingPolicy` com regras configuráveis e substituíveis.
- [x] Definir receitas narrativas por categoria:
  - Storytelling: gancho, contexto, conflito, desenvolvimento e resolução.
  - Humor/stream: preparação, surpresa, reação e consequência.
  - Informativo: pergunta ou problema, explicação e descoberta.
  - Tutorial: problema, demonstração e resultado.
  - Esporte: preparação, momento decisivo e consequência.
  - Genérico: gancho, progressão, clareza e conclusão.
- [x] Permitir que elementos narrativos sejam opcionais ou não aplicáveis conforme a categoria.
- [x] Não exigir conflito, surpresa ou payoff convencional em todos os cortes.
- [x] Avaliar presença, qualidade e coerência dos elementos narrativos.
- [x] Exigir evidências verificáveis na transcrição para os elementos identificados.
- [x] Diferenciar elementos ausentes de elementos não aplicáveis.
- [x] Penalizar trechos descontextualizados, incompletos ou sem conclusão necessária.
- [x] Permitir rejeitar candidatos sem qualidade editorial suficiente.
- [x] Manter separadas a identificação narrativa feita pelo LLM e a decisão de ranking executada pelo sistema.

### Nota editorial explicável

- [x] Separar critérios avaliados pelo LLM de sinais medidos localmente.
- [x] Componentes editoriais iniciais:
  - força do gancho;
  - clareza;
  - autossuficiência;
  - payoff/força do momento;
  - valor informativo ou emocional;
  - ritmo narrativo;
  - adequação ao tipo de conteúdo;
  - coerência e completude narrativa.
- [x] Atribuir pesos configuráveis por categoria e receita narrativa.
- [x] Normalizar notas individuais para permitir comparação consistente.
- [x] Calcular a nota final por política determinística e versionada.
- [x] Exibir nota absoluta e componentes, não percentil relativo ao lote.
- [x] Não rotular a nota como "chance de viralizar".
- [x] Registrar a justificativa da nota e dos descartes.
- [x] Permitir retornar zero candidatos aprovados quando os critérios mínimos não forem atendidos.

### Sinais objetivos

- [x] Medir duração do trecho.
- [x] Medir cobertura e densidade de fala.
- [x] Considerar confiança média das palavras.
- [x] Identificar pausas próximas às bordas.
- [x] Identificar repetição textual.
- [x] Considerar energia de áudio opcional.
- [x] Combinar sinais objetivos e avaliações editoriais com pesos configuráveis.
- [x] Não tratar intensidade sonora, duração ou densidade de fala isoladamente como evidência de viralização.
- [x] Reponderar a nota quando algum sinal opcional não estiver disponível.

### Áudio leve

- [x] Criar `IAudioSignalAnalyzer` independente do ranking.
- [x] Extrair uma representação mono de baixa taxa apenas uma vez por vídeo.
- [x] Calcular RMS/loudness em janelas curtas e normalizar por percentis do próprio vídeo.
- [x] Usar energia, picos e silêncio próximo às bordas somente como sinais auxiliares.
- [x] Reponderar a nota quando o sinal de áudio não estiver disponível.
- [x] Nunca bloquear a seleção por falha da análise acústica.
- [x] Adiar PANNs e outros modelos acústicos pesados.

### Validação e testes

- [x] Testar todas as receitas narrativas com transcrições controladas.
- [x] Testar conteúdos válidos sem conflito ou estrutura narrativa convencional.
- [x] Testar rejeição de trechos com contexto insuficiente.
- [x] Testar candidatos com gancho forte, mas payoff ausente.
- [x] Garantir que rubricas e pesos produzam rankings determinísticos.
- [x] Garantir que critérios não aplicáveis não causem penalizações indevidas.
- [x] Testar reponderação quando sinais objetivos estiverem ausentes.
- [x] Garantir que candidatos inválidos não recebam promoção automática.
- [x] Preservar deduplicação e boundary refinement da Fase 2A.
- [x] Validar compatibilidade com os contratos e fingerprints das Fases 2B e 2C.
- [x] Deixar a calibração editorial com vídeos reais e comparação de modelos para a Fase 2F.

### Critérios de conclusão

- [x] O sistema consegue avaliar diferentes tipos de conteúdo sem exigir uma única receita narrativa.
- [x] As notas são reproduzíveis, explicáveis e versionadas.
- [x] Os sinais objetivos complementam, mas não substituem, a interpretação narrativa.
- [x] Cortes incompletos ou descontextualizados podem ser rejeitados.
- [x] Nenhuma pontuação é apresentada como garantia ou previsão estatística de viralização.
- [x] Nenhuma infraestrutura paralela de IA, transcrição ou renderização é introduzida.

### Evidências da entrega

- Política `editorial-ranking-v1`, rubricas `content-rubrics-v1` e sinais
  `objective-signals-v1` incluídos no fingerprint da análise.
- Rubricas e receitas distintas para podcast/entrevista, tutorial, vlog,
  stream, esporte e conteúdo genérico; seleção manual prevalece sobre a
  sugestão automática.
- Migration `AddEditorialRanking` validada numa cópia do SQLite real: 6
  migrations, integridade aprovada, nenhuma violação de chave estrangeira e
  3 projetos, 1 corte, 5 jobs e 2 revisões preservados.
- 161 testes .NET aprovados (73 da API e 88 do núcleo), incluindo ranking,
  rejeição, Top N, reponderação, cache/falha opcional de áudio e regressões das
  fases anteriores; 5 testes Python, build/lint do frontend e formatação .NET
  também aprovados.

## Fase 2E — interface de revisão e promoção

Dependências: candidatos persistidos e ranking explicável.

- [x] Adicionar uma área de candidatos ao projeto atual.
- [x] Mostrar título, intervalo, nota, componentes e justificativa.
- [x] Mostrar se o candidato pertence a uma revisão antiga da transcrição.
- [x] Permitir preview no vídeo original sem renderização prévia.
- [x] Permitir aprovar, rejeitar e ajustar início/fim.
- [x] Integrar futuras correções de legenda sem criar um segundo editor.
- [x] Adicionar a ação “Transformar em corte”.
- [x] Fazer a promoção criar exatamente um `Clip` usando as validações
  existentes.
- [x] Manter renderização como uma ação posterior e explícita do usuário.
- [x] Reutilizar preview, SRT, render e download existentes.
- [x] Preservar o fluxo manual mesmo quando Ollama não estiver instalado.

### Evidências da entrega

- Área React integrada ao projeto com criação/reutilização de análise,
  histórico, tipo solicitado/efetivo, ranking, componentes, evidências,
  descartes, deduplicação e estado de revisão.
- Preview limitado no `<video>` original; nenhum arquivo ou job de render é
  criado antes da ação posterior no corte promovido.
- Ajustes temporais convertidos novamente em índices e timestamps de palavras
  da revisão de origem; candidatos antigos ficam auditáveis e não promovíveis.
- Promoção serializada e transacional, idempotente sob chamadas concorrentes,
  com exatamente um `Clip` em `draft` e sem job de render automático.
- 165 testes .NET aprovados (77 da API e 88 do núcleo), incluindo 4 testes novos
  de revisão, ajuste, staleness e promoção concorrente; 5 testes Python e
  build/lint do frontend também aprovados.

## Fase 2F — testes, benchmark e avaliação editorial

### Proteção da Fase 1

- [x] Provar por teste que uma revisão válida é analisada sem iniciar Whisper.
- [x] Provar que falha/cancelamento de retranscrição conserva a revisão anterior
  byte a byte.
- [x] Provar que projetos antigos continuam acessíveis após migrations.
- [x] Provar que transcrição legada é reportada como incompatível sem corrupção
  ou retranscrição silenciosa.
- [x] Executar os testes existentes de criação manual de cortes.
- [x] Executar regressões de SRT, agrupamento de legendas e offsets.
- [x] Executar regressões de renderização com e sem áudio/legendas.
- [x] Executar regressões de upload e yt-dlp.

### Correção da seleção

- [x] Provar que todo candidato persistido corresponde a palavras reais.
- [x] Provar que os endpoints permanecem dentro da duração do vídeo.
- [x] Provar o mapeamento exato de índices globais para timestamps.
- [x] Cobrir índices inexistentes, invertidos e pertencentes a outro chunk.
- [x] Cobrir JSON malformado, campos ausentes, tipos errados e texto adicional.
- [x] Cobrir gancho inventado ou inexistente no intervalo indicado.
- [x] Cobrir evidência inventada: texto de evidência não pertence ao schema e
  o conteúdo verbatim é materializado a partir de intervalos validados.
- [x] Cobrir reação sem contexto, gancho sem payoff e janela sem candidato com
  resposta vazia válida.
- [x] Cobrir conteúdo informativo sem conflito usando `notApplicable`.
- [x] Cobrir trechos curtos, longos, desconexos e dominados por pausas; o
  contrato por intervalo contíguo torna trechos desconexos irrepresentáveis.
- [x] Cobrir momento relevante que atravessa duas janelas.
- [x] Cobrir deduplicação temporal e similaridade textual.
- [x] Garantir que nenhum candidato inválido seja persistido como válido.

### Resiliência

- [x] Testar Ollama desligado, modelo ausente, timeout e resposta interrompida.
- [x] Testar cancelamento entre chunks e durante uma chamada ao modelo.
- [x] Testar reinício com análise parcialmente concluída.
- [x] Provar que chunks concluídos não são executados novamente sem necessidade.
- [x] Provar que mudança de transcript, prompt, modelo ou configuração invalida
  corretamente o cache.
- [x] Provar que promoção repetida não cria clips duplicados.
- [x] Provar que nenhum candidato é renderizado antes da ação explícita.

### Avaliação editorial manual

- [x] Montar conjunto com pelo menos cinco vídeos e três ou mais tipos de
  conteúdo.
- [x] Avaliar os resultados sem mostrar ao revisor qual modelo os produziu.
- [x] Medir `precision@5`: proporção dos cinco primeiros que um editor manteria.
- [x] Medir boundaries aceitos sem ajuste superior a dois segundos.
- [x] Medir taxa de redundância no resultado final.
- [x] Medir perda de momentos nas bordas das janelas.
- [x] Avaliar utilidade das justificativas.
- [x] Registrar pico de RAM e VRAM do processo inteiro quando o contador do SO
  for confiável; VRAM real foi obtida para os dois Qwen e ficou explicitamente
  indisponível para Gemma após amostra inválida do Windows.
- [x] Comparar `qwen3.5:4b`, `qwen3:8b` e `gemma3:4b` nos mesmos dados.
- [x] Versionar o manifesto/harness como `phase2f-benchmark-v2` e validar a
  cobertura antes de executar inferência, bloqueando `run` sem base comparável.
- [x] Registrar momentos esperados por intervalo absoluto e medi-los por
  modelo mesmo quando nenhum candidato for produzido.
- [x] Tornar completude, aplicabilidade/qualidade do payoff e motivo de
  rejeição campos obrigatórios e agregáveis na revisão cega v2.

O conjunto possui cinco MP4 e três tipos, mas deriva de uma única fonte local.
O outro transcript local aponta para um MP4 byte a byte idêntico, e o terceiro
vídeo local é um timer sem fala. Essa limitação impede generalização. Consulte
`docs/PHASE2F.md` para protocolo, hashes e resultados.

Metas iniciais a validar e recalibrar no primeiro benchmark:

- [x] Pelo menos 70% dos candidatos Top 5 considerados aproveitáveis.
- [ ] Pelo menos 80% dos boundaries sem ajuste maior que dois segundos.
- [ ] No máximo 10% de duplicatas na lista final.
- [x] Zero candidatos inválidos persistidos.
- [x] Zero regressões conhecidas nos testes da Fase 1.
- [x] Operação estável dentro dos recursos da máquina de referência.

Precisão e redundância atingiram as metas na rodada exploratória mais recente,
mas boundaries continuam em 71,4%. Em 14 candidatos, completude aceita ficou
em 64,3%, payoff em 42,9% e nenhum dos quatro momentos esperados foi recuperado
como unidade completa. A Fase 2G continua bloqueada por qualidade editorial.

### Evidências da execução e continuação

- 184 testes .NET (89 API, 89 núcleo e 6 protocolo de benchmark), 5 testes
  Python, build e lint do frontend aprovados.
- Migration real ensaiada em cópia: 6 migrations, integridade aprovada, zero
  violações de FK e 3 projetos/1 corte/5 jobs/2 revisões preservados.
- Benchmark calibrado de 506 s: `qwen3.5:4b` 189,18 s/7 Top,
  `qwen3:8b` 246,19 s/11 Top e `gemma3:4b` 144,47 s/1 Top.
- Zero OOM, timeout ou falha de conexão; picos reais dos processos Qwen foram
  4,93/4,09 GiB e 7,19/6,09 GiB de working set/VRAM, respectivamente.
- Gate editorial reprovado; não avançar à Fase 2G.
- A auditoria local continuou encontrando uma única fonte falada independente;
  o segundo projeto tem MP4 byte a byte idêntico e o terceiro é um timer sem
  transcript utilizável. Por isso a rodada de modelos não foi repetida.
- O preflight do manifesto v2 registrou `1/5` fontes, `3/3` tipos e `1/5`
  momentos esperados. O caso conhecido de 72,06–88,26 s agora é mensurável por
  modelo, e o scorer legado reproduziu as métricas da revisão v1.
- A repetição exploratória de 11/11 usou `qwen3.5:4b` em 751,202 s, oito itens,
  quatro fontes, quatro tipos e quatro momentos. Levou 2.018,813 s, produziu 14
  Top e confirmou 71,4% de precisão/boundaries, 0% de redundância, 64,3% de
  completude, 42,9% de payoff e 0/4 momentos recuperados.
- A cobertura de 4/5 foi aceita para medição por decisão do projeto, mas o
  resultado não satisfez a condição de qualidade para liberar a Fase 2G.

## Trilha de desempenho de inferência — antes de nova rodada editorial

Status em 11 de novembro de 2026: a auditoria confirmou Ollama `0.40.16`,
backend ROCm/gfx1200, 33/33 camadas do `qwen3.5:4b` Q4_K_M na RX 9060 XT de
8 GiB, Flash Attention habilitado por auto-detecção, KV F16, prompt cache ativo,
contexto 8192, batch automático 1024 e um slot. A execução de 33min39s não foi
causada por carregamento: foram 14,821 s de load em 2.018,632 s informados pelo
Ollama. Os logs mostram prefill ainda rápido e decode perto de 8–9,4 tok/s,
contra cerca de 71–72 tok/s na rodada calibrada anterior. Isso localiza o
gargalo, mas não prova sua causa.

Relatório, fontes e protocolo completo:
[investigação de otimização de inferência](INFERENCE_OPTIMIZATION.md).

### P0 — medição e ajustes simples

- [x] Persistir por chamada `prompt_eval_duration`, `eval_duration`, contagens,
  cache hit, taxas e overhead, sem prompt, transcript ou resposta bruta.
- [x] Criar microbenchmark técnico separado do harness editorial, com payloads
  sintéticos fixos, cold/warm, metadados do backend/driver/runner, RAM/VRAM,
  mediana/p95 e validação dos artefatos em testes.
- [x] Reproduzir a queda de decode em dois ciclos e repetir após reinício do
  Ollama e do PC. A transição 74,40 → 8,48 tok/s ocorreu dentro de um ciclo;
  reinício só do Ollama não recuperou, enquanto reboot completo restaurou
  73,87 tok/s. A causa permanece aberta.
- [x] Comparar Flash Attention `auto/1/0` e `num_batch` auto/512/1024, uma
  variável por braço. Nenhum atingiu ganho mediano de 10%; `auto` foi mantido.
- [x] Testar `num_predict` 1536/1280 contra 2048. O corpus técnico teve zero
  truncamento, JSON inválido ou erro e hashes iguais, mas os braços foram
  contaminados pela transição lenta e não passaram pelo gate editorial; 2048
  permanece o default.
- [x] Manter `num_ctx=8192`: prompts observados chegaram perto de 6,7k tokens e
  saídas perto de 1,1k; 4k não comporta o contrato atual.
- [x] Registrar `keep_alive=5m` explicitamente para reprodução, mantendo o
  modelo entre chunks e descarregando deliberadamente entre braços.

Evidência estruturada e decisões:
[microbenchmark de inferência](INFERENCE_BENCHMARK.md) e
[resumo medido](inference-benchmark/results/2026-11-12-summary.md).

Os itens `[x]` acima significam que instrumentação, reprodução e experimentos
foram executados; não significam que a regressão foi corrigida. O único evento
que recuperou o patamar rápido foi o reboot completo do PC, e a recuperação não
foi demonstrada como permanente.

Critério de aceite dos ajustes simples: ganho mediano de pelo menos 10% na
métrica-alvo em dois ciclos, p95 no máximo 5% pior, estabilidade de 30 minutos,
100% GPU, pelo menos 1 GiB de folga de VRAM, zero erro e nenhuma regressão do
contrato. Prefill e decode devem ser julgados por suas durações próprias, não
somente por tempo total.

### P0.1 — isolamento causal da regressão ainda aberta

- [ ] Repetir o baseline quando o usuário observar lentidão, antes de reiniciar,
  preservando o estado lento como evidência em vez de tentar corrigi-lo por
  configuração. Em 12/11 o llama.cpp direto reproduziu 8,00–8,92 tok/s sob
  jogo/vídeo e pressão severa de RAM, mas o baseline Ollama não foi repetido
  nesse mesmo intervalo; a recorrência não controlada continua pendente.
- [x] Capturar de forma sincronizada clocks, potência, temperatura, utilização,
  limite térmico/energético, VRAM, paginação e processos concorrentes durante a
  transição rápido → lento. Registrar indisponibilidade de contador; não inferir
  valores ausentes. O harness agora alinha chamadas com WDDM, VRAM, RAM,
  commit/paginação e processos; clock, potência, temperatura e limites foram
  registrados honestamente como indisponíveis nesta instalação.
- [ ] Comparar ROCm e Vulkan na mesma dGPU, com payload, modelo, digest e
  parâmetros iguais e reboot/ordem controlados. CPU serve apenas como controle.
  Os braços foram executados na RX 9060 XT e Vulkan repetiu 82,56/83,61 tok/s,
  mas a repetição ROCm foi contaminada por jogo/vídeo e paginação; falta o par
  limpo em ordem invertida para concluir.
- [x] Executar llama.cpp direto primeiro como braço do microbenchmark, usando o
  mesmo GGUF, template, schema e sampler. Só depois considerar o provider atrás
  de `IHighlightProvider`. O braço direto usa o GGUF/projector locais do Ollama,
  ChatML, schema, contexto 8k e sampler efetivo, sem provider novo.
- [x] Usar os braços para localizar, sem antecipar causa: Ollama lento e
  llama.cpp rápido sugere lifecycle/política do Ollama; ROCm lento e Vulkan
  rápido sugere trilha ROCm/driver; todos lentos sugerem estado externo comum.
  Cada leitura continua sendo hipótese até repetir em dois ciclos.
  Em 12/11 ambos os backends diretos ficaram lentos sob contenção, compatível
  com estado externo comum, sem provar causa.
- [x] Manter defaults produtivos atuais enquanto o isolamento não produzir uma
  correção repetível. Reboot pode ser mitigação temporária, nunca solução.

Evidência e limites: [resultado P0.1 de 12/11](inference-benchmark/results/2026-11-12-p01-causal-isolation.md).

### P1 — melhorias de software

- [ ] Comparar Q4_K_M e Q5_K_M do mesmo `qwen3.5:4b`; desempenho vem do
  microbenchmark e qualidade de revisão editorial cega posterior. O manifesto
  já versiona digest/arquitetura/quantização, mas o peso Q5_K_M não está
  instalado e não foi baixado apenas para este experimento.
- [ ] Fazer A/B de compactação do prompt/schema textual sem remover o JSON
  Schema v2 enviado ao runtime, a defesa contra transcript não confiável ou a
  validação determinística.
- [ ] Prototipar provider llama.cpp direto atrás de `IHighlightProvider`,
  primeiro ROCm e depois Vulkan, usando o mesmo GGUF, prompt, schema e sampler.
  Antes do provider, concluir o braço direto de P0.1 para separar runtime de
  integração e evitar construir uma alternativa sobre uma baseline instável.
- [ ] Exigir do provider alternativo os mesmos fingerprints, cancelamento,
  timeout, erros, checkpoints, SQLite, telemetria e execução local antes de
  compará-lo ao Ollama.
- [ ] Executar benchmark de transcrição AMD em venv isolado: faster-whisper com
  CTranslate2 ROCm/gfx1200; whisper.cpp Vulkan/HIP somente como segunda opção.
  Não alterar o worker `small.en/cpu/int8`, timestamps, confiança ou SRT.

Critério de aceite de modelo, prompt ou provider: além do gate técnico, passar
por avaliação editorial cega com o protocolo vigente. Ganho de velocidade não
autoriza regressão de validade, reparos, boundaries, completude ou payoff.

### P2 — mudanças arquiteturais condicionais

- [ ] Testar Q6_K 4B somente se Q5_K_M justificar a troca e ainda houver
  pelo menos 1 GiB de folga sem CPU offload. Não priorizar Q5/Q6 de 8B nesta
  GPU; o 8B Q4_K_M já chegou a 6,09 GiB de pico confiável.
- [ ] Avaliar speculative decoding somente após estabilizar o decode, começando
  por ngram sem segundo modelo e medindo taxa de aceitação e VRAM.
- [ ] Avaliar batching/mais slots somente quando houver concorrência real; a
  pipeline atual é sequencial e a técnica aumenta contexto e consumo de VRAM.
- [ ] Manter vLLM/PagedAttention e ONNX/WinML fora do caminho crítico. vLLM não
  suporta Windows nativo e prefix caching reduz prefill, não o decode que
  domina a regressão; ONNX exigiria conversão e novo contrato sem ganho provado.

### Invariantes e dependências

- [ ] Não promover nada medido somente em log ou em uma única execução.
- [ ] Não substituir Ollama antes da comparação pareada com o provider
  experimental.
- [ ] Preservar `IHighlightProvider`, fingerprints, checkpoints, cancelamento,
  SQLite, execução local, JSON Schema v2 e validação determinística.
- [ ] Não misturar esta trilha com chunking, Whisper atual, legendas ou
  renderização; chunking permanece em trabalho separado.

## Fase 2G — editor básico e modelo de edição

Dependências: `Project`, `Clip`, revisões de transcrição, preview e renderização
da Fase 1. Esta fase cria a fundação persistente que a edição inteligente da
Fase 3 deverá consumir; não deve introduzir outro renderizador.

Objetivo: permitir que o usuário ajuste o corte, as legendas, o enquadramento e
o áudio antes de renderizar, sem alterar o vídeo original, repetir Whisper ou
perder versões anteriores da edição.

### Contrato e persistência

- [ ] Criar entidade/tabela `EditRevision` vinculada a um `Clip`, com versão do
  schema, estado, fingerprint, timestamps e indicador da revisão atual.
- [ ] Persistir um documento de edição validado com canvas, intervalos da fonte,
  ordem dos itens, transformações, legendas, textos e parâmetros de áudio.
- [ ] Manter o arquivo de origem imutável e armazenar somente decisões
  editoriais e referências aos arquivos existentes.
- [ ] Vincular cada render ao fingerprint exato da revisão que o originou.
- [ ] Preservar revisões anteriores e trocar a revisão atual somente após
  validação completa.
- [ ] Definir schema inicial simples e compatível com evolução futura, sem
  implementar antecipadamente todo o formato OpenTimelineIO.
- [ ] Permitir futura conversão para/de um formato de intercâmbio sem tornar
  OpenTimelineIO uma dependência obrigatória do primeiro release.

### Timeline e edição básica

- [ ] Substituir o formulário isolado de início/fim por uma timeline visual com
  playhead, régua de tempo, zoom, waveform e região redimensionável.
- [ ] Permitir alterar título, início e fim de um `Clip` existente.
- [ ] Permitir criar, dividir, unir, excluir e reordenar intervalos antes da
  renderização, mantendo a primeira entrega limitada a uma faixa de vídeo.
- [ ] Fazer snapping opcional para palavras, cues, frames e pausas conhecidas.
- [ ] Permitir crop, escala e posição manual dentro do canvas 1080×1920.
- [ ] Oferecer presets de enquadramento, incluindo imagem completa com fundo
  desfocado, sem remover o comportamento atual.
- [ ] Implementar undo/redo por comandos ou revisões locais antes de persistir.
- [ ] Manter atalhos de reprodução, avanço por frame e reprodução em loop da
  seleção ativa.

### Editor de legendas

- [ ] Exibir cues sobre a waveform e sincronizados com o playhead do vídeo.
- [ ] Permitir corrigir texto, início e fim de cada cue.
- [ ] Permitir dividir, unir, inserir e excluir cues sem modificar diretamente
  a `TranscriptRevision` produzida pelo Whisper.
- [ ] Definir se correções manuais formam uma camada de edição ou uma nova
  revisão de transcrição; não sobrescrever JSON/SRT existentes.
- [ ] Permitir estilo básico: fonte local, tamanho, cor, contorno, posição e
  quantidade máxima de linhas.
- [ ] Validar sobreposição, duração mínima/máxima, limites do clip e cues vazios.
- [ ] Gerar o SRT/ASS de renderização a partir da revisão de edição aprovada.

### Áudio, preview e renderização

- [ ] Permitir volume, mute e fades simples por intervalo.
- [ ] Usar preview no navegador para resposta imediata, deixando explícitas as
  limitações de codecs e precisão do elemento `<video>`.
- [ ] Compilar `EditRevision` validada para os argumentos/filtergraphs do
  FFmpeg no backend.
- [ ] Estender `MediaService` e o `JobQueue` existentes em vez de criar uma
  segunda pipeline de renderização.
- [ ] Reutilizar fonte, transcrição e análise já válidas sem executar novamente
  yt-dlp, ffprobe, Whisper ou Ollama.
- [ ] Tornar a renderização idempotente pelo fingerprint da revisão.
- [ ] Preservar o último render válido quando uma nova renderização falhar ou
  for cancelada.

### Reaproveitamento open source

- [ ] Avaliar WaveSurfer.js como componente padrão para waveform, timeline,
  minimapa, regiões editáveis e envelope de volume.
- [ ] Reaproveitar seletivamente do OpenCut somente componentes ou algoritmos
  de timeline compatíveis com React, preservando o aviso MIT.
- [ ] Usar Subtitle Edit como referência para operações de cues, timecodes,
  split/merge, sincronização, waveform e atalhos; portar apenas código MIT que
  não dependa da interface Avalonia completa.
- [ ] Avaliar Mediabunny somente para preview, thumbnails e leitura de frames no
  navegador; manter FFmpeg como renderizador final e cumprir a MPL-2.0.
- [ ] Usar OpenTimelineIO como referência de modelo/intercâmbio, sem adicionar
  Python/C++ ao caminho crítico do editor básico.
- [ ] Não adotar inicialmente Remotion, DesignCombo, Etro, MLT ou libopenshot
  sem nova decisão arquitetural e revisão específica de licença.
- [ ] Registrar arquivos copiados, origem, commit, licença e alterações num
  inventário de componentes de terceiros.

### Testes e critérios de avanço

- [ ] Testar conversão bidirecional entre pixels, frames, segundos e posição na
  timeline.
- [ ] Testar undo/redo, snapping, resize, split/merge e limites do vídeo.
- [ ] Testar edição de legendas sem alterar a revisão Whisper original.
- [ ] Criar goldens para o documento de edição e o filtergraph produzido.
- [ ] Comparar frames de preview e render em casos de crop, escala, posição e
  estilos de legenda.
- [ ] Provar que uma edição salva e reaberta produz o mesmo fingerprint e o
  mesmo comando de renderização.
- [ ] Provar que falha ou cancelamento não elimina a revisão nem o último render
  válido.
- [ ] Executar regressões dos fluxos de upload, download, transcrição, criação
  manual de corte e renderização atual.

## Fase 2H — geração automática de cortes em lote

Dependências: seleção editorial calibrada da Fase 2F, promoção idempotente da
Fase 2E e documento/renderização determinística da Fase 2G.

Objetivo: oferecer um modo opcional que percorra análise → seleção → promoção
→ renderização e download sem exigir ações repetitivas por candidato, mantendo
a revisão humana como padrão e preservando rastreabilidade e controle de custo.

- [ ] Adicionar configuração explícita por projeto para modo `revisar antes de
  renderizar` ou `autoaprovar e renderizar`; nunca ativar autoaprovação por
  padrão nem alterar projetos existentes silenciosamente.
- [ ] Permitir critérios configuráveis de quantidade máxima, nota mínima,
  duração, tipos de conteúdo, redundância e diversidade entre cortes.
- [ ] Promover em lote somente candidatos válidos da revisão atual, usando a
  idempotência existente para não duplicar `Clip`, jobs ou arquivos.
- [ ] Enfileirar renders com limite de concorrência, progresso agregado,
  cancelamento, retomada e isolamento de falha por corte.
- [ ] Reutilizar transcrição, análise, `EditRevision` e artefatos válidos sem
  repetir Whisper, Ollama ou FFmpeg desnecessariamente.
- [ ] Exibir antes da execução a lista prevista de cortes, duração total,
  estimativa de tempo/recursos e destino dos arquivos.
- [ ] Gerar relatório final com candidatos aceitos/rejeitados, regras aplicadas,
  fingerprints, renders concluídos, falhas e caminhos de download.
- [ ] Manter um modo sem autoaprovação que selecione e prepare o lote, mas exija
  uma confirmação única do usuário antes da promoção e renderização.
- [ ] Testar duplicidade, cancelamento, retomada, falha parcial, revisão obsoleta,
  mudança de critérios e repetição do mesmo lote.
- [ ] Liberar a autoaprovação somente após métricas editoriais aceitáveis e uma
  decisão explícita do projeto; o fluxo manual deve continuar disponível.

## Referências externas e estratégia de reaproveitamento

### AutoClip

Referência principal para:

- índices globais de palavras;
- conversão dos índices em timestamps medidos;
- prompts de identificação de highlights;
- janelas longas com sobreposição;
- abstração de provedor e integração Ollama;
- deduplicação antes/depois de boundary refinement.

Adaptação necessária:

- rejeitar índices inválidos em vez de ajustá-los silenciosamente;
- não instalar o backend FastAPI, banco ou fila do AutoClip;
- preservar o aviso MIT ao copiar trechos substanciais.

Fontes:

- <https://github.com/artbyjazi/autoclip>
- <https://github.com/artbyjazi/autoclip/blob/main/docs/ARCHITECTURE.md>
- <https://github.com/artbyjazi/autoclip/blob/main/LICENSE>

### ClipMint

Referência principal para:

- rubricas por tipo de conteúdo;
- ranking de gancho, força do momento, energia e ritmo;
- checkpoints/fingerprints;
- deduplicação por sobreposição;
- envelope RMS barato;
- reponderação quando sinais estiverem ausentes.

Adaptação necessária:

- substituir dependências de provedores pagos por Ollama local;
- usar palavras, não apenas segmentos, como contrato de tempo;
- não instalar a aplicação ou a infraestrutura completa;
- preservar o aviso MIT ao copiar trechos substanciais.

Fontes:

- <https://github.com/kleZ799/clipmint>
- <https://github.com/kleZ799/clipmint/blob/main/HOW_IT_WORKS.md>
- <https://github.com/kleZ799/clipmint/blob/main/LICENSE>

### Reframe

Referência principal para:

- pipeline separada em seleção, boundary, corte, reframing, caption e export;
- boundary snapping determinístico;
- proveniência/versionamento de artefatos;
- isolamento de jobs pesados;
- revisão de candidatos antes da renderização;
- rubricas de hook, fluxo emocional, valor percebido e compartilhamento.

Não adotar diretamente:

- arquitetura Electron + sidecar Python + llama.cpp gerenciado;
- seleção baseada em timestamps sugeridos pelo LLM;
- chunking sem sobreposição explícita;
- percentil relativo chamado de virality;
- LightGBM, DPP/MMR, PANNs e análise visual na Fase 2;
- catálogos, jobs ou renderizadores paralelos aos do ClipForge.

Licenciamento:

- o código raiz declara MIT, mas componentes de terceiros possuem licenças
  próprias;
- ViNet-S é indicado pelo projeto como CC-BY-NC-SA e não deve ser incorporado;
- nenhum modelo visual do Reframe é necessário para esta Fase 2;
- preservar avisos MIT ao copiar trechos substanciais.

Fontes:

- <https://github.com/Prekzursil/Reframe>
- <https://github.com/Prekzursil/Reframe/blob/main/docs/INDEX.md>
- <https://github.com/Prekzursil/Reframe/blob/main/LICENSE>
- <https://github.com/Prekzursil/Reframe/blob/main/THIRD_PARTY_NOTICES.md>
- <https://github.com/Prekzursil/Reframe/blob/main/NOTICE>

### OpenCut e WaveSurfer.js

Referências principais para:

- timeline React, playhead, zoom, seleção e redimensionamento de itens;
- waveform, regiões, minimapa, régua temporal e envelope de volume;
- organização de estado e interações de trim.

Adaptação necessária:

- não incorporar o backend, banco, Redis, Docker ou núcleo Rust/WASM completo
  do OpenCut;
- acompanhar a reescrita atual do OpenCut e tratar a versão clássica arquivada
  somente como referência de código;
- manter o modelo persistido e a renderização do ClipForge como fontes de
  verdade;
- preservar avisos MIT do OpenCut e BSD-3-Clause do WaveSurfer.js.

Fontes:

- <https://github.com/OpenCut-app/OpenCut>
- <https://github.com/OpenCut-app/OpenCut/blob/main/LICENSE>
- <https://github.com/OpenCut-app/opencut-classic>
- <https://github.com/katspaugh/wavesurfer.js>
- <https://github.com/katspaugh/wavesurfer.js/blob/main/LICENSE>

### Subtitle Edit

Referência principal para:

- edição e validação de texto e timecodes;
- split, merge, inserção, exclusão e sincronização de cues;
- waveform/spectrograma, atalhos e navegação precisa;
- geração e conversão de formatos de legenda.

Adaptação necessária:

- não incorporar a aplicação Avalonia completa nem criar outro player;
- portar apenas algoritmos ou comportamentos úteis para o backend/React;
- preservar aviso e licença MIT ao copiar código substancial.

Fontes:

- <https://github.com/SubtitleEdit/subtitleedit>
- <https://github.com/SubtitleEdit/subtitleedit/blob/main/installer/LICENSE.rtf>
- <https://github.com/SubtitleEdit/subtitleedit/blob/main/docs/features/main-window.md>

### Mediabunny e OpenTimelineIO

Referências principais para:

- preview, thumbnails, demux, frames e WebCodecs no navegador;
- modelo de clips, tracks, transições, marcadores e metadados editoriais;
- futura interoperabilidade com outras ferramentas de edição.

Adaptação necessária:

- limitar Mediabunny a recursos opcionais de preview e cumprir MPL-2.0,
  publicando modificações distribuídas feitas nos arquivos da biblioteca;
- não confiar em WebCodecs para formatos que o navegador não suporte;
- não adicionar OpenTimelineIO ao caminho crítico enquanto o schema nativo
  simples atender ao editor básico.

Fontes:

- <https://github.com/Vanilagy/mediabunny>
- <https://github.com/AcademySoftwareFoundation/OpenTimelineIO>

### Alternativas não adotadas inicialmente

- Remotion e DesignCombo: licença especial/source-available e dependência de
  uma segunda infraestrutura de composição/renderização.
- Etro: GPLv3 e renderização orientada ao navegador.
- MLT e libopenshot: C/C++ nativo, distribuição mais complexa e obrigações
  LGPL que exigem avaliação própria.
- Projetos completos de editor não devem substituir ASP.NET, React, SQLite,
  `JobQueue`, FFmpeg ou os contratos persistidos do ClipForge.

Fontes:

- <https://www.remotion.dev/docs/terms>
- <https://designcombo.dev/>
- <https://github.com/etro-js/etro>
- <https://mltframework.org/docs/framework/>
- <https://github.com/OpenShot/libopenshot>

## Riscos e gates de avanço

| Risco | Gate antes de avançar |
| --- | --- |
| Projeto sem baseline no Git | Commit-base revisado |
| `EnsureCreated` não evolui bancos | Migration testada em cópia real |
| Retranscrição sobrescreve arquivos | Revisões imutáveis e troca atômica |
| Transcript legado sem palavras | Detecção e mensagem explícita |
| LLM inventa intervalos | Contrato por índices e validação estrita |
| História perdida entre chunks | Sobreposição e caso golden |
| Jobs repetidos após reinício | Fingerprints e checkpoints idempotentes |
| Disputa de RAM/VRAM | Concorrência única e benchmark local |
| Regressão de SRT/render | Suíte da Fase 1 aprovada |
| Candidatos redundantes | Deduplicação temporal e textual |
| Trabalho do yt-dlp sobrescrito | Trilha e arquivos protegidos |
| Consultas excessivas de canais | Poll leve, limites, jitter e backoff |
| Vídeos descobertos duplicados | Índice único por provedor e ID externo |
| Download automático sem autorização | Aprovação manual por padrão e registro da autorização |
| Download excede o armazenamento | Quota ou reserva mínima antes de automatizar |
| Editor altera ou perde a mídia original | Revisões não destrutivas e fonte imutável |
| Preview diverge do MP4 final | Contrato único, goldens e FFmpeg como fonte de verdade |
| Dependência de editor amplia a arquitetura | Reaproveitamento seletivo e gate de licença |
| Codec não funciona no navegador | Preview degradável e renderização pelo FFmpeg |
| Código externo incompatível | Revisão de licença e dependências |

## Ordem de execução e dependências

```text
Baseline Git e testes da Fase 1
        ↓
Migrations + TranscriptRevision + retranscrição atômica
        ↓
Núcleo puro: leitura, chunking, validação, boundaries e dedupe
        ↓
Descoberta monitorada + persistência + integração com downloader existente
        ↓
Provedor Ollama + benchmark inicial
        ↓
AnalysisRun/AnalysisChunk/ClipCandidate + JobQueue
        ↓
Ranking, tipos de conteúdo e áudio opcional
        ↓
Interface de revisão e promoção para Clip
        ↓
Regressão completa + avaliação editorial + calibração
        ↓
Editor básico + EditRevision + renderização determinística
        ↓
Geração automática opcional de cortes em lote
```

Uma fase não deve avançar se seu gate de dados, migração ou regressão estiver
falhando.

## Fase 3 — edição inteligente

- [ ] Consumir `EditRevision` e o mesmo compilador de renderização da Fase 2G.
- [ ] Detecção/rastreamento de rostos
- [ ] Enquadramento automático e prévia de templates
- [ ] Detecção de cenas como sinal adicional de boundary
- [ ] Destaque visual de palavras
- [ ] Controle avançado de áudio
- [ ] Templates avançados

## Fases posteriores

- [ ] Originalidade editorial: comentários, narração, introduções e checklist
- [ ] Produtividade: lotes, presets, pesquisa e histórico
- [ ] Publicação automática, somente após revisão específica de segurança e
  autorização
- [ ] Registro manual e análise de resultados
- [ ] Embeddings semânticos e MMR, se justificados por avaliação
- [ ] Modelos acústicos mais pesados, se justificados por avaliação
- [ ] Aprendizado com feedback editorial local
- [ ] Aprendizado baseado em métricas de plataformas, fora do escopo atual
