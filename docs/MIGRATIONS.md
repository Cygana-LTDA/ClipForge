# Migrations e recuperação do SQLite

O ClipForge usa migrations EF Core desde a Fase 2. A migration `Baseline` adota
bancos antigos criados por `EnsureCreated`; `AddTranscriptRevisions` adiciona o
contrato imutável de transcrição. A API aplica migrations com `MigrateAsync` na
inicialização.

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
