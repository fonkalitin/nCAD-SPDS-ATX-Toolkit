# Агентам

Репозиторий связывает nanoCAD СПДС 26 с MCP: загрузчик `PRPR_APISTART_NC`, HTTP API СПДС (8734),
HTTP-слушатель (5080) и шлюз MCP (8765). Состояние комплекта — `docs/PUBLIC_STATUS.md`. Архитектура запуска — `docs/ARCHITECTURE.md`. На новой машине сначала `FIRST_START.md`.

Репозиторий ведётся как [единый инженерный комплект агента](docs/AGENT_SYSTEM.md).
При генерации и проверке использовать общие знания/правила; по завершении задачи
оставлять запись опыта по шаблону из этого документа (допустимо «новых обобщений нет»).
Непроверенные наблюдения не превращать автоматически в нормы или эталоны.

Для любой проверки или генерации документации **АТХ/АК, КИПиА, АСУТП, ПАЗ,
схем подключения и внешних проводок** обязательно читать
[единый вход агента](knowledge/atx/START_HERE.md) и учебный датасет `knowledge/atx/textbook/atx_agent_textbook.json`.
Общие сведения nanoCAD и СПДС — [knowledge/spds/README.md](knowledge/spds/README.md).

## Навыки

Канон навыков — каталог [skills/README.md](skills/README.md). Файлы `.cursor/skills/*/SKILL.md` только указывают на этот канон.

| Задача | Навык |
|---|---|
| Схема соединений внешних проводок АТХ | `skills/svp-wiring-scheme/SKILL.md` |
| Материалы оконцевания, маркировки и заземления схем внешних | `skills/svp-cable-materials/SKILL.md` |
| СВП из минимальных исходных данных КИП | `skills/svp-from-source-data/SKILL.md`; типовой промпт `knowledge/atx/PROMPT_SVP_FROM_SOURCE.md` |
| Блоки с атрибутами/полями ACAD и маркеры СПДС со связями | `skills/blocks-fields-markers/SKILL.md` |
| Открытые чертежи, MCP стенда, подсветка, пересборка, перезапуск, падение nanoCAD | `skills/nanocad-live-stand/SKILL.md` |
| Связи объектов СПДС: кабели, коробки, таблицы-отчёты | `skills/spds-native-links/SKILL.md` |
| Чертёж по эскизу или фото | `skills/sketch-to-dwg/SKILL.md` |
| 3D-модель здания по плану | `skills/plan-to-3d/SKILL.md` |
| Планы кабельных трасс АТХ | `skills/atx-route-plan/SKILL.md` |
| Экспертиза комплекта РД АТХ/АК (PDF, ИД, отчёт, СУЗ) | `skills/atx-rd-kit-review/SKILL.md` |
| Предметная экспертиза комплекта АТХ | `skills/atx-semantic-review/SKILL.md` |
| Независимый аудит результатов экспертизы АТХ | `skills/atx-review-audit/SKILL.md` |

Ключевая фраза **`СВП из исходных данных`** запускает эту работу целиком: единый вход, навык, правила `210`/`205`, один DWG.

## Правила

- **Гигиена данных обязательна:** читать [DATA_HYGIENE.md](docs/DATA_HYGIENE.md).
  Код, навыки и обобщенные знания отделять от исходников и результатов реальных проектов.
  Новые проектные данные, извлечения, снимки, отчеты и DWG писать только в
  `runtime/projects/<project_id>/<run_id>/`; неопределенная чувствительность = private.
- Перед работой создавать локальный `manifest.json`. Не писать ФИО/названия
  заказчиков в публичные пути, логи, примеры и записи опыта.
- С nanoCAD одновременно работают несколько сессий. Перед записью в чертёж и перезапуском —
  строка в `runtime/COORDINATION.md`; чужие чертежи не сохранять.
- Эталонные DWG не менять, писать только в копии и в новые файлы с номером ревизии.
- Лист СВП строить только из канонического генератора (канон 205/215: `knowledge/atx/etalon/svp_book/gen_svp.py` + `sheets.py`, образец — `examples/svp/generated_book/SVP_KIP_BAZA_r12_NS_PT.png`, или `knowledge/atx/etalon/svp_3pt_2ls/gen_svp.py`); не рисовать схему СВП с нуля примитивами/своими коробками. Нативные маркеры и таблицы-отчёты — надстройка поверх канонической графики (`skills/svp-wiring-scheme/SKILL.md`).
- Схемы соединений внешних проводок комплекта всегда создавать в одном DWG: листы слева направо, лист к листу, шаг 594 мм. Сборка — `tools/svp/build_svp_book.py`.
- Опросные листы и обычные документы марки АТХ выпускать на A4, не на A2. Первый лист документа — штамп первого листа, следующие листы того же документа — штамп последующих листов. Правило — `knowledge/atx/docs/213_ATX_SHEET_FORMATS.md`.
- В перечень схемы внешних обязательно входят оконцевание и маркировка жил и кабелей, заземлители приборов и коробок и стальная полоса заземления. Счёт — `skills/svp-cable-materials/SKILL.md`.
- Ответы и документация — на русском.
- Python — `runtime\nc2-venv\Scripts\python.exe`, запуск из корня репозитория.

## Проверки

```powershell
$py = "runtime\nc2-venv\Scripts\python.exe"
& $py -m unittest discover -s tests -q
& $py -m unittest discover -s tools/nanocad-mcp -q
& $py -m unittest discover -s tools/nanocad-combine -p test_gateway.py -q
& $py -m unittest discover -s tools/nanocad-combine -p test_blocks_markers.py -q
& $py -m unittest discover -s tools/nanocad-combine -p test_svp_server.py -q
& $py -m unittest discover -s tools/sketch2dwg -q
& $py -m unittest discover -s tools/atx_review -q
& $py -m unittest discover -s tools/atx_plans -q
& $py tools/check_product_docs.py
```
