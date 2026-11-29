param(
    [Parameter(Mandatory)][string]$ModelFile,
    [Parameter(Mandatory)][string]$VoicesFile
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$model = (Resolve-Path -LiteralPath $ModelFile).Path
$voices = (Resolve-Path -LiteralPath $VoicesFile).Path
$modelHash = 'beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a'
$voicesHash = 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d'
if ((Get-FileHash -LiteralPath $model).Hash -ne $modelHash -or (Get-FileHash -LiteralPath $voices).Hash -ne $voicesHash) {
    throw 'Os arquivos precisam corresponder ao modelo FP32 Kokoro v1.0 e ao catálogo de vozes validados.'
}
if (!(Get-Command python -ErrorAction SilentlyContinue) -or !(Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    throw 'Instale Python 3.12 e FFmpeg antes de preparar a narração.'
}

$envDir = Join-Path $repo '.venv-narration'
$python = Join-Path $envDir 'Scripts/python.exe'
if (!(Test-Path -LiteralPath $python)) {
    python -m venv $envDir
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível criar o ambiente de narração.' }
}
& $python -m pip install -r (Join-Path $repo 'worker/narration/requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Não foi possível instalar as dependências de narração.' }

$target = Join-Path $repo 'models/kokoro'
New-Item -ItemType Directory -Force -Path $target | Out-Null
foreach ($item in @(@{ File = $model; Name = 'kokoro-v1.0.onnx'; Hash = $modelHash }, @{ File = $voices; Name = 'voices-v1.0.bin'; Hash = $voicesHash })) {
    $destination = Join-Path $target $item.Name
    if (Test-Path -LiteralPath $destination) {
        if ((Get-FileHash -LiteralPath $destination).Hash -ne $item.Hash) {
            throw "Já existe um arquivo diferente em $destination. Configure outro caminho antes de continuar."
        }
    } else {
        Copy-Item -LiteralPath $item.File -Destination $destination
    }
}
Write-Host 'Ambiente de narração preparado. Reinicie a API para usar o catálogo instalado.'
