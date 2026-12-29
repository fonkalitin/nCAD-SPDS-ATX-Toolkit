// Template 16: Plugin exception handling for UI callbacks
// Source: PluginRuntime.cs (ImportMCObjData)

namespace MyPlugin.Runtime
{
    public static class PluginRuntime
    {
        private static bool _hooksRegistered;

        public static void RegisterGlobalExceptionHooks()
        {
            if (_hooksRegistered) return;
            AppDomain.CurrentDomain.UnhandledException += (_, e) =>
            {
                if (e.ExceptionObject is Exception ex)
                    LogException(ex, "UnhandledException");
            };
            _hooksRegistered = true;
        }

        /// <summary>
        /// Обёртка для WPF callbacks — никогда не бросать необработанное из UI.
        /// </summary>
        public static void RunSafe(Action action, string context)
        {
            try
            {
                action();
            }
            catch (Exception ex)
            {
                LogException(ex, context);
            }
        }

        public static T? RunSafe<T>(Func<T> func, string context, T? fallback = default)
        {
            try
            {
                return func();
            }
            catch (Exception ex)
            {
                LogException(ex, context);
                return fallback;
            }
        }

        private static void LogException(Exception ex, string context)
        {
            // Replace with FileLogger / telemetry
            System.Diagnostics.Debug.WriteLine($"[{context}] {ex}");
        }
    }
}
