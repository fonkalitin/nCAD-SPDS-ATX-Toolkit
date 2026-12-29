# Архитектура комплекта

## Назначение

Документ описывает фактический запуск стека nanoCAD СПДС: управляемый загрузчик, процессы Python и .NET, локальные порты и канал CAD по именованному каналу. Клиент MCP обращается к одному HTTP-шлюзу. Шлюз маршрутизирует вызовы в отдельные адаптеры. Работа с документом выполняется внутри процесса nanoCAD.

Каталог инструментов и матрица зрелости описаны отдельно. Наличие маршрута, слушателя TCP или ответа `/health` не подтверждает результат операции в чертеже.

## Входы

| Вход | Роль | Источник в коде |
|---|---|---|
| Установленный nanoCAD 26 x64 и каталоги `bin`, `bin_nPlat` | Хост и ссылки сборки загрузчика | `setup.ps1`, `build.ps1`, `PRPR_APISTART_NC/PRPR_APISTART_NC.csproj` |
| `PRPR_APISTART_NC/dist/PRPR_APISTART_NC.dll` | Загрузчик, который nanoCAD поднимает при старте или через NETLOAD | `build.ps1`, `register-autostart.ps1` |
| `runtime/nc2-venv/Scripts/pythonw.exe` | Интерпретатор шлюза, панели активности и части дочерних MCP | `PRPR_APISTART_NC/src/CombineHost.cs`, `PRPR_APISTART_NC/src/ActivityPanel.cs` |
| `tools/nanocad-combine/backends.json` | Команды запуска адаптеров шлюза | `tools/nanocad-combine/gateway.py`, `tools/nanocad-combine/gateway_http.py` |
| `tools/nanocad-combine/runtime/cad/bridge/NanoCADBridge.dll` | Нативный CAD-мост адаптера `cad__` | `setup.ps1`, `CombineHost.cs` |
| `tools/nanocad-combine/runtime/cad/server/NanoCAD.McpServer.exe` | Stdio MCP-сервер адаптера `cad__` | `build.ps1`, `backends.json` |
| `tools/nanocad-combine/vendor/bim/engine/dist/CadEngine.Plugin.dll` | Плагин HTTP-движка адаптера `cad2__` | `CombineHost.cs` |
| Переменная `NANOCAD_API_BASE` | База HTTP API СПДС, по умолчанию `http://127.0.0.1:8734/api` | `tools/nanocad-mcp/server.py`, `tools/nanocad-combine/host_api_server.py`, `tools/nanocad-combine/gateway_http.py` |

Сборка загрузчика читает управляемые библиотеки из установленного продукта. SDK в комплект не входит (`PRPR_APISTART_NC.csproj`, `setup.ps1`).

## Компоненты

| Компонент | Где живёт | Что делает |
|---|---|---|
| `PRPR_APISTART_NC.dll` | Процесс nanoCAD | `IExtensionApplication`: поднимает HTTP API СПДС и после готовности хоста вызывает `CombineHost` |
| `ApiHost` / `ApiServer` | Процесс nanoCAD | Слушает `127.0.0.1` и порт из `ApiHost.ResolveDefaultPort` (базовый `8734`) |
| `MainThreadDispatcher` | Процесс nanoCAD | Маршалит работу с документом на главный поток |
| `NanoCADBridge.dll`, тип `NanoCADBridge.Entry` | Процесс nanoCAD | Публикует дескриптор и слушает именованный канал `NanoCADMcp-{pid}-{instanceId}` |
| `NanoCAD.McpServer.exe` | Дочерний процесс шлюза | Stdio MCP адаптера `cad__`; к мосту ходит через именованный канал |
| `CadEngine.Plugin.dll`, тип `CadEngine.PluginEntry` | Процесс nanoCAD, если вызван `Initialize` | HTTP-слушатель `http://localhost:5080/` |
| `gateway_http.py` | Процесс `pythonw` | HTTP MCP на `127.0.0.1:8765`, путь `/mcp` |
| `gateway.py` | Тот же процесс шлюза | Запускает адаптеры из `backends.json` по stdio |
| `spds_server.py`, `host_api_server.py`, `atx_server.py` | Дочерние `pythonw` | MCP-адаптеры к HTTP API `8734` |
| `vendor/bim/server` модуль `src.presentation.server` | Дочерний `pythonw` | Stdio MCP адаптера `cad2__`; HTTP к движку на `5080` |
| `svp_server.py` | Дочерний `pythonw` | MCP учебных листов СВП; к портам nanoCAD не привязан |
| `activity_ui.py` | Отдельный `pythonw` | Панель журнала вызовов |

