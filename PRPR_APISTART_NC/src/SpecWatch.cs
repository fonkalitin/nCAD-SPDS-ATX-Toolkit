// Наблюдатель за объектами: при изменении выносок пересобирает спецификацию.
// Опрос по таймеру (без подписки на события документа) — сравниваем «подпись» данных.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;

namespace SpdsApiNc
{
    internal static class SpecWatch
    {
        private static long _table;
        private static string _signature;
        private static Timer _timer;
        private static readonly object _gate = new object();
        private static int _ticks;
        private static int _rebuilds;
        private static string _lastError;

        public static Dictionary<string, object> Start(long tableHandle, int intervalMs)
        {
            lock (_gate)
            {
                _table = tableHandle;
                _signature = null;
                _lastError = null;
                _ticks = 0;
                _rebuilds = 0;
                _timer?.Dispose();
                if (intervalMs < 300) intervalMs = 300;
                _timer = new Timer(Tick, null, 300, intervalMs);
            }
            return Status();
        }

        public static Dictionary<string, object> Stop()
        {
            lock (_gate)
            {
                _timer?.Dispose();
                _timer = null;
                _table = 0;
            }
            return Status();
        }

        public static Dictionary<string, object> Status()
        {
            return new Dictionary<string, object>
            {
                ["active"] = _timer != null && _table != 0,
                ["table"] = _table,
                ["ticks"] = _ticks,
                ["rebuilds"] = _rebuilds,
                ["signature"] = _signature,
                ["lastError"] = _lastError,
            };
        }

        private static void Tick(object state)
        {
            long table = _table;
            if (table == 0 || _timer == null) return;
            try
            {
                Interlocked.Increment(ref _ticks);
                var host = ApiHost.Instance;
                bool changed = host.Ui.Invoke(() =>
                {
                    var sig = Signature();
                    if (sig == _signature) return false;
                    _signature = sig;
                    SpecBuilder.Build(table);
                    Interlocked.Increment(ref _rebuilds);
                    return true;
                });
                if (changed) _lastError = null;
            }
            catch (Exception ex)
            {
                _lastError = ex.InnerException?.Message ?? ex.Message;
            }
        }

        /// <summary>Подпись состояния объектов — по ней понимаем, что данные изменились.</summary>
        private static string Signature()
        {
            var items = SpecBuilder.Collect();
            items.Sort((a, b) => a.Handle.CompareTo(b.Handle));
            return string.Join("|", items.Select(i =>
                i.Handle + ":" + i.Scope + ":" + i.Prefix + ":" + i.Group + ":" + i.Code + ":" + i.Name + ":" + i.Qty + ":" + i.Unit));
        }
    }
}
