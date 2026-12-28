// Чтение нативных связей маркеров: внутреннее хранилище атрибутов (McAttribut: IdFrom/strTag/strPropName/lFlags/lData)
// через reflection (в .NET API getAtributesStore не экспортирован) и ReferenceInfo (McDbObject.GetReferences).
// Логика согласована с nCAD_Base examples/PRPR_markerField (McUMarkerInternalsProbe, McUMarkerFeedBackReader).
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using Multicad;
using Multicad.DatabaseServices;
using Multicad.Symbols;

namespace SpdsApiNc
{
    internal static class MarkerLinks
    {
        private const int MaxDepth = 5;
        private const int MaxNodes = 500;
        private sealed class RefEq : IEqualityComparer<object>
        {
            public static readonly RefEq Instance = new RefEq();
            public new bool Equals(object x, object y) => ReferenceEquals(x, y);
            public int GetHashCode(object o) => System.Runtime.CompilerServices.RuntimeHelpers.GetHashCode(o);
        }

        public static List<object> ReadAll(McObjectId id)
        {
            var list = new List<Dictionary<string, object>>();
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            void Add(Dictionary<string, object> d)
            {
                string key = $"{d["dest"]}|{d["sourceId"]}|{d["sourceProp"]}";
                if (seen.Add(key)) list.Add(d);
            }
            try
            {
                foreach (var d in ReadNativeBindings(id)) Add(d);
                foreach (var d in ReadReferenceLinks(id)) Add(d);
            }
            catch { }
            return list.Cast<object>().ToList();
        }

        public static List<Dictionary<string, object>> ReadNativeBindings(McObjectId id)
        {
            var result = new List<Dictionary<string, object>>();
            var parsedTags = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            try
            {
                var obj = id.GetObject();
                var marker = obj as McUMarker;
                if (marker == null) return result;
                var roots = new List<object> { marker };
                if (marker.DbEntity != null) roots.Add(marker.DbEntity);
                var visited = new HashSet<object>(RefEq.Instance);
                int nodes = 0;
                foreach (var root in roots)
                {
                    Walk(root, 0, visited, ref nodes, item =>
                    {
                        var link = ParseBinding(item);
                        if (link == null) return;
                        string dest = Convert.ToString(link["dest"]);
                        if (!parsedTags.Add(dest)) return;
                        result.Add(link);
                    });
                }
            }
            catch { }
            return result;
        }

        public static List<Dictionary<string, object>> ReadReferenceLinks(McObjectId id)
        {
            var result = new List<Dictionary<string, object>>();
            try
            {
                object obj = id.GetObject();
                McDbEntity dbe = ObjectReader.GetDbEntity(id) ?? (obj as McEntity)?.DbEntity;
                var dbo = dbe as McDbObject;
                if (dbo == null) return result;
                var refs = dbo.GetReferences();
                if (refs == null) return result;
                foreach (KeyValuePair<uint, ReferenceInfo> entry in refs)
                {
                    var info = entry.Value;
                    if (info.SourceObjectId.IsNull) continue;
                    if (string.IsNullOrWhiteSpace(info.TargetPropertyName) || string.IsNullOrWhiteSpace(info.SourcePropertyName)) continue;
                    result.Add(new Dictionary<string, object>
                    {
                        ["dest"] = info.TargetPropertyName.Trim(),
                        ["sourceId"] = ObjectReader.Handle(info.SourceObjectId),
                        ["sourceProp"] = info.SourcePropertyName.Trim(),
                        ["feedType"] = 2,
                        ["propertyType"] = (int)info.SourcePropertyType,
                        ["method"] = "reference",
                        ["refId"] = entry.Key,
                    });
                }
            }
            catch { }
            return result;
        }

        private static void Walk(object node, int depth, HashSet<object> visited, ref int nodes, Action<object> onItem)
        {
            if (node == null || depth > MaxDepth || nodes >= MaxNodes) return;
            if (node is string || node is Type || node.GetType().IsPrimitive || node is decimal || node is DateTime || node is McObjectId) return;
            if (!visited.Add(node)) return;
            if (++nodes > MaxNodes) return;
            if (TryGetMember(node, out _, "IdFrom", "idFrom", "SourceObjectId", "SourceId") ||
                HasMember(node, "strTag", "Tag", "propName", "strPropName"))
                onItem(node);
            if (LooksLikeAttribute(node)) return;
            if (node is IDictionary dict)
            {
                foreach (DictionaryEntry kv in dict) { Walk(kv.Key, depth + 1, visited, ref nodes, onItem); Walk(kv.Value, depth + 1, visited, ref nodes, onItem); }
                return;
            }
            if (node is IEnumerable en)
            {
                int guard = 0;
                foreach (var item in en)
                {
                    if (guard++ > 600) break;
                    if (item != null) Walk(item, depth + 1, visited, ref nodes, onItem);
                }
                return;
            }
            int count = GetInt(node, 0, "Count", "Length", "Size", "m_nSize");
            if (count > 0 && count < 600)
            {
                var idx = node.GetType().GetProperty("Item", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic, null, null, new[] { typeof(int) }, null);
                if (idx != null)
                    for (int i = 0; i < count; i++)
                    {
                        object item = null;
                        try { item = idx.GetValue(node, new object[] { i }); } catch { }
                        if (item != null) Walk(item, depth + 1, visited, ref nodes, onItem);
                    }
            }
            if (depth >= MaxDepth) return;
            Type t = node.GetType();
            foreach (var f in t.GetFields(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic))
            {
                if (!ShouldDescend(f.Name)) continue;
                object v = null; try { v = f.GetValue(node); } catch { }
                if (v != null && !(v is string)) Walk(v, depth + 1, visited, ref nodes, onItem);
            }
            foreach (var p in t.GetProperties(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic))
            {
                if (p.GetIndexParameters().Length != 0 || !ShouldDescend(p.Name)) continue;
                object v = null; try { v = p.GetValue(node); } catch { }
                if (v != null && !(v is string)) Walk(v, depth + 1, visited, ref nodes, onItem);
            }
        }

