// Создание объектов СПДС вместо примитивов: таблица McTable с наполнением и форматка McFormat.
// Пишет только в активный документ и только если его путь совпадает с documentPath запроса.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using Multicad;
using Multicad.DatabaseServices;
using Multicad.Geometry;
using Multicad.Symbols;
using Multicad.Symbols.Tables;

namespace SpdsApiNc
{
    internal static class SpdsAuthoring
    {
        public static void RequireDocument(string documentPath)
        {
            if (string.IsNullOrWhiteSpace(documentPath)) throw new InvalidOperationException("documentPath required");
            var doc = HostMgd.ApplicationServices.Application.DocumentManager?.MdiActiveDocument;
            string active = doc?.Name;
            if (string.IsNullOrEmpty(active)
                || !string.Equals(Path.GetFullPath(active), Path.GetFullPath(documentPath), StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("active document is '" + (active ?? "(none)") + "', not '" + documentPath + "'");
        }

        // ------------------------------------------------------------- таблица
        /// <summary>
        /// POST /api/tableCreate. (x, y) — левый верхний угол таблицы. columns/rows — ширины и высоты в мм,
        /// cells — строки текста по строкам, merges — [top, left, bottom, right].
        /// </summary>
        public static Dictionary<string, object> TableCreate(Dictionary<string, object> req)
        {
            RequireDocument(Json.Str(req, "documentPath"));
            var widths = Numbers(req, "columns");
            var heights = Numbers(req, "rows");
            if (widths.Count == 0 || heights.Count == 0) throw new InvalidOperationException("columns and rows required");
            int nRows = heights.Count, nCols = widths.Count;
            var log = new List<string>();

            var table = new McTable();
            table.InsertRow(0, nRows);
            table.InsertCol(0, nCols);
            if (table.GetRowCountAbs() != nRows || table.GetColCount() != nCols)
                throw new InvalidOperationException($"table is {table.GetRowCountAbs()}x{table.GetColCount()}, expected {nRows}x{nCols}");

            for (int c = 0; c < nCols; c++) table.SetColumnWidth(c, widths[c]);
            for (int r = 0; r < nRows; r++) table.SetRowHeight(r, heights[r]);

            double textHeight = Json.Dbl(req, "textHeight", 2.5);
            string textStyle = Json.Str(req, "textStyle");
            double textScale = Json.Dbl(req, "textScale", 0);
            var columnAlign = Strings(req, "columnAlign");
            var vAlign = ParseV(Json.Str(req, "verticalAlign", "center"));
            bool wrap = Json.Bool(req, "wrap", true);
            for (int r = 0; r < nRows; r++)
                for (int c = 0; c < nCols; c++)
                {
                    table.SetCellTextHeight(textHeight, r, c);
                    if (!string.IsNullOrEmpty(textStyle)) table.SetCellTextStyle(textStyle, r, c);
                    if (textScale > 0) table.SetCellTextScale(textScale, r, c);
                    table.SetCellHorizAlign(ParseH(c < columnAlign.Count ? columnAlign[c] : "center"), r, c);
                    table.SetCellVertAlign(vAlign, r, c);
                    if (wrap) table.SetCellHorzFit(HorizontalFitsEnum.Wrap, r, c);
                }

            foreach (var m in Arrays(req, "merges"))
            {
                if (m.Count != 4) throw new InvalidOperationException("merge must be [top, left, bottom, right]");
                var range = new McTable.RectRange { Top = ToInt(m[0]), Left = ToInt(m[1]), Bottom = ToInt(m[2]), Right = ToInt(m[3]) };
                if (!table.Merge(range)) log.Add($"merge failed {range.Top},{range.Left},{range.Bottom},{range.Right}");
            }

            int filled = 0;
            var cells = Arrays(req, "cells");
            for (int r = 0; r < Math.Min(cells.Count, nRows); r++)
                for (int c = 0; c < Math.Min(cells[r].Count, nCols); c++)
                {
                    string text = Convert.ToString(cells[r][c], CultureInfo.InvariantCulture);
                    if (string.IsNullOrEmpty(text)) continue;
                    if (table.SetCellText(r, c, text)) filled++;
                    else log.Add($"text failed {r},{c}");
                }

            foreach (var s in Objects(req, "cellStyle"))
            {
                int r = (int)Json.Long(s, "row"), c = (int)Json.Long(s, "col");
                if (Json.Has(s, "h")) table.SetCellHorizAlign(ParseH(Json.Str(s, "h")), r, c);
                if (Json.Has(s, "v")) table.SetCellVertAlign(ParseV(Json.Str(s, "v")), r, c);
                if (Json.Has(s, "textHeight")) table.SetCellTextHeight(Json.Dbl(s, "textHeight"), r, c);
                if (Json.Has(s, "angle")) table.SetCellTextAngle(Json.Dbl(s, "angle"), r, c);
            }

            if (!table.DbEntity.AddToCurrentDocument()) throw new InvalidOperationException("AddToCurrentDocument failed");
            string layer = Json.Str(req, "layer");
            if (!string.IsNullOrEmpty(layer))
            {
                try { table.DbEntity.Layer = layer; } catch (Exception ex) { log.Add("layer: " + ex.Message); }
            }
            string title = Json.Str(req, "title");
            // Канон СВП: отдельная подпись McTable.Title не ставится, заголовок — ячейка таблицы.
            if (!string.IsNullOrEmpty(title) && !string.Equals(title, "Перечень элементов", StringComparison.Ordinal))
                table.Title = title;

            MoveTopLeft(table.DbEntity, Json.Dbl(req, "x"), Json.Dbl(req, "y"));
            table.DbEntity.Update();
            // Границы после Update: иначе nanoCAD возвращает рамку строки заголовка.
            ApplyBorders(table, req, nRows, nCols);
            foreach (var s in Objects(req, "cellStyle"))
            {
                int r = (int)Json.Long(s, "row"), c = (int)Json.Long(s, "col");
                if (Json.Has(s, "h")) table.SetCellHorizAlign(ParseH(Json.Str(s, "h")), r, c);
            }
            table.OnUpdate();
            table.DbEntity.Update();

            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = ObjectReader.Handle(table.ID),
                ["rows"] = table.GetRowCountAbs(),
                ["cols"] = table.GetColCount(),
                ["filled"] = filled,
                ["bounds"] = BoundsOf(table.DbEntity),
                ["log"] = log,
            };
        }

        /// <summary>POST /api/tableCellsSet {documentPath, id, cells:[{row,col,text}]} — наполнение строк существующей таблицы.</summary>
        public static Dictionary<string, object> TableCellsSet(Dictionary<string, object> req)
        {
            RequireDocument(Json.Str(req, "documentPath"));
            long handle = Json.Long(req, "id");
            var table = ObjectReader.FromHandle(handle).GetObject() as McTable
                ?? throw new InvalidOperationException("object " + handle + " is not McTable");
            var failed = new List<object>();
            int done = 0;
            foreach (var s in Objects(req, "cells"))
            {
                int r = (int)Json.Long(s, "row"), c = (int)Json.Long(s, "col");
                if (table.SetCellText(r, c, Json.Str(s, "text", ""))) done++;
                else failed.Add(new Dictionary<string, object> { ["row"] = r, ["col"] = c });
            }
            table.OnUpdate();
            table.DbEntity.Update();
            return new Dictionary<string, object> { ["ok"] = failed.Count == 0, ["handle"] = handle, ["set"] = done, ["failed"] = failed };
        }

        private static void ApplyBorders(McTable table, Dictionary<string, object> req, int nRows, int nCols)
        {
            var borders = Json.Has(req, "borders") ? req["borders"] as Dictionary<string, object> : null;
            int inner = (int)Json.Long(borders, "inner", 25);
            int outer = (int)Json.Long(borders, "outer", 50);
            int vertical = (int)Json.Long(borders, "vertical", inner);
            for (int r = 0; r < nRows; r++)
                for (int c = 0; c < nCols; c++)
                {
                    table.SetCellBorderAbs(BorderTypesEnum.All, r, c, inner);
                    table.SetCellBorderAbs(BorderTypesEnum.Left, r, c, vertical);
                    table.SetCellBorderAbs(BorderTypesEnum.Right, r, c, vertical);
                    if (r == 0) table.SetCellBorderAbs(BorderTypesEnum.Top, r, c, outer);
                    if (r == nRows - 1) table.SetCellBorderAbs(BorderTypesEnum.Bottom, r, c, outer);
                    if (c == 0) table.SetCellBorderAbs(BorderTypesEnum.Left, r, c, outer);
                    if (c == nCols - 1) table.SetCellBorderAbs(BorderTypesEnum.Right, r, c, outer);
                }
            foreach (var b in Objects(req, "rowBorders"))
            {
                int r = (int)Json.Long(b, "row");
                var side = (BorderTypesEnum)Enum.Parse(typeof(BorderTypesEnum), Json.Str(b, "side", "Bottom"), true);
                int weight = (int)Json.Long(b, "weight", outer);
                for (int c = 0; c < nCols; c++) table.SetCellBorderAbs(side, r, c, weight);
            }
        }

        // ------------------------------------------------------------- форматка
        /// <summary>СПДС «Чертёж изделия СПДС» и штамп «Основная надпись СПДС(мтекст)» из БД элементов.</summary>
        private const string DefaultFormatTemplate = "5214962222804069248";
        private const string DefaultStampTemplate = "5071822328570880162";

        private static readonly Dictionary<string, string[]> FieldAliases = new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase)
        {
            ["Designation"] = new[] { "Designation", "Обозначение" },
            ["Обозначение"] = new[] { "Designation", "Обозначение" },
            ["DrawingName1"] = new[] { "DrawingName1", "Наименование объекта" },
            ["Наименование объекта"] = new[] { "DrawingName1", "Наименование объекта" },
            ["Drawing type"] = new[] { "Drawing type", "Наименование документа" },
            ["Наименование документа"] = new[] { "Drawing type", "Наименование документа" },
            ["Stage"] = new[] { "Stage", "Стадия" },
            ["Стадия"] = new[] { "Stage", "Стадия" },
            ["Enterprise"] = new[] { "Enterprise", "Организация" },
            ["Организация"] = new[] { "Enterprise", "Организация" },
        };

