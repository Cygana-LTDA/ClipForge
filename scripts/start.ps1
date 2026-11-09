$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$apiDir = Join-Path $repo 'backend\src\ClipForge.Api'
$webDir = Join-Path $repo 'frontend'
$logDir = Join-Path $repo 'data\logs'
$artifactsDir = Join-Path $env:TEMP 'ClipForge-run-artifacts'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null

$api = Start-Process dotnet -ArgumentList @('run', '--artifacts-path', "`"$artifactsDir`"", '--no-launch-profile') -WorkingDirectory $apiDir -PassThru -WindowStyle Hidden `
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
    Wait-Process -Id $api.Id, $web.Id
} finally {
    Stop-Process -Id $api.Id, $web.Id -ErrorAction SilentlyContinue
}
