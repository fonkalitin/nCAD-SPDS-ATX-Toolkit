// Точечная правка/чтение ячеек McTable — чтобы проверять формулы отчёта без пересборки API.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Runtime.Serialization;
using Multicad;
using Multicad.DatabaseServices;

namespace SpdsApiNc
{
    internal static class TableCells
    {
        private static object Table(long handle)
        {
            var o = ObjectReader.FromHandle(handle).GetObject();
            if (o == null) throw new InvalidOperationException("нет таблицы " + handle);
            return o;
        }

        /// <summary>Read-only dump of McSelectionSet serialization, including the SSetData payload.</summary>
        public static Dictionary<string, object> FilterDump(long handle)
        {
            var tbl = Table(handle);
            var result = new List<Dictionary<string, object>>();
            var rows = tbl.GetType().GetProperty("Rows")?.GetValue(tbl) as System.Collections.IEnumerable;
            int index = -1;
            if (rows != null)
            {
                foreach (var row in rows)
                {
                    index++;
                    if (!string.Equals(Convert.ToString(row.GetType().GetProperty("SectionType")?.GetValue(row)),
                        "ReportSource", StringComparison.OrdinalIgnoreCase)) continue;
                    var item = new Dictionary<string, object> { ["row"] = index };
                    try
                    {
                        var filter = row.GetType().GetProperty("Filter")?.GetValue(row);
                        if (filter == null) { item["error"] = "Filter is null"; result.Add(item); continue; }
                        item["area"] = Convert.ToString(filter.GetType().GetProperty("AreaForSearch")?.GetValue(filter));
                        using (var info = new McSerializationInfo(typeof(McSelectionSet), null))
                        {
                            var hr = ((IMcSerializable)filter).OnMcSerialization(info);
                            item["hresult"] = Convert.ToString(hr);
                            var infoProp = info.GetType().GetProperty("Info", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
                            var raw = infoProp?.GetValue(info) as SerializationInfo;
                            var entries = new List<Dictionary<string, object>>();
                            if (raw != null)
                            {
                                foreach (SerializationEntry entry in raw)
                                {
                                    var data = new Dictionary<string, object>
                                    {
                                        ["name"] = entry.Name,
                                        ["type"] = entry.ObjectType?.FullName ?? "null",
                                    };
                                    if (entry.Value is byte[] bytes)
                                    {
                                        data["length"] = bytes.Length;
                                        data["hex"] = BitConverter.ToString(bytes).Replace("-", "");
                                    }
                                    else data["value"] = Convert.ToString(entry.Value);
                                    entries.Add(data);
                                }
                            }
                            item["entries"] = entries;
                        }
                    }
                    catch (Exception ex) { item["error"] = ex.InnerException?.Message ?? ex.Message; }
                    result.Add(item);
                }
            }
            return new Dictionary<string, object> { ["handle"] = handle, ["rows"] = result };
        }

        internal static object Call(object tbl, string name, params object[] args)
        {
            var types = new Type[args.Length];
            for (int i = 0; i < args.Length; i++) types[i] = args[i].GetType();
            var mi = tbl.GetType().GetMethod(name, BindingFlags.Public | BindingFlags.Instance, null, types, null);
            if (mi == null) throw new InvalidOperationException("нет метода " + name);
            return mi.Invoke(tbl, args);
        }

        /// <summary>POST /api/cellValue {id,row,col} — текст/значение/формула ячейки (0-based).</summary>
        public static Dictionary<string, object> Get(long handle, int row, int col)
        {
            var tbl = Table(handle);
            var d = new Dictionary<string, object> { ["handle"] = handle, ["row"] = row, ["col"] = col };
            try { d["text"] = Call(tbl, "GetCellText", row, col); } catch (Exception ex) { d["textErr"] = ex.Message; }
            try { d["value"] = Convert.ToString(Call(tbl, "GetCellValue", row, col)); } catch (Exception ex) { d["valueErr"] = ex.Message; }
            try { d["formula"] = Call(tbl, "GetCellFormula", row, col); } catch (Exception ex) { d["formulaErr"] = ex.Message; }
            return d;
        }

        /// <summary>POST /api/cellFormulaSet {id,row,col,formula} — записать формулу и прочитать результат.</summary>
        public static Dictionary<string, object> Set(long handle, int row, int col, string formula)
        {
            var tbl = Table(handle);
            object ok;
            try { ok = Call(tbl, "SetCellFormula", row, col, formula ?? ""); }
            catch (Exception ex) { return new Dictionary<string, object> { ["ok"] = false, ["err"] = ex.Message }; }
            // Пересчёт отчёта: правка формулы сама по себе дергает rebuild, но подстрахуемся OnUpdate.
            var log = new List<string> { "SetCellFormula=" + ok };
            try { tbl.GetType().GetMethod("OnUpdate", Type.EmptyTypes)?.Invoke(tbl, null); log.Add("OnUpdate"); }
            catch (Exception ex) { log.Add("OnUpdate err: " + ex.Message); }
            var res = Get(handle, row, col);
            res["ok"] = Convert.ToBoolean(ok);
            res["log"] = log;
            return res;
        }

        /// <summary>POST /api/rowHeights {id,max} — высота и скрытость строк (setheight(0) = 0).</summary>
        public static Dictionary<string, object> Heights(long handle, int max)
        {
            var tbl = Table(handle);
            var list = new List<object>();
            int count = 0;
            try { count = Convert.ToInt32(Call(tbl, "GetRowCountAbs")); } catch { }
            for (int i = 0; i < Math.Min(count, Math.Max(1, max)); i++)
            {
                var d = new Dictionary<string, object> { ["row"] = i };
                try { d["h"] = Call(tbl, "GetRowHeight", i); } catch (Exception ex) { d["hErr"] = ex.Message; }
                try { d["hidden"] = Call(tbl, "GetRowHiddenAbs", i); } catch (Exception ex) { d["hiddenErr"] = ex.Message; }
                try { d["section"] = Convert.ToString(Call(tbl, "GetSectionType", i)); } catch { }
                list.Add(d);
            }
            return new Dictionary<string, object> { ["handle"] = handle, ["rowCount"] = count, ["rows"] = list };
        }

        /// <summary>POST /api/rowDelete {id,count,start} — удалить строки шаблона.</summary>
        public static Dictionary<string, object> DeleteRows(long handle, int count, int start)
        {
            var tbl = Table(handle);
            var before = Call(tbl, "GetRowCountAbs");
            // SDK 26: McTable.DeleteRow(row_from, count).
            object ok = Call(tbl, "DeleteRow", start, count);
            try { tbl.GetType().GetMethod("OnUpdate", Type.EmptyTypes)?.Invoke(tbl, null); } catch { }
            return new Dictionary<string, object>
            {
                ["ok"] = Convert.ToBoolean(ok),
                ["before"] = before,
                ["after"] = Call(tbl, "GetRowCountAbs"),
                ["deleted"] = count,
                ["start"] = start,
            };
        }

        /// <summary>POST /api/regen - принудительная регенерация чертежа (триггер пересчёта отчёта).</summary>
        public static Dictionary<string, object> Regen(long handle)
        {
            var tbl = Table(handle);
            var log = new List<string>();
            try { tbl.GetType().GetMethod("OnUpdate", Type.EmptyTypes)?.Invoke(tbl, null); log.Add("table.OnUpdate"); }
            catch (Exception ex) { log.Add("OnUpdate err: " + ex.Message); }
            try
            {
                var dbe = tbl.GetType().GetProperty("DbEntity")?.GetValue(tbl);
                dbe?.GetType().GetMethod("Update", Type.EmptyTypes)?.Invoke(dbe, null);
                log.Add("DbEntity.Update");
            }
            catch (Exception ex) { log.Add("DbEntity.Update err: " + ex.Message); }
            try
            {
                var dm = HostMgd.ApplicationServices.Application.DocumentManager;
                var doc = dm?.MdiActiveDocument;
                var ed = doc?.Editor;
                if (ed != null)
                {
                    var m = ed.GetType().GetMethod("Regen", Type.EmptyTypes);
                    if (m != null) { m.Invoke(ed, null); log.Add("Editor.Regen"); }
                    else log.Add("Editor.Regen: none");
                }
                if (doc != null)
                {
                    var mu = doc.GetType().GetMethod("Update", Type.EmptyTypes);
                    if (mu != null) { mu.Invoke(doc, null); log.Add("doc.Update"); }
                }
            }
            catch (Exception ex) { log.Add("regen err: " + ex.Message); }
            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = handle,
                ["rowCount"] = Call(tbl, "GetRowCountAbs"),
                ["log"] = log,
            };
        }