        private static bool StampReady(HashSet<string> names)
        {
            return names.Contains("Designation") || names.Contains("Обозначение")
                || names.Contains("Drawing type") || names.Contains("Наименование документа");
        }

        private static void TrySetTemplate(McFormat format, string template, List<string> log)
        {
            if (string.IsNullOrWhiteSpace(template)) return;
            try
            {
                format.Template = Convert.ToDouble(template, CultureInfo.InvariantCulture);
                log.Add("Template=" + template + " -> " + format.Template.ToString("G17", CultureInfo.InvariantCulture));
            }
            catch (Exception ex) { log.Add("Template " + template + ": " + ex.Message); }
        }

        private static HashSet<string> PropNames(McFormat format)
        {
            var props = format.DbEntity.ObjectProperties;
            return new HashSet<string>(props.GetNames() ?? new List<string>(), StringComparer.Ordinal);
        }

        private static string ResolveField(HashSet<string> names, string requested)
        {
            if (names.Contains(requested)) return requested;
            string[] aliases;
            if (!FieldAliases.TryGetValue(requested, out aliases)) return null;
            foreach (var alias in aliases)
                if (names.Contains(alias)) return alias;
            return null;
        }

        [DllImport("ole32.dll", CharSet = CharSet.Unicode)]
        private static extern int CLSIDFromProgID(string progId, out Guid clsid);

