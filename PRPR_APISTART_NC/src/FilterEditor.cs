// Работа с фильтром строки отчёта McTable (Row.Filter = McSelectionSet).
// Всё рефлексией: набор членов McSelectionSet в SDK 26 сверяем на хосте.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using Multicad;
using Multicad.DatabaseServices;

namespace SpdsApiNc
{
    internal static class FilterEditor
    {
        private static object RowAt(object tbl, int rowIndex)
        {
            var rows = tbl.GetType().GetProperty("Rows", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)?.GetValue(tbl) as IEnumerable;
            if (rows == null) throw new InvalidOperationException("у таблицы нет Rows");
            int i = 0;
            foreach (var r in rows)
            {
                if (i == rowIndex) return r;
                i++;
            }
            throw new InvalidOperationException("нет строки " + rowIndex + " (всего " + i + ")");
        }

        private static object GetFilter(object tbl, int rowIndex)
        {
            var row = RowAt(tbl, rowIndex);
            return row.GetType().GetProperty("Filter", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)?.GetValue(row);
        }

        private static object GetProp(object o, string name)
        {
            if (o == null) return null;
            return o.GetType().GetProperty(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)?.GetValue(o);
        }

        private static void SetProp(object o, string name, object value)
        {
            var p = o?.GetType().GetProperty(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
            if (p == null) throw new InvalidOperationException("у фильтра нет свойства " + name);
            p.SetValue(o, value);
        }

        private static List<Dictionary<string, object>> ObjectsOf(object filter, int max)
        {
            var list = new List<Dictionary<string, object>>();
            try
            {
                // ВАЖНО: PrepareAfterLoad/CheckObject на неприкреплённом McSelectionSet
                // вешают UI-поток NC (проверено 2026-12-06 на fix17) — не вызывать.
                var m = filter.GetType().GetMethod("GetObjects", Type.EmptyTypes);
                var got = m?.Invoke(filter, null) as IEnumerable;
                if (got == null) return list;
                foreach (var it in got)
                {
                    if (list.Count >= max) break;
                    var id = it as McObjectId?;
                    var d = new Dictionary<string, object>();
                    try
                    {
                        if (id.HasValue && !id.Value.IsNull)
                        {
                            d["id"] = ObjectReader.Handle(id.Value);
                            var obj = id.Value.GetObject();
                            d["class"] = obj?.GetType().Name;
                            d["className"] = obj?.GetType().GetProperty("ClassName")?.GetValue(obj) as string;
                        }
                        else d["raw"] = Convert.ToString(it);
                    }
                    catch (Exception ex) { d["err"] = ex.Message; }
                    list.Add(d);
                }
            }
            catch (Exception ex) { list.Add(new Dictionary<string, object> { ["getObjectsErr"] = ex.Message }); }
            return list;
        }

        /// <summary>Полный дамп членов типа объекта (для поиска API отчёта).</summary>
        public static Dictionary<string, object> TypeProbe(long handle, bool nonPublic)
        {
            var o = ObjectReader.FromHandle(handle).GetObject();
            if (o == null) throw new InvalidOperationException("нет объекта " + handle);
            var t = o.GetType();
            var flags = BindingFlags.Public | BindingFlags.Instance | (nonPublic ? BindingFlags.NonPublic : 0);
            var props = t.GetProperties(flags).Where(p => p.GetIndexParameters().Length == 0)
                .Select(p => p.Name + " : " + p.PropertyType.Name + (p.CanWrite ? " {get;set}" : " {get}")).ToList();
            var meths = t.GetMethods(flags).Where(m => !m.IsSpecialName)
                .Select(m => m.Name + "(" + string.Join(",", m.GetParameters().Select(x => x.ParameterType.Name)) + ") : " + m.ReturnType.Name)
                .Distinct().OrderBy(x => x).ToList();
            var fields = t.GetFields(flags).Select(f => f.Name + " : " + f.FieldType.Name).ToList();
            return new Dictionary<string, object>
            {
                ["type"] = t.FullName,
                ["props"] = props,
                ["methods"] = meths,
                ["fields"] = fields,
            };
        }

        /// <summary>Проверка объекта фильтром + PrepareAfterLoad.</summary>
        /// <remarks>
        /// ОПАСНО: на неприкреплённом McSelectionSet вызовы PrepareAfterLoad/CheckObject
        /// вешают UI-поток nanoCAD (2026-12-06, fix17). Endpoint не зарегистрирован.
        /// </remarks>
        public static Dictionary<string, object> Check(long handle, int rowIndex, long objectId)
        {
            var tbl = ObjectReader.FromHandle(handle).GetObject();
            if (tbl == null) throw new InvalidOperationException("нет таблицы " + handle);
            var f = GetFilter(tbl, rowIndex);
            if (f == null) throw new InvalidOperationException("у строки " + rowIndex + " нет фильтра");
            var log = new List<string>();
            object prep = null;
            try { prep = f.GetType().GetMethod("PrepareAfterLoad", Type.EmptyTypes)?.Invoke(f, null); log.Add("PrepareAfterLoad=" + prep); }
            catch (Exception ex) { log.Add("PrepareAfterLoad err: " + ex.Message); }
            object chk = null;
            try
            {
                var mi = f.GetType().GetMethod("CheckObject");
                var ps = mi?.GetParameters();
                object oid = ObjectReader.FromHandle(objectId);
                var args = new object[ps.Length];
                args[0] = oid;
                if (ps.Length > 1) args[1] = oid;
                chk = mi.Invoke(f, args);
                log.Add("CheckObject(" + objectId + ")=" + chk);
            }
            catch (Exception ex) { log.Add("CheckObject err: " + ex.Message); }
            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = handle,
                ["row"] = rowIndex,
                ["log"] = log,
                ["objects"] = ObjectsOf(f, 10),
            };
        }

