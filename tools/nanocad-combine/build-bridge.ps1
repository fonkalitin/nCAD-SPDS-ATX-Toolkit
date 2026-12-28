param(
    [string]$NanoCad = 'C:\Program Files\Nanosoft\nanoCAD x64 26.0',
    [string]$Out = (Join-Path $PSScriptRoot 'runtime\cad\bridge-build')
)
# Rebuilds the managed CAD bridge without the native SDK: the native DLLs come from runtime\cad\bridge.
# Copying the result over runtime\cad\bridge is a separate step, done only while nanoCAD is closed.
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot)
$native = Join-Path $PSScriptRoot 'runtime\cad\bridge'
$env:DOTNET_ROOT = Join-Path $root 'runtime\dotnet'
& (Join-Path $env:DOTNET_ROOT 'dotnet.exe') build (Join-Path $PSScriptRoot 'vendor\cad\src\NanoCADBridge\NanoCADBridge.csproj') -c Release -nologo -v q `
    "-p:NanoCadManagedDir=$NanoCad\bin" `
    "-p:CustomAfterMicrosoftCommonTargets=$(Join-Path $PSScriptRoot 'bridge-prebuilt-native.targets')" `
    "-p:NativeParameters412Output=$native\NanoCAD.NativeParameters412.dll" `
    "-p:NativeModelHistory421Output=$native\NanoCAD.NativeModelHistory421.dll" `
    "-p:NativeAccessibilityPrebuilt=$native\NanoCAD.NativeAccessibility.dll" `
    "-p:OutDir=$Out\"
if ($LASTEXITCODE) { throw "Сборка моста завершилась с кодом $LASTEXITCODE" }
Write-Host "Мост собран в $Out"
