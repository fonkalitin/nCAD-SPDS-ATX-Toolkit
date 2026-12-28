using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;

namespace SpdsApiNc
{
    internal static class ActivityPanel
    {
        public static void Show()
        {
            // The project-local interpreter keeps the UI independent of the CAD process.
            try
            {
                string dir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
                string root = Path.GetFullPath(Path.Combine(dir, "..", ".."));
                string python = Path.Combine(root, "runtime", "nc2-venv", "Scripts", "pythonw.exe");
                string script = Path.Combine(root, "tools", "nanocad-combine", "activity_ui.py");
                if (!File.Exists(python) || !File.Exists(script)) return;
                Process.Start(new ProcessStartInfo
                {
                    FileName = python,
                    Arguments = "\"" + script + "\"",
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    WorkingDirectory = root
                });
            }
            catch (Exception)
            {
                // Activity visualization must never prevent loading the CAD API.
            }
        }
    }
}