        /// <summary>Записать Query таблицы отчёта (текст запроса).</summary>
        public static Dictionary<string, object> SetQuery(long handle, string query)        {
            var tbl = ObjectReader.FromHandle(handle).GetObject();
            if (tbl == null) throw new InvalidOperationException("нет таблицы " + handle);
            var p = tbl.GetType().GetProperty("Query", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
            if (p == null) throw new InvalidOperationException("у таблицы нет Query");
            var before = Convert.ToString(p.GetValue(tbl));
            p.SetValue(tbl, query);
            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = handle,
                ["before"] = before,
                ["after"] = Convert.ToString(p.GetValue(tbl)),
            };
        }

        /// <summary>Опрос фильтра строки отчёта: ClassID / область / preset / что реально находит.</summary>
        public static Dictionary<string, object> Probe(long handle, int rowIndex, int maxObjects)
        {
            var o = ObjectReader.FromHandle(handle).GetObject();
            if (o == null) throw new InvalidOperationException("нет таблицы " + handle);
            var res = new Dictionary<string, object> { ["handle"] = handle, ["row"] = rowIndex };
            object f;
            try { f = GetFilter(o, rowIndex); }
            catch (Exception ex) { res["filterErr"] = ex.Message; return res; }
            if (f == null) { res["filter"] = null; return res; }
            res["filterType"] = f.GetType().FullName;
            var members = f.GetType().GetProperties(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)
                .Where(p => p.GetIndexParameters().Length == 0)
                .Select(p => p.Name + " : " + p.PropertyType.Name).ToList();
            res["filterMembers"] = members;
            foreach (string name in new[] { "ClassID", "AreaForSearch", "IncludeHiddenLayers" })
            {
                try { res[name] = Convert.ToString(GetProp(f, name)); } catch (Exception ex) { res[name + "Err"] = ex.Message; }
            }
            try
            {
                var preset = GetProp(f, "SelectionPreset") as IEnumerable;
                var ids = new List<string>();
                int n = 0;
                if (preset != null) foreach (var p in preset) { n++; if (ids.Count < 10) ids.Add(Convert.ToString(p)); }
                res["presetCount"] = n;
                res["presetSample"] = ids;
            }
            catch (Exception ex) { res["presetErr"] = ex.Message; }
            res["objects"] = ObjectsOf(f, maxObjects);
            return res;
        }

        /// <summary>Выставить класс фильтра по образцу объекта (его ClassID).</summary>
        public static Dictionary<string, object> SetClass(long handle, int rowIndex, long sampleId)
        {
            var tbl = ObjectReader.FromHandle(handle).GetObject();
            if (tbl == null) throw new InvalidOperationException("нет таблицы " + handle);
            var sample = ObjectReader.FromHandle(sampleId).GetObject();
            if (sample == null) throw new InvalidOperationException("нет объекта-образца " + sampleId);
            var clsObj = sample.GetType().GetProperty("ClassID")?.GetValue(sample);
            if (clsObj == null) throw new InvalidOperationException("у образца нет ClassID");
            var f = GetFilter(tbl, rowIndex);
            if (f == null) throw new InvalidOperationException("у строки " + rowIndex + " нет фильтра");
            var before = Convert.ToString(GetProp(f, "ClassID"));
            SetProp(f, "ClassID", clsObj);
            var after = Convert.ToString(GetProp(f, "ClassID"));
            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = handle,
                ["row"] = rowIndex,
                ["classIdBefore"] = before,
                ["classIdAfter"] = after,
                ["objects"] = ObjectsOf(f, 10),
            };
        }

