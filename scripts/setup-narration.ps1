<#
Prepares the narration environment.

- Kokoro (CPU, English): pass -ModelFile and -VoicesFile with the validated FP32 Kokoro v1.0 files; they are copied
  into models/kokoro after their SHA-256 is checked. This is the original behavior.
- GPU engines (Qwen3-TTS 1.7B and VoxCPM2, pt-BR and English): pass -Gpu. Installs PyTorch ROCm and the pinned
  qwen-tts and voxcpm packages in the same venv (they ran together in the F0 benchmark venv) and checks the already
  downloaded weights in -GpuModelsRoot (default: the F0 voice benchmark cache) against their published SHA-256. A
  checkpoint that is missing only hides its voices; a checkpoint with another hash stops the setup. Weights are never
  downloaded or copied here.

-WheelHouse installs offline (pip --no-index --find-links) from wheels that are already on disk. Without it, PyTorch
comes from AMD's official index and the rest from PyPI.

-EnvironmentPath chooses where the venv lives (default .venv-narration in the repository). The GPU environment takes
about 5 GB: on a machine whose repository is inside OneDrive, prefer a folder outside it (for example
%USERPROFILE%\.cache\clipforge\narration\venv-narration) and set Narration:PythonExecutable to its python.exe.
#>
param(
    [string]$ModelFile,
    [string]$VoicesFile,
    [switch]$Gpu,
    [string]$GpuModelsRoot = (Join-Path $env:USERPROFILE '.cache\clipforge\voice-bench\models'),
    [string]$WheelHouse,
    [string]$EnvironmentPath,
    [string]$BasePython = 'python'
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$kokoro = $ModelFile -or $VoicesFile
if ($kokoro -and !($ModelFile -and $VoicesFile)) { throw 'Informe -ModelFile e -VoicesFile juntos para o Kokoro.' }
if (!$kokoro -and !$Gpu) { throw 'Informe os arquivos do Kokoro (-ModelFile e -VoicesFile), -Gpu, ou ambos.' }
if (!(Get-Command $BasePython -ErrorAction SilentlyContinue) -or !(Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    throw 'Instale Python 3.12 e FFmpeg antes de preparar a narração.'
}

$modelHash = 'beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a'
$voicesHash = 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d'
if ($kokoro) {
    $model = (Resolve-Path -LiteralPath $ModelFile).Path
    $voices = (Resolve-Path -LiteralPath $VoicesFile).Path
    if ((Get-FileHash -LiteralPath $model).Hash -ne $modelHash -or (Get-FileHash -LiteralPath $voices).Hash -ne $voicesHash) {
        throw 'Os arquivos precisam corresponder ao modelo FP32 Kokoro v1.0 e ao catálogo de vozes validados.'
    }
}

if ($Gpu) {
    # Same revisions and SHA-256 as skills/clipforge-animation-benchmarks/scripts/voice/models.json and
    # backend/src/ClipForge.Api/Services/Narration/NarrationWorker.Gpu.cs (GpuModelSpec.Pinned).
    $tokenizer = '836b7b357f5ea43e889936a3709af68dfe3751881acefe4ecf0dbd30ba571258'
    $checkpoints = [ordered]@{
        'voxcpm2' = @{ 'model.safetensors' = 'f7f964cfa9da23653baec6e6f7750719977ad944ed9f95fe52fe3a620506891d'; 'audiovae.pth' = '94b5d51e107e0507d4acc976cfdadb64edd6fd06d1f751dadbf2fd1594274bf1' }
        'qwen3-tts-1.7b-customvoice' = @{ 'model.safetensors' = '38b1d5971bdbd982b561cccec982669a53b0537c3cf5e9bd4778ed07bb2f5137'; 'speech_tokenizer\model.safetensors' = $tokenizer }
        'qwen3-tts-1.7b-voicedesign' = @{ 'model.safetensors' = '391e8db219f292c515297cdceeb43e4eae67cdde35fa57e79a6a8a532fca0522'; 'speech_tokenizer\model.safetensors' = $tokenizer }
        'qwen3-tts-1.7b-base' = @{ 'model.safetensors' = '38fc7fc51c5e776e840414b6fd443962e9411b9654888fd7913e4da643cb857c'; 'speech_tokenizer\model.safetensors' = $tokenizer }
    }
    $found = 0
    foreach ($folder in $checkpoints.Keys) {
        $files = $checkpoints[$folder]
        $missing = @($files.Keys | Where-Object { !(Test-Path -LiteralPath (Join-Path $GpuModelsRoot "$folder\$_")) })
        if ($missing.Count -gt 0 -or !(Test-Path -LiteralPath (Join-Path $GpuModelsRoot "$folder\config.json"))) {
            Write-Warning "Checkpoint $folder incompleto em $GpuModelsRoot; as vozes dele não aparecerão. Este script não baixa modelos."
            continue
        }
        foreach ($file in $files.Keys) {
            $path = Join-Path $GpuModelsRoot "$folder\$file"
            if ((Get-FileHash -LiteralPath $path).Hash -ne $files[$file]) { throw "O hash de $path não confere com o checkpoint fixado." }
        }
        $found++
    }
    if ($found -eq 0) { throw "Nenhum checkpoint de GPU verificado em $GpuModelsRoot." }
    $version = & $BasePython -c "import sys; print('%d.%d' % sys.version_info[:2])"
    if ($version -ne '3.12') { throw "O PyTorch ROCm fixado exige Python 3.12; $BasePython é $version." }
}

$envDir = if ($EnvironmentPath) { [IO.Path]::GetFullPath($EnvironmentPath) } else { Join-Path $repo '.venv-narration' }
$python = Join-Path $envDir 'Scripts/python.exe'
if (!(Test-Path -LiteralPath $python)) {
    & $BasePython -m venv $envDir
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível criar o ambiente de narração.' }
}

$source = @()
if ($WheelHouse) { $source = @('--no-index', '--find-links', (Resolve-Path -LiteralPath $WheelHouse).Path) }
function Install-Packages([string[]]$Arguments, [string]$Failure) {
    & $python -m pip install --disable-pip-version-check @source @Arguments
    if ($LASTEXITCODE -ne 0) { throw $Failure }
}

Install-Packages @('-r', (Join-Path $repo 'worker/narration/requirements.txt')) 'Não foi possível instalar as dependências de narração.'
if ($Gpu) {
    $narration = Join-Path $repo 'worker/narration'
    $torchSource = if ($WheelHouse) { @() } else { @('--index-url', 'https://stable.repo.amd.com/rocm/whl-next/') }
    Install-Packages (@('-r', (Join-Path $narration 'requirements-gpu-torch.txt')) + $torchSource) 'Não foi possível instalar o PyTorch ROCm.'
    # The constraints keep every later install from replacing the ROCm build of torch.
    $constraints = Join-Path $envDir 'constraints-rocm.txt'
    Set-Content -LiteralPath $constraints -Encoding ascii -Value @('torch==2.15.0+rocm10.2.0', 'torchaudio==2.11.1+rocm10.2.0')
    Install-Packages @('-c', $constraints, '-r', (Join-Path $narration 'requirements-gpu.txt')) 'Não foi possível instalar as dependências dos motores de GPU.'
    Install-Packages @('--no-deps', 'qwen-tts==0.1.1', 'voxcpm==2.0.3') 'Não foi possível instalar o qwen-tts e o voxcpm.'
}

if ($kokoro) {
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
}

if ($EnvironmentPath) { Write-Host "Configure Narration:PythonExecutable = $python" }
$defaultModels = Join-Path $env:USERPROFILE '.cache\clipforge\voice-bench\models'
if ($Gpu -and [IO.Path]::GetFullPath($GpuModelsRoot) -ne [IO.Path]::GetFullPath($defaultModels)) {
    Write-Host "Configure Narration:Gpu:ModelsRoot = $GpuModelsRoot"
}
if ($Gpu) {
    Write-Host 'Para as vozes clonadas, configure Narration:Gpu:CloneReferenceWav e CloneReferenceText (fora do repositório).'
}
Write-Host 'Ambiente de narração preparado. Reinicie a API para usar o catálogo instalado.'
