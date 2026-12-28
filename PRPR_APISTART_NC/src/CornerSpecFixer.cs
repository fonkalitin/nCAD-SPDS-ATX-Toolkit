// Патч «Угловая спецификация монтажных материалов» + создание нового экземпляра.
// Канон: docs/28_SPDS_MCTABLE_FORMULA_AND_GROUPING.md (SPDS.chm tables_14..19).
// Схлопывание = правило «Группировать» по столбцу-ключу + summ()/count() по группе.
// Здесь: чиним ключ A→codeMat, номера групп 1..6, T-фильтры слотов; пробуем
// выставить grouping через reflection (SDK без явного GroupRule API).
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using Multicad;
using Multicad.DatabaseServices;

namespace SpdsApiNc
{
    internal static class CornerSpecFixer
    {
        public const string CornerName = "Угловая спецификация монтажных материалов (ver. 6)";
        public const long CornerMcsuid = 5263430860543857250L;

        public static Dictionary<string, object> FixExisting(long tableHandle, bool byCodeMat)
        {
            var id = ObjectReader.FromHandle(tableHandle);
            var tbl = id.GetObject();
            if (tbl == null) throw new InvalidOperationException("нет объекта " + tableHandle);
            return Apply(tbl, byCodeMat, created: false, handle: tableHandle);
        }

        public static Dictionary<string, object> FixByName(bool byCodeMat)
        {
            long hid = FindCornerHandle();
            if (hid == 0) throw new InvalidOperationException("угловая спецификация монтажных материалов не найдена");
            return FixExisting(hid, byCodeMat);
        }

        public static long FindCornerHandle()
        {
            var found = ObjectReader.FindObjects(null, "table");
            if (!(found.TryGetValue("objects", out var objs) && objs is System.Collections.IEnumerable en))
                return 0;
            foreach (var o in en)
            {
                if (!(o is Dictionary<string, object> d)) continue;
                long hid = 0;
                if (d.TryGetValue("id", out var idv)) long.TryParse(Convert.ToString(idv), out hid);
                if (hid == 0) continue;
                var full = ObjectReader.GetObject(hid, true);
                string name = PropName(full);
                if (name != null && name.IndexOf("Угловая спецификация монтажных", StringComparison.OrdinalIgnoreCase) >= 0)
                    return hid;
            }
            return 0;
        }

        /// <summary>Новый экземпляр из БД + патч. Старую таблицу не трогает.</summary>
        public static Dictionary<string, object> CreateNew(bool byCodeMat, double? placeX, double? placeY, long mcsuid = 0)
        {
            if (mcsuid == 0) mcsuid = CornerMcsuid;
            Type tTable = FindMcTableType();
            if (tTable == null) throw new InvalidOperationException("тип McTable не найден");
            object tbl = Activator.CreateInstance(tTable);
            var load = tTable.GetMethod("LoadFromBase", new[] { typeof(long) })
                        ?? tTable.GetMethod("LoadFromBase", new[] { typeof(string) });
            if (load == null) throw new InvalidOperationException("LoadFromBase не найден");
            if (load.GetParameters()[0].ParameterType == typeof(long))
                load.Invoke(tbl, new object[] { mcsuid });
            else
                load.Invoke(tbl, new object[] { mcsuid.ToString("X") });

            // Без интерактива: AddToCurrentDocument / PlaceObject(point)
            bool placed = TryAddToDocument(tbl);
            if (!placed) placed = TryPlaceAt(tbl, placeX ?? 0, placeY ?? 0);
            if (!placed)
            {
                var place = tTable.GetMethod("PlaceObject", Type.EmptyTypes);
                if (place != null) place.Invoke(tbl, null);
            }

            if (placeX.HasValue && placeY.HasValue)
                TryMove(tbl, placeX.Value, placeY.Value);

            TrySetProp(tbl, "Name", CornerName + " · FIX");
            long handle = 0;
            try
            {
                var idProp = tbl.GetType().GetProperty("ID")?.GetValue(tbl);
                if (idProp is McObjectId mid) handle = ObjectReader.Handle(mid);
            }
            catch { }

            var res = Apply(tbl, byCodeMat, created: true, handle: handle);
            res["newHandle"] = handle;
            res["name"] = CornerName + " · FIX";
            res["placed"] = placed;
            return res;
        }