        /// <summary>Выставить область поиска фильтра (Box / Sheet / Document — строкой).</summary>
        public static Dictionary<string, object> SetArea(long handle, int rowIndex, string area)
        {
            var tbl = ObjectReader.FromHandle(handle).GetObject();
            if (tbl == null) throw new InvalidOperationException("нет таблицы " + handle);
            var f = GetFilter(tbl, rowIndex);
            if (f == null) throw new InvalidOperationException("у строки " + rowIndex + " нет фильтра");
            var prop = f.GetType().GetProperty("AreaForSearch", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
            object val = Enum.Parse(prop.PropertyType, area, true);
            prop.SetValue(f, val);
            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = handle,
                ["row"] = rowIndex,
                ["area"] = Convert.ToString(prop.GetValue(f)),
                ["objects"] = ObjectsOf(f, 10),
            };
        }

        /// <summary>Класс/ClassID/имя объекта — для сверки с фильтром.</summary>
        public static Dictionary<string, object> ClassInfo(long handle)
        {
            var o = ObjectReader.FromHandle(handle).GetObject();
            if (o == null) throw new InvalidOperationException("нет объекта " + handle);
            var t = o.GetType();
            var d = new Dictionary<string, object> { ["handle"] = handle, ["type"] = t.FullName };
            foreach (string n in new[] { "ClassID", "ClassName", "ClassType", "Name", "ElementID" })
                try { d[n] = Convert.ToString(t.GetProperty(n, BindingFlags.Public | BindingFlags.Instance)?.GetValue(o)); } catch { }
            return d;
        }

        /// <summary>CreateAutoFilter по образцу: фильтр строки начнёт брать объекты того же класса.</summary>
        public static Dictionary<string, object> AutoFrom(long handle, int rowIndex, long sampleId, bool addPreset)
        {
            var tbl = ObjectReader.FromHandle(handle).GetObject();
            if (tbl == null) throw new InvalidOperationException("нет таблицы " + handle);
            var f = GetFilter(tbl, rowIndex);
            if (f == null) throw new InvalidOperationException("у строки " + rowIndex + " нет фильтра");
            var sample = ObjectReader.FromHandle(sampleId);
            var list = new List<McObjectId> { sample };
            var m = f.GetType().GetMethod("CreateAutoFilter", new[] { typeof(ICollection<McObjectId>) });
            if (m == null) throw new InvalidOperationException("нет CreateAutoFilter");
            var log = new List<string>();
            bool ok = false;
            try { ok = (bool)m.Invoke(f, new object[] { list }); log.Add("CreateAutoFilter=" + ok); }
            catch (Exception ex) { log.Add("CreateAutoFilter err: " + ex.Message); }
            if (addPreset)
            {
                try
                {
                    var preset = GetProp(f, "SelectionPreset") as IList<McObjectId>;
                    if (preset != null) { preset.Add(sample); log.Add("preset+" + ObjectReader.Handle(sample) + " => " + preset.Count); }
                }
                catch (Exception ex) { log.Add("preset err: " + ex.Message); }
            }
            var res = new Dictionary<string, object>
            {
                ["ok"] = ok,
                ["handle"] = handle,
                ["row"] = rowIndex,
                ["sample"] = sampleId,
                ["log"] = log,
                ["classIdAfter"] = Convert.ToString(GetProp(f, "ClassID")),
                ["objects"] = ObjectsOf(f, 10),
            };
            return res;
        }

