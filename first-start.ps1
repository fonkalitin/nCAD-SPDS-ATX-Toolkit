param(
    [string]$NanoCad = "C:\Program Files\Nanosoft\nanoCAD x64 26.0",
    [switch]$CheckOnly,
    [switch]$Register
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$runtime = Join-Path $root 'runtime'
New-Item -ItemType Directory -Force $runtime | Out-Null
$report = [ordered]@{
    started = (Get-Date).ToString('s')
    root = $root
    nanocad = $NanoCad
    checks = [ordered]@{}
    next = @()
}

function Set-Check([string]$Name, [bool]$Ok, [string]$Detail) {
    $report.checks[$Name] = @{ ok = $Ok; detail = $Detail }
    $mark = if ($Ok) { 'OK' } else { 'НЕТ' }
    Write-Host ("[{0}] {1}: {2}" -f $mark, $Name, $Detail)
}

$pythonOk = $false
$pythonDetail = 'python не найден в PATH'
try {
    $ver = & python -c "import sys, tkinter; print('%d.%d x64=%s' % (sys.version_info[0], sys.version_info[1], sys.maxsize > 2**32))"
    if ($LASTEXITCODE -eq 0) {
        $pythonDetail = $ver.Trim()
        $pythonOk = $ver -match '^3\.(1[2-9]|[2-9][0-9])' -and $ver -match 'x64=True'
    }
} catch { $pythonDetail = $_.Exception.Message }
Set-Check 'python' $pythonOk $pythonDetail

$nanoOk = Test-Path "$NanoCad/bin/hostmgd.dll"
Set-Check 'nanocad' $nanoOk $(if ($nanoOk) { $NanoCad } else { "нет hostmgd.dll в $NanoCad" })

$sdkOk = Test-Path "$NanoCad/bin_nPlat"
Set-Check 'spds_sdk_folder' $sdkOk $(if ($sdkOk) { "$NanoCad/bin_nPlat" } else { 'нет bin_nPlat: сборка загрузчика СПДС не пройдёт' })

$venvOk = Test-Path "$runtime/nc2-venv/Scripts/python.exe"
Set-Check 'venv' $venvOk $(if ($venvOk) { "$runtime/nc2-venv" } else { 'окружение ещё не создано' })

$dotnetOk = Test-Path "$runtime/dotnet/dotnet.exe"
Set-Check 'dotnet' $dotnetOk $(if ($dotnetOk) { "$runtime/dotnet/dotnet.exe" } else { 'локальный .NET SDK 10 ещё не установлен' })

$dllOk = Test-Path "$root/PRPR_APISTART_NC/dist/PRPR_APISTART_NC.dll"
Set-Check 'loader_dll' $dllOk $(if ($dllOk) { 'PRPR_APISTART_NC/dist/PRPR_APISTART_NC.dll' } else { 'загрузчик ещё не собран' })

$bridgeOk = Test-Path "$root/tools/nanocad-combine/runtime/cad/bridge/NanoCADBridge.dll"
Set-Check 'cad_bridge' $bridgeOk $(if ($bridgeOk) { 'мост 470 на месте' } else { 'CAD-мост ещё не скачан' })

function Test-Port([int]$Port) {
    try {
        $client = New-Object System.Net.Sockets.TcpClient
        $iar = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
        $ok = $iar.AsyncWaitHandle.WaitOne(400)
        if ($ok -and $client.Connected) { $client.Close(); return $true }
        $client.Close(); return $false
    } catch { return $false }
}

$p8734 = Test-Port 8734
$p5080 = Test-Port 5080
$p8765 = Test-Port 8765
Set-Check 'port_8734' $p8734 $(if ($p8734) { 'API СПДС отвечает' } else { 'API СПДС не слушает 8734' })
Set-Check 'port_5080' $p5080 $(if ($p5080) { 'CAD-мост отвечает' } else { 'CAD-мост не слушает 5080' })
Set-Check 'port_8765' $p8765 $(if ($p8765) { 'MCP-шлюз отвечает' } else { 'MCP-шлюз не слушает 8765' })

if (-not $CheckOnly) {
    if (-not $pythonOk) { throw 'Сначала поставьте Python 3.12+ x64 с tkinter и повторите first-start.ps1.' }
    if (-not $nanoOk) { throw 'Сначала установите nanoCAD 26 x64 и модуль СПДС, затем повторите first-start.ps1 -NanoCad <путь>.' }
    & "$root/setup.ps1" -NanoCad $NanoCad
    if ($Register) {
        & "$root/register-autostart.ps1"
        $report.next += 'Перезапустите nanoCAD СПДС ярлыком СПДС 26.0. Перед запуском уберите DOTNET_ROOT из окружения.'
    } else {
        $report.next += 'Сборка готова. Автозагрузку регистрирует register-autostart.ps1 от администратора, затем перезапуск nanoCAD СПДС.'
    }
}

if (-not $p8765) {
    $report.next += 'После запуска nanoCAD СПДС подождите около 30 секунд и снова выполните first-start.ps1 -CheckOnly.'
}
$report.next += 'Дальше: examples/svp и examples/atx-review. Исходники комплекта заказчика в runtime/projects не публиковать.'
$report.finished = (Get-Date).ToString('s')
$reportPath = Join-Path $runtime 'first-start-report.json'
($report | ConvertTo-Json -Depth 6) | Set-Content -Path $reportPath -Encoding UTF8
Write-Host "Отчёт: $reportPath"
if (-not $pythonOk -or -not $nanoOk) { exit 2 }
exit 0