        private static Dictionary<string, object> Apply(object tbl, bool byCodeMat, bool created, long handle)
        {
            var log = new List<string>();
            int patched = 0;

            string[] groupNames = {
                "Лотки шириной 50 мм",
                "Лотки шириной 100 мм",
                "Несущие конструкции",
                "Метизы",
                "Лакокрасочные материалы",
                "Прочее"
            };
            for (int g = 1; g <= 6; g++)
            {
                if (TrySetObjectProp(tbl, "MaterialGroupNumber" + g, g.ToString()))
                { patched++; log.Add("prop MaterialGroupNumber" + g + "=" + g); }
                if (TrySetObjectProp(tbl, "MaterialGroupName" + g, groupNames[g - 1]))
                { patched++; log.Add("prop MaterialGroupName" + g); }
            }

            // M4..R4 имена, M5..R5 номера (0-based rows 3/4, cols 12..17)
            int[] numCols = { 12, 13, 14, 15, 16, 17 };
            for (int i = 0; i < 6; i++)
            {
                if (SetText(tbl, 3, numCols[i], groupNames[i])) { patched++; }
                if (SetText(tbl, 4, numCols[i], (i + 1).ToString()))
                { patched++; log.Add("cell " + Col(numCols[i]) + "5=" + (i + 1)); }
            }

            // ReportSource: header rows 6,8,10,12,14 → slots 1..5; name cells M4..Q4
            var headerFilters = new (int row, int slot, string nameCell)[]
            {
                (6, 1, "M4"),
                (8, 2, "N4"),
                (10, 3, "O4"),
                (12, 4, "P4"),
                (14, 5, "Q4"),
            };
            foreach (var (row, slot, nameCell) in headerFilters)
            {
                // Эталонный паттерн вер.6, но с правильным D{row} и groupMat{slot}
                // (в живом DWG T9+ ошибочно ссылались на D7/groupMat1).
                int excelRow = row + 1;
                string f = "=iff(D" + excelRow + " != " + nameCell
                    + " && D" + excelRow + " != Object.groupMat" + slot
                    + ";setheight(0); setheight(8))";
                if (SetFormula(tbl, row, 19, f))
                { patched++; log.Add("T" + excelRow + " filter slot" + slot); }

                if (SetFormula(tbl, row, 3, "=Object.groupMat" + slot)) { patched++; }
                if (SetFormula(tbl, row, 8, "=Object.groupMat" + slot)) { patched++; }
            }

            // ReportData-зона заголовков (слоты сбиты на groupMat2 в снимке)
            var dataHeaderFilters = new (int row, int slot, string nameCell)[]
            {
                (16, 2, "N4"),
                (17, 3, "O4"),
                (18, 4, "P4"),
                (19, 5, "Q4"),
                (24, 1, "M4"),
            };
            foreach (var (row, slot, nameCell) in dataHeaderFilters)
            {
                int excelRow = row + 1;
                string f = "=iff(D" + excelRow + " != " + nameCell
                    + " && D" + excelRow + " != Object.groupMat" + slot
                    + ";setheight(0); setheight(8))";
                if (SetFormula(tbl, row, 19, f))
                { patched++; log.Add("T" + excelRow + " data-header slot" + slot); }
                if (SetFormula(tbl, row, 8, "=Object.groupMat" + slot)) { patched++; }
                if (SetFormula(tbl, row, 3, "=Object.groupMat" + slot)) { patched++; }
            }

            // Detail: ReportSource 7,9,11,13,15 + ReportData 20..23,25
            var detailRows = new (int row, int slot)[]
            {
                (7, 1), (9, 2), (11, 3), (13, 4), (15, 5),
                (20, 2), (21, 3), (22, 4), (23, 5), (25, 1),
            };
            foreach (var (row, slot) in detailRows)
            {
                // Колонки (канон после 2026-11-30):
                //  A Поз.        = Prefix+"."+MaterialPos  (вид; после renumber совпадает у одного SKU)
                //  B Индекс      = MaterialPos             (число — сортировка и ручная правка)
                //  C Обозначение = codeMat                 (ключ группировки отчёта)
                //  D Наименование / E Кол.
                // byCodeMat=false: A=MatPos как раньше (без разделения индекса).
                if (byCodeMat)
                {
                    string posShow = "=iff(Object.MaterialPos" + slot + " == \"\"; \"\"; Object.MaterialPos" + slot
                        + "Prefix + \".\" + (iff(Object.MaterialPos" + slot + " == 10; \"1O\"; Object.MaterialPos" + slot + ")))";
                    if (SetFormula(tbl, row, 0, posShow))
                    { patched++; log.Add("A" + (row + 1) + "=Prefix.Pos"); }
                    if (SetFormula(tbl, row, 1, "=Object.MaterialPos" + slot))
                    { patched++; log.Add("B" + (row + 1) + "=MaterialPos"); }
                }
                else
                {
                    if (SetFormula(tbl, row, 0, "=Object.MatPos" + slot)) { patched++; }
                    if (SetFormula(tbl, row, 1, "=Object.MaterialPos" + slot)) { patched++; }
                }

                if (SetFormula(tbl, row, 2, "=Object.codeMat" + slot)) { patched++; }
                if (SetFormula(tbl, row, 3, "=Object.Material" + slot)) { patched++; }

                string qty = slot == 1
                    ? "=Iff(Object.Material1 == \"\"; \"\"; iff( Object.expertMode ; summ(Object.MaterialQt1) ; summ(Object.MaterialQt1_Place) ) + \" \" + Object.MaterialUnit1)"
                    : "=Iff(Object.Material" + slot + " == \"\"; \"\"; summ(Object.MaterialQt" + slot + ") + \" \" + Object.MaterialUnit" + slot + ")";
                if (SetFormula(tbl, row, 4, qty))
                { patched++; log.Add("E" + (row + 1) + " summ slot" + slot); }

                // пустая полка — спрятать строку
                string hide = "=iff(Object.Material" + slot + " == \"\"; setheight(0); setheight($J$5))";
                // S col = 18 on source rows often; keep if already has setheight elsewhere
                if (row <= 15)
                {
                    if (SetFormula(tbl, row, 18, hide)) { patched++; }
                }
            }

            var groupProbe = TryConfigureGrouping(tbl, byCodeMat, log);

            TryCall(tbl, "Update");
            TryCall(tbl, "UpdateReport");
            TryCall(tbl, "Recalc");
            TryCall(tbl, "OnUpdate");
            TryCall(tbl, "Rebuild");
            TryCall(tbl, "RebuildReport");
            TryRegroup(tbl, log);

            try
            {
                var dbe = tbl.GetType().GetProperty("DbEntity")?.GetValue(tbl);
                dbe?.GetType().GetMethod("Update")?.Invoke(dbe, null);
            }
            catch { }

            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["created"] = created,
                ["handle"] = handle,
                ["byCodeMat"] = byCodeMat,
                ["patched"] = patched,
                ["grouping"] = groupProbe,
                ["log"] = log,
            };
        }

