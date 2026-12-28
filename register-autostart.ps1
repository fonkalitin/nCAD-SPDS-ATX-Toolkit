param(
    [string]$LoadConfig = (Join-Path $env:ProgramData 'Nanosoft\nanoCAD x64 26.0\NanoSPDS\DataRW\load.config'),
    [string]$Cfg = (Join-Path $env:APPDATA 'Nanosoft\nanoCAD x64 26.0\config\cfg.ini'),
    [switch]$Remove
)
# nanoCAD SPDS 26 loads the modules listed in NanoSPDS\DataRW\load.config at startup
# (the APPLOAD startup list in cfg.ini is not applied). Takes effect on the next start.
$ErrorActionPreference = 'Stop'
$dll = Join-Path $PSScriptRoot 'PRPR_APISTART_NC\dist\PRPR_APISTART_NC.dll'
if (!$Remove -and !(Test-Path -LiteralPath $dll)) { throw 'Не найдена DLL загрузчика' }
$backupDir = Join-Path $PSScriptRoot 'runtime'
New-Item -ItemType Directory -Force $backupDir | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'

if (!(Test-Path -LiteralPath $LoadConfig)) {
    New-Item -ItemType Directory -Force (Split-Path $LoadConfig) | Out-Null
    [IO.File]::WriteAllText($LoadConfig, "<?xml version=`"1.0`" encoding=`"utf-8`"?>`r`n<root>`r`n  <list />`r`n</root>`r`n")
}
Copy-Item -LiteralPath $LoadConfig (Join-Path $backupDir "load.config.backup-$stamp.xml")
$xml = New-Object Xml.XmlDocument
$xml.PreserveWhitespace = $false
$xml.Load($LoadConfig)
$list = $xml.SelectSingleNode('/root/list')
foreach ($node in @($list.SelectNodes('module'))) {
    if ([string]::Equals($node.GetAttribute('path'), $dll, [StringComparison]::OrdinalIgnoreCase)) { [void]$list.RemoveChild($node) }
}
if (!$Remove) {
    $node = $xml.CreateElement('module')
    $node.SetAttribute('path', $dll)
    [void]$list.AppendChild($node)
}
$settings = New-Object Xml.XmlWriterSettings
$settings.Indent = $true
$settings.Encoding = New-Object Text.UTF8Encoding($false)
$writer = [Xml.XmlWriter]::Create($LoadConfig, $settings)
try { $xml.Save($writer) } finally { $writer.Dispose() }

# Earlier versions of this script wrote an APPLOAD entry to cfg.ini; nanoCAD rewrites cfg.ini on exit.
if (Test-Path -LiteralPath $Cfg) {
    $encoding = New-Object Text.UTF8Encoding($false)
    $text = $encoding.GetString([IO.File]::ReadAllBytes($Cfg))
    $entry = '(?m)^\[\\Configuration\\\w+\\Appload\\Startup\\\w+\]\r?\nLoader=s' + [regex]::Escape($dll) + '\r?\n(?:(?!\[)[^\r\n]*\r?\n?)*'
    if ([regex]::IsMatch($text, $entry)) {
        if (Get-Process nCad, nCadS -ErrorAction SilentlyContinue) { Write-Warning 'Старая запись в cfg.ini не удалена: закройте nanoCAD и запустите скрипт ещё раз' }
        else {
            Copy-Item -LiteralPath $Cfg (Join-Path $backupDir "cfg.ini.backup-$stamp.ini")
            [IO.File]::WriteAllBytes($Cfg, $encoding.GetBytes([regex]::Replace($text, $entry, '')))
        }
    }
}
Write-Host ($(if ($Remove) { 'Модуль убран из' } else { 'Модуль добавлен в' }) + " $LoadConfig")
