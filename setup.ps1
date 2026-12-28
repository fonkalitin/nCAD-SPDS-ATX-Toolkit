param([string]$NanoCad = "C:\Program Files\Nanosoft\nanoCAD x64 26.0")
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$runtime = Join-Path $root 'runtime'
New-Item -ItemType Directory -Force $runtime | Out-Null
if (!(Test-Path "$NanoCad/bin/hostmgd.dll")) { throw 'Не найден nanoCAD 26. Укажите -NanoCad.' }
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (!$pythonCmd) { throw 'Требуется Python 3.12+ x64 с tkinter.' }
$pyCheck = & python -c "import sys, tkinter; print(sys.version_info[0], sys.version_info[1], sys.maxsize > 2**32)"
if ($LASTEXITCODE) { throw 'Python не запускается или нет tkinter.' }
$parts = $pyCheck.Trim().Split(' ')
if ([int]$parts[0] -lt 3 -or ([int]$parts[0] -eq 3 -and [int]$parts[1] -lt 12) -or $parts[2] -ne 'True') {
    throw "Нужен Python 3.12+ x64 с tkinter, сейчас: $pyCheck"
}
if (!(Test-Path "$runtime/dotnet/dotnet.exe")) {
    Invoke-WebRequest 'https://dot.net/v1/dotnet-install.ps1' -OutFile "$runtime/dotnet-install.ps1"
    & "$runtime/dotnet-install.ps1" -Channel 10.0 -InstallDir "$runtime/dotnet" -NoPath
    if ($LASTEXITCODE) { throw 'Установка .NET завершилась ошибкой' }
}
if (!(Test-Path "$runtime/nc2-venv/Scripts/python.exe")) {
    python -m venv "$runtime/nc2-venv"
    if ($LASTEXITCODE) { throw 'Не удалось создать окружение Python' }
}
$py = "$runtime/nc2-venv/Scripts/python.exe"
& $py -m pip install -e "$root/tools/nanocad-combine/vendor/bim/server" colorama pillow ezdxf
if ($LASTEXITCODE) { throw 'Не удалось установить зависимости Python' }
$bridge = "$root/tools/nanocad-combine/runtime/cad/bridge"
if (!(Test-Path "$bridge/NanoCADBridge.dll")) {
    $base = 'https://github.com/NanocadMCP/nanocad-mcp/releases/download/470'
    Invoke-WebRequest "$base/nanocad-mcp-local-470.zip" -OutFile "$runtime/cad-470.zip"
    Invoke-WebRequest "$base/SHA256SUMS-470.txt" -OutFile "$runtime/SHA256SUMS-470.txt"
    $hash = (Get-FileHash "$runtime/cad-470.zip" -Algorithm SHA256).Hash
    $line = Get-Content "$runtime/SHA256SUMS-470.txt" | Where-Object { $_ -match 'nanocad-mcp-local-470.zip' }
    if (!$line -or $line -notmatch $hash) { throw 'Контрольная сумма CAD-моста не совпала' }
    Expand-Archive "$runtime/cad-470.zip" "$runtime/cad-release" -Force
    New-Item -ItemType Directory -Force (Split-Path $bridge) | Out-Null
    Copy-Item "$runtime/cad-release/bridge" $bridge -Recurse
}
& "$root/build.ps1" -NanoCad $NanoCad
Write-Host 'Сборка завершена. Для регистрации автозагрузки запустите register-autostart.ps1 от администратора.'
Write-Host 'PyMuPDF в базовую установку не входит: см. PDF_DEPENDENCY.md.'
