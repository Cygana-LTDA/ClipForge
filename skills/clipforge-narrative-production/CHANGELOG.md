# Changelog

- **1.1.0 (2026-12-29).** Logo no começo, a diferença para a animação deitada: imagem, música, legenda e decisões. Novo: quantas decisões do usuário um vídeo pede, com a conta, e o que fazer quando uma peça passa de 256 MiB. Corrigidos: a prévia e o final não têm música, e a capa é sempre 1280 × 720.

- **1.0.1 (2026-12-29).** Diz logo que só faz vídeo deitado, com pauta, dossiê e aprovações, e manda o vídeo em pé para a `clipforge-animation-composer`. As rotas de criar e de listar trazem o endereço inteiro.

- **1.0.0 (2026-12-29, dez Skills numa só).** Os passos da produção narrativa viram capítulos em `references/`. O que valia para todos (simular e gravar, `Idempotency-Key`, `actor`, resposta perdida, conflito, decisão da pessoa) fica escrito uma vez, em `operacao.md`. A versão gravada em `actor.skillVersion` é lida do cabeçalho. O contrato e a API não mudam, e registros com os nomes antigos continuam válidos. Corrigidos: o roteiro aceita 80 blocos (o texto dizia 40) e o encaminhamento da pauta usa o idioma dela (o texto dizia sempre `en`).

## O que veio antes

O texto completo de cada uma está no Git, no commit `31ba3418`.

| Skill antiga, com a última versão | Capítulo | O que mudou nela, em resumo |
|---|---|---|
| `clipforge-production-end-to-end` 1.1.1 | `SKILL.md` | O estilo do canal vem antes do roteiro (23/12). |
| `clipforge-production-manager` 1.1.2 | `producao-e-briefing.md`, `operacao.md`, `conferencia.md` | Smoke num comando só (23/12). |
| `clipforge-opportunity-researcher` 1.1.0 | `oportunidades.md` | Pesquisa pelo navegador, sem vidIQ, por decisão do usuário (24/12). |
| `clipforge-video-planner` 1.0.1 | `planejamento.md` | |
| `clipforge-research-dossier` 1.0.0 | `pesquisa.md` | Fonte que não é página, com `origin` e `note` (28/12). |
| `clipforge-english-scriptwriter` 1.4.0 | `roteiro.md`, `escrita-para-voz.md` | pt-BR (1.1), estrutura livre (1.3), `voiceDuration` (1.4), 80 blocos e 400 parágrafos (25/12). |
| `clipforge-visual-asset-curator` 1.2.0 | `materiais.md` | Sem banco de imagem, por decisão do usuário (24/12); peça deitada; o erro diz o campo. |
| `clipforge-timeline-editor` 1.2.0 | `montagem.md` | Relatório de atividade (1.1); vídeo numa cena (1.2). |
| `clipforge-production-renderer` 1.0.2 | `render.md` | |
| `clipforge-publication-packager` 1.3.0 | `publicacao.md` | Idioma da produção, capítulos e capa sem texto (1.2); aviso de narração sintética sem `disclosure` (1.3). |