        [DllImport("oleaut32.dll")]
        private static extern int GetActiveObject(ref Guid rclsid, IntPtr reserved,
            [MarshalAs(UnmanagedType.IUnknown)] out object ppunk);

        private static object ActiveNanoCad()
        {
            Guid clsid;
            int hr = CLSIDFromProgID("nanoCADx64.Application.26.0", out clsid);
            if (hr < 0) throw new InvalidOperationException("CLSIDFromProgID failed: " + hr);
            object app;
            hr = GetActiveObject(ref clsid, IntPtr.Zero, out app);
            if (hr < 0 || app == null) throw new InvalidOperationException("GetActiveObject failed: " + hr);
            return app;
        }

        private static object ComGet(object target, string name)
            => target.GetType().InvokeMember(name, System.Reflection.BindingFlags.GetProperty, null, target, null);

        private static object ComCall(object target, string name, params object[] args)
            => target.GetType().InvokeMember(name, System.Reflection.BindingFlags.InvokeMethod, null, target, args);

        private static object ComItem(object collection, int index)
            => collection.GetType().InvokeMember("Item", System.Reflection.BindingFlags.InvokeMethod, null, collection, new object[] { index });

        private static object FindOpenDocument(object docs, string path)
        {
            int count = Convert.ToInt32(ComGet(docs, "Count"), CultureInfo.InvariantCulture);
            string full = Path.GetFullPath(path);
            for (int i = 0; i < count; i++)
            {
                object doc = ComItem(docs, i);
                string name = Convert.ToString(ComGet(doc, "FullName"));
                if (!string.IsNullOrEmpty(name) && string.Equals(Path.GetFullPath(name), full, StringComparison.OrdinalIgnoreCase))
                    return doc;
            }
            return null;
        }

