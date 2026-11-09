# Integração com YouTube via yt-dlp

O ClipForge reutiliza o projeto oficial [yt-dlp](https://github.com/yt-dlp/yt-dlp); não implementa protocolos de download. Use esta função apenas para conteúdo que você pode baixar e reutilizar de acordo com os termos da fonte e a legislação aplicável.

## Dependências no Windows

- Python 3.12 e o ambiente `.venv` do projeto.
- `yt-dlp[default]`, fixado em `worker/requirements.txt`. O extra `default` inclui `yt-dlp-ejs`.
- FFmpeg e ffprobe no `PATH` para mesclar/remuxar e validar o MP4.
- Deno 2+ no `PATH`, recomendado e habilitado por padrão pelo yt-dlp. Node.js é o fallback compatível do ClipForge.

Instale Deno e FFmpeg, abra um novo PowerShell e execute o setup:

```powershell
winget install --id DenoLand.Deno --source winget
winget install --id Gyan.FFmpeg --source winget
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup.ps1
```

Verificação manual:

```powershell
.\.venv\Scripts\python.exe -m yt_dlp --version
ffmpeg -version
ffprobe -version
deno --version
```

Se Deno não estiver instalado, verifique `node --version`. A API também expõe `GET /api/downloads/dependencies`, usado pela tela de importação.

## Atualização

Atualize o pin de `yt-dlp[default]` em `worker/requirements.txt`, execute o setup e rode toda a suíte. O componente `yt-dlp-ejs` deve ser atualizado junto com o yt-dlp; não atualize apenas um deles.

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade "yt-dlp[default]"
.\.venv\Scripts\python.exe -m yt_dlp --version
& "C:\Program Files\dotnet\dotnet.exe" test ClipForge.slnx --artifacts-path "$env:TEMP\ClipForge-test-artifacts"
```

Depois de validar a nova versão, registre-a no arquivo de requisitos para que outras instalações sejam reproduzíveis.

## Contratos usados

- Metadados: `--dump-single-json --skip-download --no-playlist`.
- Progresso: `--progress-template "download:%(progress)j"` e equivalente para pós-processamento.
- Saída: seletor de formato que prioriza H.264/AAC em MP4, com fallback para outros formatos que o FFmpeg possa remuxar; `--merge-output-format mp4 --remux-video mp4`.
- Isolamento: `--no-config` impede configurações globais do usuário de alterarem o comportamento do ClipForge.
- Runtime: `--js-runtimes deno` ou `--js-runtimes node` selecionado após diagnóstico.

O backend desserializa somente JSON emitido pelas opções estruturadas acima. stderr é guardado apenas para mensagens de erro; percentuais e metadados não dependem do texto normal do console.

## Armazenamento, duplicatas e cancelamento

Cada operação recebe um GUID e grava em `data/projects/{guid}`. O resultado esperado é `source.mp4`; `source.info.json` preserva os metadados completos gerados pelo yt-dlp. A URL canônica retornada pelo extrator é salva no projeto e bloqueia downloads duplicados.

Downloads são jobs persistidos no SQLite. O processo yt-dlp recebe um `CancellationToken`; cancelar mata a árvore do processo e remove o diretório parcial. Se o aplicativo fechar durante a operação, o job volta para a fila na próxima inicialização e o yt-dlp pode continuar o arquivo `.part`.

## Teste manual solicitado

URL de validação:

```text
https://www.youtube.com/watch?v=qgnDbQ1aM54
```

Resultado esperado da consulta: título `5 Minute Timer`, duração aproximada de 309 segundos e thumbnail do YouTube. Faça o download pela interface, aguarde o job concluir e confirme que:

1. o projeto aparece na barra lateral;
2. `data/projects/{guid}/source.mp4` existe;
3. o player abre o vídeo;
4. a ação **Transcrever vídeo** cria um job sobre esse mesmo projeto.

## Solução de problemas

- **Launcher bloqueado pelo Windows:** use `.venv\Scripts\python.exe -m yt_dlp`; esta é a configuração padrão do backend.
- **Formatos ausentes ou desafio JavaScript:** instale/atualize Deno e execute novamente o setup para atualizar também `yt-dlp-ejs`.
- **FFmpeg não encontrado:** abra um novo terminal após a instalação e confirme `ffmpeg -version` e `ffprobe -version`.
- **Vídeo privado, removido, com restrição regional ou login:** o erro do yt-dlp é exibido no job. O ClipForge não coleta cookies nem tenta contornar restrições.
