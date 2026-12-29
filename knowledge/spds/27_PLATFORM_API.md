# Обзор API nanoCAD и СПДС

## Уровни

| API | Язык | Область |
|---|---|---|
| MultiCAD .NET | C# | объекты СПДС, команды, UI |
| HostMgd | C# | документ, редактор, DWG |
| COM odaX | JS / VBS / Python | объекты платформы |
| COM mccom2 | JS / VBS / Python | объекты СПДС и Механики |
| LISP | AutoLISP | команды |
| NRX | C++ | нативные объекты, миграция ARX |
| MultiCAD API | C++ / .NET | кросс-платформенные примитивы |

Ошибка COM `(-2147221005)` при обращении к СПДС означает, что модуль СПДС не загружен в текущей сессии.

## Пространства имён MultiCAD .NET

| Namespace | Типы |
|---|---|
| `Multicad` | `McObject`, `McObjectId`, `McDocument`, `ObjectFilter`, `GlobalEvents` |
| `Multicad.Runtime` | `IExtensionApplication`, `CommandMethod`, `CustomEntity` |
| `Multicad.Objects` | `McParametricObject`, `ExValue` |
| `Multicad.DatabaseServices` | `McDbObject`, `McEntity`, `ReferenceItem` |
| `Multicad.CustomObjectBase` | `McCustomNativeBase`, `McCustomBase` |
| `Multicad.Symbols` | `McTable`, `McUMarker`, `McFormat` |
| `Multicad.DataServices` | `Connection`, `Folder`, импорт MCDI |

Сборка плагина ссылается на управляемые DLL установленного nanoCAD: `C:\Program Files\Nanosoft\nanoCAD x64 26.0\bin_nPlat`. SDK DLL в выход плагина не копируются, кроме `hostmgd` при необходимости.

## База элементов

Папка базы создаётся через `Connection.GetRoot()`. Имя папки задаёт проект. Ключ элемента — `MCSUID`. `Counter` локален для базы и после реимпорта меняется.

Импорт контейнера: [01](01_MCDI_OBJECTS.md), шаблон [templates/07_MCDI_Database_Import.cs](templates/07_MCDI_Database_Import.cs).
