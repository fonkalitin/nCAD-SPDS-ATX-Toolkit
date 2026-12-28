// Таблица-отчёт СПДС из БД: правка фильтров строк-источников, формул и перестроение.
// Условие «Имя = …» фильтра (McSelectionSet) лежит в блоке SSetData его сериализации:
//   04 "Name" 09 02 <3+2n> DD 02 <n> <n символов UTF-16>,
// [8..11] — длина блока без шапки, [12..15] — длина шапки (формат снят с двух строк шаблона
// «Перечень КИПиА на схеме внешних»; knowledge/atx/docs/208_SVP_NATIVE_PROBE.md).
// Номера строк после каждого перестроения сдвигаются, поэтому секции адресуются порядковым
// номером строки-источника (source), а не номером строки таблицы.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Runtime.Serialization;
using System.Text;
using Multicad;
using Multicad.DatabaseServices;
using Multicad.Symbols.Tables;

namespace SpdsApiNc
{
    internal static class ReportTemplate
    {
        private static readonly byte[] NameKey = { 0x04, 0x4E, 0x61, 0x6D, 0x65 };

        private static McTable Table(long handle) =>
            ObjectReader.FromHandle(handle).GetObject() as McTable
            ?? throw new InvalidOperationException("нет таблицы " + handle);

        private static List<int> SourceRows(McTable table)
        {
            var rows = new List<int>();
            for (int r = 0; r < table.Rows.Count; r++)
                if (table.GetSectionType(r) == SectionTypeEnum.ReportSource) rows.Add(r);
            return rows;
        }

        private static int SourceRow(McTable table, int source)
        {
            var rows = SourceRows(table);
            if (source < 0 || source >= rows.Count)
                throw new ArgumentException($"строк-источников {rows.Count}, запрошена {source}");
            return rows[source];
        }

        /// <summary>Имена в условиях фильтров всех строк-источников.</summary>
        public static Dictionary<string, object> Filters(long handle)
        {
            var table = Table(handle);
            var list = new List<object>();
            var rows = SourceRows(table);
            for (int i = 0; i < rows.Count; i++)
            {
                var filter = table.Rows[rows[i]].Filter;
                list.Add(new Dictionary<string, object>
                {
                    ["source"] = i,
                    ["row"] = rows[i],
                    ["area"] = filter?.AreaForSearch.ToString(),
                    ["name"] = filter == null ? null : ReadName(Blob(filter)),
                });
            }
            return new Dictionary<string, object> { ["id"] = handle, ["sources"] = list };
        }

        /// <summary>Заменить имя в условии фильтра и, если задано, область поиска.</summary>
        public static Dictionary<string, object> FilterName(long handle, int source, string name, string area)
        {
            var table = Table(handle);
            var filter = table.Rows[SourceRow(table, source)].Filter
                ?? throw new InvalidOperationException("у строки-источника нет фильтра");
            var res = new Dictionary<string, object> { ["id"] = handle, ["source"] = source };
            table.TryModify(0);
            if (!string.IsNullOrEmpty(name))
            {
                using (var info = new McSerializationInfo(typeof(McSelectionSet), null))
                {
                    res["serialize"] = ((IMcSerializable)filter).OnMcSerialization(info).ToString();
                    var raw = Bag(info);
                    var entries = new List<SerializationEntry>();
                    foreach (SerializationEntry e in raw) entries.Add(e);
                    int at = entries.FindIndex(e => e.Value is byte[]);
                    if (at < 0) throw new InvalidOperationException("в фильтре нет блока SSetData");
                    var blob = (byte[])entries[at].Value;
                    res["old"] = ReadName(blob);
                    var patched = PatchName(blob, name);

                    // Мешок принимается деcериализатором только целиком (Major, Minor, SSetData):
                    // меняется значение внутри него, при отказе — собирается такой же мешок заново.
                    bool done = false;
                    if (typeof(SerializationInfo).GetField("_values", BindingFlags.Instance | BindingFlags.NonPublic)
                            ?.GetValue(raw) is object[] values)
                    {
                        values[at] = patched;
                        var hr = ((IMcSerializable)filter).OnMcDeserialization(info);
                        res["bag"] = hr.ToString();
                        done = hr == hresult.s_Ok;
                    }
                    if (!done)
                    {
                        using (var back = new McSerializationInfo(typeof(McSelectionSet), null))
                        {
                            back.Add("Major", Convert.ToInt32(entries[0].Value));
                            back.Add("Minor", Convert.ToInt32(entries[1].Value));
                            back.Add("SSetData", patched);
                            var hr = ((IMcSerializable)filter).OnMcDeserialization(back);
                            res["rebuilt"] = hr.ToString();
                            done = hr == hresult.s_Ok;
                        }
                    }
                    res["written"] = done;
                }
            }
            if (!string.IsNullOrEmpty(area))
                filter.AreaForSearch = (McSelectionSet.AreaType)Enum.Parse(typeof(McSelectionSet.AreaType), area, true);
            var now = table.Rows[SourceRow(table, source)].Filter;
            res["name"] = ReadName(Blob(now));
            res["area"] = now.AreaForSearch.ToString();
            return res;
        }

