# ClipForge — Roadmap de Produção Narrativa Automatizada

Status: roteiro em execução, com aprovações por marco\
Atualizado em: 28 de novembro de 2026\
Escopo: vídeos narrativos originais para YouTube, com aprovação humana e execução local sempre que viável

## 1. Objetivo e decisão de idioma

Este roadmap orienta a expansão do ClipForge para um modo separado de produção
de vídeos narrativos. O Marco 0C usa um corte vertical para testar capacidades
de edição que poderão ser reaproveitadas no modo narrativo. O piloto ocorre em
um projeto isolado, com mídia autorizada.

A decisão inicial de produto é produzir conteúdo para uma audiência global:

- roteiro final em inglês;
- narração em inglês, inicialmente com sotaque norte-americano neutro;
- legendas e metadados em inglês;
- fontes de pesquisa podem estar em qualquer idioma, mas cada afirmação usada no
  roteiro precisa manter vínculo com a fonte original;
- tradução, quando necessária, é uma transformação auditável e não substitui a
  fonte;
- outros idiomas e variantes de voz ficam fora do primeiro MVP.

Não será escolhida uma voz definitiva antes de um teste auditivo comparável.
Clareza, naturalidade, consistência entre segmentos e adequação ao formato do
canal têm prioridade sobre expressividade extrema ou clonagem de voz.

## 2. Resultado esperado

Ao final do MVP, o usuário deve conseguir:

1. organizar pautas e vídeos em um espaço de planejamento, a partir de uma ideia
   manual ou oportunidade, com roteiros, materiais e próximos passos;
2. encaminhar uma pauta aprovada a uma produção e acompanhar seu andamento;
3. exportar um pacote de pesquisa e importar um dossiê com fontes;
4. revisar e aprovar um roteiro em inglês;
5. gerar, ouvir e regenerar a narração por trecho;
6. pesquisar e aprovar imagens e vídeos de apoio;
7. revisar uma timeline composta por várias cenas;
8. renderizar um vídeo 16:9 com narração, música, movimentos simples e legendas;
9. exportar vídeo, thumbnail proposta, metadados e relatório de proveniência;
10. retomar o trabalho após reinício sem repetir etapas já concluídas.

O mesmo fluxo deve poder ser operado por uma pessoa ou por um agente de IA,
sempre sob os mesmos contratos, validações, permissões e gates. O agente pode
trabalhar em background pela API e por metadados estruturados ou usar a
interface no navegador quando a tarefa exigir julgamento visual. Esses dois
caminhos não podem produzir estados incompatíveis.

Publicação automática, clonagem de voz e otimização orientada por analytics não
fazem parte do primeiro MVP.

## 3. Princípios que permanecem obrigatórios

- Local-first: mídia, projetos, vozes geradas, caches e renders permanecem no
  computador do usuário.
- O GPT continua trocando dados com o ClipForge por arquivos versionados; não há
  chamada GPT no runtime.
- Entradas externas são validadas antes da persistência e nunca são reparadas
  silenciosamente.
- Roteiros, narrações, planos de cena e timelines usam revisões imutáveis.
- Preview e render consomem o mesmo documento de timeline.
- Cada ação externa mantém proveniência, custos observados e autorização.
- Aprovação de uma etapa não autoriza publicação.
- Projetos e bancos históricos continuam compatíveis.
- Um modelo de GPU por vez; a fila deve impedir concorrência incompatível entre
  TTS, geração de imagem, Whisper e render.
- Automação não elimina os gates humanos de tema, roteiro, voz, assets e vídeo
  final.
- Cada capacidade destinada a agentes é entregue junto com uma Skill versionada,
  criada ou atualizada na mesma mudança que implementa a capacidade.
- Skills e agentes usam a API local e os contratos públicos; não acessam SQLite
  diretamente nem contornam validações, estados ou aprovações.

## 4. Arquitetura-alvo

O modo narrativo deve ser um agregado novo, adjacente ao `Project` atual:

```text
Ideia manual ou Opportunity
    -> VideoPlan: pauta, rascunho, materiais e próximos passos
    -> aprovação do tema e encaminhamento explícito
ProductionProject
    -> ResearchDossierRevision
    -> aprovação factual
ScriptRevision
    -> aprovação editorial
NarrationRevision + NarrationSegments
    -> aprovação da voz
ScenePlanRevision + VisualAssets
    -> aprovação dos assets
TimelineRevision
    -> preview e render
PublicationPackage
    -> exportação
    -> publicação futura, sempre mediante nova aprovação
```

### 4.1. Entidades propostas

`VideoPlan`

- ID estável, título de trabalho, tema, objetivo, audiência, formato e idioma
  pretendidos. Série, prioridade, data-alvo e responsável podem ser adicionados;
- registros de planejamento incluem sinopse, roteiro em texto ou Markdown,
  notas, checklist, próximos passos e materiais com descrição e origem;
- vínculos opcionais para a oportunidade e para a produção criada da pauta;
- guardar a revisão do plano usada no encaminhamento. O roteiro de trabalho
  fica disponível no Marco 3 para revisão e aprovação editorial como
  `ScriptRevision`;
- a API oferece caminho de retorno da produção à pauta e leva ao projeto
  existente quando o mesmo encaminhamento é repetido.

`ProductionProject`

- título de trabalho, idioma, audiência, formato e duração-alvo;
- estado atual e ponteiros para as revisões aprovadas;
- separado do `Project` baseado em uma mídia original.

`Opportunity`

- fonte, termo, região, idioma, instante observado e métricas disponíveis;
- payload bruto preservado fora do banco;
- fingerprint para evitar duplicidade;
- avaliação humana e motivo da decisão.

`ResearchDossierRevision`

- fontes, datas de acesso e trechos usados;
- claims classificados como verificados, conflitantes, hipótese ou conteúdo
  criativo;
- vínculo de cada claim com uma ou mais fontes;
- lacunas e conflitos que exigem revisão.

`ScriptRevision`

- roteiro em inglês dividido em blocos narrativos;
- gancho, desenvolvimento, payoff e conclusão;
- pronúncia opcional de nomes e siglas;
- estimativa de duração;
- vínculo entre parágrafos e claims do dossiê.

`NarrationRevision` e `NarrationSegment`

- provider local, modelo, versão, voz e parâmetros;
- um segmento por parágrafo ou unidade regenerável;
- hash do texto normalizado e do perfil de voz;
- WAV imutável, duração medida e estado de validação;
- reutilização de segmentos cujo texto e perfil não mudaram.

`VisualAsset`

- arquivo local, hash, origem, autor, URL e fornecedor;
- licença observada, data da consulta e atribuição sugerida;
- restrições de uso e decisão humana;
- relação com cenas sem transformar o arquivo remoto em autoridade permanente.

`ScenePlanRevision`

- intervalo da narração, intenção visual e palavras-chave;
- assets candidatos, asset aprovado e fallback;
- movimento, crop, duração e transição sugeridos.

`TimelineRevision`

- documento único usado por preview e FFmpeg;
- resolução, frame rate e aspect ratio;
- cenas, camadas, áudio, música, legendas e transições;
- referências somente a revisões e assets imutáveis.

`PublicationPackage`

- vídeo, thumbnail, título, descrição e palavras-chave;
- disclosure de conteúdo sintético quando necessário;
- fontes e créditos;
- status de aprovação, sem publicar por conta própria.

### 4.2. Estratégia de frontend e editor long-form

O `ClipEditor` atual deve permanecer dedicado a cortes curtos de uma única
mídia. Estendê-lo diretamente para vídeos longos criaria uma interface difícil
de manter e misturaria dois modelos editoriais distintos.

O modo narrativo precisa de um design próprio, orientado primeiro ao roteiro e
às cenas, com duas visualizações sincronizadas:

- `Story view`: roteiro, blocos narrativos, claims, narração e cenas em ordem;
- `Timeline view`: trilhas de vídeo, narração, música, legendas e overlays.

A interface long-form deve considerar desde o início:

- timeline multitrilha virtualizada, sem renderizar milhares de elementos DOM;
- zoom temporal, scroll horizontal, snapping, ripple edit e seleção múltipla;
- thumbnails, waveform e proxies gerados em segundo plano;
- marcadores de roteiro, claims, cenas e problemas de licença;
- biblioteca de assets com busca, filtros, proveniência e estado de download;
- canvas de preview separado do estado persistido da timeline;
- inspector contextual para cena, asset, áudio, legenda e transição;
- atalhos de teclado, undo/redo por comandos e autosave versionado;
- carregamento preguiçoso de mídia e descarte de recursos fora da viewport;
- indicação clara de jobs, proxies ausentes, render pendente e assets offline;
- revisão por cena e por bloco, sem exigir que o usuário manipule frames para
  todas as correções simples;