        /// <summary>
        /// POST /api/invoke {id, method, a?, b?, c?, d?} — вызов безаргументного/типизированного метода
        /// объекта с приведением строковых аргументов. Для разведки API без пересборки.
        /// </summary>
        public static Dictionary<string, object> Invoke(long handle, string method, string a, string b, string c, string d)
        {
            var tbl = Table(handle);
            var argsIn = new[] { a, b, c, d }.Where(x => x != null).ToArray();
            var t = tbl.GetType();
            var log = new List<string>();
            foreach (var mi in t.GetMethods(BindingFlags.Public | BindingFlags.Instance))
            {
                if (!string.Equals(mi.Name, method, StringComparison.OrdinalIgnoreCase)) continue;
                var ps = mi.GetParameters();
                if (ps.Length != argsIn.Length) continue;
                object[] args;
                try { args = ConvertArgs(ps, argsIn); }
                catch (Exception ex) { log.Add("convert err: " + ex.Message); continue; }
                try
                {
                    var r = mi.Invoke(tbl, args);
                    return new Dictionary<string, object>
                    {
                        ["ok"] = true,
                        ["method"] = mi.Name + "(" + string.Join(",", ps.Select(p => p.ParameterType.Name)) + ")",
                        ["result"] = Convert.ToString(r),
                        ["rowCount"] = Call(tbl, "GetRowCountAbs"),
                        ["log"] = log,
                    };
                }
                catch (Exception ex) { log.Add(mi.Name + " threw: " + (ex.InnerException?.Message ?? ex.Message)); }
            }
            return new Dictionary<string, object> { ["ok"] = false, ["err"] = "no matching method", ["log"] = log, ["rowCount"] = Call(tbl, "GetRowCountAbs") };
        }

