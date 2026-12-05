# Teste de reprocessamento de Reels no i7

Claude, teste a branch `codex/reels-reprocessamento` no PC de edição, com o usuário trabalhando normalmente. O objetivo é medir quanto tempo o ClipForge economiza na revisão de um Reel e conferir que o MP4 continua atualizado. Esta branch cuida do reaproveitamento. A fila de um render por vez e a prévia de cor estão em outra branch. Neste teste, rode os builds em sequência.

## Preparar a cópia de teste

- Use um Reel curto autorizado com duas ou mais tomadas. Copie o `edit.json`, o `timeline.js` e eventuais arquivos de cena para `artifacts/vertical-ad/_teste-reuso/`. Faça as referências na cópia resolverem para os brutos e trilhas autorizados originais e para os arquivos de cena da cópia. Preserve a edição e as entregas originais.
- Use sempre o mesmo `--work` nas três rodadas e mantenha os perfis de codificação do edit. O comando abaixo escreve cada MP4 e, quando houver, cada capa na pasta de teste. Evite `--overwrite`.

```powershell
$py = (Resolve-Path .venv/Scripts/python.exe).Path
$skill = 'skills/clipforge-vertical-ad/scripts'
$testRoot = (Resolve-Path 'artifacts/vertical-ad/_teste-reuso').Path
$edit = Join-Path $testRoot 'edit.json'
$work = Join-Path $testRoot 'build'

function Measure-ReelRevision([string]$revision) {
    $coverArgs = @()
    if ((Get-Content -Raw $edit | ConvertFrom-Json).cover) {
        $coverArgs = @('--cover-output', (Join-Path $testRoot "$revision.png"))
    }
    $log = Join-Path $testRoot "$revision.log"
    Measure-Command {
        & $py "$skill/whisper_lock.py" -- $py "$skill/build.py" $edit --work $work --hook main --stages words 2>&1 |
            Tee-Object -FilePath $log | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "Falha em words" }
        & $py "$skill/build.py" $edit --work $work --hook main --stages overlay,base,audio,frames,compose --workers 2 --output (Join-Path $testRoot "$revision.mp4") @coverArgs 2>&1 |
            Tee-Object -FilePath $log -Append | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "Falha no build" }
    } | Select-Object TotalSeconds
}
```

## Três rodadas

1. Rode `Measure-ReelRevision '01-referencia'` com a cópia original. Registre o tempo total, os segundos por etapa do log e se o desktop fica responsivo.
2. Mude apenas a exposição no `grade` da cópia e rode `Measure-ReelRevision '02-cor'`. Espere `Whisper do cache`, `audio: voz, trilha, efeitos e mix reaproveitados` e `quadros de interface reaproveitados`. A base e a imagem final devem ser reconstruídas. Confira a mudança de exposição no MP4 e se o áudio e os grafismos permanecem iguais.
3. Mantenha o grade da rodada 2. Mude apenas o texto visível da abertura no `timeline.js` e rode `Measure-ReelRevision '03-abertura'`. Espere `base: montagem de imagem reaproveitada`, reuso de áudio e de Whisper, e nova renderização da interface e da imagem final. Confira que o título mudou e que o miolo mantém os cortes e o sincronismo.

Compare o tempo total, o tempo por etapa e a responsividade do PC nas três rodadas. Se precisar confirmar a paridade da revisão com um build completo, repita a mesma revisão com outro `--work` e outro nome de saída.

O cache da interface vale para entradas e arquivos de saída intactos. Se a cena carregar recursos fora de `overlay/`, a interface volta a renderizar. Uma mudança visual ainda pode recodificar o MP4 inteiro. Um cache antigo de antes desta branch pode precisar ser preenchido na primeira rodada.

O teste automatizado usou mídia sintética e FFmpeg real. Ele verificou as revisões isoladas de grade e abertura, o reaproveitamento da imagem em um remux e a recuperação ao faltar um quadro. A transcrição e o processo que gera os quadros foram simulados nesse teste. Em uma checagem à parte, o renderer real reaproveitou os quadros de uma página local e pulou o cache ao carregar um arquivo fora de `overlay/`. Ainda falta medir o lote real no i7 e conferir a paridade visual com os ativos usados pela Lotus.
