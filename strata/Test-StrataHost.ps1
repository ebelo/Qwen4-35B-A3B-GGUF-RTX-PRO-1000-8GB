# Local diagnostics only. Does not bootstrap Python, download weights or start a service.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ConfigPath,
    [int]$Port = 18099,
    [switch]$Report
)
$ErrorActionPreference = 'Stop'
$notes = @()
$busy = @([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() |
    Where-Object { $_.Port -eq $Port -and $_.Address.ToString() -in '0.0.0.0','127.0.0.1','::' }).Count -gt 0
if ($busy) { $notes += "TCP port $Port has a listener. Check for another server before launching." }

$gpu = $null
try {
    $row = & nvidia-smi.exe -i 0 --query-gpu=name,driver_version,memory.total,memory.free,temperature.gpu,power.draw --format=csv,noheader,nounits 2>$null
    if ($LASTEXITCODE -ne 0 -or !$row) { throw 'No GPU data' }
    $gpu = $row | ConvertFrom-Csv -Header Name,Driver,TotalMiB,FreeMiB,Celsius,Watts
    if ([version]$gpu.Driver.Trim() -lt [version]'580.65') {
        $notes += 'The selected CUDA 13 engine declares a minimum NVIDIA driver of 580.65.'
    }
    # Observed usage on the 8 GB laptop plus the Windows display reserve.
    if ([int]$gpu.FreeMiB -lt 7013) {
        $notes += "GPU 0 has $($gpu.FreeMiB) MiB free. The IQ3 reference reached 6373 MiB with a 640 MiB display reserve. Close other GPU applications if possible."
    }
} catch {
    $notes += 'GPU 0 telemetry is unavailable. Check nvidia-smi and the NVIDIA driver.'
}
$ram = $null
try {
    $ram = [math]::Floor((Get-CimInstance -ClassName Win32_OperatingSystem).FreePhysicalMemory / 1024)
    if ($ram -lt 32768) {
        $notes += "Only $ram MiB of physical RAM is available. Strata may change the embedding or expert placement."
    }
} catch {
    $notes += 'Windows physical memory telemetry is unavailable.'
}

$present = Test-Path -LiteralPath $ConfigPath -PathType Leaf
$disk = $null
try {
    $absolute = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ConfigPath)
    $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($absolute))
    $disk = [math]::Floor($drive.AvailableFreeSpace / 1GB)
    if (!$present -and $disk -lt 80) {
        $notes += "Only $disk GiB free on the data volume. A fresh setup can need about 80 GiB. Existing verified trunks can reduce this."
    }
} catch {
    $notes += 'Free space on the data volume is unavailable.'
}
if ($Report) {
    [pscustomobject]@{
        GPU0 = $gpu
        AvailableRamMiB = $ram
        FreeDiskGiB = $disk
        Port = $Port
        Listening = $busy
        BaseProfile = $ConfigPath
        Prepared = $present
        Warnings = $notes
    } | ConvertTo-Json -Depth 4
}
foreach ($note in $notes) { Write-Warning $note }
if ($busy -and !$Report) { throw "Strata cannot start on occupied port $Port." }
