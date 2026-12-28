// Ядро реверс-инжиниринга: перечисление, классификация и чтение объектов DWG.
// Видит объекты PROM (McParametricObject/CustomEntity), штатные СПДС
// (McUMarker/McTable/McGroup/McFormat) и обычные примитивы (McEntity).
//
// Уверенные вызовы SDK — напрямую; НЕуверенные сигнатуры (bounds, ReferenceItems,
// ячейки таблиц, члены групп, ExValue-перечисление) — через рефлексию (Refl),
// чтобы плагин собирался и в рантайме отдавал то, что реально доступно в SDK 26.0.
// Места, требующие сверки при сборке, помечены [SDK?].
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using Multicad;
using Multicad.DatabaseServices;
using Multicad.Geometry;

namespace SpdsApiNc
{
    internal static class ObjectReader
    {
        // ---- Перечисление -------------------------------------------------------
        // [SDK?] Способ обхода объektов листа. Централизовано: правится в одном месте.
        internal static List<McObjectId> EnumerateIds()
        {
            return EnumerateIds(false);
        }

        /// <summary>Обход объектов: текущий лист или весь документ (все листы).</summary>
        public static List<McObjectId> EnumerateIds(bool wholeDocument)
        {
            var ids = new List<McObjectId>();
            try
            {
                // Прямой паттерн PROM PromProektorApi.FindObjects (Multicad.DatabaseServices.ObjectFilter):
                ObjectFilter filter = ObjectFilter.Create();
                filter.AllObjects = true;                 // все типы; область по умолчанию — текущий лист
                if (wholeDocument)
                {
                    try { typeof(ObjectFilter).GetMethod("SetCurrentDocument", Type.EmptyTypes)?.Invoke(filter, null); } catch { }
                }
                var got = filter.GetObjects();
                if (got != null) foreach (var mid in got) ids.Add(mid);
            }
            catch { }
            return ids;
        }

        /// <summary>Параметрические объекты указанного класса по всему документу.</summary>
        public static List<McObjectId> FindParametric(string classNameContains, bool wholeDocument)
        {
            var result = new List<McObjectId>();
            foreach (var id in EnumerateIds(wholeDocument))
            {
                object o = null;
                try { o = id.GetObject(); } catch { }
                if (!(o is Multicad.Objects.McParametricObject p)) continue;
                string name = null;
                try { name = p.ClassName; } catch { }
                if (name == null || name.IndexOf(classNameContains, StringComparison.OrdinalIgnoreCase) < 0) continue;
                result.Add(id);
            }
            return result;
        }

        /// <summary>Диагностика перечисления (для /api/debug): что реально возвращает SDK.</summary>
        public static Dictionary<string, object> Diag()
        {
            var d = new Dictionary<string, object>();
            try { d["objectFilterType"] = typeof(ObjectFilter).FullName; } catch (Exception ex) { d["typeErr"] = ex.Message; }
            // текущий лист
            try
            {
                ObjectFilter f = ObjectFilter.Create(); f.AllObjects = true;
                var got = f.GetObjects();
                d["currentSheetCount"] = got != null ? got.Count : -1;
            }
            catch (Exception ex) { d["currentSheetErr"] = ex.Message; }
            // весь текущий документ (все листы)
            try
            {
                ObjectFilter f = ObjectFilter.Create(); f.AllObjects = true;
                try { typeof(ObjectFilter).GetMethod("SetCurrentDocument", Type.EmptyTypes)?.Invoke(f, null); } catch { }
                var got = f.GetObjects();
                d["currentDocCount"] = got != null ? got.Count : -1;
            }
            catch (Exception ex) { d["currentDocErr"] = ex.Message; }
            // активный документ
            try
            {
                var dm = HostMgd.ApplicationServices.Application.DocumentManager;
                d["activeDoc"] = dm != null && dm.MdiActiveDocument != null ? dm.MdiActiveDocument.Name : "(нет)";
            }
            catch (Exception ex) { d["docErr"] = ex.Message; }
            return d;
        }

        // ---- Классификация ------------------------------------------------------
        public static string Kind(McObjectId id)
        {
            try
            {
                if (Is(id, "Multicad.Symbols.Tables.McTable")) return "table";
                if (Is(id, "Multicad.Symbols.McGroup")) return "group";
                if (Is(id, "Multicad.Symbols.McFormat")) return "format";
                if (Is(id, "Multicad.Symbols.McUMarker")) return "marker";
                if (Is(id, "McConnection.McTraceObj2")) return "trace";
                if (Is(id, "Multicad.Symbols.McNotePosition") ||
                    Is(id, "Multicad.Symbols.McNoteLinearMark") ||
                    Is(id, "Multicad.Symbols.McNote")) return "note";
                if (Is(id, "Multicad.Objects.McParametricObject")) return "parametric";
                if (Is(id, "Multicad.CustomObjectBase.McCustomNativeBase")) return "custom";
                if (Is(id, "Multicad.DatabaseServices.McEntity")) return "entity";
            }
            catch { }
            return "object";
        }

