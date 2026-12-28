# Первый запуск на новой машине

Этот файл читает агент сразу после клонирования репозитория. Не останавливаться на фразе «пакет ещё не готов». Сначала проверить среду, затем собрать стек, затем работать с двумя кейсами АТХ.

## Что должно получиться

1. Python 3.12+ x64 с tkinter.
2. Установленные nanoCAD 26 x64 и СПДС.
3. Локальные `runtime/nc2-venv` и `runtime/dotnet`.
4. Собранный загрузчик `PRPR_APISTART_NC/dist/PRPR_APISTART_NC.dll`.
5. Скачанный CAD-мост релиза 470 с совпавшей контрольной суммой.
6. После запуска nanoCAD СПДС: порты `8734`, `5080`, `8765`.
7. MCP-клиент смотрит на `http://127.0.0.1:8765/mcp`.

SDK nanoCAD в репозиторий не входит. Библиотеки берутся из установленного продукта.

## Порядок агента

Рабочий каталог — корень этого репозитория.

1. Прочитать `AGENTS.md`, этот файл и `README.md`.
2. Выполнить проверку без установки:

```powershell
powershell -ExecutionPolicy Bypass -File .\first-start.ps1 -CheckOnly
```

3. Если нет Python или nanoCAD — сказать пользователю, чего не хватает, и не выдумывать обход через чужой SDK.
4. Если среда есть, собрать стек:

```powershell
powershell -ExecutionPolicy Bypass -File .\first-start.ps1
```

Скрипт вызывает `setup.ps1`: ставит локальный .NET SDK 10, создаёт venv, ставит зависимости MCP без PyMuPDF, скачивает CAD-мост 470 и собирает загрузчик.

5. Автозагрузку регистрировать только после сборки и только с правами администратора:

```powershell
powershell -ExecutionPolicy Bypass -File .\register-autostart.ps1
```

Либо сразу `.\first-start.ps1 -Register`, если процесс уже повышен.

6. Попросить пользователя перезапустить nanoCAD СПДС ярлыком `СПДС 26.0`. Перед запуском в окружении не должно быть `DOTNET_ROOT`.
7. Подождать около 30 секунд и повторить `.\first-start.ps1 -CheckOnly`.
8. Проверить MCP: `combine__status`. Если порт `8765` молчит — читать `runtime/activity/host.log`, не перезапускать nanoCAD, пока не сохранены чужие чертежи.
9. Дальше открыть `knowledge/atx/START_HERE.md` и работать по заданию из `examples/prompts/`: генерация схем внешних, проверка чертежей, выделение ошибок в DWG или экспертиза комплекта АТХ. MCP — `knowledge/mcp/README.md`.

## Если nanoCAD уже открыт

Не закрывать чужие документы. Не сохранять чужие DWG. Перед записью в чертёж создать `runtime/COORDINATION.md` и дописать строку: время, кто работает, какой документ станет активным.

## Что можно сделать даже до живого nanoCAD

- Прочитать учебные листы `examples/svp`.
- Пересобрать DXF:

```powershell
runtime\nc2-venv\Scripts\python.exe tools\svp\build_svp.py knowledge\atx\etalon\svp_3pt_2ls\gen_svp.py --out runtime\svp\SVP_3PT_2LS_r1.dxf --dxf-only
```

- Пересобрать отчёт проверки:

```powershell
runtime\nc2-venv\Scripts\python.exe tools\atx_review\kit_wording.py examples\atx-review\svp-sheets\findings.json
runtime\nc2-venv\Scripts\python.exe tools\atx_review\render_kit_report.py examples\atx-review\svp-sheets\findings.json --out-dir runtime\atx-review\svp-sheets --cables examples\atx-review\svp-sheets\cable_sums.json
```

Полный DWG с нативной форматкой СПДС требует живого nanoCAD и донора штампа. Учебные публичные примеры сейчас отданы как состав, DXF и PNG.

## PDF

Разметка копий PDF идёт через PyMuPDF и в базовый `setup.ps1` не входит. Условия — `PDF_DEPENDENCY.md`. Проверка учебных листов СВП и сборка HTML/СУЗ обходятся без PyMuPDF.

## Куда писать результаты

Только `runtime/`. В Git не класть исходники заказчика, комплекты с шифром объекта и чужие DWG.
