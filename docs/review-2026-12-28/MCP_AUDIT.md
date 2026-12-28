# Аудит MCP, хоста и воспроизводимости

Дата: 28.12.2026. Статический аудит текущего рабочего дерева; nanoCAD не запускался, DWG не изменялись. Handoff прочитан как журнал свидетельств, а не как доказательство актуального поведения. Ниже ссылки относительно этого документа.

## Подтверждённые находки

| ID / приоритет | Доказательство | Следствие и исправление |
|---|---|---|
| MCP-01 / P0 | [ApiServer.cs](../../PRPR_APISTART_NC/src/ApiServer.cs), строки 212–229: paramSet, objectMove, cellFormulaSet принимают handle и не проверяют documentPath; в отличие от BlocksFields.cs:463,567,662 | Защита записи не единообразна. Между чтением и записью активный документ может смениться. Ввести общий native guard документа и ревизии для всех мутаций, выполняемый внутри UI-dispatch перед поиском handle. Не полагаться только на Python guard. |
| MCP-02 / P1 | [gateway.py](../../tools/nanocad-combine/gateway.py):53: queue.get(timeout=180) внутри бесконечного цикла | Это таймаут очередного сообщения, а не дедлайн запроса: поток уведомлений способен продлевать ожидание без ограничения. Ввести monotonic deadline; после таймаута записи возвращать operationId и unknown outcome, запрещать автоматический повтор. |
| MCP-03 / P1 | [MainThreadDispatcher.cs](../../PRPR_APISTART_NC/src/MainThreadDispatcher.cs):27: синхронный Dispatcher.Invoke без дедлайна | Завершение ожидания Python не отменяет поставленную в UI очередь запись. Требуется журнал queued/running/completed/failed/unknown; отменять только ещё не начатые операции. Не обещать транзакционную отмену активной операции. |
| MCP-04 / P1 | [gateway_http.py](../../tools/nanocad-combine/gateway_http.py):80–81 всегда ok=true; gateway.py:118 ошибки сохраняются только при старте | Health означает доступность HTTP, а статус не переоценивает умерший backend. Развести liveness/readiness/capabilities и показывать degraded; добавить повторный handshake по явной команде. |
| MCP-05 / P1 | [ApiServer.cs](../../PRPR_APISTART_NC/src/ApiServer.cs):525–562, особенно new byte[len]:553; HandleClient не задаёт ReadTimeout | Размер тела нативного HTTP не ограничен, неполное тело допускается до JSON parse; зависшие клиенты занимают потоки. Ограничить длину, время чтения, число клиентов, отклонять неполные заголовки/тело. |
| MCP-06 / P1 | [gateway_http.py](../../tools/nanocad-combine/gateway_http.py):112–114 и обработчик исключений в конце do_POST | JSON params=[1] проходит проверку верхнего dict, затем вызывает AttributeError, который обработчик не ловит. Валидировать envelope, params и arguments; возвращать корректную ошибку JSON-RPC, не разрывать соединение без ответа. |
| MCP-07 / P2 | [setup.ps1](../../setup.ps1):7,10,18 | Проверяется наличие python, но не версия, x64, tkinter; SDK ставится по плавающему каналу, Python зависимости без lock. Зафиксировать поддерживаемые версии и lock, проверять prerequisites до установки. |
| MCP-08 / P2 | [PRPR_APISTART_NC.csproj](../../PRPR_APISTART_NC/PRPR_APISTART_NC.csproj): default NanocadSdk должен указывать на установленный nanoCAD `bin_nPlat`; [build.ps1](../../build.ps1) уже собирает через dotnet build и этот каталог | Каноническая сборка через build.ps1 автономна. Согласовать defaults/README и выдавать понятную ошибку, если SDK не найден. |

## Что уже сделано хорошо

Есть один загрузчик, отдельные адаптеры с сохранёнными upstream схемами и префиксами, конфиг backends.json; шлюз слушает loopback и проверяет Host/Origin; HTTP ограничивает тело 16 MiB. Build задаёт SDK из установленного nanoCAD. Setup сверяет архив CAD-моста 470 с опубликованной суммой. Подсветка освобождается в finally и исключена для конфликтующих инструментов. BlocksFields проверяет целевой документ на C# стороне; Python blocks_markers требует confirm=true.