        private static object FindFormatEntity(object doc)
        {
            object space = ComGet(doc, "ModelSpace");
            int count = Convert.ToInt32(ComGet(space, "Count"), CultureInfo.InvariantCulture);
            for (int i = 0; i < count; i++)
            {
                object ent = ComItem(space, i);
                string kind = Convert.ToString(ComGet(ent, "ObjectName")) ?? "";
                if (kind.IndexOf("Format", StringComparison.OrdinalIgnoreCase) >= 0) return ent;
            }
            return null;
        }

        private static McFormat CopyStampFromDonor(string donorPath, List<string> log)
        {
            object app = ActiveNanoCad();
            object docs = ComGet(app, "Documents");
            object target = ComGet(app, "ActiveDocument");
            object donor = FindOpenDocument(docs, donorPath);
            if (donor == null)
            {
                donor = ComCall(docs, "Open", Path.GetFullPath(donorPath));
                log.Add("donor opened");
            }
            object srcFormat = FindFormatEntity(donor);
            if (srcFormat == null) throw new InvalidOperationException("в доноре нет McFormat: " + donorPath);
            object[] batch = new object[] { srcFormat };
            object copied = ComCall(donor, "CopyObjects", batch, ComGet(target, "ModelSpace"));
            object first = null;
            if (copied is Array arr && arr.Length > 0) first = arr.GetValue(0);
            else if (copied is object[] objs && objs.Length > 0) first = objs[0];
            if (first == null) throw new InvalidOperationException("CopyObjects не вернул форматку");
            string handleHex = Convert.ToString(ComGet(first, "Handle"));
            long handle = Convert.ToInt64(handleHex, 16);
            ComCall(target, "Activate");
            var id = ObjectReader.FromHandle(handle);
            var format = id.GetObject() as McFormat;
            if (format == null) throw new InvalidOperationException("скопированный объект не McFormat, handle " + handleHex);
            log.Add("copied stamp handle " + handleHex);
            return format;
        }

        private static Dictionary<string, object> FinishFormat(McFormat format, Dictionary<string, object> req, List<string> log, string template)
        {
            format.Origin = new Point3d(Json.Dbl(req, "x"), Json.Dbl(req, "y"), 0);
            string layer = Json.Str(req, "layer");
            if (!string.IsNullOrEmpty(layer))
            {
                try { format.DbEntity.Layer = layer; } catch (Exception ex) { log.Add("layer: " + ex.Message); }
            }
            if (Json.Has(req, "name")) format.Name = Json.Str(req, "name");
            if (Json.Has(req, "sheet")) format.Sheet = (int)Json.Long(req, "sheet");
            if (Json.Has(req, "sheetCount")) format.SheetCount = (int)Json.Long(req, "sheetCount");
            format.First = Json.Bool(req, "first", true);
            format.DbEntity.Update();
            var names = PropNames(format);
            var unknown = new List<string>();
            if (Json.Has(req, "fields") && req["fields"] is Dictionary<string, object> fields)
            {
                var props = format.DbEntity.ObjectProperties;
                foreach (var kv in fields)
                {
                    string key = ResolveField(names, kv.Key);
                    if (key == null) { unknown.Add(kv.Key); continue; }
                    try { props[key] = Convert.ToString(kv.Value, CultureInfo.InvariantCulture); }
                    catch (Exception ex) { log.Add(kv.Key + ": " + ex.Message); }
                }
                if (Json.Has(req, "name")) format.Name = Json.Str(req, "name");
                format.DbEntity.Update();
                names = PropNames(format);
            }
            return new Dictionary<string, object>
            {
                ["ok"] = unknown.Count == 0 && StampReady(names),
                ["handle"] = ObjectReader.Handle(format.ID),
                ["format"] = format.Format.ToString(),
                ["width"] = format.Width,
                ["height"] = format.Height,
                ["origin"] = Point(format.Origin),
                ["bounds"] = BoundsOf(format.DbEntity),
                ["fieldNames"] = new List<string>(names),
                ["unknownFields"] = unknown,
                ["stampReady"] = StampReady(names),
                ["template"] = template,
                ["log"] = log,
            };
        }

