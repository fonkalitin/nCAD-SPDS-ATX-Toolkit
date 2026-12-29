# Возможности комплекта

Матрица операций: реализация, offline-проверка, native-свидетельство и документация. Имена ниже являются именами MCP после добавления префикса шлюза. Каталог конкретной установки определяется `tools/list` и доступностью backend. Наличие маршрута не подтверждает результат операции. Состояние поставки — [PUBLIC_STATUS.md](PUBLIC_STATUS.md). Открытые задачи — [OPEN_TASKS.md](OPEN_TASKS.md).

## Как читать статусы

В каждой строке четыре независимых статуса в порядке **Р / О / Н / Д**.

- Р — реализация: `да` означает наличие кода для указанного объёма, `част` — ограниченную реализацию, `нет` — отсутствие.
- О — offline: `да` означает проверку указанного сценария тестом, `част` — только части пути, `—` — профильного теста не найдено. Проверка маршрутизации не доказывает геометрию.
- Н — native: `ист` означает только историческое свидетельство с указанным объёмом, `част` — историческую частичную проверку, `—` — подтверждения для данной операции нет. Живой стенд при составлении этой матрицы не запускался.
- Д — документировано: `да` означает наличие описания в указанных источниках. Это не статус приёмки.

## Общий CAD

| Операция | Реализация и публичный инструмент | Проверка | Ограничения | Р / О / Н / Д |
|---|---|---|---|---|
| Документы, выбор, состояние | `vendor/cad/src/NanoCAD.McpServer`, `cad__nanocad.get_documents`, `cad__nanocad.get_document`, `cad__nanocad.get_selection`, `combine__status` | `test_gateway.py` проверяет шлюз | Статус шлюза не проверяет живость всех backend; экземпляр и документ требуют явной проверки | да / част / — / да |
| Слои и 2D-примитивы | `vendor/cad/src/NanoCAD.McpServer/ToolCatalog.cs`, семейство `cad__`; `tools/svp/build_svp.py` использует `cad__` | `test_gateway.py`, `tools/sketch2dwg` проверяют смежный код | Геометрия и права SDK зависят от сборки nanoCAD | да / част / — / да |
| Тексты, размеры, выноски, штриховки | `vendor/cad/src/NanoCAD.McpServer`, `cad__nanocad.create_entities` | `vendor/cad/docs/en/capabilities.md` описывает границы; отдельная приёмка здесь не выполнена | Поддерживаемые типы и ассоциативность ограничены адаптером | да / — / — / да |
| Блоки и атрибуты | `vendor/cad/src/NanoCAD.McpServer`, `cad__nanocad.create_entities`, `cad__nanocad.inspect_block`; отдельный СПДС-хост `BlocksFields.cs` | `test_blocks_markers.py` проверяет второй путь | Свойства динамических блоков ограничены; поля СПДС-хоста проверяются отдельно | да / част / — / да |
| Таблицы, выборки и пакетные операции | `vendor/cad/src/NanoCAD.McpServer`, `cad__nanocad.create_entities`, `cad__nanocad.inspect_block`; `vendor/bim/server/src/presentation`, `cad2__…` | `test_gateway.py` проверяет передачу вызовов | Каталог зависит от backend и фильтра BIM; пакетный вызов не гарантирует общую транзакцию | част / част / — / да |
| 3D и облака точек | `vendor/cad/docs/en/capabilities.md`, `cad__nanocad.inspect_solid_topology`, `cad__nanocad.inspect_point_cloud` | Профильная native-проверка отсутствует | Требуются соответствующие модули и лицензии; BIM исключён конфигурацией `backends.json` | част / — / — / да |
| Сдвиг, Undo/Redo, сохранение | CAD-мост `cad__nanocad.modify_entities`, `cad__nanocad.manage_document`, `host__saveDrawing`; `PRPR_APISTART_NC/src/ApiServer.cs` | `test_gateway.py`, историческая проверка тяжёлого DWG | Подтверждены отдельные примитивы на копии; сохранение чужого документа недопустимо | да / част / част / да |

Пути `vendor/` в этой таблице и далее относятся к `tools/nanocad-combine/vendor/`. `cad__…` обозначает семейство инструментов исходного адаптера, а не вызываемое имя. Полный каталог и ограничения конкретных операций находятся в `vendor/cad/docs/en/command-navigation.md` и `vendor/cad/docs/en/capabilities.md`. Исходник второго адаптера находится в `vendor/bim/server/src/presentation`; профиль BIM отфильтрован.

## СПДС и инженерные данные

