# Навыки репозитория

Канонические навыки лежат здесь, а не в домашнем каталоге агента и не только в `.cursor/`.
Любой агент читает файл `skills/<имя>/SKILL.md` от корня репозитория. История чата не нужна.

`.cursor/skills/<имя>/SKILL.md` — только указатель, чтобы Cursor обнаружил тот же навык.
Править нужно канон в `skills/`.

Вход в предметные задачи АТХ: [knowledge/atx/START_HERE.md](../knowledge/atx/START_HERE.md).
Общие сведения СПДС: [knowledge/spds/README.md](../knowledge/spds/README.md).
Правила репозитория: [AGENTS.md](../AGENTS.md). Состояние комплекта: [docs/PUBLIC_STATUS.md](../docs/PUBLIC_STATUS.md).

## Каталог

| Задача | Навык |
|---|---|
| Схема соединений внешних проводок АТХ | [svp-wiring-scheme](svp-wiring-scheme/SKILL.md) |
| Материалы оконцевания, маркировки и заземления схем внешних | [svp-cable-materials](svp-cable-materials/SKILL.md) |
| СВП из минимальных исходных данных КИП | [svp-from-source-data](svp-from-source-data/SKILL.md); промпт [PROMPT_SVP_FROM_SOURCE.md](../knowledge/atx/PROMPT_SVP_FROM_SOURCE.md) |
| Блоки с атрибутами и полями ACAD, маркеры СПДС | [blocks-fields-markers](blocks-fields-markers/SKILL.md) |
| Живой стенд nanoCAD, MCP, перезапуск | [nanocad-live-stand](nanocad-live-stand/SKILL.md) |
| Нативные связи объектов СПДС | [spds-native-links](spds-native-links/SKILL.md) |
| Чертёж по эскизу или фото | [sketch-to-dwg](sketch-to-dwg/SKILL.md) |
| 3D-модель здания по плану | [plan-to-3d](plan-to-3d/SKILL.md) |
| Планы кабельных трасс АТХ | [atx-route-plan](atx-route-plan/SKILL.md) |
| Экспертиза комплекта РД АТХ/АК | [atx-rd-kit-review](atx-rd-kit-review/SKILL.md) |
| Предметная экспертиза комплекта АТХ | [atx-semantic-review](atx-semantic-review/SKILL.md) |
| Независимый аудит экспертизы АТХ | [atx-review-audit](atx-review-audit/SKILL.md) |

Ключевая фраза `СВП из исходных данных` запускает [svp-from-source-data](svp-from-source-data/SKILL.md).
Схемы внешних — A2; опросные листы и обычные документы марки — A4, штамп первого листа отдельно от последующих: `knowledge/atx/docs/213_ATX_SHEET_FORMATS.md`.

## Правила переносимости

- Пути внутри навыка задаются от корня репозитория.
- Соседний репозиторий, локальный runtime и домашний навык пользователя не являются обязательными. Если такого источника нет, вывод — `not_evaluated`.
- Эталонные DWG не менять. Запись в чертёж — только после строки в `runtime/COORDINATION.md`.
- Python — `runtime\nc2-venv\Scripts\python.exe`, запуск из корня репозитория.
