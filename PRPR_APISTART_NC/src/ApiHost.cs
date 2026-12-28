// Синглтон жизненного цикла: один сервер/порт + диспетчер главного потока.
using System;
using System.Reflection;

namespace SpdsApiNc
{
    internal sealed class ApiHost
    {
        // Базовый 8734; alias-сборка с «fix» в имени → 8736 (параллельный NETLOAD).
        public const int DefaultPort = 8734;

        private static readonly ApiHost _instance = new ApiHost();
        public static ApiHost Instance => _instance;

        public readonly MainThreadDispatcher Ui = new MainThreadDispatcher();
        private ApiServer _server;

        public bool IsRunning => _server != null && _server.IsRunning;
        public int Port => _server?.Port ?? ResolveDefaultPort();
        public event Action<string> Log;

        public static int ResolveDefaultPort()
        {
            string name = Assembly.GetExecutingAssembly().GetName().Name ?? "";
            // Параллельный NETLOAD: каждый alias — свой порт (повторный NETLOAD того же имени NC игнорирует).
            // fix / fix2 -> 8736, fixN (N>=3) -> 8733 + N (fix3=8736, fix4=8737, fix5=8738, ...).
            if (name.IndexOf("fix4", StringComparison.OrdinalIgnoreCase) >= 0) return 8737;
            if (name.IndexOf("fix3", StringComparison.OrdinalIgnoreCase) >= 0) return 8736;
            if (name.IndexOf("fix", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                var m = System.Text.RegularExpressions.Regex.Match(name, @"fix(\d+)", System.Text.RegularExpressions.RegexOptions.IgnoreCase);
                if (m.Success && int.TryParse(m.Groups[1].Value, out int n) && n >= 5 && n <= 30) return 8733 + n;
                return 8736;
            }
            return DefaultPort;
        }

        /// <summary>Вызывать с ГЛАВНОГО потока (тело команды / Initialize).</summary>
        public void Start(int port = -1)
        {
            if (!Ui.IsReady) Ui.Capture();      // захват диспетчера главного потока
            if (IsRunning) return;
            if (port < 0) port = ResolveDefaultPort();
            _server = new ApiServer(Ui, port);
            // НЕ подписывать RequestLog → Editor: accept/ThreadPool + WriteMessage = фатал NC.
            _server.Start();
            if (port == DefaultPort) ActivityPanel.Show();
        }

        public void Stop()
        {
            _server?.Stop();
            _server = null;
        }
    }
}
