# Плагин MultiCAD .NET

Минимальный проект: `net6.0-windows`, `x64`, ссылки на `hostmgd`, `hostdbmgd`, `mapimgd` из `bin_nPlat`. Шаблон проекта: [templates/csproj/PluginTemplate.csproj](templates/csproj/PluginTemplate.csproj).

Псевдонимы:

```csharp
using App = HostMgd.ApplicationServices;
using Ed = HostMgd.EditorInput;
using Db = Teigha.DatabaseServices;
using Rtm = Teigha.Runtime;
using Multicad.Runtime;
```

## Жизненный цикл

```
NETLOAD или автозагрузка
  → Initialize()
  → CommandMethod
  → Application.BeginQuit
  → QuitWillStart
  → Terminate()
```

Палитры, WPF `ElementHost` и реакторы `GlobalEvents` снимаются в `BeginQuit`, до сохранения профиля. `Terminate` повторяет ту же очистку. Если выход отменён, `QuitAborted` восстанавливает подписки.

Очистка только в `Terminate` даёт падение хоста `0xC0000005` при закрытии nanoCAD: указатели transient-палитр уже разрушены.

## Команды

Два стиля регистрации:

- `Multicad.Runtime.CommandMethod` на классе с `[ContainsCommands]`;
- `Teigha.Runtime.CommandMethod` для команд оболочки.

Выбор объектов: сначала `SelectImplied()`, иначе `McObjectManager.SelectObjects`. После команды implied selection сбрасывается. Шаблон: [templates/04_Selection_ObjectFilter.cs](templates/04_Selection_ObjectFilter.cs).

Повторная загрузка той же DLL в уже запущенный процесс игнорируется. После сборки nanoCAD перезапускается.