        /// <summary>
        /// POST /api/formatCreate. (x, y) — левый нижний угол рамки. fields — поля основной надписи
        /// по именам ObjectProperties; имена, которых нет у форматки, возвращаются в unknownFields.
        /// Без шаблона штампа McFormat рисует только рамку: Template задаётся явно или берётся из БД СПДС.
        /// </summary>
        public static Dictionary<string, object> FormatCreate(Dictionary<string, object> req)
        {
            RequireDocument(Json.Str(req, "documentPath"));
            var log = new List<string>();
            string donorPath = Json.Str(req, "donorPath");
            if (!string.IsNullOrWhiteSpace(donorPath))
            {
                var copied = CopyStampFromDonor(donorPath, log);
                return FinishFormat(copied, req, log, "donor");
            }
            var format = new McFormat();
            format.SetStandard((Standarts)Enum.Parse(typeof(Standarts), Json.Str(req, "standard", "SPDS"), true));
            format.Format = (McFormat.FormatSize)Enum.Parse(typeof(McFormat.FormatSize), Json.Str(req, "format", "A2"), true);
            format.Horizontal = Json.Bool(req, "horizontal", true);
            format.Multiplicity = (int)Json.Long(req, "multiplicity", 1);
            format.First = Json.Bool(req, "first", true);
            format.Autonum = Json.Bool(req, "autonum", false);
            if (Json.Has(req, "sheet")) format.Sheet = (int)Json.Long(req, "sheet");
            if (Json.Has(req, "sheetCount")) format.SheetCount = (int)Json.Long(req, "sheetCount");
            if (Json.Has(req, "textStyle")) format.TextStyle = Json.Str(req, "textStyle");
            string template = Json.Str(req, "template");
            if (string.IsNullOrWhiteSpace(template))
                template = string.Equals(Json.Str(req, "standard", "SPDS"), "GOST", StringComparison.OrdinalIgnoreCase)
                    ? DefaultStampTemplate : DefaultFormatTemplate;
            TrySetTemplate(format, template, log);

            if (!format.DbEntity.AddToCurrentDocument()) throw new InvalidOperationException("AddToCurrentDocument failed");
            format.Origin = new Point3d(Json.Dbl(req, "x"), Json.Dbl(req, "y"), 0);
            string layer = Json.Str(req, "layer");
            if (!string.IsNullOrEmpty(layer))
            {
                try { format.DbEntity.Layer = layer; } catch (Exception ex) { log.Add("layer: " + ex.Message); }
            }

            // Обозначение (McFormat.Name) и шаблон штампа применяются после вставки в документ.
            if (Json.Has(req, "name")) format.Name = Json.Str(req, "name");
            TrySetTemplate(format, template, log);
            format.DbEntity.Update();
            var names = PropNames(format);
            if (!StampReady(names))
            {
                TrySetTemplate(format, DefaultStampTemplate, log);
                format.DbEntity.Update();
                names = PropNames(format);
            }
            if (!StampReady(names))
            {
                format.DbEntity.Update();
                names = PropNames(format);
            }

            var unknown = new List<string>();
            if (Json.Has(req, "fields") && req["fields"] is Dictionary<string, object> fields)
            {
                var props = format.DbEntity.ObjectProperties;
                foreach (var kv in fields)
                {
                    string key = ResolveField(names, kv.Key);
                    if (key == null) { unknown.Add(kv.Key); continue; }
                    try { props[key] = Convert.ToString(kv.Value, CultureInfo.InvariantCulture); }
                    catch (Exception ex) { log.Add(kv.Key + ": " + ex.Message); }
                }
                if (Json.Has(req, "name")) format.Name = Json.Str(req, "name");
                format.DbEntity.Update();
                names = PropNames(format);
            }

            return new Dictionary<string, object>
            {
                ["ok"] = unknown.Count == 0 && StampReady(names),
                ["handle"] = ObjectReader.Handle(format.ID),
                ["format"] = format.Format.ToString(),
                ["width"] = format.Width,
                ["height"] = format.Height,
                ["origin"] = Point(format.Origin),
                ["bounds"] = BoundsOf(format.DbEntity),
                ["fieldNames"] = new List<string>(names),
                ["unknownFields"] = unknown,
                ["stampReady"] = StampReady(names),
                ["template"] = template,
                ["log"] = log,
            };
        }