        public static bool IsCustomOrParam(McObjectId id)
            => Is(id, "Multicad.Objects.McParametricObject")
            || Is(id, "Multicad.CustomObjectBase.McCustomNativeBase");

        public static string ClassName(McObjectId id)
        {
            // 1) попытка прочитать "класс" СПДС из свойств; 2) .NET-тип
            try
            {
                var obj = id.GetObject();
                if (obj != null)
                {
                    // известные строковые обозначения класса (скрипт-объекты)
                    foreach (var key in new[] { "ClassName", "strTheName", "strPartName", "PartType" })
                    {
                        var v = TryGet(obj, key);
                        if (v is string s && s.Length > 0) return s;
                    }
                    return obj.GetType().FullName;
                }
            }
            catch { }
            return "?";
        }

        // ---- Высокоуровневые ответы --------------------------------------------
        public static Dictionary<string, object> State()
        {
            var ids = EnumerateIds();
            return new Dictionary<string, object>
            {
                ["ready"] = true,
                ["sheetObjectCount"] = ids.Count,
            };
        }

        public static Dictionary<string, object> FindObjects(string classContains, string kind)
        {
            var list = new List<object>();
            foreach (var id in EnumerateIds())
            {
                string cls = ClassName(id);
                string k = Kind(id);
                if (!string.IsNullOrEmpty(classContains) &&
                    (cls == null || cls.IndexOf(classContains, StringComparison.OrdinalIgnoreCase) < 0)) continue;
                if (!string.IsNullOrEmpty(kind) && !string.Equals(k, kind, StringComparison.OrdinalIgnoreCase)) continue;
                list.Add(new Dictionary<string, object>
                {
                    ["id"] = Handle(id),
                    ["className"] = cls,
                    ["kind"] = k,
                    ["isCustom"] = IsCustomOrParam(id),
                });
            }
            return new Dictionary<string, object> { ["count"] = list.Count, ["objects"] = list };
        }

        public static Dictionary<string, object> GetObject(long handle, bool withProps = true)
        {
            var id = FromHandle(handle);
            var res = new Dictionary<string, object>
            {
                ["id"] = handle,
                ["className"] = ClassName(id),
                ["kind"] = Kind(id),
                ["bounds"] = Bounds(id),
            };
            if (withProps) res["properties"] = ReadAllProps(id);
            var k = (string)res["kind"];
            if (k == "parametric" || k == "custom") res["params"] = ReadParams(id);
            if (k == "group") res["members"] = GroupMembers(id);
            if (k == "table") res["table"] = ReadTable(id);
            res["connected"] = Connected(id);
            // attr-level FeedBack (McProperty IdFrom) — только для маркеров; иначе пусто
            if (k == "marker")
            {
                res["feedbackLinks"] = ReadFeedBackLinks(id);
                // формулы / AutoCalc / паттерны — без тяжёлого geometry
                try
                {
                    var logic = MarkerLogicReader.ReadMarkerLogic(handle);
                    if (logic.ContainsKey("fields")) res["markerFields"] = logic["fields"];
                    if (logic.ContainsKey("formulas")) res["formulas"] = logic["formulas"];
                    if (logic.ContainsKey("summary")) res["markerSummary"] = logic["summary"];
                    if (logic.ContainsKey("infoRows")) res["infoRows"] = logic["infoRows"];
                }
                catch { }
            }
            // примитивы GeometryCache в МСК (для точного SVG)
            res["geometry"] = ReadGeometry(id);
            return res;
        }

        /// <summary>
        /// Снимает примитивы из McEntity.GeometryCache, переносит ECS→ГСК.
        /// Паттерн как PRPR_API.GEOMETRY_API: clone EntityGeometry + TransformBy(GetECS).
        /// </summary>
        public static List<object> ReadGeometry(McObjectId id)
        {
            var list = new List<object>();
            try
            {
                McEntity ent = id.GetObjectOfType<McEntity>();
                if (ent == null) return list;

                List<EntityGeometry> cache = null;
                try { cache = ent.GeometryCache; } catch { }
                if (cache == null || cache.Count == 0) return list;

                Matrix3d ecs = Matrix3d.Identity;
                try { ent.GetECS(out ecs); } catch { }

                const int samples = 32;
                for (int i = 0; i < cache.Count; i++)
                {
                    EntityGeometry src = cache[i];
                    if (src == null) continue;

                    EntityGeometry g;
                    try
                    {
                        g = new EntityGeometry(src);
                        g.TransformBy(ecs);
                    }
                    catch
                    {
                        g = src;
                    }

                    var item = DescribePrimitive(g, i, samples);
                    if (item != null) list.Add(item);
                }
            }
            catch { }
            return list;
        }

