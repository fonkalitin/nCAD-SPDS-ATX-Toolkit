// Извлечение логики универсального маркера (McUMarker):
//  - вычисляемые поля (формулы `{ iff(...); ceil(...) }` / AutoCalcAttrib)
//  - ссылки на другие атрибуты внутри формул
//  - FeedBack-связи атрибут ↔ объект чертежа
//  - разбор Info-дампа (русские подписи AutoCalcAttrib)
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using System.Text.RegularExpressions;
using Multicad;
using Multicad.DatabaseServices;

namespace SpdsApiNc
{
    /// <summary>Логика McUMarker: формулы + связи. Read-only, через reflection / ObjectProperties.</summary>
    internal static class MarkerLogicReader
    {
        // Имя атрибута: латиница/цифры/_  (как в MCS_SCRIPT)
        private static readonly Regex AttrToken = new Regex(
            @"\b([A-Za-z_][A-Za-z0-9_]*)\b",
            RegexOptions.Compiled);

        private static readonly HashSet<string> FormulaKeywords = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "iff", "ceil", "floor", "round", "abs", "min", "max", "real", "string", "int",
            "true", "false", "and", "or", "not", "mod",
        };

        /// <summary>
        /// Полный разбор маркера: поля (value + formula?), парсинг формул, feedback, connected.
        /// </summary>
        public static Dictionary<string, object> ReadMarkerLogic(long handle)
        {
            var id = ObjectReader.FromHandle(handle);
            var kind = ObjectReader.Kind(id);
            var res = new Dictionary<string, object>
            {
                ["id"] = handle,
                ["className"] = ObjectReader.ClassName(id),
                ["kind"] = kind,
            };
            if (kind != "marker")
            {
                res["ok"] = false;
                res["error"] = "Не маркер (McUMarker). kind=" + kind;
                return res;
            }

            var props = ObjectReader.ReadAllProps(id);
            var fields = BuildFields(id, props);

            // Info-дамп: русские подписи AutoCalcAttrib / текущие значения
            string info = GetPropValue(props, "Info");
            var infoRows = ParseInfoDump(info);
            // если в Info осталась несвернутая формула — подтянуть в fields
            MergeFormulasFromInfo(fields, infoRows);

            var formulas = new List<object>();
            var seenFormulaAttrs = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var f in fields)
            {
                var d = (Dictionary<string, object>)f;
                if (d.ContainsKey("formula") && d["formula"] != null)
                {
                    string an = d["name"]?.ToString() ?? "";
                    formulas.Add(ParseFormula(d["formula"].ToString(), an));
                    if (!string.IsNullOrEmpty(an)) seenFormulaAttrs.Add(an);
                }
            }
            // формулы только из Info (без точного attr name) — по title
            foreach (var row in infoRows)
            {
                var r = row as Dictionary<string, object>;
                if (r == null || !r.ContainsKey("isFormula") || !(bool)r["isFormula"]) continue;
                string title = r["title"]?.ToString() ?? "";
                if (seenFormulaAttrs.Contains(title)) continue;
                formulas.Add(ParseFormula(r["value"]?.ToString(), title));
            }

            var feedback = ObjectReader.ReadFeedBackLinks(id);
            var connected = EnrichConnected(ObjectReader.Connected(id));
            // связанные объекты по FeedBack: краткий паспорт sourceId
            var related = BuildRelatedFromFeedback(feedback);

