# Первый запуск на новой машине

Процедура поднимает локальный стек комплекта после клонирования репозитория. Условия установки nanoCAD и библиотек сборки задаёт [NANOCAD_PREREQUISITES.md](NANOCAD_PREREQUISITES.md).

## Назначение

После первого запуска MCP-клиент обращается к `http://127.0.0.1:8765/mcp`. Загрузчик поднимает API СПДС на порту `8734`, HTTP-слушатель на `5080` и шлюз на `8765`.

Реализовано: проверка среды, локальная установка, сборка загрузчика, регистрация автозагрузки, NETLOAD, проверка портов и MCP handshake. Нативная приёмка операций чертежа в эту процедуру не входит.

## Входы

- корень этого репозитория как рабочий каталог;
- Python 3.12+ x64 с `tkinter` в `PATH`;
- установленные nanoCAD 26 x64 и СПДС;
- права на запись в каталог репозитория; для автозагрузки — права на запись в `%ProgramData%\Nanosoft\nanoCAD x64 26.0\NanoSPDS\DataRW\load.config`.

Скрипты:

| Скрипт | Параметры |
|---|---|
| `first-start.ps1` | `-NanoCad`, `-CheckOnly`, `-Register` |
| `setup.ps1` | `-NanoCad` |
| `build.ps1` | `-NanoCad` |
| `register-autostart.ps1` | `-LoadConfig`, `-Cfg`, `-Remove` |

Путь `-NanoCad` по умолчанию указан в [NANOCAD_PREREQUISITES.md](NANOCAD_PREREQUISITES.md). SDK nanoCAD не поставляется.

## Процедура

### 1. Проверка без установки

```powershell
powershell -ExecutionPolicy Bypass -File .\first-start.ps1 -CheckOnly
```

Если nanoCAD установлен не в каталог по умолчанию:

```powershell
powershell -ExecutionPolicy Bypass -File .\first-start.ps1 -CheckOnly -NanoCad '<каталог nanoCAD 26 x64>'
```

Отчёт пишется в `runtime/first-start-report.json`. Код выхода `2` означает отсутствие подходящего Python или `bin/hostmgd.dll`. Если нет Python или nanoCAD, установка комплекта не продолжается. Следующий шаг при отсутствии каталога `bin_nPlat` или отдельных DLL — в [NANOCAD_PREREQUISITES.md](NANOCAD_PREREQUISITES.md).

`-CheckOnly` не создаёт venv, не скачивает CAD-мост, не собирает DLL, не регистрирует автозагрузку, не выполняет handshake и не проверяет операции чертежа. Код выхода `0` допускается при ещё не собранном стеке и при закрытых портах, если Python и `hostmgd.dll` найдены.

### 2. Установка и сборка

```powershell
powershell -ExecutionPolicy Bypass -File .\first-start.ps1
```

При другом каталоге установки тот же `-NanoCad` передаётся в `first-start.ps1`. Скрипт вызывает `setup.ps1`. Отдельно `setup.ps1` и `build.ps1` принимают только `-NanoCad`.

`setup.ps1`:

1. проверяет `bin/hostmgd.dll` и Python 3.12+ x64 с `tkinter`;
2. при необходимости ставит .NET SDK 10 в `runtime/dotnet`;
3. создаёт `runtime/nc2-venv` и ставит зависимости MCP без PyMuPDF;
4. скачивает CAD-мост релиза 470 и сверяет SHA-256;
5. вызывает `build.ps1`.

`build.ps1` публикует CAD-сервер и собирает `PRPR_APISTART_NC/dist/PRPR_APISTART_NC.dll` со ссылками на `<NanoCad>/bin_nPlat` и `<NanoCad>/bin`. `build.ps1` требует уже установленный `runtime/dotnet/dotnet.exe`.

После сборки проверка повторяется:

```powershell
powershell -ExecutionPolicy Bypass -File .\first-start.ps1 -CheckOnly
```

Ожидаются `[OK]` для `venv`, `dotnet`, `loader_dll` и `cad_bridge`. Строки портов на этом шаге могут оставаться `[НЕТ]`: nanoCAD ещё не запущен.

`first-start.ps1` без `-CheckOnly` печатает проверки файлов и портов до вызова `setup.ps1`. Итог сборки подтверждает повторный `-CheckOnly`.

### 3. Автозагрузка или NETLOAD

Автозагрузка регистрируется после появления `PRPR_APISTART_NC/dist/PRPR_APISTART_NC.dll`. СПДС читает список модулей из `load.config`. Запись APPLOAD в `cfg.ini` при старте не применяется. Скрипт сохраняет резервную копию `load.config` в `runtime/`.

Из окна PowerShell с правами на запись в `ProgramData`:

```powershell
powershell -ExecutionPolicy Bypass -File .\register-autostart.ps1
```

Снятие регистрации:

```powershell
powershell -ExecutionPolicy Bypass -File .\register-autostart.ps1 -Remove
```

