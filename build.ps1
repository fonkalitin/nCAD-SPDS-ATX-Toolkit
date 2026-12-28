param([string]$NanoCad = "C:\Program Files\Nanosoft\nanoCAD x64 26.0")
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$dotnet = Join-Path $root 'runtime/dotnet/dotnet.exe'
if (!(Test-Path $dotnet)) { throw 'Install .NET SDK 10 into runtime/dotnet first.' }
$env:DOTNET_ROOT = Join-Path $root 'runtime/dotnet'
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$cad = Join-Path $root 'tools/nanocad-combine/vendor/cad'
Push-Location $cad
try {
    & $dotnet publish src/NanoCAD.McpServer/NanoCAD.McpServer.csproj -c Release -o (Join-Path $root 'tools/nanocad-combine/runtime/cad/server')
    if ($LASTEXITCODE) { throw 'CAD server build failed' }
} finally { Pop-Location }
& $dotnet build (Join-Path $root 'PRPR_APISTART_NC/PRPR_APISTART_NC.csproj') -c Release -p:Platform=x64 "-p:NanocadSdk=$NanoCad/bin_nPlat" "-p:NanoCadHostBin=$NanoCad/bin"
if ($LASTEXITCODE) { throw 'SPDS build failed' }
$dist = Join-Path $root 'PRPR_APISTART_NC/dist'
New-Item -ItemType Directory -Force $dist | Out-Null
Copy-Item (Join-Path $root 'PRPR_APISTART_NC/bin/x64/Release/PRPR_APISTART_NC.dll') (Join-Path $dist 'PRPR_APISTART_NC.dll') -Force
Write-Host 'CAD server and SPDS DLL built. CAD native bridge remains the verified release 470 binary.'