        private static object[] ConvertArgs(System.Reflection.ParameterInfo[] ps, string[] values)
        {
            var args = new object[ps.Length];
            for (int i = 0; i < ps.Length; i++)
            {
                var pt = ps[i].ParameterType;
                string v = values[i];
                if (pt == typeof(string)) args[i] = v;
                else if (pt == typeof(int)) args[i] = int.Parse(v, System.Globalization.CultureInfo.InvariantCulture);
                else if (pt == typeof(long)) args[i] = long.Parse(v, System.Globalization.CultureInfo.InvariantCulture);
                else if (pt == typeof(double)) args[i] = double.Parse(v.Replace(',', '.'), System.Globalization.CultureInfo.InvariantCulture);
                else if (pt == typeof(bool)) args[i] = bool.Parse(v);
                else if (pt.IsEnum) args[i] = Enum.Parse(pt, v, true);
                else throw new InvalidOperationException("unsupported param type " + pt.Name);
            }
            return args;
        }
        /// <summary>POST /api/saveDrawing {path?} — сохранить активный чертёж (SaveAs/Save).</summary>
        public static Dictionary<string, object> SaveDrawing(string path)
        {
            var log = new List<string>();
            var dm = HostMgd.ApplicationServices.Application.DocumentManager;
            var doc = dm?.MdiActiveDocument;
            if (doc == null) return new Dictionary<string, object> { ["ok"] = false, ["err"] = "нет активного документа" };
            log.Add("doc=" + doc.Name);
            var db = doc.GetType().GetProperty("Database")?.GetValue(doc);
            try
            {
                if (!string.IsNullOrWhiteSpace(path))
                {
                    var m = doc.GetType().GetMethod("SaveAs", new[] { typeof(string) });
                    if (m != null) { m.Invoke(doc, new object[] { path }); log.Add("doc.SaveAs(string)"); }
                    else
                    {
                        var mdb = db?.GetType().GetMethods().FirstOrDefault(x => x.Name == "SaveAs" && x.GetParameters().Length == 2
                            && x.GetParameters()[0].ParameterType == typeof(string));
                        if (mdb != null)
                        {
                            var p1 = mdb.GetParameters()[1];
                            object ver = p1.ParameterType.IsEnum ? Enum.GetValues(p1.ParameterType).GetValue(0) : Activator.CreateInstance(p1.ParameterType);
                            mdb.Invoke(db, new[] { (object)path, ver });
                            log.Add("Database.SaveAs(string, enum)");
                        }
                        else log.Add("SaveAs: метод не найден");
                    }
                }
                else
                {
                    var ms = db?.GetType().GetMethod("Save", Type.EmptyTypes);
                    if (ms != null) { ms.Invoke(db, null); log.Add("Database.Save()"); }
                    else log.Add("Save: метод не найден");
                }
            }
            catch (Exception ex) { log.Add("save err: " + (ex.InnerException?.Message ?? ex.Message)); }
            return new Dictionary<string, object>
            {
                ["ok"] = log.Any(x => x.Contains("SaveAs") || x.Contains("Save()")) && !log.Any(x => x.Contains("err:")),
                ["doc"] = doc.Name,
                ["log"] = log,
            };
        }

        /// <summary>
        /// POST /api/reportPreset {id, ids:[...]} — отчёт собирает ТОЛЬКО указанные объекты.
        /// Канон PROM_PROEKTOR (docs/PATTERNS.md): TryModify → для каждой ReportSource-строки
        /// filter.AreaForSearch = SelectionPreset, filter.SelectionPreset = List&lt;McObjectId&gt;,
        /// затем регенерация (AfterAdd/BeforeAdd + McObjectManager.UpdateAll).
        /// </summary>
        public static Dictionary<string, object> ReportPreset(long handle, IEnumerable<long> ids)
        {
            var tbl = ObjectReader.FromHandle(handle).GetObject();
            if (tbl == null) throw new InvalidOperationException("нет таблицы " + handle);
            var log = new List<string>();
            var list = new List<McObjectId>();
            foreach (long h in ids)
            {
                var id = ObjectReader.FromHandle(h);
                if (!id.IsNull) list.Add(id);
            }
            log.Add("ids=" + list.Count);

            // McEntity.TryModify — открыть объект на запись (в SDK 26 сигнатура TryModify(UInt32)).
            try
            {
                var mi = tbl.GetType().GetMethods().FirstOrDefault(x => x.Name == "TryModify" && x.GetParameters().Length == 1);
                if (mi != null)
                {
                    var pt = mi.GetParameters()[0].ParameterType;
                    object arg = Convert.ChangeType(0, pt);
                    mi.Invoke(tbl, new[] { arg });
                    log.Add("TryModify(" + pt.Name + ")");
                }
                else log.Add("TryModify: нет метода");
            }
            catch (Exception ex) { log.Add("TryModify err: " + (ex.InnerException?.Message ?? ex.Message)); }

            var rows = tbl.GetType().GetProperty("Rows")?.GetValue(tbl) as System.Collections.IEnumerable;
            int applied = 0;
            if (rows != null)
            {
                foreach (var row in rows)
                {
                    try
                    {
                        var sec = Convert.ToString(row.GetType().GetProperty("SectionType")?.GetValue(row));
                        if (!string.Equals(sec, "ReportSource", StringComparison.OrdinalIgnoreCase)) continue;
                        var filter = row.GetType().GetProperty("Filter")?.GetValue(row);
                        if (filter == null) continue;
                        var areaProp = filter.GetType().GetProperty("AreaForSearch");
                        var presetProp = filter.GetType().GetProperty("SelectionPreset");
                        if (areaProp == null || presetProp == null) continue;
                        object area = Enum.Parse(areaProp.PropertyType, "SelectionPreset", true);
                        areaProp.SetValue(filter, area);
                        presetProp.SetValue(filter, list);
                        applied++;
                    }
                    catch (Exception ex) { log.Add("row err: " + ex.Message); }
                }
            }
            log.Add("rows=" + applied);
            RegenerateReport(tbl, log);

            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = handle,
                ["ids"] = list.Count,
                ["rows"] = applied,
                ["rowCount"] = SafeRows(tbl),
                ["log"] = log,
            };
        }

