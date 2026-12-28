// Точка входа плагина nanoCAD. Захват Dispatcher + автостарт HTTP-API.
// Нельзя из Initialize/фоновых потоков трогать McTable/ObjectProperties —
// это дало тихий фатал NC при флаге prpr_run_corner_fix (2026-11-30).
using System;
using Multicad.Runtime;
using HostMgd.ApplicationServices;
using HostMgd.EditorInput;

namespace SpdsApiNc
{
    public sealed class Initializer : IExtensionApplication
    {
        public void Initialize()
        {
            try
            {
                System.IO.File.WriteAllText(
                    @"D:\Temp\prpr_apistart_loaded.txt",
                    DateTime.Now.ToString("o") + " " + GetType().Assembly.FullName);
            }
            catch { }

            try { ApiHost.Instance.Ui.Capture(); } catch { }
            try
            {
                // Без RequestLog→Editor (accept-поток + WriteMessage = фатал).
                ApiHost.Instance.Start();
                // Псевдоним (*fix*) грузится рядом с основной DLL: мосты CAD и шлюз уже подняты ею.
                if (ApiHost.ResolveDefaultPort() == ApiHost.DefaultPort)
                    StartCombineWhenHostReady();
                TryWrite("автостарт: http://127.0.0.1:" + ApiHost.Instance.Port);
            }
            catch (Exception ex)
            {
                TryWrite("автостарт ошибка: " + ex.Message);
            }
        }

        public void Terminate()
        {
            try { CombineHost.Stop(); } catch { }
            try { ApiHost.Instance.Stop(); } catch { }
        }

        // Из NanoSPDS\DataRW\load.config модуль грузится раньше управляемых сборок хоста:
        // мосты CAD, собранные против hostdbmgd, тогда не находят её. Ждём её и первого Idle.
        private static void StartCombineWhenHostReady()
        {
            if (HostAssembliesLoaded()) { ApiHost.Instance.Ui.BeginInvoke(StartOnIdle); return; }
            AssemblyLoadEventHandler onLoad = null;
            int queued = 0;
            onLoad = (s, e) =>
            {
                if (!HostAssembliesLoaded() || System.Threading.Interlocked.Exchange(ref queued, 1) == 1) return;
                AppDomain.CurrentDomain.AssemblyLoad -= onLoad;
                ApiHost.Instance.Ui.BeginInvoke(StartOnIdle);
            };
            AppDomain.CurrentDomain.AssemblyLoad += onLoad;
        }

        private static bool HostAssembliesLoaded()
        {
            bool host = false, db = false;
            foreach (var a in AppDomain.CurrentDomain.GetAssemblies())
            {
                string name = a.GetName().Name;
                host |= string.Equals(name, "hostmgd", StringComparison.OrdinalIgnoreCase);
                db |= string.Equals(name, "hostdbmgd", StringComparison.OrdinalIgnoreCase);
            }
            return host && db;
        }

        private static void StartOnIdle()
        {
            EventHandler onIdle = null;
            onIdle = (s, e) =>
            {
                Application.Idle -= onIdle;
                CombineHost.Start();
            };
            Application.Idle += onIdle;
        }

        private static void TryWrite(string text)
        {
            try
            {
                Editor ed = Application.DocumentManager?.MdiActiveDocument?.Editor;
                if (ed != null) ed.WriteMessage("\n[SPDS-API] " + text + "\n");
            }
            catch { }
        }
    }
}
