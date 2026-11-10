param(
    [Parameter(Mandatory = $true)][string]$OutputPath,
    [Parameter(Mandatory = $true)][string]$StopPath,
    [Parameter(Mandatory = $true)][string]$Model
)

$peakWorkingSet = [int64]0
$peakPrivate = [int64]0
$peakGpu = [int64]0
$peakProcessCount = 0
$sampleCount = 0
$gpuFailureCount = 0
$lastGpuFailure = $null

while (-not (Test-Path -LiteralPath $StopPath)) {
    try {
        $processes = @(Get-Process -ErrorAction SilentlyContinue | Where-Object {
            $_.ProcessName -match '^(ollama|ollama app)$' -or $_.Path -match '[\\/]Ollama[\\/]'
        })
        $workingSet = [int64](($processes | Measure-Object -Property WorkingSet64 -Sum).Sum)
        $private = [int64](($processes | Measure-Object -Property PrivateMemorySize64 -Sum).Sum)
        if ($workingSet -gt $peakWorkingSet) { $peakWorkingSet = $workingSet }
        if ($private -gt $peakPrivate) { $peakPrivate = $private }
        if ($processes.Count -gt $peakProcessCount) { $peakProcessCount = $processes.Count }

        if ($processes.Count -gt 0) {
            try {
                $ids = @($processes.Id)
                $counter = Get-Counter '\GPU Process Memory(*)\Dedicated Usage' -ErrorAction Stop
                $gpu = [int64](($counter.CounterSamples | Where-Object {
                    if ($_.InstanceName -notmatch '^pid_(\d+)_') { return $false }
                    $ids -contains [int]$Matches[1]
                } | Measure-Object -Property CookedValue -Sum).Sum)
                if ($gpu -gt $peakGpu) { $peakGpu = $gpu }
            }
            catch {
                $gpuFailureCount++
                $lastGpuFailure = $_.Exception.Message
            }
        }
        $sampleCount++
    }
    catch {
        $lastGpuFailure = "Process memory sampling failed: $($_.Exception.Message)"
    }
    Start-Sleep -Milliseconds 750
}

$result = [ordered]@{
    peakWorkingSetBytes = $peakWorkingSet
    peakPrivateBytes = $peakPrivate
    peakDedicatedGpuBytes = $peakGpu
    peakProcessCount = $peakProcessCount
    sampleCount = $sampleCount
    provider = 'Windows GPU Process Memory + Process'
    unavailableReason = if ($peakGpu -eq 0 -and $gpuFailureCount -gt 0) {
        "GPU Process Memory counter unavailable after $gpuFailureCount failures: $lastGpuFailure"
    } else { $null }
    model = $Model
}
$result | ConvertTo-Json -Compress | Set-Content -LiteralPath $OutputPath -Encoding UTF8
