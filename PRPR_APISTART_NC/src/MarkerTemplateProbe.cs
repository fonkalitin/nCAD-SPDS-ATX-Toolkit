// Сырые формулы маркера живут в определении элемента (McStream в Documents.Marker),
// не в вычисленном экземпляре на листе. LoadFromBase поднимает шаблон и часто
// сразу считает значения. DeserializeNewFromBase64String(Documents.Marker.Text)
// ближе к редактору БД: значения-ещё-формулы { iff(...) }.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using Multicad.DatabaseServices;
using Multicad.Symbols;

namespace SpdsApiNc
{
    internal static class MarkerTemplateProbe
    {
        /// <summary>
        /// Десериализация Documents.Marker (строка с '@' или чистый base64) → снимок свойств.
        /// Это путь, которым редактор базы показывает сырые формулы для всех атрибутов.
        /// </summary>
        public static Dictionary<string, object> ProbeFromSerializedMarker(string markerStream)
        {
            var res = new Dictionary<string, object>
            {
                ["mode"] = "deserialize-marker-stream",
                ["streamLen"] = markerStream?.Length ?? 0,
            };
            if (string.IsNullOrWhiteSpace(markerStream))
            {
                res["ok"] = false;
                res["error"] = "пустой stream";
                return res;
            }
            try
            {
                // как в БД: часто с префиксом '@'
                string b64 = markerStream.Trim();
                object ent = null;
                var attempts = new List<object>();
                Exception last = null;
                // Documents.Marker: "@06" + base64(McStream). Живой SerializeToBase64String — без префикса.
                string bare = StripSpdsStreamPrefix(b64);
                res["strippedHead"] = bare.Length > 40 ? bare.Substring(0, 40) : bare;
                while (bare.Length % 4 != 0) bare += "=";

                void Try(string label, Func<object> fn)
                {
                    if (ent != null) return;
                    try
                    {
                        var e = fn();
                        attempts.Add(label + " -> " + (e == null ? "null" : e.GetType().Name));
                        if (e != null) { ent = e; res["deserializeArg"] = label; }
                    }
                    catch (Exception ex)
                    {
                        last = ex;
                        attempts.Add(label + " EX " + ex.GetType().Name + ": " + ex.Message);
                    }
                }

                Try("McEntity-bare", () => McEntity.DeserializeNewFromBase64String(bare));
                Try("McDbEntity-bare", () => McDbEntity.DeserializeNewFromBase64String(bare));
                Try("bytes", () =>
                {
                    byte[] bytes = Convert.FromBase64String(bare);
                    return McEntity.DeserializeNewFromBytes(bytes);
                });
                Try("InitMarker-bare", () =>
                {
                    var m = new McUMarker();
                    m.InitMarker(bare);
                    return m;
                });
                // на случай если InitMarker ждёт префикс как в БД
                Try("InitMarker-raw", () =>
                {
                    var m = new McUMarker();
                    m.InitMarker(b64);
                    return m;
                });

                res["attempts"] = attempts;
                if (ent == null)
                {
                    res["ok"] = false;
                    res["error"] = "Deserialize failed: " + (last?.Message ?? "null entity");
                    return res;
                }

                res["ok"] = true;
                res["className"] = ent.GetType().FullName;
                object dbe = ent as McDbEntity;
                if (dbe == null)
                {
                    try { dbe = ent.GetType().GetProperty("DbEntity")?.GetValue(ent); } catch { }
                }
                var props = ReadBag(dbe);
                var formulas = new List<object>();
                foreach (var raw in props)
                {
                    var p = (Dictionary<string, object>)raw;
                    string val = p["value"]?.ToString();
                    if (!MarkerLogicReader.LooksLikeFormula(val)
                        && (val == null || val.IndexOf("iff", StringComparison.OrdinalIgnoreCase) < 0))
                        continue;
                    var parsed = MarkerLogicReader.ParseFormula(val, p["name"]?.ToString());
                    parsed["source"] = "marker-stream";
                    formulas.Add(parsed);
                }
                res["propertyCount"] = props.Count;
                res["properties"] = props;
                res["formulas"] = formulas;
                res["formulaCount"] = formulas.Count;
                res["harvested"] = HarvestFormulaStrings(ent, 5);
                res["harvestCount"] = ((List<object>)res["harvested"]).Count;
                // сравнение: что уже число, что ещё формула
                res["summary"] = SummarizeFormulaVsValue(props);
                try { (ent as IDisposable)?.Dispose(); } catch { }
                return res;
            }
            catch (Exception ex)
            {
                res["ok"] = false;
                res["error"] = ex.GetType().Name + ": " + ex.Message;
                return res;
            }
        }

