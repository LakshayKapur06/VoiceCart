param([switch]$MigrateWindowsStore, [switch]$WarmIntent)

# Docker writes download progress to stderr; PowerShell 5 otherwise treats it
# as a terminating error. Check each native process exit code explicitly below.
$ErrorActionPreference = 'Continue'
$dockerPath = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\resources\bin\docker.exe'
if (-not (Test-Path -LiteralPath $dockerPath)) { $dockerPath = 'docker' }
$repoPath = Split-Path -Parent $PSScriptRoot
$containerName = 'voicecart-local-models'
$backupName = 'voicecart-local-models-windows-backup'
$modelVolume = 'voicecart-ollama-models'
$runtimeImage = 'ollama/ollama:0.40.13@sha256:b2f0122c476bc9fe7ce679d8bb4bd555351e25e2554eefb156f61cb0a89cf429'
function Invoke-ModelDocker {
    & $dockerPath @args
    if ($LASTEXITCODE -ne 0) { throw 'VoiceCart Docker model command failed' }
}

$legacyStore = $false
$restoreRunning = $false
$existing = & $dockerPath ps -a --filter "name=^/$containerName$" --format '{{.Names}}'
if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop before provisioning models' }
if ($existing) {
    # Never replace an existing model store or restart unrelated services.
    $details = (& $dockerPath inspect $containerName | ConvertFrom-Json)[0]
    $expectedImage = & $dockerPath image inspect $runtimeImage --format '{{.Id}}'
    if ($details.Config.Labels.'voicecart.purpose' -ne 'local-models' -or $details.Image -ne $expectedImage) {
        throw 'Existing container is not the expected VoiceCart model service; inspect it manually'
    }
    $mount = $details.Mounts | Where-Object Destination -EQ '/root/.ollama'
    if ($mount.Type -eq 'bind') {
        if (-not $MigrateWindowsStore) {
            throw 'The Windows model mount can stall. Run this script with -MigrateWindowsStore to copy it into a Docker volume.'
        }
        $knownStore = (Resolve-Path -LiteralPath (Join-Path $repoPath '.local\ollama')).Path
        if ($mount.Source -ne $knownStore) { throw 'The existing container uses an unexpected model directory' }
        $backup = Invoke-ModelDocker ps -a --filter "name=^/$backupName$" --format '{{.Names}}'
        if ($backup) { throw 'The Windows model backup container already exists. Inspect it before migrating.' }
        $legacyStore = $true
        $restoreRunning = $details.State.Running
    } elseif ($mount.Type -ne 'volume' -or $mount.Name -ne $modelVolume) {
        throw 'The existing container uses an unexpected model store'
    }
}

$volumeExists = Invoke-ModelDocker volume ls --filter "name=^$modelVolume$" --format '{{.Name}}'
if ($volumeExists) {
    $volumeDetails = (Invoke-ModelDocker volume inspect $modelVolume | ConvertFrom-Json)[0]
    if ($volumeDetails.Labels.'voicecart.purpose' -ne 'local-models') { throw 'The named volume is not owned by VoiceCart' }
} else {
    Invoke-ModelDocker volume create --label voicecart.purpose=local-models $modelVolume
    if ($legacyStore) {
        $sourceModels = Join-Path $knownStore 'models'
        # Copy only model manifests and weights. The Windows source is read-only.
        Invoke-ModelDocker run --rm --network none --mount "type=bind,src=$sourceModels,dst=/source,readonly" --mount "type=volume,src=$modelVolume,dst=/target" --entrypoint /bin/sh $runtimeImage -c 'set -eu; mkdir -p /target/models; cp -a /source/. /target/models/'
    }
}

$pins = @{
    'qwen3:4b-instruct-2507-q4_K_M' = '0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0'
    'all-minilm:latest' = '1b226e2802dbb772b5fc32a58f103ca1804ef7501331012de126ab22f67475ef'
}

function Get-ModelTags {
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        try { return Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3 }
        catch { Start-Sleep -Milliseconds 500 }
    }
    throw 'Ollama did not become ready on port 11434'
}

$originalRenamed = $false
try {
    if ($legacyStore) {
        if ($restoreRunning) { Invoke-ModelDocker stop $containerName }
        Invoke-ModelDocker rename $containerName $backupName
        $originalRenamed = $true
    }
    if ($existing -and -not $legacyStore) {
        Invoke-ModelDocker start $containerName
    } else {
        Invoke-ModelDocker run -d --name $containerName --label voicecart.purpose=local-models -p '127.0.0.1:11434:11434' -e OLLAMA_NUM_PARALLEL=1 -e OLLAMA_MAX_LOADED_MODELS=2 --mount "type=volume,src=$modelVolume,dst=/root/.ollama" $runtimeImage
    }
    $tags = Get-ModelTags
    foreach ($model in $pins.Keys) {
        $tag = $tags.models | Where-Object name -EQ $model
        if (-not $tag) {
            Invoke-ModelDocker exec $containerName ollama pull $model
            $tags = Get-ModelTags
            $tag = $tags.models | Where-Object name -EQ $model
        }
        if (-not $tag -or $tag.digest.Replace('sha256:', '') -ne $pins[$model]) { throw "Digest mismatch for $model" }
        Write-Output "Verified pinned model: $model"
    }
} catch {
    if ($originalRenamed) {
        $replacement = Invoke-ModelDocker ps -a --filter "name=^/$containerName$" --format '{{.Names}}'
        if ($replacement) {
            Invoke-ModelDocker stop $containerName
            Invoke-ModelDocker rename $containerName "$containerName-failed-$([DateTimeOffset]::UtcNow.ToUnixTimeSeconds())"
        }
        Invoke-ModelDocker rename $backupName $containerName
        if ($restoreRunning) { Invoke-ModelDocker start $containerName }
    } elseif ($legacyStore -and $restoreRunning) {
        Invoke-ModelDocker start $containerName
    }
    throw
}

if ($WarmIntent) {
    # An empty prompt loads the same context used by the intent adapter. Keep
    # the cold model load outside the first shopper request's deadline.
    $preload = @{
        model = 'qwen3:4b-instruct-2507-q4_K_M'
        prompt = ''
        stream = $false
        keep_alive = '5m'
        options = @{ num_ctx = 4096 }
    } | ConvertTo-Json -Depth 3 -Compress
    $result = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:11434/api/generate' -ContentType 'application/json' -Body $preload -TimeoutSec 180 -ErrorAction Stop
    if (-not $result.done) { throw 'Qwen model preload did not complete' }
    Write-Output ('Local Qwen is resident. Reported load: {0:F2} seconds.' -f ($result.load_duration / 1e9))
}
