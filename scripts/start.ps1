param([ValidateSet('structured', 'local', 'groq', 'hybrid')][string]$Profile = 'local')
$ErrorActionPreference = 'Stop'
$repoPath = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $repoPath
$dockerPath = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\resources\bin\docker.exe'
if (-not (Test-Path -LiteralPath $dockerPath)) { $dockerPath = 'docker' }
$pythonPath = Join-Path $repoPath '.local\audit-venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) { $pythonPath = 'python' }
if (-not (Test-Path -LiteralPath '.secrets')) {
    & $pythonPath scripts/init_secrets.py
    if ($LASTEXITCODE -ne 0) { throw 'Secret provisioning failed' }
}
foreach ($name in @('database_password', 'http_secret', 'admin_token', 'integration_token')) {
    if (-not (Test-Path -LiteralPath (Join-Path '.secrets' $name))) { throw "Missing .secrets/$name; preserve existing secrets and add a fresh private token" }
}
$composeArguments = @('compose', '-f', 'compose.yaml')
if ($Profile -ne 'structured') {
    foreach ($name in @('ggml-base.en.bin', 'en_US-ljspeech-medium.onnx', 'en_US-ljspeech-medium.onnx.json')) {
        if (-not (Test-Path -LiteralPath (Join-Path '.local/models' $name))) { throw 'Provision pinned models first: python scripts/provision_local.py and scripts/provision-ollama.ps1' }
    }
    $composeArguments += @('-f', 'compose.local.yaml')
}
if ($Profile -eq 'hybrid') {
    foreach ($name in @('groq_key', 'deepgram_key')) {
        if (-not (Test-Path -LiteralPath (Join-Path '.secrets' $name))) { throw "Create ignored .secrets/$name privately first" }
    }
    $composeArguments += @('-f', 'compose.hybrid.yaml')
}
if ($Profile -eq 'groq') {
    if (-not (Test-Path -LiteralPath '.secrets/groq_key')) { throw 'Create ignored .secrets/groq_key privately first' }
    $composeArguments += @('-f', 'compose.groq.yaml')
}
# No daemon/volume replacement or catalogue seeding happens here.
$ErrorActionPreference = 'Continue'
& $dockerPath @composeArguments up -d --build --wait
if ($LASTEXITCODE -ne 0) { throw 'Startup failed; inspect docker compose logs' }
Write-Output 'Open http://localhost:8080. Import your authoritative catalogue explicitly.'
