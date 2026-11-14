# Roadmap do ClipForge

Atualizado em 13 de novembro de 2026.

O histórico das entregas concluídas fica em `STATUS.md`, `DECISIONS.md` e nos
documentos de testes. Este roadmap registra somente a direção atual e o
trabalho futuro.

## Direção atual

O ClipForge continuará responsável por ingestão, transcrição, validação,
revisão e renderização. A seleção editorial deixa de usar um modelo local e
passa a ser feita pelo GPT, orientado por uma Skill própria.

```text
Campanha ou vídeo autorizado
        ↓
Importação e transcrição local com Whisper
        ↓
Pacote de análise com contexto e palavras indexadas
        ↓
GPT + Skill editorial
        ↓
JSON de candidatos com intervalos de palavras
        ↓
Validação determinística no ClipForge
        ↓
Preview e aprovação humana
        ↓
Corte e renderização com FFmpeg
```

## Princípios

- Whisper, timestamps por palavra e revisões de transcrição permanecem locais.
- O GPT seleciona trechos; ele não fornece timestamps como fonte de verdade.
- Cada candidato referencia palavras reais da transcrição. O ClipForge deriva
  os tempos, rejeita intervalos inválidos e impede citações inventadas.
- Um candidato somente vira `Clip` após revisão ou confirmação explícita.
- O vídeo original é imutável e o FFmpeg continua sendo a fonte de verdade do
  arquivo renderizado.
- O fluxo manual de criação de cortes deve continuar disponível.
- Download, transcrição e renderização existentes não devem ser duplicados.
- Integração direta com API poderá ser avaliada depois; a primeira versão usa
  exportação e importação de arquivos para reduzir custo e complexidade.

## P0 — retirar a seleção por modelo local

- [x] Remover Ollama do ClipForge e da máquina, incluindo provider, health
  check, configuração e mensagens da interface.
- [x] Remover ferramentas, scripts, testes e documentação usados apenas para
  benchmark de inferência local.
- [x] Retirar a execução de análise local do `JobQueue` e o formulário que a
  inicia.
- [x] Preservar o núcleo reutilizável: leitura da transcrição, índices de
  palavras, validação, boundaries, deduplicação, revisão e promoção para
  `Clip`.
- [x] Manter migrations e dados históricos sem exclusão destrutiva nesta fase.
- [x] Atualizar instalação, configuração e documentação para não exigir
  Ollama.
- [x] Executar regressões de upload, YouTube, Whisper, criação manual, SRT e
  renderização.

## P1 — intercâmbio com o GPT

### Pacote de análise

- [x] Criar exportação versionada contendo identificação do projeto e da
  revisão, hash da transcrição, idioma, duração, contexto e palavras com
  índices globais.
- [x] Incluir instruções mínimas de uso e limites de duração sem duplicar a
  Skill dentro do aplicativo.
- [x] Permitir baixar o pacote pela interface.

### Skill editorial

- [x] Criar uma Skill para identificar ganchos, contexto, desenvolvimento e
  payoff, de acordo com o tipo de conteúdo e o objetivo do corte.
- [x] Definir saída JSON estruturada e versionada.
- [x] Exigir intervalos de palavras e evidências literais da transcrição.
- [x] Permitir pesquisa externa apenas quando necessária para validar contexto
  ou afirmações factuais, sem tratar pesquisa como previsão de viralização.
- [x] Criar exemplos e casos negativos para cortes incompletos, redundantes ou
  dependentes de contexto ausente.

### Importação de candidatos

- [x] Criar endpoint e interface para importar o JSON produzido pelo GPT.
- [x] Verificar versão, projeto, revisão e hash antes de aceitar o arquivo.
- [x] Validar índices, evidências, duração e limites contra a transcrição local.
- [x] Converter palavras em timestamps e aplicar refinamento determinístico.
- [x] Deduplicar e persistir os candidatos como um lote de análise externo.
- [x] Apresentar erros por candidato sem aceitar silenciosamente dados
  corrigidos ou ambíguos.

## P2 — revisão e produção

- [x] Adaptar a tela atual para listar lotes importados e sua origem.
- [x] Manter preview no vídeo original antes de gerar arquivos.
- [x] Permitir ajuste de início e fim com snapping para palavras reais.
- [x] Aprovar, rejeitar e transformar candidatos em cortes individualmente ou
  em lote.
- [x] Permitir renderização em lote com progresso, cancelamento e isolamento de
  falhas.
- [x] Produzir um relatório simples dos candidatos aceitos, rejeitados e
  renderizados.

## P3 — qualidade editorial

- [ ] Montar um conjunto pequeno de vídeos e cortes avaliados por humanos.
- [x] Medir completude, força do gancho, payoff, precisão das bordas e
  redundância.
- [x] Versionar a Skill e o contrato de saída para comparar mudanças.
- [x] Registrar feedback de aprovação, rejeição e ajustes de boundaries.
- [ ] Melhorar a Skill com base nos erros observados, sem criar aprendizado
  automático antes de existir volume de dados suficiente.

A infraestrutura está pronta na coorte `p3-pilot-v1`. Os dois itens abertos
dependem de avaliações humanas reais; nenhuma nota ou melhoria editorial foi
inventada para fechá-los.

## P4 — editor básico

- [x] Criar `EditRevision` não destrutiva vinculada ao `Clip`.
- [x] Adicionar timeline com playhead, waveform, zoom e região ajustável.
- [x] Permitir editar cortes existentes e corrigir cues de legenda sem alterar
  a transcrição Whisper original.
- [x] Permitir crop, escala, posição, volume e fades simples.
- [x] Manter preview e render final derivados do mesmo documento de edição.
- [x] Adicionar undo/redo e testes de persistência e renderização.

## P5 — automações futuras

- [ ] Integrar fontes de campanhas e métricas de visualização quando houver um
  contrato de acesso definido.
- [x] Integrar o provedor local `sandbox-test` para validar o fluxo de métricas
  sintéticas sem credenciais, rede ou publicação.
- [x] Relacionar desempenho real de campanhas aos cortes que o originaram.
- [x] Sugerir e preparar lotes automaticamente, mantendo aprovação humana como
  padrão.
- [x] Avaliar integração direta com a API somente se o volume justificar custo,
  autenticação e operação adicionais.
- [x] Avaliar detecção de cenas, rostos e enquadramento automático como sinais
  auxiliares, sem substituir a seleção editorial.
- [x] Considerar publicação automática apenas após revisão específica de
  autorização, segurança e rastreabilidade.

O contrato manual `clipforge.performance-import` v1, o provedor local
`sandbox-test` e a preparação aprovada de ZIPs estão entregues. O único item
aberto é o conector de produção, que depende da escolha de provedor, conta,
credenciais, escopo e política de retenção; nenhuma publicação externa foi
presumida.

## Gates

- A remoção do modelo local não pode quebrar Whisper, legendas ou renderização.
- Um arquivo externo nunca pode alterar ou sobrescrever a transcrição original.
- Candidatos de outra revisão ou projeto devem ser rejeitados.
- Nenhum timestamp sugerido pelo GPT pode ser aceito como fonte de verdade.
- Falha de importação deve preservar candidatos e cortes já existentes.
- A automação não deve baixar, publicar ou reutilizar mídia sem autorização.

## Ordem de execução

```text
Remover infraestrutura do modelo local
        ↓
Exportar pacote de análise
        ↓
Criar e validar a Skill editorial
        ↓
Importar e validar candidatos
        ↓
Adaptar revisão e produção em lote
        ↓
Medir qualidade e iterar a Skill
        ↓
Editor e automações futuras
```
