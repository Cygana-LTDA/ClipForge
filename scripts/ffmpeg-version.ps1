# Says the version of the FFmpeg and the ffprobe of this machine, and warns when it is not the one ClipForge was tested with. It never
# blocks and downloads nothing. The tested number is written once, in Ffmpeg:TestedVersion of the API's appsettings.json; the API
# compares with the same one (YoutubeDownloadService.AnotherVersion).
param([string]$Settings = (Join-Path $PSScriptRoot '..\backend\src\ClipForge.Api\appsettings.json'))
$tested = (Get-Content -Raw -Encoding UTF8 $Settings | ConvertFrom-Json).Ffmpeg.TestedVersion
foreach ($program in 'FFmpeg', 'ffprobe') {
    $line = & $program.ToLowerInvariant() -version | Select-Object -First 1
    if ("$line" -notmatch '^\S+ version (\S+)') { Write-Warning "Não consegui ler a versão do $program."; continue }
    $version = $Matches[1]
    $number = $version.Split('-')[0]
    if ($number -in 'N', '') { $number = $version }
    Write-Host "$program $number"
    if ($tested -and $number -ne $tested) {
        Write-Warning "Este computador tem o $program $number, e o ClipForge foi testado com o $tested. Pode funcionar normalmente. Se um vídeo der erro ou sair diferente, comece por aqui."
    }
}
