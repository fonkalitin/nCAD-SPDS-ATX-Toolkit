// Плавный зум к рамке объектов агента.
// В nanoCAD 26 нет VTENABLE/VTDURATION (переходы вида), а камера CAD-моста падает
// с MissingMethodException, поэтому анимация — кадры ActiveX ZoomCenter по таймеру UI.
using System;
using System.Diagnostics;
using System.Reflection;
using System.Windows.Threading;
using Multicad.Geometry;

namespace SpdsApiNc
{
    internal static class AgentView
    {
        private static DispatcherTimer _timer;

        private static object Call(object target, string name, params object[] args) =>
            target.GetType().InvokeMember(name, BindingFlags.InvokeMethod, null, target, args);

        private static double[] Point(object value)
        {
            if (value is double[] d) return d;
            var a = (Array)value;
            var r = new double[a.Length];
            for (int i = 0; i < a.Length; i++) r[i] = Convert.ToDouble(a.GetValue(i));
            return r;
        }

        /// <summary>Плавно свести вид к рамке min–max с полями margin за durationMs.</summary>
        public static object ZoomTo(Point3d min, Point3d max, double margin = 1.4, int durationMs = 700)
        {
            _timer?.Stop();
            var app = typeof(HostMgd.ApplicationServices.Application).GetProperty("AcadApplication")?.GetValue(null)
                ?? throw new InvalidOperationException("ActiveX application unavailable");
            var doc = app.GetType().InvokeMember("ActiveDocument", BindingFlags.GetProperty, null, app, null);

            double[] c0 = Point(Call(doc, "GetVariable", "VIEWCTR"));
            double h0 = Convert.ToDouble(Call(doc, "GetVariable", "VIEWSIZE"));
            double[] screen = Point(Call(doc, "GetVariable", "SCREENSIZE"));
            double aspect = screen[1] > 0 ? screen[0] / screen[1] : 1.6;

            double cx = (min.X + max.X) / 2, cy = (min.Y + max.Y) / 2;
            double h1 = Math.Max(Math.Max(max.Y - min.Y, (max.X - min.X) / aspect) * margin, 1.0);
            if (h0 <= 0) h0 = h1;

            var clock = Stopwatch.StartNew();
            void Frame(double t)
            {
                double e = t * t * (3 - 2 * t);
                double h = h0 * Math.Pow(h1 / h0, e);
                Call(app, "ZoomCenter", new[] { c0[0] + (cx - c0[0]) * e, c0[1] + (cy - c0[1]) * e, 0.0 }, h);
            }

            _timer = new DispatcherTimer(DispatcherPriority.Render) { Interval = TimeSpan.FromMilliseconds(16) };
            _timer.Tick += (_, __) =>
            {
                double t = Math.Min(1.0, clock.ElapsedMilliseconds / (double)durationMs);
                try { Frame(t); }
                catch { t = 1.0; }
                if (t >= 1.0) _timer.Stop();
            };
            _timer.Start();
            return new { from = new { center = new[] { c0[0], c0[1] }, height = h0 }, to = new { center = new[] { cx, cy }, height = h1 }, durationMs };
        }
    }
}