        /// <summary>
        /// Пересборка отчёта после правки фильтров. SDK 26: McEntity.Events содержит Rebuild,
        /// McTable.UpdateSystemRow() перечитывает строки ReportSource, OnUpdate() — общий пересчёт.
        /// </summary>
        private static void RegenerateReport(object tbl, List<string> log)
        {
            var onEvent = tbl.GetType().GetMethod("OnEvent");
            var p0 = onEvent?.GetParameters().FirstOrDefault();
            if (onEvent != null && p0 != null && p0.ParameterType.IsEnum)
            {
                foreach (string ev in new[] { "AfterAdd", "BeforeAdd", "Rebuild", "Regenerate" })
                {
                    try { onEvent.Invoke(tbl, new[] { Enum.Parse(p0.ParameterType, ev, true), null }); log.Add("OnEvent " + ev); }
                    catch (Exception ex) { log.Add("OnEvent " + ev + " err: " + (ex.InnerException?.Message ?? ex.Message)); }
                }
            }
            else log.Add("OnEvent: нет метода");
            foreach (string method in new[] { "UpdateSystemRow", "OnUpdate" })
            {
                try { log.Add(method + "=" + tbl.GetType().GetMethod(method, Type.EmptyTypes)?.Invoke(tbl, null)); }
                catch (Exception ex) { log.Add(method + " err: " + (ex.InnerException?.Message ?? ex.Message)); }
            }
            try
            {
                Type om = null;
                foreach (var asm in AppDomain.CurrentDomain.GetAssemblies())
                {
                    try { om = asm.GetType("Multicad.McObjectManager", false) ?? asm.GetType("Multicad.DatabaseServices.McObjectManager", false); } catch { }
                    if (om != null) break;
                }
                var upd = om?.GetMethod("UpdateAll", System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Static);
                if (upd != null) { upd.Invoke(null, null); log.Add("McObjectManager.UpdateAll"); }
                else log.Add("UpdateAll: не найден");
            }
            catch (Exception ex) { log.Add("UpdateAll err: " + (ex.InnerException?.Message ?? ex.Message)); }
        }