`first-start.ps1 -Register` вызывает `register-autostart.ps1` после сборки. Сам `first-start.ps1` процесс не повышает. Если текущее окно не может писать в `ProgramData`, используется отдельный повышенный сеанс и `register-autostart.ps1`.

Без автозагрузки DLL загружается в уже открытом nanoCAD СПДС командой `NETLOAD` и путём `PRPR_APISTART_NC/dist/PRPR_APISTART_NC.dll`. Повторный `NETLOAD` той же сборки в уже загруженный процесс игнорируется. После пересборки нужен перезапуск nanoCAD.

Автозагрузка вступает в силу при следующем старте СПДС.

### 4. Среда запуска nanoCAD и `DOTNET_ROOT`

`build.ps1` задаёт `DOTNET_ROOT` внутри своего процесса и указывает на `runtime/dotnet`. Если процесс nanoCAD наследует чужой `DOTNET_ROOT`, управляемые модули могут не загрузиться.

Системную или пользовательскую переменную `DOTNET_ROOT` эта процедура не удаляет. Сначала диагностика:

```powershell
[Environment]::GetEnvironmentVariable('DOTNET_ROOT','Process')
[Environment]::GetEnvironmentVariable('DOTNET_ROOT','User')
[Environment]::GetEnvironmentVariable('DOTNET_ROOT','Machine')
```

Запуск СПДС выполняется в локальной среде процесса без унаследованного `DOTNET_ROOT`:

- после сборки открывается новое окно либо используется ярлык `СПДС 26.0`, а не то же окно PowerShell, где только что выполнялся `build.ps1`;
- если переменная задана на уровне User или Machine и её нельзя снимать глобально, nanoCAD стартует из сеанса, в котором снята только переменная процесса:

```powershell
Remove-Item Env:DOTNET_ROOT -ErrorAction SilentlyContinue
```

Затем запускается `nCadS.exe` ярлыком `СПДС 26.0`. Значения User и Machine при этом не меняются.

Если nanoCAD уже открыт, чужие документы не закрываются и чужие DWG не сохраняются. Перезапуск согласуется с владельцами открытых чертежей.

### 5. Ожидание портов и handshake

После старта СПДС проходит около 30 секунд. Автозагрузка ждёт сборки хоста `hostmgd` / `hostdbmgd` и первого `Idle`, затем поднимает мосты и шлюз.

```powershell
powershell -ExecutionPolicy Bypass -File .\first-start.ps1 -CheckOnly
```

Открытый TCP-порт подтверждает только наличие слушателя. Порты могут принадлежать другому процессу nanoCAD или другой копии комплекта. Дальше проверяются HTTP и MCP.

API СПДС:

```powershell
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8734/api/ping'
```

Ожидается `ok=true` и `value=pong`.

Слушатель порта `5080`:

```powershell
Invoke-RestMethod -Uri 'http://localhost:5080/api/system/health'
```

Запрос идёт на имя `localhost`: слушатель `CadEngine.Plugin` регистрирует префикс `http://localhost:5080/`. Ответ на `127.0.0.1` этот слушатель может отвергнуть. `first-start.ps1` проверяет TCP `5080` и подписывает результат как CAD-мост. Инструменты `cad__` используют IPC `NanoCADBridge`, а не этот HTTP health.

Шлюз:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8765/health'
```

Ответ `{"ok": true}` означает, что HTTP-обработчик шлюза жив. Готовность backend этот ответ не доказывает: обработчик возвращает `ok=true`, пока слушает порт.

MCP handshake выполняет клиент: `initialize`, затем `tools/call` с именем `combine__status`. После появления venv локальная проверка:

```powershell
runtime\nc2-venv\Scripts\python.exe knowledge\atx\etalon\svp_3pt_2ls\mcp_client.py combine__status
```

`mcp_client.py` отправляет `tools/call` без отдельного `initialize`. Настроенный MCP-клиент выполняет полный handshake. В `combine__status` читаются `available` и `errors`. Пустой `errors` и ненулевые счётчики показывают, что шлюз поднял upstream при старте. Это не проверка операций чертежа.

Журнал загрузчика этой копии: `runtime/activity/host.log`. Если порта `8765` нет, читается этот журнал. Перезапуск nanoCAD выполняется только после сохранения своих документов и согласования чужих.

### 6. Рабочая копия DWG

Исходный DWG не открывается на запись. Копия кладётся в `runtime/projects/<project_id>/<run_id>/work/` либо в другой каталог внутри `runtime/`. Операции выполняются на копии.

Перед записью в чертёж и перед перезапуском в `runtime/COORDINATION.md` добавляется строка: время, кто работает, какой документ станет активным. Открыты нужный чертёж и при необходимости один шаблон.

Наличие портов и успешный `combine__status` не заменяют открытие рабочей копии и чтение активного документа.

## Проверка

Минимальный набор после запуска:

1. Повторный `first-start.ps1 -CheckOnly` показывает собранные файлы.
2. `POST /api/ping` возвращает `pong`.
3. `GET http://127.0.0.1:8765/health` возвращает `ok=true`.
4. `combine__status` возвращает счётчики и пустой либо объяснённый `errors`.
5. `runtime/activity/host.log` относится к этой копии репозитория, если стек поднят из неё.

