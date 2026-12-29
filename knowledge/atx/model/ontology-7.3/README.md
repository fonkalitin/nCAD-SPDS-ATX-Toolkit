# Онтология комплекта АТХ 7.3

Машинно читаемая модель экземпляров проекта. Это каркас типов, атрибутов и структуры комплекта, а не данные конкретного объекта и не нормативное требование. Утверждения знаний — в экспертной базе, правила проверки — в чеклисте, учебные примеры — в учебнике.

| Файл | Роль |
|---|---|
| [ATX_FullObjectModel_ver7.3.0.json](ATX_FullObjectModel_ver7.3.0.json) | Каркас: схемы сущностей, правила проверки, иерархия комплекта |
| [ATX_FullObjectModel_Atrib_7.3.0.json](ATX_FullObjectModel_Atrib_7.3.0.json) | Реестр атрибутов и классификатор КИП |
| [ATX_FullObjectModel_Examp_7.3.0.json](ATX_FullObjectModel_Examp_7.3.0.json) | Учебные примеры экземпляров |
| [ATX_DOC_SET_HIERARCHY.md](ATX_DOC_SET_HIERARCHY.md) | Структура комплекта АТХ |
| [ATX_PROJECT_HIERARCHY_EXAMPLE.json](ATX_PROJECT_HIERARCHY_EXAMPLE.json) | Учебный пример иерархии проекта |

Типы включают `KipPosition`, `Cable`, `JunctionBox`, `InstallationView`, `Specification`, `Document`. Тег позиции — кандидатный ключ, не стабильный UID.

Каркас не является завершённой моделью комплекта. Границы полноты: [чекпоинт](../../docs/ATX_ONTOLOGY_7_3_CHECKPOINT.md).

Слой наблюдений строит `tools/atx_review/build_model.py`. Правила проверки — `knowledge/atx/checklists/atx-rd-expanded.json`. Соответствие источников — [ATX_MODEL_SOURCE_CROSSWALK.md](../../docs/ATX_MODEL_SOURCE_CROSSWALK.md).

Пример иерархии использует учебное обозначение `CODE-OBJECT-RD`.
