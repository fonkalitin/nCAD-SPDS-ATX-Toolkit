# MCP и нативный хост nanoCAD СПДС

Агент читает и меняет открытый DWG через MCP. MCP не заменяет MCS_SCRIPT, базу элементов, `McParametricObject`, `McUMarker` и `McTable`.

```
агент → MCP 127.0.0.1:8765
      → HTTP API 8734 внутри nanoCAD
      → объекты активного DWG и база СПДС
```

Запись требует подтверждения. После тайм-аута сначала проверяется состояние чертежа. Каталог инструментов: [knowledge/mcp/README.md](../mcp/README.md). Покрытие хоста: [docs/NATIVE_HOST_MCP.md](../../docs/NATIVE_HOST_MCP.md).

Правила стенда: [skills/nanocad-live-stand/SKILL.md](../../skills/nanocad-live-stand/SKILL.md).
