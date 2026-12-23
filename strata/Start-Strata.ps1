param(
    [ValidateSet('Pi','LongPromptMtp','Pi128K','Pi272KSuffix','Pi272K','Pi272KIQ4','OpenClaw512K')][string]$Profile = 'Pi272K',
    [string]$DataDir = (Join-Path $PSScriptRoot '.data'),
    [string]$Python = 'python',
    [switch]$ValidateOnly
)
$ErrorActionPreference = 'Stop'
if ($Profile -in 'Pi272K','Pi272KIQ4','OpenClaw512K') {
    $quant = if ($Profile -ne 'Pi272KIQ4') { 'UD-IQ3_XXS' } else { 'UD-IQ4_XS' }
    $fileName = if ($Profile -ne 'Pi272KIQ4') { 'pi-272k-iq3-dflash2.json' } else { 'pi-272k-dflash2.json' }
    $releaseDir = Join-Path $DataDir 'release-0.2.40'
    $configPath = Join-Path $releaseDir $fileName
    if (!(Test-Path -LiteralPath $configPath)) {
        & $Python (Join-Path $PSScriptRoot 'prepare-dflash2.py') --data-dir $DataDir --quant $quant
        if ($LASTEXITCODE -ne 0) { throw 'DFlash2 setup failed. Check the error above and rerun the launcher.' }
    }
    $configPath = (Resolve-Path -LiteralPath $configPath).Path
    $config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $bundled = Join-Path $config.cwd 'python/python.exe'
    foreach ($file in @($bundled, $config.exe, $config.tokenizer, (Join-Path $config.cwd 'serve/server.py')) + @($config.args | Where-Object { [IO.Path]::IsPathRooted($_) })) {
        if (!(Test-Path -LiteralPath $file)) { throw "Missing DFlash2 dependency: $file" }
    }
    if ($Profile -eq 'OpenClaw512K') {
        $position = [array]::IndexOf($config.args, '--max-context')
        if ($position -lt 0) { throw 'Missing --max-context in the IQ3 profile.' }
        $config.args[$position + 1] = '524288'
        $config.log = Join-Path $releaseDir 'iq3-xxs-512k-engine.log'
        $configPath = Join-Path (Resolve-Path -LiteralPath $releaseDir).Path 'openclaw-512k-iq3-dflash2.json'
        [IO.File]::WriteAllText($configPath, ($config | ConvertTo-Json -Depth 20), [Text.UTF8Encoding]::new($false))
    }
    if ($ValidateOnly) {
        & $config.exe --version
        if ($LASTEXITCODE -ne 0) { throw 'Cannot load the Strata engine.' }
        Write-Output $configPath
        return
    }
    Push-Location -LiteralPath $config.cwd
    try {
        & $bundled -u -m serve.server --engine strata --config $configPath --port 18099
        $code = $LASTEXITCODE
    } finally {
        Pop-Location
    }
    exit $code
}
if ($ValidateOnly) { throw 'Validation is supported for the DFlash2 profiles only.' }
$root = (Resolve-Path -LiteralPath $DataDir).Path
$file = @{
    Pi = 'pi.json'
    LongPromptMtp = 'long-prompt-mtp.json'
    Pi128K = 'pi-128k.json'
    Pi272KSuffix = 'pi-272k.json'
}[$Profile]
$port = @{ Pi = 18094; LongPromptMtp = 18094; Pi128K = 18097; Pi272KSuffix = 18099 }[$Profile]
$configPath = (Resolve-Path -LiteralPath (Join-Path $root $file)).Path
Push-Location (Join-Path $root 'source/terminal')
try {
    & $Python -u -m serve.server --engine strata --config $configPath --port $port
    $serverExit = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $serverExit
