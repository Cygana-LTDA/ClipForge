<#
Prepares the Cenário 3D module (docs/modulo-cenario-3d.md, sections 6 and 7.2) on this machine. Idempotent.

    powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup-scene3d.ps1 [-ZipPath <zip>] [-Download] [-CheckAssets]

1. Blender 5.2.6 LTS portable, pinned by the SHA-256 of the official Windows zip, lives in
   %USERPROFILE%\.cache\clipforge\blender\5.2.6\ (outside the repository, which is in OneDrive).
   - Already installed: checks `blender --version` and, when the zip is next to it, its hash.
   - Not installed: installs from -ZipPath (a zip you already downloaded) or from the zip already in
     the cache folder. The zip must match the pinned SHA-256 or the setup stops; a zip you passed is
     never deleted or modified.
   - -Download is the only way this script touches the network (like `matte.py --download`): it
     fetches the official zip from download.blender.org into the cache folder and checks the same hash
     before using it. Nothing is ever downloaded implicitly.
2. Lists the Vulkan devices Blender sees, so the RX 9060 XT id for --gpu-device is visible.
3. -CheckAssets verifies the F0 Poly Haven files against polyhaven-f0-manifest.json (SHA-256).

No add-on is installed; the scene3d scripts always run `blender -b --factory-startup`.
#>
param(
    [string]$ZipPath,
    [switch]$Download,
    [switch]$CheckAssets,
    [string]$CacheRoot = (Join-Path $env:USERPROFILE '.cache\clipforge')
)
$ErrorActionPreference = 'Stop'

$version = '5.2.6'
$zipName = "blender-$version-windows-x64.zip"
# SHA-256 of the official zip, checked by hand on 16/12/2026 against the file from blender.org.
$zipHash = '005457c5228eb777adadc3587a8d8eef864cac730b92001f6cffd1918c1f033e'
$zipUrl = "https://download.blender.org/release/Blender5.2/$zipName"

$blenderRoot = Join-Path $CacheRoot 'blender'
$installDir = Join-Path $blenderRoot $version
$exe = Join-Path $installDir 'blender.exe'
$cachedZip = Join-Path $blenderRoot $zipName

function Test-ZipHash([string]$Path) {
    return ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() -eq $zipHash)
}

function Get-BlenderVersion([string]$Executable) {
    $line = (& $Executable --version 2>$null | Select-Object -First 1)
    if ($LASTEXITCODE -ne 0) { throw "blender.exe não respondeu a --version ($Executable)." }
    return "$line".Trim()
}

New-Item -ItemType Directory -Force -Path $blenderRoot | Out-Null

if (Test-Path -LiteralPath $exe) {
    $found = Get-BlenderVersion $exe
    if ($found -ne "Blender $version LTS") { throw "Há outro Blender em $installDir ($found). Este setup não sobrescreve; mova a pasta antes." }
    if ((Test-Path -LiteralPath $cachedZip) -and -not (Test-ZipHash $cachedZip)) {
        throw "O zip em $cachedZip não confere com o SHA-256 fixado. Confira a origem do arquivo."
    }
    Write-Host "Blender $version já instalado: $exe"
} else {
    if ($ZipPath) {
        $zip = (Resolve-Path -LiteralPath $ZipPath).Path
    } elseif (Test-Path -LiteralPath $cachedZip) {
        $zip = $cachedZip
    } elseif ($Download) {
        $partial = "$cachedZip.partial"
        Write-Host "Baixando $zipUrl (download pedido com -Download)..."
        Invoke-WebRequest -Uri $zipUrl -OutFile $partial -UseBasicParsing
        if (-not (Test-ZipHash $partial)) {
            Remove-Item -LiteralPath $partial -Force
            throw 'O zip baixado não confere com o SHA-256 fixado; nada foi instalado.'
        }
        Move-Item -LiteralPath $partial -Destination $cachedZip
        $zip = $cachedZip
    } else {
        throw "Blender $version não instalado. Passe -ZipPath com o zip oficial ($zipName) ou use -Download explicitamente."
    }
    if (-not (Test-ZipHash $zip)) { throw "O zip $zip não confere com o SHA-256 fixado ($zipHash). Nada foi instalado." }

    # Extract next to the target and move into place only when complete, so an interrupted setup
    # never leaves a half-installed 5.2.6 folder that the next run would accept. The staging name is
    # short on purpose: the deepest file in the zip has a 168-character relative path and Windows
    # PowerShell 5.1 / .NET Framework stop at MAX_PATH (260) without the long-path opt-in.
    $staging = Join-Path $blenderRoot '_x'
    if (($staging.Length + 170) -gt 259) { throw "CacheRoot longo demais para extrair o Blender sem caminhos longos: $CacheRoot" }
    if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Recurse -Force }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::ExtractToDirectory($zip, $staging)
    $inner = Join-Path $staging "blender-$version-windows-x64"
    if (-not (Test-Path -LiteralPath (Join-Path $inner 'blender.exe'))) { throw "O zip não tem a pasta esperada blender-$version-windows-x64." }
    Move-Item -LiteralPath $inner -Destination $installDir
    Remove-Item -LiteralPath $staging -Recurse -Force
    $found = Get-BlenderVersion $exe
    if ($found -ne "Blender $version LTS") { throw "Versão inesperada depois de instalar: $found" }
    Write-Host "Blender $version instalado em $installDir"
}

# The RX must be chosen by name: Cycles lists the Ryzen iGPU as a second HIP device and Vulkan as a
# second GPU. scene3d/bench resolves the Device-ID on every run (the index can change).
Write-Host 'Dispositivos Vulkan vistos pelo Blender:'
& $exe -b --factory-startup --gpu-backend vulkan --gpu-device help 2>$null | Where-Object { $_ -match '^\s+\d+\s' -or $_ -match 'Index' }

if ($CheckAssets) {
    $assetsRoot = Join-Path $CacheRoot 'scene3d-assets'
    $manifestPath = Join-Path $assetsRoot 'polyhaven-f0-manifest.json'
    if (-not (Test-Path -LiteralPath $manifestPath)) { throw "Manifesto não encontrado: $manifestPath" }
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    $bad = @()
    foreach ($entry in $manifest.files.PSObject.Properties) {
        $path = Join-Path $assetsRoot ($entry.Name -replace '/', '\')
        if (-not (Test-Path -LiteralPath $path)) { $bad += "faltando: $($entry.Name)"; continue }
        if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value.sha256) { $bad += "hash diferente: $($entry.Name)" }
    }
    if ($bad.Count -gt 0) { throw ("Assets da F0 com problema:`n" + ($bad -join "`n")) }
    Write-Host "Assets da F0 conferidos: $(@($manifest.files.PSObject.Properties).Count) arquivos."
}
Write-Host 'Cenário 3D preparado.' -ForegroundColor Green