        /// <summary>
        /// Ищем API правил группировки. CHM: диалог «Группировка и объединение» —
        /// группировать по столбцу A (codeMat) или C.
        /// </summary>
        private static Dictionary<string, object> TryConfigureGrouping(object tbl, bool byCodeMat, List<string> log)
        {
            var info = new Dictionary<string, object>();
            var found = new List<string>();
            try
            {
                var t = tbl.GetType();
                foreach (var m in t.GetMethods(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance))
                {
                    string n = m.Name;
                    if (n.IndexOf("Group", StringComparison.OrdinalIgnoreCase) < 0
                        && n.IndexOf("Sort", StringComparison.OrdinalIgnoreCase) < 0
                        && n.IndexOf("Merge", StringComparison.OrdinalIgnoreCase) < 0
                        && n.IndexOf("Rule", StringComparison.OrdinalIgnoreCase) < 0)
                        continue;
                    found.Add(m.Name + "(" + m.GetParameters().Length + ")");
                }
                foreach (var p in t.GetProperties(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance))
                {
                    if (p.Name.IndexOf("Group", StringComparison.OrdinalIgnoreCase) >= 0
                        || p.Name.IndexOf("Sort", StringComparison.OrdinalIgnoreCase) >= 0)
                        found.Add("prop:" + p.Name);
                }
                info["members"] = found;

                // Частый путь: свойство/метод на Row ReportSource
                TryInvokeName(tbl, "SetGroupColumn", new object[] { 0 });
                TryInvokeName(tbl, "SetGroupingColumn", new object[] { byCodeMat ? 0 : 0 });
                TryInvokeName(tbl, "GroupByColumn", new object[] { 0 });

                // ObjectProperties-строка с правилами, если есть
                foreach (var key in new[] { "GroupRules", "Grouping", "SortGrouping", "ReportGrouping", "group_rules" })
                {
                    if (TrySetObjectProp(tbl, key, byCodeMat ? "group:A;sort:A" : "group:A;sort:A"))
                    { log.Add("prop " + key); info["wroteProp"] = key; }
                }
            }
            catch (Exception ex) { info["error"] = ex.Message; }
            return info;
        }

