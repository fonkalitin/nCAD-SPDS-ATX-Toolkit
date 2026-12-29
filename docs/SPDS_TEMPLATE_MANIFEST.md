# Контракт manifest шаблона СПДС

## Назначение

Документ описывает метаданные шаблона или элемента СПДС. Бинарные MCDI, дамп базы и штатные шаблоны установленного продукта в этот контракт не входят. Политика поставки — [knowledge/spds/37_DATABASE_TEMPLATE_POLICY.md](../knowledge/spds/37_DATABASE_TEMPLATE_POLICY.md). Схема — [schemas/spds-template-manifest.schema.json](../schemas/spds-template-manifest.schema.json).

## Входы

Минимальный синтетический пример: [tests/fixtures/spds-template-manifest.min.json](../tests/fixtures/spds-template-manifest.min.json).

Обязательные поля: `logical_id`, `version`, `kind`, `supported_host_versions`, `provenance`, `license`, `publication_status`, `dependencies`, `required_properties`, `installation`, `validation_cases`.

`resolved_binding.mcsuid` необязателен и относится к конкретной библиотеке. MCSUID не является универсальной константой.

## Процедура

1. Описать логический шаблон без бинарного содержимого.
2. Указать происхождение, лицензию и статус публикации.
3. Перечислить обязательные свойства и единицы.
4. Импорт выполнять отдельной операцией только в новую пользовательскую копию.
5. Штатный элемент не перезаписывать.
6. Если шаблона нет в текущей установке, вернуть `unsupported` с причиной, например `missing_template`.

## Проверка

JSON Schema принимает минимальный пример и отклоняет запись без `provenance`, `license` или `publication_status`.

## Ограничения

- Контракт не импортирует элемент в базу.
- Наличие manifest не подтверждает native-приёмку.
- Неизвестный статус публикации оставляет пакет private.

## Связанные документы

- [knowledge/spds/README.md](../knowledge/spds/README.md)
- [knowledge/spds/38_NATIVE_OBJECT_WORKFLOW.md](../knowledge/spds/38_NATIVE_OBJECT_WORKFLOW.md)
- [DATA_HYGIENE.md](DATA_HYGIENE.md)