        private static Dictionary<string, object> DescribePrimitive(EntityGeometry g, int index, int samples)
        {
            if (g == null) return null;
            var dto = new Dictionary<string, object>
            {
                ["index"] = index,
                ["type"] = "?",
                ["points"] = new List<object>(),
            };
            try { dto["type"] = g.GeometryType.ToString(); } catch { }
            try { dto["color"] = g.Color.ToString(); } catch { }
            try { dto["weight"] = g.Weight; } catch { }
            try { dto["lineType"] = g.LineTypeName; } catch { }
            try { dto["layer"] = g.Layer; } catch { }
            try { dto["gsMarker"] = g.GSMarker; } catch { }

            try
            {
                BoundBlock bb = g.BndBlock;
                dto["bounds"] = new[] {
                    bb.MinPoint.X, bb.MinPoint.Y, bb.MinPoint.Z,
                    bb.MaxPoint.X, bb.MaxPoint.Y, bb.MaxPoint.Z
                };
            }
            catch { }

            var pts = new List<object>();
            try
            {
                switch (g.GeometryType)
                {
                    case EntityGeomType.kText:
                        {
                            TextGeom t = g.Text;
                            if (t != null)
                            {
                                dto["text"] = t.Text;
                                dto["height"] = t.Height;
                                try { dto["textScale"] = t.Scale; } catch { }
                                try { dto["textWidth"] = t.Width; } catch { }
                                try { dto["horizAlign"] = t.HorizAlign.ToString(); } catch { }
                                try { dto["vertAlign"] = t.VertAlign.ToString(); } catch { }
                                try
                                {
                                    Vector3d dir = t.Direction;
                                    dto["direction"] = new Dictionary<string, object>
                                    {
                                        ["x"] = dir.X, ["y"] = dir.Y, ["z"] = dir.Z
                                    };
                                }
                                catch { }
                                AddPt3(pts, t.Origin);
                            }
                            break;
                        }
                    case EntityGeomType.kLine:
                        {
                            LineSeg3d seg = g.LineSeg;
                            if (seg != null)
                            {
                                AddPt3(pts, seg.StartPoint);
                                AddPt3(pts, seg.EndPoint);
                            }
                            break;
                        }
                    case EntityGeomType.kPolyline:
                        {
                            Polyline3d pl = g.Polyline;
                            if (pl?.Points != null)
                            {
                                try { dto["closed"] = pl.Closed; } catch { }
                                foreach (Point3d p in pl.Points) AddPt3(pts, p);
                            }
                            break;
                        }
                    case EntityGeomType.kCircArc:
                        {
                            CircArc3d arc = g.CircArc;
                            if (arc != null)
                            {
                                AddPt3(pts, arc.Center);
                                try { dto["radius"] = arc.Radius; } catch { }
                                // полный контур окружности/дуги — сэмплы
                                Curve3d curve = g.AsCurve();
                                if (curve != null)
                                {
                                    List<Point3d> samp;
                                    curve.GetSamplePoints(samples, out samp);
                                    if (samp != null)
                                    {
                                        pts.Clear();
                                        foreach (Point3d p in samp) AddPt3(pts, p);
                                        dto["note"] = "circArc samples=" + samples;
                                    }
                                }
                            }
                            break;
                        }
                    default:
                        {
                            Curve3d curve = g.AsCurve();
                            if (curve != null)
                            {
                                List<Point3d> samp;
                                curve.GetSamplePoints(samples, out samp);
                                if (samp != null)
                                {
                                    foreach (Point3d p in samp) AddPt3(pts, p);
                                    dto["note"] = "curve samples=" + samples;
                                }
                            }
                            break;
                        }
                }
            }
            catch (Exception ex)
            {
                dto["note"] = "разбор: " + ex.Message;
            }

            dto["points"] = pts;
            return dto;
        }

        private static void AddPt3(List<object> pts, Point3d p)
        {
            pts.Add(new Dictionary<string, object>
            {
                ["x"] = p.X,
                ["y"] = p.Y,
                ["z"] = p.Z,
            });
        }

        /// <summary>
        /// Зонд SetFeedBackAtribute через McProperty (как PRPR_markerField MarkerMcPropertyLinkReader).
        /// getAtributesStore в .NET не экспортирован — ищем IdFrom/strPropName в дереве McProperty.
        /// </summary>
        public static List<object> ReadFeedBackLinks(McObjectId id)
        {
            var result = new List<object>();
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            try
            {
                object dbe = GetDbEntity(id) ?? TryGet(id.GetObject(), "DbEntity");
                if (dbe == null) return result;

                // McDbEntity.GetProperties(PropertyType) для всех enum-значений — через рефлексию
                var getProps = dbe.GetType().GetMethod("GetProperties", new[] { FindType("Multicad.DatabaseServices.McProperties+PropertyType") ?? FindTypeByName("PropertyType") });
                // fallback: Object/System/Custom bags → GetProps() already used; walk each McProperty
                foreach (var bag in new[] { "ObjectProperties", "SystemProperties", "CustomProperties" })
                {
                    var coll = TryGet(dbe, bag);
                    var props = TryCall(coll, "GetProps") as IEnumerable;
                    if (props == null) continue;
                    foreach (var prop in props)
                    {
                        if (prop == null) continue;
                        string destTag = TryGet(prop, "Name") as string;
                        if (string.IsNullOrEmpty(destTag)) continue;
                        AddFeedBackLinksFrom(prop, destTag, result, seen);
                    }
                }

                // также PropertyType enum GetProperties, если доступен
                var ptType = FindType("Multicad.DatabaseServices.McProperties+PropertyType")
                             ?? FindTypeByName("PropertyType");
                var getByType = dbe.GetType().GetMethod("GetProperties", new[] { ptType ?? typeof(int) });
                if (getByType != null && ptType != null && ptType.IsEnum)
                {
                    foreach (var ev in Enum.GetValues(ptType))
                    {
                        try
                        {
                            var mcProps = getByType.Invoke(dbe, new[] { ev });
                            var list = TryCall(mcProps, "GetProps") as IEnumerable;
                            if (list == null) continue;
                            foreach (var prop in list)
                            {
                                string destTag = TryGet(prop, "Name") as string;
                                if (string.IsNullOrEmpty(destTag)) continue;
                                AddFeedBackLinksFrom(prop, destTag, result, seen);
                            }
                        }
                        catch { }
                    }
                }
            }
            catch { }
            try
            {
                foreach (var raw in MarkerLinks.ReadAll(id))
                {
                    var link = raw as Dictionary<string, object>;
                    if (link == null) continue;
                    string key = $"{link["dest"]}|{link["sourceId"]}|{link["sourceProp"]}";
                    if (!seen.Add(key)) continue;
                    result.Add(link);
                }
            }
            catch { }
            return result;
        }

