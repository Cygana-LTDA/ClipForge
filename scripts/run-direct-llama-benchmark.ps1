param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('rocm', 'vulkan')]
    [string]$Backend,
    [Parameter(Mandatory = $true)]
    [string]$ManifestPath,
    [Parameter(Mandatory = $true)]
    [string]$OutputPath,
    [ValidateRange(1024, 65535)]
    [int]$Port = 59321
)

$ErrorActionPreference = 'Stop'
$repositoryRoot = Split-Path -Parent $PSScriptRoot
$ollamaRoot = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\lib\ollama'
$server = Join-Path $ollamaRoot 'llama-server.exe'
if (-not (Test-Path -LiteralPath $server)) { throw "llama-server local não encontrado: $server" }

$modelFiles = @(ollama show qwen3.5:4b --modelfile | Select-String '^FROM (.+)$' | ForEach-Object {
    $_.Matches[0].Groups[1].Value.Trim()
})
if ($modelFiles.Count -ne 2) { throw 'Não foi possível resolver exatamente o GGUF e o projector locais de qwen3.5:4b.' }
$resolved = @($modelFiles | ForEach-Object { Get-Item -LiteralPath $_ })
$model = $resolved | Sort-Object Length -Descending | Select-Object -First 1
$projector = $resolved | Sort-Object Length | Select-Object -First 1

$backendDirectory = if ($Backend -eq 'rocm') { Join-Path $ollamaRoot 'rocm_v7_1' } else { Join-Path $ollamaRoot 'vulkan' }
$backendDll = if ($Backend -eq 'rocm') { Join-Path $backendDirectory 'ggml-hip.dll' } else { Join-Path $backendDirectory 'ggml-vulkan.dll' }
$device = if ($Backend -eq 'rocm') { 'ROCm0' } else { 'Vulkan0' }
if (-not (Test-Path -LiteralPath $backendDll)) { throw "Backend local não encontrado: $backendDll" }

$manifest = Get-Content -Raw -LiteralPath $ManifestPath | ConvertFrom-Json
$manifestPort = ([uri]$manifest.engine.baseUrl).Port
if ($manifestPort -ne $Port) { throw "A porta do manifesto ($manifestPort) difere da porta solicitada ($Port)." }

# Free only the Ollama model allocation. The server and machine are not restarted.
$unload = @{ model = 'qwen3.5:4b'; prompt = ''; stream = $false; keep_alive = 0 } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:11434/api/generate' -ContentType 'application/json' -Body $unload | Out-Null

$artifactDirectory = Split-Path -Parent ([IO.Path]::GetFullPath($OutputPath))
New-Item -ItemType Directory -Force -Path $artifactDirectory | Out-Null
$stdoutLog = Join-Path $artifactDirectory "llama-$Backend.stdout.log"
$stderrLog = Join-Path $artifactDirectory "llama-$Backend.stderr.log"
$oldPath = $env:PATH
$oldBackendPath = $env:GGML_BACKEND_PATH
$process = $null
try {
    $env:PATH = "$backendDirectory;$ollamaRoot;$oldPath"
    $env:GGML_BACKEND_PATH = $backendDll
    $arguments = @(
        '--model', $model.FullName,
        '--mmproj', $projector.FullName,
        '--port', "$Port",
        '--host', '127.0.0.1',
        '--no-webui', '--offline',
        '--ctx-size', '8192',
        '--parallel', '1',
        '--no-jinja', '--chat-template', 'chatml',
        '--flash-attn', 'auto',
        '--batch-size', '1024', '--ubatch-size', '1024',
        '--context-shift', '--keep', '4',
        '--gpu-layers', 'all', '--device', $device, '--split-mode', 'none', '--main-gpu', '0',
        '--log-verbosity', '1', '--no-log-prefix', '--no-log-timestamps'
    )
    $process = Start-Process -FilePath $server -ArgumentList $arguments -PassThru -WindowStyle Hidden `
        -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog
    $ready = $false
    for ($attempt = 0; $attempt -lt 180; $attempt++) {
        if ($process.HasExited) { throw "llama-server $Backend encerrou durante a carga (exit $($process.ExitCode))." }
        try {
            $health = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 2
            if ($health.status -eq 'ok') { $ready = $true; break }
        } catch { }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) { throw "llama-server $Backend não ficou pronto em 180 s." }

    dotnet run --project (Join-Path $repositoryRoot 'backend\tools\ClipForge.InferenceBenchmark') -- `
        run ([IO.Path]::GetFullPath($ManifestPath)) ([IO.Path]::GetFullPath($OutputPath))
    if ($LASTEXITCODE -ne 0) { throw "O benchmark direto $Backend falhou com código $LASTEXITCODE." }
}
finally {
    if ($null -ne $process -and -not $process.HasExited) { Stop-Process -Id $process.Id -Force }
    $env:PATH = $oldPath
    if ($null -eq $oldBackendPath) { Remove-Item Env:GGML_BACKEND_PATH -ErrorAction SilentlyContinue }
    else { $env:GGML_BACKEND_PATH = $oldBackendPath }
}

