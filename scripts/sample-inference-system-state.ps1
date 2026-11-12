param(
    [ValidateRange(250, 10000)]
    [int]$IntervalMilliseconds = 1000
)

$ErrorActionPreference = 'SilentlyContinue'
$logicalProcessors = [Environment]::ProcessorCount
$previousCpu = @{}
$previousTimestamp = [DateTimeOffset]::UtcNow

$availability = @(
    @{ metric = 'gpu.engine_utilization_percent'; available = $true; source = 'Windows WDDM/CIM'; reason = $null },
    @{ metric = 'gpu.dedicated_bytes'; available = $true; source = 'Windows WDDM/CIM'; reason = $null },
    @{ metric = 'gpu.shared_bytes'; available = $true; source = 'Windows WDDM/CIM'; reason = $null },
    @{ metric = 'memory.available_bytes'; available = $true; source = 'Windows performance counters/CIM'; reason = $null },
    @{ metric = 'memory.committed_bytes'; available = $true; source = 'Windows performance counters/CIM'; reason = $null },
    @{ metric = 'memory.commit_limit_bytes'; available = $true; source = 'Windows performance counters/CIM'; reason = $null },
    @{ metric = 'memory.pages_per_second'; available = $true; source = 'Windows performance counters/CIM'; reason = $null },
    @{ metric = 'memory.page_reads_per_second'; available = $true; source = 'Windows performance counters/CIM'; reason = $null },
    @{ metric = 'memory.page_writes_per_second'; available = $true; source = 'Windows performance counters/CIM'; reason = $null },
    @{ metric = 'gpu.clock_mhz'; available = $false; source = 'unavailable'; reason = 'amd-smi/rocm-smi is not installed and WDDM does not expose an auditable clock counter.' },
    @{ metric = 'gpu.power_watts'; available = $false; source = 'unavailable'; reason = 'amd-smi/rocm-smi is not installed and WDDM does not expose an auditable board-power counter.' },
    @{ metric = 'gpu.temperature_celsius'; available = $false; source = 'unavailable'; reason = 'amd-smi/rocm-smi is not installed and no auditable AMD temperature provider is available.' },
    @{ metric = 'gpu.thermal_limit_celsius'; available = $false; source = 'unavailable'; reason = 'No auditable AMD thermal-limit provider is installed.' },
    @{ metric = 'gpu.power_limit_watts'; available = $false; source = 'unavailable'; reason = 'No auditable AMD power-limit provider is installed.' }
)

[Console]::Out.WriteLine((@{ kind = 'availability'; metrics = $availability } | ConvertTo-Json -Compress -Depth 6))
[Console]::Out.Flush()

while ($true) {
    $timestamp = [DateTimeOffset]::UtcNow
    $elapsed = [Math]::Max(0.001, ($timestamp - $previousTimestamp).TotalSeconds)
    $memory = Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory
    $gpuAdapters = @(Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory | ForEach-Object {
        @{
            adapterLuid = $_.Name
            dedicatedBytes = [long]$_.DedicatedUsage
            sharedBytes = [long]$_.SharedUsage
            totalCommittedBytes = [long]$_.TotalCommitted
        }
    })
    $gpuEngines = @(Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine |
        Where-Object { [double]$_.UtilizationPercentage -gt 0 } | ForEach-Object {
            $pidValue = $null
            $adapterLuid = $null
            $engineType = $null
            if ($_.Name -match '^pid_(\d+)_(luid_0x[0-9A-Fa-f]+_0x[0-9A-Fa-f]+)_phys_\d+_eng_\d+_engtype_(.+)$') {
                $pidValue = [int]$matches[1]
                $adapterLuid = $matches[2]
                $engineType = $matches[3]
            }
            @{
                processId = $pidValue
                adapterLuid = $adapterLuid
                engineType = $engineType
                utilizationPercent = [double]$_.UtilizationPercentage
            }
        })
    $activeGpuPids = @($gpuEngines | ForEach-Object { $_.processId } | Where-Object { $null -ne $_ } | Select-Object -Unique)

    $currentCpu = @{}
    $processes = @(Get-Process | ForEach-Object {
        $cpuSeconds = if ($null -eq $_.CPU) { 0.0 } else { [double]$_.CPU }
        $currentCpu[$_.Id] = $cpuSeconds
        $prior = $previousCpu[$_.Id]
        $cpuPercent = if ($null -eq $prior) { 0.0 } else {
            [Math]::Max(0.0, (($cpuSeconds - [double]$prior) / $elapsed / $logicalProcessors) * 100.0)
        }
        if ($cpuPercent -ge 0.5 -or $activeGpuPids -contains $_.Id -or $_.ProcessName -match 'ollama|llama|ClipForge') {
            @{
                processId = $_.Id
                name = $_.ProcessName
                cpuUtilizationPercent = [Math]::Round($cpuPercent, 3)
                workingSetBytes = [long]$_.WorkingSet64
                privateBytes = [long]$_.PrivateMemorySize64
            }
        }
    } | Sort-Object { -[double]$_.cpuUtilizationPercent } | Select-Object -First 20)

    $sample = @{
        kind = 'sample'
        timestamp = $timestamp.ToString('o')
        memory = @{
            availableBytes = [long]$memory.AvailableBytes
            committedBytes = [long]$memory.CommittedBytes
            commitLimitBytes = [long]$memory.CommitLimit
            pagesPerSecond = [double]$memory.PagesPersec
            pageReadsPerSecond = [double]$memory.PageReadsPersec
            pageWritesPerSecond = [double]$memory.PageWritesPersec
        }
        gpuAdapters = $gpuAdapters
        gpuEngines = $gpuEngines
        processes = $processes
    }
    [Console]::Out.WriteLine(($sample | ConvertTo-Json -Compress -Depth 8))
    [Console]::Out.Flush()

    $previousCpu = $currentCpu
    $previousTimestamp = $timestamp
    Start-Sleep -Milliseconds $IntervalMilliseconds
}