        private static void AddFeedBackLinksFrom(object prop, string destTag, List<object> result, HashSet<string> seen)
        {
            void Add(Dictionary<string, object> link)
            {
                if (link == null) return;
                string key = $"{link["dest"]}|{link["sourceId"]}|{link["sourceProp"]}";
                if (seen.Add(key)) result.Add(link);
            }
            Add(WalkPropertyForFeedBack(prop, destTag));
            try
            {
                // SetFeedBackAtribute хранит запись McAttribut в McProperty.ExtendedAtributes (одна t в «Atributes»!)
                object ext = TryGet(prop, "ExtendedAtributes");
                if (ext == null) return;
                if (ext is IEnumerable en && !(ext is string))
                    foreach (var item in en) Add(WalkPropertyForFeedBack(item, destTag));
                else Add(WalkPropertyForFeedBack(ext, destTag));
            }
            catch { }
        }

        private static Dictionary<string, object> WalkPropertyForFeedBack(object prop, string destTag)
        {
            var visited = new HashSet<object>(ReferenceEqualityComparer.Instance);
            var queue = new Queue<(object node, int depth)>();
            queue.Enqueue((prop, 0));
            int scanned = 0;
            while (queue.Count > 0 && scanned < 80)
            {
                var (node, depth) = queue.Dequeue();
                if (node == null || node is string || depth > 6) continue;
                if (!visited.Add(node)) continue;
                scanned++;

                long srcHandle = 0;
                string srcProp = null;
                string tag = null;
                int feedType = -1;
                try
                {
                    foreach (var name in new[] { "IdFrom", "idFrom", "SourceObjectId", "SourceId" })
                    {
                        var v = TryGet(node, name) ?? TryGetField(node, name);
                        if (v is McObjectId mid) { srcHandle = Handle(mid); if (srcHandle != 0) break; }
                    }
                    foreach (var name in new[] { "SourcePropertyName", "strPropName", "PropName", "PropertyName" })
                    {
                        var v = (TryGet(node, name) ?? TryGetField(node, name)) as string;
                        if (!string.IsNullOrEmpty(v)) { srcProp = v; break; }
                    }
                    foreach (var name in new[] { "Tag", "strTag", "Name", "strName" })
                    {
                        var v = (TryGet(node, name) ?? TryGetField(node, name)) as string;
                        if (!string.IsNullOrEmpty(v)) { tag = v; break; }
                    }
                    foreach (var name in new[] { "iFeedType", "FeedType", "FeedBackType", "m_iFeedType", "lData", "m_lData" })
                    {
                        var v = TryGet(node, name) ?? TryGetField(node, name);
                        if (v == null) continue;
                        try { int n = Convert.ToInt32(v); if (n == 1 || n == 2) { feedType = n; break; } } catch { }
                    }
                }
                catch { }

                if (srcHandle != 0)
                {
                    return new Dictionary<string, object>
                    {
                        ["dest"] = string.IsNullOrEmpty(tag) ? destTag : tag,
                        ["sourceId"] = srcHandle,
                        ["sourceProp"] = string.IsNullOrEmpty(srcProp) ? destTag : srcProp,
                        ["feedType"] = feedType > 0 ? feedType : 2, // 1=TwoWay, 2=OneWay
                        ["method"] = "mcproperty",
                    };
                }

                if (depth >= 6) continue;
                Type t = node.GetType();
                if (t.IsPrimitive || node is decimal || node is DateTime) continue;
                try
                {
                    foreach (var f in t.GetFields(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic))
                    {
                        if (!FeedBackNameInteresting(f.Name)) continue;
                        object child = null;
                        try { child = f.GetValue(node); } catch { }
                        if (child != null && !(child is string)) queue.Enqueue((child, depth + 1));
                    }
                    foreach (var p in t.GetProperties(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic))
                    {
                        if (p.GetIndexParameters().Length > 0) continue;
                        if (!FeedBackNameInteresting(p.Name)) continue;
                        object child = null;
                        try { child = p.GetValue(node); } catch { }
                        if (child != null && !(child is string)) queue.Enqueue((child, depth + 1));
                    }
                }
                catch { }
            }
            return null;
        }