Корень комплекта для загрузчика вычисляется как каталог DLL плюс `../..` (`CombineHost.cs`, `ActivityPanel.cs`). Штатная загрузка идёт из `PRPR_APISTART_NC/dist/`.

### Кто кого запускает

1. `setup.ps1` создаёт `runtime/nc2-venv`, ставит зависимости Python, при отсутствии моста скачивает архив релиза 470 во временный `runtime/` и вызывает `build.ps1`.
2. `build.ps1` публикует `NanoCAD.McpServer.exe` в `tools/nanocad-combine/runtime/cad/server`, собирает `PRPR_APISTART_NC` и копирует DLL в `dist/`. Нативный CAD-мост при этой сборке не пересобирается.
3. `register-autostart.ps1` записывает путь `dist/PRPR_APISTART_NC.dll` в `NanoSPDS\DataRW\load.config` относительно `%ProgramData%\Nanosoft\nanoCAD x64 26.0`. Список APPLOAD в `cfg.ini` этот скрипт не использует как канал автозагрузки; старую запись загрузчика он удаляет.
4. При загрузке DLL `Initializer.Initialize` сразу вызывает `ApiHost.Start`. Для базового имени сборки открывается порт `8734` и запускается `ActivityPanel`. Затем `StartCombineWhenHostReady` ждёт сборки `hostmgd` и `hostdbmgd` и первого `Application.Idle`.
5. `CombineHost.Start` загружает `NanoCADBridge.dll` и `CadEngine.Plugin.dll`, затем стартует `pythonw` с `gateway_http.py`. Повторный вход отсекается флагом `_started`.
6. `gateway_http.py` сначала занимает порт `8765`, затем создаёт `Gateway`. `Gateway` стартует каждый адаптер из `backends.json` и выполняет stdio `initialize` плюс `tools/list`.
7. Команды `PRPR_APISTART_NC` / `PRPR_APISTART_G` вызывают только `ApiHost.Start`. Мосты и шлюз они не поднимают (`Commands.cs`).

Алиасы сборки с фрагментом `fix` в имени получают другой порт API (`ApiHost.cs`) и не запускают `CombineHost` (`Initializer.cs`).

## Порты и каналы

| Адрес | Слушатель | Кто вызывает | Что означает открытый порт |
|---|---|---|---|
| `127.0.0.1:8734` | `ApiServer` в процессе nanoCAD | Адаптеры `spds__`, `host__`, `atx__`; подсветка шлюза | TCP-слушатель API СПДС. Проверка `/api/ping` возвращает тело маршрута `ping` |
| именованный канал CAD-моста | `NanoCADBridge.Entry` | `NanoCAD.McpServer.exe` через `Discovery` | Живой дескриптор моста в каталоге discovery. Канал не является TCP-портом |
| `localhost:5080` | `CadEngine.HttpServer`, если выполнен `PluginEntry.Initialize` | Python-мост адаптера `cad2__` | HTTP-слушатель движка `cad2__`. Файл порта пишется в каталог Temp профиля пользователя |
| `127.0.0.1:8765` | `gateway_http.py` | Клиент MCP, `GET /health` | HTTP-процесс шлюза. `GET /health` возвращает `{"ok": true}` без опроса адаптеров |

Открытый TCP-порт подтверждает, что процесс принял соединение. Корректный MCP-handshake — это обмен JSON-RPC `initialize`, уведомление `initialized` и последующий `tools/list` либо вызов `combine__status`. Шлюз выполняет handshake с каждым адаптером при старте (`gateway.py`). Клиент выполняет handshake с `http://127.0.0.1:8765/mcp` (`gateway_http.py`).