        private static bool ShouldDescend(string name) =>
            name.IndexOf("Attribut", StringComparison.OrdinalIgnoreCase) >= 0 ||
            name.IndexOf("Attr", StringComparison.OrdinalIgnoreCase) >= 0 ||
            name.IndexOf("Atri", StringComparison.OrdinalIgnoreCase) >= 0 ||
            name.IndexOf("Extended", StringComparison.OrdinalIgnoreCase) >= 0 ||
            name.IndexOf("Store", StringComparison.OrdinalIgnoreCase) >= 0 ||
            name.IndexOf("Marker", StringComparison.OrdinalIgnoreCase) >= 0 ||
            name.IndexOf("Group", StringComparison.OrdinalIgnoreCase) >= 0 ||
            name.IndexOf("Impl", StringComparison.OrdinalIgnoreCase) >= 0 ||
            name.IndexOf("Native", StringComparison.OrdinalIgnoreCase) >= 0 ||
            name.IndexOf("Data", StringComparison.OrdinalIgnoreCase) >= 0 ||
            name.IndexOf("m_p", StringComparison.OrdinalIgnoreCase) >= 0;

        private static bool LooksLikeAttribute(object item)
        {
            string tag = GetString(item, "strTag", "Tag", "strName", "Name");
            var oid = GetOid(item, "IdFrom", "idFrom");
            return !string.IsNullOrWhiteSpace(tag) && !oid.IsNull;
        }

        private static Dictionary<string, object> ParseBinding(object item)
        {
            try
            {
                var oid = GetOid(item, "IdFrom", "idFrom", "SourceObjectId", "SourceId");
                if (oid.IsNull) return null;
                long srcHandle = ObjectReader.Handle(oid);
                if (srcHandle == 0) return null;
                string dest = GetString(item, "strTag", "Tag", "strName", "Name");
                if (string.IsNullOrWhiteSpace(dest)) return null;
                string srcProp = GetString(item, "propName", "PropName", "strPropName", "PropertyName", "SourcePropertyName");
                if (string.IsNullOrWhiteSpace(srcProp)) srcProp = dest;
                int propType = GetInt(item, 0x2000, "PropertyType", "propType", "iPropType", "SourcePropertyType");
                int feedType = GetInt(item, -1, "iFeedType", "FeedType", "FeedBackType");
                int lData = GetInt(item, 0, "lData", "Data");
                int flags = GetInt(item, 0, "lFlags", "Flags", "flags");
                int resolved = 2;
                if (feedType == 1 || lData == 1 || (flags & 0x8) != 0) resolved = 1;
                return new Dictionary<string, object>
                {
                    ["dest"] = dest.Trim(),
                    ["sourceId"] = srcHandle,
                    ["sourceProp"] = srcProp.Trim(),
                    ["feedType"] = resolved,
                    ["propertyType"] = propType,
                    ["method"] = "native-feedback",
                };
            }
            catch { return null; }
        }

        private static object GetMember(object o, params string[] names)
        {
            if (o == null) return null;
            var t = o.GetType();
            foreach (string n in names)
            {
                try
                {
                    var p = t.GetProperty(n, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
                    if (p != null && p.GetIndexParameters().Length == 0) return p.GetValue(o);
                    var f = t.GetField(n, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
                    if (f != null) return f.GetValue(o);
                }
                catch { }
            }
            return null;
        }

        private static bool TryGetMember(object o, out object value, params string[] names)
        {
            value = GetMember(o, names);
            return value != null;
        }

        private static bool HasMember(object o, params string[] names) => GetMember(o, names) != null;

        private static string GetString(object o, params string[] names) => Convert.ToString(GetMember(o, names));

        private static int GetInt(object o, int def, params string[] names)
        {
            object v = GetMember(o, names);
            if (v == null) return def;
            try { return Convert.ToInt32(v, System.Globalization.CultureInfo.InvariantCulture); } catch { return def; }
        }

        private static McObjectId GetOid(object o, params string[] names)
        {
            object v = GetMember(o, names);
            if (v is McObjectId mid) return mid;
            return default(McObjectId);
        }
    }
}
