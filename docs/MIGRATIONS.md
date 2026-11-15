# Migrations e recuperação do SQLite

O ClipForge usa migrations EF Core desde a Fase 2. A migration `Baseline` adota
bancos antigos criados por `EnsureCreated`; `AddTranscriptRevisions` adiciona o
contrato imutável de transcrição; `AddMonitoredDiscovery` e
`AddExternalMediaIdentity` adicionam descoberta e identidade externa;
`AddAnalysisPipeline` cria `AnalysisRuns`, `AnalysisChunks` e
`ClipCandidates`, além do payload `AnalysisRunId` em `Jobs`; e
`AddEditorialRanking` acrescenta versões/fingerprint da política, tipo efetivo,
estado do áudio e explicação/posição/estado do ranking. A API aplica
migrations com `MigrateAsync` na inicialização.

## Pipeline consciente de recursos

`AddResourceAwarePipeline` é a 13ª migration. Ela adiciona
`Clips.ProductionKey` com índice único filtrado para retries idempotentes e
`StageTimingsJson` em `Jobs` e `AnalysisRuns`. As colunas de telemetria recebem
`{}` nos registros existentes; nenhuma mídia, transcrição ou linha histórica é
movida ou removida. O smoke test de 15 de novembro de 2026 aplicou as treze
migrations num banco vazio temporário e a API respondeu `health=ok`.

A mudança de armazenamento não é uma migration de banco: downloads novos usam
`Youtube:DownloadDirectory = Clips/Originais`. Fontes antigas referenciadas em
`videos/` continuam aceitas pelo gerenciador. Não mova os arquivos antigos;
altere a configuração apenas se quiser manter outro destino explícito.

## Primeira migração validada

Em 9 de novembro de 2026, antes de alterar o banco de trabalho:

1. nenhum processo da API estava usando o SQLite e o WAL estava vazio;
2. `data/database/clipforge.db` foi copiado para
   `data/backups/20261109-before-migrations/clipforge.db`;
3. origem, backup e cópia de ensaio tiveram o mesmo SHA-256;
4. `PRAGMA integrity_check` retornou `ok` no backup e na cópia;
5. a API aplicou as migrations e o backfill primeiro na cópia;
6. as contagens de 3 projetos, 1 corte e 5 jobs foram preservadas;
7. a aplicação no banco real terminou com integridade `ok` e
   `PRAGMA foreign_key_check` vazio.

Todo o diretório `data/` é ignorado pelo Git. O backup é local e não deve ser
movido para o repositório.

## Validação da Fase 2C

Em 10 de novembro de 2026, `AddAnalysisPipeline` foi aplicada primeiro numa
cópia atual do SQLite real. A migration registrou o total de 5 migrations,
criou as três tabelas da análise e preservou 3 projetos, 1 corte, 5 jobs e 2
revisões de transcrição. O ensaio não alterou o banco de trabalho e a cópia
temporária foi removida depois da verificação.

O schema impõe unicidade de fingerprint por `AnalysisRun`, de janela por
`(AnalysisRunId, WindowIndex)`, de candidato por origem no chunk e de
`PromotedClipId` quando preenchido. Análises e candidatos permanecem vinculados
à revisão que os originou, permitindo auditoria mesmo depois de uma nova
retranscrição.

## Validação da Fase 2D

Em 10 de novembro de 2026, `AddEditorialRanking` foi aplicada numa nova cópia
byte a byte do SQLite real. O ensaio chegou a 6 migrations, `integrity_check`
retornou `ok`, `foreign_key_check` não encontrou violações e foram preservados
3 projetos, 1 corte, 5 jobs e 2 revisões. As colunas de ranking foram
confirmadas em `ClipCandidates`; a cópia temporária não substituiu o banco de
trabalho.

## Fase 2E sem alteração de schema

A revisão e promoção reutilizam `ReviewState` e `PromotedClipId`, introduzidos
por `AddAnalysisPipeline`, e os boundaries persistidos do candidato. Portanto a
Fase 2E não adiciona migration. A garantia operacional de uma promoção por
candidato combina serialização local, transação SQLite e a referência única já
existente; os testes concorrentes confirmam um único `Clip` e nenhum job de
render.

## Regressão da Fase 2F

Uma nova cópia byte a byte do banco de trabalho ainda com duas migrations
recebeu, pelo startup real da API, as quatro migrations pendentes até
`AddEditorialRanking`. A API respondeu `ok` e listou os três projetos. O
resultado teve 6 migrations, `integrity_check=ok`, zero violações de chave
estrangeira e preservou 3 projetos, 1 corte, 5 jobs e 2 revisões. O banco
original foi aberto somente para leitura e não foi migrado.

## Restaurar o backup

Feche completamente a API antes de restaurar. Preserve o banco atual para
diagnóstico e copie o backup validado de volta para
`data/database/clipforge.db`. Não misture arquivos `-wal` ou `-shm` de uma
execução diferente. Na inicialização seguinte, a API reaplicará as migrations e
o backfill.

## Ferramenta local

O manifesto `dotnet-tools.json` fixa `dotnet-ef` 10.0.14. `scripts/setup.ps1`
executa `dotnet tool restore`. Para gerar uma migration, use a ferramenta local
e mantenha a versão alinhada aos pacotes EF da API.

```powershell
dotnet tool run dotnet-ef migrations add NomeDaMigration `
  --project backend/src/ClipForge.Api/ClipForge.Api.csproj `
  --startup-project backend/src/ClipForge.Api/ClipForge.Api.csproj `
  --output-dir Data/Migrations
```