        /// <summary>POST /api/formatFieldsSet — заполнить штамп уже вставленной McFormat и сдвинуть origin.</summary>
        public static Dictionary<string, object> FormatFieldsSet(Dictionary<string, object> req)
        {
            RequireDocument(Json.Str(req, "documentPath"));
            var log = new List<string>();
            long handle = Json.Long(req, "id");
            var id = ObjectReader.FromHandle(handle);
            var format = id.GetObject() as McFormat;
            if (format == null) throw new InvalidOperationException("объект " + handle + " не McFormat");
            return FinishFormat(format, req, log, "existing");
        }

        /// <summary>GET /api/formatNames — допустимые обозначения форматов для McFormat.Name.</summary>
        public static Dictionary<string, object> FormatNames()
            => new Dictionary<string, object> { ["names"] = McFormat.GetAvailableFormatNames() };

        // ------------------------------------------------------------- общее
        private static void MoveTopLeft(McDbEntity entity, double x, double y)
        {
            var box = entity.BoundingBox;
            if (box == null || !box.IsValid) throw new InvalidOperationException("no bounds after AddToCurrentDocument");
            var shift = new Vector3d(x - box.MinPoint.X, y - box.MaxPoint.Y, 0);
            if (shift.Length > 1e-9 && !entity.Transform(Matrix3d.Displacement(shift)))
                throw new InvalidOperationException("Transform failed");
        }

        private static Dictionary<string, object> BoundsOf(McDbEntity entity)
        {
            var box = entity.BoundingBox;
            if (box == null || !box.IsValid) return null;
            return new Dictionary<string, object> { ["min"] = Point(box.MinPoint), ["max"] = Point(box.MaxPoint) };
        }

        private static List<double> Point(Point3d p) => new List<double> { p.X, p.Y };

        private static HorizTextAlign ParseH(string s) =>
            (s ?? "").ToLowerInvariant() switch { "left" => HorizTextAlign.Left, "right" => HorizTextAlign.Right, _ => HorizTextAlign.Center };

        private static VertTextAlign ParseV(string s) =>
            (s ?? "").ToLowerInvariant() switch { "top" => VertTextAlign.Top, "bottom" => VertTextAlign.Bottom, _ => VertTextAlign.Center };

        private static int ToInt(object o) => Convert.ToInt32(o, CultureInfo.InvariantCulture);

        private static List<double> Numbers(Dictionary<string, object> req, string key)
        {
            var list = new List<double>();
            if (req.TryGetValue(key, out var v) && v is IEnumerable en && !(v is string))
                foreach (var x in en) list.Add(Convert.ToDouble(x, CultureInfo.InvariantCulture));
            return list;
        }

        private static List<string> Strings(Dictionary<string, object> req, string key)
        {
            var list = new List<string>();
            if (req.TryGetValue(key, out var v) && v is IEnumerable en && !(v is string))
                foreach (var x in en) list.Add(Convert.ToString(x, CultureInfo.InvariantCulture));
            return list;
        }

        private static List<List<object>> Arrays(Dictionary<string, object> req, string key)
        {
            var list = new List<List<object>>();
            if (req.TryGetValue(key, out var v) && v is IEnumerable en && !(v is string))
                foreach (var x in en)
                    list.Add(x is List<object> row ? row : throw new InvalidOperationException(key + " must be an array of arrays"));
            return list;
        }

        private static List<Dictionary<string, object>> Objects(Dictionary<string, object> req, string key)
        {
            var list = new List<Dictionary<string, object>>();
            if (req.TryGetValue(key, out var v) && v is IEnumerable en && !(v is string))
                foreach (var x in en)
                    list.Add(x as Dictionary<string, object> ?? throw new InvalidOperationException(key + " must be an array of objects"));
            return list;
        }
    }
}