`first-start.ps1 -CheckOnly` проверяет порты функцией `Test-Port`: TCP-подключение к `8734`, `5080` и `8765` с таймаутом 400 мс. HTTP-метод и MCP при этом не вызываются. Панель `activity_ui.py` для шлюза читает `GET /health`, для API СПДС — `GET /api/ping`, для `5080` проверяет только TCP.

Каталог discovery CAD-моста задаётся `NANOCAD_MCP_HOME` либо каталогом `NanoCADMcp` в локальных данных приложения (`tools/nanocad-combine/vendor/cad/src/NanoCAD.Ipc/Discovery.cs`).

## Процедура запуска

Штатный контур после установки:

1. Собрать комплект: `setup.ps1` или `first-start.ps1`.
2. Зарегистрировать DLL: `register-autostart.ps1`, либо загрузить `dist/PRPR_APISTART_NC.dll` через NETLOAD. Повторный NETLOAD той же сборки в уже загруженный процесс игнорируется (`PRPR_APISTART_NC.csproj`).
3. Запустить nanoCAD СПДС и дождаться готовности хоста: API на базовом порту, затем `CombineHost`.
4. Проверить MCP: `initialize` на `/mcp`, затем `tools/list` или `combine__status`.
5. Перед записью сверить активный документ. Для части операций СПДС запрос содержит `documentPath` или имя/fingerprint DWG.

`gateway.py` можно запустить отдельно как stdio-шлюз. HTTP-вход комплекта — `gateway_http.py`.

Если адаптер не стартовал, `Gateway` закрывает его процесс, записывает ошибку в `errors` и продолжает остальные адаптеры (`gateway.py`). Инструменты упавшего адаптера в каталог не попадают. `combine__status` возвращает счётчики успешно поднятых адаптеров и словарь `errors`.

Вызовы `tools/call` на HTTP-шлюзе сериализуются одной блокировкой (`gateway_http.py`). Таймаут ожидания ответа адаптера — 180 секунд на сообщение (`gateway.py`). После ошибки записи шлюз сообщает проверить состояние хоста перед повтором.

## Жизненный цикл

```mermaid
flowchart TB
  subgraph install [Установка]
    setup["setup.ps1"] --> build["build.ps1"]
    setup --> bridgeZip["CAD-мост релиза 470"]
    build --> dll["dist/PRPR_APISTART_NC.dll"]
    build --> cadExe["NanoCAD.McpServer.exe"]
    autostart["register-autostart.ps1"] --> loadcfg["load.config СПДС"]
  end

  subgraph host [Процесс nanoCAD]
    loadcfg --> init["Initializer.Initialize"]
    netload["NETLOAD dist DLL"] --> init
    init --> api["ApiHost :8734"]
    init --> wait["ожидание hostmgd и Idle"]
    wait --> combine["CombineHost.Start"]
    combine --> cadBridge["NanoCADBridge канал"]
    combine --> cad2dll["Load CadEngine.Plugin.dll"]
    combine --> gwProc["pythonw gateway_http.py"]
    api --> panel["activity_ui.py"]
  end

  subgraph gw [Шлюз 8765]
    gwProc --> occupy["занятие порта 8765"]
    occupy --> gateway["Gateway и backends.json"]
    gateway --> cadMcp["cad: NanoCAD.McpServer.exe"]
    gateway --> cad2Mcp["cad2: pythonw src.presentation.server"]
    gateway --> hostMcp["host / spds / atx"]
    gateway --> svpMcp["svp_server.py"]
    cadMcp --> cadBridge
    cad2Mcp --> port5080["HTTP :5080 если Initialize выполнен"]
    hostMcp --> api
  end

  client["Клиент MCP"] -->|"initialize /mcp"| occupy
```

Остановка:

- `Initializer.Terminate` вызывает `CombineHost.Stop` и `ApiHost.Stop`. `CombineHost.Stop` снимает подсветку, завершает процесс шлюза и вызывает `Terminate` у экземпляров мостов, которые создал сам загрузчик (`CombineHost.cs`).
- Команда `PRPR_APISTOP_NC` останавливает только HTTP API (`Commands.cs`).
- `gateway_http.py` при выходе закрывает дочерние адаптеры (`Gateway.close`).
- Если CAD-мост уже инициализирован nanoCAD, `CombineHost` не хранит его экземпляр и при своей остановке `Terminate` моста не вызывает.

