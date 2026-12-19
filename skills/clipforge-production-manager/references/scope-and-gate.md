# Escopo da fundação (Marco 1), critérios de aceite e cenários já validados

O que esta Skill cobre e o que precisa continuar verdadeiro quando o domínio de produção narrativa muda. A arquitetura geral (entidades, gates, superfície para agentes) está em `docs/index.html`, seção `producao-narrativa`.

## O que a fundação entrega

- Entidade `ProductionProject` separada do `Project` baseado em mídia, com migrations aditivas e artefatos narrativos em armazenamento próprio.
- Estados explícitos por etapa, com fingerprint e idempotência por operação (`Idempotency-Key`).
- API local para criar, consultar, revisar e cancelar uma produção, e projeção de estado e capacidades (`clipforge.production-state`) para pessoas e agentes.
- Auditoria de cada mutação com `requestId` e, quando fornecidos, `agentRunId`, Skill e versão.
- Modo de produção narrativa no navegador: `/production` (lista e formulário) e `/production/{id}` (detalhe e retomada).
- Revisões imutáveis do briefing. O cancelamento preserva o histórico, e uma nova revisão pendente conserva a última aprovação.

## Gate de saída (critérios para qualquer mudança nesta área)

- Bancos existentes abrem sem perda; as migrations foram validadas sobre cópia de banco histórico, incluindo abrir o projeto, o documento de edição e o MP4 com o binário anterior.
- O fluxo de clips permanece inalterado.
- Uma produção vazia, sem mídia, pode ser criada, fechada e retomada, inclusive após reinício da API.
- Revisões aprovadas nunca são sobrescritas.

## Cenários validados em sandbox

Criação, aprovação humana, nova revisão, cancelamento e retomada após reinício da API foram confirmados no navegador. Os modos `dry-run` e `apply` da Skill passaram numa instância descartável. Os [cenários reproduzíveis](validation-scenarios.md) cobrem repetição, interrupção antes da resposta e recusa de confirmação por agente.
