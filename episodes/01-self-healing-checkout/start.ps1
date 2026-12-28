$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:MODEL = Join-Path $PWD 'model.gguf'
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
if (!(Test-Path $env:MODEL)) {
 Write-Host "Downloading Qwen2.5-Coder 1.5B Q4_K_M (1.12 GB)"
 Invoke-WebRequest -UseBasicParsing -Uri 'https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/resolve/main/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf' -OutFile $env:MODEL
}
if ((Get-FileHash $env:MODEL -Algorithm SHA256).Hash -ne 'cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046') { throw 'Model checksum mismatch' }
npm.cmd ci --ignore-scripts --no-audit --no-fund
if ($LASTEXITCODE) {throw 'npm failed'}
dotnet build -o bin/run
if ($LASTEXITCODE) {throw 'Build failed'}
Write-Host 'When the server is ready, open http://127.0.0.1:5182/ in your browser.'
dotnet bin/run/Checkout.dll
