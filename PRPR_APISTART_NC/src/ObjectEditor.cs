// Редактор объектов на листе для агентской проверки (параметры / точка вставки / удаление).
// Всё через рефлексию там, где сигнатура SDK 26 не подтверждена на хосте.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using Multicad;
using Multicad.DatabaseServices;
using Multicad.Geometry;
using Multicad.Objects;

namespace SpdsApiNc
{
    internal static class ObjectEditor
    {
        private static object ResolveObject(long handle, out McObjectId id)
        {
            id = ObjectReader.FromHandle(handle);
            var o = id.GetObject();
            if (o == null) throw new InvalidOperationException("нет объекта с handle " + handle);
            return o;
        }

        private static McParametricObject AsParametric(object o, long handle)
        {
            if (o is McParametricObject p) return p;
            throw new InvalidOperationException("объект " + handle + " не McParametricObject (" + o.GetType().FullName + ")");
        }

        /// <summary>POST /api/zoomExtents — показать весь активный чертёж.</summary>
        // Камера моста (get_document include_view, set_view, capture_view) в nanoCAD 26
        // падает с MissingMethodException, поэтому зум — через ActiveX приложения.
        public static Dictionary<string, object> ZoomExtents()
        {
            var app = typeof(HostMgd.ApplicationServices.Application).GetProperty("AcadApplication")?.GetValue(null);
            if (app != null)
            {
                app.GetType().InvokeMember("ZoomExtents", BindingFlags.InvokeMethod, null, app, null);
                return new Dictionary<string, object> { ["ok"] = true, ["via"] = "activex" };
            }
            var doc = HostMgd.ApplicationServices.Application.DocumentManager?.MdiActiveDocument
                ?? throw new InvalidOperationException("no active document");
            doc.GetType().GetMethod("SendStringToExecute", new[] { typeof(string), typeof(bool), typeof(bool), typeof(bool) })
                .Invoke(doc, new object[] { "_.ZOOM _E ", true, false, false });
            return new Dictionary<string, object> { ["ok"] = true, ["via"] = "command" };
        }

        private static void Regen()
        {
            try
            {
                var dm = HostMgd.ApplicationServices.Application.DocumentManager;
                var doc = dm?.MdiActiveDocument;
                if (doc == null) return;
                var ed = doc.Editor;
                ed?.GetType().GetMethod("Regen", Type.EmptyTypes)?.Invoke(ed, null);
                doc.GetType().GetMethod("Regen", Type.EmptyTypes)?.Invoke(doc, null);
            }
            catch { }
        }

        private static Dictionary<string, object> Snapshot(McParametricObject par)
        {
            var d = new Dictionary<string, object>();
            d["implementation"] = par.Implementation;
            try { d["origin"] = new Dictionary<string, object> { ["x"] = par.Origin.X, ["y"] = par.Origin.Y, ["z"] = par.Origin.Z }; }
            catch (Exception ex) { d["originErr"] = ex.Message; }
            d["name"] = par.Name;
            try { d["bounds"] = ObjectReader.Bounds(par.DbEntity.ID); } catch { }
            return d;
        }

        /// <summary>Опрос типа McParametricObject: чем двигать/пересчитывать.</summary>
        public static Dictionary<string, object> ProbeType()
        {
            var t = typeof(McParametricObject);
            bool Hit(string n) =>
                n.IndexOf("origin", StringComparison.OrdinalIgnoreCase) >= 0 ||
                n.IndexOf("position", StringComparison.OrdinalIgnoreCase) >= 0 ||
                n.IndexOf("update", StringComparison.OrdinalIgnoreCase) >= 0 ||
                n.IndexOf("regen", StringComparison.OrdinalIgnoreCase) >= 0 ||
                n.IndexOf("process", StringComparison.OrdinalIgnoreCase) >= 0 ||
                n.IndexOf("rebuild", StringComparison.OrdinalIgnoreCase) >= 0;
            var props = t.GetProperties(BindingFlags.Public | BindingFlags.Instance)
                .Where(p => Hit(p.Name)).Select(p => p.Name + " : " + p.PropertyType.Name).ToList();
            var meths = t.GetMethods(BindingFlags.Public | BindingFlags.Instance)
                .Where(m => Hit(m.Name)).Select(m => m.Name + "(" + string.Join(",", m.GetParameters().Select(x => x.ParameterType.Name)) + ")")
                .Distinct().ToList();
            var dbType = typeof(McEntity);
            var dbMeths = dbType.GetMethods(BindingFlags.Public | BindingFlags.Instance)
                .Where(m => Hit(m.Name)).Select(m => m.Name + "(" + string.Join(",", m.GetParameters().Select(x => x.ParameterType.Name)) + ")")
                .Distinct().ToList();
            return new Dictionary<string, object>
            {
                ["type"] = t.FullName,
                ["props"] = props,
                ["methods"] = meths,
                ["entityMethods"] = dbMeths,
            };
        }