        /// <summary>Список/добавление объекта в SelectionPreset строки.</summary>
        public static Dictionary<string, object> Preset(long handle, int rowIndex, long objectId)
        {
            var tbl = ObjectReader.FromHandle(handle).GetObject();
            if (tbl == null) throw new InvalidOperationException("нет таблицы " + handle);
            var f = GetFilter(tbl, rowIndex);
            if (f == null) throw new InvalidOperationException("у строки " + rowIndex + " нет фильтра");
            var preset = GetProp(f, "SelectionPreset") as IList<McObjectId>;
            var log = new List<string>();
            if (preset == null) log.Add("нет SelectionPreset");
            else
            {
                log.Add("before=" + preset.Count);
                if (objectId != 0) { preset.Add(ObjectReader.FromHandle(objectId)); log.Add("added " + objectId); }
                SetProp(f, "SelectionPreset", preset);
                log.Add("after=" + ((GetProp(f, "SelectionPreset") as IList<McObjectId>)?.Count ?? -1));
            }
            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = handle,
                ["row"] = rowIndex,
                ["log"] = log,
                ["objects"] = ObjectsOf(f, 10),
            };
        }

        /// <summary>Пересчитать таблицу отчёта после правок фильтра/формул.</summary>
        public static Dictionary<string, object> Recalc(long handle)
        {
            var o = ObjectReader.FromHandle(handle).GetObject();
            if (o == null) throw new InvalidOperationException("нет таблицы " + handle);
            var log = new List<string>();
            foreach (string m in new[] { "Update", "UpdateReport", "Recalc", "Rebuild", "Regroup" })
            {
                try
                {
                    var mi = o.GetType().GetMethod(m, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance, null, Type.EmptyTypes, null);
                    if (mi == null) { log.Add(m + ": none"); continue; }
                    mi.Invoke(o, null);
                    log.Add(m + ": ok");
                }
                catch (Exception ex) { log.Add(m + ": " + ex.Message); }
            }
            return new Dictionary<string, object> { ["ok"] = true, ["handle"] = handle, ["log"] = log };
        }

        /// <summary>
        /// Правка фильтра строки с записью обратно в Row.Filter (геттер может отдавать копию).
        /// area: Box|Document; sampleId: класс по образцу; presetAdd: добавить объект в набор.
        /// </summary>
        public static Dictionary<string, object> Update(long handle, int rowIndex, string area, long sampleId, long presetAdd)
        {
            var tbl = ObjectReader.FromHandle(handle).GetObject();
            if (tbl == null) throw new InvalidOperationException("нет таблицы " + handle);
            var row = RowAt(tbl, rowIndex);
            var prop = row.GetType().GetProperty("Filter", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
            var log = new List<string>();
            object f = prop?.GetValue(row);
            if (f == null) throw new InvalidOperationException("у строки " + rowIndex + " нет фильтра");
            log.Add("getFilter=" + f.GetType().Name + " sameRef=" + ReferenceEquals(f, prop.GetValue(row)));
            log.Add("filterCanWrite=" + (prop?.CanWrite ?? false));
            if (!string.IsNullOrEmpty(area))
            {
                var ap = f.GetType().GetProperty("AreaForSearch", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
                if (ap != null) { ap.SetValue(f, Enum.Parse(ap.PropertyType, area, true)); log.Add("area=" + ap.GetValue(f)); }
            }
            if (sampleId != 0)
            {
                var m = f.GetType().GetMethod("CreateAutoFilter", new[] { typeof(ICollection<McObjectId>) });
                if (m != null)
                {
                    var ok = (bool)m.Invoke(f, new object[] { new List<McObjectId> { ObjectReader.FromHandle(sampleId) } });
                    log.Add("CreateAutoFilter=" + ok);
                }
            }
            if (presetAdd != 0)
            {
                var preset = GetProp(f, "SelectionPreset") as IList<McObjectId>;
                if (preset != null) { preset.Add(ObjectReader.FromHandle(presetAdd)); log.Add("preset=" + preset.Count); }
            }
            if (prop != null && prop.CanWrite)
            {
                try { prop.SetValue(row, f); log.Add("row.Filter <- patched"); }
                catch (Exception ex) { log.Add("write err: " + ex.Message); }
            }
            var f2 = prop?.GetValue(row);
            var res = new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = handle,
                ["row"] = rowIndex,
                ["log"] = log,
                ["classId"] = Convert.ToString(GetProp(f2, "ClassID")),
                ["area"] = Convert.ToString(GetProp(f2, "AreaForSearch")),
                ["objects"] = ObjectsOf(f2, 10),
            };
            return res;
        }

        /// <summary>Выборка фильтра разными перегрузками GetObjects (без PrepareAfterLoad).</summary>
        public static Dictionary<string, object> FilterObjects(long handle, int rowIndex, int max)
        {
            var tbl = ObjectReader.FromHandle(handle).GetObject();
            if (tbl == null) throw new InvalidOperationException("нет таблицы " + handle);
            var f = GetFilter(tbl, rowIndex);
            if (f == null) throw new InvalidOperationException("у строки " + rowIndex + " нет фильтра");
            var t = f.GetType();
            var res = new Dictionary<string, object> { ["handle"] = handle, ["row"] = rowIndex };
            var log = new List<string>();

            void TryVariant(string name, params object[] args)
            {
                try
                {
                    var mi = t.GetMethod("GetObjects", args.Select(a => a.GetType()).ToArray());
                    if (mi == null) { log.Add(name + ": нет перегрузки"); return; }
                    var got = mi.Invoke(f, args) as IEnumerable;
                    var ids = new List<string>();
                    int n = 0;
                    if (got != null) foreach (var it in got) { n++; if (ids.Count < max) ids.Add(Convert.ToString(it)); }
                    res[name] = new Dictionary<string, object> { ["count"] = n, ["ids"] = ids };
                    log.Add(name + "=" + n);
                }
                catch (Exception ex) { log.Add(name + " err: " + ex.Message); }
            }

            TryVariant("noargs");
            try
            {
                Type tDoc = null;
                foreach (var asm in AppDomain.CurrentDomain.GetAssemblies())
                {
                    try { tDoc = asm.GetType("Multicad.McDocument", false) ?? asm.GetType("Multicad.DatabaseServices.McDocument", false); } catch { }
                    if (tDoc != null) break;
                }
                var doc = tDoc?.GetProperty("WorkingDocument", BindingFlags.Public | BindingFlags.Static)?.GetValue(null);
                res["doc"] = Convert.ToString(doc?.GetType().GetProperty("Name")?.GetValue(doc));
                if (doc != null) TryVariant("doc", doc);
            }
            catch (Exception ex) { log.Add("doc err: " + ex.Message); }
            res["log"] = log;
            return res;
        }

        /// <summary>PrepareAfterLoad — ОПАСНО (может повесить UI), только по явному вызову.</summary>
        public static Dictionary<string, object> Prepare(long handle, int rowIndex)
        {
            var tbl = ObjectReader.FromHandle(handle).GetObject();
            if (tbl == null) throw new InvalidOperationException("нет таблицы " + handle);
            var f = GetFilter(tbl, rowIndex);
            if (f == null) throw new InvalidOperationException("у строки " + rowIndex + " нет фильтра");
            object r = null;
            string err = null;
            try { r = f.GetType().GetMethod("PrepareAfterLoad", Type.EmptyTypes).Invoke(f, null); }
            catch (Exception ex) { err = ex.Message; }
            return new Dictionary<string, object>
            {
                ["ok"] = err == null,
                ["prepare"] = Convert.ToString(r),
                ["err"] = err,
                ["objects"] = err == null ? ObjectsOf(f, 10) : null,
            };
        }

        /// <summary>Отчётные строки таблицы: какие объекты привязаны (GetRowObject).</summary>
        public static Dictionary<string, object> TableRows(long handle, int max)
        {
            var tbl = ObjectReader.FromHandle(handle).GetObject();
            if (tbl == null) throw new InvalidOperationException("нет таблицы " + handle);
            var t = tbl.GetType();
            var res = new Dictionary<string, object> { ["handle"] = handle };
            var rows = new List<object>();
            int count = 0;
            try { count = Convert.ToInt32(t.GetMethod("GetRowCountAbs", Type.EmptyTypes)?.Invoke(tbl, null)); } catch { }
            res["rowCount"] = count;
            var getRow = t.GetMethod("GetRowObject", new[] { typeof(int) });
            var getSec = t.GetMethod("GetSectionType", new[] { typeof(int) });
            for (int i = 0; i < Math.Min(count, Math.Max(1, max)); i++)
            {
                var d = new Dictionary<string, object> { ["row"] = i };
                try
                {
                    var oid = getRow?.Invoke(tbl, new object[] { i });
                    if (oid is McObjectId mid && !mid.IsNull) d["object"] = ObjectReader.Handle(mid);
                    else d["object"] = null;
                }
                catch (Exception ex) { d["objErr"] = ex.Message; }
                try { d["section"] = Convert.ToString(getSec?.Invoke(tbl, new object[] { i })); } catch { }
                rows.Add(d);
            }
            res["rows"] = rows;
            return res;
        }
    }
}
