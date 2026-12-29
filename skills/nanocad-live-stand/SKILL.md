---
name: nanocad-live-stand
description: >-
  Работа с живым стендом nanoCAD СПДС 26: порты и мосты, открытие, активация, закрытие и
  сохранение чертежей через MCP, вид сверху, подсветка с плавным зумом, пересборка и перезапуск,
  восстановление после падения, координация с соседними сессиями. Использовать перед любыми
  действиями с открытыми чертежами nanoCAD или когда стенд не отвечает.
---

# Живой стенд nanoCAD СПДС

Назначение: работать с открытыми чертежами через MCP без сохранения чужих документов.

Предпосылки: поднятый стек, строка координации перед записью, копия DWG.

Вход: путь документа и команда MCP. Выход: прочитанное или изменённое состояние копии.

Проверка: handshake, `combine__status`, активный документ. `/health` и TCP не заменяют handshake.

Ограничение: открытый TCP `5080` не доказывает готовность HTTP-слушателя `cad2__`. CAD-адаптер `cad__` работает через именованный канал.

## Сервисы

| Порт | Что | Как звать |
|---|---|---|
| 8734 | HTTP API СПДС (`PRPR_APISTART_NC`) | `POST /api/<route>`, хэндлы десятичные |
| 5080 | HTTP-слушатель адаптера `cad2__` | через шлюз; подъём штатным загрузчиком не подтверждён |
| 8765 | MCP-шлюз | `http://127.0.0.1:8765/mcp`, клиент `knowledge/atx/etalon/svp_3pt_2ls/mcp_client.py` |

Инструменты `cad__nanocad.*` требуют `bridge_instance_id`, соответствующий целевому процессу и документу. Получить список через `cad__nanocad.get_status`; не выбирать автоматически последний процесс. Чтение требует проверенного активного документа.

## Координация

Перед записью в любой чертёж и перед перезапуском — прочитать хвост `runtime/COORDINATION.md` и
дописать строку: время, работа, что делается, какой документ станет активным. Чужие документы не
сохранять. Исходные DWG корпуса и чужие чертежи не менять.

## Документы и вид — только MCP

Отдельные COM-вызовы, PowerShell `GetActiveObject` и сторонние средства для работы с nanoCAD
не использовать. Список, открытие, активация, сохранение, закрытие, копирование объектов,
вид и снимок закрывает MCP `http://127.0.0.1:8765/mcp`.

- список: `cad__nanocad.get_documents` или `host__documentList`;
- открыть: `cad__nanocad.manage_document` `action=open` либо `host__openDrawing`;
- активировать: `cad__nanocad.manage_document` `action=activate` с `document_id` и `expected_revision`;
- сохранить свой документ: `cad__nanocad.manage_document` `action=save`;
- закрыть без сохранения: `host__documentClose` `{path, save:false, discard:true, confirm:true}`;
- копировать объекты, в том числе с листа, в модель другого открытого DWG: `host__copyObjects`
  `{sourcePath, targetPath, ids, dx, dy, confirm:true}`; целевой документ должен быть активен;
- штамп форматки: `spds__drawing.format.create` с `donorPath`;
- показать всё: `spds__drawing.view.zoom_extents`;
- вид сверху: `cad__nanocad.set_view` `action=preset` `preset=top`;
- снимок: `cad__nanocad.capture_view`.

Маршруты записи СПДС пишут в активный документ: перед записью сверять активный чертёж
через `get_documents` или передавать `documentPath` / `document`.

## Подсветка агента

`POST /api/agentHighlight {"ids":[...], "zoom":true}` — штатная подсветка СПДС зелёным и плавный
зум 700 мс к рамке объектов; набор выделения не меняется. Снятие — `agentHighlightRelease` (через 2 с)
или `agentHighlightClear`. Зелёным подсвечиваются только объекты СПДС (`McTable`, `McFormat`,
маркеры); примитивы остаются синими. Подробно — `docs/ARCHITECTURE.md`.

## Пересборка и перезапуск

```powershell
$env:DOTNET_ROOT="$PWD\runtime\dotnet"; .\runtime\dotnet\dotnet.exe build PRPR_APISTART_NC\PRPR_APISTART_NC.csproj -c Release -p:Platform=x64 "-p:NanocadSdk=C:\Program Files\Nanosoft\nanoCAD x64 26.0/bin_nPlat" "-p:NanoCadHostBin=C:\Program Files\Nanosoft\nanoCAD x64 26.0/bin"; Remove-Item Env:DOTNET_ROOT
```

1. Запись в `COORDINATION.md`; у всех документов `DBMOD=0`, список открытых путей сохранить.
2. Закрыть документы через `host__documentClose` без сохранения чужих чертежей и завершить nanoCAD.
3. Остановить python-процессы `nanocad-combine\(gateway_http|activity_ui)\.py|spds_server\.py|src\.presentation\.server`.
4. Скопировать `PRPR_APISTART_NC\obj\x64\Release\PRPR_APISTART_NC.dll` в `PRPR_APISTART_NC\dist`.
5. Запустить ярлык `%ProgramData%\Microsoft\Windows\Start Menu\Programs\nanoCAD x64 26.0\СПДС 26.0.lnk`
   без `DOTNET_ROOT` в окружении; ждать порты 8734, 5080, 8765 (около 30 с).
6. Проверить `Get-Process nCadS` и владельца порта 8734 (`Get-NetTCPConnection -LocalPort 8734`). Дополнительный процесс не закрывать автоматически: сначала установить принадлежность и состояние его документов.
7. Открыть сохранённые документы обратно, сделать прежний активным. Только что открытые чертежи
   с объектами СПДС могут показывать `DBMOD=1` после пересчёта. Это не доказывает отсутствие пользовательских правок; чужие изменения не отбрасывать по этому признаку.
8. Автозагрузка из `load.config` грузит DLL раньше `hostdbmgd`/`mapimgd`: если после сборки
   пропал автостарт (`runtime\prpr_apistart_loaded.txt` не обновился, порты 8734/8765 не
   поднялись, хотя через NETLOAD та же DLL работает), искать в новом коде лямбды/LINQ-замыкания,
   захватывающие типы Teigha (`ObjectId`, `DBText`, `Transaction`, ...) — компилятор создаёт
   display-класс с полем внешнего типа, и загрузка модуля при старте падает молча. Для
   NETLOAD-проверки без перезапуска собирать алиас `PRPR_APISTART_NC_fixN` (N≥5 → порт 8733+N);
   `fix`/`fix3` → 8736, `fix4` → 8737. Перед запуском проверить, что старые процессы
   `gateway_http.py` не держат порт 8765 (`Get-NetTCPConnection -LocalPort 8765`): устаревший
   шлюз от прежнего nanoCAD может перехватывать порт и отдавать старый список MCP-инструментов.

## Падение nanoCAD

Признаки: процесс отсутствует, MCP-мост не отвечает, либо журнал показывает RPC failure. Проверить процесс, владельцев портов и наличие autosave; зафиксировать факт в `runtime/COORDINATION.md`. Не считать все документы сохраненными. Восстановление согласовать с владельцами, открыть только целевой документ и при необходимости один шаблон. Список прочих документов сохранить для последующего восстановления; не открывать весь список автоматически.

Диагностические снимки и журналы хранить в `runtime/projects/<project_id>/<run_id>/work/`. Они не поставляются с репозиторием и не являются обязательным входом навыка. При отсутствии снимка получить новый read-only результат через MCP.
