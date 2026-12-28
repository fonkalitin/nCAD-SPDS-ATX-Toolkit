// Проба нативной схемы внешних проводок: объекты СПДС из БД элементов (MCSUID) на текущий
// лист и чтение сетевой модели McConnection (ObjNetId, NetNetId, GetInteractObjects).
// McConnection.dll проект не референсит — его типы берутся из загруженных сборок по имени.
// Каждый шаг пишет только в документ, имя которого передано в "document" и совпадает с активным.
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Multicad;
using Multicad.DatabaseServices;
using Multicad.Geometry;
using Multicad.Symbols;
using Multicad.Symbols.Tables;

namespace SpdsApiNc
{
    internal static class SvpNativeProbe
    {
        private static readonly string[] NetProps =
        {
            "CustomName", "CustomId", "TemplateName", "TemplateUId", "TraceTemplateName", "TraceTemplateUId",
            "ObjNetId", "NetNetId", "ObjNetState", "ParamStart", "ParamEnd", "AttachDistanceStart",
            "AttachDistanceEnd", "AttachAngleStart", "AttachAngleEnd", "InsertPoint", "Trace",
        };

        public static Dictionary<string, object> Run(Dictionary<string, object> req)
        {
            string step = Json.Str(req, "step");
            if (step == "describe") return Describe(Json.Str(req, "type"));
            if (step == "inspect") return Inspect(Json.Long(req, "id"), Json.Bool(req, "signatures", false));
            RequireDocument(Json.Str(req, "document"));
            switch (step)
            {
                case "group": return Group(Json.Long(req, "mcsuid"), Json.Dbl(req, "x"), Json.Dbl(req, "y"), (int)Json.Long(req, "placeFlags", -1));
                case "groupbin": return GroupBin(Json.Long(req, "mcsuid"), Json.Str(req, "data"), Json.Dbl(req, "x"), Json.Dbl(req, "y"));
                case "groupparts":
                    return GroupParts(Json.Long(req, "mcsuid"), Json.Str(req, "data"), Json.Dbl(req, "x"), Json.Dbl(req, "y"),
                        Json.Bool(req, "keepGroup", true));
                case "param": return Param(Json.Long(req, "mcsuid"), Json.Dbl(req, "x"), Json.Dbl(req, "y"));
                case "marker": return Marker(Json.Long(req, "mcsuid"), Json.Dbl(req, "x"), Json.Dbl(req, "y"));
                case "markerfull": return SpdsMarkers.Create(req);
                case "markerset": return SpdsMarkers.Set(req);
                case "markerlink": return SpdsMarkers.Link(req);
                case "markerref": return SpdsMarkers.Reference(req);
                case "groupcreate": return SpdsMarkers.GroupCreate(req);
                case "table": return Table(Json.Long(req, "mcsuid"), Json.Dbl(req, "x"), Json.Dbl(req, "y"));
                case "trace": return Connection("McConnection.McTraceObj2", req);
                case "connector": return Connection("McConnection.McConnectorObj2", req);
                case "connect": return Connect(Json.Long(req, "trace"), Json.Long(req, "connector"));
                // таблицы-отчёты: те же маршруты /api/report*, но с проверкой документа
                case "reportdump":
                    return new Dictionary<string, object>
                    {
                        ["filters"] = TableCells.FilterDump(Json.Long(req, "id")),
                        ["table"] = ObjectReader.ReadTable(ObjectReader.FromHandle(Json.Long(req, "id"))),
                    };
                case "reportobjects": return FilterEditor.FilterObjects(Json.Long(req, "id"), (int)Json.Long(req, "row"), (int)Json.Long(req, "max", 50));
                case "reportarea": return TableCells.ReportTypeFilter(Json.Long(req, "id"), Json.Longs(req, "ids"), Json.Str(req, "area", "Document"));
                case "reportpreset": return TableCells.ReportPreset(Json.Long(req, "id"), Json.Longs(req, "ids"));
                case "reportrebuild": return TableCells.ReportRebuild(Json.Long(req, "id"));
                case "reportfilters": return ReportTemplate.Filters(Json.Long(req, "id"));
                case "reportfiltername":
                    return ReportTemplate.FilterName(Json.Long(req, "id"), (int)Json.Long(req, "source"),
                        Json.Str(req, "name", ""), Json.Str(req, "area", ""));
                case "reportcells":
                    return ReportTemplate.Cells(Json.Long(req, "id"),
                        (req.TryGetValue("cells", out var cells) ? cells as IEnumerable : null)?.OfType<Dictionary<string, object>>()
                        ?? throw new ArgumentException("cells: [{source, col, formula}]"));
                case "reporttrigger": return ReportTemplate.Trigger(Json.Long(req, "id"));
                case "tablesave": return ReportTemplate.SaveToBase(Json.Long(req, "id"));
                default: throw new ArgumentException("step: group|groupparts|marker|markerfull|markerset|markerlink|markerref|groupcreate|table|trace|connector|connect|inspect|describe|report*|tablesave");
            }
        }