Не следует заменять весь стек одним монолитом: стабилизировать контракты вокруг имеющихся адаптеров. Единственная глобальная блокировка HTTP сейчас предотвращает параллельную работу Upstream.request; удалять её без корреляции ответов и очереди UI нельзя.

## Проверки выполнены

Из корня репозитория штатным runtime/nc2-venv/Scripts/python.exe:

- unittest discover -s tools/nanocad-combine -p test_gateway.py -q: **2 теста OK**.
- unittest discover -s tools/nanocad-combine -p test_blocks_markers.py -q: **10 тестов OK**.

Это проверка маршрутизации fake upstream, публикации ATX и Python обёрток. Это не MCP interoperability, не приёмка native DLL, не доказательство корректности поля или связи после Save/Reopen. Сборка C# и живая CAD-приёмка здесь не выполнялись.

## Исполнимые пакеты работ

### M1 — контекст записи (P0)

1. Составить таблицу всех C# POST маршрутов и MCP write инструментов: guard, документ, ревизия, Undo, эффект вне DWG.
2. Определить общий WriteContext: document identity/path, expected revision, operationId. Проверять в UI-потоке до изменений. Для нового несохранённого документа использовать отдельную session identity, не пустой путь.
3. Подключить guard сначала к paramSet/objectMove/cellFormulaSet, затем остальным; сохранить совместимость явным deprecated адаптером, не молчаливым обходом.
4. Приёмка: прочесть handle в A, переключить на B с таким же handle, запись должна отказать без изменений B; устаревшая ревизия отказывает; нормальный вызов имеет одну точку Undo; Save/Reopen сохраняет ожидаемый результат.

### M2 — жизненный цикл вызова (P1, после M1)

1. В gateway.py заменить относительное ожидание абсолютным дедлайном. Добавить fake backend с уведомлениями, задержкой и EOF.
2. Ввести operationId от gateway до native результата, журнал статусов и read-only получение результата.
3. Зафиксировать: timeout записи не означает rollback; повтор разрешён только после проверки результата либо при гарантированной идемпотентности.
4. Приёмка: уведомления не продлевают дедлайн; backend crash отражён в readiness; после таймаута не появляется дубликат объекта при восстановлении клиента.

### M3 — транспорт (P1)

1. Добавить envelope validation и единые error codes в HTTP/stdio; ограничить native тело и чтение.
2. Протестировать scalar/list params, неизвестный инструмент, плохой JSON, отрицательную/огромную Content-Length, неполное тело и отключение клиента.
3. Отдельно проверить реальные клиенты MCP (initialize, notifications, tools/list, tools/call). Объявляемые версии протокола должны соответствовать проверенным возможностям; историческая строка VERSION не является свидетельством совместимости.

### M4 — воспроизводимая поставка (P2)

1. Добавить prerequisites checker Python/архитектуры/tkinter/nanoCAD bin/bin_nPlat; lock Python и фиксированную SDK версию.
2. Документировать внешний бинарный CAD bridge: версия, происхождение, лицензия, checksum, политика обновления; он остаётся внешней зависимостью, а не собственным исходным мостом.
3. Default NanocadSdk в csproj указывает на установленный nanoCAD. Каноническая точка входа сборки — build.ps1.
4. Приёмка в чистом каталоге без соседних репозиториев и старого runtime: setup, build, все offline тесты, handshake всех доступных адаптеров. Отдельно живой smoke на новой копии DWG.

### M5 — каталог возможностей (P2)

Сгенерировать manifest tool → backend → native route → read/write → guard → test → maturity. Отдельно считать published, offline-tested, live-tested, durable-tested. Количество инструментов не использовать как показатель полноты. Зафиксировать совместимые версии nanoCAD/SDK и состояние отсутствующих возможностей как unsupported/degraded с причиной.