        private static bool FeedBackNameInteresting(string name) =>
            name.IndexOf("Attribut", StringComparison.OrdinalIgnoreCase) >= 0
            || name.IndexOf("Attr", StringComparison.OrdinalIgnoreCase) >= 0
            || name.IndexOf("Atri", StringComparison.OrdinalIgnoreCase) >= 0
            || name.IndexOf("Feed", StringComparison.OrdinalIgnoreCase) >= 0
            || name.IndexOf("Source", StringComparison.OrdinalIgnoreCase) >= 0
            || name.IndexOf("Id", StringComparison.OrdinalIgnoreCase) >= 0
            || name.IndexOf("Prop", StringComparison.OrdinalIgnoreCase) >= 0
            || name.IndexOf("Extended", StringComparison.OrdinalIgnoreCase) >= 0
            || name.IndexOf("m_", StringComparison.OrdinalIgnoreCase) >= 0
            || name.IndexOf("Flag", StringComparison.OrdinalIgnoreCase) >= 0
            || name.IndexOf("Data", StringComparison.OrdinalIgnoreCase) >= 0;

        private static object TryGetField(object o, string name)
        {
            if (o == null) return null;
            try
            {
                var f = o.GetType().GetField(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
                return f?.GetValue(o);
            }
            catch { return null; }
        }

        // ReferenceEquality для обхода графа McProperty
        private sealed class ReferenceEqualityComparer : IEqualityComparer<object>
        {
            public static readonly ReferenceEqualityComparer Instance = new ReferenceEqualityComparer();
            public new bool Equals(object x, object y) => ReferenceEquals(x, y);
            public int GetHashCode(object obj) => System.Runtime.CompilerServices.RuntimeHelpers.GetHashCode(obj);
        }

        // ---- Универсальное чтение свойств (любой объект) -----------------------
        // 1) McDbEntity.Object/System/CustomProperties.GetProps() — канон для McUMarker
        //    (см. examples/PRPR_markerField ObjectPropertyCatalog; GetProperties(ref bool)
        //    у маркера часто пустой → подписи в графе были «McUMarker»).
        // 2) fallback: GetProperties(ref bool) для custom/parametric.
        public static List<object> ReadAllProps(McObjectId id)
        {
            var result = new List<object>();
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            void Add(string name, string disp, object val, string bag)
            {
                string key = name ?? disp;
                if (string.IsNullOrEmpty(key) || !seen.Add(key)) return;
                if (key.StartsWith("_")) return;
                result.Add(new Dictionary<string, object>
                {
                    ["name"] = name,
                    ["displayName"] = disp,
                    ["value"] = val?.ToString(),
                    ["bag"] = bag,
                });
            }

            // --- путь A: McEntity.DbEntity → *Properties.GetProps() / GetNames() ---
            try
            {
                object dbe = GetDbEntity(id);
                if (dbe == null)
                {
                    var obj0 = id.GetObject();
                    dbe = TryGet(obj0, "DbEntity");
                }
                if (dbe != null)
                {
                    foreach (var bag in new[] { "ObjectProperties", "SystemProperties", "CustomProperties" })
                    {
                        var coll = TryGet(dbe, bag);
                        if (coll == null) continue;
                        var props = TryCall(coll, "GetProps") as IEnumerable;
                        if (props != null)
                        {
                            foreach (var p in props)
                            {
                                try
                                {
                                    string name = TryGet(p, "Name") as string;
                                    string disp = TryGet(p, "DisplayName") as string;
                                    object val = TryCall(p, "GetValue") ?? TryGet(p, "Value");
                                    Add(name, disp, val, bag);
                                }
                                catch { }
                            }
                        }
                        // fallback имён, если GetProps пуст
                        if (result.Count == 0 || bag == "ObjectProperties")
                        {
                            var names = TryCall(coll, "GetNames") as IEnumerable;
                            if (names != null)
                                foreach (var n in names)
                                {
                                    try
                                    {
                                        string name = n?.ToString();
                                        if (string.IsNullOrEmpty(name) || seen.Contains(name)) continue;
                                        object val = null;
                                        try
                                        {
                                            // indexer ObjectProperties[name]
                                            var idx = coll.GetType().GetProperty("Item");
                                            if (idx != null) val = idx.GetValue(coll, new object[] { name });
                                        }
                                        catch { }
                                        Add(name, name, val, bag + "/names");
                                    }
                                    catch { }
                                }
                        }
                    }
                }
            }
            catch { }

            if (result.Count > 0) return result;

            // --- путь B: GetProperties(ref bool) — custom / parametric ---
            try
            {
                var obj = id.GetObject();
                if (obj == null) return result;
                var m = obj.GetType().GetMethod("GetProperties", new[] { typeof(bool).MakeByRefType() });
                if (m == null) return result;
                var args = new object[] { false };
                var props = m.Invoke(obj, args) as IEnumerable;
                if (props == null) return result;
                foreach (var p in props)
                {
                    try
                    {
                        string name = TryGet(p, "Name") as string;
                        string disp = TryGet(p, "DisplayName") as string;
                        object val = TryGet(p, "Value") ?? TryCall(p, "GetValue");
                        Add(name, disp, val, "GetProperties");
                    }
                    catch { }
                }
            }
            catch { }
            return result;
        }

