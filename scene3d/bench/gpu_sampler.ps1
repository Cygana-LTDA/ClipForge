# Samples the GPU memory and engine use of ONE process per adapter LUID, plus each adapter's total
# dedicated memory, one JSON line per sample, until -StopFile exists or the process ends.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File gpu_sampler.ps1 -Out s.jsonl -StopFile stop.flag -ProcessId 1234
#
# Read-only. Same counters and English paths as
# skills/clipforge-animation-benchmarks/scripts/render/gpu-sampler.ps1 (Get-Counter accepts the English
# names on this pt-BR Windows), narrowed to the Blender PID: the per-process "GPU Process Memory"
# counter is what the VRAM budget needs (the adapter total also holds the desktop, the browser and
# other agents), and the per-process "GPU Engine" instances tell which adapter (RX or iGPU) actually
# worked. Instance names look like pid_1234_luid_0x00000000_0x00014CE9_phys_0[_eng_0_engtype_Compute 0].
# Each sample takes about 1 s (cooked utilization needs two raw readings).
param(
  [Parameter(Mandatory = $true)][string]$Out,
  [Parameter(Mandatory = $true)][string]$StopFile,
  [Parameter(Mandatory = $true)][int]$ProcessId
)
$ErrorActionPreference = 'Stop'
$prefix = "pid_$ProcessId" + '_'
$counters = @(
  "\GPU Process Memory(pid_$ProcessId*)\Dedicated Usage",
  "\GPU Process Memory(pid_$ProcessId*)\Shared Usage",
  "\GPU Engine(pid_$ProcessId*)\Utilization Percentage",
  '\GPU Adapter Memory(*)\Dedicated Usage'
)
function Format-Luid([string]$high, [string]$low) {
  return ($high.ToUpper().Replace('0X', '0x')) + '_' + ($low.ToUpper().Replace('0X', '0x'))
}
while (-not (Test-Path -LiteralPath $StopFile)) {
  if (-not (Get-Process -Id $ProcessId -ErrorAction SilentlyContinue)) { break }
  $t = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
  try {
    $samples = (Get-Counter -Counter $counters -MaxSamples 1 -ErrorAction SilentlyContinue).CounterSamples
  } catch {
    $samples = @()
  }
  $dedicated = @{}; $shared = @{}; $engines = @{}; $adapters = @{}
  foreach ($s in $samples) {
    $name = $s.InstanceName
    if ($name -notmatch 'luid_(0x[0-9a-f]{8})_(0x[0-9a-f]{8})') { continue }
    $luid = Format-Luid $Matches[1] $Matches[2]
    $path = $s.Path.ToLower()
    if ($path -like '*\gpu adapter memory(*') {
      if (-not $adapters.ContainsKey($luid)) { $adapters[$luid] = 0.0 }
      $adapters[$luid] += [double]$s.CookedValue
      continue
    }
    if (-not $name.StartsWith($prefix)) { continue }
    if ($path -like '*\gpu process memory(*dedicated usage') {
      if (-not $dedicated.ContainsKey($luid)) { $dedicated[$luid] = 0.0 }
      $dedicated[$luid] += [double]$s.CookedValue
    } elseif ($path -like '*\gpu process memory(*shared usage') {
      if (-not $shared.ContainsKey($luid)) { $shared[$luid] = 0.0 }
      $shared[$luid] += [double]$s.CookedValue
    } elseif ($path -like '*\gpu engine(*' -and $name -match 'engtype_(.*)$') {
      $key = $luid + '|' + $Matches[1]
      if (-not $engines.ContainsKey($key)) { $engines[$key] = 0.0 }
      $engines[$key] += [double]$s.CookedValue
    }
  }
  $engineOut = @{}
  foreach ($k in $engines.Keys) { if ($engines[$k] -gt 0.05) { $engineOut[$k] = [Math]::Round([Math]::Min(100.0, $engines[$k]), 2) } }
  $line = [ordered]@{ t = $t; dedicated = $dedicated; shared = $shared; engines = $engineOut; adapters = $adapters }
  Add-Content -LiteralPath $Out -Value ($line | ConvertTo-Json -Compress -Depth 4) -Encoding UTF8
}
