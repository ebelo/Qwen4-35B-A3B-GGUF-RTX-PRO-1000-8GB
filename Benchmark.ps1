param(
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Label = 'qwen4-mtp',
    [ValidateRange(1024,65535)][int]$Port = 8094,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
& $Python (Join-Path $PSScriptRoot 'benchmark.py') $Label $Port
exit $LASTEXITCODE
