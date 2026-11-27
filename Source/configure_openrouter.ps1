param([string]$Model = 'nvidia/nemotron-3.5-super-vl:free')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$credentialDirectory = Join-Path $projectRoot '.runtime\credentials'
New-Item -ItemType Directory -Path $credentialDirectory -Force | Out-Null
$secureKey = Read-Host 'Paste the OpenRouter API key (input is hidden)' -AsSecureString
$protectedKey = ConvertFrom-SecureString -SecureString $secureKey
[System.IO.File]::WriteAllText((Join-Path $credentialDirectory 'openrouter.dpapi'), $protectedKey)
$configText = @"
[neurolead]
llm_url = "https://openrouter.ai/api/v1"
model = "$Model"
provider = "openai_compatible"
api_key_env = "OPENROUTER_API_KEY"
graphdb_url = ""
temperature = 0.0
seed = 42
max_tokens = 640
timeout_seconds = 180
"@
[System.IO.File]::WriteAllText((Join-Path $projectRoot 'config.toml'), $configText)
Remove-Variable secureKey,protectedKey
Write-Host 'Configured OpenRouter. The key is encrypted for this Windows account and excluded from Git.'
Write-Host 'Start the app with: .\Source\start_iteration2.ps1 -ExternalModel'