| Операция | Реализация и публичный инструмент | Проверка | Ограничения | Р / О / Н / Д |
|---|---|---|---|---|
| Поиск, свойства, геометрия | `ObjectReader.cs`, `EntityKindReader.cs`; `spds__drawing.objects.find`, `spds__drawing.object.get`, `spds__drawing.entity.kind` | `test_server.py` (nanocad-mcp), историческая проверка тяжёлого DWG | Часть типов представлена прокси; handle локален документу | да / част / ист / да |
| Параметры и перемещение | `ApiServer.cs`, `ObjectReader.cs`; `spds__drawing.object.param.set`, `host__objectMove` | `test_host_api.py`, историческая проверка тяжёлого DWG | Не каждый объект параметрический; запись не имеет общего native guard документа | част / част / част / да |
| Блоки, поля ACAD | `BlocksFields.cs`, `blocks_markers.py`; `spds__blocks.create`, `spds__blocks.insert`, `spds__blocks.set_attributes`, `spds__blocks.inspect` | `test_blocks_markers.py`, историческая проверка блоков и маркеров | Ошибка создания поля прерывает операцию; сбой `Evaluate` пишется в журнал. Связи между вставками автоматически не создаются | част / част / част / да |
| Маркеры и обратные связи | `SpdsMarkers.cs`, `MarkerLinks.cs`, `SvpNativeProbe.cs`; `spds__markers.create`, `spds__markers.update`, `spds__markers.link`, `spds__markers.reference`, `spds__markers.inspect` | `test_blocks_markers.py`, историческая проверка блоков и маркеров | Feedback и ReferenceInfo имеют разную семантику; электрическая топология и каскад Save/Reopen не доказаны | част / част / част / да |
| Чтение связей, групп, параметров | `ObjectReader.cs`, `MarkerLinks.cs`; `spds__spds.object.connected`, `spds__spds.object.group`, `spds__spds.marker.logic` | `test_host_api.py`, историческая проверка блоков и маркеров | Чтение связей не доказывает соединение клемм; нет единого стабильного projectObjectId | част / част / част / да |
| Таблицы и спецификации | `ApiServer.cs`, `SvpNativeProbe.cs`, `spds_server.py`; `spds__drawing.table.get`, `spds__drawing.table.create`, `spds__drawing.table.report.rebuild`, `spds__spds.table.inspect` | `test_server.py`, `test_host_api.py`, историческая проверка тяжёлого DWG | `ReportSource` может не перестроить строки; группировка и суммы не приняты. `entityColor` меняет неперсистентную копию | част / част / част / да |
| Типизированная вставка АТХ | `atx_server.py`; `atx__catalog.list`, `atx__scheme.preview`, `atx__scheme.apply` | `test_atx_server.py` | Требуется совместимый модуль вставки в процессе nanoCAD и идентичность DWG; неподдержанные классы только обнаруживаются. Нативная приёмка не проводилась | част / част / — / да |

`host__*` публикует низкоуровневый каталог `host_api_server.py`. Это технический доступ, включая исследовательские команды. Поддерживаемые сценарии описаны выше с конкретными границами. `host__svpNative`, `host__probeFreshMarker`, `host__typeProbe`, `host__nativeLineCreate`, `host__cornerIndexPoc`, `host__invoke`, `host__invokeRect`, `host__spdsDbReselect`, `host__spdsDbBounce` относятся к исследованию или административным действиям. Они не являются стабильным предметным API. `spds__spds.native` также открывает низкоуровневые шаги. Подтверждение записи не гарантирует проверку документа или откат. Не использовать пробы как доказательство готовности сценария.

## Три способа СВП

| Способ | Реализация и публичный вход | Проверка | Ограничения | Р / О / Н / Д |
|---|---|---|---|---|
| 1. Примитивы, форматка и таблицы | `tools/svp/build_svp.py`, `tools/svp/build_svp_book.py`, генераторы `knowledge/atx/etalon/svp_*/gen_*.py`; `svp__book.build` собирает учебную книгу. Используются `cad__nanocad.create_entities`, `spds__drawing.format.create`, `spds__drawing.table.create` | `--dxf-only`, `tools/sketch2dwg`; исторические эталоны схем внешних | Учебный лист и книга конкретного состава не доказывают генерацию произвольного набора приборов | част / част / ист / да |
| 2. Блоки, атрибуты, поля | `tools/svp/build_svp_blocks.py`, `scheme_common.py`; `spds__blocks.create`, `spds__blocks.insert`, `spds__blocks.set_attributes` | `test_blocks_markers.py`, историческая проверка блоков и маркеров, исторические эталоны схем внешних | Привязан к r2 и `r2_entity_map.json`; поля внутри вставки, повторённые значения не синхронизируют разные блоки | част / част / ист / да |
| 3. Маркеры и feedback | `tools/svp/build_svp_markers.py`, `MarkerLinks.cs`; `spds__markers.create`, `spds__markers.link`, `spds__markers.inspect` | `test_blocks_markers.py`, историческая проверка блоков и маркеров, исторические эталоны схем внешних | Привязан к r2; 20 связей в историческом примере, магистраль и источники таблиц не замкнуты. Не подтверждён пересчёт ведомости | част / част / ист / да |