        private static void RequireDocument(string name)
        {
            string active = HostMgd.ApplicationServices.Application.DocumentManager?.MdiActiveDocument?.Name;
            if (string.IsNullOrEmpty(name) || active == null ||
                !string.Equals(Path.GetFileName(active), Path.GetFileName(name), StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException($"активен «{active}», а запрос для «{name}»: запись отменена");
        }

        private static List<Point3d> Points(Dictionary<string, object> req)
        {
            var list = new List<Point3d>();
            if (req.TryGetValue("points", out var raw) && raw is IEnumerable en)
                foreach (var p in en)
                    if (p is IList xy && xy.Count >= 2)
                        list.Add(new Point3d(Convert.ToDouble(xy[0]), Convert.ToDouble(xy[1]), 0));
            return list;
        }

        // ---- объекты из БД ------------------------------------------------------

        /// <summary>placeFlags &lt; 0 — DbEntity.AddToCurrentDocument; иначе PlaceObject(PlaceFlags):
        /// Wout_Position=1, Silent=2, Wout_Params=4.</summary>
        private static Dictionary<string, object> Group(long mcsuid, double x, double y, int placeFlags)
        {
            var before = new HashSet<long>(ObjectReader.EnumerateIds().Select(ObjectReader.Handle));
            var group = new McGroup();
            var res = new Dictionary<string, object> { ["step"] = "group", ["mcsuid"] = mcsuid, ["loaded"] = group.LoadFromBase(mcsuid) };
            if (!(bool)res["loaded"]) return res;
            res["origin"] = SetOrigin(group.DbEntity, x, y);
            if (placeFlags >= 0)
                res["place"] = Call(() => group.PlaceObject((McEntity.PlaceFlags)placeFlags));
            if (ObjectReader.Handle(group.ID) == 0)
                group.DbEntity.AddToCurrentDocument();
            long id = ObjectReader.Handle(group.ID);
            res["id"] = id;
            res["members"] = ObjectReader.GroupMembers(group.ID);
            res["created"] = ObjectReader.EnumerateIds().Select(ObjectReader.Handle).Where(h => !before.Contains(h))
                .Select(h => (object)Brief(h)).ToList();
            return res;
        }

        /// <summary>Сборка из Documents.GroupBin (base64 из БД): LoadGroupFromArray, затем вставка.</summary>
        private static Dictionary<string, object> GroupBin(long mcsuid, string data, double x, double y)
        {
            var before = new HashSet<long>(ObjectReader.EnumerateIds().Select(ObjectReader.Handle));
            var group = new McGroup();
            var log = new List<object>();
            var res = new Dictionary<string, object> { ["step"] = "groupbin", ["mcsuid"] = mcsuid, ["log"] = log };
            if (mcsuid != 0) log.Add("LoadFromBase=" + group.LoadFromBase(mcsuid));
            byte[] bytes = Convert.FromBase64String(data ?? "");
            foreach (var m in typeof(McGroup).GetMethods().Where(m => m.Name == "LoadGroupFromArray"))
            {
                var ps = m.GetParameters();
                log.Add("signature: " + m.ReturnType.Name + " LoadGroupFromArray(" + Params(m) + ")");
                if (ps.Length != 1) continue;
                Type pt = ps[0].ParameterType;
                object arg = pt == typeof(byte[]) ? bytes
                    : pt == typeof(string) ? data
                    : typeof(Stream).IsAssignableFrom(pt) ? new MemoryStream(bytes)
                    : null;
                if (arg == null) { log.Add("тип параметра не поддержан: " + pt.FullName); continue; }
                log.Add("LoadGroupFromArray=" + Call(() => m.Invoke(group, new[] { arg })));
            }
            res["origin"] = SetOrigin(group.DbEntity, x, y);
            group.DbEntity.AddToCurrentDocument();
            res["id"] = ObjectReader.Handle(group.ID);
            res["members"] = ObjectReader.GroupMembers(group.ID);
            res["created"] = ObjectReader.EnumerateIds().Select(ObjectReader.Handle).Where(h => !before.Contains(h))
                .Select(h => (object)Brief(h)).ToList();
            return res;
        }

        /// <summary>Сборка без запроса точки: части из GetOriginalGroup() добавляются в документ и сдвигаются
        /// так, чтобы точка вставки сборки встала в (x, y); keepGroup — собрать их обратно в McGroup.</summary>
        private static Dictionary<string, object> GroupParts(long mcsuid, string data, double x, double y, bool keepGroup)
        {
            var before = new HashSet<long>(ObjectReader.EnumerateIds().Select(ObjectReader.Handle));
            var group = new McGroup();
            var log = new List<object>();
            var res = new Dictionary<string, object> { ["step"] = "groupparts", ["mcsuid"] = mcsuid, ["log"] = log };
            bool loaded = string.IsNullOrEmpty(data)
                ? group.LoadFromBase(mcsuid)
                : group.LoadGroupFromArray(Convert.FromBase64String(data));
            res["loaded"] = loaded;
            if (!loaded) return res;

            List<McObjectId> parts = group.GetOriginalGroup() ?? new List<McObjectId>();
            res["parts"] = parts.Count;
            Point3d old = Point3d.Origin;
            try
            {
                var props = group.DbEntity.ObjectProperties;
                old = new Point3d(Convert.ToDouble(props.GetProperty("Origin point X:").GetValue()),
                    Convert.ToDouble(props.GetProperty("Origin point Y:").GetValue()),
                    Convert.ToDouble(props.GetProperty("Origin point Z:").GetValue()));
            }
            catch (Exception ex) { log.Add("origin: " + ex.Message); }
            res["groupOrigin"] = new[] { old.X, old.Y, old.Z };
            var tfm = Matrix3d.Displacement(new Vector3d(x - old.X, y - old.Y, 0));

            foreach (McObjectId id in parts)
            {
                object obj = id.GetObject();
                var dbe = obj?.GetType().GetProperty("DbEntity")?.GetValue(obj) as McDbEntity;
                if (dbe == null) { log.Add("без DbEntity: " + obj?.GetType().FullName); continue; }
                bool added = dbe.AddToCurrentDocument();
                bool moved = dbe.Transform(tfm);
                log.Add(obj.GetType().Name + " add=" + added + " move=" + moved);
            }
            McObjectManager.UpdateObjects(parts);

            if (keepGroup)
            {
                log.Add("SetObjects=" + Call(() => group.SetObjects(parts)));
                log.Add("origin=" + SetOrigin(group.DbEntity, x, y));
                log.Add("group add=" + Call(() => group.DbEntity.AddToCurrentDocument()));
                res["id"] = ObjectReader.Handle(group.ID);
                res["members"] = ObjectReader.GroupMembers(group.ID);
            }
            res["created"] = ObjectReader.EnumerateIds().Select(ObjectReader.Handle).Where(h => !before.Contains(h))
                .Select(h => (object)Brief(h)).ToList();
            return res;
        }

        /// <summary>Параметрический объект БД (класс 647: «Клеммная коробка», шапки): Initialize(elementID).</summary>
        private static Dictionary<string, object> Param(long mcsuid, double x, double y)
        {
            var before = new HashSet<long>(ObjectReader.EnumerateIds().Select(ObjectReader.Handle));
            Type t = FindType("Multicad.Objects.McParametricObject");
            object obj = Activator.CreateInstance(t);
            var log = new List<object>();
            var res = new Dictionary<string, object> { ["step"] = "param", ["mcsuid"] = mcsuid, ["log"] = log };
            foreach (var m in t.GetMethods().Where(m => m.Name == "Initialize"))
            {
                var ps = m.GetParameters();
                log.Add("signature: " + m.ReturnType.Name + " Initialize(" + Params(m) + ")");
                if (ps.Length != 1) continue;
                Type pt = ps[0].ParameterType;
                object arg = pt == typeof(long) ? mcsuid
                    : pt == typeof(ulong) ? (object)unchecked((ulong)mcsuid)
                    : pt == typeof(string) ? mcsuid.ToString()
                    : pt.GetConstructor(new[] { typeof(long) })?.Invoke(new object[] { mcsuid });
                if (arg == null) { log.Add("тип параметра не поддержан: " + pt.FullName); continue; }
                log.Add("Initialize=" + Call(() => m.Invoke(obj, new[] { arg })));
            }
            log.Add("Origin=" + TrySet(obj, "Origin", new Point3d(x, y, 0)));
            object dbe = t.GetProperty("DbEntity")?.GetValue(obj);
            log.Add("AddToCurrentDocument=" + Call(() => dbe?.GetType().GetMethod("AddToCurrentDocument", Type.EmptyTypes)?.Invoke(dbe, null)));
            if (t.GetProperty("ID")?.GetValue(obj) is McObjectId mid) res["id"] = ObjectReader.Handle(mid);
            res["created"] = ObjectReader.EnumerateIds().Select(ObjectReader.Handle).Where(h => !before.Contains(h))
                .Select(h => (object)Brief(h)).ToList();
            return res;
        }

        private static Dictionary<string, object> Marker(long mcsuid, double x, double y)
        {
            var marker = new McUMarker();
            var res = new Dictionary<string, object> { ["step"] = "marker", ["mcsuid"] = mcsuid, ["loaded"] = marker.LoadFromBase(mcsuid) };
            if (!(bool)res["loaded"]) return res;
            res["origin"] = SetOrigin(marker.DbEntity, x, y);
            marker.DbEntity.AddToCurrentDocument();
            res["id"] = ObjectReader.Handle(marker.ID);
            return res;
        }

        private static Dictionary<string, object> Table(long mcsuid, double x, double y)
        {
            var table = new McTable();
            var res = new Dictionary<string, object> { ["step"] = "table", ["mcsuid"] = mcsuid, ["loaded"] = table.LoadFromBase(mcsuid) };
            if (!(bool)res["loaded"]) return res;
            table.DbEntity.AddToCurrentDocument();
            object origin = SetOrigin(table.DbEntity, x, y);
            if (!(origin is bool ok && ok))
                origin = "свойства точки вставки нет (" + origin + "), сдвиг на (x, y): " +
                         table.DbEntity.Transform(Matrix3d.Displacement(new Vector3d(x, y, 0)));
            res["origin"] = origin;
            res["id"] = ObjectReader.Handle(table.ID);
            return res;
        }

        internal static object SetOrigin(McDbEntity dbe, double x, double y)
        {
            try
            {
                var props = dbe.ObjectProperties;
                props.GetProperty("Origin point X:").SetValue(x);
                props.GetProperty("Origin point Y:").SetValue(y);
                return true;
            }
            catch (Exception ex) { return ex.Message; }
        }

        // ---- McConnection -------------------------------------------------------

        private static Type FindType(string fullName)
        {
            foreach (var a in AppDomain.CurrentDomain.GetAssemblies())
            {
                try
                {
                    var t = a.GetType(fullName, false);
                    if (t != null) return t;
                }
                catch { }
            }
            throw new InvalidOperationException(fullName + " не загружен");
        }

        /// <summary>Трасса или коннектор по шаблону БД. Для трассы: points, start/end — id объектов, к которым
        /// привязать концы (McGeomParam.Init), placer=true — McTraceCustomPlacer.FinalizePlaceObject(true, true).</summary>
        private static Dictionary<string, object> Connection(string typeName, Dictionary<string, object> req)
        {
            long mcsuid = Json.Long(req, "mcsuid");
            var pts = Points(req);
            var log = new List<object>();
            var res = new Dictionary<string, object> { ["step"] = typeName, ["mcsuid"] = mcsuid, ["log"] = log };
            Type t = FindType(typeName);
            object obj = Construct(t, log);

            object element = null;
            try
            {
                var conn = Activator.CreateInstance(FindType("Multicad.DataServices.Connection"));
                element = conn.GetType().GetMethod("GetElement", new[] { typeof(long) })?.Invoke(conn, new object[] { mcsuid });
                log.Add("GetElement=" + (element?.GetType().GetProperty("Name")?.GetValue(element) ?? "null"));
            }
            catch (Exception ex) { log.Add("GetElement: " + (ex.InnerException ?? ex).Message); }
            foreach (var m in t.GetMethods().Where(m => m.Name == "LoadFromXmlTemplate"))
            {
                var p0 = m.GetParameters().FirstOrDefault()?.ParameterType;
                if (element != null && p0 != null && p0.IsInstanceOfType(element))
                    log.Add("LoadFromXmlTemplate(Element)=" + Call(() => m.Invoke(obj, new[] { element })));
            }
            if (element == null)
            {
                log.Add("TemplateUId=" + TrySet(obj, "TemplateUId", mcsuid));
                var byRef = t.GetMethods().FirstOrDefault(m => m.Name == "LoadFromXmlTemplate" &&
                    m.GetParameters().FirstOrDefault()?.ParameterType == typeof(bool).MakeByRefType());
                if (byRef != null) log.Add("LoadFromXmlTemplate(ref bool)=" + Call(() => byRef.Invoke(obj, new object[] { false })));
            }

            bool isTrace = typeName.EndsWith("McTraceObj2");
            if (isTrace)
            {
                log.Add("Trace=" + TrySet(obj, "Trace", MakePolyline(t.GetProperty("Trace")?.PropertyType, pts)));
                if (pts.Count > 1)
                {
                    log.Add("ParamStart=" + Attach(obj, "ParamStart", Json.Long(req, "start"), pts[0]));
                    log.Add("ParamEnd=" + Attach(obj, "ParamEnd", Json.Long(req, "end"), pts[pts.Count - 1]));
                }
            }
            else if (pts.Count > 0)
                log.Add("InsertPoint=" + TrySet(obj, "InsertPoint", pts[0]));

            object dbe = t.GetProperty("DbEntity")?.GetValue(obj);
            log.Add("AddToCurrentDocument=" + Call(() => dbe?.GetType().GetMethod("AddToCurrentDocument", Type.EmptyTypes)?.Invoke(dbe, null)));
            if (isTrace && Json.Bool(req, "placer", false))
            {
                log.Add("FinalizePlaceObject=" + Call(() =>
                {
                    object placer = Activator.CreateInstance(FindType("McConnection.McTraceCustomPlacer"), obj);
                    return placer.GetType().GetMethod("FinalizePlaceObject").Invoke(placer, new object[] { true, true });
                }));
            }
            if (t.GetProperty("ID")?.GetValue(obj) is McObjectId mid)
            {
                long h = ObjectReader.Handle(mid);
                res["id"] = h;
                res["inspect"] = Inspect(h, false);
            }
            return res;
        }

        private static string Attach(object trace, string prop, long targetId, Point3d pt)
        {
            if (targetId == 0) return "без привязки";
            return Call(() =>
            {
                var gp = new McGeomParam();
                bool ok = gp.Init(ObjectReader.FromHandle(targetId), pt);
                trace.GetType().GetProperty(prop).SetValue(trace, gp);
                return "Init=" + ok;
            });
        }

        private static object Construct(Type t, List<object> log)
        {
            var ctor0 = t.GetConstructor(Type.EmptyTypes);
            if (ctor0 != null) { log.Add("ctor()"); return ctor0.Invoke(null); }
            foreach (var c in t.GetConstructors())
            {
                var ps = c.GetParameters();
                var args = ps.Select(p => p.ParameterType.IsValueType ? Activator.CreateInstance(p.ParameterType) : null).ToArray();
                log.Add("ctor(" + string.Join(", ", ps.Select(p => p.ParameterType.Name)) + ")");
                return c.Invoke(args);
            }
            throw new InvalidOperationException("нет открытого конструктора " + t.FullName);
        }

        private static object MakePolyline(Type polyType, List<Point3d> pts)
        {
            if (polyType == null) throw new InvalidOperationException("нет свойства Trace");
            foreach (var c in polyType.GetConstructors())
            {
                var ps = c.GetParameters();
                if (ps.Length == 1 && ps[0].ParameterType.IsAssignableFrom(typeof(List<Point3d>)))
                    return c.Invoke(new object[] { pts });
                if (ps.Length == 1 && ps[0].ParameterType == typeof(Point3d[]))
                    return c.Invoke(new object[] { pts.ToArray() });
            }
            throw new InvalidOperationException("конструктор " + polyType.FullName + " из точек не найден: " +
                string.Join("; ", polyType.GetConstructors().Select(c => "(" + string.Join(", ", c.GetParameters().Select(p => p.ParameterType.Name)) + ")")));
        }

        private static Dictionary<string, object> Connect(long traceId, long connectorId)
        {
            object trace = ObjectReader.FromHandle(traceId).GetObject();
            object conn = ObjectReader.FromHandle(connectorId).GetObject();
            var log = new List<object>();
            Type baseType = FindType("McConnection.McDynPropObject2");
            var enable = baseType.GetMethod("IsEnableConnectionTo", BindingFlags.Public | BindingFlags.Static);
            log.Add("IsEnableConnectionTo=" + Call(() => enable?.Invoke(null, new[] { conn, trace })));
            log.Add("TryModify=" + Call(() => baseType.GetMethod("TryModify", Type.EmptyTypes)?.Invoke(conn, null)));
            log.Add("UpdateAttachTracePosition=" + Call(() => baseType.GetMethod("UpdateAttachTracePosition")?.Invoke(conn, new[] { trace })));
            foreach (var o in new[] { conn, trace })
            {
                log.Add("UpdateInteractObjects=" + Call(() => baseType.GetMethod("UpdateInteractObjects")?.Invoke(o, null)));
                log.Add("UpdateNetIDs=" + Call(() => baseType.GetMethod("UpdateNetIDs")?.Invoke(o, null)));
            }
            return new Dictionary<string, object>
            {
                ["step"] = "connect", ["log"] = log,
                ["trace"] = Inspect(traceId, false), ["connector"] = Inspect(connectorId, false),
            };
        }

        // ---- чтение -------------------------------------------------------------

        public static Dictionary<string, object> Inspect(long id, bool signatures)
        {
            object obj = ObjectReader.FromHandle(id).GetObject();
            var res = new Dictionary<string, object> { ["id"] = id, ["className"] = obj?.GetType().FullName };
            if (obj == null) return res;
            var t = obj.GetType();
            var props = new Dictionary<string, object>();
            foreach (var name in NetProps)
            {
                var p = t.GetProperty(name);
                if (p == null) continue;
                props[name] = Safe(() => p.GetValue(obj));
            }
            res["net"] = props;
            var interact = t.GetMethod("GetInteractObjects", Type.EmptyTypes);
            if (interact != null)
            {
                try { res["interact"] = Ids(interact.Invoke(obj, null)); }
                catch (Exception ex) { res["interact"] = "ошибка: " + (ex.InnerException ?? ex).Message; }
            }
            res["references"] = ObjectReader.Connected(ObjectReader.FromHandle(id));
            if (signatures) res["signatures"] = Signatures(t);
            return res;
        }

        private static object Ids(object value)
        {
            if (!(value is IEnumerable en) || value is string) return Describe(value);
            var list = new List<object>();
            foreach (var o in en)
            {
                if (o is McObjectId mid) { list.Add(Brief(ObjectReader.Handle(mid))); continue; }
                var idProp = o?.GetType().GetProperty("ID")?.GetValue(o);
                list.Add(idProp is McObjectId oid ? Brief(ObjectReader.Handle(oid)) : Describe(o));
            }
            return list;
        }

        private static Dictionary<string, object> Brief(long handle)
        {
            var id = ObjectReader.FromHandle(handle);
            object name = null;
            try
            {
                object p = id.GetObjectOfType<McDbEntity>()?.ObjectProperties.GetProperty("Name");
                name = p?.GetType().GetProperty("Value")?.GetValue(p) ?? p?.GetType().GetMethod("GetValue", Type.EmptyTypes)?.Invoke(p, null);
            }
            catch { }
            return new Dictionary<string, object> { ["id"] = handle, ["className"] = ObjectReader.ClassName(id), ["name"] = name?.ToString() };
        }

        private static object Describe(object v)
        {
            if (v == null) return null;
            if (v is McObjectId mid) return Brief(ObjectReader.Handle(mid));
            if (v is string || v.GetType().IsPrimitive || v is decimal) return v;
            if (v is Point3d p) return new[] { p.X, p.Y, p.Z };
            if (v is McGeomParam gp)
                return new Dictionary<string, object>
                {
                    ["isNull"] = gp.IsNull, ["param"] = gp.Param, ["data"] = gp.Data, ["gsMarker"] = gp.GSMarker,
                    ["target"] = gp.IsNull ? null : Brief(ObjectReader.Handle(gp.ID)),
                };
            var count = v.GetType().GetProperty("Count")?.GetValue(v) ?? v.GetType().GetProperty("Length")?.GetValue(v);
            return new Dictionary<string, object> { ["type"] = v.GetType().FullName, ["text"] = v.ToString(), ["count"] = count };
        }

        private static Dictionary<string, object> Describe(string typeName)
        {
            Type t = FindType(typeName);
            return new Dictionary<string, object> { ["type"] = t.FullName, ["base"] = t.BaseType?.FullName, ["signatures"] = Signatures(t) };
        }

        private static List<string> Signatures(Type t)
        {
            const BindingFlags all = BindingFlags.Public | BindingFlags.Instance | BindingFlags.Static;
            var list = t.GetConstructors().Select(c => ".ctor(" + Params(c) + ")").ToList();
            list.AddRange(t.GetProperties(all).Select(p => p.Name + " : " + p.PropertyType.FullName));
            list.AddRange(t.GetMethods(all).Where(m => !m.IsSpecialName && m.DeclaringType != typeof(object))
                .Select(m => (m.IsStatic ? "static " : "") + m.ReturnType.Name + " " + m.Name + "(" + Params(m) + ")"));
            return list;
        }

        private static string Params(MethodBase m) =>
            string.Join(", ", m.GetParameters().Select(p => p.ParameterType.FullName + " " + p.Name));

        private static string TrySet(object obj, string name, object value)
        {
            var p = obj.GetType().GetProperty(name);
            if (p == null || !p.CanWrite) return "нет свойства";
            return Call(() =>
            {
                object v = value;
                if (v != null && !p.PropertyType.IsInstanceOfType(v))
                    v = Convert.ChangeType(v, Nullable.GetUnderlyingType(p.PropertyType) ?? p.PropertyType);
                p.SetValue(obj, v);
                return "ok";
            });
        }

        private static object Safe(Func<object> f)
        {
            try { return Describe(f()); }
            catch (Exception ex) { return "ошибка: " + (ex is TargetInvocationException tie && tie.InnerException != null ? tie.InnerException.Message : ex.Message); }
        }

        private static string Call(Func<object> f)
        {
            object r = Safe(f);
            return r is Dictionary<string, object> d ? Convert.ToString(d["text"]) : Convert.ToString(r) ?? "null";
        }
    }
}