        private static void TryRegroup(object tbl, List<string> log)
        {
            try
            {
                foreach (var m in tbl.GetType().GetMethods())
                {
                    if (m.Name != "Regroup") continue;
                    var ps = m.GetParameters();
                    if (ps.Length == 0) { m.Invoke(tbl, null); log.Add("Regroup()"); return; }
                }
            }
            catch (Exception ex) { log.Add("Regroup: " + ex.Message); }
        }

        private static bool TryAddToDocument(object tbl)
        {
            try
            {
                var dbe = tbl.GetType().GetProperty("DbEntity")?.GetValue(tbl);
                if (dbe == null) return false;
                var add = dbe.GetType().GetMethod("AddToCurrentDocument", Type.EmptyTypes);
                if (add == null) return false;
                add.Invoke(dbe, null);
                return true;
            }
            catch { return false; }
        }

        private static bool TryPlaceAt(object tbl, double x, double y)
        {
            try
            {
                foreach (var m in tbl.GetType().GetMethods())
                {
                    if (m.Name != "PlaceObject") continue;
                    var ps = m.GetParameters();
                    if (ps.Length == 1 && ps[0].ParameterType.Name.Contains("Point"))
                    {
                        object pt = Activator.CreateInstance(ps[0].ParameterType, x, y, 0.0);
                        m.Invoke(tbl, new[] { pt });
                        return true;
                    }
                }
            }
            catch { }
            return false;
        }

        private static void TryMove(object tbl, double x, double y)
        {
            try
            {
                var dbe = tbl.GetType().GetProperty("DbEntity")?.GetValue(tbl);
                var origin = dbe?.GetType().GetProperty("Origin") ?? tbl.GetType().GetProperty("Origin");
                if (origin != null && origin.PropertyType.Name.Contains("Point"))
                {
                    object pt = Activator.CreateInstance(origin.PropertyType, x, y, 0.0);
                    origin.SetValue(dbe ?? tbl, pt);
                }
            }
            catch { }
        }

        private static string PropName(Dictionary<string, object> full)
        {
            if (full != null && full.TryGetValue("properties", out var props) && props is System.Collections.IEnumerable en)
            {
                foreach (var it in en)
                {
                    if (it is Dictionary<string, object> d
                        && string.Equals(Convert.ToString(GetDict(d, "name")), "Name", StringComparison.OrdinalIgnoreCase))
                        return Convert.ToString(GetDict(d, "value"));
                }
            }
            return null;
        }

        private static object GetDict(Dictionary<string, object> d, string key)
        {
            return d.TryGetValue(key, out var v) ? v : null;
        }

        private static bool SetFormula(object tbl, int r, int c, string formula)
        {
            // 1) SetCellFormula(r,c,s)
            try
            {
                var m = tbl.GetType().GetMethod("SetCellFormula", new[] { typeof(int), typeof(int), typeof(string) });
                if (m != null) { m.Invoke(tbl, new object[] { r, c, formula }); return true; }
            }
            catch { }
            // 2) Cell.ValueFormula
            try
            {
                var cell = TryCall(tbl, "Cell", r, c) ?? TryCall(tbl, "GetCell", r, c);
                if (cell != null)
                {
                    var p = cell.GetType().GetProperty("ValueFormula") ?? cell.GetType().GetProperty("Formula");
                    if (p != null && p.CanWrite) { p.SetValue(cell, formula); return true; }
                    var set = cell.GetType().GetMethod("SetFormula") ?? cell.GetType().GetMethod("SetValueFormula");
                    if (set != null) { set.Invoke(cell, new object[] { formula }); return true; }
                }
            }
            catch { }
            // 3) any SetCellFormula
            try
            {
                foreach (var m in tbl.GetType().GetMethods())
                {
                    if (m.Name != "SetCellFormula") continue;
                    var ps = m.GetParameters();
                    if (ps.Length >= 3 && ps[2].ParameterType == typeof(string))
                    { m.Invoke(tbl, new object[] { r, c, formula }); return true; }
                }
            }
            catch { }
            return false;
        }

