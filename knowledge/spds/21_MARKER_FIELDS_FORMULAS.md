# Поля и формулы маркера McUMarker

## Ответ на «универсален и полон?»

| | |
|--|--|
| **Универсален** | Да: любой `McUMarker` (handle и/или template MCSUID), не только материалы v4 |
| **Включает формулы** | Да: текст `{ iff… }` / `ceil…` из доступных каналов |
| **Всегда полный словарь?** | **Нет без сильных каналов.** Live Value часто свёрнут. |

Канон: [11](11_MARKER_FULL_READ.md)

## Процедура чтения

Статус: experimental. Отдельный экспортёр снимка маркера в комплект не входит.

1. Найти маркер текущего документа.
2. Прочитать `/api/getMarkerLogic`.
3. Добрать `/api/harvestFormulas` и `/api/explainRawFormulas`.
4. При свёрнутом live загрузить шаблон текущей базы через `/api/probeMarkerTemplate` или `/api/probeMarkerStream`.
5. MCSUID и handle брать только из этой базы и этого документа.

Полный порядок: [11](11_MARKER_FULL_READ.md).

## Каналы (все, что доступно)

1. `/api/getMarkerLogic` — поля live  
2. `/api/harvestFormulas` + `/api/explainRawFormulas`  
3. `/api/probeMarkerTemplate` — шаблон по MCSUID  
4. `/api/probeMarkerStream` — `Documents.Marker` из PG  
5. PG `Resources` — формулы в defaults контролов  
6. PG `Documents.Header` — **все** `function`  
7. PG Tables/Documents meta  
8. Локальный снимок открытой сетки — memory harvest, когда API свернул формулы.

## Правила агента

1. Перед переписью маркера сначала снять доступные каналы; не выдумывать attrs/формулы.
2. Если live свёрнут — не заявлять полный словарь; добрать template/stream/grid.
3. Текст формулы из сильного канала важнее свёрнутого live-значения.
4. Перепись продукта не копирует handlers; снимок нужен для понимания и отбрасывания лишнего.
5. Профиль одного слотового маркера не является ядром чтения.

## API companion

`PRPR_APISTART_NC`: getMarkerLogic, harvestFormulas, explainRawFormulas,  
probeMarkerTemplate, probeMarkerStream, probeFreshMarker, serializeMarker, parseFormula.

## Related

- Полное чтение маркера: [11](11_MARKER_FULL_READ.md)
- Слотовый маркер: [10](10_LEGACY_MARKER_REWRITE.md)
- Синтаксис AutoCalc: [05](05_MARKER_AUTOCALC.md)
- Перенос формы: [25](25_MARKER_FORM_CLONE.md)
