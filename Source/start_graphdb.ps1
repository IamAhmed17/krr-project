param([int]$Port = 7201)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$AppRoot = Join-Path $env:USERPROFILE 'AppData\Local\GraphDB Desktop\app'
$JavaExe = Join-Path $env:USERPROFILE 'AppData\Local\GraphDB Desktop\runtime\bin\java.exe'
if (!(Test-Path -LiteralPath $JavaExe)) { throw 'GraphDB Desktop was not found. Start your installed GraphDB manually instead.' }
$DataRoot = Join-Path $ProjectRoot '.runtime\graphdb_property_audit'
New-Item -ItemType Directory -Force -Path $DataRoot | Out-Null
$LicensePath = Join-Path $env:USERPROFILE 'AppData\Roaming\GraphDB\work\graphdb.license'
$LicenseArg = @()
if (Test-Path -LiteralPath $LicensePath) { $LicenseArg = @("-Dgraphdb.license.file=$LicensePath") }
Write-Host "Starting GraphDB at http://localhost:$Port with project data at $DataRoot"
& $JavaExe '-Xms256m' '-Xmx1536m' '--add-exports' 'jdk.management.agent/jdk.internal.agent=ALL-UNNAMED' '--add-opens' 'java.base/java.lang=ALL-UNNAMED' '--enable-native-access=ALL-UNNAMED' "-Dgraphdb.dist=$AppRoot" "-Dgraphdb.home=$DataRoot" "-Dgraphdb.connector.port=$Port" @LicenseArg '-cp' "$AppRoot\lib\*" 'com.ontotext.graphdb.server.GraphDBWorkbench'
