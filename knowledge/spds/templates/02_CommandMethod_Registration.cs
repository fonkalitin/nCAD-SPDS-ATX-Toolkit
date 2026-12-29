// Template 02: Command registration
// Source: MAINCOMANDS.cs, каталог таблиц СПДС.cs

using Multicad.Runtime;
using App = HostMgd.ApplicationServices;
using Ed = HostMgd.EditorInput;

namespace MyPlugin.Commands
{
    [ContainsCommands]
    public static class DrawingCommands
    {
        /// <summary>
        /// NoCheck | NoPrefix — стандарт плагин для пользовательских команд без префикса _.
        /// </summary>
        [CommandMethod("MY_HELLO", CommandFlags.NoCheck | CommandFlags.NoPrefix)]
        public static void Hello()
        {
            var ed = App.Application.DocumentManager.MdiActiveDocument.Editor;
            ed.WriteMessage("\nHello from MY_HELLO");
        }

        [CommandMethod("MY_SELECT", CommandFlags.NoCheck | CommandFlags.NoPrefix | CommandFlags.Redraw)]
        public static void SelectDemo()
        {
            var ed = App.Application.DocumentManager.MdiActiveDocument.Editor;
            var id = Multicad.McObjectManager.SelectObject("\nВыберите объект:");
            if (id.IsNull)
            {
                ed.WriteMessage("\nОтменено.");
                return;
            }
            ed.WriteMessage($"\nВыбран: {id}");
        }
    }
}

// Альтернатива (печать форматов / importMCDI style):
// [assembly: Rtm.CommandClass(typeof(Tools.CadCommand))]
// class CadCommand : Teigha.Runtime.IExtensionApplication { ... [Rtm.CommandMethod("CMD")] }