        private static bool SetText(object tbl, int r, int c, string text)
        {
            try
            {
                var m = tbl.GetType().GetMethod("SetCellText", new[] { typeof(int), typeof(int), typeof(string) });
                if (m != null) { m.Invoke(tbl, new object[] { r, c, text }); return true; }
            }
            catch { }
            try
            {
                var cell = TryCall(tbl, "Cell", r, c) ?? TryCall(tbl, "GetCell", r, c);
                if (cell != null)
                {
                    var p = cell.GetType().GetProperty("Text") ?? cell.GetType().GetProperty("Value");
                    if (p != null && p.CanWrite) { p.SetValue(cell, text); return true; }
                }
            }
            catch { }
            return false;
        }

        private static bool TrySetObjectProp(object tbl, string name, string value)
        {
            try
            {
                var dbe = tbl.GetType().GetProperty("DbEntity")?.GetValue(tbl);
                if (dbe == null) return false;
                var bag = dbe.GetType().GetProperty("ObjectProperties")?.GetValue(dbe);
                if (bag == null) return false;
                var set = bag.GetType().GetMethod("SetValue", new[] { typeof(string), typeof(object) });
                if (set != null) { set.Invoke(bag, new object[] { name, value }); return true; }
                var item = bag.GetType().GetProperty("Item", new[] { typeof(string) });
                if (item != null)
                {
                    var prop = item.GetValue(bag, new object[] { name });
                    if (prop != null)
                    {
                        var vp = prop.GetType().GetProperty("Value");
                        if (vp != null && vp.CanWrite) { vp.SetValue(prop, value); return true; }
                    }
                }
                // indexer bag[name] = value
                try
                {
                    var setter = bag.GetType().GetMethod("set_Item", new[] { typeof(string), typeof(object) });
                    if (setter != null) { setter.Invoke(bag, new object[] { name, value }); return true; }
                }
                catch { }
            }
            catch { }
            return false;
        }

        private static void TrySetProp(object o, string name, object value)
        {
            try { o.GetType().GetProperty(name)?.SetValue(o, value); } catch { }
        }

