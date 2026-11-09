# Baseline antes da Fase 2

Data: 9 de novembro de 2026.

Esta baseline congela o comportamento funcional da Fase 1 antes de migrations,
revisões de transcrição ou integração com Ollama. A tag Git
`phase2-baseline` identifica o estado exato a ser usado em comparações e
regressões.

## Validações executadas

| Área | Comando | Resultado |
| --- | --- | --- |
| API, SQLite, mídia, SRT e yt-dlp simulado | `dotnet test ClipForge.slnx --artifacts-path "$env:TEMP\ClipForge-test-artifacts" --no-restore` | 33 aprovados, 0 falhas |
| Worker de transcrição/SRT | `.\.venv\Scripts\python.exe -m pytest worker\tests -q` | 5 aprovados, 0 falhas |
| Frontend | `npm run build` em `frontend/` | aprovado |
| Frontend | `npm run lint` em `frontend/` | aprovado |

O SDK .NET validado foi o 10.0.403. Neste terminal o executável não estava no
`PATH`, por isso a execução registrada usou
`C:\Program Files\dotnet\dotnet.exe` diretamente. Os testes de mídia usaram o
FFmpeg instalado e geraram apenas vídeos sintéticos temporários.

## Dados locais protegidos

O `.gitignore` mantém fora do repositório todo o conteúdo de `data/`, exceto
`data/.gitkeep`, além de bancos SQLite, mídia, downloads parciais, caches
Python, builds, ambientes virtuais e formatos comuns de pesos de modelos. Isso
inclui o banco real, transcripts, exports, `download-request.json`,
`source.info.json` e arquivos `.part` produzidos pelo yt-dlp.

Antes de qualquer alteração de schema, o banco real deve ser copiado para um
backup recuperável e as migrations devem ser ensaiadas em outra cópia. A
baseline não adiciona, move nem altera nenhum arquivo dentro de `data/`.

## Superfície protegida do yt-dlp

As próximas etapas não devem alterar incidentalmente estes arquivos:

- `backend/src/ClipForge.Api/Services/YoutubeDownloadService.cs`
- `worker/requirements.txt`, incluindo o pin conjunto de `yt-dlp[default]` e
  `yt-dlp-ejs`
- `docs/YOUTUBE.md`
- os contratos de download em `Program.cs` e `JobQueue.cs`
- os fluxos de importação e cancelamento em `frontend/src/App.tsx`

Qualquer mudança intencional nessa superfície deve ser separada do trabalho de
seleção por IA, explicada no commit e validada contra a tag
`phase2-baseline`. No mínimo, devem continuar aprovados os testes de URL,
metadados JSON sem download, propagação de erro, progresso estruturado,
cancelamento e compatibilidade do MP4 baixado com a transcrição existente.

## Critério para avançar

Migrations e `TranscriptRevision` só podem começar depois que:

1. o commit e a tag desta baseline existirem;
2. o banco real tiver backup verificado;
3. uma cópia do SQLite real estiver disponível para o ensaio da migration;
4. as validações acima continuarem verdes.
