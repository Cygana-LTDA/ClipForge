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
- Progresso: templates JSON estruturados, separados por `download:` e `postprocess:`, com um envelope de fase em cada evento.
- Saída: seletor de formato que prioriza H.264/AAC em MP4, com fallback para outros formatos que o FFmpeg possa remuxar; `--merge-output-format mp4 --remux-video mp4`.
- Isolamento: `--no-config` impede configurações globais do usuário de alterarem o comportamento do ClipForge.
- Runtime: `--js-runtimes deno` ou `--js-runtimes node` selecionado após diagnóstico.

O template envolve cada evento com `phase=download` ou `phase=postprocess`. Assim, o fim da primeira trilha de um download 1080p não é confundido com o merge, e a interface mostra **Preparando MP4** somente quando o yt-dlp realmente inicia um pós-processador. O parser aceita esses eventos tanto em stdout quanto em stderr e continua compatível com o JSON sem envelope usado anteriormente.

### Recuperação de transferência sem dados

Downloads do YouTube usam quatro fragmentos simultâneos por padrão, enquanto downloads progressivos HTTP usam blocos de 10 MiB. O paralelismo é configurável em `Youtube:ConcurrentFragments` e fica limitado pelo backend entre 1 e 8 para evitar conexões excessivas. VODs HLS da Twitch usam o downloader FFmpeg do próprio yt-dlp: nos testes reais ele sustentou maior vazão do que os fragmentos nativos concorrentes, que podiam ficar presos em zero bytes. O ClipForge converte o progresso textual do FFmpeg em percentual, bytes, velocidade e ETA para a mesma interface. A transferência também usa timeout de socket de 15 segundos e vinte tentativas internas do yt-dlp. `Youtube:ThrottledRate` vale `500K` por padrão apenas para YouTube; abaixo desse ritmo, o yt-dlp solicita uma nova URL para escapar de uma CDN limitada ou parada. Na Twitch, a ausência de progresso inicial dispara uma nova extração após 20 segundos (`Youtube:TwitchStartupInactivityTimeoutSeconds`); depois do primeiro progresso vale o watchdog normal de 180 segundos. Quando o merge/remux começa, o limite passa a 30 minutos. `--continue` retoma transferências compatíveis; não é criada outra fila nem outra implementação de downloader. O cancelamento solicitado pelo usuário tem precedência e não dispara uma nova tentativa. Os demais limites ficam em `Youtube:DownloadSocketTimeoutSeconds`, `Youtube:DownloadInactivityTimeoutSeconds`, `Youtube:PostprocessInactivityTimeoutSeconds` e `Youtube:DownloadAttempts`.

O yt-dlp grava vídeo, áudio e merge primeiro em `%TEMP%\ClipForge\downloads\{videoId}` (ou em `Youtube:DownloadTempRoot`, quando configurado). Somente o MP4 concluído e seu `info.json` são movidos para `Youtube:DownloadDirectory`, que por padrão é `Clips\Originais`. O arquivo final usa o nome `{videoId}.mp4`, e o projeto é criado previamente apontando para esse destino; assim, quando o job termina, ele já aparece no ClipForge sem exigir importação local manual. Fontes antigas em `videos\` continuam reconhecidas e não são movidas ou apagadas pela migração. A área temporária evita que sincronizadores de nuvem, como o OneDrive, interrompam a escrita sequencial de arquivos grandes. Em cancelamento ou falha terminal, somente arquivos pertencentes ao download incompleto são removidos.

Em 10 de novembro de 2026, a tentativa local que reproduziu a falha selecionou os formatos `137+140` em 1080p. O arquivo de vídeo esperado tinha 96.471.544 bytes; o `.part` parou em 91.971.343 bytes (95,3%), sem alteração de tamanho, enquanto o processo aguardava/repetia conexões HTTPS. Não havia processo FFmpeg: portanto, nessa reprodução, era uma transferência realmente parada antes do áudio e do merge, não apenas pós-processamento sem percentual. Depois das tentativas nativas, o job falhou e a limpeza existente removeu o projeto incompleto, como previsto.

A regressão determinística simula uma parada em 72%, verifica o encerramento por inatividade, a retomada no mesmo diretório, o progresso de nova tentativa, o evento de merge e a preservação do cancelamento. A validação real com a URL pública deste documento selecionou `137+140`, baixou as duas trilhas, emitiu eventos separados de `download` e `postprocess`, mesclou o MP4 e terminou com 6.561.325 bytes. Isso valida a integração e a sintaxe dos argumentos; não afirma reproduzir as condições de rede do vídeo de aproximadamente 92 MB.

A URL fornecida durante a investigação já estava importada, portanto a mensagem de deduplicação correta não foi usada como prova do reparo. Em seguida, um vídeo inédito do canal oficial da NASA (`eXrd5sNdacA`, 87 segundos) foi importado pela interface em 1080p: o job percorreu download, merge e validação, criou o projeto de 1:26 e produziu um MP4 H.264/AAC de 27.543.812 bytes. Essa execução valida o caminho completo pela fila persistente com o backend corrigido.

## Armazenamento, duplicatas e cancelamento

Cada operação recebe um GUID e mantém metadados de controle em `data/projects/{guid}`. A mídia concluída fica em `Clips\Originais\{id}.mp4`; o `info.json` correspondente preserva os metadados completos gerados pelo yt-dlp. A URL canônica retornada pelo extrator é salva no projeto e bloqueia downloads duplicados.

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
