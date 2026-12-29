// Template 03: GlobalEvents subscription
// Source: GLOBALEVENTS.cs, McTableHighlighter

using Multicad;
using Multicad.DatabaseServices;
using App = HostMgd.ApplicationServices;

namespace MyPlugin.Bootstrap
{
    public static class GlobalEventHooks
    {
        private static bool _registered;

        public static void Register()
        {
            if (_registered) return;
            _registered = true;

            GlobalEvents.DocumentOpened += OnDocumentOpened;
            GlobalEvents.ActivateDocument += OnActivateDocument;
            GlobalEvents.ObjectChanged += OnObjectChanged;
        }

        public static void Unregister()
        {
            if (!_registered) return;
            GlobalEvents.DocumentOpened -= OnDocumentOpened;
            GlobalEvents.ActivateDocument -= OnActivateDocument;
            GlobalEvents.ObjectChanged -= OnObjectChanged;
            _registered = false;
        }

        private static void OnDocumentOpened(object? sender, DocumentEventArgs e)
        {
            // Инициализация per-document: версия плагина, defaults
            var doc = e.Document;
            doc?.CustomProperties["MYPLUGIN_VERSION"] = "1.0.0";
        }

        private static void OnActivateDocument(object? sender, DocumentEventArgs e)
        {
            // Обновление UI / кэшей при смене активного документа
        }

        private static void OnObjectChanged(object? sender, ObjectChangedEventArgs e)
        {
            // Реакция на изменение объектов (подсветка таблиц, валидация)
            if (e.Object is McEntity)
            {
                // ...
            }
        }
    }
}
