# ClipForge

Estúdio de vídeo que roda no seu computador. Ele importa vídeos autorizados, transcreve, corta, edita e também cria vídeos
do zero: anúncios, carrosséis, animações narradas e histórias em pixel art, em pé ou deitados.

- **Local.** Mídia, banco, transcrição, vozes e renders ficam na máquina. O aplicativo não chama serviço de IA nenhum nem usa LLM local.
- **Feito para trabalhar com um agente.** O Claude Code ou o Codex lê as [Skills](#trabalhar-com-um-agente) e usa os mesmos
  comandos e a mesma API que a tela.
- **A decisão é sua.** Estilo, cor, trilha e texto são escolhas do pedido. O ClipForge nunca publica nada.

## O que ele faz

| Para | Na tela | Pelo agente (Skill) |
|---|---|---|
| Achar os melhores trechos de um vídeo longo e cortar | Projetos, Edição | `clipforge-clips-from-video` |
| Editar um vídeo: cortes, legendas, enquadramento, zoom, B-roll, som, títulos | Edição | `clipforge-editorial-editing` |
| Corrigir a cor ou dar um visual | Edição, painel Cor | `clipforge-color` |
| Montar um anúncio vertical com pessoa gravada | Edição | `clipforge-vertical-ad` |
| Pôr a pessoa gravada numa sala 3D | | `clipforge-scene3d` |
| Fazer um carrossel em vídeo | Carrossel em vídeo | `clipforge-motion-composer` |
| Fazer uma animação narrada | Animação | `clipforge-animation-composer` |
| Contar uma história com personagens em pixel art | | `clipforge-story-animation` |
| Produzir um vídeo narrado, da pesquisa à entrega | Produção narrativa, Oportunidades, Planejamento | `clipforge-narrative-production` |
| Gerar ou testar uma narração | Produção narrativa | `clipforge-narration-producer` |
| Pesquisar tendências | Radar de Conteúdo | `clipforge-content-radar` |
| Ver o que já existe para reusar: peças, trilhas, sons, marcas | Acervo | `clipforge-asset-library` |
| Criar efeitos e música por código, tratar e misturar som | | `clipforge-sound-and-music` |

Edição, animação e história saem em pé (1080 × 1920) ou deitadas (1920 × 1080). A produção narrada é só deitada, o anúncio e o
Cenário 3D são só em pé, e o carrossel faz 4:5, 1:1 e 9:16 ([medidas](docs/index.html#formato-video)).

## Começar

Precisa de:

- Windows 10 ou 11;
- .NET SDK 10, Python 3.12 e Node.js 24 ou mais novo, com npm;
- FFmpeg e ffprobe no `PATH` (a preparação avisa, sem parar, quando a versão não é a testada);
- Deno 2 ou mais novo, recomendado para baixar do YouTube; sem ele, vale o Node.js.

Na raiz do repositório:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

Abra `http://127.0.0.1:5173`. A API fica em `http://127.0.0.1:5187`. O primeiro `start.ps1` compila a API: se ele disser que
não respondeu a tempo, rode de novo.

Isso basta para importar, transcrever, cortar e editar, e para as histórias em pixel art sem narração. A primeira transcrição
baixa o modelo do Whisper (`small.en`, em inglês, na CPU).

### O que se prepara quando for usar

Os `.ps1` rodam com o mesmo `powershell -ExecutionPolicy Bypass -File`:

| Para usar | Rode uma vez |
|---|---|
| Anúncio vertical | `npm install --prefix verticalad/renderer`, com Chrome ou Edge instalado |
| Carrossel em vídeo | `npm install --prefix carousel`, com Chrome ou Edge instalado |
| Animação e a página Acervo | [Motor de animação](#motor-de-animação) |
| Cenário 3D (só no desktop com a RX) | `scripts/setup-scene3d.ps1 -Download` e `& .venv/Scripts/python.exe -m scene3d.library fetch --download` |
| Narração por IA | [Narração](#narração) |
| Achar rostos no mapa de planos e avisar de texto em cima deles | `& .venv/Scripts/python.exe -m media.face_net --download` (modelo YuNet, MIT, 232 KB) |
| Recorte da pessoa sem fundo verde | `& .venv/Scripts/python.exe verticalad/scripts/recorte/matte.py --download` (modelo RVM, GPL-3.0) |
| Limpador de voz da Edição | [Limpador de voz](#limpador-de-voz) |

Fora o Whisper da primeira transcrição, programa e modelo só são baixados por um comando seu. Render, conferência e narração nunca
baixam nada sozinhos.

Se o YouTube parar de baixar, `& .venv/Scripts/python.exe worker/youtube/health.py` diz se ele ainda funciona nesta máquina, sem
baixar o vídeo. Se faltar o runtime JavaScript, confira o Deno e rode o `setup.ps1` de novo.

### Atualizar uma instalação

Com o app fechado e a fila vazia (`& .venv/Scripts/python.exe scheduler/scheduler.py --status`):

1. Puxe a versão nova.
2. Só ao vir de uma versão sem a pasta `verticalad/`: mova
   `skills/clipforge-vertical-ad/renderer/node_modules` para
   `verticalad/renderer/node_modules`. Quem trocou `VerticalAds__SkillRoot` por
   variável de ambiente passa a usar `VerticalAds__ProgramRoot` e
   `VerticalAds__BrandsRoot`. Só ao vir de uma versão sem a pasta `carousel/`: rode
   `npm install --prefix carousel`, ou o carrossel não desenha.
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

## Trabalhar com um agente

Abra o repositório no Claude Code ou no Codex e peça em português: «faz um carrossel sobre X», «tira as pausas desse vídeo». O
[`AGENTS.md`](AGENTS.md) traz as regras do repositório e a tabela que leva cada pedido à Skill certa. Cada Skill, em
[`skills/`](skills/), ensina a usar uma parte do sistema; o padrão de escrita delas está em [`skills/README.md`](skills/README.md).

Skill não escolhe estilo. O jeito de cada canal fica na ficha dele, em [`canais/`](canais/README.md).

A escolha de trechos por um agente passa por arquivos: a tela exporta um pacote com as palavras numeradas, o agente devolve os
candidatos por número de palavra, e o ClipForge confere tudo e calcula os tempos ([contrato](docs/index.html#editorial)).

## O que há em cada pasta

| Pasta | O que é |
|---|---|
| `backend/` | a API, o núcleo de regras (`ClipForge.Core`) e os testes deles |
| `frontend/` | a tela, em React |
| `worker/` | transcrição, recorte da pessoa, enquadramento que a segue e a verificação do YouTube |
| `verticalad/` | o programa dos anúncios verticais ([guia](verticalad/README.md)) |
| `carousel/` | o desenhista do carrossel em vídeo, o mesmo na prévia e no MP4 ([guia](carousel/README.md)) |
| `animation/` | o motor de animação |
| `pixelstudio/` | o estúdio de pixel art, com o acervo de personagens, lugares e objetos ([guia](pixelstudio/README.md)) |
| `scene3d/` | o Cenário 3D, com o Blender ([guia](scene3d/README.md)) |
| `audio/` | todo o som feito ou tratado por código, e a narração por IA ([guia](audio/README.md)) |
| `formats/` | as medidas de vídeo que os módulos dividem e as áreas da tela cobertas pelos aplicativos |
| `library/` | a lista única do que existe para reusar ([guia](library/README.md)) |
| `media/` | FFmpeg, recorte da pessoa, procura do rosto, gravação segura de arquivos e o cache da máquina, para todos os módulos |
| `radar/` | a pesquisa de tendências |
| `skills/`, `canais/` | o que os agentes leem |
| `scheduler/` | a fila que divide a CPU e a placa de vídeo ([guia](scheduler/README.md)) |
| `scripts/` | preparação, partida, testes e conferências |
| `docs/` | a [referência técnica](docs/index.html), o [diagrama dos módulos](docs/modulos.html), as [pendências](docs/pendencias.md) e os planos |

Cada assunto mora num módulo só, e `scripts/boundaries.py` confere quem pode usar quem
([regras](docs/index.html#arquitetura-fronteiras)).

## Onde ficam os arquivos

Nada disto vai para o Git:

| Pasta | O que guarda |
|---|---|
| `Clips/{projeto}/` | os cortes prontos, `{número} - {título}.mp4` |
| `Clips/Originais/` | os vídeos baixados (instalação antiga que usa `videos/` continua valendo) |
| `data/` | o banco SQLite, as transcrições, os projetos e os renders da API |
| `artifacts/` | os trabalhos dos agentes, como cada anúncio em `artifacts/vertical-ad/` |
| `voices/` | as suas gravações de referência para a voz clonada |
| `%USERPROFILE%\.cache\clipforge\` | programas e modelos pesados: Blender, narração, recorte |

### Backup e migrations

1. Pare a API antes de copiar ou restaurar o banco.
2. Preserve o SQLite, o WAL e o SHM do mesmo conjunto, quando presentes, e os
   originais, transcrições e artefatos referenciados.
3. A API copia e verifica o banco em `data\database\backups` antes de aplicar
   migrations pendentes. A cópia cobre só o SQLite, não os artefatos.
4. Rode a versão nova sobre uma cópia isolada. Verifique a integridade do banco,
   as revisões atuais, os projetos e as saídas existentes antes de usar a base real.

## Preparações detalhadas

### Motor de animação

O pacote `animation/` pede Node.js 24 ou mais novo.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup-animation.ps1
Push-Location animation
npm run build
Pop-Location
```

O script instala as dependências, baixa o `chrome-headless-shell` 159.0.8154.59 para
`%USERPROFILE%\.cache\clipforge\chrome-headless-shell\` só quando ele falta, confere o SHA-256 e mostra a placa de vídeo escolhida.
Um binário com outro hash nunca é sobrescrito: apague a pasta indicada e rode de novo. Refaça o `npm run build` depois de mudar
modelos ou elementos. Para conferir a máquina, `GET /api/animation/environment`. Desenho e contratos:
[docs/index.html#motor-animacao](docs/index.html#motor-animacao).

### Narração

A narração local tem setup próprio. Com os arquivos licenciados do Kokoro
ONNX v1.0 FP32 e seu catálogo de vozes, execute
`scripts/setup-narration.ps1 -ModelFile CAMINHO_ONNX -VoicesFile CAMINHO_BIN`.
O script valida os hashes e prepara `.venv-narration` e `models/kokoro`.
As vozes de GPU (Qwen3-TTS e VoxCPM2, pt-BR e inglês) usam
`scripts/setup-narration.ps1 -Gpu`, que confere o SHA-256 dos pesos fixados e
nunca baixa modelos.

#### Configuração da narração nesta máquina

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

#### Modelos do Whisper para a narração

A narração não procura modelo na rede. Instale uma vez, com internet:

```powershell
& .venv/Scripts/python.exe worker/transcription/install_model.py small     # português: o mínimo
& .venv/Scripts/python.exe worker/transcription/install_model.py medium    # português: erra menos, 1,5 GB
& .venv/Scripts/python.exe worker/transcription/install_model.py small.en  # inglês
```

Em português, o `medium` é usado quando está instalado. Se falta o modelo, o
trabalho de transcrição falha e diz qual comando rodar; o áudio da narração fica
pronto, e a transcrição pode ser pedida de novo.

### Limpador de voz

O limpador de voz da Edição é opcional e roda na CPU. Baixe
`deep-filter-0.5.6-x86_64-pc-windows-msvc.exe` da
[versão 0.5.6 do DeepFilterNet](https://github.com/Rikorose/DeepFilterNet/releases/tag/v0.5.6)
(27 MB, MIT ou Apache-2.0) e ponha em `%USERPROFILE%\.cache\clipforge\voice-cleaner\`, com esse nome.
`Get-FileHash` tem de dar `75e11fa16445f560cb6b021521ddb89e89270d13b83089705d98776f58fd7915`; outro arquivo
é recusado. A origem não publica essa soma
([detalhes](docs/index.html#tratamento-voz-limpador)).

## Configuração

A configuração da API fica em `backend/src/ClipForge.Api/appsettings.json`, e cada bloco está explicado em
[docs/index.html#configuracao](docs/index.html#configuracao). Uma variável de ambiente com `__` no lugar de `:` vence o arquivo. Não
troque o modelo padrão do Whisper sem comparar a qualidade e o tempo das palavras.

### Agendador da máquina

A tela, os agentes e os testes dividem o computador por uma fila só. O número de trabalhos pesados ao mesmo tempo vem de um
`machine.json` de cada máquina, em `%LOCALAPPDATA%\ClipForge\scheduler\`. Sem o arquivo, roda um por vez, com limites de 85%
([regras da fila](docs/index.html#agendador-regras)).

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
- `scheduler/scheduler.py --status` mostra o que está rodando, a fila, o motivo de cada espera e o uso da máquina.

## Validação

```powershell
& .venv/Scripts/python.exe scripts/run_tests.py --list         # as suítes
& .venv/Scripts/python.exe scripts/run_tests.py scene3d        # uma suíte
& .venv/Scripts/python.exe scripts/run_tests.py --changed      # as suítes do que você mexeu
& .venv/Scripts/python.exe scripts/run_tests.py --full         # tudo, com os renders de verdade
```

Rode os testes sempre por ele: `pytest` e `dotnet test` chamados direto não entram na fila da máquina e disputam o computador com um
render. Quem mexe em `skills/` ou no `AGENTS.md` roda também o `scripts/check_skills.py`; o `scripts/commit_paths.py` já faz isso. Para
o `git commit` comum fazer o mesmo (opcional, por máquina; o Git deixa de ler `.git/hooks`):
`git config core.hooksPath scripts/git-hooks`
