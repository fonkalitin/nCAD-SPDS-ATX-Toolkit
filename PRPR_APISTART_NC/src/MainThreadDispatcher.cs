// Маршалинг в главный поток nanoCAD (STA). Документ/объекты/свойства можно трогать
// только из главного потока; сетевой сервер принимает запросы в фоновых потоках.
// Диспетчер WPF главного потока захватывается в Initialize/команде (на главном потоке).
using System;
using System.Windows.Threading;

namespace SpdsApiNc
{
    internal sealed class MainThreadDispatcher
    {
        private Dispatcher _dispatcher;

        /// <summary>Вызвать на ГЛАВНОМ потоке nanoCAD (из Initialize или тела [CommandMethod]).</summary>
        public void Capture()
        {
            _dispatcher = Dispatcher.CurrentDispatcher;
        }

        public bool IsReady => _dispatcher != null;

        /// <summary>Синхронно выполнить работу на главном потоке и вернуть результат.</summary>
        public T Invoke<T>(Func<T> work)
        {
            if (_dispatcher == null)
                throw new InvalidOperationException("Диспетчер главного потока не захвачен (Capture).");
            if (_dispatcher.CheckAccess())
                return work();
            return _dispatcher.Invoke(work, DispatcherPriority.Normal);
        }

        public void Invoke(Action work) => Invoke<object>(() => { work(); return null; });

        /// <summary>Асинхронно на главный поток (логи/WriteMessage с TCP-потока — без блокировки accept).</summary>
        public void BeginInvoke(Action work)
        {
            if (work == null) return;
            if (_dispatcher == null) { try { work(); } catch { } return; }
            if (_dispatcher.CheckAccess()) { try { work(); } catch { } return; }
            _dispatcher.BeginInvoke(work, DispatcherPriority.Background);
        }
    }
}