Это скрипты с разными способами представления. Единой модели, эквивалентности количеств и полной приёмки трёх методов на произвольном входе пока нет. Скрипты могут менять DWG и выбирать последний мост; перед запуском необходимы координация и проверка полного пути документа.

## Семантическая проверка АТХ

| Операция | Реализация и публичный вход | Проверка | Ограничения | Р / О / Н / Д |
|---|---|---|---|---|
| Снимок и модель кандидатов | `tools/atx_review/build_model.py`, `ingest_generic_dwg.py`, `assemble_project.py`; CLI, чтение через `spds__…` и `cad__…` | `test_build_model.py`, `test_ingest_generic_dwg.py`, `test_assemble_project.py`, проверка модели на копии DWG | Прямого MCP запуска полного pipeline нет; совпадение тегов не доказывает идентичность, конфликт свойств зависит от порядка источников | част / да / част / да |
| Анализ и независимый аудит | `analyze_snapshot.py`, `audit_issues.py`, `run_kit_review.py` в `tools/atx_review`; CLI | `test_analyze_snapshot.py`, `test_audit_issues.py`, проверка модели на копии DWG | Реализованы Q07, C02, C03; последние требуют экспертной сверки. `run_kit_review` принимает готовые findings и не извлекает ошибки комплекта сам. M03/M04/I02 не оценены; чеклист не равен выполненным правилам | част / да / част / да |
| Решения и разметка | `review_state.py`, `workflow.py`, `ReviewOverlay.cs`; CLI, `spds__spds.review.overlay.sync`, `spds__spds.review.overlay.focus`, `spds__spds.review.overlay.clear` | `test_review_state.py`, `test_workflow.py` | Версия правила не входит в подпись; проверка документа по имени недостаточна. Красная подсветка временная, native overlay текущей DLL не принят | част / да / — / да |
| Типизированный ввод ATX | `atx_server.py`; `atx__scheme.preview`, `atx__scheme.apply` | `test_atx_server.py` | Отдельный сценарий создания, не движок экспертизы. внешний корпус не подключён как runtime-поставщик; LLM и нормативное соответствие не подтверждены | част / част / — / да |

## Свидетельства и границы

- Историческая проверка nanoCAD СПДС 26 на копии тяжёлого DWG: чтение 24 классов, обратимые сдвиги, Undo/Redo линии, Save/Reopen и отдельные операции таблиц. Это не полная приёмка всех операций CAD. Ограничения запуска — [ARCHITECTURE.md](ARCHITECTURE.md).
- Историческая проверка копий блоков и маркеров: создание полей, чтение feedback/ReferenceInfo. Полный цикл изменения и повторного открытия не подтверждён.
- Исторические эталоны схем внешних, [канон 205](../knowledge/atx/docs/205_SVP_USER_CORRECTIONS_ETALON.md), [связи 206](../knowledge/atx/docs/206_SVP_NATIVE_SPDS_LINKS.md). Это не независимая проверка текущего кода.
- Проверка модели и анализа снимка маркеров на локальной копии DWG, без полной нативной экспертизы. Учебный отчёт комплекта — `examples/atx-review/svp-sheets/`.
- Ограничения записи, транспорта и генераторов собраны в [ARCHITECTURE.md](ARCHITECTURE.md). Находки прежних аудитов без повторной проверки кода не считаются закрытыми.

## Текущие проверки

Штатные offline-наборы перечислены в [AGENTS.md](../AGENTS.md). Числа прошлого среза сюда не переносятся: повторный прогон выполняется отдельно. `tools/nanocad-combine/test_host_api.py` сейчас падает: маршрут `/api/cellAlign` есть в `ApiServer.cs` и отсутствует в каталоге `host_api_server.py`. `GET /health` шлюза подтверждает HTTP-процесс; готовность backend читается через handshake и `combine__status`. Подъём HTTP-слушателя `5080` штатным загрузчиком не подтверждён. Нативные проверки, чистая установка и запись DWG этой матрицей не закрыты.

Соседние деревья не входят в публичную поставку и не являются условием запуска.

