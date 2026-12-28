# Сторонние компоненты

Собственный код и документы этого пакета — MIT, см. `LICENSE`. Это не заменяет условия сторонних частей.

| Компонент | Где лежит | Условия |
|---|---|---|
| nanoCAD MCP, CAD-мост | `tools/nanocad-combine/vendor/cad`, загрузка релиза 470 в `setup.ps1` | MIT исходников; notices в `vendor/cad/THIRD-PARTY-NOTICES.md` и `licenses/` |
| Второй MCP-адаптер | `tools/nanocad-combine/vendor/bim` | MIT и `NOTICE`; MultiCAD SDK не распространяется |
| Документация upstream | `docs/upstream/cad`, `docs/upstream/cad2` | лицензии исходных проектов |
| nanoCAD и SDK | установленный продукт пользователя | отдельные proprietary условия |
| PyMuPDF | не входит в базовую установку | AGPL либо коммерческая лицензия Artifex, см. `PDF_DEPENDENCY.md` |

Контрольная сумма CAD-моста подтверждает целостность архива, не лицензию. Перед распространением собранных бинарников сверять notices именно этого релиза.