        // ---- Параметры скрипт-объекта (ExValue Public/Protected) ----------------
        public static Dictionary<string, object> ReadParams(McObjectId id)
        {
            var dict = new Dictionary<string, object>();
            try
            {
                var par = id.GetObject(); // McParametricObject
                if (par is Multicad.Objects.McParametricObject native)
                {
                    foreach (var ex in native.Public.ToList())
                        dict[ex.Name] = Convert.ToString(ex.Value);
                    foreach (var ex in native.Protected.ToList())
                        dict[ex.Name] = Convert.ToString(ex.Value);
                    return dict;
                }
                foreach (var section in new[] { "Public", "Protected" })
                {
                    var coll = TryGet(par, section) as IEnumerable; // ExValueCollection
                    if (coll == null) continue;
                    foreach (var ex in coll)
                    {
                        try
                        {
                            string name = TryGet(ex, "Name") as string;
                            object val = TryGet(ex, "Value");
                            if (!string.IsNullOrEmpty(name)) dict[name] = val?.ToString();
                        }
                        catch { }
                    }
                }
            }
            catch { }
            return dict;
        }

        // ---- Связи (ReferenceItems) --------------------------------------------
        public static List<object> Connected(McObjectId id)
        {
            // Дампим ВСЕ публичные члены каждого McReferenceItem (структура не описана в xml).
            // id соседа = член типа McObjectId с хэндлом, отличным от своего.
            var list = new List<object>();
            try
            {
                long self = Handle(id);
                var dbe = GetDbEntity(id);
                if (dbe == null) return list;
                var refs = dbe.ReferenceItems as IEnumerable;
                if (refs == null) return list;
                foreach (var r in refs)
                {
                    if (r == null) continue;
                    var item = new Dictionary<string, object>();
                    foreach (var p in r.GetType().GetProperties(BindingFlags.Public | BindingFlags.Instance))
                    {
                        try
                        {
                            if (p.GetIndexParameters().Length > 0) continue;
                            object v = p.GetValue(r);
                            if (v is McObjectId moid) item[p.Name] = Handle(moid);
                            else item[p.Name] = v?.ToString();
                        }
                        catch { }
                    }
                    // удобное поле "to" — первый сосед (McObjectId != self)
                    foreach (var kv in item)
                        if (kv.Value is long hv && hv != 0 && hv != self) { item["to"] = hv; break; }
                    list.Add(item);
                }
            }
            catch { }
            return list;
        }

        // ---- Группа: члены ------------------------------------------------------
        public static List<object> GroupMembers(McObjectId id)
        {
            var list = new List<object>();
            try
            {
                var grp = id.GetObject(); // McGroup
                // McGroup.GetObjects(out List<McObjectId>)
                var m = grp.GetType().GetMethod("GetObjects");
                if (m != null)
                {
                    var args = new object[] { null };
                    m.Invoke(grp, args);
                    if (args[0] is IEnumerable en)
                        foreach (var o in en) if (o is McObjectId mid)
                            list.Add(new Dictionary<string, object> { ["id"] = Handle(mid), ["className"] = ClassName(mid) });
                }
            }
            catch { }
            return list;
        }

