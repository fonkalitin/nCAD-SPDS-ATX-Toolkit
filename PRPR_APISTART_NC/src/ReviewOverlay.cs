using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using HostMgd.ApplicationServices;
using Multicad;
using Multicad.DatabaseServices;
using Multicad.Geometry;

namespace SpdsApiNc
{
    // Временная разметка замечаний. Цвет базы DWG и DBMOD не меняет.
    internal static class ReviewOverlay
    {
        private static readonly Dictionary<long, McObjectId> Marked = new Dictionary<long, McObjectId>();
        private static readonly Color Red = Color.FromArgb(230, 35, 35);
        private static string _document;

        private static string DocumentName() => Application.DocumentManager?.MdiActiveDocument?.Name;

        private static void RequireDocument(string expected)
        {
            if (string.IsNullOrWhiteSpace(expected) ||
                !string.Equals(Path.GetFileName(DocumentName()), Path.GetFileName(expected), StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("active_document_mismatch");
        }

        public static object Sync(IEnumerable<long> handles, string expected)
        {
            RequireDocument(expected);
            Clear();
            _document = DocumentName();
            if (string.IsNullOrEmpty(_document)) return new { marked = 0, skipped = 0 };
            int skipped = 0;
            var seen = new HashSet<long>();
            foreach (long handle in handles)
            {
                if (!seen.Add(handle)) continue;
                try
                {
                    McObjectId id = ObjectReader.FromHandle(handle);
                    McDbEntity entity = ObjectReader.GetDbEntity(id);
                    if (entity == null) { skipped++; continue; }
                    entity.Highlight(true, Red);
                    Marked[handle] = id;
                }
                catch { skipped++; }
            }
            return new { marked = Marked.Count, skipped, document = _document };
        }

        public static object Focus(IEnumerable<long> handles, string expected)
        {
            RequireDocument(expected);
            if (_document != DocumentName()) { Clear(); return new { error = "document_changed" }; }
            double x0 = double.MaxValue, y0 = double.MaxValue, x1 = double.MinValue, y1 = double.MinValue;
            int found = 0;
            foreach (long handle in handles)
            {
                try
                {
                    var entity = ObjectReader.GetDbEntity(ObjectReader.FromHandle(handle));
                    var box = entity?.BoundingBox;
                    if (box == null || !box.IsValid) continue;
                    x0 = Math.Min(x0, box.MinPoint.X); y0 = Math.Min(y0, box.MinPoint.Y);
                    x1 = Math.Max(x1, box.MaxPoint.X); y1 = Math.Max(y1, box.MaxPoint.Y);
                    found++;
                }
                catch { }
            }
            if (found == 0) return new { found = 0 };
            return new { found, zoom = AgentView.ZoomTo(new Point3d(x0, y0, 0), new Point3d(x1, y1, 0)) };
        }

        public static object Clear()
        {
            int count = 0;
            if (_document == DocumentName())
                foreach (var id in Marked.Values)
                    try { ObjectReader.GetDbEntity(id)?.Highlight(false, Color.Empty); count++; }
                    catch { }
            Marked.Clear();
            _document = null;
            return new { cleared = count };
        }

        // Штатная краткая зелёная подсветка снимает Highlight целиком.
        // Восстановить красный слой после её очистки без изменения DWG.
        public static void Reapply()
        {
            if (_document != DocumentName()) return;
            foreach (var id in Marked.Values)
                try { ObjectReader.GetDbEntity(id)?.Highlight(true, Red); }
                catch { }
        }
    }
}
