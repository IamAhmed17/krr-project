param([int]$Port = 8000, [int]$ModelPort = 8091, [switch]$ExternalModel, [switch]$LocalModel)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $pythonExe)) { throw 'Create the Python environment and install requirements-iteration2.txt first.' }
$runtimeRoot = Join-Path $projectRoot '.runtime\llm'
if ($LocalModel -and $ExternalModel) { throw 'Choose either LocalModel or ExternalModel.' }
if ($LocalModel) {
    $env:NEUROLEAD_LLM_URL = "http://127.0.0.1:$ModelPort/v1"
    $env:NEUROLEAD_MODEL = 'neurolead-qwen'
    $env:NEUROLEAD_PROVIDER = 'openai_compatible'
}
$configuredURL = & $pythonExe -B -c "import sys; sys.path.insert(0,sys.argv[1]); from App.config import Settings; print(Settings.load().llm_url)" $projectRoot
$useExternalModel = !$LocalModel -and ($ExternalModel -or ($configuredURL -notmatch '^http://(127\.0\.0\.1|localhost):8091/v1/?$'))
if (!$useExternalModel) {
    $serverExe = Join-Path $runtimeRoot 'bin\llama-server.exe'
    $manifestPath = Join-Path $runtimeRoot 'model_manifest.json'
    if (!(Test-Path -LiteralPath $manifestPath)) { throw 'Run Source/setup_local_llm.py first.' }
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    $modelPath = Join-Path $runtimeRoot $manifest.file
    if (!(Test-Path -LiteralPath $serverExe) -or !(Test-Path -LiteralPath $modelPath)) { throw 'Run .venv\Scripts\python.exe Source\setup_local_llm.py first.' }
    $modelReady = $false
    try { $null = Invoke-RestMethod -Uri "http://127.0.0.1:$ModelPort/health" -TimeoutSec 2; $modelReady = $true } catch {}
    if (!$modelReady) {
        $modelArguments = @('-m', ('"' + $modelPath + '"'), '--host', '127.0.0.1', '--port', $ModelPort, '--alias', 'neurolead-qwen', '-c', '4096', '-t', '4', '-np', '1', '--no-webui')
        $modelProcess = Start-Process -FilePath $serverExe -ArgumentList $modelArguments -WorkingDirectory $projectRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runtimeRoot 'server-out.log') -RedirectStandardError (Join-Path $runtimeRoot 'server-error.log')
        Set-Content -LiteralPath (Join-Path $runtimeRoot 'server.pid') -Value $modelProcess.Id
        for ($attempt = 0; $attempt -lt 90; $attempt++) {
            Start-Sleep -Milliseconds 1000
            if ($modelProcess.HasExited) { throw 'The model server stopped. Check .runtime/llm/server-error.log.' }
            try { $null = Invoke-RestMethod -Uri "http://127.0.0.1:$ModelPort/health" -TimeoutSec 2; $modelReady = $true; break } catch {}
        }
        if (!$modelReady) { throw 'The model is still loading. Check its log and retry.' }
    }
    $env:NEUROLEAD_LLM_URL = "http://127.0.0.1:$ModelPort/v1"
}
Write-Host "NeuroLead: http://127.0.0.1:$Port"
Push-Location $projectRoot
try { & $pythonExe -B -m uvicorn App.main:app --host 127.0.0.1 --port $Port } finally {
    Pop-Location
    # Only stop a model process created by this invocation, never an external server.
    if ($null -ne $modelProcess -and !$modelProcess.HasExited) { Stop-Process -Id $modelProcess.Id -ErrorAction SilentlyContinue }
}
