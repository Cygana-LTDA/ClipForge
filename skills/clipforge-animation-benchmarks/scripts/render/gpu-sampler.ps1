# Samples GPU engine utilization per adapter LUID, dedicated VRAM use, free RAM
# and the working set of chrome-headless-shell / ffmpeg, one JSON line per sample.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File gpu-sampler.ps1 -Out samples.jsonl -StopFile stop.flag
#
# Read-only. GPU counter paths are the English names, which Get-Counter accepts on
# this pt-BR Windows (verified 2026-12-10). Utilization is summed over processes
# per LUID and engine type and capped at 100, as Task Manager shows it. Each
# sample takes ~1 s because cooked utilization needs two raw readings.
param(
  [Parameter(Mandatory = $true)][string]$Out,
  [Parameter(Mandatory = $true)][string]$StopFile
)
$ErrorActionPreference = 'Stop'
$counters = @(
  '\GPU Engine(*)\Utilization Percentage',
  '\GPU Adapter Memory(*)\Dedicated Usage'
)
while (-not (Test-Path -LiteralPath $StopFile)) {
  $t = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
  try {
    $samples = (Get-Counter -Counter $counters -MaxSamples 1 -ErrorAction SilentlyContinue).CounterSamples
  } catch {
    $samples = @()
  }
  $engines = @{}
  $vram = @{}
  $availableMb = $null
  foreach ($s in $samples) {
    $name = $s.InstanceName
    if ($s.Path -like '*\gpu engine(*') {
      if ($name -match 'luid_(0x[0-9a-f]{8})_(0x[0-9a-f]{8})_phys_\d+_eng_\d+_engtype_(.*)$') {
        $key = ($Matches[1].ToUpper().Replace('0X', '0x')) + '_' + ($Matches[2].ToUpper().Replace('0X', '0x')) + '|' + $Matches[3]
        if (-not $engines.ContainsKey($key)) { $engines[$key] = 0.0 }
        $engines[$key] += [double]$s.CookedValue
      }
    } elseif ($s.Path -like '*\gpu adapter memory(*') {
      if ($name -match 'luid_(0x[0-9a-f]{8})_(0x[0-9a-f]{8})') {
        $luid = ($Matches[1].ToUpper().Replace('0X', '0x')) + '_' + ($Matches[2].ToUpper().Replace('0X', '0x'))
        if (-not $vram.ContainsKey($luid)) { $vram[$luid] = 0.0 }
        $vram[$luid] += [double]$s.CookedValue
      }
    }
  }
  # Free RAM from CIM: the "\Memory" counter path comes back localized on pt-BR
  # Windows, while the GPU counters (driver-provided) do not.
  $availableMb = [Math]::Round([double](Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024, 0)
  $engineOut = @{}
  foreach ($k in $engines.Keys) {
    $v = [Math]::Min(100.0, $engines[$k])
    if ($v -gt 0.05) { $engineOut[$k] = [Math]::Round($v, 2) }
  }
  $chrome = Get-Process -Name 'chrome-headless-shell' -ErrorAction SilentlyContinue
  $ffmpeg = Get-Process -Name 'ffmpeg' -ErrorAction SilentlyContinue
  $line = [ordered]@{
    t = $t
    engines = $engineOut
    vramBytes = $vram
    availableMb = $availableMb
    chrome = @{ count = @($chrome).Count; workingSet = [int64](($chrome | Measure-Object WorkingSet64 -Sum).Sum); private = [int64](($chrome | Measure-Object PrivateMemorySize64 -Sum).Sum) }
    ffmpeg = @{ count = @($ffmpeg).Count; workingSet = [int64](($ffmpeg | Measure-Object WorkingSet64 -Sum).Sum) }
  }
  Add-Content -LiteralPath $Out -Value ($line | ConvertTo-Json -Compress -Depth 4) -Encoding UTF8
}
