param(
    [string]$Baseline = (Join-Path $PSScriptRoot '..\docs\inference-benchmark\manifest.base.json'),
    [Parameter(Mandatory = $true)][string]$OutputDirectory
)

$ErrorActionPreference = 'Stop'
$baselinePath = (Resolve-Path -LiteralPath $Baseline).Path
$outputPath = [IO.Path]::GetFullPath($OutputDirectory)
New-Item -ItemType Directory -Force -Path $outputPath | Out-Null
$source = Get-Content -Raw -LiteralPath $baselinePath | ConvertFrom-Json
$baselineDirectory = Split-Path -Parent $baselinePath

function Set-PortablePayloadPaths($manifest) {
    foreach ($case in $manifest.cases) {
        $absolute = [IO.Path]::GetFullPath($case.payloadFile, $baselineDirectory)
        $case.payloadFile = [IO.Path]::GetRelativePath($outputPath, $absolute).Replace('\', '/')
    }
}

$arms = @(
    @{ Id = 'flash-1'; Property = 'flashAttention'; Value = '1' },
    @{ Id = 'flash-0'; Property = 'flashAttention'; Value = '0' },
    @{ Id = 'batch-512'; Property = 'batchSize'; Value = 512 },
    @{ Id = 'batch-1024'; Property = 'batchSize'; Value = 1024 },
    @{ Id = 'predict-1536'; Property = 'numPredict'; Value = 1536 },
    @{ Id = 'predict-1280'; Property = 'numPredict'; Value = 1280 }
)

$baselineOutput = Join-Path $outputPath 'baseline.json'
Set-PortablePayloadPaths $source
$source | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $baselineOutput -Encoding utf8
foreach ($arm in $arms) {
    $candidate = Get-Content -Raw -LiteralPath $baselinePath | ConvertFrom-Json
    Set-PortablePayloadPaths $candidate
    $candidate.armId = $arm.Id
    $candidate.runner.($arm.Property) = $arm.Value
    $destination = Join-Path $outputPath ($arm.Id + '.json')
    $candidate | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $destination -Encoding utf8
}

Write-Host "Matriz criada em $outputPath. Valide hashes e compare cada braço antes da execução."