        // ---- Таблица: ячейки ----------------------------------------------------
        // Канон PROM: McTable.Rows.Count / Columns.Count + GetCellText / GetCellFormula / GetCellValue.
        // Старые RowCount/Cell() на СПДС-таблицах дают 0 — отсюда пустой снимок.
        public static Dictionary<string, object> ReadTable(McObjectId id)
        {
            var res = new Dictionary<string, object>();
            try
            {
                var tbl = id.GetObject(); // McTable
                if (tbl == null) { res["error"] = "null object"; return res; }

                int rows = 0, cols = 0;
                try
                {
                    var rowsObj = TryGet(tbl, "Rows");
                    var colsObj = TryGet(tbl, "Columns");
                    rows = ToInt(TryGet(rowsObj, "Count"));
                    cols = ToInt(TryGet(colsObj, "Count"));
                }
                catch { }
                if (rows <= 0) rows = ToInt(TryGet(tbl, "RowsCount") ?? TryGet(tbl, "RowCount"));
                if (cols <= 0) cols = ToInt(TryGet(tbl, "ColumnsCount") ?? TryGet(tbl, "ColumnCount"));
                // fallback: ObjectProperties numrows/numcols
                if (rows <= 0 || cols <= 0)
                {
                    try
                    {
                        foreach (var item in ReadAllProps(id) ?? new List<object>())
                        {
                            if (item is Dictionary<string, object> d
                                && d.TryGetValue("name", out var nm)
                                && d.TryGetValue("value", out var vv))
                            {
                                string n = nm?.ToString() ?? "";
                                if (rows <= 0 && n.Equals("numrows", StringComparison.OrdinalIgnoreCase))
                                    rows = ToInt(vv);
                                if (cols <= 0 && n.Equals("numcols", StringComparison.OrdinalIgnoreCase))
                                    cols = ToInt(vv);
                            }
                        }
                    }
                    catch { }
                }

                res["rows"] = rows;
                res["cols"] = cols;
                var cells = new List<object>();
                var formulasOnly = new List<object>();
                var reportSources = new List<object>();

                // ReportSource-строки (фильтр отчёта) — важно для угловой спецификации
                try
                {
                    var rowsColl = TryGet(tbl, "Rows") as System.Collections.IEnumerable;
                    if (rowsColl != null)
                    {
                        int ri = 0;
                        foreach (var row in rowsColl)
                        {
                            try
                            {
                                var st = TryGet(row, "SectionType");
                                string stName = st?.ToString() ?? "";
                                if (stName.IndexOf("ReportSource", StringComparison.OrdinalIgnoreCase) >= 0
                                    || stName.IndexOf("Report", StringComparison.OrdinalIgnoreCase) >= 0)
                                {
                                    long rowObjId = 0;
                                    try
                                    {
                                        var oid = TryCall(tbl, "GetRowObject", ri);
                                        if (oid is McObjectId mid) rowObjId = Handle(mid);
                                    }
                                    catch { }
                                    reportSources.Add(new Dictionary<string, object>
                                    {
                                        ["row"] = ri,
                                        ["sectionType"] = stName,
                                        ["objectId"] = rowObjId,
                                    });
                                }
                            }
                            catch { }
                            ri++;
                            if (ri > 2000) break;
                        }
                    }
                }
                catch (Exception ex) { res["reportSourcesError"] = ex.Message; }

                for (int r = 0; r < rows && r < 500; r++)
                {
                    var rowVals = new List<object>();
                    string sectionType = null;
                    try { sectionType = TryCall(tbl, "GetSectionType", r)?.ToString(); } catch { }
                    for (int c = 0; c < cols && c < 80; c++)
                    {
                        string text = null;
                        string formula = null;
                        string value = null;
                        try { text = TryCall(tbl, "GetCellText", r, c)?.ToString(); } catch { }
                        try { formula = TryCall(tbl, "GetCellFormula", r, c)?.ToString(); } catch { }
                        try { value = TryCall(tbl, "GetCellValue", r, c)?.ToString(); } catch { }
                        if (string.IsNullOrEmpty(text) && string.IsNullOrEmpty(value) && string.IsNullOrEmpty(formula))
                        {
                            // legacy probes
                            try
                            {
                                var cell = TryCall(tbl, "Cell", r, c) ?? TryCall(tbl, "GetCell", r, c);
                                if (cell != null)
                                {
                                    text = TryGet(cell, "Text")?.ToString() ?? TryGet(cell, "Value")?.ToString();
                                    formula = TryGet(cell, "ValueFormula")?.ToString() ?? TryGet(cell, "Formula")?.ToString();
                                }
                            }
                            catch { }
                        }
                        var cellObj = new Dictionary<string, object>
                        {
                            ["text"] = text,
                            ["value"] = value,
                            ["formula"] = formula,
                        };
                        if (!string.IsNullOrEmpty(sectionType) && c == 0)
                            cellObj["sectionType"] = sectionType;
                        rowVals.Add(cellObj);
                        if (!string.IsNullOrWhiteSpace(formula))
                        {
                            formulasOnly.Add(new Dictionary<string, object>
                            {
                                ["r"] = r, ["c"] = c,
                                ["addr"] = ColName(c) + (r + 1).ToString(),
                                ["text"] = text,
                                ["value"] = value,
                                ["formula"] = formula,
                                ["sectionType"] = sectionType,
                            });
                        }
                    }
                    cells.Add(rowVals);
                }
                res["cells"] = cells;
                res["formulas"] = formulasOnly;
                res["reportSources"] = reportSources;
            }
            catch (Exception ex)
            {
                res["error"] = ex.Message;
            }
            return res;
        }

        private static string ColName(int index)
        {
            // 0 -> A, 25 -> Z, 26 -> AA
            int n = index;
            var chars = new System.Collections.Generic.Stack<char>();
            do
            {
                chars.Push((char)('A' + (n % 26)));
                n = n / 26 - 1;
            } while (n >= 0);
            return new string(chars.ToArray());
        }

        private static T Safe<T>(Func<T> f)
        {
            try { return f(); } catch { return default; }
        }

