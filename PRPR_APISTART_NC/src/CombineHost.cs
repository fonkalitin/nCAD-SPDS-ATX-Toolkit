using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;

namespace SpdsApiNc
{
    internal static class CombineHost
    {
        private static object _cad;
        private static object _cad2;
        private static Process _gateway;
        private static int _started;
        private static string Root => Path.GetFullPath(Path.Combine(
            Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location), "..", ".."));

        // nanoCAD сам создаёт и инициализирует IExtensionApplication при загрузке сборки.
        // Второй экземпляр поднимает второй мост в том же процессе: команды вроде
        // NCMCP_APPLY2D достаются только одному из них, записи через другой отменяются.
        private static bool InitializedByHost(Type entry)
        {
            if (entry.GetInterface("IExtensionApplication") == null) return false;
            var self = entry.GetField("_current", BindingFlags.NonPublic | BindingFlags.Static);
            return self == null || self.FieldType != entry || self.GetValue(null) != null;
        }

        private static void Load(ref object instance, string path, string type)
        {
            try
            {
                var assembly = Assembly.LoadFrom(path);
                var entry = assembly.GetType(type, true);
                if (InitializedByHost(entry))
                {
                    instance = null;
                    Log(type + " загружен, инициализирован nanoCAD");
                    return;
                }
                instance = Activator.CreateInstance(entry);
                instance.GetType().GetMethod("Initialize").Invoke(instance, null);
                Log(type + " загружен");
            }
            catch (Exception ex) { instance = null; Log(type + ": " + ex.GetBaseException().Message); }
        }

        private static void Log(string text)
        {
            try
            {
                string dir = Path.Combine(Root, "runtime", "activity");
                Directory.CreateDirectory(dir);
                File.AppendAllText(Path.Combine(dir, "host.log"), DateTime.Now.ToString("s") + " " + text + Environment.NewLine);
            }
            catch { }
        }

        public static void Start()
        {
            if (System.Threading.Interlocked.Exchange(ref _started, 1) == 1) return;
            string root = Root;
            Load(ref _cad, Path.Combine(root, "tools", "nanocad-combine", "runtime", "cad", "bridge", "NanoCADBridge.dll"), "NanoCADBridge.Entry");
            Load(ref _cad2, Path.Combine(root, "tools", "nanocad-combine", "vendor", "bim", "engine", "dist", "CadEngine.Plugin.dll"), "CadEngine.PluginEntry");
            try
            {
                string python = Path.Combine(root, "runtime", "nc2-venv", "Scripts", "pythonw.exe");
                string script = Path.Combine(root, "tools", "nanocad-combine", "gateway_http.py");
                _gateway = Process.Start(new ProcessStartInfo
                {
                    FileName = python,
                    Arguments = "\"" + script + "\"",
                    WorkingDirectory = root,
                    UseShellExecute = false,
                    CreateNoWindow = true
                });
            }
            catch (Exception ex) { Log("Шлюз: " + ex.Message); }
        }

        public static void Stop()
        {
            try { AgentHighlight.Clear(); } catch { }
            try
            {
                if (_gateway != null && !_gateway.HasExited) _gateway.Kill(true);
                _gateway?.Dispose();
            }
            catch { }
            foreach (object module in new[] { _cad2, _cad })
            {
                try { module?.GetType().GetMethod("Terminate")?.Invoke(module, null); }
                catch { }
            }
            _cad = _cad2 = null;
            _gateway = null;
            _started = 0;
        }
    }
}
