# Docker writes download progress to stderr; PowerShell 5 otherwise treats it
# as a terminating error. Check each native process exit code explicitly below.
$ErrorActionPreference = 'Continue'
$dockerPath = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\resources\bin\docker.exe'
if (-not (Test-Path -LiteralPath $dockerPath)) { $dockerPath = 'docker' }
$repoPath = Split-Path -Parent $PSScriptRoot
$modelPath = Join-Path $repoPath '.local\ollama'
New-Item -ItemType Directory -Force -Path $modelPath | Out-Null
$containerName = 'voicecart-local-models'
$runtimeImage = 'ollama/ollama:0.40.13@sha256:b2f0122c476bc9fe7ce679d8bb4bd555351e25e2554eefb156f61cb0a89cf429'
$existing = & $dockerPath ps -a --filter "name=^/$containerName$" --format '{{.Names}}'
if ($existing) {
    # Never replace an existing model store or restart unrelated services.
    $details = (& $dockerPath inspect $containerName | ConvertFrom-Json)[0]
    $expectedImage = & $dockerPath image inspect $runtimeImage --format '{{.Id}}'
    if ($details.Config.Labels.'voicecart.purpose' -ne 'local-models' -or $details.Image -ne $expectedImage) {
        throw 'Existing container is not the expected VoiceCart model service; inspect it manually'
    }
    & $dockerPath start $containerName
} else {
    & $dockerPath run -d --name $containerName --label voicecart.purpose=local-models -p '127.0.0.1:11434:11434' -e OLLAMA_NUM_PARALLEL=1 -e OLLAMA_MAX_LOADED_MODELS=2 -v "${modelPath}:/root/.ollama" $runtimeImage
}
if ($LASTEXITCODE -ne 0) { throw 'Could not start the dedicated Ollama service' }
$pins = @{
    'qwen3:4b-instruct-2507-q4_K_M' = '0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0'
    'all-minilm:latest' = '1b226e2802dbb772b5fc32a58f103ca1804ef7501331012de126ab22f67475ef'
}
foreach ($model in $pins.Keys) {
    & $dockerPath exec $containerName ollama pull $model
    if ($LASTEXITCODE -ne 0) { throw "Download failed for $model" }
}
$tags = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 10
foreach ($model in $pins.Keys) {
    $tag = $tags.models | Where-Object name -EQ $model
    if ($tag.digest.Replace('sha256:', '') -ne $pins[$model]) { throw "Digest mismatch for $model" }
    Write-Output "Verified pinned model: $model"
}
