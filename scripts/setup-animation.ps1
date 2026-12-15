# Prepares the animation engine renderer on this machine (idempotent).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup-animation.ps1
#
# 1. Checks Node.js, npm, FFmpeg and ffprobe.
# 2. Installs the pinned npm dependencies of animation/render (npm ci) and, when
#    the package exists, of animation/.
# 3. Downloads chrome-headless-shell 159.0.8154.59 with @puppeteer/browsers into
#    %USERPROFILE%\.cache\clipforge\chrome-headless-shell\ (outside OneDrive and
#    outside the repository: Google's redistribution terms for the binary are
#    unclear) and verifies the executable's SHA-256 recorded in F0. Skipped when
#    the binary is already there with the same hash; a binary with another hash
#    is never overwritten.
# 4. Prints the GPU adapter and its LUID (decimal, as --use-adapter-luid needs).
#    The LUID changes at every boot; the API reads it again for each render.
param(
    [switch]$SkipNpm
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$renderDir = Join-Path $repo 'animation/render'
$packageDir = Join-Path $repo 'animation'

foreach ($tool in 'node', 'npm', 'ffmpeg', 'ffprobe') {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "$tool não encontrado. Instale-o e rode o setup de novo." }
}
$nodeMajor = [int]((node --version).TrimStart('v').Split('.')[0])
if ($nodeMajor -lt 22) { throw "O renderer precisa do Node.js 22 ou mais novo (encontrado $(node --version))." }

if (-not $SkipNpm) {
    foreach ($dir in @($renderDir, $packageDir)) {
        if (-not (Test-Path -LiteralPath (Join-Path $dir 'package.json'))) { continue }
        if (-not (Test-Path -LiteralPath (Join-Path $dir 'package-lock.json'))) { throw "Falta package-lock.json em $dir; as versões precisam ficar fixas." }
        Push-Location $dir
        try {
            npm ci --no-audit --no-fund
            if ($LASTEXITCODE -ne 0) { throw "npm ci falhou em $dir." }
        } finally { Pop-Location }
    }
}

# install-browser.mjs: "present" when the hash already matches, "installed"
# after a download; it fails (and never overwrites) on any other binary.
$browserJson = node (Join-Path $renderDir 'tools/install-browser.mjs')
if ($LASTEXITCODE -ne 0) { throw 'Não foi possível preparar o chrome-headless-shell (veja a mensagem acima).' }
$browser = $browserJson | ConvertFrom-Json
Write-Host "chrome-headless-shell $($browser.version) ($($browser.status)): $($browser.executablePath)"
Write-Host "SHA-256: $($browser.sha256)"

$adapterJson = node (Join-Path $renderDir 'tools/gpu-adapter.mjs')
if ($LASTEXITCODE -ne 0) { throw 'Não foi possível listar os adaptadores DXGI.' }
$adapter = ($adapterJson -join "`n") | ConvertFrom-Json
if ($adapter.adapterLuid) {
    Write-Host "GPU para o render: $($adapter.description), LUID $($adapter.adapterLuid) (decimal; muda a cada boot)"
} else {
    Write-Warning 'Nenhuma GPU de hardware encontrada; use browser.gpu.mode = "software".'
}
Write-Host 'Motor de animação preparado.' -ForegroundColor Green
