# nanoCAD: условия запуска и сборки

Документ задаёт внешние условия комплекта. Первый запуск на новой машине описывает [FIRST_START.md](FIRST_START.md).

## Назначение

Отделить то, что нужно для чтения учебных материалов и запуска уже собранного стека, от того, что нужно для сборки загрузчика. SDK nanoCAD в репозиторий не входит и не распространяется. Управляемые библиотеки берутся из установленного продукта.

## Входы

- установленные nanoCAD 26 x64 и модуль СПДС;
- каталог установки, который скрипты принимают параметром `-NanoCad`;
- для сборки: Python 3.12+ x64 с `tkinter` в `PATH` и локальный .NET SDK 10 в `runtime/dotnet`.

Значение `-NanoCad` по умолчанию в `first-start.ps1`, `setup.ps1` и `build.ps1`:

```text
C:\Program Files\Nanosoft\nanoCAD x64 26.0
```

Если продукт установлен в другой каталог, тот же путь передаётся во все три скрипта.

## Условия запуска

Живой стенд требует установленный nanoCAD 26 x64 и СПДС. Запуск СПДС выполняет `nCadS.exe`. Процесс `nCad.exe` поднимает платформу без модуля СПДС.

Для уже собранного комплекта на машине запуска нужны:

- `PRPR_APISTART_NC/dist/PRPR_APISTART_NC.dll`;
- CAD-мост `tools/nanocad-combine/runtime/cad/bridge/NanoCADBridge.dll`;
- CAD-сервер `tools/nanocad-combine/runtime/cad/server/NanoCAD.McpServer.exe`;
- плагин `tools/nanocad-combine/vendor/bim/engine/dist/CadEngine.Plugin.dll`;
- интерпретатор `runtime/nc2-venv/Scripts/pythonw.exe`.

Учебные листы `examples/svp` читаются как DXF и PNG без nanoCAD. Полный лист с нативной форматкой `McFormat` и таблицами СПДС собирается в nanoCAD СПДС.

Открытый TCP-порт сам по себе не подтверждает, что порты принадлежат этой копии репозитория.

## Условия сборки

Сборка загрузчика и CAD-сервера идёт через `setup.ps1` и `build.ps1`. `setup.ps1` при отсутствии `runtime/dotnet/dotnet.exe` скачивает установщик .NET SDK 10 и ставит SDK в `runtime/dotnet` без записи в системный `PATH`.

`build.ps1` передаёт MSBuild два пути установленного продукта:

| Свойство | Каталог | Назначение |
|---|---|---|
| `NanoCadHostBin` | `<NanoCad>/bin` | управляемые сборки хоста |
| `NanocadSdk` | `<NanoCad>/bin_nPlat` | управляемые сборки Multicad / СПДС |

Отдельный дистрибутив SDK nanoCAD скрипты первого запуска не ищут и не ставят. Ссылки `Private=false`: эти DLL в выход плагина не копируются.

Файлы, без которых сборка `PRPR_APISTART_NC` не проходит:

| Каталог | Файл |
|---|---|
| `bin` | `hostmgd.dll`, `hostdbmgd.dll` |
| `bin_nPlat` | `mapimgd.dll`, `imapimgd.dll`, `mapibasetypes.dll`, `mapibasetypes2.dll`, `McUnits.dll` |

`first-start.ps1 -CheckOnly` проверяет наличие `bin/hostmgd.dll` и самого каталога `bin_nPlat`. Наличие остальных файлов из таблицы CheckOnly не подтверждает.

## Если каталога или DLL нет

1. Нет `bin/hostmgd.dll`: установить nanoCAD 26 x64 либо указать фактический каталог:

```powershell
powershell -ExecutionPolicy Bypass -File .\first-start.ps1 -CheckOnly -NanoCad '<каталог nanoCAD 26 x64>'
```

2. Есть `hostmgd.dll`, нет каталога `bin_nPlat`: установить или восстановить модуль СПДС той же поставки nanoCAD 26. Без `bin_nPlat` сборка загрузчика СПДС не выполняется.
3. Каталог `bin_nPlat` есть, но нет файла из таблицы: восстановить установку продукта. Не копировать DLL из другой машины, из чужого SDK или внутрь репозитория.
4. После восстановления снова выполнить `first-start.ps1 -CheckOnly` с тем же `-NanoCad`. Если каталоги на месте, а `build.ps1` всё равно сообщает об отсутствующей ссылке, сверить список файлов таблицы вручную: CheckOnly эту сверку не делает.

Обход через сторонний или ранее скопированный SDK не используется.

## Проверка

```powershell
powershell -ExecutionPolicy Bypass -File .\first-start.ps1 -CheckOnly
```

Ожидаемые строки среды установки: `[OK] python`, `[OK] nanocad`, `[OK] spds_sdk_folder`. Код выхода `2` означает, что нет подходящего Python или `hostmgd.dll`. Отсутствие `bin_nPlat` само по себе код `2` не даёт.

После сборки дополнительно проверяются файлы `runtime/nc2-venv`, `runtime/dotnet/dotnet.exe`, `PRPR_APISTART_NC/dist/PRPR_APISTART_NC.dll` и CAD-мост. CheckOnly не вызывает сборку, не регистрирует автозагрузку и не выполняет MCP handshake.

## Ограничения

- Комплект рассчитан на nanoCAD 26 x64 со СПДС. Другие версии скрипты первого запуска не принимают как целевые.
- `register-autostart.ps1` по умолчанию пишет в `load.config` поставки `nanoCAD x64 26.0`. Параметра `-NanoCad` у этого скрипта нет.
- Наличие установленных каталогов не доказывает лицензию, стабильность хоста и готовность открытого DWG.
- CheckOnly не проверяет операции чтения и записи чертежа.

## Связанные документы

- [FIRST_START.md](FIRST_START.md) — процедура первого запуска
- [THIRD_PARTY.md](THIRD_PARTY.md) — условия nanoCAD и сторонних компонентов
- `first-start.ps1`, `setup.ps1`, `build.ps1` — фактические проверки и пути сборки
- `PRPR_APISTART_NC/PRPR_APISTART_NC.csproj` — список ссылок на DLL установленного продукта
