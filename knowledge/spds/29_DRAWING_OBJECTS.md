# Операции с объектами чертежа

## Выбор

1. Команда регистрируется с `CommandFlags.UsePickSet`.
2. В начале обработчика вызывается `ed.SelectImplied()`.
3. При успехе идентификаторы переводятся через `McObjectId.FromOldIdPtr`.
4. Иначе объекты выбираются `McObjectManager.SelectObjects`.
5. Перед выходом implied selection сбрасывается.

Шаблон: [templates/04_Selection_ObjectFilter.cs](templates/04_Selection_ObjectFilter.cs).

## Параметрический объект

`McParametricObject` читается из `McObject`. Параметры — коллекция `ExValue`. Изменение Public-поля само по себе не обновляет кэш графики: после записи вызывается `McEntity.Update()`. Шаблон: [templates/23_McParametricObject_Operations.cs](templates/23_McParametricObject_Operations.cs).

Числовые поля пишутся числом. Строка `"4"` не проходит проверку `Index > 0` в MCS.

## Маркер, таблица, формат, группа

- Маркер: [02](02_TABLES_MARKERS_UI.md), шаблоны `08`, `19`, `20`, `21`.
- Таблица: `LoadFromBase` и `PlaceObject`, шаблон `06`.
- Формат: `McFormat.GetAllFormats`, шаблоны `15` и `22`.
- Группа: `McGroup.LoadFromBase`, шаблон `24`.

Связи маркера задаются `SetFeedBackAtribute` и `ReferenceItem`. Подробности — навык [spds-native-links](../../skills/spds-native-links/SKILL.md).