        /// <summary>
        /// Отличие «сырого» поля от свёрнутого: значение СВОЙСТВА и есть формула-строка.
        /// После успешного AutoCalc value заменяется результатом — исходник пропадает.
        /// </summary>
        public static Dictionary<string, object> ExplainRawVsEval(long handle)
        {
            var id = ObjectReader.FromHandle(handle);
            var props = ObjectReader.ReadAllProps(id);
            var raw = new List<object>();
            var eval = new List<object>();
            var empty = new List<object>();
            foreach (var item in props)
            {
                var p = item as Dictionary<string, object>;
                if (p == null) continue;
                string name = p.ContainsKey("name") ? p["name"]?.ToString() : null;
                string val = p.ContainsKey("value") ? p["value"]?.ToString() : null;
                if (string.IsNullOrEmpty(name)) continue;
                bool isF = MarkerLogicReader.LooksLikeFormula(val);
                var row = new Dictionary<string, object>
                {
                    ["name"] = name,
                    ["displayName"] = p.ContainsKey("displayName") ? p["displayName"] : null,
                    ["value"] = val,
                    ["why"] = isF
                        ? "value=текст формулы (AutoCalc не свернул / самоссылка / ошибка)"
                        : (string.IsNullOrEmpty(val)
                            ? "пусто"
                            : "value=результат вычисления; исходная формула в экземпляре стёрта"),
                };
                if (isF) raw.Add(row);
                else if (string.IsNullOrEmpty(val)) empty.Add(row);
                else eval.Add(row);
            }
            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["id"] = handle,
                ["rawFormulaFields"] = raw,
                ["rawCount"] = raw.Count,
                ["evaluatedFields"] = eval,
                ["evaluatedCount"] = eval.Count,
                ["emptyCount"] = empty.Count,
                ["note"] =
                    "Формула — не отдельное поле SDK, а строковое Value атрибута до первого успешного расчёта. " +
                    "CableTrayEnablerMatN остаётся сырым, пока saveMat!=N: ветка false ссылается на себя → цикл. " +
                    "Documents.Marker (@06+McStream) грузится только нативным ObjectContainer; " +
                    "managed Deserialize/LoadFromBase не отдают исходники AutoCalc.",
            };
        }

        /// <summary>"@06Bg…" → "Bg…"; живой Serialize — уже без префикса.</summary>
        internal static string StripSpdsStreamPrefix(string s)
        {
            if (string.IsNullOrEmpty(s)) return s;
            s = s.Trim();
            if (!s.StartsWith("@")) return s;
            s = s.Substring(1);
            // ровно 2 десятичные цифры версии ("06"), дальше base64 McStream ("BgAAAA…")
            if (s.Length >= 3 && char.IsDigit(s[0]) && char.IsDigit(s[1]))
                return s.Substring(2);
            return s;
        }

        private static Dictionary<string, object> SummarizeFormulaVsValue(List<object> props)
        {
            int f = 0, v = 0, e = 0;
            var formulaNames = new List<object>();
            foreach (var raw in props)
            {
                var p = raw as Dictionary<string, object>;
                if (p == null) continue;
                string val = p["value"]?.ToString();
                if (MarkerLogicReader.LooksLikeFormula(val)) { f++; formulaNames.Add(p["name"]); }
                else if (string.IsNullOrEmpty(val)) e++;
                else v++;
            }
            return new Dictionary<string, object>
            {
                ["formulaValueCount"] = f,
                ["plainValueCount"] = v,
                ["emptyCount"] = e,
                ["formulaNames"] = formulaNames,
            };
        }