        /// <summary>Формулы ячеек строк-источников: cells = [{source, col, formula}].</summary>
        public static Dictionary<string, object> Cells(long handle, IEnumerable<Dictionary<string, object>> cells)
        {
            var log = new List<object>();
            foreach (var c in cells)
            {
                var table = Table(handle);
                int row = SourceRow(table, (int)Json.Long(c, "source"));
                log.Add(TableCells.Set(handle, row, (int)Json.Long(c, "col"), Json.Str(c, "formula", "")));
            }
            return new Dictionary<string, object> { ["id"] = handle, ["cells"] = log };
        }

        /// <summary>
        /// Перестроение отчёта. UpdateSystemRow сам новые фильтры не применяет — нужен изменённый
        /// текст формулы строки-источника: формула оборачивается в скобки и возвращается обратно.
        /// </summary>
        public static Dictionary<string, object> Trigger(long handle)
        {
            var table = Table(handle);
            int row = SourceRow(table, 0), col = -1;
            string formula = "";
            for (int c = 0; c < table.Columns.Count && col < 0; c++)
            {
                formula = Convert.ToString(TableCells.Call(table, "GetCellFormula", row, c)) ?? "";
                if (formula.StartsWith("=") && formula.Length > 1) col = c;
            }
            if (col < 0) throw new InvalidOperationException("в первой строке-источнике нет формулы");
            var res = new Dictionary<string, object> { ["id"] = handle, ["col"] = col, ["formula"] = formula };
            res["wrapped"] = TableCells.Set(handle, row, col, "=(" + formula.Substring(1) + ")");
            res["restored"] = TableCells.Set(handle, SourceRow(Table(handle), 0), col, formula);
            res["rebuild"] = TableCells.ReportRebuild(handle);
            return res;
        }

        /// <summary>McTable.SaveToBase(): новый элемент БД с прототипом таблицы (McTablePrototype_ver3).</summary>
        public static Dictionary<string, object> SaveToBase(long handle)
        {
            var table = Table(handle);
            return new Dictionary<string, object> { ["id"] = handle, ["saved"] = table.SaveToBase() };
        }

        private static SerializationInfo Bag(McSerializationInfo info) =>
            info.GetType().GetProperty("Info", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic)
                ?.GetValue(info) as SerializationInfo
            ?? throw new InvalidOperationException("мешок сериализации пуст");

        private static byte[] Blob(McSelectionSet filter)
        {
            using (var info = new McSerializationInfo(typeof(McSelectionSet), null))
            {
                ((IMcSerializable)filter).OnMcSerialization(info);
                foreach (SerializationEntry e in Bag(info))
                    if (e.Value is byte[] bytes) return (byte[])bytes.Clone();
            }
            return null;
        }

        private static int NameAt(byte[] blob)
        {
            if (blob == null) return -1;
            for (int i = 0; i + NameKey.Length + 6 <= blob.Length; i++)
            {
                int k = 0;
                while (k < NameKey.Length && blob[i + k] == NameKey[k]) k++;
                if (k == NameKey.Length) return i + NameKey.Length;
            }
            return -1;
        }

        internal static string ReadName(byte[] blob)
        {
            int p = NameAt(blob);
            if (p < 0 || blob[p] != 0x09 || blob[p + 3] != 0xDD) return null;
            int n = blob[p + 5];
            return p + 6 + 2 * n <= blob.Length ? Encoding.Unicode.GetString(blob, p + 6, 2 * n) : null;
        }

        internal static byte[] PatchName(byte[] blob, string name)
        {
            int p = NameAt(blob);
            if (p < 0) throw new InvalidOperationException("в фильтре нет условия по имени");
            int n = blob[p + 5];
            if (blob[p] != 0x09 || blob[p + 1] != 0x02 || blob[p + 3] != 0xDD || blob[p + 4] != 0x02 || blob[p + 2] != 3 + 2 * n)
                throw new InvalidOperationException("незнакомый формат условия по имени");
            if (name.Length == 0 || name.Length > 62) throw new ArgumentException("имя 1..62 символа");
            int payload = BitConverter.ToInt32(blob, 8), head = BitConverter.ToInt32(blob, 12);
            if (payload + head != blob.Length) throw new InvalidOperationException("длина блока SSetData не сходится");

            var text = Encoding.Unicode.GetBytes(name);
            var result = new List<byte>(blob.Length + text.Length);
            result.AddRange(blob.Take(p + 2));
            result.Add((byte)(3 + text.Length));
            result.Add(0xDD);
            result.Add(0x02);
            result.Add((byte)name.Length);
            result.AddRange(text);
            result.AddRange(blob.Skip(p + 6 + 2 * n));
            var bytes = result.ToArray();
            BitConverter.GetBytes(payload + bytes.Length - blob.Length).CopyTo(bytes, 8);
            return bytes;
        }
    }
}
