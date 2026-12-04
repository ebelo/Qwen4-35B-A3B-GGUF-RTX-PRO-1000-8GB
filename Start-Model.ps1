param(
    [string]$RuntimeDir = (Join-Path $PSScriptRoot 'runtime'),
    [string]$ModelDir = (Join-Path $PSScriptRoot 'weights'),
    [ValidateRange(65537,1048576)][int]$Context = 98304,
    [ValidateRange(0,6144)][int]$ExpertCacheMiB = 0,
    [ValidateRange(0,40)][int]$CpuExpertLayers = 36,
    [ValidateSet('f16','q8_0','q4_0')][string]$KvType = 'q8_0',
    [ValidateRange(0,8)][int]$DraftTokens = 2,
    [ValidateSet(256,512,1024,2048)][int]$BatchSize = 1024,
    [ValidateRange(1024,65535)][int]$Port = 8094
)
$ErrorActionPreference='Stop'
$server=Join-Path $RuntimeDir 'llama-server.exe'
$prefix=Join-Path $ModelDir 'Qwen4-35B-A3B-UD-Q4_K_M'
if(!(Test-Path -LiteralPath $server) -or !(Test-Path -LiteralPath "$prefix-00001-of-00002.gguf") -or !(Test-Path -LiteralPath "$prefix-00002-of-00002.gguf")){
    throw 'Qwen 4 runtime or verified model shards are missing.'
}
$options=@(
    '--model', "$prefix-00001-of-00002.gguf", '--alias', 'qwen4-local',
    '--host', '127.0.0.1', '--port', $Port, '--parallel', '1',
    '--ctx-size', $Context, '--device', 'CUDA0', '--n-gpu-layers', '99',
    '--n-cpu-moe', $CpuExpertLayers, '--moe-cache-mib', $ExpertCacheMiB,
    '--flash-attn', 'on', '--cache-type-k', $KvType, '--cache-type-v', $KvType,
    '--load-mode', 'mmap', '--lazy-mode', 'on',
    '--batch-size', $BatchSize, '--ubatch-size', [int]($BatchSize / 2),
    '--fit', 'off', '--no-warmup', '--cache-ram', '0'
)
if($DraftTokens -gt 0){$options+=@('--spec-type','draft-mtp','--spec-draft-n-max',$DraftTokens)}
& $server @options
exit $LASTEXITCODE
