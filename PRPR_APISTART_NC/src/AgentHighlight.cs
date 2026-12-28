using System;
using System.Collections.Generic;
using System.Drawing;
using System.Windows.Threading;
using HostMgd.ApplicationServices;
using Multicad;
using Multicad.DatabaseServices;
using Multicad.Geometry;

namespace SpdsApiNc
{
    internal static class AgentHighlight
    {
        private static readonly List<McObjectId> Marked = new List<McObjectId>();
        private static string _document;
        private static DispatcherTimer _timer;

        private static string DocumentName() =>
            Application.DocumentManager?.MdiActiveDocument?.Name;

        // Подсветка поверх отрисовки: набор выделения (pickfirst) не меняется.
        private static readonly Color Green = Color.FromArgb(0, 230, 64);

        public static object Set(IEnumerable<long> handles, bool zoom = false)
        {
            _timer?.Stop();
            Clear();
            _document = DocumentName();
            if (string.IsNullOrEmpty(_document)) return new { highlighted = 0 };
            double x0 = double.MaxValue, y0 = double.MaxValue, x1 = double.MinValue, y1 = double.MinValue;
            foreach (long handle in handles)
            {
                if (Marked.Count >= 100) break;
                try
                {
                    McObjectId id = ObjectReader.FromHandle(handle);
                    McDbEntity entity = ObjectReader.GetDbEntity(id);
                    if (entity == null) continue;
                    entity.Highlight(true, Green);
                    Marked.Add(id);
                    var box = entity.BoundingBox;
                    if (box == null || !box.IsValid) continue;
                    x0 = Math.Min(x0, box.MinPoint.X); y0 = Math.Min(y0, box.MinPoint.Y);
                    x1 = Math.Max(x1, box.MaxPoint.X); y1 = Math.Max(y1, box.MaxPoint.Y);
                }
                catch { }
            }
            if (!zoom || x0 > x1) return new { highlighted = Marked.Count };
            object view;
            try { view = AgentView.ZoomTo(new Point3d(x0, y0, 0), new Point3d(x1, y1, 0)); }
            catch (Exception ex) { view = new { error = ex.GetBaseException().Message }; }
            return new { highlighted = Marked.Count, bounds = new[] { x0, y0, x1, y1 }, zoom = view };
        }

        public static object Release()
        {
            _timer?.Stop();
            _timer = new DispatcherTimer(DispatcherPriority.Background);
            _timer.Interval = TimeSpan.FromSeconds(2);
            _timer.Tick += (_, __) => { _timer.Stop(); Clear(); };
            _timer.Start();
            return new { scheduled = true };
        }

        public static void Clear()
        {
            _timer?.Stop();
            if (_document == DocumentName())
            {
                foreach (var id in Marked)
                {
                    try { ObjectReader.GetDbEntity(id)?.Highlight(false, Color.Empty); }
                    catch { }
                }
            }
            Marked.Clear();
            _document = null;
            ReviewOverlay.Reapply();
        }
    }
}

