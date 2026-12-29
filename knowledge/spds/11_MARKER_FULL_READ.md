# Полное чтение маркера McUMarker

Назначение: прочитать поля, формулы, Header, таблицы и форму универсального маркера текущей базы и текущего документа.

Статус: experimental. Связанный документ: [21](21_MARKER_FIELDS_FORMULAS.md). Словарь механизмов: [README](README.md).

Входы: копия DWG, загруженный API СПДС `8734`, handle маркера этого документа или MCSUID элемента этой базы.

Отдельный экспортёр снимка маркера в комплект не входит. Чтение выполняется маршрутами хоста.

---

## 1. Источники формул

| Канал | API / источник | Что даёт | Полнота AutoCalc |
|-------|----------------|----------|------------------|
| Live fields | `/api/getMarkerLogic` | значения экземпляра | Value **часто свёрнут** |
| Live harvest | `/api/harvestFormulas` | глубокий обход строк | частичный |
| Live explain | `/api/explainRawFormulas` | raw vs eval | диагностика |
| Template load | `/api/probeMarkerTemplate` `{mcsuid}` | LoadFromBase без вставки | часто больше формул |
| Marker stream | `/api/probeMarkerStream` + `Documents.Marker` | deserialize шаблона БД | лучший DB-канал |
| Resources | PostgreSQL `Resources.Russian` | `{iff…}` в defaults контролов | нужен, не всегда достаточен |
| Header | `Documents.Header` | **все** `function …` | UI/логика MCS, не AutoCalc body |
| Grid memory | локальный снимок открытой сетки | полный словарь с открытой сетки | **эталон полноты**, когда API свернул |

Полнота чтения:

- полный словарь — есть сильный канал с формулами (stream/template/grid);
- частичный — Resources/template закрывают не всё;
- live свёрнут — почти только свёрнутый live;
- неполный — мало каналов.

**Никогда не считать live-only полным словарём формул.**

---

## 2. Процедура

1. Проверить `/api/ping`.
2. Найти маркер: `/api/findObjects` либо handle текущего документа.
3. Прочитать экземпляр: `/api/getMarkerLogic`.
4. Добрать формулы: `/api/harvestFormulas`, `/api/explainRawFormulas`.
5. Если live-значения свёрнуты, загрузить шаблон текущей базы: `/api/probeMarkerTemplate` и при необходимости `/api/probeMarkerStream`.
6. Сетку открытого диалога разбирать только локальным снимком; вспомогательный разбор — `PRPR_APISTART_NC/tools/parse_marker_grid_blob.py`.
7. Сохранить ответы в `runtime/projects/<id>/<run>/`.

Готовый PowerShell-зонд того же live-канала: `PRPR_APISTART_NC/tools/probe_marker_logic.ps1`.

---

## 3. Что читать в ответах

1. Каналы, которые удалось снять, и чего не хватает.
2. Уникальные тексты формул и их источники.
3. Live-поля экземпляра.
4. Функции Header.
5. Документы и таблицы шаблона элемента текущей базы.
6. Заметки для переписи: снимок нужен для понимания, не для копирования handlers.

---

## 4. Порядок работы агента над «любым» маркером

1. Вставить или найти экземпляр в копии документа.
2. Если live-формулы свёрнуты, добрать template/stream/grid текущей базы.
3. По формулам и обработчикам Header составить карту поведения.
4. Перепись продукта — отдельный design; снимок только evidence.

Проверка: handle принадлежит текущему документу; MCSUID взят из текущей базы; live-only словарь не объявлен полным.

Ограничение: идентификаторы другого стенда не являются входными константами.

---

## 5. Связанный API (PRPR_APISTART_NC)

`getMarkerLogic`, `getMarkersLogic`, `harvestFormulas`, `explainRawFormulas`,  
`probeMarkerTemplate`, `probeMarkerStream`, `probeFreshMarker`, `serializeMarker`, `parseFormula`.