- acessibilidade e operação possível sem drag-and-drop obrigatório.

A operação por navegador também é um contrato de produto. A UI deve expor
rotas e deep links estáveis, nomes e papéis semânticos, foco previsível,
atalhos documentados e equivalentes por formulário ou teclado para ações de
arrastar. Erros devem identificar o objeto e a ação afetados; estados de
loading, progresso, falha, cancelamento e conclusão precisam ser observáveis.
Ações irreversíveis ou que cruzem um gate exigem confirmação explícita e
leitura posterior do estado persistido. Identificadores exclusivos para
automação só devem complementar a semântica quando papéis e nomes acessíveis
não forem suficientes; coordenadas fixas não podem ser o meio oficial de uso.

O documento persistido no backend continua sendo a fonte de verdade. Estado de
canvas, caches de waveform, thumbnails e proxies não pode se tornar autoridade
sobre a edição.

#### Avaliação de projetos open source e source-available

O design spike do [Marco 0B](#marco-0b--design-spike-do-editor-long-form)
comparou adoção, extração de componentes e implementação própria. A validação
incluiu um protótipo em React e uma prova de composição com libopenshot no
Windows.

| Candidato | Licença/estado observado | Potencial | Risco para o ClipForge |
|---|---|---|---|
| OpenCut | MIT; reescrita ativa, com Editor API e headless ainda anunciados como futuros | Referência de UX e possível reaproveitamento de componentes quando a nova arquitetura estabilizar | A versão atual está em transição e a clássica foi arquivada; não adotar como dependência central sem PoC |
| OpenTimelineIO | Apache 2.0; modelo de timeline mantido pela Academy Software Foundation | Referência forte para tracks, clips, gaps, transitions, ranges e interoperabilidade | Não fornece editor React nem render; efeitos e metadados específicos do ClipForge ainda precisam de contrato próprio |
| libopenshot | LGPL 3.0; biblioteca madura C++ com timeline JSON, composição, preview e áudio | Pode reduzir trabalho do engine NLE e oferece recursos long-form consolidados | Introduz runtime nativo, bindings e outra engine além do FFmpeg; aumenta instalação, distribuição e diagnóstico no Windows |
| MLT Framework | LGPL no framework, licenças variadas nos módulos | Engine comprovada por editores como Shotcut e Kdenlive | Integração nativa e licenças por módulo; UI não é React e a adoção mudaria significativamente a arquitetura atual |
| Remotion | Source-available, não OSI; licença gratuita condicionada ao perfil da organização | Player React e composição programática com bom preview | Licença comercial pode ser necessária; render frame a frame pode duplicar ou divergir do pipeline FFmpeg |
| React video editors menores | Variável ou não esclarecida | Componentes de timeline e canvas podem acelerar protótipos | Maturidade, manutenção, licenças e contratos de estado precisam de auditoria individual |

O resultado do spike orienta a implementação própria em React/Vite com FFmpeg.
OpenCut serve de referência de interação. Track, clip, lacuna e transição do
OpenTimelineIO orientam o futuro documento de timeline. Os wireframes aprovados
em 28/11/2026 orientam o desenho visual definitivo.

Qualquer código incorporado exige inventário de licença, dependências,
atividade do projeto, suporte a Windows, política de atualizações e testes que
provem que preview e render continuam alinhados.

### 4.3. Contratos versionados propostos

O Marco 1 já emite `clipforge.production-state` v1 e guarda
`clipforge.production-brief` v1. O Marco 2 aceita
`clipforge.opportunity-import` v1 e o Marco 2B troca
`clipforge.video-plan-package` v1. No Marco 3, `clipforge.research-package`
e `clipforge.script-package` v1 exportam contexto e `clipforge.research-import`
e `clipforge.script-import` v1 importam revisões. O Marco 6 implementa
`clipforge.timeline-document` v1. O Marco 7 exporta o ZIP com manifesto
`clipforge.publication-package` v1. O contrato `clipforge.scene-plan` v1
continua proposto.

Nenhum contrato deve ser criado antes de existirem fixtures positivas e
negativas, limites de tamanho, regras de compatibilidade e documentação do que
é ou não autoridade.

### 4.4. Superfície agent-first e ciclo de vida das Skills

Agentes de IA são consumidores oficiais do sistema, não uma integração
paralela. A arquitetura deve oferecer duas superfícies complementares:

- `API/background`: para orquestração, jobs longos, importação, geração,
  validação e retomada idempotente;
- `browser/visual`: para comparação de voz, composição, enquadramento,
  timeline e outras decisões em que a representação visual ou auditiva é parte
  do trabalho.

As duas superfícies operam sobre as mesmas revisões e não concedem permissões
diferentes. Uma ação iniciada no navegador pode ser retomada pela API, e o
inverso, sem duplicar jobs nem perder proveniência.

#### Metadados necessários para agentes

As respostas e projeções de estado devem permitir que uma Skill descubra o que
existe e qual ação é segura sem inferir isso pela aparência da tela. Devem
incluir, conforme o recurso:

- IDs estáveis, revisão atual e revisões aprovadas;
- estado, capacidades disponíveis e próximos comandos permitidos;
- aprovações presentes, pendentes e bloqueios;
- jobs relacionados, progresso, cancelamento e resultado;
- artefatos, hashes, proveniência, custos observados e avisos de licença;
- erros estruturados, possibilidade de retry e impacto de repetir a requisição;
- `agentRunId`, nome e versão da Skill e `requestId` para auditoria.

Isso pode ser exposto por endpoints de detalhe e por uma projeção de
`state/capabilities`; não deve duplicar regras do domínio no frontend ou nas
Skills.

#### Regra de co-desenvolvimento

Uma funcionalidade utilizável por agentes não está pronta quando apenas a API
ou a tela funciona. Na mesma entrega, enquanto o contexto de implementação
ainda está disponível, o agente desenvolvedor deve criar ou atualizar a Skill
correspondente, seus exemplos e seus testes. A revisão da funcionalidade e da
Skill ocorre em conjunto.

Cada Skill especializada deve declarar:

- gatilhos de uso, exclusões e pré-condições;
- endpoints, contratos e versões aceitas;
- invariantes e gates que nunca pode contornar;
- como inspecionar estado, iniciar, acompanhar, cancelar e retomar o trabalho;
- modos `dry-run` e `apply` quando houver mutação relevante;
- limites de autorização e o ponto exato de handoff humano;
- comportamento idempotente, recuperação de falha e prevenção de duplicidade;
- formato do relatório final, inclusive para execução parcial;
- referências, scripts auxiliares, fixtures e testes realmente necessários.

As Skills orquestram capacidades; não copiam schemas nem reimplementam regras
de domínio. Quando houver script auxiliar, ele deve chamar a API pública e
falhar de forma explícita diante de contrato incompatível.

O padrão já usado por `clipforge-editorial-selection`,
`clipforge-candidate-importer`, `clipforge-clip-producer` e pela orquestração
`clipforge-end-to-end` serve de baseline: responsabilidades especializadas,
handoffs explícitos e retomada sem acesso direto ao banco.

#### Catálogo inicial de Skills

| Skill | Responsabilidade |
|---|---|
| `clipforge-production-manager` | Criar, inspecionar e retomar projetos narrativos e seus gates |
| `clipforge-opportunity-researcher` | Importar oportunidades e preparar a decisão humana de tema |
| `clipforge-video-planner` | Cadastrar, organizar e retomar pautas, roteiros de trabalho, materiais e pendências; acompanhar o encaminhamento à produção |
| `clipforge-research-dossier` | Exportar pacote, validar e importar dossiê com claims e fontes |
| `clipforge-english-scriptwriter` | Trocar e validar revisões de roteiro em inglês |
| `clipforge-narration-producer` | Gerar, comparar, regenerar e aprovar segmentos de voz em inglês |
| `clipforge-visual-asset-curator` | Buscar, baixar, registrar proveniência e propor assets por cena |
| `clipforge-timeline-editor` | Criar e revisar a timeline pelo documento versionado ou navegador |
| `clipforge-production-renderer` | Validar prontidão, renderizar, acompanhar e recuperar jobs |
| `clipforge-publication-packager` | Montar e verificar o pacote para upload manual |
| `clipforge-youtube-publisher` | Futuro: publicar somente após aprovação específica |
| `clipforge-performance-analyst` | Futuro: importar métricas e preparar recomendações auditáveis |
| `clipforge-production-end-to-end` | Orquestrar as Skills especializadas e parar em cada gate humano |

A Skill end-to-end não substitui as especializadas nem ganha permissões
adicionais. Ela mantém um ledger de execução, delega cada etapa e registra onde
parou, por quê e como retomar.

#### Gate de qualidade para uma Skill

Antes de concluir a funcionalidade associada, devem existir testes ou cenários
reproduzíveis para início limpo, retomada após interrupção, repetição sem
duplicidade, rejeição de contrato incompatível, parada em aprovação e relato
de resultado parcial ou final. Skills que usam o navegador devem localizar
ações por rotas, papéis e nomes semânticos, nunca por coordenadas fixas. Uma
mudança de contrato só pode ser entregue com Skill, fixtures, compatibilidade e
documentação atualizadas de forma atômica.

## 5. Roadmap incremental

As etapas abaixo representam dependências técnicas, não estimativas de
calendário. Uma etapa só avança após cumprir seu gate de saída.

### Marco 0 — Baseline e provas de conceito

Complexidade: média  
Risco: alto, porém isolado  
Mudanças de produção: nenhuma

Objetivos:

- medir Kokoro ONNX em CPU com vozes inglesas;
- medir Qwen3-TTS 0.6B na RX 9060 XT com PyTorch/ROCm no Windows;
- comparar Kokoro ONNX e Qwen3-TTS nos mesmos parágrafos para avaliar
  pronúncia, ritmo e consistência entre trechos;
- criar um render descartável com dez cenas, narração, música e legendas;
- verificar RSS do Google Trends por região;
- confirmar autenticação, saldo, ferramentas e custos reais do vidIQ;
- validar pesquisa, download e proveniência de Pexels e Pixabay;
- medir memória quando TTS, FFmpeg e Whisper são executados separadamente.

Corpus de voz:

- pelo menos 30 minutos de texto em inglês;
- notícias, storytelling, números, datas, nomes próprios e siglas;
- segmentos curtos, médios e longos;
- frases emocionalmente neutras e dramáticas;
- um conjunto fixo para regressões futuras.

Métricas mínimas:

- tempo de carregamento;
- real-time factor;
- pico de RAM e VRAM;
- tamanho do modelo e do cache;
- estabilidade em geração prolongada;
- omissões, repetições e palavras inventadas;
- consistência de timbre e volume entre segmentos;
- avaliação humana cega de naturalidade, clareza, ritmo e credibilidade.

Candidatos iniciais:

- Kokoro ONNX: `af_heart`, `af_bella`, `bf_emma` e vozes masculinas de melhor
  resultado no teste;
- Qwen3-TTS 0.6B CustomVoice: `Ryan` e `Aiden`;
- Chatterbox apenas como experimento comparativo, pois o projeto está arquivado.

#### Baseline aceito em 28/11/2026

O corpus fixo contém 99 segmentos, 4.841 palavras e 32m16s de leitura
estimada. O Kokoro ONNX em CPU gerou 35m52s com `af_heart`, RTF 0,226 e pico de
1.680 MiB de RAM. O modelo e o arquivo de vozes somam 337 MiB. O carregamento
levou 0,71 s, e o desvio de nível entre segmentos foi 0,16 dBFS. Quatro vozes
do Kokoro foram medidas em 12 segmentos comuns. Após a audição cega de cinco
passagens por voz, o operador aprovou a amostra `V01` (`am_michael`) como voz
inglesa aceitável para o baseline. A escolha da voz definitiva segue no Marco 4.

O PyTorch 2.13 com ROCm 10.2 reconheceu a RX 9060 XT no Windows e executou
um kernel FP16. O Qwen3-TTS 0.6B carregou o checkpoint, mas as três tentativas
interrompidas aos 172 s, 260 s e 93 s não produziram um WAV do primeiro
parágrafo. O pico observado foi 2.640 MiB de RAM. Ficaram pendentes o RTF do
Qwen, o pico de VRAM durante a geração e a comparação de Ryan e Aiden com as
vozes do Kokoro. O ensaio usou um ambiente isolado do worker principal.

O FFmpeg gerou e decodificou um MP4 de 4m20s com dez cenas sintéticas,
narração, música e 123 legendas gravadas na imagem, com pico isolado de 339 MiB
de RAM. O Whisper small CPU/int8 rodou isoladamente em 25,58 s, com pico de
1.480 MiB. A divergência de 7,82% com o texto de referência é um diagnóstico
de reconhecimento que orienta a audição.

O Google Trends RSS respondeu para BR, GB e US com dez itens por região.
As políticas de Pexels, Pixabay e vidIQ estão documentadas. As chamadas
autenticadas dependem de credenciais e o download de stock permanece sujeito
à autorização do ativo. O vidIQ é opcional para o MVP.

[Skill, métodos e retomada](../skills/clipforge-milestone-zero-benchmarks/SKILL.md) ·
[Políticas das fontes](../skills/clipforge-milestone-zero-benchmarks/references/provider-policies.md)

Gate de saída:

- ao menos um modelo gera voz inglesa aceitável sem esgotar a máquina;
- o vídeo multiscene é reproduzível e decodificável;
- limites e políticas das fontes externas estão registrados;
- nenhuma dependência foi adicionada ao ambiente principal do worker.

### Marco 0B — Design spike do editor long-form

Complexidade: média  
Risco: alto se adiado  
Dependência: entendimento inicial do `TimelineRevision`

Objetivos:

- mapear tarefas reais de edição para vídeos de 5, 15 e 30 minutos;
- criar wireframes de `Story view`, `Timeline view`, biblioteca e inspector;
- testar timeline virtualizada com centenas de cenas e milhares de cues;
- medir seek, geração de thumbnails, waveform e preview com proxies;
- avaliar OpenCut, OpenTimelineIO, libopenshot, MLT e Remotion;
- auditar licença, dependências, atividade e distribuição no Windows;
- construir um protótipo descartável de uma sequência com múltiplas trilhas;
- testar um fluxo completo por teclado e por automação baseada na árvore de
  acessibilidade do navegador;
- decidir o limite entre UI React, API ASP.NET, worker e FFmpeg.

Critérios de comparação:

- compatibilidade com React/Vite e a API local;
- funcionamento offline;
- licença compatível com distribuição e monetização;
- capacidade de persistir o documento versionado do ClipForge;
- preview determinístico e reproduzível no FFmpeg;
- desempenho em vídeos longos;
- acessibilidade e atalhos;
- custo de manter um fork;
- superfície de dependências nativas;
- capacidade de testar sem browser ou mídia real em toda a suíte.

#### Resultado do spike em 28/11/2026

**Marco concluído.** O protótipo descartável em React exercitou
Story view, Timeline view, biblioteca e inspetor. O teste por teclado e árvore
de acessibilidade abriu uma cena por deep link, trocou seu asset, conferiu a
seleção nas duas visualizações e navegou pela timeline usando teclas e papéis
semânticos. O operador aprovou os wireframes em 28/11/2026.

| Projeto de teste | Cenas / cues | Máximo de itens de timeline no DOM | Seek p95 | Scroll até atualização do DOM e próximo frame p95 |
|---|---:|---:|---:|---:|
| 5 min | 60 / 600 | 71 | 10,0 ms | 9,7 ms |
| 15 min | 180 / 1.800 | 70 | 8,6 ms | 10,0 ms |
| 30 min | 360 / 3.600 | 71 | 9,8 ms | 10,2 ms |

Chrome 157, viewport 1280×1000, oito seeks e sete rolagens por duração. O
FFmpeg gerou um proxy de 15 s em 553 ms, três miniaturas em 48–73 ms cada e
waveform em 74 ms. O teste usa três trechos do mesmo proxy sintético e mede
virtualização, navegação e seek. A paridade de áudio, efeitos e composição de
projetos longos precisa de validação no fluxo definitivo.

**Decisão de arquitetura.** Construir o editor narrativo em React/Vite. A API
ASP.NET valida comandos, persiste revisões e coordena jobs. O Core mantém as
regras determinísticas e o FFmpeg executa o mesmo plano de composição para o
preview de aprovação e o render. A navegação rápida pode usar proxies. O
`ClipEditor` segue dedicado ao fluxo de cortes e o OpenTimelineIO serve como
referência de modelagem. O probe nativo da libopenshot 1.1.1 reproduziu um corte
e um overlay em quatro posições e conferiu 24 amostras entre prévia e renders.
A escolha reaproveita o pipeline de mídia e o perfil de instalação atuais.

[Skill e reprodução](../skills/clipforge-long-form-design-spike/SKILL.md) ·
[Wireframes](../skills/clipforge-long-form-design-spike/references/wireframes.md) ·
[Auditoria das cinco opções e probe Windows](../skills/clipforge-long-form-design-spike/references/engine-comparison.md)

Gate de saída:

- decisão registrada entre construir, incorporar componentes ou integrar engine;
- wireframe aprovado antes da implementação visual definitiva;
- protótipo mantém interação fluida no corpus de teste;
- riscos de licença e distribuição estão resolvidos;
- o `ClipEditor` atual não precisa ser reescrito para suportar o novo modo.
- as ações críticas do protótipo são identificáveis por rota, papel e nome
  acessível, sem coordenadas fixas ou drag-and-drop obrigatório.

### Marco 0C — Piloto de edição em um corte vertical

O editor atual já oferece legendas animadas, render em lote, revisões e ajustes
de enquadramento e áudio sobre um intervalo contínuo. A prioridade deste piloto
é montar e revisar uma sequência com várias faixas pela API local, reaproveitando
o FFmpeg para gerar a prévia e a saída final a partir da mesma revisão.

| Ordem | Ferramenta a prototipar | Referência e aplicação |
|---|---|---|
| 1 | Timeline com faixas e edição por API | Usar o OpenCut Classic como referência de interface e o OpenTimelineIO como referência para modelar faixas, trechos, lacunas e transições. Montar dois trechos da fonte, com faixas independentes para fala, B-roll, música e gráficos. |
| 2 | Enquadramento com keyframes e revisão visual | Usar a libopenshot como referência para animar posição e escala. Gerar uma folha de contato com frames logo antes e depois de cortes e mudanças de enquadramento para conferir rosto, texto e legendas. |
| 3 | Mixagem de voz e música | Usar o MLT como referência para composição e filtros. Medir o nível da voz e testar a redução automática do volume da música durante a fala com FFmpeg. |
| 4 | Busca e biblioteca de B-roll | Testar a busca de fotos e vídeos no Pexels e no Pixabay por cena, orientação e duração. Para o primeiro corte, usar um asset local autorizado e aplicar os metadados de proveniência do Marco 5. A integração com as APIs fica no Marco 5. |

O Remotion fica como opção posterior para composições gráficas reutilizáveis em
React, condicionada à licença e à validação de paridade com a saída final. A API
de edição e o modo headless anunciados para a reescrita do OpenCut ficam fora
das dependências do piloto. A escolha de engine para o modo narrativo continua
no Marco 0B.

#### Resultado do piloto em 28/11/2026

**Validação técnica concluída em sandbox.** Uma API ASP.NET isolada criou
uma sequência de 121 frames a 30 fps em 360×640, com dois trechos ancorados
na revisão de palavras, B-roll com proveniência local, gráfico, keyframes de
posição e escala e música atenuada durante a fala. Prévia, folha de contato de
22 frames e MP4 final foram verificados para cada revisão. Repetição e
reinício recuperaram a mesma revisão e as mesmas saídas.

O ensaio comparou o resultado com uma composição de referência independente.
A diferença máxima do marcador entre prévia e final foi 0,29 pixel na amostra
redimensionada para 144×256. O áudio coincidiu com as palavras nas janelas de
medição e o ducking reduziu a música em 15,76 dB durante a fala. Ajustar o
primeiro trecho preservou as demais decisões de edição. Na revisão visual,
o B-roll ficou próximo do rosto em alguns frames.

A comparação técnica rodou sem intervenção manual. A composição original
levou 469 ms e a folha de contato, 62 ms. O tempo ativo e as intervenções de um
editor humano sobre um corte real continuam pendentes. A prova usou B-roll
sintético próprio. As buscas autenticadas em Pexels e Pixabay seguem pendentes
de credenciais e a integração está no Marco 5.

[Skill e reprodução](../skills/clipforge-vertical-pilot/SKILL.md)

Gate de saída:

- produzir um corte vertical com dois trechos, uma inserção de B-roll, duas
  mudanças de enquadramento e uma faixa musical reduzida durante a fala;
- aplicar e revisar as operações pela API, com seleção pela revisão correta da
  transcrição quando os trechos forem definidos por palavras;
- gerar a prévia, a folha de contato e o MP4 final a partir da mesma revisão e
  conferir ordem dos trechos, duração, enquadramento e sincronismo das legendas;
- comparar com um corte de referência e registrar tempo ativo de edição,
  intervenções manuais e problemas de imagem ou áudio que a revisão revelou;
- ajustar um único trecho pela API e confirmar que as demais decisões de edição
  foram preservadas.

### Marco 1 — Fundação do domínio narrativo

Complexidade: alta  
Dependência: Marco 0

Entregas:

- entidades e migrations aditivas para `ProductionProject` e revisões;
- armazenamento separado de artefatos narrativos;
- estados explícitos por etapa;
- fingerprint e idempotência por operação;
- API local para criar, consultar, revisar e cancelar uma produção;
- projeção de estado e capacidades permitidas para clientes humanos e agentes;
- auditoria com `agentRunId`, Skill, versão e `requestId` quando aplicável;
- tela inicial do modo de produção narrativa;
- Skill `clipforge-production-manager`, com fixtures e cenários de retomada;
- testes de migrations sobre cópia de banco histórico.

#### Resultado em 28/11/2026

**Marco concluído.** O modo Produção narrativa abre em `/production` e retoma
projetos por `/production/{id}`. A API cria produções sem mídia, registra
versões imutáveis do briefing, expõe decisões pendentes e conserva a última
aprovação quando uma nova revisão é criada. O cancelamento deixa o histórico
disponível. A auditoria liga cada mutação ao `requestId` e registra a identidade
do agente quando fornecida. Repetições usando o mesmo `Idempotency-Key`
retornam o estado atual sem repetir o efeito original.

A migration aditiva foi validada em cópias de bancos antigos. No ensaio com o
binário anterior, o projeto, o documento de edição e o mesmo MP4 binário
continuaram acessíveis após a atualização. O navegador confirmou criação,
aprovação humana, nova revisão, cancelamento e retomada após reinício da API.
Os cenários `dry-run` e `apply` da Skill passaram na instância descartável.

[Skill de produção e contrato da API](../skills/clipforge-production-manager/SKILL.md)

Gate de saída:

- bancos existentes abrem sem perda;
- o fluxo atual de clips permanece inalterado;
- uma produção vazia pode ser criada, fechada e retomada;
- revisões aprovadas não são sobrescritas.

### Marco 2 — Oportunidades e descoberta

Complexidade: média  
Dependência: Marco 1

Entregas do MVP:

- cadastro manual de tema;
- coleta agendada do RSS do Google Trends;
- filtro por região e idioma quando fornecido pela fonte;
- histórico, normalização e deduplicação;
- importação de `clipforge.opportunity-import` com dados observados no vidIQ;
- ranking explicável, sem promessa de viralização;
- aprovação ou rejeição humana;
- Skill `clipforge-opportunity-researcher`, criada com os endpoints e contratos
  deste marco.

Fora deste marco:

- chamada direta do MCP pelo backend;
- scraping de interfaces não documentadas;
- uso obrigatório da API alpha do Google Trends.

Gate de saída:

- repetição da coleta não cria duplicatas;
- cada score informa quais sinais foram usados;
- ausência do vidIQ não impede o uso manual do sistema;
- custos/créditos nunca são inferidos ou ocultados.

#### Resultado em 28/11/2026

**Marco concluído.** A tela Oportunidades aceita temas manuais, filtra
observações e explica os sinais de cada score. A decisão humana fica ligada à
observação revisada. A coleta manual do RSS em sandbox recebeu dez observações
por região em BR, GB e US. Cada repetição reconheceu as dez já gravadas. A
agenda tem configuração local e começa desativada. O idioma fica ausente
quando a fonte só informa o idioma da página.

A prévia e a importação vidIQ foram validadas com fixtures, inclusive custo,
créditos explícitos e replay. O payload original fica no armazenamento local
por hash. A consulta autenticada ao vidIQ segue opcional e depende de
credenciais. A operação manual funciona de forma independente.

[Skill e exemplos](../skills/clipforge-opportunity-researcher/SKILL.md)

### Marco 2B — Planejamento de vídeos

Complexidade: média-alta\
Dependência: Marco 1. Pode ser implementado em paralelo ao Marco 2. O vínculo
com uma oportunidade é opcional e pode ser ligado depois.

Entregas do MVP:

- tela **Planejamento** dentro do modo Produção narrativa, com quadro Kanban
  por estado, busca, filtros por série e data-alvo e link direto para cada
  pauta. O estado pode ser alterado pelo teclado no cartão ou na ficha;
- ficha por vídeo com tema, objetivo, público, formato, duração estimada,
  prioridade e data-alvo. Entrada por título e tema para registrar uma ideia
  rapidamente e preencher os outros campos ao longo do trabalho;
- editor para colar ou escrever roteiro de trabalho e notas, com revisões
  recuperáveis. Campos de planejamento e rascunhos aceitam o idioma do editor;
  o roteiro aprovado do MVP segue em inglês;
- lista de materiais por pauta para links, pesquisas, textos, referências
  visuais, arquivos locais e ideias de B-roll. Registrar origem, tipo e licença
  ou autorização quando conhecidas e destacar o que precisar de conferência;
- checklist ordenável por formulário, com pendências, próximos passos e estados
  `ideia`, `em planejamento`, `pronto para revisão`, `em produção` e `arquivado`.
  A data-alvo serve ao planejamento editorial;
- encaminhar a pauta após a aprovação humana do tema na revisão atual. Usar
  o mesmo padrão de confirmação explícita da revisão do briefing. Criar ou
  recuperar a produção vinculada e registrar qual revisão da pauta foi usada;
- ao abrir uma produção vinculada, consultar a pauta, os materiais e o roteiro
  de trabalho. Pesquisa, claims, aprovação editorial e roteiro para TTS seguem
  o fluxo do Marco 3.

Operação pelo Codex e por outros agentes:

- disponibilizar API local para listar e filtrar pautas, ler detalhes por ID e
  registrar atualizações no roteiro, materiais e checklist. A resposta de
  detalhe inclui revisão atual, vínculos, últimas mudanças, pendências e ações
  permitidas. A UI usa a mesma API;
- permitir exportação de contexto em Markdown legível e exportação de um
  pacote estruturado versionado para intercâmbio com GPT. Alterações vindas de
  pacote passam por validação e prévia antes de serem aplicadas pela API;
- permitir que uma Skill localize uma pauta pelo ID ou pela busca, preserve o
  histórico, indique o que falta e retome o trabalho. O `dry-run` mostra os
  efeitos propostos. Mutações usam revisão esperada, `Idempotency-Key` e
  identidade do agente, com consulta de confirmação após a escrita;
- rotas previstas em `/production/planning` e `/production/planning/{id}`,
  com rótulos semânticos e equivalentes por teclado para ordenação e edição;
- entregar a Skill `clipforge-video-planner` no mesmo marco, com exemplos de
  planejamento por API e navegador, instruções de retomada e parada para as
  decisões humanas de tema e roteiro.

Gate de saída:

- o usuário cria uma pauta sem depender de uma oportunidade, guarda um roteiro,
  anexa materiais, define próximos passos e retoma tudo após reinício;
- um agente encontra a mesma pauta pela API, exporta o contexto, aplica uma
  alteração autorizada, confirma o resultado e reenvia o comando sem criar
  duplicatas;
- uma edição concorrente retorna conflito. A revisão salva permanece
  disponível e o editor pode recuperar o rascunho local para comparar;
- o encaminhamento aprovado cria uma única produção vinculada, registra a
  revisão da pauta utilizada e deixa o rascunho disponível no Marco 3.

#### Resultado em 28/11/2026

**Marco concluído.** Planejamento abre em `/production/planning` com um Kanban
de cinco estados. Os cartões podem ser movidos por arraste ou por controle de
teclado. A ficha mantém revisões imutáveis e recebe um vínculo opcional com
uma oportunidade. Arquivos locais são registrados pelo caminho de referência.
O encaminhamento exige a aprovação da revisão atual e cria um único briefing
com a revisão de origem fixada.

Em sandbox, navegador e API compartilharam a mesma pauta. Foram confirmados
criação manual, roteiros, materiais, ordenação do checklist, exportação,
prévia de pacote, replay, conflito com recuperação do rascunho e encaminhamento
humano. Depois de reiniciar a API, a pauta e a produção mantiveram suas revisões
e vínculos. A migração de uma cópia do Marco 1 preservou o briefing, o
documento de edição e o arquivo MP4 histórico byte por byte.

[Skill e exemplos](../skills/clipforge-video-planner/SKILL.md)

### Marco 3 — Pesquisa e roteiro em inglês

Complexidade: alta  
Dependências: Marcos 2 e 2B

Entregas:

- exportação de pacote de pesquisa;
- importação atômica de dossiê com fontes e claims;
- tela para revisar conflitos, evidências e lacunas;
- exportação de pacote de roteiro;
- iniciar uma revisão a partir do roteiro de trabalho e dos materiais da pauta;
- importação de roteiro estruturado em inglês;
- versionamento, comparação e aprovação manual;
- glossário de pronúncia para nomes, siglas e termos estrangeiros;
- estimativa de duração baseada em palavras e pausas;
- Skills `clipforge-research-dossier` e `clipforge-english-scriptwriter`, com
  fixtures válidas, inválidas e de compatibilidade.

Regras de qualidade:

- nenhuma afirmação factual sem claim vinculado;
- hipóteses e dramatizações precisam estar marcadas;
- o texto deve soar originalmente escrito em inglês, não como tradução literal;
- palavras-chave não podem degradar a legibilidade ou naturalidade;
- o gancho não pode prometer algo que o roteiro não entrega.

Gate de saída:

- um revisor consegue rastrear cada afirmação até sua fonte;
- JSON desconhecido ou inconsistente é rejeitado sem escrita parcial;
- o roteiro aprovado permanece imutável;
- duração prevista fica dentro de uma tolerância definida após o primeiro TTS.

#### Calibração da estimativa de duração

O Kokoro ONNX v1.0 em CPU, com voz `am_michael`, idioma `en-us` e velocidade
1,0, gerou dois blocos de calibração com 95 palavras em 34,454 s de fala.
A estimativa usa 165 palavras por minuto e soma as pausas explícitas. Em
quatro blocos separados de teste, com 191 palavras, a previsão total foi
72,055 s e a medição por amostras de WAV, incluindo pausas, foi 72,296 s.
O erro total de 0,33% ficou dentro da tolerância inicial de 10%. O erro de
um bloco chegou a 15,51%. O ensaio usou texto sintético em inglês e a revisão
de pronúncia, ritmo e duração de um vídeo real ocorre na etapa de narração.

#### Resultado em 28/11/2026

**Marco concluído em sandbox.** O detalhe de produção exporta a pauta
encaminhada para pesquisa e roteiro, mostra fontes, evidências, conflitos e
lacunas e conserva a trilha das revisões. O roteiro fixa o dossiê aprovado que
fundamenta os trechos factuais. No navegador é possível comparar revisões e
consultar a fonte usada pelo roteiro, inclusive no histórico.

A verificação integrada incluiu prévia, rejeição de contrato incompatível e
de claim desconhecido, repetição de importação, bloqueio por lacuna, decisões
humanas simuladas no navegador e retomada após reinício. A migração em cópia
preservou a pauta, o vínculo, as oportunidades e o MP4 histórico. As decisões
factuais e editoriais de cada produção ficam a cargo do operador.

[Skill de pesquisa](../skills/clipforge-research-dossier/SKILL.md) ·
[Skill de roteiro](../skills/clipforge-english-scriptwriter/SKILL.md)

### Marco 4 — Narração local em inglês

Complexidade: alta  
Dependências: Marcos 0, 1 e 3

Entregas do MVP:

- worker TTS isolado do worker Whisper;
- provider Kokoro ONNX em CPU como baseline, salvo resultado contrário do
  benchmark;
- catálogo local de modelos e vozes instalados;
- perfil de voz versionado;
- geração por parágrafo, com revisão e regeneração seletiva;
- reprodução e aprovação por trecho;
- regeneração seletiva;
- concatenação sem clicks, saltos de volume ou pausas artificiais;
- normalização e loudness medido;
- cancelamento e limpeza de resultados incompletos;
- Skill `clipforge-narration-producer`, incluindo comparação auditiva no
  navegador e retomada de jobs em background.

Extensão opcional:

- provider Qwen3-TTS 0.6B com lane GPU exclusiva, somente se o benchmark for
  aprovado;
- estilos de narração controlados, mas versionados e limitados a presets
  reproduzíveis.

Fora do MVP:

- clonagem de voz;
- treino ou fine-tuning;
- alternância automática entre várias vozes;
- geração simultânea com Whisper ou geração de imagem na GPU.

Gate de saída:

- regenerar um parágrafo não altera os demais WAVs;
- a voz permanece consistente durante um vídeo completo;
- falha ou cancelamento não promove uma revisão parcial;
- modelo, versão, voz e parâmetros podem ser reproduzidos;
- revisão humana aprova inglês, pronúncia e ritmo.

#### Resultado em 29/11/2026

**Implementação validada em sandbox.** O Kokoro ONNX em CPU gerou quatro
parágrafos de um roteiro de teste com a voz `am_michael`. A montagem de
11,504 s mediu −16,49 LUFS e pico verdadeiro de −1,46 dBTP. Após reiniciar a
API, a regeneração de um parágrafo preservou os hashes e o conteúdo dos outros
três WAVs. O navegador confirmou reprodução disponível, histórico e os
controles de aprovação por trecho e da narração completa. Testes isolados de
falha e cancelamento verificaram que a revisão anterior continuava acessível.

O operador ouviu e avaliou positivamente a amostra curta de 11,504 s.
Para a revisão de inglês, pronúncia, ritmo e consistência ao longo do piloto,
mesmo perfil `am_michael` foi usado na montagem de 12 trechos do corpus de
referência do Marco 0, com pausas explícitas de 400 ms. O WAV final tem
285,504 s, −16,40 LUFS e pico verdadeiro de −1,42 dBTP. A aprovação auditiva
da sequência completa encerra o gate do Marco 4 e libera o Marco 6.

[Skill de narração](../skills/clipforge-narration-producer/SKILL.md)

### Marco 5 — Assets visuais e proveniência

Complexidade: média-alta  
Dependências: Marcos 1 e 3

Entregas:

- geração de palavras-chave por cena;
- adapters Pexels e Pixabay;
- cache obrigatório de respostas quando exigido pela fonte;
- download para armazenamento local antes do uso permanente;
- registro de autor, página de origem, licença, data e hash;
- filtros de orientação, duração e resolução;
- seleção e substituição manual;
- relatório de créditos e restrições;
- Skill `clipforge-visual-asset-curator`, com proveniência e limites de
  autorização explícitos.

Gate de saída:

- nenhum asset entra na timeline sem proveniência;
- remoção ou expiração de URL remota não quebra um projeto aprovado;
- o usuário consegue substituir qualquer sugestão;
- marcas, pessoas reconhecíveis e conteúdo sensível recebem alerta de revisão.

#### Resultado em 29/11/2026

**Marco concluído em sandbox.** As cenas derivam dos parágrafos do roteiro
vigente aprovado. O acervo aceita JPEG, PNG, WebP e MP4/H.264 com licença e
autorização registradas. O teste integrado confirmou importação com FFmpeg
real, substituição e remoção de escolhas, revisão humana de alertas e
relatório de créditos. Após reiniciar, o material selecionado e a cópia
local recuperaram o mesmo hash. As escolhas preservam a revisão de roteiro
e a identidade da cena para a integração da timeline no Marco 6.

A busca e a aquisição por Pexels e Pixabay foram validadas com fixtures,
incluindo cache de 24 horas e acesso à cópia local após expiração do cache.
Consultas autenticadas com os provedores dependem das credenciais opcionais.
A operação manual foi validada em uma instância sem credenciais.

[Skill de curadoria visual](../skills/clipforge-visual-asset-curator/SKILL.md)

### Marco 6 — Timeline multiscene, preview e render

Complexidade: muito alta  
Dependências: Marcos 4 e 5

Entregas:

- `clipforge.timeline-document` v1;
- compilador determinístico de timeline para FFmpeg;
- vídeo inicial 1920x1080, 16:9;
- imagens estáticas com pan/zoom moderado;
- clips de apoio com crop e trim;
- enquadramento com posição e escala por keyframe, com revisão visual nos
  pontos de mudança conforme o piloto do Marco 0C;
- transições simples e limitadas;
- narração como áudio principal;
- música local licenciada com ducking;
- legendas em inglês sincronizadas pela narração;
- preview baseado na mesma revisão usada no render;
- render intermediário retomável por cena;
- validação de duração, codecs, resolução, áudio e decodificação;
- Skills `clipforge-timeline-editor` e `clipforge-production-renderer`, com
  operação por API e, onde necessário, pela UI semântica.

Decisão de implementação:

- evitar um único `filter_complex` crescente para o vídeo inteiro;
- materializar cenas intermediárias determinísticas;
- concatenar apenas cenas validadas;
- reutilizar cenas cujo conteúdo e configuração não mudaram.

Gate de saída:

- preview e render têm a mesma ordem, texto e duração de cenas;
- uma mudança em uma cena não obriga refazer todas as outras;
- o MP4 final passa pela validação completa;
- interrupção durante o render não sobrescreve a última saída aprovada.

#### Resultado em 29/11/2026

Implementação integrada e validada em sandbox a partir de uma cópia do banco
dos Marcos 4 e 5. A fixture usou narração em inglês, seleções visuais e música
com autorização registradas para o teste. Prévia a 960×540 e render a
1920×1080 partiram da mesma revisão de quatro cenas e 346 frames a 30 fps.
O render verificou os intermediários e o MP4 final. Ao alterar o movimento
de uma cena, três intermediários foram reaproveitados. O render anterior
continuou acessível após a edição e o reinício do serviço.

Os jobs guardam a revisão antes do despacho. O vídeo final só se torna
elegível ao pacote quando uma pessoa aprova a saída da revisão vigente.
No sandbox, a tentativa por ator de agente foi rejeitada. A aprovação
registrada durante o teste vale para a fixture sintética.

O MVP sincroniza a legenda com o início e fim da fala de cada parágrafo.
A ordem e as durações vêm da narração aprovada. Transições para preto
ocorrem dentro da própria cena e mantêm sua duração.

[Skill de timeline](../skills/clipforge-timeline-editor/SKILL.md) ·
[Skill de render narrativo](../skills/clipforge-production-renderer/SKILL.md)

### Marco 7 — Empacotamento editorial e exportação

Complexidade: média  
Dependências: Marcos 3 e 6

Entregas do MVP:

- variantes de título e descrição em inglês;
- palavras-chave sugeridas sem stuffing;
- propostas de thumbnail;
- exportação do vídeo final;
- exportação de fontes, créditos e licenças;
- manifesto com hashes e revisões usadas;
- checklist humano de copyright, factualidade, thumbnail e metadados;
- pacote pronto para upload manual;
- Skill `clipforge-publication-packager` e Skill
  `clipforge-production-end-to-end`, que compõe as especializadas e encerra a
  execução em cada gate humano.

Gate de saída do MVP:

- uma produção completa pode ser repetida a partir de seus artefatos;
- todas as decisões humanas ficam registradas;
- o pacote final não publica nem agenda conteúdo;
- o fluxo atual de clips continua passando por toda a suíte de regressão.

#### Resultado em 29/11/2026

O painel **Pacote editorial** e a API local preparam variantes em inglês,
palavras-chave, proposta de thumbnail e créditos a partir do roteiro aprovado.
A exportação exige um vídeo final vigente aprovado e o checklist humano de
copyright, factualidade, thumbnail e metadados para essa saída. O ZIP reúne MP4,
metadata, PNG e proveniência. O manifesto fixa as revisões usadas e identifica
cada arquivo por SHA-256. Revisões, decisões e pacotes anteriores continuam
disponíveis após edição e reinício.

No sandbox, a cópia do banco do Marco 6 migrou sem perder o histórico. Os
testes verificaram rejeição de aprovação por agente, checklist incompleto,
revisão desatualizada e tentativa de usar um vídeo aprovado histórico. O
navegador gerou uma nova revisão e baixou o ZIP após a decisão registrada para
a fixture sintética. A verificação confirmou os hashes, o MP4 original byte a
byte, o PNG de 1280×720, quatro créditos visuais e a licença da trilha. A
aprovação do MVP em uma produção real segue pendente do operador.

[Skill de empacotamento](../skills/clipforge-publication-packager/SKILL.md) ·
[Skill do fluxo completo](../skills/clipforge-production-end-to-end/SKILL.md)

### Marco 8 — Publicação e analytics

Complexidade: alta  
Dependência: MVP aprovado em uso real

Entregas futuras:

- OAuth 2.0 do Google fora do repositório;
- upload privado ou não listado por padrão;
- edição de metadados e agendamento com aprovação exata;
- readback após cada alteração;
- coleta de views, impressões, CTR, watch time e retenção;
- importação idempotente no histórico do ClipForge;
- comparação por tema, duração, voz, estrutura, template e thumbnail;
- Skills futuras `clipforge-youtube-publisher` e
  `clipforge-performance-analyst`, entregues junto com essas capacidades.

Gate de saída:

- nenhuma ação externa ocorre sem aprovação explícita;
- tokens podem ser revogados e não aparecem em logs;
- métricas ausentes permanecem ausentes, nunca são estimadas;
- recomendações distinguem correlação de causalidade.

### Marco 9 — Otimização e geração visual local

Complexidade: alta  
Dependência: dados reais de uso e capacidade disponível

Possibilidades:

- geração local de imagens com provider substituível;
- Qwen3-TTS como provider principal, se estável;
- derivação automática de Shorts pelo fluxo atual;
- testes de títulos e thumbnails;
- recomendações baseadas no histórico do próprio canal;
- pré-carregamento controlado de modelos;
- limpeza de cache com política explícita e recuperável.

Este marco não deve começar apenas porque a tecnologia cabe na VRAM. Ele exige
ganho comprovado de qualidade ou produtividade sobre o MVP.

### Anúncios verticais — pendências após as melhorias de 01/12/2026

Referência: commit `ac29913` (melhorias do pipeline de anúncio vertical e área
de escuta do app). Cada item indica o que fazer, a evidência e quando está
pronto.

#### Decisões do usuário

- Arquivo `Clips\Lote 30-11\Shiva Labs - Notebook na cama\003 - O notebook
  esquenta só na cama (teste trilha).mp4`: criado pelo bug de cancelamento (já
  corrigido) durante o teste do app, com a faixa Party Pop, que não foi
  escolhida para esse vídeo. Pronto quando o usuário decidir manter ou apagar.
- Escuta humana da fila `review/listen.json` antes de publicar:
  - Pixel 002 R4: "foi até" × "Até" (possível "foi" fora de quadro);
  - AtomX D: "bio" ouvido como "Vue";
  - bordas de corte com voz baixa perto: AtomX H (início), Cygana R4 fim/R5
    início, Pixel R2 fim/R4 início, Shiva 001 R4 fim;
  - Shiva 001: legendas "continua/continuar" e "pra/para a";
  - Shiva teste 002: "usa assim?" (já marcada "confere" no teste do app).
  Pronto quando cada item estiver marcado na fila.
- Capa do Pixel em 1,6 s cai numa animação de entrada (aviso do review).
  Pronto quando outro instante for escolhido e a capa regenerada.
- Pixel: a oferta "revisão gratuita até 19/12" e a autorização de imagem
  continuam bloqueando a publicação (ver notas do workspace). Pronto quando
  ambas forem confirmadas pelo usuário.

#### App / backend

- Processo órfão ao cancelar jobs de transcrição/narração: o runner genérico
  compartilha o encerramento da árvore de processos com o runner de trilha.
  O teste de regressão no Windows confirmou a saída do intérprete da venv e
  de seu processo filho após cancelar cada runner.
- Refazer o teste como usuário após as correções finais: cancelamento real via
  HTTP (`POST /api/jobs/{id}/cancel` em job na fila e em execução), tiras de
  olhar como imagem, âncora padrão da trilha, fontes "não verificadas" (UNC),
  "Trocar legenda" e conflito de `Idempotency-Key` com corpo diferente. Pronto
  quando todos os cenários forem exercitados no app e registrados.

#### Skill — qualidade e atrito

Achados do teste ponta a ponta Shiva 002 e da regressão.

- Cenas: faltam cenas específicas (notebook, entrada de ar/ventilação); o
  termômetro só sobe (permitir descer); nos cortes a cena que sai se sobrepõe à
  que entra (coordenar saída/entrada). Pronto quando as cenas existirem e o
  preview mostrar a troca sem sobreposição.
- `review.py`: a checagem de ditado perto do corte usa só a energia do bruto e
  ignora o `speakers.json` (discordaram no fim de R4 da Shiva); a revisão
  automática da Shiva na regressão não chegou a rodar. Pronto quando a checagem
  combinar as duas fontes e a regressão rodar o review da Shiva.
- Build: mudar só a caixa/pontuação de uma legenda refaz a etapa `words`
  (retranscreve tudo, ~5 min). Cachear a transcrição por take; pronto quando
  uma edição de texto não disparar nova transcrição.
- `takes.py`: a primeira palavra sai colada ao início do intervalo (erro de
  borda do Whisper), gerando falsos alertas. Pronto quando a borda for
  corrigida ou tolerada sem alerta falso.
- `speakers.py`: limites de frase vindos do Whisper erram (ex.: ditado aparece
  em 91,00 s; a energia diz 91,45 s); conversa de bastidor perto do limiar vira
  apresentador; lento (~12 min para 99 s de bruto com a máquina carregada).
  Pronto quando os limites forem refinados pela energia, o limiar tiver caso de
  teste e o tempo for medido de novo.
- `face.py`: detecção de rosto heurística (falha com câmera em movimento, várias
  pessoas ou rosto fora do centro); `gaze` é sempre `unknown` (não há detector
  de olhar sem modelo). Pronto quando as limitações estiverem documentadas na
  Skill ou houver detector local aprovado.
- `preview.py`: os quadros padrão não pegam o fim de cada cena; `--sample`
  pequeno corta inícios de take. Pronto quando o preview incluir o fim de cada
  cena e o início de cada take.
- Determinismo: o render do Chrome não é 100% função pura de t (ruído ±1, até
  ~45 dB na tela final conforme a sessão); a mixagem do FFmpeg varia nos
  últimos ~0,15 s quando as entradas terminam com microdiferenças. Fixar o fim
  das entradas em `total`; pronto quando dois renders seguidos tiverem áudio
  idêntico e vídeo dentro da tolerância documentada.
- IRISAC 003: quadros 481–486 da tela final diferem do exemplo aprovado
  (provável recentralização do `#eBtn`). Pronto quando confirmado visualmente
  e o exemplo ou o código ajustado.
- v2: bruto 4K60 real (Cygana `IMG_0034`, ausente de `_brutos`) não testado;
  só sintético. Pronto quando o bruto real passar pelo pipeline completo.

## 6. Política de filas e recursos

A fila atual deve evoluir para classes de recurso, mantendo jobs persistidos
antes do dispatch:

| Classe | Exemplos | Concorrência inicial |
|---|---|---:|
| `network` | Trends, vidIQ, Pexels, Pixabay | 2, com limites por provider |
| `cpu-heavy` | Kokoro, análise de áudio | 1 |
| `transcription` | Whisper | 1 |
| `render` | FFmpeg | 1 durante o MVP narrativo |
| `gpu-exclusive` | Qwen TTS, imagem local | 1 global |

Regras:

- GPU nunca executa dois modelos simultaneamente;
- a fila considera RAM disponível antes de iniciar trabalho pesado;
- cancelamento chega até o processo filho;
- cada job registra tempo de fila, carregamento, inferência, pós-processamento e
  validação;
- retries só repetem operações idempotentes;
- arquivos temporários pertencem a um job e somente esse job pode removê-los.

## 7. Estratégia de testes

### Domínio e contratos

- schemas fechados e propriedades desconhecidas;
- chaves duplicadas, valores não finitos e limites de tamanho;
- identidade, fingerprint e idempotência;
- compatibilidade de versões;
- proveniência obrigatória;
- revisão imutável e concorrência otimista.

### Workers e processos

- cancelamento e timeout;
- processo com saída malformada;
- arquivo parcial e retomada;
- cache válido, ausente e corrompido;
- indisponibilidade de modelo;
- falta de RAM/VRAM;
- regeneração seletiva de narração;
- normalização e concatenação de áudio.

### Mídia

- imagem, vídeo, ausência de áudio e codecs variados;
- cenas curtas e longas;
- orientação e resolução inconsistentes;
- legendas e música;
- validação do resultado completo;
- comparação de preview com timeline e render.

### Integrações

- sandbox ou fixtures gravadas, sem depender da rede na suíte normal;
- rate limiting, backoff e `Retry-After`;
- autenticação expirada;
- crédito insuficiente;
- resposta parcial ou campos novos;
- licença ou URL ausente;
- auditoria de chamadas e custos observados.

### Skills e agentes

- frontmatter, gatilhos, exclusões e referências de versão válidos;
- fixtures compatíveis e incompatíveis com cada contrato consumido;
- início limpo, retomada, cancelamento e relatório de execução parcial;
- `dry-run` e `apply`, quando houver mutação relevante;
- repetição idempotente sem criar revisões, jobs ou downloads duplicados;
- proibição de escrita direta no SQLite e uso exclusivo da API pública;
- smoke tests dos scripts auxiliares e erros explícitos por incompatibilidade;
- navegação por rotas, papéis e nomes acessíveis, sem coordenadas fixas;
- parada obrigatória nos gates e readback após mutações;
- delegação da Skill end-to-end às especializadas, preservando o ledger.

### Regressão

Antes de concluir qualquer marco:

```powershell
dotnet build ClipForge.slnx
dotnet test ClipForge.slnx --no-build

Push-Location frontend
npm run build
npm run lint
Pop-Location

& .venv/Scripts/python.exe -m pytest worker/tests
```

Mudanças de mídia, TTS e timeline também exigem um corpus de regressão real,
pois testes sintéticos não medem naturalidade, pronúncia ou qualidade visual.

## 8. Riscos e mitigação

| Risco | Mitigação inicial |
|---|---|
| Voz inglesa artificial ou inconsistente | Benchmark cego, segmentos versionados e aprovação antes da timeline |
| Qwen não operar de forma estável em AMD/Windows | Kokoro CPU permanece provider suportado do MVP |
| Exaustão de RAM ou VRAM | Lane GPU exclusiva, descarregamento de modelos e telemetria de pico |
| Conteúdo repetitivo ou pouco original | Gates editoriais, fontes, variação estrutural e revisão humana |
| Informação incorreta | Claims vinculados a fontes e revisão factual separada |
| Direitos sobre stock, música ou voz | Proveniência por asset e bloqueio sem licença registrada |
| Dependência do vidIQ | Importação opcional por arquivo e funcionamento sem o provider |
| Mudança de API ou custo | Adapters substituíveis, orçamento por provider e circuit breaker |
| Divergência entre preview e render | Um único `TimelineRevision` como fonte de verdade |
| Editor long-form lento ou complexo | Story view, virtualização, proxies e design spike antes da implementação final |
| Fork open source difícil de manter | Preferir componentes isolados e contratos próprios; medir custo de atualização antes de adotar |
| Licença incompatível de editor ou engine | Auditoria de licença e dependências como gate do Marco 0B |
| Agente executar uma mutação insegura ou duplicada | Projeção de capacidades, idempotência, `dry-run`, auditoria e readback obrigatório |
| Automação visual quebrar com mudanças de layout | Rotas, semântica acessível e alternativas por teclado/formulário; proibir coordenadas como contrato |
| Skill ficar desatualizada em relação à funcionalidade | Criar e revisar Skill, fixtures, testes e documentação na mesma entrega |
| Agente contornar uma aprovação | Mesma máquina de estados e permissões para API e UI; Skill end-to-end sempre para no gate |
| Regressão em projetos existentes | Agregado separado, migrations aditivas e suíte histórica completa |

## 9. Decisões já tomadas

- O modo narrativo será separado do fluxo atual de clips.
- A narração e o roteiro do MVP serão em inglês.
- O sotaque inicial desejado é inglês norte-americano neutro, sujeito a teste.
- Kokoro ONNX/CPU é o baseline de implementação. A voz `am_michael` foi
  aprovada como referência após a audição cega.
- Qwen3-TTS 0.6B depende de PoC no hardware real.
- Chatterbox não será dependência principal por estar sem manutenção.
- Pesquisa e roteiro continuarão usando intercâmbio por arquivos versionados.
- vidIQ é opcional e não bloqueia o produto.
- O MVP exporta para upload manual.
- Preview e render usarão a mesma revisão de timeline.
- O editor long-form terá design próprio e não substituirá o `ClipEditor` atual.
- O design spike selecionou React/Vite e FFmpeg para o editor narrativo. Os
  conceitos do OpenTimelineIO orientam o domínio, com intercâmbio a avaliar
  quando houver um caso concreto.
- Agentes de IA serão consumidores oficiais pelas mesmas APIs, revisões e
  permissões usadas pela interface.
- Cada capacidade agent-facing será entregue junto com sua Skill, e não em uma
  fase posterior de documentação.
- Haverá Skills especializadas por domínio e uma Skill end-to-end apenas para
  orquestração e retomada.

## 10. Decisões pendentes

- duração e nicho do primeiro canal piloto;
- voz inglesa escolhida após benchmark;
- sotaque `en-US` exclusivo ou opção `en-GB` já no MVP;
- catálogo e licença da música de fundo;
- necessidade de um revisor humano fluente em inglês;
- política de retenção dos assets baixados e caches de modelos;
- limite mensal aceitável de créditos vidIQ;
- resolução e frame rate finais após benchmark de render;
- critérios quantitativos mínimos para promover Qwen a provider suportado;
- política de disclosure para conteúdo sintético e voz gerada;
- formato de intercâmbio a oferecer quando houver necessidade de interoperar
  com outro editor;
- granularidade final das Skills quando dois marcos compartilham o mesmo
  contrato;
- formato exato da projeção de estado e capacidades para agentes;
- política de retenção de `agentRunId`, versão da Skill e trilha de auditoria.

## 11. Definição de pronto do MVP

O MVP estará pronto somente quando:

1. produzir um vídeo narrativo completo em inglês a partir de um tema aprovado;
2. permitir revisão e regeneração seletiva da voz;
3. manter fontes e licenças rastreáveis;
4. usar o mesmo documento para preview e render;
5. sobreviver a cancelamento e reinício sem corromper o projeto;
6. passar por validação técnica e revisão humana de inglês, fatos e direitos;
7. exportar todos os artefatos necessários para upload manual;
8. preservar integralmente bancos e fluxos históricos do ClipForge;
9. passar pelas suítes .NET, frontend e Python;
10. registrar benchmarks e limitações do provider de voz escolhido;
11. possuir uma Skill testada para cada etapa operável por agentes;
12. permitir que a Skill end-to-end retome o fluxo e pare corretamente em cada
    gate humano;
13. permitir operação pelo navegador sem seletores frágeis, coordenadas fixas
    ou dependência exclusiva de drag-and-drop;
14. registrar em cada mutação feita por agente a execução, Skill, versão e
    requisição de origem.
15. permitir que pessoas e agentes retomem a mesma pauta, encontrem roteiro,
    materiais e pendências e consultem a produção vinculada.

## 12. Referências técnicas externas

- Google Trends API Alpha: <https://developers.google.com/search/apis/trends>
- vidIQ MCP: <https://support.vidiq.com/en/articles/15082430-vidiq-mcp>
- AMD ROCm/PyTorch no Windows: <https://rocm.docs.amd.com/projects/radeon-ryzen/en/docs-7.1/docs/compatibility/compatibilityrad/windows/windows_compatibility.html>
- Kokoro ONNX: <https://github.com/thewh1teagle/kokoro-onnx>
- Kokoro voices: <https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md>
- Qwen3-TTS: <https://github.com/QwenLM/Qwen3-TTS>
- Chatterbox: <https://github.com/resemble-ai/chatterbox>
- Pexels API: <https://www.pexels.com/api/documentation/>
- Pixabay API: <https://pixabay.com/api/docs/>
- YouTube Data API: <https://developers.google.com/youtube/v3>
- YouTube Analytics API: <https://developers.google.com/youtube/analytics>
- YouTube monetization policies: <https://support.google.com/youtube/answer/1311392>
- OpenCut: <https://github.com/OpenCut-app/OpenCut>
- OpenCut Classic: <https://github.com/OpenCut-app/opencut-classic>
- OpenTimelineIO: <https://github.com/AcademySoftwareFoundation/OpenTimelineIO>
- Estrutura de timeline do OpenTimelineIO: <https://opentimelineio.readthedocs.io/en/latest/tutorials/otio-timeline-structure.html>
- libopenshot: <https://github.com/OpenShot/libopenshot>
- API de clipes da libopenshot: <https://www.openshot.org/static/files/libopenshot/classopenshot_1_1Clip.html>
- MLT Framework: <https://github.com/mltframework/mlt>
- Composição em MLT XML: <https://www.mltframework.org/docs/mltxml/>
- Remotion Player: <https://www.remotion.dev/docs/player/>
- Remotion license: <https://github.com/remotion-dev/remotion/blob/main/LICENSE.md>