        public static Dictionary<string, object> ProbeFromBase(long mcsuid)
        {
            var res = new Dictionary<string, object>
            {
                ["mcsuid"] = mcsuid,
                ["inserted"] = false,
            };
            McUMarker marker = null;
            try
            {
                marker = new McUMarker();
                bool ok = marker.LoadFromBase(mcsuid);
                res["loaded"] = ok;
                if (!ok)
                {
                    res["ok"] = false;
                    res["error"] = "LoadFromBase вернул false";
                    return res;
                }
                object dbe = marker.DbEntity;
                var props = ReadBag(dbe);
                var formulas = new List<object>();
                foreach (var raw in props)
                {
                    var p = (Dictionary<string, object>)raw;
                    string val = p["value"]?.ToString();
                    if (!MarkerLogicReader.LooksLikeFormula(val)) continue;
                    var parsed = MarkerLogicReader.ParseFormula(val, p["name"]?.ToString());
                    parsed["source"] = "template-property";
                    formulas.Add(parsed);
                }
                var harvested = HarvestFormulaStrings(marker, 6);
                res["ok"] = true;
                res["className"] = marker.GetType().FullName;
                res["propertyCount"] = props.Count;
                res["properties"] = props;
                res["formulas"] = formulas;
                res["formulaCount"] = formulas.Count;
                res["harvested"] = harvested;
                res["harvestCount"] = harvested.Count;
                res["summary"] = SummarizeFormulaVsValue(props);
                // эталон сериализации живого шаблона — сравнить с Documents.Marker
                try
                {
                    string ser = marker.SerializeToBase64String();
                    res["serializeLen"] = ser?.Length ?? 0;
                    res["serializeHead"] = ser != null && ser.Length > 40 ? ser.Substring(0, 40) : ser;
                }
                catch (Exception ex) { res["serializeError"] = ex.Message; }
                return res;
            }
            catch (Exception ex)
            {
                res["ok"] = false;
                res["error"] = ex.GetType().Name + ": " + ex.Message;
                return res;
            }
            finally
            {
                // шаблон не вставляли в документ — Dispose если есть
                try { (marker as IDisposable)?.Dispose(); } catch { }
            }
        }

        /// <summary>
        /// Вставить маркер из базы на лист, сразу прочитать свойства (до клика по форме),
        /// затем стереть. На свежем экземпляре часть формул ещё не свёрнута.
        /// </summary>
        public static Dictionary<string, object> ProbeFreshInsert(long mcsuid)
        {
            var res = new Dictionary<string, object> { ["mcsuid"] = mcsuid, ["mode"] = "fresh-insert" };
            McUMarker marker = null;
            try
            {
                marker = new McUMarker();
                if (!marker.LoadFromBase(mcsuid))
                {
                    res["ok"] = false;
                    res["error"] = "LoadFromBase false";
                    return res;
                }
                marker.DbEntity.AddToCurrentDocument();
                long handle = 0;
                try { handle = ObjectReader.Handle(marker.ID); } catch { }
                res["handle"] = handle;
                var props = ReadBag(marker.DbEntity);
                var formulas = new List<object>();
                foreach (var raw in props)
                {
                    var p = (Dictionary<string, object>)raw;
                    string val = p["value"]?.ToString();
                    if (!MarkerLogicReader.LooksLikeFormula(val)) continue;
                    formulas.Add(MarkerLogicReader.ParseFormula(val, p["name"]?.ToString()));
                }
                res["ok"] = true;
                res["propertyCount"] = props.Count;
                res["formulas"] = formulas;
                res["formulaCount"] = formulas.Count;
                res["summary"] = SummarizeFormulaVsValue(props);
                res["properties"] = props;
                // erase
                try { marker.DbEntity.Erase(); } catch (Exception ex) { res["eraseError"] = ex.Message; }
                return res;
            }
            catch (Exception ex)
            {
                res["ok"] = false;
                res["error"] = ex.GetType().Name + ": " + ex.Message;
                try { marker?.DbEntity?.Erase(); } catch { }
                return res;
            }
        }

        /// <summary>Сериализовать живой маркер с листа → сравнить формат с Documents.Marker.</summary>
        public static Dictionary<string, object> SerializeLive(long handle)
        {
            var id = ObjectReader.FromHandle(handle);
            var obj = id.GetObject() as McEntity;
            if (obj == null)
                return new Dictionary<string, object> { ["ok"] = false, ["error"] = "not McEntity" };
            try
            {
                string b64 = obj.SerializeToBase64String();
                return new Dictionary<string, object>
                {
                    ["ok"] = true,
                    ["id"] = handle,
                    ["className"] = obj.GetType().FullName,
                    ["len"] = b64?.Length ?? 0,
                    ["head"] = b64 != null && b64.Length > 60 ? b64.Substring(0, 60) : b64,
                    ["stream"] = b64,
                    ["startsWithAt"] = b64 != null && b64.StartsWith("@"),
                };
            }
            catch (Exception ex)
            {
                return new Dictionary<string, object> { ["ok"] = false, ["error"] = ex.Message };
            }
        }

