$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$apiDir = Join-Path $repo 'backend\src\ClipForge.Api'
$webDir = Join-Path $repo 'frontend'
$logDir = Join-Path $repo 'data\logs'
$artifactsDir = Join-Path $env:TEMP 'ClipForge-run-artifacts'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null

# Why the Acervo's pictures should not be drawn now, or nothing. Drawing opens a browser and Python: it needs memory to
# spare under the limit of the machine queue, and nothing waiting or running there. It never takes a place in the queue.
function Get-DrawingObstacle($status) {
    if (-not $status -or $status.profileError -or -not $status.usage.ramTotalMiB) { return 'não foi possível medir o computador' }
    $jobs = @($status.jobs).Count + @($status.oldCopies).Count
    if ($jobs -gt 0) { return "há $jobs trabalho(s) na fila da máquina" }
    $spareMiB = $status.usage.ramTotalMiB * $status.profile.ramPercent / 100 - $status.usage.ramUsedMiB
    if ($spareMiB -lt 1536) { return 'há pouca memória livre ({0:N1} de {1:N1} GB em uso)' -f ($status.usage.ramUsedMiB / 1024), ($status.usage.ramTotalMiB / 1024) }
}

# The compiler server would stay open after the build, holding about 400 MB while the app runs.
$api = Start-Process dotnet -ArgumentList @('run', '--artifacts-path', "`"$artifactsDir`"", '--no-launch-profile', '--property:UseSharedCompilation=false') -WorkingDirectory $apiDir -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $logDir 'api.out.log') -RedirectStandardError (Join-Path $logDir 'api.err.log')
$web = Start-Process npm.cmd -ArgumentList @('run', 'dev', '--', '--host', '127.0.0.1') -WorkingDirectory $webDir -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $logDir 'frontend.out.log') -RedirectStandardError (Join-Path $logDir 'frontend.err.log')

try {
    $ready = $false
    foreach ($attempt in 1..40) {
        $api.Refresh(); $web.Refresh()
        if ($api.HasExited) { throw "A API encerrou durante a inicialização. Consulte data/logs/api.err.log." }
        if ($web.HasExited) { throw "O frontend encerrou durante a inicialização. Consulte data/logs/frontend.err.log." }
        try {
            $apiOk = (Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:5187/api/health' -TimeoutSec 1).StatusCode -eq 200
            $webOk = (Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:5173' -TimeoutSec 1).StatusCode -eq 200
            if ($apiOk -and $webOk) { $ready = $true; break }
        } catch { }
        Start-Sleep -Milliseconds 500
    }
    if (-not $ready) { throw 'ClipForge não respondeu em 20 segundos. Consulte data/logs/.' }

    Write-Host "ClipForge iniciado: http://127.0.0.1:5173" -ForegroundColor Green
    Write-Host "API: http://127.0.0.1:5187 | PIDs: $($api.Id), $($web.Id)"
    Write-Host 'Pressione Ctrl+C para encerrar.'

    # The pictures of the Acervo that are missing or old (docs/index.html#biblioteca). First the ready ones of another
    # checkout, of every module; then the ones made on the CPU. Cenário 3D needs Blender and the GPU, so it is only drawn when
    # somebody asks. A failure here never stops the app: the screen says what has no picture.
    $python = Join-Path $repo '.venv\Scripts\python.exe'
    if (Test-Path $python) {
        $steps = "`"$python`" -m library previews --ready"
        $drawing = '-m library previews --module pixelstudio --module verticalad --module animation --module brands'
        $status = $null
        try { $status = & $python (Join-Path $repo 'scheduler\scheduler.py') --status --json | ConvertFrom-Json } catch { }
        $obstacle = Get-DrawingObstacle $status
        if ($obstacle) { Write-Host "Figuras do Acervo não desenhadas agora: $obstacle. Para desenhar depois, nesta pasta: .venv\Scripts\python.exe $drawing" }
        else { $steps += " & `"$python`" $drawing" }
        $pictures = Start-Process cmd.exe -ArgumentList "/d /s /c `"$steps`"" -WorkingDirectory $repo -PassThru -WindowStyle Hidden `
            -RedirectStandardOutput (Join-Path $logDir 'library-previews.out.log') -RedirectStandardError (Join-Path $logDir 'library-previews.err.log')
    }
    Wait-Process -Id $api.Id, $web.Id
} finally {
    Stop-Process -Id $api.Id, $web.Id -ErrorAction SilentlyContinue
    # /T: the drawing runs in children of this process. What was already drawn stays, and the next start goes on from there.
    if ($pictures -and -not $pictures.HasExited) { cmd.exe /c "taskkill /PID $($pictures.Id) /T /F >nul 2>&1" }
}
