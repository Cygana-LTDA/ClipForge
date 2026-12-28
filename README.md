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
- Node.js 24 ou mais novo, com npm;
- FFmpeg e ffprobe no `PATH` (a preparação avisa, sem parar, quando a versão
  não é a testada);
- Deno 2+ recomendado para yt-dlp; Node.js é o fallback.

O modelo Whisper padrão é `small.en`, executado localmente em CPU/int8. A
primeira transcrição de um vídeo baixa o modelo; a narração nunca baixa
([modelos da narração](#modelos-do-whisper-para-a-narração)). Nenhum runtime de
LLM é necessário.

## Preparação e execução

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

Abra `http://127.0.0.1:5173`. A API usa
`http://127.0.0.1:5187`. O primeiro `start.ps1` compila a API: se ele disser que
não respondeu a tempo, rode de novo.

Isso basta para importar, transcrever e cortar. O resto se prepara quando for usar
(os `.ps1` com o mesmo `powershell -ExecutionPolicy Bypass -File`):

| Para usar | Rode uma vez |
|---|---|
| Anúncio vertical | `npm install --prefix verticalad/renderer`, com Chrome ou Edge instalado |
| Motor de animação e a página Acervo | `scripts/setup-animation.ps1` e o build ([Motor de animação](#motor-de-animação)) |
| Cenário 3D (só no desktop) | `scripts/setup-scene3d.ps1 -Download` e `python -m scene3d.library fetch --download` |
| Narração | `scripts/setup-narration.ps1` (abaixo) |

Para prévias compostas, o FFmpeg precisa aceitar grafos com
`-/filter_complex` e oferecer libass, libx264 e AAC. Se o yt-dlp falhar com
o runtime JavaScript, confira Deno e o setup do worker. O extrator de TikTok
usa o extra `pin-curl-cffi` do yt-dlp. Para saber se o YouTube ainda funciona nesta
máquina, sem baixar nada: `& .venv/Scripts/python.exe worker/youtube/health.py`.

A narração local tem setup próprio. Com os arquivos licenciados do Kokoro
ONNX v1.0 FP32 e seu catálogo de vozes, execute
`scripts/setup-narration.ps1 -ModelFile CAMINHO_ONNX -VoicesFile CAMINHO_BIN`.
O script valida os hashes e prepara `.venv-narration` e `models/kokoro`.
As vozes de GPU (Qwen3-TTS e VoxCPM2, pt-BR e inglês) usam
`scripts/setup-narration.ps1 -Gpu`, que confere o SHA-256 dos pesos fixados e
nunca baixa modelos.

O limpador de voz da Edição é opcional e roda na CPU. Baixe
`deep-filter-0.5.6-x86_64-pc-windows-msvc.exe` da
[versão 0.5.6 do DeepFilterNet](https://github.com/Rikorose/DeepFilterNet/releases/tag/v0.5.6)
(27 MB, MIT ou Apache-2.0) e ponha em `%USERPROFILE%\.cache\clipforge\voice-cleaner\`, com esse nome.
`Get-FileHash` tem de dar `75e11fa16445f560cb6b021521ddb89e89270d13b83089705d98776f58fd7915`; outro arquivo
é recusado. A origem não publica essa soma
([detalhes](docs/index.html#tratamento-voz-limpador)).

### Atualizar uma instalação

Com o app fechado e a fila vazia (`& .venv/Scripts/python.exe scheduler/scheduler.py --status`):

1. Puxe a versão nova.
2. Só ao vir de uma versão sem a pasta `verticalad/`: mova
   `skills/clipforge-vertical-ad/renderer/node_modules` para
   `verticalad/renderer/node_modules`. Quem trocou `VerticalAds__SkillRoot` por
   variável de ambiente passa a usar `VerticalAds__ProgramRoot` e
   `VerticalAds__BrandsRoot`.
3. Rode `dotnet build ClipForge.slnx -m:2` e, em `animation/`, `npm run build`.
4. Atualize o Python com `& .venv/Scripts/python.exe -m pip install -r worker/requirements.txt`.
   É o passo que traz o yt-dlp novo: com um antigo, o YouTube para de baixar. O `.venv` é
   um só para todas as worktrees, então faça isso sem nenhum teste ou agente rodando. Para
   conferir com um link autorizado, longe do banco real:
   `& .venv/Scripts/python.exe scripts/youtube_trial.py LINK --start 10 --end 20 --authorization "motivo"`.
5. Abra com `scripts/start.ps1`. Se o banco precisar de migração, a API o copia
   para `data\database\backups` e confere a cópia antes; sem a cópia, ela não sobe.
6. Pacote de animação exportado antes e ainda não importado: exporte de novo, porque
   o catálogo mudou.

### Configuração da narração nesta máquina

Sem variáveis de ambiente: a API acha a narração por convenção. Os arquivos
ficam divididos assim:

- **Voz do usuário (pequena, pessoal):** na pasta `voices/` da raiz do
  repositório, que o Git ignora (só `voices/README.md` é versionado). A voz
  nunca é commitada nem enviada ao GitHub.

  ```
  voices\pt-BR\clone-reference.24k.wav   WAV 24 kHz da referência
  voices\pt-BR\clone-reference.txt       transcrição exata, UTF-8
  ```

  Espaços e quebras de linha nas pontas da transcrição são ignorados; qualquer
  outra mudança no texto ou no WAV é outra voz (crie outro perfil).
- **Venv e pesos (pesados, ~20 GB):** em `%USERPROFILE%\.cache\clipforge\`,
  fora do repositório, porque o repositório está dentro do OneDrive e eles não
  podem sincronizar. Sem `Narration:PythonExecutable`, a API usa o
  `.venv-narration` do repositório quando ele existe, senão
  `%USERPROFILE%\.cache\clipforge\narration\venv-narration\Scripts\python.exe`.
  Os pesos de GPU vêm de `Narration:Gpu:ModelsRoot`
  (`%USERPROFILE%/.cache/clipforge/voice-bench/models` no `appsettings.json`).

Configuração, quando existe, sempre vence a convenção. Para apontar outro
lugar, defina variáveis de ambiente do usuário (a API lê `__` no lugar de `:`)
e reinicie a API; a referência da voz só sai da convenção quando as duas
chaves `CloneReference*` estão definidas. Salve um script assim como UTF-8 com
BOM: o PowerShell 5.1 lê arquivos sem BOM como ANSI e corromperia os acentos da
transcrição, o que muda a identidade da voz clonada.

```powershell
# Opcional: só para sair das convenções acima.
[Environment]::SetEnvironmentVariable('Narration__PythonExecutable', 'C:\CAMINHO\venv\Scripts\python.exe', 'User')
[Environment]::SetEnvironmentVariable('Narration__Gpu__CloneReferenceWav', 'C:\CAMINHO\referencia.24k.wav', 'User')
[Environment]::SetEnvironmentVariable('Narration__Gpu__CloneReferenceText', 'Transcrição exata da referência.', 'User')
# Só se o Kokoro não estiver em models/kokoro:
[Environment]::SetEnvironmentVariable('Narration__ModelPath', 'C:\CAMINHO\kokoro-v1.0.onnx', 'User')
[Environment]::SetEnvironmentVariable('Narration__VoicesPath', 'C:\CAMINHO\voices-v1.0.bin', 'User')
```

Sem a referência, `GET /api/narration-models` lista a voz clonada em
`unavailableVoices` com o motivo (que diz onde a API procurou), e o perfil pt-BR padrão responde
`narration_voice_unavailable`. A primeira consulta ao catálogo confere o hash
de cerca de 18 GB de pesos; o resultado fica em
`data/production/narration/weight-hashes.json` e só é refeito quando caminho,
tamanho ou data de um arquivo mudam. Cada revisão de narração gerada é
transcrita pelo Whisper do pipeline, com os modelos do cache local do Hugging
Face.

### Modelos do Whisper para a narração

A narração não procura modelo na rede. Instale uma vez, com internet:

```powershell
& .venv/Scripts/python.exe worker/transcription/install_model.py small     # português: o mínimo
& .venv/Scripts/python.exe worker/transcription/install_model.py medium    # português: erra menos, 1,5 GB
& .venv/Scripts/python.exe worker/transcription/install_model.py small.en  # inglês
```

Em português, o `medium` é usado quando está instalado. Se falta o modelo, o
trabalho de transcrição falha e diz qual comando rodar; o áudio da narração fica
pronto, e a transcrição pode ser pedida de novo.

## Fluxos preservados

- upload de MP4, MOV ou MKV com confirmação de autorização;
- consulta e importação autorizada do YouTube e de VODs/clips da Twitch por yt-dlp;
- importação autorizada de links em lote, com MP3 ou vídeo por item;
- transcrição e retranscrição atômica com timestamps por palavra;
- cache PCM mono/16 kHz do áudio do Whisper, identificado por SHA-256 do vídeo-fonte e reutilizado entre tentativas e reinicializações;
- criação unitária ou em lote de cortes com renderização assíncrona automática;
- numeração, título e descrição derivados da transcrição quando não informados;
- legendas ASS animadas, destaque sincronizado de palavras e motion graphics;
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

Os MP4 finais são organizados automaticamente em
`Clips\{Nome do Projeto}\{Número} - {Título}.mp4`. A pasta do projeto é criada
no primeiro render e não há uma etapa manual de confirmação da renderização.
Vídeos baixados ficam em `Clips\Originais`; instalações antigas que já apontam
para `videos\` continuam válidas e nenhum arquivo é movido automaticamente.

Análises antigas e seus candidatos continuam no SQLite. Novos lotes só nascem
de importação explícita de arquivo; não há inferência local. Jobs `analyze`
deixados como `queued` ou `running` por uma versão anterior são encerrados como
`cancelled` no startup, sem apagar execuções, chunks ou candidatos.

## Skill editorial

A Skill versionada está em
`skills/clipforge-editorial-selection/SKILL.md`. Use-a com o arquivo baixado na
área **Pacotes e candidatos**. Ela faz cobertura cronológica
completa em blocos e uma segunda passagem global para boundaries, diversidade,
deduplicação e ranking; ela aceita
`clipforge.analysis-package` v1 e responde somente com
`clipforge.candidate-import` v2 contendo proveniência e `candidateDocument` v2;
depois, importe esse JSON na mesma área.

A Skill escolhe trechos e evidências por índices de palavras. O aplicativo
valida o resultado, deriva os tempos localmente e mantém preview e aprovação
humana antes de qualquer corte ou renderização.

## Skill end-to-end

A orquestração completa está em
`skills/clipforge-end-to-end/SKILL.md`. Use-a quando o pedido incluir o fluxo
inteiro de um projeto autorizado: retomada de estado, transcrição, exportação
do pacote, seleção editorial em duas passagens, importação auditável, produção
em pipeline, espera dos jobs e validação final dos MP4s. Ela encaminha cada
etapa para as skills editorial, importadora e produtora sem duplicar seus
contratos ou contornar a API local.

## Motor de animação

O motor de animação gera vídeos verticais a partir de um documento JSON
versionado, pela API local em `/api/animation`. A Skill
`skills/clipforge-animation-engine/SKILL.md` descreve o fluxo para agentes;
as decisões de desenho e a especificação estão em `docs/index.html#motor-animacao`.

Preparação (idempotente), na raiz do repositório. O pacote `animation/` pede
Node.js 24 ou mais novo; o renderer, 22 ou mais novo.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup-animation.ps1
Push-Location animation
npm run build
Pop-Location
```

O script confere Node.js, npm, FFmpeg e ffprobe, roda `npm ci` em
`animation/render` e em `animation/` (com `-SkipNpm`, rode você mesmo
`npm ci` nas duas pastas antes do build: `npm ci && npm run build` em
`animation/`), baixa o
`chrome-headless-shell` 159.0.8154.59 para
`%USERPROFILE%\.cache\clipforge\chrome-headless-shell\` só quando ele falta,
confere o SHA-256 do executável e mostra a GPU escolhida com o LUID. Um
binário com outro hash nunca é sobrescrito: apague a pasta indicada e rode de
novo. `npm run build` em `animation/` gera `animation/dist/runtime/` (bundle
com `build-info.json`) e `animation/dist/animation.manifest.json`; rode de novo
depois de mudar templates ou elementos. A API recusa um bundle cujos arquivos
não batem com `build-info.json`, e o renderer recusa um `runtime.js` diferente
do `bundleSha256` da entrada (`render.bundle_mismatch`). Confira a máquina com
`GET /api/animation/environment`.

Saídas em `data/animation/`: revisões em `projects/{id}/revisions/`, PNGs de
quadro e folhas de contato em `projects/{id}/previews/`, e cada render em
`renders/{jobId}/animation.mp4` com `result.json` e `frame-hashes.json`. O
render ocupa todas as vagas de trabalho pesado da API e a vaga de GPU da
máquina (veja «Agendador da máquina»). Seção opcional
`Animation` do `appsettings`: `Ffmpeg`, `Ffprobe`, `GpuMode`
(`auto`, `gpu` ou `software`), `GpuNameHint` e `PreferHardwareEncoder`.

Uso direto do renderer, para diagnóstico:
`node animation/render/cli.mjs --input <render-input.json> [--dry-run]`.
Os testes são as suítes `animation*` do `scripts/run_tests.py` (veja
[Validação](#validação)).

## Cenário 3D

Salas 3D montadas por código no Blender 5.2.6, com a pessoa filmada recortada
por cima, para o anúncio vertical. O escopo, as regras e os contratos estão em
`docs/index.html` (seção «Cenário 3D»), as pendências em `docs/pendencias.md` e
os comandos em `scene3d/README.md`. Render e
prévias só rodam no desktop com a RX 9060 XT; o Blender e os assets CC0 ficam
em `%USERPROFILE%\.cache\clipforge\` e só são baixados por comando explícito.

A Skill `skills/clipforge-scene3d/SKILL.md` conduz a peça do roteiro aprovado
ao anúncio. O documento de cena é escrito só pelos comandos de autoria, que
validam antes de gravar e guardam as revisões em `revisoes/`:

```powershell
& .venv/Scripts/python.exe -m scene3d.author new --edit edit.json --out cena/scene.json `
    --brand pixel --look sala-servidor-fria --room rack:sala-servidor:R1 --cast R1=leon
& .venv/Scripts/python.exe -m scene3d.author event --document cena/scene.json --room rack `
    --do flicker --target teto-fluorescente --word esbarra
& .venv/Scripts/python.exe -m scene3d.boards --document cena/scene.json --words <work>/words.json `
    --profile N1 --out pranchas
& .venv/Scripts/python.exe -m scene3d.author attach --document cena/scene.json --edit edit.json --profile N6
& .venv/Scripts/python.exe verticalad/scripts/montagem/build.py edit.json --work <work>
```

O `attach` declara a sala como fonte `scene3d` do `edit.json`; o build do
anúncio renderiza a sala pela fila da máquina e reaproveita o cache por take do
Cenário 3D. A entrega (perfil `N7`) só roda com a aprovação da peça pelo
usuário, registrada com a frase literal dele (`python -m scene3d.approval
record`). Aprovar não autoriza publicar.

## Configuração

A configuração principal fica em
`backend/src/ClipForge.Api/appsettings.json`.

- `Storage`: raiz dos dados e limites de armazenamento;
- `Youtube`: yt-dlp, runtime JavaScript, fila de importação de mídia e a verificação
  diária do YouTube (`HealthCheck`, com `Enabled: false` para desligar);
- `Worker`: Python, modelo Whisper, idioma, threads, lote e hotwords.
- `JobQueue`: um download, uma transcrição e até dois renders. O orçamento
  pesado (`HeavyWorkSlots`, 2) fica limitado às vagas de CPU do
  `machine.json`. Sem o arquivo, a API roda um trabalho pesado por vez.

O perfil padrão usa `small.en`, inglês, 10 threads e lote 8. Não altere o
modelo sem uma regressão comparável de qualidade e sincronismo.

### Agendador da máquina

Os scripts das Skills e a API dividem as vagas de CPU e de GPU do computador
por um agendador em `%LOCALAPPDATA%\ClipForge\scheduler\`, fora do
repositório (desenho em `docs/index.html#agendador-regras`). Há uma vaga de GPU
por máquina. O número de vagas de CPU e os limites de uso vêm de um
`machine.json` próprio de cada máquina. Sem o arquivo, roda um trabalho pesado
por vez, com limites de 85%.

Crie o arquivo **num terminal do Windows**, fora do app do Claude. Um processo
do app que cria uma pasta nova em `%LOCALAPPDATA%` a grava numa cópia
virtualizada, que o terminal não vê. Exemplo do desktop, com 2 vagas (use
`cpuSlots` 1 no PC do trabalho e nos notebooks):

```powershell
$dir = Join-Path $env:LOCALAPPDATA 'ClipForge\scheduler'
New-Item -ItemType Directory -Force $dir | Out-Null
@'
{
  "schema": "clipforge.machine-profile",
  "version": 1,
  "cpuSlots": 2,
  "limits": {"cpuPercent": 85, "ramPercent": 85, "vramPercent": 85},
  "gpuNameHint": "RX 9060 XT",
  "longJobPriority": "belowNormal"
}
'@ | Set-Content -Encoding utf8 (Join-Path $dir 'machine.json')
& .venv/Scripts/python.exe scheduler/scheduler.py --check-profile
```

- `cpuSlots` vai de 1 até metade das threads lógicas.
- Um arquivo inválido é erro, nunca conserto: a API não sobe e os scripts
  param com a mensagem.
- A API lê o arquivo na partida, então reinicie-a depois de mudar o arquivo.
- `scheduler/scheduler.py --status` mostra:
  - a configuração lida e as vagas ocupadas;
  - o uso medido de CPU, RAM e VRAM da RX;
  - a trava de medição;
  - a fila, com os tickets da API marcados `API` e o motivo de cada espera;
  - as cópias antigas dos scripts na fila de render.
- O que cada trabalho declara está em
  `scheduler/job-resources.json` (por etapa no build
  do anúncio; o Blender das prévias declara pela sala). Um trabalho sem pico
  medido ocupa a máquina inteira. `--status --json` dá o estado em JSON.
- Troca de vez entre pedaços: um trabalho longo em pedaços (as etapas do build
  do anúncio, as sessões do Blender do Cenário 3D) solta as vagas no fim de
  cada pedaço e guarda o lugar com o tempo que falta, medido no próprio
  trabalho. Uma prévia, ou um trabalho que acaba antes, roda nesse intervalo;
  se ninguém espera, o trabalho longo segue sem esperar. Ele dá a vez no
  máximo 3 vezes seguidas e nunca é interrompido no meio de um pedaço. O
  `history.jsonl` da pasta do agendador registra o início e o fim de cada vez
  e uma linha `hold` quando o limite de 3 é atingido.
- Para medir um trabalho e preencher a linha dele, rode
  `scheduler/scheduler.py --measure -- <comando>` com a máquina parada.

## Validação

```powershell
& .venv/Scripts/python.exe scripts/run_tests.py --list         # as suítes
& .venv/Scripts/python.exe scripts/run_tests.py scene3d        # uma suíte
& .venv/Scripts/python.exe scripts/run_tests.py --changed      # as suítes do que você mexeu
& .venv/Scripts/python.exe scripts/run_tests.py --full         # tudo, com os renders de verdade
```

Rode os testes sempre por ele: `pytest` e `dotnet test` chamados direto não entram
na fila da máquina e disputam o computador com um render
(`docs/index.html#fila-recursos`).

Um commit do `scripts/commit_paths.py` que mexe em `skills/` ou no `AGENTS.md` passa antes pelo `check_skills.py`.
Para o `git commit` comum fazer o mesmo (opcional, por máquina; o Git deixa de ler `.git/hooks`):
`git config core.hooksPath scripts/git-hooks`

Os testes do núcleo cobrem leitura de snapshots, índices globais, contrato de
candidatos, mapeamento para timestamps, refinamento de boundaries,
deduplicação e ranking determinístico. Os testes da API cobrem migrations,
revisões, importação, download, mídia, revisão/promoção e fila. Os testes
Python exercitam agrupamento de palavras e geração de SRT sem executar uma
transcrição real.

A suíte de Anúncios verticais usa FFmpeg, Node.js, as dependências de
`verticalad/renderer` e Chrome ou Edge para os testes de
render. Os casos de regressão de workspaces dependem dos artefatos locais.

## Dados locais

Banco, vídeos, transcrições, modelos e renders ficam fora do Git. Os renders
finais ficam em `Clips\{Nome do Projeto}` e os downloads novos em
`Clips\Originais`. O SQLite é
evoluído por migrations; as tabelas e colunas de análises locais permanecem
para compatibilidade histórica e não devem ser removidas de forma destrutiva.

### Backup e migrations

1. Pare a API antes de copiar ou restaurar o banco.
2. Preserve o SQLite, o WAL e o SHM do mesmo conjunto, quando presentes, e os
   originais, transcrições e artefatos referenciados.
3. A API copia e verifica o banco em `data\database\backups` antes de aplicar
   migrations pendentes. A cópia cobre só o SQLite, não os artefatos.
4. Rode a versão nova sobre uma cópia isolada. Verifique a integridade do banco,
   as revisões atuais, os projetos e as saídas existentes antes de usar a base real.

Consulte a [arquitetura do ClipForge](docs/index.html) para componentes,
fluxos, contratos, API e persistência.
