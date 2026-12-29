# CustomEntity: `McCustomBase` и `McCustomNativeBase`

## Две базы

| База | Когда применяется | Риск |
|---|---|---|
| `McCustomBase` | самостоятельный объект без `ElementId` базы СПДС | стабильная вставка |
| `McCustomNativeBase` | объект с `ParamObj` и элементом базы | `base(свойGuid)` без нативного TypeID даёт зависание в конструкторе |

Порт маркера или таблицы СПДС в прототип начинается с `McCustomBase`. `McCustomNativeBase` используется, когда уже есть каркас параметрического объекта и `ElementId`.

GUID объекта после появления экземпляров в DWG не меняется.

## Жизненный цикл

```
new Entity()
  → PlaceObject
       InputJig.GetPoint
       _origin = point
       DbEntity.AddToCurrentDocument()
  → OnDraw от _origin
```

Точка вставки хранится в поле объекта. `DbEntity.Transform` на этом шаге не вызывается.

Нативный комплект АТХ строится средствами СПДС: MCS_SCRIPT, маркер, параметрический объект, `McTable`. CustomEntity остаётся инструментом прототипа и не заменяет элемент базы.

Шаблон каркаса: [templates/09_CustomEntity_Skeleton.cs](templates/09_CustomEntity_Skeleton.cs).