        /// <summary>
        /// POST /api/reportTypeFilter {id, ids:[...]} — фильтр отчёта по ТИПАМ объектов-образцов
        /// (CreateAutoFilter) + область Document, с TryModify и регенерацией.
        /// </summary>
        public static Dictionary<string, object> ReportTypeFilter(long handle, IEnumerable<long> ids, string area)
        {
            var tbl = Table(handle);
            var log = new List<string>();
            var samples = new List<McObjectId>();
            foreach (long h in ids) { var id = ObjectReader.FromHandle(h); if (!id.IsNull) samples.Add(id); }
            log.Add("samples=" + samples.Count);
            try
            {
                var mi = tbl.GetType().GetMethods().FirstOrDefault(x => x.Name == "TryModify" && x.GetParameters().Length == 1);
                if (mi != null) { mi.Invoke(tbl, new[] { Convert.ChangeType(0, mi.GetParameters()[0].ParameterType) }); log.Add("TryModify"); }
            }
            catch (Exception ex) { log.Add("TryModify err: " + (ex.InnerException?.Message ?? ex.Message)); }

            var rows = tbl.GetType().GetProperty("Rows")?.GetValue(tbl) as System.Collections.IEnumerable;
            int applied = 0, armed = 0;
            if (rows != null)
            {
                foreach (var row in rows)
                {
                    try
                    {
                        if (!string.Equals(Convert.ToString(row.GetType().GetProperty("SectionType")?.GetValue(row)), "ReportSource", StringComparison.OrdinalIgnoreCase)) continue;
                        var filter = row.GetType().GetProperty("Filter")?.GetValue(row);
                        if (filter == null) continue;
                        var areaProp = filter.GetType().GetProperty("AreaForSearch");
                        if (areaProp != null && !string.IsNullOrEmpty(area))
                            areaProp.SetValue(filter, Enum.Parse(areaProp.PropertyType, area, true));
                        var m = filter.GetType().GetMethod("CreateAutoFilter", new[] { typeof(ICollection<McObjectId>) });
                        if (m != null && samples.Count > 0)
                        {
                            if ((bool)m.Invoke(filter, new object[] { samples })) armed++;
                        }
                        applied++;
                    }
                    catch (Exception ex) { log.Add("row err: " + (ex.InnerException?.Message ?? ex.Message)); }
                }
            }
            log.Add("rows=" + applied + " armed=" + armed);
            RegenerateReport(tbl, log);

            // Что реально попало в фильтр первой ReportSource-строки.
            var objects = new List<string>();
            try
            {
                var rows2 = tbl.GetType().GetProperty("Rows")?.GetValue(tbl) as System.Collections.IEnumerable;
                foreach (var row in rows2)
                {
                    if (!string.Equals(Convert.ToString(row.GetType().GetProperty("SectionType")?.GetValue(row)), "ReportSource", StringComparison.OrdinalIgnoreCase)) continue;
                    var filter = row.GetType().GetProperty("Filter")?.GetValue(row);
                    var got = filter?.GetType().GetMethod("GetObjects", Type.EmptyTypes)?.Invoke(filter, null) as System.Collections.IEnumerable;
                    if (got != null) foreach (var it in got) { var oid = it as McObjectId?; if (oid.HasValue) objects.Add(ObjectReader.Handle(oid.Value).ToString()); }
                    break;
                }
            }
            catch { }

            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = handle,
                ["rows"] = applied,
                ["armed"] = armed,
                ["filterObjects"] = objects,
                ["rowCount"] = SafeRows(tbl),
                ["log"] = log,
            };
        }

        /// <summary>
        /// POST /api/reportPresetRows {id, rows:[...], ids:[...]} — пресет только для указанных
        /// ReportSource-строк (0-based). Пустой список ids = строки не дают вывода.
        /// </summary>
        public static Dictionary<string, object> ReportPresetRows(long handle, IEnumerable<int> rowIndexes, IEnumerable<long> ids)
        {
            var tbl = Table(handle);
            var log = new List<string>();
            var want = new HashSet<int>(rowIndexes);
            var list = new List<McObjectId>();
            foreach (long h in ids) { var id = ObjectReader.FromHandle(h); if (!id.IsNull) list.Add(id); }
            log.Add("rows=" + want.Count + " ids=" + list.Count);
            try
            {
                var mi = tbl.GetType().GetMethods().FirstOrDefault(x => x.Name == "TryModify" && x.GetParameters().Length == 1);
                if (mi != null) { mi.Invoke(tbl, new[] { Convert.ChangeType(0, mi.GetParameters()[0].ParameterType) }); log.Add("TryModify"); }
            }
            catch (Exception ex) { log.Add("TryModify err: " + ex.Message); }

            var rows = tbl.GetType().GetProperty("Rows")?.GetValue(tbl) as System.Collections.IEnumerable;
            int applied = 0, idx = -1;
            if (rows != null)
            {
                foreach (var row in rows)
                {
                    idx++;
                    if (!want.Contains(idx)) continue;
                    try
                    {
                        var filter = row.GetType().GetProperty("Filter")?.GetValue(row);
                        if (filter == null) continue;
                        var areaProp = filter.GetType().GetProperty("AreaForSearch");
                        var presetProp = filter.GetType().GetProperty("SelectionPreset");
                        areaProp?.SetValue(filter, Enum.Parse(areaProp.PropertyType, "SelectionPreset", true));
                        presetProp?.SetValue(filter, new List<McObjectId>(list));
                        applied++;
                    }
                    catch (Exception ex) { log.Add("row " + idx + " err: " + ex.Message); }
                }
            }
            log.Add("applied=" + applied);
            RegenerateReport(tbl, log);
            return new Dictionary<string, object> { ["ok"] = true, ["handle"] = handle, ["applied"] = applied, ["rowCount"] = SafeRows(tbl), ["log"] = log };
        }

        /// <summary>POST /api/reportRebuild {id} — лестница регенерации без правки фильтров.</summary>
        public static Dictionary<string, object> ReportRebuild(long handle)
        {
            var tbl = Table(handle);
            var log = new List<string>();
            int rowsBefore = SafeRows(tbl);
            try
            {
                var mi = tbl.GetType().GetMethods().FirstOrDefault(x => x.Name == "TryModify" && x.GetParameters().Length == 1);
                if (mi != null)
                {
                    var pt = mi.GetParameters()[0].ParameterType;
                    mi.Invoke(tbl, new[] { Convert.ChangeType(0, pt) });
                    log.Add("TryModify(" + pt.Name + ")");
                }
                else log.Add("TryModify: нет");
            }
            catch (Exception ex) { log.Add("TryModify err: " + (ex.InnerException?.Message ?? ex.Message)); }
            RegenerateReport(tbl, log);
            int rowsAfter = SafeRows(tbl);
            return new Dictionary<string, object> { ["ok"] = true, ["handle"] = handle, ["rowsBefore"] = rowsBefore, ["rowsAfter"] = rowsAfter, ["log"] = log };
        }

        private static int SafeRows(object tbl)
        {
            try { return Convert.ToInt32(tbl.GetType().GetMethod("GetRowCountAbs", Type.EmptyTypes)?.Invoke(tbl, null)); } catch { return -1; }
        }

        /// <summary>POST /api/cellAlign {id,row,col,h} — горизонтальное выравнивание ячейки (Left/Center/Right).</summary>
        public static Dictionary<string, object> CellAlign(long handle, int row, int col, string align)
        {
            var tbl = Table(handle);
            var set = tbl.GetType().GetMethod("SetCellHorizAlign", BindingFlags.Public | BindingFlags.Instance);
            var get = tbl.GetType().GetMethod("GetCellHorizAlign", BindingFlags.Public | BindingFlags.Instance);
            if (set == null) return new Dictionary<string, object> { ["ok"] = false, ["err"] = "нет SetCellHorizAlign" };
            var ps = set.GetParameters();
            string name = (align ?? "Center").Trim();
            if (name.Equals("center", StringComparison.OrdinalIgnoreCase)) name = "Center";
            else if (name.Equals("left", StringComparison.OrdinalIgnoreCase)) name = "Left";
            else if (name.Equals("right", StringComparison.OrdinalIgnoreCase)) name = "Right";
            object value = Enum.Parse(ps[0].ParameterType, name, true);
            try
            {
                var r = set.Invoke(tbl, new object[] { value, row, col });
                string now = null;
                if (get != null)
                {
                    try { now = Convert.ToString(get.Invoke(tbl, new object[] { row, col })); } catch { }
                }
                try { tbl.GetType().GetMethod("OnUpdate", Type.EmptyTypes)?.Invoke(tbl, null); } catch { }
                return new Dictionary<string, object>
                {
                    ["ok"] = r == null || Convert.ToBoolean(r),
                    ["row"] = row,
                    ["col"] = col,
                    ["h"] = now ?? name,
                };
            }
            catch (Exception ex) { return new Dictionary<string, object> { ["ok"] = false, ["err"] = (ex.InnerException?.Message ?? ex.Message) }; }
        }

        /// <summary>POST /api/cellBorder {id,row,col,side,weight} — граница ячейки (Top/Left/Right/Bottom/All).</summary>
        public static Dictionary<string, object> CellBorder(long handle, int row, int col, string side, int weight)
        {
            var tbl = Table(handle);
            var m = tbl.GetType().GetMethod("SetCellBorderAbs", BindingFlags.Public | BindingFlags.Instance);
            if (m == null) return new Dictionary<string, object> { ["ok"] = false, ["err"] = "нет SetCellBorderAbs" };
            var ps = m.GetParameters();
            object border = Enum.Parse(ps[0].ParameterType, side, true);
            object[] args = { border, row, col, weight };
            try
            {
                var r = m.Invoke(tbl, args);
                return new Dictionary<string, object> { ["ok"] = Convert.ToBoolean(r), ["side"] = side, ["row"] = row, ["col"] = col };
            }
            catch (Exception ex) { return new Dictionary<string, object> { ["ok"] = false, ["err"] = (ex.InnerException?.Message ?? ex.Message) }; }
        }

        /// <summary>POST /api/rowBorder {id,row,side,weight} — граница по всей строке.</summary>
        public static Dictionary<string, object> RowBorder(long handle, int row, string side, int weight)
        {
            var tbl = Table(handle);
            int cols = 0;
            try { cols = Convert.ToInt32(tbl.GetType().GetProperty("Columns")?.GetValue(tbl)?.GetType().GetProperty("Count")?.GetValue(tbl.GetType().GetProperty("Columns")?.GetValue(tbl))); } catch { }
            if (cols <= 0) cols = 21;
            int okCount = 0;
            for (int c = 0; c < cols; c++)
            {
                var r = CellBorder(handle, row, c, side, weight);
                if (r.TryGetValue("ok", out var ok) && ok is bool b && b) okCount++;
            }
            return new Dictionary<string, object> { ["ok"] = okCount > 0, ["row"] = row, ["cols"] = cols, ["applied"] = okCount };
        }

        /// <summary>POST /api/rowHeightSet {id,row,h} — высота строки вручную.</summary>
        public static Dictionary<string, object> RowHeightSet(long handle, int row, double height)
        {
            var tbl = Table(handle);
            try
            {
                var m = tbl.GetType().GetMethod("SetRowHeight", new[] { typeof(int), typeof(double) });
                var r = m?.Invoke(tbl, new object[] { row, height });
                return new Dictionary<string, object> { ["ok"] = Convert.ToBoolean(r), ["row"] = row, ["h"] = height };
            }
            catch (Exception ex) { return new Dictionary<string, object> { ["ok"] = false, ["err"] = (ex.InnerException?.Message ?? ex.Message) }; }
        }

        /// <summary>POST /api/cellPalette {id} — тип цвета ячеек и доступные члены (ByLayer и т.п.).</summary>
        public static Dictionary<string, object> CellPalette(long handle)
        {
            var tbl = Table(handle);
            var res = new Dictionary<string, object>();
            object textColor = null;
            try { textColor = tbl.GetType().GetMethod("GetCellTextColor", new[] { typeof(int), typeof(int) })?.Invoke(tbl, new object[] { 2, 0 }); } catch { }
            res["textColorType"] = textColor?.GetType().FullName;
            res["textColorValue"] = Convert.ToString(textColor);
            if (textColor != null)
            {
                var t = textColor.GetType();
                res["staticProps"] = t.GetProperties(BindingFlags.Public | BindingFlags.Static).Select(p => p.Name).ToList();
                res["staticMethods"] = t.GetMethods(BindingFlags.Public | BindingFlags.Static).Where(m => !m.IsSpecialName)
                    .Select(m => m.Name + "(" + string.Join(",", m.GetParameters().Select(x => x.ParameterType.Name)) + ")").Distinct().ToList();
                res["props"] = t.GetProperties(BindingFlags.Public | BindingFlags.Instance).Select(p => p.Name + ":" + p.PropertyType.Name).ToList();
            }
            return res;
        }

        /// <summary>
        /// POST /api/cellColor {id,row,col,mode,kind} — цвет ячеек.
        /// mode: ByLayer | rgb:r,g,b ; kind: text (по умолчанию) | border:side (Top/Left/Right/Bottom/All)
        /// </summary>
        public static Dictionary<string, object> CellColor(long handle, int row, int col, string mode, string kind)
        {
            var tbl = Table(handle);
            object color = MakeColor(tbl, mode);
            if (color == null) return new Dictionary<string, object> { ["ok"] = false, ["err"] = "не удалось построить цвет " + mode };
            if (string.IsNullOrEmpty(kind) || kind.Equals("text", StringComparison.OrdinalIgnoreCase))
            {
                var m = tbl.GetType().GetMethod("SetCellTextColor", new[] { color.GetType(), typeof(int), typeof(int) });
                if (m == null) return new Dictionary<string, object> { ["ok"] = false, ["err"] = "нет SetCellTextColor(Color,int,int)" };
                var r = m.Invoke(tbl, new[] { color, (object)row, (object)col });
                return new Dictionary<string, object> { ["ok"] = Convert.ToBoolean(r), ["mode"] = mode, ["type"] = color.GetType().Name, ["row"] = row, ["col"] = col };
            }
            // SetCellColorAbs(Int32 row, Int32 col, BorderTypesEnum, Color)
            var bm = tbl.GetType().GetMethod("SetCellColorAbs", BindingFlags.Public | BindingFlags.Instance);
            if (bm == null) return new Dictionary<string, object> { ["ok"] = false, ["err"] = "нет SetCellColorAbs" };
            var ps = bm.GetParameters();
            string side = kind.StartsWith("border:", StringComparison.OrdinalIgnoreCase) ? kind.Substring(7) : kind;
            var args = new object[ps.Length];
            int intSeen = 0;
            foreach (var p in ps.Select((p, i) => new { p, i }))
            {
                var pt = p.p.ParameterType;
                if (pt.IsEnum) args[p.i] = Enum.Parse(pt, side, true);
                else if (pt == typeof(int)) { args[p.i] = intSeen == 0 ? row : col; intSeen++; }
                else if (pt == color.GetType()) args[p.i] = color;
                else args[p.i] = null;
            }
            var res = bm.Invoke(tbl, args);
            return new Dictionary<string, object> { ["ok"] = Convert.ToBoolean(res), ["mode"] = mode, ["side"] = side, ["row"] = row, ["col"] = col, ["signature"] = string.Join(",", ps.Select(x => x.ParameterType.Name)) };
        }

        private static object MakeColor(object tbl, string mode)
        {
            // Тип цвета берём из GetCellTextColor — тот же объект подходит и для границ.
            var sample = tbl.GetType().GetMethod("GetCellTextColor", new[] { typeof(int), typeof(int) })?.Invoke(tbl, new object[] { 2, 0 });
            if (sample == null) return null;
            var t = sample.GetType();
            if (mode == null) mode = "ByLayer";
            if (mode.Equals("ByLayer", StringComparison.OrdinalIgnoreCase))
            {
                var p = t.GetProperty("ByLayer", BindingFlags.Public | BindingFlags.Static);
                if (p != null) return p.GetValue(null);
                return sample;   // fallback: текущий цвет
            }
            if (mode.StartsWith("rgb:", StringComparison.OrdinalIgnoreCase))
            {
                var parts = mode.Substring(4).Split(',');
                int r = int.Parse(parts[0]), g = int.Parse(parts[1]), b = int.Parse(parts[2]);
                var m = t.GetMethod("FromArgb", new[] { typeof(int), typeof(int), typeof(int) });
                if (m != null) return m.Invoke(null, new object[] { r, g, b });
                var ctor = t.GetConstructor(new[] { typeof(int), typeof(int), typeof(int) });
                if (ctor != null) return ctor.Invoke(new object[] { r, g, b });
                return null;
            }
            if (mode.StartsWith("argb:", StringComparison.OrdinalIgnoreCase))
            {
                var parts = mode.Substring(5).Split(',');
                int a = int.Parse(parts[0]), r = int.Parse(parts[1]), g = int.Parse(parts[2]), b = int.Parse(parts[3]);
                var m = t.GetMethod("FromArgb", new[] { typeof(int), typeof(int), typeof(int), typeof(int) });
                return m?.Invoke(null, new object[] { a, r, g, b });
            }
            return null;
        }

        /// <summary>
        /// POST /api/entityColor {id,mode} — цвет объекта в целом: ByLayer | rgb:r,g,b.
        /// Пробует DbEntity.Color / ColorIndex / SetColor и сообщает, что сработало.
        /// </summary>
        public static Dictionary<string, object> EntityColor(long handle, string mode)
        {
            var o = ObjectReader.FromHandle(handle).GetObject();
            if (o == null) throw new InvalidOperationException("нет объекта " + handle);
            var log = new List<string>();
            object target = o;
            var dbEntity = o.GetType().GetProperty("DbEntity")?.GetValue(o) ?? o;
            var props = dbEntity.GetType().GetProperties(BindingFlags.Public | BindingFlags.Instance);
            var res = new Dictionary<string, object> { ["handle"] = handle, ["mode"] = mode, ["log"] = log };

            // 1) Guid/Color "Color" property
            var colorProp = props.FirstOrDefault(p => p.Name == "Color" && p.CanWrite);
            if (colorProp != null)
            {
                try
                {
                    var ct = colorProp.PropertyType;
                    object value;
                    if (mode.Equals("ByLayer", StringComparison.OrdinalIgnoreCase))
                        value = ct.GetProperty("ByLayer", BindingFlags.Public | BindingFlags.Static)?.GetValue(null) ?? ct.GetProperty("Empty")?.GetValue(null);
                    else value = MakeColorGeneric(ct, mode);
                    colorProp.SetValue(dbEntity, value);
                    log.Add("Color=" + Convert.ToString(colorProp.GetValue(dbEntity)));
                }
                catch (Exception ex) { log.Add("Color err: " + (ex.InnerException?.Message ?? ex.Message)); }
            }
            else log.Add("нет writable Color");

            // 2) ColorIndex (256 = ByLayer в AutoCAD-совместимых API)
            var idxProp = props.FirstOrDefault(p => p.Name.IndexOf("ColorIndex", StringComparison.OrdinalIgnoreCase) >= 0 && p.CanWrite);
            if (idxProp != null)
            {
                try
                {
                    object v = mode.Equals("ByLayer", StringComparison.OrdinalIgnoreCase) ? (object)256 : Convert.ToInt32(MakeColorGeneric(typeof(System.Drawing.Color), mode) is System.Drawing.Color c ? c.ToArgb() : 0);
                    if (mode.Equals("ByLayer", StringComparison.OrdinalIgnoreCase)) idxProp.SetValue(dbEntity, Convert.ChangeType(256, idxProp.PropertyType));
                    log.Add("ColorIndex типом " + idxProp.PropertyType.Name);
                }
                catch (Exception ex) { log.Add("ColorIndex err: " + ex.Message); }
            }
            else log.Add("нет ColorIndex");

            // 3) каким видит объект свойство Color сейчас
            try
            {
                var cur = dbEntity.GetType().GetProperty("Color")?.GetValue(dbEntity);
                res["currentColor"] = Convert.ToString(cur);
            }
            catch { }
            res["type"] = dbEntity.GetType().FullName;
            return res;
        }

        private static object MakeColorGeneric(Type ct, string mode)
        {
            if (mode.StartsWith("rgb:", StringComparison.OrdinalIgnoreCase))
            {
                var parts = mode.Substring(4).Split(',');
                int r = int.Parse(parts[0]), g = int.Parse(parts[1]), b = int.Parse(parts[2]);
                var m3 = ct.GetMethod("FromArgb", new[] { typeof(int), typeof(int), typeof(int) });
                if (m3 != null) return m3.Invoke(null, new object[] { r, g, b });
                var ctor = ct.GetConstructor(new[] { typeof(int), typeof(int), typeof(int) });
                if (ctor != null) return ctor.Invoke(new object[] { r, g, b });
            }
            return null;
        }

        /// <summary>POST /api/invokeRect {id,method,row,col} — метод таблицы с RectRange ячейки (ExtendCellGroup/Regroup).</summary>
        public static Dictionary<string, object> InvokeRect(long handle, string method, int row, int col)
        {
            var tbl = Table(handle);
            var rect = Call(tbl, "GetCellRectAbs", row, col);
            var mi = tbl.GetType().GetMethods()
                .FirstOrDefault(x => x.Name == method && x.GetParameters().Length == 1
                    && x.GetParameters()[0].ParameterType == rect.GetType());
            if (mi == null) return new Dictionary<string, object> { ["ok"] = false, ["err"] = "нет метода " + method + "(RectRange)", ["rect"] = Convert.ToString(rect) };
            try
            {
                var r = mi.Invoke(tbl, new[] { rect });
                try { tbl.GetType().GetMethod("UpdateSystemRow", Type.EmptyTypes)?.Invoke(tbl, null); } catch { }
                return new Dictionary<string, object>
                {
                    ["ok"] = true,
                    ["method"] = mi.Name,
                    ["rect"] = Convert.ToString(rect),
                    ["result"] = Convert.ToString(r),
                    ["rowCount"] = Call(tbl, "GetRowCountAbs"),
                };
            }
            catch (Exception ex) { return new Dictionary<string, object> { ["ok"] = false, ["err"] = (ex.InnerException?.Message ?? ex.Message) }; }
        }

        /// <summary>POST /api/groupProbe {id,row} — группы/слияния строки (ExtendCellGroup как чтение).</summary>
        public static Dictionary<string, object> GroupProbe(long handle, int row)
        {
            var tbl = Table(handle);
            var d = new Dictionary<string, object> { ["handle"] = handle, ["row"] = row };
            try
            {
                var rect = Call(tbl, "GetCellRectAbs", row, 0);
                d["rect"] = Convert.ToString(rect);
            }
            catch (Exception ex) { d["rectErr"] = ex.Message; }
            try { d["section"] = Convert.ToString(Call(tbl, "GetSectionType", row)); } catch { }
            try { d["height"] = Convert.ToString(Call(tbl, "GetRowHeight", row)); } catch { }
            return d;
        }
    }
}

