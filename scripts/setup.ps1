$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $repo '.venv'

if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) { throw '.NET SDK 10 não encontrado.' }
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw 'Python 3.12 não encontrado.' }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { throw 'FFmpeg não encontrado.' }
if (-not (Get-Command ffprobe -ErrorAction SilentlyContinue)) { throw 'ffprobe não encontrado.' }
& (Join-Path $PSScriptRoot 'ffmpeg-version.ps1')
$deno = Get-Command deno -ErrorAction SilentlyContinue
$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $deno -and -not $node) { throw 'Instale Deno 2+ (recomendado) ou Node.js para o yt-dlp processar vídeos do YouTube.' }
if (-not $deno) { Write-Warning 'Deno não encontrado; o ClipForge usará Node.js como runtime JavaScript compatível.' }

if (-not (Test-Path $venv)) { python -m venv $venv }
& (Join-Path $venv 'Scripts\python.exe') -m pip install --upgrade pip
& (Join-Path $venv 'Scripts\python.exe') -m pip install -r (Join-Path $repo 'worker\requirements.txt') pytest
& (Join-Path $venv 'Scripts\python.exe') -m yt_dlp --version

Push-Location (Join-Path $repo 'frontend')
try { npm install } finally { Pop-Location }

Push-Location $repo
try {
    dotnet tool restore
    dotnet restore ClipForge.slnx
} finally { Pop-Location }
Write-Host 'Ambiente preparado com sucesso.' -ForegroundColor Green
