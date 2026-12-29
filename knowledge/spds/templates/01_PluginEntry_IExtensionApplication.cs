// Canon: docs/02_MULTICAD_NET_PLUGIN.md § Lifecycle (BeginQuit before SaveXML)

using System;
using Multicad.Runtime;
using App = HostMgd.ApplicationServices.Application;

namespace MyPlugin.Bootstrap
{
    /// <summary>
    /// Точка входа плагина. Загружается nanoCAD при NETLOAD / autoload из cfg.ini.
    /// Снос UI/реакторов — на BeginQuit (до SaveXML), Terminate только идемпотентен.
    /// </summary>
    public sealed class PluginInitializer : IExtensionApplication
    {
        static bool _quitHooksLive;
        static bool _abortHooked;
        static bool _cleaned;

        public void Initialize()
        {
            // 1. Подписки на GlobalEvents (см. template 03)
            GlobalEventHooks.Register();

            // 2. BeginQuit ДО SaveXML профиля — иначе 0xC0000005 в MvStorage
            HookQuit();

            // 3. Сообщение / автопоказ панелей
            var ed = App.DocumentManager.MdiActiveDocument?.Editor;
            ed?.WriteMessage("\n[MyPlugin] loaded.");
        }

        public void Terminate()
        {
            CleanupAll("Terminate");
            try { App.QuitAborted -= OnQuitAborted; } catch { }
            _abortHooked = false;
        }

        static void HookQuit()
        {
            if (!_abortHooked)
            {
                try { App.QuitAborted += OnQuitAborted; _abortHooked = true; } catch { }
            }
            if (_quitHooksLive) return;
            try
            {
                App.BeginQuit += OnBeginQuit;
                App.QuitWillStart += OnQuitWillStart;
                _quitHooksLive = true;
            }
            catch { }
        }

        static void OnBeginQuit(object sender, EventArgs e) => CleanupAll("BeginQuit");
        static void OnQuitWillStart(object sender, EventArgs e) => CleanupAll("QuitWillStart");

        static void OnQuitAborted(object sender, EventArgs e)
        {
            if (!_cleaned) return;
            _cleaned = false;
            GlobalEventHooks.Register();
            HookQuit();
        }

        static void CleanupAll(string reason)
        {
            if (_cleaned) return;
            _cleaned = true;
            // порядок: сервисы → реакторы → PaletteSet (Child=null → Hide → Dispose) → AssemblyResolve
            GlobalEventHooks.Unregister();
            // MyPalette.Shutdown();
            if (_quitHooksLive)
            {
                try { App.BeginQuit -= OnBeginQuit; } catch { }
                try { App.QuitWillStart -= OnQuitWillStart; } catch { }
                _quitHooksLive = false;
            }
        }
    }

    // Заглушка для шаблона — в реальном плагине см. template 03
    static class GlobalEventHooks
    {
        public static void Register() { }
        public static void Unregister() { }
    }
}