Повторный старт шлюза при уже занятом `8765` завершается ошибкой привязки порта до запуска адаптеров (`gateway_http.py`).

## Конфигурация и журналы

| Что | Где | Кто пишет |
|---|---|---|
| Команды адаптеров | `tools/nanocad-combine/backends.json` | поставка комплекта |
| Автозагрузка DLL | `%ProgramData%\Nanosoft\nanoCAD x64 26.0\NanoSPDS\DataRW\load.config` | `register-autostart.ps1` |
| Резервные копии `load.config` и `cfg.ini` | `runtime/` | `register-autostart.ps1` |
| Отчёт первого запуска | `runtime/first-start-report.json` | `first-start.ps1` |
| Архив и сумма CAD-моста | `runtime/cad-470.zip`, `runtime/SHA256SUMS-470.txt` | `setup.ps1` |
| Журнал загрузчика | `runtime/activity/host.log` | `CombineHost.Log` |
| События шлюза | `runtime/activity/events.jsonl` | `activity.py`; аргументы и результаты вызовов не пишутся |
| Ошибки панели | `runtime/activity/ui-error.log` | `activity_ui.py` |
| Журнал CAD-моста | `logs` внутри каталога discovery | `JsonLog` моста |
| Журнал движка `cad2__` | файл в `%LocalAppData%\Temp` | `PluginEntry.DebugLog` |
| Порт движка `cad2__` | `ncad-mcp-port.txt` в `%LocalAppData%\Temp` | `PluginEntry.Initialize` |

`build.ps1` выставляет `DOTNET_ROOT` на локальный `runtime/dotnet` в процессе сборки. `gateway.py` добавляет тот же `DOTNET_ROOT` в окружение дочерних адаптеров, если локальный `dotnet.exe` существует.

`NANOCAD_ACTIVITY_UI=0` отключает автозапуск панели из `activity.py`. `ApiHost.Start` на базовом порту всё равно вызывает `ActivityPanel.Show`.

## Владение активным документом

Все адаптеры работают с документами, которые открыты в одном процессе nanoCAD. Handle объекта локален документу. Смена активной вкладки меняет цель операций, которые читают `MdiActiveDocument`.

Проверки идентичности в текущем коде различаются:

| Контур | Правило | Код |
|---|---|---|
| Создание таблиц, форматок, блоков | Полный путь активного документа совпадает с `documentPath` | `SpdsAuthoring.RequireDocument`, вызовы из `BlocksFields.cs` |
| Копирование объектов | Целевой документ активен и совпадает с `targetPath`; исходный ищется среди открытых | `DocumentOps.Copy` |
| Шаги `svpNative` | Имя файла активного документа совпадает с именем из запроса | `SvpNativeProbe.RequireDocument` |
| Оверлей замечаний | Сравнивается только имя файла | `ReviewOverlay.RequireDocument` |
| Типизированная вставка | Имя активного DWG и `FingerprintGuid` совпадают с запросом | `AtxAuthoringBridge.RequireDocumentIdentity` |
| `paramSet`, `objectMove`, `cellFormulaSet` и ряд правок таблиц | Операция идёт по handle активного документа; отдельного `documentPath` нет | `ApiServer.cs`, `ObjectEditor.cs` |
| CAD-мост `cad__` | Очереди чтения и записи берут `MdiActiveDocument` | `NanoCADBridge.Entry` |
| Список и закрытие | `documentList` перечисляет открытые документы; закрытие без сохранения требует `discard=true` | `DocumentOps.cs` |

Открытие чертежа (`openDrawing`) делает документ активным (`DocumentOps.OpenDrawing`). Несколько открытых DWG допустимы для хоста; параллельная запись из разных сессий кодом не сериализуется.

