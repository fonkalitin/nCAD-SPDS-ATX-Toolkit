// Минимальный JSON-писатель/парсер. System.Text.Json НЕ используем: проект
// компилируется против иной версии, чем рантайм nanoCAD (см. PROM CLAUDE.md,
// крит. ограничение 2a — наследование/жадный резолв роняет регистрацию плагина).
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace SpdsApiNc
{
    /// <summary>Сериализация object-графа (Dictionary/IEnumerable/примитивы) в JSON-строку.</summary>
    internal static class Json
    {
        public static string Write(object o)
        {
            var sb = new StringBuilder(256);
            WriteValue(sb, o);
            return sb.ToString();
        }

        private static void WriteValue(StringBuilder sb, object o)
        {
            switch (o)
            {
                case null: sb.Append("null"); break;
                case string s: WriteString(sb, s); break;
                case bool b: sb.Append(b ? "true" : "false"); break;
                case float f: sb.Append(Num(f)); break;
                case double d: sb.Append(Num(d)); break;
                case decimal m: sb.Append(Convert.ToDouble(m).ToString("R", CultureInfo.InvariantCulture)); break;
                case sbyte or byte or short or ushort or int or uint or long or ulong:
                    sb.Append(Convert.ToString(o, CultureInfo.InvariantCulture)); break;
                case IDictionary<string, object> dict: WriteObject(sb, dict); break;
                case IDictionary dict2: WriteObjectNG(sb, dict2); break;
                case IEnumerable en: WriteArray(sb, en); break;
                default: WriteString(sb, o.ToString()); break;
            }
        }

        private static string Num(double d)
        {
            if (double.IsNaN(d) || double.IsInfinity(d)) return "null";
            return d.ToString("R", CultureInfo.InvariantCulture);
        }

        private static void WriteObject(StringBuilder sb, IDictionary<string, object> dict)
        {
            sb.Append('{'); bool first = true;
            foreach (var kv in dict)
            {
                if (!first) sb.Append(','); first = false;
                WriteString(sb, kv.Key); sb.Append(':'); WriteValue(sb, kv.Value);
            }
            sb.Append('}');
        }

        private static void WriteObjectNG(StringBuilder sb, IDictionary dict)
        {
            sb.Append('{'); bool first = true;
            foreach (DictionaryEntry kv in dict)
            {
                if (!first) sb.Append(','); first = false;
                WriteString(sb, Convert.ToString(kv.Key, CultureInfo.InvariantCulture));
                sb.Append(':'); WriteValue(sb, kv.Value);
            }
            sb.Append('}');
        }

        private static void WriteArray(StringBuilder sb, IEnumerable en)
        {
            sb.Append('['); bool first = true;
            foreach (var item in en)
            {
                if (!first) sb.Append(','); first = false;
                WriteValue(sb, item);
            }
            sb.Append(']');
        }

        private static void WriteString(StringBuilder sb, string s)
        {
            sb.Append('"');
            foreach (char c in s)
            {
                switch (c)
                {
                    case '"': sb.Append("\\\""); break;
                    case '\\': sb.Append("\\\\"); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    default:
                        if (c < 0x20) sb.Append("\\u").Append(((int)c).ToString("x4"));
                        else sb.Append(c);
                        break;
                }
            }
            sb.Append('"');
        }

        // --- крошечный парсер тела запроса → Dictionary<string,object> --------------
        public static Dictionary<string, object> Parse(string json)
        {
            int i = 0;
            var v = ParseValue(json, ref i);
            return v as Dictionary<string, object> ?? new Dictionary<string, object>();
        }

        private static object ParseValue(string s, ref int i)
        {
            SkipWs(s, ref i);
            if (i >= s.Length) return null;
            char c = s[i];
            if (c == '{') return ParseObject(s, ref i);
            if (c == '[') return ParseArray(s, ref i);
            if (c == '"') return ParseString(s, ref i);
            if (c == 't') { i += 4; return true; }
            if (c == 'f') { i += 5; return false; }
            if (c == 'n') { i += 4; return null; }
            return ParseNumber(s, ref i);
        }

        private static Dictionary<string, object> ParseObject(string s, ref int i)
        {
            var d = new Dictionary<string, object>();
            i++; SkipWs(s, ref i);
            if (i < s.Length && s[i] == '}') { i++; return d; }
            while (i < s.Length)
            {
                SkipWs(s, ref i);
                string key = ParseString(s, ref i);
                SkipWs(s, ref i);
                if (i < s.Length && s[i] == ':') i++;
                d[key] = ParseValue(s, ref i);
                SkipWs(s, ref i);
                if (i < s.Length && s[i] == ',') { i++; continue; }
                if (i < s.Length && s[i] == '}') { i++; break; }
                break;
            }
            return d;
        }

        private static List<object> ParseArray(string s, ref int i)
        {
            var l = new List<object>();
            i++; SkipWs(s, ref i);
            if (i < s.Length && s[i] == ']') { i++; return l; }
            while (i < s.Length)
            {
                l.Add(ParseValue(s, ref i));
                SkipWs(s, ref i);
                if (i < s.Length && s[i] == ',') { i++; continue; }
                if (i < s.Length && s[i] == ']') { i++; break; }
                break;
            }
            return l;
        }

        private static string ParseString(string s, ref int i)
        {
            var sb = new StringBuilder();
            if (i < s.Length && s[i] == '"') i++;
            while (i < s.Length)
            {
                char c = s[i++];
                if (c == '"') break;
                if (c == '\\' && i < s.Length)
                {
                    char e = s[i++];
                    switch (e)
                    {
                        case 'n': sb.Append('\n'); break;
                        case 'r': sb.Append('\r'); break;
                        case 't': sb.Append('\t'); break;
                        case 'u':
                            if (i + 4 <= s.Length)
                            { sb.Append((char)Convert.ToInt32(s.Substring(i, 4), 16)); i += 4; }
                            break;
                        default: sb.Append(e); break;
                    }
                }
                else sb.Append(c);
            }
            return sb.ToString();
        }

        private static object ParseNumber(string s, ref int i)
        {
            int start = i;
            while (i < s.Length && (char.IsDigit(s[i]) || "+-.eE".IndexOf(s[i]) >= 0)) i++;
            string num = s.Substring(start, i - start);
            if (long.TryParse(num, NumberStyles.Any, CultureInfo.InvariantCulture, out long lv)) return lv;
            if (double.TryParse(num, NumberStyles.Any, CultureInfo.InvariantCulture, out double dv)) return dv;
            return num;
        }

        private static void SkipWs(string s, ref int i)
        { while (i < s.Length && char.IsWhiteSpace(s[i])) i++; }

        public static string Str(Dictionary<string, object> d, string key, string def = null)
            => d != null && d.TryGetValue(key, out var v) && v != null ? v.ToString() : def;

        public static long Long(Dictionary<string, object> d, string key, long def = 0)
        {
            if (d != null && d.TryGetValue(key, out var v) && v != null &&
                long.TryParse(v.ToString(), NumberStyles.Any, CultureInfo.InvariantCulture, out long r)) return r;
            return def;
        }

        public static bool Bool(Dictionary<string, object> d, string key, bool def = false)
        {
            if (d != null && d.TryGetValue(key, out var v) && v is bool b) return b;
            return def;
        }

        public static bool Has(Dictionary<string, object> d, string key)
            => d != null && d.ContainsKey(key) && d[key] != null;

        public static double Dbl(Dictionary<string, object> d, string key, double def = 0)
        {
            if (d == null || !d.TryGetValue(key, out var v) || v == null) return def;
            if (v is double dv) return dv;
            if (v is long lv) return lv;
            if (double.TryParse(Convert.ToString(v, CultureInfo.InvariantCulture), NumberStyles.Float, CultureInfo.InvariantCulture, out double r)) return r;
            return def;
        }

        public static List<long> Longs(Dictionary<string, object> d, string key)
        {
            var list = new List<long>();
            if (d != null && d.TryGetValue(key, out var v) && v is IEnumerable en && !(v is string))
                foreach (var x in en)
                    if (x != null && long.TryParse(Convert.ToString(x, CultureInfo.InvariantCulture), NumberStyles.Integer, CultureInfo.InvariantCulture, out long r))
                        list.Add(r);
            return list;
        }
    }
}