        /// <summary>
        /// PoC: patch the native report table for ATX CornerMatLine. The table is the
        /// registry: it groups by GroupName, Index gives the within-group number, and
        /// ctlSetValue writes it back to Object.Index. No C#/MultiCAD registry.
        /// </summary>
        public static Dictionary<string, object> PatchCalloutIndex(long tableHandle)
        {
            var id = ObjectReader.FromHandle(tableHandle);
            var tbl = id.GetObject();
            if (tbl == null) throw new InvalidOperationException("нет таблицы " + tableHandle);
            var log = new List<string>();
            int patched = 0;
            int[] detailRows = { 7, 9, 11, 13, 15 };
            foreach (int row in detailRows)
            {
                int xr = row + 1;
                if (SetFormula(tbl, row, 0, "=iff(Object.Name == \"\"; \"\"; Object.Prefix + \".\" + Index)")) { patched++; log.Add("A" + xr); }
                if (SetFormula(tbl, row, 1, "=Index")) { patched++; log.Add("B" + xr); }
                if (SetFormula(tbl, row, 2, "=Object.CodeMat")) { patched++; log.Add("C" + xr); }
                if (SetFormula(tbl, row, 3, "=Object.Name")) { patched++; log.Add("D" + xr); }
                if (SetFormula(tbl, row, 4, "=iff(Object.Name == \"\"; \"\"; Object.Qty + \" \" + Object.Unit)")) { patched++; log.Add("E" + xr); }
                if (SetFormula(tbl, row, 18, "=iff(Object.Name == \"\"; setheight(0); setheight($J$5))")) { patched++; log.Add("S" + xr); }
                if (SetFormula(tbl, row, 17, "=ctlSetValue(B" + xr + "; Object.Index)")) { patched++; log.Add("R" + xr + "=Index->Object.Index"); }
            }
            TryCall(tbl, "Update");
            TryCall(tbl, "UpdateReport");
            TryCall(tbl, "Recalc");
            TryCall(tbl, "Rebuild");
            try
            {
                var dbe = tbl.GetType().GetProperty("DbEntity")?.GetValue(tbl);
                dbe?.GetType().GetMethod("Update")?.Invoke(dbe, null);
            }
            catch { }
            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = tableHandle,
                ["patched"] = patched,
                ["log"] = log,
            };
        }

        /// <summary>Persist the patched table as a user template in the SPDS element DB.</summary>
        public static Dictionary<string, object> SaveAsTemplate(long tableHandle, string templateName = null)
        {
            var id = ObjectReader.FromHandle(tableHandle);
            var ent = id.GetObject();
            if (ent == null) throw new InvalidOperationException("нет таблицы " + tableHandle);
            string name = string.IsNullOrWhiteSpace(templateName) ? "ATX CornerMatLine index PoC" : templateName.Trim();
            Multicad.Architecture.NativeMethods.McSaveObjectAsTemplate(
                (Multicad.DatabaseServices.McEntity)ent, name);
            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = tableHandle,
                ["templateName"] = name,
            };
        }

        /// <summary>Read-only probe: find the report filter/class API on a native table.</summary>
        public static Dictionary<string, object> ProbeTable(long tableHandle)
        {
            var id = ObjectReader.FromHandle(tableHandle);
            var tbl = id.GetObject();
            if (tbl == null) throw new InvalidOperationException("нет таблицы " + tableHandle);
            var t = tbl.GetType();
            var keys = new[] { "Filter", "Class", "Query", "Source", "Report", "Group" };
            bool Hit(string n) => keys.Any(k => n.IndexOf(k, StringComparison.OrdinalIgnoreCase) >= 0);
            var tableProps = t.GetProperties(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)
                .Select(p => p.Name).Where(Hit).Distinct().ToList();
            var tableMethods = t.GetMethods(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)
                .Select(m => m.Name).Where(Hit).Distinct().ToList();
            object first = null;
            var rowsObj = TryGet(tbl, "Rows") as System.Collections.IEnumerable;
            if (rowsObj != null)
                foreach (var r in rowsObj) { first = r; break; }
            var rowProps = first == null
                ? new List<string>()
                : first.GetType().GetProperties(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)
                    .Select(p => p.Name).Where(Hit).Distinct().ToList();
            var rowMethods = first == null
                ? new List<string>()
                : first.GetType().GetMethods(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)
                    .Select(m => m.Name).Where(Hit).Distinct().ToList();
            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = tableHandle,
                ["tableType"] = t.FullName,
                ["rowsType"] = rowsObj?.GetType().FullName,
                ["rowType"] = first?.GetType().FullName,
                ["tableProps"] = tableProps,
                ["tableMethods"] = tableMethods,
                ["rowProps"] = rowProps,
                ["rowMethods"] = rowMethods,
            };
        }

        private static object TryGet(object o, string name)
        {
            try
            {
                return o?.GetType().GetProperty(name,
                    BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)?.GetValue(o);
            }
            catch { return null; }
        }

        private static void TryCall(object o, string method)
        {
            try { o.GetType().GetMethod(method, Type.EmptyTypes)?.Invoke(o, null); } catch { }
        }

        private static object TryCall(object o, string method, params object[] args)
        {
            try
            {
                foreach (var m in o.GetType().GetMethods())
                {
                    if (m.Name != method) continue;
                    var ps = m.GetParameters();
                    if (ps.Length != args.Length) continue;
                    return m.Invoke(o, args);
                }
            }
            catch { }
            return null;
        }

        private static void TryInvokeName(object o, string method, object[] args)
        {
            try
            {
                foreach (var m in o.GetType().GetMethods(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance))
                {
                    if (m.Name != method) continue;
                    if (m.GetParameters().Length != args.Length) continue;
                    m.Invoke(o, args);
                }
            }
            catch { }
        }

        private static Type FindMcTableType()
        {
            foreach (var asm in AppDomain.CurrentDomain.GetAssemblies())
            {
                try
                {
                    var t = asm.GetType("Multicad.Symbols.Tables.McTable", false);
                    if (t != null) return t;
                }
                catch { }
            }
            return null;
        }

        private static string Col(int index)
        {
            int n = index;
            var chars = new Stack<char>();
            do { chars.Push((char)('A' + (n % 26))); n = n / 26 - 1; } while (n >= 0);
            return new string(chars.ToArray());
        }
    }
}