        /// <summary>Глубокий обход уже стоящего на листе маркера: любые строки с iff/formula.</summary>
        public static Dictionary<string, object> HarvestLive(long handle)
        {
            var id = ObjectReader.FromHandle(handle);
            var obj = id.GetObject();
            var harvested = HarvestFormulaStrings(obj, 7);
            object dbe = null;
            try { dbe = obj?.GetType().GetProperty("DbEntity")?.GetValue(obj); } catch { }
            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["id"] = handle,
                ["className"] = obj?.GetType().FullName,
                ["harvested"] = harvested,
                ["harvestCount"] = harvested.Count,
                ["internals"] = DumpInternals(dbe, new[]
                {
                    "CableTrayEnablerMat3", "MaterialQt1", "codeMat1", "CalculateMat1"
                }),
            };
        }

        private static List<object> DumpInternals(object dbe, string[] names)
        {
            var list = new List<object>();
            if (dbe == null) return list;
            var want = new HashSet<string>(names, StringComparer.OrdinalIgnoreCase);
            foreach (var bag in new[] { "ObjectProperties", "SystemProperties", "CustomProperties" })
            {
                object coll = null;
                try { coll = dbe.GetType().GetProperty(bag)?.GetValue(dbe); } catch { }
                if (coll == null) continue;
                var en = coll.GetType().GetMethod("GetProps")?.Invoke(coll, null) as IEnumerable;
                if (en == null) continue;
                foreach (var prop in en)
                {
                    string name = null;
                    try { name = prop.GetType().GetProperty("Name")?.GetValue(prop) as string; } catch { }
                    if (name == null || !want.Contains(name)) continue;
                    object ex = null;
                    try { ex = prop.GetType().GetProperty("ExtendedAtributes")?.GetValue(prop); } catch { }
                    list.Add(new Dictionary<string, object>
                    {
                        ["name"] = name,
                        ["type"] = prop.GetType().FullName,
                        ["members"] = OwnMembers(prop),
                        ["extendedType"] = ex?.GetType().FullName,
                        ["extended"] = DumpEx(ex),
                    });
                }
            }
            return list;
        }

        /// <summary>Только собственные поля/свойства McProperty, без ухода в сущность и в System.Type.</summary>
        private static List<object> OwnMembers(object prop)
        {
            var acc = new List<object>();
            if (prop == null) return acc;
            const BindingFlags flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
            var t = prop.GetType();
            foreach (var f in t.GetFields(flags))
            {
                object v = null;
                try { v = f.GetValue(prop); } catch { continue; }
                acc.Add(f.Name + ":" + f.FieldType.Name + "=" + Brief(v));
            }
            foreach (var p in t.GetProperties(flags))
            {
                if (p.GetIndexParameters().Length > 0) continue;
                if (p.PropertyType == typeof(Type)) continue;
                object v = null;
                try { v = p.GetValue(prop); } catch (Exception ex) { acc.Add(p.Name + " ERR " + ex.GetType().Name); continue; }
                if (v is Type) continue;
                acc.Add(p.Name + ":" + p.PropertyType.Name + "=" + Brief(v));
            }
            return acc;
        }

        private static List<object> DumpEx(object ex)
        {
            var acc = new List<object>();
            if (ex == null) return acc;
            acc.Add("self " + string.Join(" | ", OwnMembers(ex)));
            const BindingFlags flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
            foreach (var f in ex.GetType().GetFields(flags))
            {
                object v = null;
                try { v = f.GetValue(ex); } catch { continue; }
                if (v == null || v is string || v.GetType().IsPrimitive) continue;
                if (v.GetType().Namespace != null && v.GetType().Namespace.StartsWith("System")) continue;
                acc.Add(f.Name + " -> " + v.GetType().Name + " :: " + string.Join(" | ", OwnMembers(v)));
            }
            if (ex is IEnumerable en && !(ex is string))
            {
                int i = 0;
                foreach (var item in en)
                {
                    if (i++ > 30) break;
                    if (item == null) continue;
                    acc.Add("[" + (i - 1) + "] " + item.GetType().Name + " " + Brief(item) + " :: " + string.Join(" | ", OwnMembers(item)));
                }
            }
            return acc;
        }

        private static string Brief(object v)
        {
            if (v == null) return "null";
            if (v is string s) return s.Length > 300 ? s.Substring(0, 300) : s;
            if (v.GetType().IsPrimitive || v is decimal) return v.ToString();
            return v.GetType().Name;
        }

        private static List<object> CollectStrings(object node, int depth)
        {
            var acc = new List<object>();
            var visited = new HashSet<object>(RefEq.Instance);
            void Rec(object n, string path, int d)
            {
                if (n == null || d > depth || acc.Count > 80) return;
                if (n is string s)
                {
                    if (s.Length == 0 || s.Length > 800) return;
                    acc.Add(path + "=" + s);
                    return;
                }
                var t = n.GetType();
                if (t.IsPrimitive || n is decimal) return;
                if (!t.IsValueType && !visited.Add(n)) return;
                const BindingFlags flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
                foreach (var f in t.GetFields(flags))
                {
                    object v = null;
                    try { v = f.GetValue(n); } catch { continue; }
                    Rec(v, path + "." + f.Name, d + 1);
                }
                foreach (var p in t.GetProperties(flags))
                {
                    if (p.GetIndexParameters().Length > 0) continue;
                    if (p.Name == "SyncRoot") continue;
                    object v = null;
                    try { v = p.GetValue(n); } catch { continue; }
                    if (v is string || (v != null && !v.GetType().IsPrimitive))
                        Rec(v, path + "." + p.Name, d + 1);
                }
            }
            Rec(node, node.GetType().Name, 0);
            return acc;
        }

        private static List<object> ReadBag(object dbe)
        {
            var list = new List<object>();
            if (dbe == null) return list;
            foreach (var bag in new[] { "ObjectProperties", "SystemProperties", "CustomProperties" })
            {
                object coll = null;
                try { coll = dbe.GetType().GetProperty(bag)?.GetValue(dbe); } catch { }
                if (coll == null) continue;
                var en = coll.GetType().GetMethod("GetProps")?.Invoke(coll, null) as IEnumerable;
                if (en == null) continue;
                foreach (var prop in en)
                {
                    if (prop == null) continue;
                    string name = null, val = null;
                    try { name = prop.GetType().GetProperty("Name")?.GetValue(prop) as string; } catch { }
                    try
                    {
                        object v = prop.GetType().GetProperty("Value")?.GetValue(prop);
                        val = v?.ToString();
                    }
                    catch { }
                    if (string.IsNullOrEmpty(name)) continue;
                    list.Add(new Dictionary<string, object>
                    {
                        ["name"] = name,
                        ["value"] = val,
                        ["bag"] = bag,
                        ["isFormula"] = MarkerLogicReader.LooksLikeFormula(val),
                    });
                }
            }
            return list;
        }

        private static List<object> HarvestFormulaStrings(object root, int maxDepth)
        {
            var found = new List<object>();
            var seen = new HashSet<string>(StringComparer.Ordinal);
            var visited = new HashSet<object>(RefEq.Instance);
            Walk(root, "root", 0, maxDepth, visited, seen, found);
            return found;
        }

        private static void Walk(object node, string path, int depth, int maxDepth,
            HashSet<object> visited, HashSet<string> seen, List<object> found)
        {
            if (node == null || depth > maxDepth || found.Count >= 400) return;
            if (node is string s)
            {
                Consider(path, s, seen, found);
                return;
            }
            Type t = node.GetType();
            if (t.IsPrimitive || node is decimal || node is DateTime) return;
            if (!t.IsValueType && !visited.Add(node)) return;

            const BindingFlags flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
            try
            {
                foreach (var f in t.GetFields(flags))
                {
                    object v = null;
                    try { v = f.GetValue(node); } catch { continue; }
                    if (v is string fs) Consider(path + "." + f.Name, fs, seen, found);
                    else if (v != null && depth < maxDepth && !(v is string))
                        Walk(v, path + "." + f.Name, depth + 1, maxDepth, visited, seen, found);
                }
            }
            catch { }

            if (node is IEnumerable en && !(node is string))
            {
                int i = 0;
                foreach (var item in en)
                {
                    if (i++ > 80 || found.Count >= 400) break;
                    if (item is string es) Consider(path + "[" + (i - 1) + "]", es, seen, found);
                    else Walk(item, path + "[" + (i - 1) + "]", depth + 1, maxDepth, visited, seen, found);
                }
            }
        }

        private static void Consider(string path, string s, HashSet<string> seen, List<object> found)
        {
            if (string.IsNullOrWhiteSpace(s) || s.Length > 4000) return;
            if (!MarkerLogicReader.LooksLikeFormula(s)
                && s.IndexOf("iff", StringComparison.OrdinalIgnoreCase) < 0
                && s.IndexOf("ceil(", StringComparison.OrdinalIgnoreCase) < 0)
                return;
            string key = path + "\n" + s;
            if (!seen.Add(key)) return;
            found.Add(new Dictionary<string, object>
            {
                ["path"] = path,
                ["text"] = s.Length > 500 ? s.Substring(0, 500) : s,
                ["parsed"] = MarkerLogicReader.LooksLikeFormula(s)
                    ? MarkerLogicReader.ParseFormula(s, path)
                    : null,
            });
        }

        private sealed class RefEq : IEqualityComparer<object>
        {
            public static readonly RefEq Instance = new RefEq();
            public new bool Equals(object x, object y) => ReferenceEquals(x, y);
            public int GetHashCode(object obj) => System.Runtime.CompilerServices.RuntimeHelpers.GetHashCode(obj);
        }
    }
}