Дальше предметная работа начинается с [knowledge/atx/START_HERE.md](knowledge/atx/START_HERE.md). Каталог MCP — [knowledge/mcp/README.md](knowledge/mcp/README.md). Задания — [examples/prompts](examples/prompts/README.md).

## Работа без живого nanoCAD

После появления venv доступны учебные материалы и offline-команды.

Чтение учебных листов: `examples/svp`.

Пересборка DXF:

```powershell
runtime\nc2-venv\Scripts\python.exe tools\svp\build_svp.py knowledge\atx\etalon\svp_3pt_2ls\gen_svp.py --out runtime\svp\SVP_3PT_2LS_r1.dxf --dxf-only
```

Проверка формулировок и сборка отчёта учебных листов:

```powershell
runtime\nc2-venv\Scripts\python.exe tools\atx_review\kit_wording.py examples\atx-review\svp-sheets\findings.json
runtime\nc2-venv\Scripts\python.exe tools\atx_review\render_kit_report.py examples\atx-review\svp-sheets\findings.json --out-dir runtime\atx-review\svp-sheets --cables examples\atx-review\svp-sheets\cable_sums.json
```

Полный DWG с нативной форматкой СПДС требует живого nanoCAD. Учебные публичные примеры отданы как состав, DXF и PNG.

## PDF

Разметка копий PDF идёт через PyMuPDF и в базовый `setup.ps1` не входит. Условия — [PDF_DEPENDENCY.md](PDF_DEPENDENCY.md). Проверка учебных листов СВП и сборка HTML/СУЗ обходятся без PyMuPDF.

## Диагностика

| Наблюдение | Следующий шаг |
|---|---|
| CheckOnly код `2`, нет Python | Поставить Python 3.12+ x64 с `tkinter`, проверить `python` в `PATH`, повторить `-CheckOnly` |
| CheckOnly код `2`, нет `hostmgd.dll` | Указать `-NanoCad` либо установить nanoCAD 26 x64 |
| `[НЕТ] spds_sdk_folder` | Установить модуль СПДС; см. [NANOCAD_PREREQUISITES.md](NANOCAD_PREREQUISITES.md) |
| Сборка сообщает об отсутствующей DLL | Сверить файлы `bin` и `bin_nPlat`; не копировать SDK в репозиторий |
| После сборки нет `loader_dll` | Повторить `setup.ps1 -NanoCad ...` и прочитать вывод `build.ps1` |
| Порты закрыты после старта СПДС | Проверить, что запущен `nCadS.exe`, DLL загружена, в журнале `runtime/activity/host.log` нет ошибки старта |
| Порты открыты, но эта копия ещё не собрана | Порты принадлежат другому процессу; не считать CheckOnly доказательством готовности этого checkout |
| Модули не грузятся, задан `DOTNET_ROOT` | Повторить диагностику области переменной и запустить СПДС в локальной среде процесса |
| `8765/health` отвечает, `combine__status` содержит `errors` | Устранить указанный upstream; health шлюза ошибки backend не показывает |
| `5080` слушает, health на `127.0.0.1` даёт ошибку | Повторить health на `http://localhost:5080/api/system/health` |
| Нужна запись в чертёж | Работать на копии DWG и записать координацию |

## Ограничения

- `-CheckOnly` не проверяет все операции комплекта, handshake MCP, принадлежность портов этой копии и наличие каждой DLL сборки.
- `GET /health` шлюза не является handshake и не проверяет backend.
- TCP `5080` в CheckOnly не доказывает готовность инструментов `cad__`.
- `setup.ps1` проверяет `hostmgd.dll`, но не проверяет каталог `bin_nPlat` до сборки.
- `first-start.ps1 -Register` не повышает права и не передаёт `-NanoCad` в `register-autostart.ps1`.
- Результаты пишутся только в `runtime/`. Исходники заказчика, комплекты с шифром объекта и чужие DWG в Git не входят.
- Наличие стека не означает готовность генерации произвольного комплекта и не заменяет нативную приёмку.

## Связанные документы

- [NANOCAD_PREREQUISITES.md](NANOCAD_PREREQUISITES.md) — запуск, сборка, `bin` / `bin_nPlat`
- [AGENTS.md](AGENTS.md) — правила комплекта
- [knowledge/mcp/README.md](knowledge/mcp/README.md) — порты и префиксы инструментов
- [PDF_DEPENDENCY.md](PDF_DEPENDENCY.md) — опциональный PyMuPDF
- [THIRD_PARTY.md](THIRD_PARTY.md) — лицензии и внешний nanoCAD
- [docs/DATA_HYGIENE.md](docs/DATA_HYGIENE.md) — куда писать результаты
- [skills/nanocad-live-stand/SKILL.md](skills/nanocad-live-stand/SKILL.md) — работа с уже открытым стендом
