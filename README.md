# ClipForge

Aplicação local para importar vídeos autorizados, transcrever com
faster-whisper, trocar pacotes editoriais versionados com o GPT, revisar
candidatos e renderizar vídeos verticais com legendas via FFmpeg.

A seleção editorial por modelo local foi removida. O ClipForge não instala,
configura nem consulta Ollama. O intercâmbio inicial com GPT é manual por
arquivos: o aplicativo exporta palavras indexadas e importa candidatos que são
validados integralmente contra a revisão local.

## Requisitos

- Windows 10/11;
- .NET SDK 10;
- Python 3.12;
- Node.js e npm;
- FFmpeg e ffprobe no `PATH`;
- Deno 2+ recomendado para yt-dlp; Node.js é o fallback.

O modelo Whisper padrão é `small.en`, executado localmente em CPU/int8. O
primeiro uso baixa o modelo de transcrição. Nenhum runtime de LLM é necessário.

## Preparação e execução

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

Abra `http://127.0.0.1:5173`. A API usa
`http://127.0.0.1:5187`.

## Fluxos preservados

- upload de MP4, MOV ou MKV com confirmação de autorização;
- consulta e importação autorizada do YouTube por yt-dlp;
- descoberta e aprovação manual de mídia monitorada;
- transcrição e retranscrição atômica com timestamps por palavra;
- criação manual de cortes, preview, SRT e renderização vertical;
- consulta de lotes editoriais históricos;
- ajuste ancorado em palavras, aprovação, rejeição e promoção de candidatos
  históricos para `Clip`;
- download de `clipforge.analysis-package` v1 e importação idempotente de
  `clipforge.candidate-import` v2 (com compatibilidade v1), sem aceitar
  timestamps externos;
- avaliação humana por coorte e métricas de completude, gancho, payoff,
  boundaries e redundância;
- editor não destrutivo com timeline, waveform, crop, posição, volume, fades,
  cues de legenda e undo/redo persistente;
- preparação aprovada de lotes editoriais e importação manual de métricas reais;
- download do resultado renderizado.

Análises antigas e seus candidatos continuam no SQLite. Novos lotes só nascem
de importação explícita de arquivo; não há inferência local. Jobs `analyze`
deixados como `queued` ou `running` por uma versão anterior são encerrados como
`cancelled` no startup, sem apagar execuções, chunks ou candidatos.

## Skill editorial

A Skill versionada está em
`skills/clipforge-editorial-selection/SKILL.md`. Use-a com o arquivo baixado na
área **Pacotes e candidatos**. A versão atual 1.1.0 aceita
`clipforge.analysis-package` v1 e responde somente com
`clipforge.candidate-import` v2 contendo proveniência e `candidateDocument` v2;
depois, importe esse JSON na mesma área. A v1.0.0 está arquivada para comparação.

A Skill escolhe trechos e evidências por índices de palavras. O aplicativo
valida o resultado, deriva os tempos localmente e mantém preview e aprovação
humana antes de qualquer corte ou renderização.

## Configuração

A configuração principal fica em
`backend/src/ClipForge.Api/appsettings.json`.

- `Storage`: raiz dos dados e limites de armazenamento;
- `Youtube` e `Discovery`: yt-dlp, runtime JavaScript e monitoramento;
- `Worker`: Python, modelo Whisper, idioma, threads, lote e hotwords.

O perfil padrão usa `small.en`, inglês, 10 threads e lote 8. Não altere o
modelo sem uma regressão comparável de qualidade e sincronismo.

## Validação

```powershell
dotnet build ClipForge.slnx
dotnet test ClipForge.slnx --no-build

Push-Location frontend
npm run build
npm run lint
Pop-Location

& .venv/Scripts/python.exe -m pytest worker/tests
```

Os testes do núcleo cobrem leitura de snapshots, índices globais, contrato de
candidatos, mapeamento para timestamps, refinamento de boundaries,
deduplicação e ranking determinístico. Os testes da API cobrem migrations,
revisões, importação, download, mídia, revisão/promoção e fila. Os testes
Python exercitam agrupamento de palavras e geração de SRT sem executar uma
transcrição real.

## Dados locais

Banco, vídeos, transcrições, modelos e renders ficam fora do Git. O SQLite é
evoluído por migrations; as tabelas e colunas de análises locais permanecem
para compatibilidade histórica e não devem ser removidas de forma destrutiva.

Consulte [arquitetura](docs/ARCHITECTURE.md),
[status](docs/STATUS.md), [decisões](docs/DECISIONS.md) e
[roadmap](docs/ROADMAP.md).
