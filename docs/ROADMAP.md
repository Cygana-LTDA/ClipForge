# Roadmap do ClipForge

Atualizado em 9 de novembro de 2026 após a análise da arquitetura atual e dos
projetos AutoClip, ClipMint e Reframe.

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
- Whisper, sincronismo de legendas e renderização só podem ser alterados com
  justificativa e testes de regressão específicos.

## Fluxo-alvo

```text
Upload/importação ou yt-dlp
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
SRT e renderização existentes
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
- [ ] Manter análises antigas vinculadas à revisão que as originou.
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

## Fase 2 — seleção local e explicável

### Decisões arquiteturais

- [ ] Manter ASP.NET Core, React, SQLite e a fila atual como infraestrutura
  principal.
- [ ] Não instalar AutoClip, ClipMint ou Reframe como aplicações internas.
- [ ] Implementar módulos nativos inspirados nesses projetos, reutilizando
  código direto apenas quando houver vantagem clara e atribuição de licença.
- [ ] Manter inicialmente um único consumidor de jobs pesados para evitar a
  execução simultânea de Whisper, FFmpeg e Ollama.
- [ ] Processar janelas do Ollama sequencialmente no primeiro release.
- [ ] Persistir candidatos separadamente de `Clip`.
- [ ] Não renderizar candidatos automaticamente.
- [ ] Manter análise visual, faces e reframing fora da Fase 2.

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
- [ ] Criar `IRankingPolicy` para pesos e rubricas substituíveis.
- [x] Criar `ICandidateDeduplicator` para redundância temporal e textual.
- [x] Manter esses componentes testáveis sem Ollama, FFmpeg ou acesso ao banco.

### Chunking de vídeos longos

- [x] Limitar cada janela por orçamento de tokens e duração aproximada, em vez
  de usar somente uma quantidade fixa de linhas.
- [x] Usar inicialmente janelas equivalentes a aproximadamente 6–8 minutos;
  o default atual é 7 minutos e será recalibrado com o contexto real do
  provedor na Fase 2B.
- [x] Usar sobreposição inicial de 60–90 segundos.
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

- [ ] Executar a deduplicação depois do refinamento dos boundaries.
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

- [ ] Criar `IHighlightProvider` para desacoplar seleção e modelo local.
- [ ] Implementar provedor Ollama com URL, modelo e timeout configuráveis.
- [ ] Adicionar health check e descoberta/validação do modelo configurado.
- [ ] Usar saída JSON estruturada e schema explícito.
- [ ] Lidar com blocos de raciocínio ou texto adicional sem aceitar JSON
  ambíguo.
- [ ] Permitir uma tentativa de reparo com os erros de validação.
- [ ] Depois da tentativa de reparo, falhar somente o chunk inválido.
- [ ] Propagar cancelamento ao request do Ollama.
- [ ] Tratar servidor desligado, modelo ausente, timeout e falta de memória com
  mensagens acionáveis.
- [ ] Não exigir chave ou API paga.

### Modelos e recursos

- [ ] Adotar `qwen3:4b` como candidato inicial ao perfil padrão.
- [ ] Avaliar `qwen3:8b` como perfil de maior qualidade.
- [ ] Avaliar `gemma3:4b` como fallback.
- [ ] Não adotar modelo 12B como padrão na máquina de 16 GB sem benchmark.
- [ ] Verificar a VRAM real por ferramenta/driver AMD; não confiar apenas no
  valor exposto pelo WMI.
- [ ] Verificar funcionalmente se o Ollama usa GPU AMD no Windows e medir o
  fallback em CPU.
- [ ] Comparar os modelos com os mesmos transcripts e configurações.
- [ ] Medir validade do JSON, preferência editorial, reparos, latência, RAM,
  VRAM e estabilidade.

### Prompt inicial

- [ ] Versionar o prompt e incluir sua versão no fingerprint da análise.
- [ ] Solicitar somente índices verificáveis, título, gancho, justificativa e
  componentes de nota.
- [ ] Avaliar força do gancho, autossuficiência, payoff, clareza, valor
  informativo/emocional e adequação ao tipo de conteúdo.
- [ ] Proibir alegações de previsão estatística de viralização.
- [ ] Informar ao modelo que falas não presentes não podem ser completadas ou
  reescritas como fatos.

## Fase 2C — persistência e fila de análise

Dependências: migrations, revisões de transcrição e provedor funcional.

### `AnalysisRun`

- [ ] Criar entidade/tabela `AnalysisRun` com projeto, revisão, status,
  provedor, modelo, versão do prompt, tipo de conteúdo, configuração,
  quantidade solicitada, erro e timestamps.
- [ ] Armazenar hash/fingerprint de transcript, prompt, modelo, chunking e
  configuração.
- [ ] Não armazenar o transcript completo duplicado dentro da tabela.

### `AnalysisChunk`

- [ ] Criar entidade/tabela `AnalysisChunk` com índice da janela, primeiras e
  últimas palavras, status, tentativas e checksum.
- [ ] Persistir checkpoint de cada chunk concluído.
- [ ] Reutilizar chunks apenas quando todo o fingerprint for compatível.
- [ ] Retomar somente chunks pendentes depois de reinício.
- [ ] Tornar repetição/reexecução idempotente.
- [ ] Definir política explícita para limpar respostas brutas e temporários.

### `ClipCandidate`

- [ ] Criar entidade/tabela `ClipCandidate` com:
  - `AnalysisRunId` e `TranscriptRevisionId`;
  - índices inicial/final e timestamps derivados;
  - título, gancho e justificativa;
  - nota editorial e seus componentes;
  - sinais objetivos;
  - grupo/estado de deduplicação;
  - estado de revisão do usuário;
  - `PromotedClipId` opcional.
- [ ] Impedir que um candidato seja promovido duas vezes por acidente.
- [ ] Manter candidatos antigos auditáveis mesmo depois de uma retranscrição.

### Integração com `JobQueue`

- [ ] Adicionar um novo tipo de job de análise, sem criar outro scheduler.
- [ ] Usar `AnalysisRunId` como payload persistente do job.
- [ ] Preservar o consumidor único no primeiro release.
- [ ] Integrar cancelamento cooperativo entre chunks e durante o request do
  modelo.
- [ ] Garantir que cancelamento ou falha não altere vídeo, transcript, clips ou
  renders existentes.
- [ ] Manter a recuperação de jobs após reinício.
- [ ] Evitar duplicar enqueues durante recuperação/reinício.
- [ ] Considerar filas por classe de recurso somente após medições reais.

## Fase 2D — ranking editorial e sinais objetivos

Dependência: candidatos válidos e persistência da Fase 2C.

### Tipos de conteúdo

- [ ] Oferecer seleção manual de tipo de conteúdo.
- [ ] Considerar detecção automática apenas como sugestão substituível pelo
  usuário.
- [ ] Criar rubricas iniciais para podcast/entrevista, tutorial, vlog, stream,
  esporte e conteúdo genérico.
- [ ] Versionar as rubricas e pesos.

### Nota explicável

- [ ] Separar critérios avaliados pelo LLM de sinais medidos localmente.
- [ ] Componentes editoriais iniciais:
  - força do gancho;
  - clareza;
  - autossuficiência;
  - payoff/força do momento;
  - valor informativo ou emocional;
  - ritmo narrativo;
  - adequação ao tipo de conteúdo.
- [ ] Sinais objetivos iniciais:
  - duração;
  - cobertura e densidade de fala;
  - confiança média das palavras;
  - pausas próximas às bordas;
  - repetição textual;
  - energia de áudio opcional.
- [ ] Exibir nota absoluta e componentes, não percentil relativo ao lote.
- [ ] Não rotular a nota como “chance de viralizar”.
- [ ] Registrar a justificativa da nota e dos descartes.

### Áudio leve e opcional

- [ ] Criar `IAudioSignalAnalyzer` independente do ranking.
- [ ] Extrair uma representação mono de baixa taxa apenas uma vez por vídeo.
- [ ] Calcular RMS/loudness em janelas curtas e normalizar por percentis do
  próprio vídeo.
- [ ] Usar energia, picos e silêncio próximo às bordas somente como sinais
  auxiliares.
- [ ] Reponderar a nota quando o sinal de áudio não estiver disponível.
- [ ] Nunca bloquear a seleção por falha da análise acústica.
- [ ] Adiar PANNs e outros modelos acústicos pesados.

## Fase 2E — interface de revisão e promoção

Dependências: candidatos persistidos e ranking explicável.

- [ ] Adicionar uma área de candidatos ao projeto atual.
- [ ] Mostrar título, intervalo, nota, componentes e justificativa.
- [ ] Mostrar se o candidato pertence a uma revisão antiga da transcrição.
- [ ] Permitir preview no vídeo original sem renderização prévia.
- [ ] Permitir aprovar, rejeitar e ajustar início/fim.
- [ ] Integrar futuras correções de legenda sem criar um segundo editor.
- [ ] Adicionar a ação “Transformar em corte”.
- [ ] Fazer a promoção criar exatamente um `Clip` usando as validações
  existentes.
- [ ] Manter renderização como uma ação posterior e explícita do usuário.
- [ ] Reutilizar preview, SRT, render e download existentes.
- [ ] Preservar o fluxo manual mesmo quando Ollama não estiver instalado.

## Fase 2F — testes, benchmark e avaliação editorial

### Proteção da Fase 1

- [ ] Provar por teste que uma revisão válida é analisada sem iniciar Whisper.
- [ ] Provar que falha/cancelamento de retranscrição conserva a revisão anterior
  byte a byte.
- [ ] Provar que projetos antigos continuam acessíveis após migrations.
- [ ] Provar que transcrição legada é reportada como incompatível sem corrupção
  ou retranscrição silenciosa.
- [ ] Executar os testes existentes de criação manual de cortes.
- [ ] Executar regressões de SRT, agrupamento de legendas e offsets.
- [ ] Executar regressões de renderização com e sem áudio/legendas.
- [ ] Executar regressões de upload e yt-dlp.

### Correção da seleção

- [ ] Provar que todo candidato persistido corresponde a palavras reais.
- [ ] Provar que os endpoints permanecem dentro da duração do vídeo.
- [x] Provar o mapeamento exato de índices globais para timestamps.
- [x] Cobrir índices inexistentes, invertidos e pertencentes a outro chunk.
- [x] Cobrir JSON malformado, campos ausentes, tipos errados e texto adicional.
- [x] Cobrir gancho inventado ou inexistente no intervalo indicado.
- [x] Cobrir trechos curtos, longos, desconexos e dominados por pausas; o
  contrato por intervalo contíguo torna trechos desconexos irrepresentáveis.
- [x] Cobrir momento relevante que atravessa duas janelas.
- [x] Cobrir deduplicação temporal e similaridade textual.
- [ ] Garantir que nenhum candidato inválido seja persistido como válido.

### Resiliência

- [ ] Testar Ollama desligado, modelo ausente, timeout e resposta interrompida.
- [ ] Testar cancelamento entre chunks e durante uma chamada ao modelo.
- [ ] Testar reinício com análise parcialmente concluída.
- [ ] Provar que chunks concluídos não são executados novamente sem necessidade.
- [ ] Provar que mudança de transcript, prompt, modelo ou configuração invalida
  corretamente o cache.
- [ ] Provar que promoção repetida não cria clips duplicados.
- [ ] Provar que nenhum candidato é renderizado antes da ação explícita.

### Avaliação editorial manual

- [ ] Montar conjunto com pelo menos cinco vídeos e três ou mais tipos de
  conteúdo.
- [ ] Avaliar os resultados sem mostrar ao revisor qual modelo os produziu.
- [ ] Medir `precision@5`: proporção dos cinco primeiros que um editor manteria.
- [ ] Medir boundaries aceitos sem ajuste superior a dois segundos.
- [ ] Medir taxa de redundância no resultado final.
- [ ] Medir perda de momentos nas bordas das janelas.
- [ ] Avaliar utilidade das justificativas.
- [ ] Registrar tempo por hora de vídeo, pico de RAM/VRAM e taxa de reparos.
- [ ] Comparar `qwen3:4b`, `qwen3:8b` e `gemma3:4b` nos mesmos dados.

Metas iniciais a validar e recalibrar no primeiro benchmark:

- [ ] Pelo menos 70% dos candidatos Top 5 considerados aproveitáveis.
- [ ] Pelo menos 80% dos boundaries sem ajuste maior que dois segundos.
- [ ] No máximo 10% de duplicatas na lista final.
- [ ] Zero candidatos inválidos persistidos.
- [ ] Zero regressões conhecidas nos testes da Fase 1.
- [ ] Operação estável dentro dos recursos da máquina de referência.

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
| Código externo incompatível | Revisão de licença e dependências |

## Ordem de execução e dependências

```text
Baseline Git e testes da Fase 1
        ↓
Migrations + TranscriptRevision + retranscrição atômica
        ↓
Núcleo puro: leitura, chunking, validação, boundaries e dedupe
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
```

Uma fase não deve avançar se seu gate de dados, migração ou regressão estiver
falhando.

## Fase 3 — edição inteligente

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