Часть маршрутов записи API оборачивается в `McUndoPoint` через `ApiServer.Undoable`. Другие маршруты записи вызываются через `_ui.Invoke` без этой обёртки, например `saveDrawing`, `documentClose`, `cornerSpecNew`, правки фильтров. Обёртка задаёт точку отмены одной операции API. Она не задаёт общую транзакцию между адаптерами `cad__`, `cad2__`, `host__` и `spds__`.

## Подсветка

Шлюз перед `tools/call` и после ответа может вызвать `POST /api/agentHighlight`, затем `agentHighlightRelease` (`gateway_http.py`). Подсветка включается, если `highlight_policy.highlight_enabled` истинна и имя инструмента не содержит `.review.overlay.`. Для `cad__` подсветка отключена: временная подсветка меняет токен ревизии чертежа (`highlight_policy.py`, комментарий в `gateway_http.py`).

`AgentHighlight.Set` вызывает `McDbEntity.Highlight` не более чем для 100 объектов и пропускает объекты, которые не удалось получить (`AgentHighlight.cs`). Снятие по таймеру через 2 секунды выполняет `Clear`. Если имя активного документа уже другое, `Clear` очищает список и не вызывает `Highlight(false)` на объектах прежнего документа. Ошибка запроса подсветки в шлюзе глотается и на результат инструмента не влияет (`post_host`).

Цвет, зум и сохранение подсветки зависят от типа объекта и состояния вида. Эти свойства проверяются на копии DWG, а не по факту вызова маршрута.

## Проверка

Минимальная проверка контура после запуска nanoCAD:

1. `GET http://127.0.0.1:8734/api/ping` — API СПДС отвечает на прикладной маршрут.
2. MCP `initialize` на `http://127.0.0.1:8765/mcp`, затем `tools/call` с именем `combine__status`.
3. По `combine__status` видны поднятые адаптеры и ошибки старта.
4. Для `cad__` дополнительно смотреть `cad__nanocad.get_status` и наличие дескриптора моста.
5. Для `cad2__` прикладной признак — `GET /api/system/health` HTTP-движка (`http_bridge.py`), а не только TCP `5080`.
6. Перед записью — `host__documentList` или эквивалент списка документов и сверка активного пути.

`first-start.ps1 -CheckOnly` закрывает только пункты про наличие файлов и TCP-порты. Offline-тесты шлюза не заменяют эту последовательность на живом хосте.

## Ограничения