        /// <summary>POST /api/paramSet {id,name,value} — записать public-параметр и пересчитать.</summary>
        public static Dictionary<string, object> SetParam(long handle, string name, object value, bool updateRelated)
        {
            var o = ResolveObject(handle, out _);
            var par = AsParametric(o, handle);
            if (string.IsNullOrEmpty(name)) throw new InvalidOperationException("name required");
            var ev = par.Public.GetOrCreate(name);
            object previous = ev.Value;
            object store = value;
            if (value is string s && double.TryParse(s.Replace(',', '.'), NumberStyles.Any, CultureInfo.InvariantCulture, out double dnum)
                && (s.Trim().Length == 0 || s.Trim().All(ch => char.IsDigit(ch) || ch == '.' || ch == ',' || ch == '-' || ch == '+')))
                store = s; // строку оставляем строкой: MCS сам приводит тип
            ev.Value = store;
            try { par.Change(ev, updateRelated); }
            catch
            {
                ev.Value = previous;
                throw;
            }
            Regen();
            var res = Snapshot(par);
            res["handle"] = handle;
            res["param"] = name;
            res["stored"] = Convert.ToString(ev.Value);
            return res;
        }

        /// <summary>POST /api/objectMove {id,x,y} — перенести точку вставки и пересчитать.</summary>
        public static Dictionary<string, object> Move(long handle, double x, double y)
        {
            var o = ResolveObject(handle, out var id);
            var par = AsParametric(o, handle);
            var log = new List<string>();
            par.Origin = new Point3d(x, y, par.Origin.Z);
            log.Add("Origin set");
            try { par.DbEntity.GetType().GetMethod("Update", Type.EmptyTypes)?.Invoke(par.DbEntity, null); log.Add("DbEntity.Update"); }
            catch (Exception ex) { log.Add("Update err: " + ex.Message); }
            Regen();
            try { log.Add("origin=" + par.Origin.X.ToString("0.###", CultureInfo.InvariantCulture) + "," + par.Origin.Y.ToString("0.###", CultureInfo.InvariantCulture)); } catch { }
            var res = Snapshot(par);
            res["handle"] = handle;
            res["log"] = log;
            return res;
        }

        /// <summary>POST /api/objectErase {id} — удалить объект листа.</summary>
        public static Dictionary<string, object> Erase(long handle)
        {
            var o = ResolveObject(handle, out _);
            // Примитивы GetObject() отдаёт как StandardObjects.DbLine и т.п. (DbGeometry), объекты СПДС — как McEntity.
            var db = o as McDbEntity ?? (o as McEntity)?.DbEntity ?? ObjectReader.GetDbEntity(ObjectReader.FromHandle(handle));
            if (db == null) throw new InvalidOperationException("объект " + handle + " не McEntity/McDbEntity (" + o.GetType().FullName + ")");
            db.Erase();
            Regen();
            return new Dictionary<string, object> { ["ok"] = true, ["handle"] = handle, ["erased"] = true };
        }

        /// <summary>Read-only: Query / ClassID / Row.Filter отчёта таблицы.</summary>
        public static Dictionary<string, object> TableFilter(long handle, int maxRows)
        {
            var o = ResolveObject(handle, out _);
            var t = o.GetType();
            var res = new Dictionary<string, object> { ["handle"] = handle, ["type"] = t.FullName };
            foreach (string name in new[] { "Query", "ClassID", "Name" })
            {
                try { res[name] = Convert.ToString(t.GetProperty(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)?.GetValue(o)); }
                catch (Exception ex) { res[name + "Err"] = ex.Message; }
            }
            var rows = new List<object>();
            var rowsProp = t.GetProperty("Rows", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
            var rowsObj = rowsProp?.GetValue(o) as System.Collections.IEnumerable;
            int i = 0;
            if (rowsObj != null)
            {
                foreach (var row in rowsObj)
                {
                    if (i++ >= Math.Max(1, maxRows)) break;
                    var rd = new Dictionary<string, object>();
                    try
                    {
                        var f = row.GetType().GetProperty("Filter", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)?.GetValue(row);
                        if (f == null) rd["filter"] = null;
                        else
                        {
                            rd["filterType"] = f.GetType().FullName;
                            var fv = new Dictionary<string, object>();
                            foreach (var p in f.GetType().GetProperties(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance))
                            {
                                if (p.GetIndexParameters().Length > 0) continue;
                                try
                                {
                                    var v = p.GetValue(f);
                                    if (v == null) continue;
                                    string sv = Convert.ToString(v);
                                    if (sv != null && sv.Length > 300) sv = sv.Substring(0, 300);
                                    fv[p.Name] = sv;
                                }
                                catch { }
                            }
                            rd["filter"] = fv;
                        }
                    }
                    catch (Exception ex) { rd["err"] = ex.Message; }
                    rows.Add(rd);
                }
            }
            res["rows"] = rows;
            return res;
        }
    }
}
