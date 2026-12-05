param(
    [ValidateSet('Pi','LongPromptMtp')][string]$Profile = 'Pi',
    [string]$DataDir = (Join-Path $PSScriptRoot '.data'),
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $DataDir).Path
$file = @{ Pi = 'pi.json'; LongPromptMtp = 'long-prompt-mtp.json' }[$Profile]
$configPath = (Resolve-Path -LiteralPath (Join-Path $root $file)).Path
Push-Location (Join-Path $root 'source/terminal')
try {
    & $Python -u -m serve.server --engine strata --config $configPath --port 18094
    $serverExit = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $serverExit