- `GET /health` шлюза всегда возвращает `ok: true` и не отражает отказ адаптера (`gateway_http.py`).
- `combine__status` считает инструменты адаптеров, которые успешно стартовали. Он не опрашивает живость nanoCAD после старта (`gateway.py`).
- TCP-проверка в `first-start.ps1` и индикатор `5080` в панели не выполняют MCP-handshake.
- `CombineHost.InitializedByHost` считает тип уже инициализированным, если у `IExtensionApplication` нет статического поля `_current`. У `CadEngine.PluginEntry` этого поля нет. При такой загрузке `CombineHost` не вызывает `Initialize`, порт `5080` этим путём не открывается, в `host.log` пишется строка о инициализации nanoCAD (`CombineHost.cs`, `PluginEntry.cs`). Подъём `5080` требует, чтобы `PluginEntry.Initialize` выполнил хост либо иная загрузка плагина. Живой ответ `5080` после штатного старта загрузчика в описание как подтверждённый факт не входит.
- Документы комплекта и панель называют `5080` CAD-мостом. По коду TCP/`5080` относится к HTTP-движку `CadEngine`, а адаптер `cad__` использует именованный канал (`PluginEntry.cs`, `Discovery.cs`, `activity_ui.py`, `first-start.ps1`).
- `ApiServer` отвечает HTTP 200 и при ошибке маршрута; признак ошибки — поле `ok: false` в JSON (`ApiServer.HandleClient`).
- Маршрут `/api/cellAlign` есть в `ApiServer.cs` и отсутствует в каталоге `host_api_server.py`. Проверка `test_host_api.py` требует равенства каталога и маршрутов, кроме внутренних `atx*`.
- Общей проверки активного документа для всех операций записи нет. `paramSet` и `objectMove` принимают handle без `documentPath`.
- `ReviewOverlay` и `SvpNativeProbe` сравнивают имя файла, а не полный путь.
- Подсветка ограничена 100 объектами, зависит от типа объекта и может не сняться, если активный документ сменился (`AgentHighlight.Clear`). Ошибка подсветки не отменяет вызов инструмента.
- Объекты СПДС подсвечиваются заданным цветом. Простые примитивы цвет подсветки игнорируют и остаются синими (`AgentHighlight.cs`).
- Ожидание шлюза `timeout=180` относится к очередному сообщению, а не к абсолютному дедлайну запроса (`gateway.py`). `MainThreadDispatcher` вызывает UI без собственного дедлайна.
- Нативный HTTP не задаёт отдельный `ReadTimeout` в обработчике клиента (`ApiServer.HandleClient`).
- Очистка формулы ячейки может оставить маркер `"="`.
- `paramSet` неприменим к листу без параметрических объектов.
- `entityColor` меняет неперсистентную копию; цвет примитивов надёжнее менять через адаптер `cad__`.
- Привязка трассы к коннектору читается из сетевой модели `McConnection`; отдельного ридера в комплекте нет.
- `tablesave` требует `confirmDatabase`. Исходный элемент базы не менять.
- Сырой `Entity.Clone()` объект СПДС не создаёт.
- Генераторы методов блоков и маркеров привязаны к учебному листу и карте handle; смена состава `DEVICES` не делает их универсальными.
- `assemble_project.py` записывает свойства через `update`: при конфликте побеждает последний источник.
- Подпись решения экспертизы не включает версию правила (`review_state.py`).
- `McUndoPoint` стоит не на всех маршрутах записи. Таймаут или ошибка после начала записи требует чтения чертежа; автоматический откат между адаптерами не выполняется (`gateway.py`, текст ошибки `host_api_server.py`).
- `Commands.Start` поднимает только API. Сообщение команды говорит о режиме чтения геометрии, при этом `ApiServer` содержит маршруты записи.
- `PRPR_APISTOP_NC` не останавливает шлюз и мосты.
- Загрузка DLL не из `PRPR_APISTART_NC/dist/` ломает вычисление корня `../..` и пути к Python, мостам и шлюзу.
- `Initializer.Initialize` пишет служебный маркер во внешний каталог; отказ записи игнорируется.
- Адаптер `atx__` вызывает типизированную вставку только если в процессе уже загружен совместимый модуль вставки (`AtxAuthoringBridge.cs`). Модуль в состав загрузчика не входит.
- `svp__book.build` собирает учебный состав из файлов комплекта (`svp_server.py`). Произвольный проектный состав этим сервером не задаётся.
- Каталог `tools/nanocad-combine/README.md` перечисляет префиксы без `svp__`, хотя `backends.json` содержит ключ `svp`.
- Число инструментов в `combine__status` зависит от успешного старта адаптеров и фильтров `backends.json`. Фиксированное число в этом документе не задаётся.
- Сборка CAD-моста из исходников `vendor/cad` требует отдельных условий; `build.ps1` использует уже лежащий бинарный мост релиза 470.
- `setup.ps1` скачивает мост с публичной страницы релиза и сверяет SHA-256. Контрольная сумма подтверждает файл архива, а не совместимость с конкретной сборкой nanoCAD на машине.

Планируемые усиления контракта записи, дедлайнов и `/health` в этот канон как реализованные не входят. Их место — матрица возможностей и план развития.

## Связанные документы

- [INDEX.md](INDEX.md) — навигатор комплекта.
- [CAPABILITIES.md](CAPABILITIES.md) — зрелость операций.
- [FIRST_START.md](../FIRST_START.md) — установка и первый запуск.
- [NATIVE_HOST_MCP.md](NATIVE_HOST_MCP.md) — каталог `host__*`.
- [AGENT_SYSTEM.md](AGENT_SYSTEM.md) — комплект как инженерная система.
- [DATA_HYGIENE.md](DATA_HYGIENE.md) — граница продукта и данных проекта.
- [tools/nanocad-combine/README.md](../tools/nanocad-combine/README.md) — шлюз и адаптеры.
- [knowledge/mcp/README.md](../knowledge/mcp/README.md) — вход MCP.