        // ---- Габариты -----------------------------------------------------------
        public static Dictionary<string, object> Bounds(McObjectId id)
        {
            try
            {
                var dbe = GetDbEntity(id);
                if (dbe == null) return null;
                object ext = dbe.BoundingBox;   // McDbEntity.BoundingBox → BoundBlock3d
                if (ext == null) return null;
                // BoundBlock3d: BasePoint + Size, либо MinPoint/MaxPoint
                var bp = TryGet(ext, "BasePoint") ?? TryGet(ext, "MinPoint");
                var sz = TryGet(ext, "Size");
                var mp = TryGet(ext, "MaxPoint");
                double minx = Coord(bp, "X"), miny = Coord(bp, "Y"), minz = Coord(bp, "Z");
                double maxx, maxy, maxz;
                if (mp != null) { maxx = Coord(mp, "X"); maxy = Coord(mp, "Y"); maxz = Coord(mp, "Z"); }
                else { maxx = minx + Coord(sz, "X"); maxy = miny + Coord(sz, "Y"); maxz = minz + Coord(sz, "Z"); }
                return new Dictionary<string, object>
                {
                    ["minX"] = minx, ["minY"] = miny, ["minZ"] = minz,
                    ["maxX"] = maxx, ["maxY"] = maxy, ["maxZ"] = maxz,
                    ["cx"] = (minx + maxx) / 2, ["cy"] = (miny + maxy) / 2,
                };
            }
            catch { return null; }
        }

        // ======================= служебное (рефлексия) ==========================
        public static long Handle(McObjectId id)
        {
            try
            {
                var h = TryGet(id, "Handle");
                if (h != null) return Convert.ToInt64(h);
            }
            catch { }
            return 0;
        }

        public static McObjectId FromHandle(long handle)
        {
            // Прямой вызов: перегрузку FromHandle(long) / FromHandle(long, McObjectId)
            // компилятор снимает сам (рефлексия без типов бросала AmbiguousMatchException).
            try { return McObjectId.FromHandle(handle); }
            catch { return default; }
        }

        /// <summary>McDbEntity объекта по id (для BoundingBox / ReferenceItems / свойств).</summary>
        internal static McDbEntity GetDbEntity(McObjectId id)
        {
            try { return id.GetObjectOfType<McDbEntity>(); }
            catch { return null; }
        }

        private static bool Is(McObjectId id, string typeFullName)
        {
            try
            {
                var t = FindType(typeFullName);
                if (t == null) return false;
                var obj = id.GetObject();
                return obj != null && t.IsInstanceOfType(obj);
            }
            catch { return false; }
        }

        private static readonly Dictionary<string, Type> _typeCache = new();
        private static Type FindType(string full)
        {
            if (_typeCache.TryGetValue(full, out var cached)) return cached;
            Type t = Type.GetType(full);
            if (t == null)
                foreach (var asm in AppDomain.CurrentDomain.GetAssemblies())
                {
                    try { t = asm.GetType(full); if (t != null) break; } catch { }
                }
            _typeCache[full] = t;
            return t;
        }

        // Фолбэк: найти тип по КОРОТКОМУ имени в сборках Multicad/mapi (если namespace иной).
        private static Type FindTypeByName(string simpleName)
        {
            foreach (var asm in AppDomain.CurrentDomain.GetAssemblies())
            {
                string an = asm.GetName().Name ?? "";
                if (an.IndexOf("mapi", StringComparison.OrdinalIgnoreCase) < 0 &&
                    an.IndexOf("Multicad", StringComparison.OrdinalIgnoreCase) < 0) continue;
                try
                {
                    foreach (var t in asm.GetTypes())
                        if (t.Name == simpleName) return t;
                }
                catch { }
            }
            return null;
        }

        private static object TryGet(object o, string member)
        {
            if (o == null) return null;
            try
            {
                var p = o.GetType().GetProperty(member, BindingFlags.Public | BindingFlags.Instance);
                if (p != null) return p.GetValue(o);
                var f = o.GetType().GetField(member, BindingFlags.Public | BindingFlags.Instance);
                if (f != null) return f.GetValue(o);
            }
            catch { }
            return null;
        }

        private static void TrySet(object o, string member, object val)
        {
            try { o?.GetType().GetProperty(member)?.SetValue(o, val); } catch { }
        }

        private static object TryCall(object o, string method, params object[] args)
        {
            if (o == null) return null;
            try
            {
                var types = args.Select(a => a?.GetType() ?? typeof(object)).ToArray();
                var m = o.GetType().GetMethod(method, types) ??
                        o.GetType().GetMethod(method, BindingFlags.Public | BindingFlags.Instance);
                return m?.Invoke(o, args);
            }
            catch { return null; }
        }

        private static object CallStatic(Type t, string method, params object[] args)
        {
            if (t == null) return null;
            try
            {
                var m = t.GetMethod(method, BindingFlags.Public | BindingFlags.Static);
                return m?.Invoke(null, args);
            }
            catch { return null; }
        }

        private static double Coord(object pt, string axis)
        {
            var v = TryGet(pt, axis);
            try { return v == null ? 0 : Convert.ToDouble(v, CultureInfo.InvariantCulture); } catch { return 0; }
        }

        private static int ToInt(object o)
        { try { return o == null ? 0 : Convert.ToInt32(o); } catch { return 0; } }
    }
}