            res["ok"] = true;
            res["name"] = GetPropValue(props, "Name");
            res["markerType"] = GetPropValue(props, "MarkerType");
            res["fields"] = fields;
            res["formulas"] = formulas;
            res["formulaCount"] = formulas.Count;
            res["feedbackLinks"] = feedback;
            res["related"] = related;
            res["connected"] = connected;
            res["infoRows"] = infoRows;
            res["summary"] = BuildSummary(fields, formulas, feedback);
            return res;
        }

        /// <summary>Пакетный разбор нескольких маркеров за один UI-тик.</summary>
        public static Dictionary<string, object> ReadMarkersLogic(IEnumerable<long> handles)
        {
            var list = new List<object>();
            int ok = 0, fail = 0;
            foreach (var h in handles ?? Array.Empty<long>())
            {
                try
                {
                    var one = ReadMarkerLogic(h);
                    list.Add(one);
                    if (one.ContainsKey("ok") && one["ok"] is bool b && b) ok++;
                    else fail++;
                }
                catch (Exception ex)
                {
                    fail++;
                    list.Add(new Dictionary<string, object>
                    {
                        ["id"] = h,
                        ["ok"] = false,
                        ["error"] = ex.Message,
                    });
                }
            }
            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["count"] = list.Count,
                ["okCount"] = ok,
                ["failCount"] = fail,
                ["markers"] = list,
            };
        }

        /// <summary>Только парсинг строки формулы (без объекта чертежа).</summary>
        public static Dictionary<string, object> ParseFormula(string raw, string attrName = null)
        {
            var r = new Dictionary<string, object>
            {
                ["raw"] = raw ?? "",
                ["attr"] = attrName ?? "",
                ["isFormula"] = LooksLikeFormula(raw),
            };
            if (string.IsNullOrWhiteSpace(raw) || !LooksLikeFormula(raw))
            {
                r["refs"] = new List<object>();
                r["functions"] = new List<object>();
                r["pattern"] = "literal";
                return r;
            }

            string body = StripBraces(raw.Trim());
            var funcs = new List<string>();
            foreach (var kw in new[] { "iff", "ceil", "floor", "round", "abs", "min", "max", "real", "string" })
            {
                if (body.IndexOf(kw + "(", StringComparison.OrdinalIgnoreCase) >= 0
                    || body.IndexOf(kw + " (", StringComparison.OrdinalIgnoreCase) >= 0)
                    funcs.Add(kw);
            }

            var refs = new List<string>();
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (Match m in AttrToken.Matches(body))
            {
                string t = m.Groups[1].Value;
                if (FormulaKeywords.Contains(t)) continue;
                if (IsNumericLiteral(t)) continue;
                if (seen.Add(t)) refs.Add(t);
            }

            string pattern = "expression";
            if (funcs.Contains("iff") && refs.Any(x => x.StartsWith("saveMat", StringComparison.OrdinalIgnoreCase)
                                                       || x.Equals("saveMat", StringComparison.OrdinalIgnoreCase)))
                pattern = "catalog-latch"; // iff(saveMat==N; table*; slot*)
            else if (funcs.Contains("iff") && refs.Any(x => x.StartsWith("CalculateMat", StringComparison.OrdinalIgnoreCase)))
                pattern = "qty-mode"; // iff(CalculateMat==1; t/S*q; …)
            else if (funcs.Contains("ceil") && funcs.Contains("iff"))
                pattern = "qty-ceil";
            else if (funcs.Contains("iff"))
                pattern = "iff-switch";

            r["body"] = body;
            r["functions"] = funcs;
            r["refs"] = refs;
            r["pattern"] = pattern;
            r["saveMatSlot"] = TryExtractSaveMatSlot(body);
            r["calculateModes"] = TryExtractCalculateModes(body);
            return r;
        }

        // ---- fields ------------------------------------------------------------

        private static List<object> BuildFields(McObjectId id, List<object> props)
        {
            var list = new List<object>();
            object dbe = ObjectReader.GetDbEntity(id);
            if (dbe == null)
            {
                try
                {
                    var obj = id.GetObject();
                    dbe = obj?.GetType().GetProperty("DbEntity")?.GetValue(obj);
                }
                catch { }
            }

            foreach (var raw in props)
            {
                var p = raw as Dictionary<string, object>;
                if (p == null) continue;
                string name = p.ContainsKey("name") ? p["name"]?.ToString() : null;
                string disp = p.ContainsKey("displayName") ? p["displayName"]?.ToString() : null;
                string val = p.ContainsKey("value") ? p["value"]?.ToString() : null;
                if (string.IsNullOrEmpty(name)) continue;

                var field = new Dictionary<string, object>
                {
                    ["name"] = name,
                    ["displayName"] = disp ?? name,
                    ["value"] = val,
                    ["bag"] = p.ContainsKey("bag") ? p["bag"] : "ObjectProperties",
                };

                // 1) значение само — формула (не пересчиталось)
                if (LooksLikeFormula(val))
                {
                    field["formula"] = val.Trim();
                    field["formulaSource"] = "value";
                    field["computed"] = true;
                }

                // 2) зондируем McProperty на Expression / Default / Description
                var deep = ProbePropertyMeta(dbe, name);
                if (deep != null)
                {
                    foreach (var kv in deep)
                        if (!field.ContainsKey(kv.Key)) field[kv.Key] = kv.Value;
                    if (field.ContainsKey("formula") == false
                        && deep.TryGetValue("expression", out var expr)
                        && LooksLikeFormula(expr?.ToString()))
                    {
                        field["formula"] = expr.ToString().Trim();
                        field["formulaSource"] = "mcproperty";
                        field["computed"] = true;
                    }
                }

                // 3) эвристика: AutoCalcAttrib в displayName
                if (disp != null
                    && disp.IndexOf("AutoCalcAttrib", StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    field["autoCalc"] = true;
                    field["computed"] = true;
                }

                list.Add(field);
            }
            return list;
        }

        private static Dictionary<string, object> ProbePropertyMeta(object dbe, string propName)
        {
            if (dbe == null || string.IsNullOrEmpty(propName)) return null;
            try
            {
                foreach (var bag in new[] { "ObjectProperties", "SystemProperties", "CustomProperties" })
                {
                    var coll = dbe.GetType().GetProperty(bag)?.GetValue(dbe);
                    if (coll == null) continue;
                    object prop = null;
                    try
                    {
                        var idx = coll.GetType().GetProperty("Item");
                        if (idx != null) prop = idx.GetValue(coll, new object[] { propName });
                    }
                    catch { }
                    if (prop == null)
                    {
                        var getProps = coll.GetType().GetMethod("GetProps");
                        var en = getProps?.Invoke(coll, null) as IEnumerable;
                        if (en != null)
                            foreach (var p in en)
                            {
                                string n = p?.GetType().GetProperty("Name")?.GetValue(p) as string;
                                if (string.Equals(n, propName, StringComparison.OrdinalIgnoreCase))
                                { prop = p; break; }
                            }
                    }
                    if (prop == null) continue;

                    var meta = new Dictionary<string, object>();
                    // типичные имена полей выражения / описания
                    foreach (var fname in new[]
                    {
                        "Expression", "expression", "Formula", "formula", "strExpr", "Expr",
                        "DefaultValue", "defaultValue", "Default", "strDefault",
                        "Description", "description", "Category", "category",
                        "DisplayName", "Tooltip",
                    })
                    {
                        object v = null;
                        try
                        {
                            var pi = prop.GetType().GetProperty(fname, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
                            if (pi != null) v = pi.GetValue(prop);
                        }
                        catch { }
                        if (v == null)
                        {
                            try
                            {
                                var fi = prop.GetType().GetField(fname, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
                                if (fi != null) v = fi.GetValue(prop);
                            }
                            catch { }
                        }
                        if (v == null) continue;
                        string s = v.ToString();
                        if (string.IsNullOrWhiteSpace(s)) continue;
                        if (fname.IndexOf("Expr", StringComparison.OrdinalIgnoreCase) >= 0
                            || fname.IndexOf("Formula", StringComparison.OrdinalIgnoreCase) >= 0
                            || fname.IndexOf("Default", StringComparison.OrdinalIgnoreCase) >= 0)
                            meta["expression"] = s;
                        else if (fname.IndexOf("Desc", StringComparison.OrdinalIgnoreCase) >= 0)
                            meta["description"] = s;
                        else if (fname.IndexOf("Category", StringComparison.OrdinalIgnoreCase) >= 0)
                            meta["category"] = s;
                    }

                    // обход вложенных Attribut-узлов на строку Expression
                    string nestedExpr = WalkForExpressionString(prop, 0, new HashSet<object>(ReferenceEqualityComparer.Instance));
                    if (!string.IsNullOrEmpty(nestedExpr) && !meta.ContainsKey("expression"))
                        meta["expression"] = nestedExpr;

                    return meta.Count > 0 ? meta : null;
                }
            }
            catch { }
            return null;
        }

        private static string WalkForExpressionString(object node, int depth, HashSet<object> visited)
        {
            if (node == null || depth > 5) return null;
            if (!visited.Add(node)) return null;
            Type t = node.GetType();
            if (t.IsPrimitive || node is string || node is decimal) return null;
            try
            {
                foreach (var f in t.GetFields(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic))
                {
                    if (f.Name.IndexOf("Expr", StringComparison.OrdinalIgnoreCase) < 0
                        && f.Name.IndexOf("Formula", StringComparison.OrdinalIgnoreCase) < 0
                        && f.Name.IndexOf("Script", StringComparison.OrdinalIgnoreCase) < 0)
                        continue;
                    object v = null;
                    try { v = f.GetValue(node); } catch { }
                    if (v is string s && LooksLikeFormula(s)) return s;
                }
                foreach (var p in t.GetProperties(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic))
                {
                    if (p.GetIndexParameters().Length > 0) continue;
                    if (p.Name.IndexOf("Expr", StringComparison.OrdinalIgnoreCase) < 0
                        && p.Name.IndexOf("Formula", StringComparison.OrdinalIgnoreCase) < 0)
                        continue;
                    object v = null;
                    try { v = p.GetValue(node); } catch { }
                    if (v is string s && LooksLikeFormula(s)) return s;
                }
                // один уровень детей с Attribut/Feed в имени
                foreach (var f in t.GetFields(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic))
                {
                    if (f.Name.IndexOf("Attr", StringComparison.OrdinalIgnoreCase) < 0
                        && f.Name.IndexOf("Feed", StringComparison.OrdinalIgnoreCase) < 0
                        && f.Name.IndexOf("m_", StringComparison.OrdinalIgnoreCase) < 0)
                        continue;
                    object child = null;
                    try { child = f.GetValue(node); } catch { }
                    string found = WalkForExpressionString(child, depth + 1, visited);
                    if (found != null) return found;
                }
            }
            catch { }
            return null;
        }

        private static void MergeFormulasFromInfo(List<object> fields, List<object> infoRows)
        {
            // map lower(title) → formula text from Info
            var byTitle = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            foreach (var row in infoRows)
            {
                var r = row as Dictionary<string, object>;
                if (r == null) continue;
                if (!(r.ContainsKey("isFormula") && r["isFormula"] is bool bf && bf)) continue;
                string title = r["title"]?.ToString();
                string val = r["value"]?.ToString();
                if (string.IsNullOrEmpty(title) || string.IsNullOrEmpty(val)) continue;
                byTitle[title] = val;
            }
            if (byTitle.Count == 0) return;

            foreach (var f in fields)
            {
                var d = f as Dictionary<string, object>;
                if (d == null) continue;
                if (d.ContainsKey("formula") && d["formula"] != null) continue;
                string name = d["name"]?.ToString() ?? "";
                string disp = d["displayName"]?.ToString() ?? "";
                string hit = null;
                if (byTitle.TryGetValue(name, out var f1)) hit = f1;
                else
                {
                    // AutoCalcAttrib [MaterialQt1] → title MaterialQt1
                    foreach (var kv in byTitle)
                    {
                        if (disp.IndexOf(kv.Key, StringComparison.OrdinalIgnoreCase) >= 0
                            || name.Equals(kv.Key, StringComparison.OrdinalIgnoreCase))
                        { hit = kv.Value; break; }
                    }
                }
                if (hit == null) continue;
                d["formula"] = hit.Trim();
                d["formulaSource"] = "info";
                d["computed"] = true;
            }
        }

        private static List<object> BuildRelatedFromFeedback(IList feedback)
        {
            var outp = new List<object>();
            if (feedback == null) return outp;
            var seen = new HashSet<long>();
            foreach (var item in feedback)
            {
                var d = item as Dictionary<string, object>;
                if (d == null || !d.ContainsKey("sourceId")) continue;
                if (!long.TryParse(d["sourceId"]?.ToString(), out long sid) || sid == 0) continue;
                if (!seen.Add(sid)) continue;
                try
                {
                    var oid = ObjectReader.FromHandle(sid);
                    var card = new Dictionary<string, object>
                    {
                        ["id"] = sid,
                        ["kind"] = ObjectReader.Kind(oid),
                        ["className"] = ObjectReader.ClassName(oid),
                    };
                    try
                    {
                        var props = ObjectReader.ReadAllProps(oid);
                        string nm = GetPropValue(props, "Name")
                                    ?? GetPropValue(props, "MarkerType")
                                    ?? GetPropValue(props, "strTheName");
                        if (!string.IsNullOrEmpty(nm)) card["name"] = nm;
                    }
                    catch { }
                    // какие dest-атрибуты маркера тянут с этого объекта
                    var dests = new List<object>();
                    foreach (var item2 in feedback)
                    {
                        var l = item2 as Dictionary<string, object>;
                        if (l == null) continue;
                        if (!long.TryParse(l["sourceId"]?.ToString(), out long s2) || s2 != sid) continue;
                        dests.Add(new Dictionary<string, object>
                        {
                            ["dest"] = l.ContainsKey("dest") ? l["dest"] : null,
                            ["sourceProp"] = l.ContainsKey("sourceProp") ? l["sourceProp"] : null,
                            ["feedType"] = l.ContainsKey("feedType") ? l["feedType"] : null,
                        });
                    }
                    card["links"] = dests;
                    outp.Add(card);
                }
                catch { }
            }
            return outp;
        }

        // ---- Info dump ---------------------------------------------------------

        /// <summary>
        /// Info маркера — многострочный дамп «подпись\tзначение».
        /// Строки AutoCalcAttrib [label] помогают сопоставить UI ↔ attr.
        /// </summary>
        public static List<object> ParseInfoDump(string info)
        {
            var rows = new List<object>();
            if (string.IsNullOrEmpty(info)) return rows;
            foreach (var line in info.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries))
            {
                int tab = line.IndexOf('\t');
                string label = tab >= 0 ? line.Substring(0, tab).Trim() : line.Trim();
                string value = tab >= 0 ? line.Substring(tab + 1).Trim() : "";
                bool autoCalc = label.IndexOf("AutoCalcAttrib", StringComparison.OrdinalIgnoreCase) >= 0;
                bool customForm = label.IndexOf("CustomFormAttrib", StringComparison.OrdinalIgnoreCase) >= 0;
                string bracket = null;
                int a = label.IndexOf('[');
                int b = label.LastIndexOf(']');
                if (a >= 0 && b > a) bracket = label.Substring(a + 1, b - a - 1);
                rows.Add(new Dictionary<string, object>
                {
                    ["label"] = label,
                    ["value"] = value,
                    ["autoCalc"] = autoCalc,
                    ["customForm"] = customForm,
                    ["title"] = bracket ?? label,
                    ["isFormula"] = LooksLikeFormula(value),
                });
            }
            return rows;
        }

        // ---- connected enrichment ----------------------------------------------

        private static List<object> EnrichConnected(List<object> connected)
        {
            var outp = new List<object>();
            if (connected == null) return outp;
            foreach (var c in connected)
            {
                var d = c as Dictionary<string, object>;
                if (d == null) { outp.Add(c); continue; }
                try
                {
                    long hid = 0;
                    if (d.ContainsKey("id")) long.TryParse(d["id"]?.ToString(), out hid);
                    if (hid != 0)
                    {
                        var oid = ObjectReader.FromHandle(hid);
                        d["kind"] = ObjectReader.Kind(oid);
                        d["className"] = ObjectReader.ClassName(oid);
                        // краткое имя, если маркер/таблица
                        try
                        {
                            var props = ObjectReader.ReadAllProps(oid);
                            string nm = GetPropValue(props, "Name")
                                        ?? GetPropValue(props, "MarkerType")
                                        ?? GetPropValue(props, "strTheName");
                            if (!string.IsNullOrEmpty(nm)) d["name"] = nm;
                        }
                        catch { }
                    }
                }
                catch { }
                outp.Add(d);
            }
            return outp;
        }

        private static Dictionary<string, object> BuildSummary(List<object> fields, List<object> formulas, IList links)
        {
            int latch = 0, qty = 0, other = 0;
            foreach (var f in formulas)
            {
                var d = f as Dictionary<string, object>;
                string p = d != null && d.ContainsKey("pattern") ? d["pattern"]?.ToString() : "";
                if (p == "catalog-latch") latch++;
                else if (p == "qty-mode" || p == "qty-ceil") qty++;
                else other++;
            }
            return new Dictionary<string, object>
            {
                ["fieldCount"] = fields.Count,
                ["formulaCount"] = formulas.Count,
                ["feedbackCount"] = links?.Count ?? 0,
                ["patternCatalogLatch"] = latch,
                ["patternQty"] = qty,
                ["patternOther"] = other,
                ["note"] =
                    "Формула в value — если СПДС не свернул выражение. " +
                    "Иначе expression из McProperty (если SDK отдаёт). " +
                    "Тела OnEditMat/OnSaveMat в экземпляре нет — они в шаблоне базы.",
            };
        }

        // ---- helpers -----------------------------------------------------------

        public static bool LooksLikeFormula(string s)
        {
            if (string.IsNullOrWhiteSpace(s)) return false;
            string t = s.Trim();
            if (t.Length < 3) return false;
            if (t.StartsWith("{") && t.IndexOf('}') > 0)
            {
                if (t.IndexOf("iff", StringComparison.OrdinalIgnoreCase) >= 0) return true;
                if (t.IndexOf("ceil", StringComparison.OrdinalIgnoreCase) >= 0) return true;
                if (t.IndexOf("==") >= 0 || t.IndexOf(';') >= 0) return true;
            }
            // без скобок, но явный iff(
            if (t.StartsWith("iff(", StringComparison.OrdinalIgnoreCase)) return true;
            return false;
        }

        private static string StripBraces(string s)
        {
            s = s.Trim();
            if (s.StartsWith("{") && s.EndsWith("}"))
                return s.Substring(1, s.Length - 2).Trim();
            return s;
        }

        private static bool IsNumericLiteral(string t)
        {
            return double.TryParse(t, NumberStyles.Float, CultureInfo.InvariantCulture, out _);
        }

        private static int? TryExtractSaveMatSlot(string body)
        {
            var m = Regex.Match(body, @"saveMat\s*==\s*(\d+)", RegexOptions.IgnoreCase);
            if (m.Success && int.TryParse(m.Groups[1].Value, out int n)) return n;
            return null;
        }

        private static List<object> TryExtractCalculateModes(string body)
        {
            var modes = new List<object>();
            foreach (Match m in Regex.Matches(body, @"CalculateMat\d*\s*==\s*(\d+)", RegexOptions.IgnoreCase))
            {
                if (int.TryParse(m.Groups[1].Value, out int n) && !modes.Contains(n))
                    modes.Add(n);
            }
            return modes;
        }

        private static string GetPropValue(List<object> props, string name)
        {
            foreach (var raw in props)
            {
                var p = raw as Dictionary<string, object>;
                if (p == null) continue;
                if (string.Equals(p["name"]?.ToString(), name, StringComparison.OrdinalIgnoreCase))
                    return p["value"]?.ToString();
            }
            return null;
        }

        private sealed class ReferenceEqualityComparer : IEqualityComparer<object>
        {
            public static readonly ReferenceEqualityComparer Instance = new ReferenceEqualityComparer();
            public new bool Equals(object x, object y) => ReferenceEquals(x, y);
            public int GetHashCode(object obj) => System.Runtime.CompilerServices.RuntimeHelpers.GetHashCode(obj);
        }
    }
}
