// Template 10: WPF UI as nanoCAD child window
// Source: ActiveDocumentHelper (ImportMCObjData), плагин APPS_FORMS

using System.Windows;
using System.Windows.Interop;
using App = HostMgd.ApplicationServices;

namespace MyPlugin.Ui
{
    public static class NanoCadWindowHelper
    {
        /// <summary>
        /// Показать модальное WPF-окно с owner = main window nanoCAD.
        /// </summary>
        public static bool? ShowDialog(Window window)
        {
            AttachAsNanoCadChild(window);
            return window.ShowDialog();
        }

        public static void Show(Window window)
        {
            AttachAsNanoCadChild(window);
            window.Show();
        }

        public static void AttachAsNanoCadChild(Window window)
        {
            var mainWindow = App.Application.MainWindow;
            if (mainWindow?.Handle == IntPtr.Zero) return;

            new WindowInteropHelper(window)
            {
                Owner = mainWindow.Handle
            };
        }

        public static HostMgd.EditorInput.Editor? GetActiveEditor()
        {
            return App.Application.DocumentManager.MdiActiveDocument?.Editor;
        }
    }
}
