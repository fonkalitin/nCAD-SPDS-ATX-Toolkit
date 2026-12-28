---
name: nanocad-live-stand
description: >-
  Работа с живым стендом nanoCAD СПДС 26: порты и мосты, открытие, активация, закрытие и
  сохранение чертежей через MCP, подсветка, пересборка, координация с соседними сессиями.
---

# Живой стенд nanoCAD СПДС

На новой машине сначала [FIRST_START.md](../../FIRST_START.md). Каталог MCP: [knowledge/mcp/README.md](../../knowledge/mcp/README.md).

## Сервисы

| Порт | Что | Как звать |
|---|---|---|
| 8734 | HTTP API СПДС | `POST /api/<route>` |
| 5080 | CAD-мост REST | через шлюз |
| 8765 | MCP-шлюз | `http://127.0.0.1:8765/mcp` |

## Координация

Перед записью в любой чертёж и перед перезапуском — прочитать хвост `runtime/COORDINATION.md` и дописать строку. Чужие документы не сохранять. Эталонные DWG не менять.

## Документы и вид — только MCP

- список: `cad__nanocad.get_documents` или `host__documentList`;
- открыть: `cad__nanocad.manage_document` `action=open` либо `host__openDrawing`;
- активировать: `cad__nanocad.manage_document` `action=activate`;
- сохранить свой документ: `cad__nanocad.manage_document` `action=save`;
- закрыть без сохранения: `host__documentClose`;
- показать всё: `spds__drawing.view.zoom_extents`;
- снимок: `cad__nanocad.capture_view`.

## Подсветка ошибок

Временная красная подсветка: `spds.review.overlay.sync/focus/clear`. Цвет в DWG не записывать.

Штатная подсветка агента: `POST /api/agentHighlight`.

## Пересборка

Сборка загрузчика — `build.ps1` или команды из `FIRST_START.md`. Перед перезапуском nanoCAD сохранить список открытых документов своей сессии. Чужие чертежи не закрывать с сохранением.
