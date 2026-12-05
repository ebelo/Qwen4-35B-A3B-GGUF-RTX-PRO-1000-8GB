param(
    [ValidateSet('Pi','LongPromptMtp','Pi128K','Pi272K')][string]$Profile = 'Pi272K',
    [string]$DataDir = (Join-Path $PSScriptRoot '.data'),
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $DataDir).Path
$file = @{
    Pi = 'pi.json'
    LongPromptMtp = 'long-prompt-mtp.json'
    Pi128K = 'pi-128k.json'
    Pi272K = 'pi-272k.json'
}[$Profile]
$port = @{ Pi = 18094; LongPromptMtp = 18094; Pi128K = 18097; Pi272K = 18099 }[$Profile]
$configPath = (Resolve-Path -LiteralPath (Join-Path $root $file)).Path
Push-Location (Join-Path $root 'source/terminal')
try {
    & $Python -u -m serve.server --engine strata --config $configPath --port $port
    $serverExit = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $serverExit
