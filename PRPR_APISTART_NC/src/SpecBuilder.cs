// Материализует агрегаты flat ATX CornerMatLine в обычную нативную McTable.
// Пересчёт явный: агент вызывает /api/specBuild после изменения объектов.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using Multicad;
using Multicad.DatabaseServices;
using Multicad.Objects;

namespace SpdsApiNc
{
    /// <summary>Developer operation that rebuilds a grouped native McTable from flat B2 Line objects.</summary>
    internal static class SpecBuilder
    {
        private const long FlatLineMcsuid = 6593870141045149810L;

        internal sealed class Item
        {
            public McParametricObject Obj;
            public long Handle;
            public string Scope, Prefix, Group, Code, Name, Qty, Unit;
        }

        internal sealed class Row
        {
            public bool IsGroup;
            public string GroupTitle, MatPos, Code, Name, Qty;
        }

        private static string Param(McParametricObject p, string name)
        {
            try { return Convert.ToString(p.Public.GetOrCreate(name)?.Value) ?? ""; }
            catch { return ""; }
        }

        internal static void SetParam(McParametricObject p, string name, object value)
        {
            var ev = p.Public.GetOrCreate(name);
            string current = Convert.ToString(ev.Value, CultureInfo.InvariantCulture);
            string next = Convert.ToString(value, CultureInfo.InvariantCulture);
            if (string.Equals(current, next, StringComparison.Ordinal)) return;
            ev.Value = value;
            p.Change(ev, true);
        }

        internal static List<Item> Collect()
        {
            var result = new List<Item>();
            foreach (var id in ObjectReader.EnumerateIds(false))
            {
                McParametricObject p = null;
                try { p = id.GetObject() as McParametricObject; } catch { }
                if (p == null || p.ElementID != FlatLineMcsuid) continue;

                string scope = Param(p, "ScopeId").Trim();
                string prefix = Param(p, "Prefix").Trim();
                string group = Param(p, "GroupName").Trim();
                string code = Param(p, "CodeMat").Trim();
                string name = Param(p, "Name").Trim();
                string unit = Param(p, "Unit").Trim();
                if (scope.Length == 0 || prefix.Length == 0 || group.Length == 0 || unit.Length == 0
                    || (code.Length == 0 && name.Length == 0)) continue;

                result.Add(new Item
                {
                    Obj = p,
                    Handle = ObjectReader.Handle(id),
                    Scope = scope,
                    Prefix = prefix,
                    Group = group,
                    Code = code,
                    Name = name,
                    Qty = Param(p, "Qty").Trim(),
                    Unit = unit,
                });
            }
            return result;
        }

        internal static void SetCellTypeName(object tbl, int row, int col, string typeName)
        {
            try
            {
                var method = tbl.GetType().GetMethod("SetCellType");
                if (method == null) return;
                var enumType = method.GetParameters()[2].ParameterType;
                method.Invoke(tbl, new object[] { row, col, Enum.Parse(enumType, typeName, true) });
            }
            catch { }
        }

        public static Dictionary<string, object> Build(long tableHandle)
        {
            var items = Collect();
            if (items.Count == 0)
                throw new InvalidOperationException("No complete flat material lines found; check ScopeId, Prefix, GroupName, CodeMat and Unit. Table was not changed.");
            var itemByHandle = items.ToDictionary(item => item.Handle);
            var aggregates = CornerSpecLogic.Aggregate(items.Select(item => new CornerSpecLogic.Slot
            {
                Handle = item.Handle,
                Scope = item.Scope,
                Prefix = item.Prefix,
                Group = item.Group,
                Code = item.Code,
                Name = item.Name,
                Unit = item.Unit,
                Quantity = ParseQty(item.Qty),
            }));

            var plan = new List<Row>();
            string previousGroupKey = null;
            var changedHandles = new HashSet<long>();
            foreach (var material in aggregates)
            {
                string groupKey = material.Scope + "\u001f" + material.Prefix + "\u001f" + material.Group;
                if (!string.Equals(previousGroupKey, groupKey, StringComparison.OrdinalIgnoreCase))
                {
                    plan.Add(new Row
                    {
                        IsGroup = true,
                        GroupTitle = material.Scope + " · " + material.Prefix + " · " + material.Group,
                    });
                    previousGroupKey = groupKey;
                }

                plan.Add(new Row
                {
                    MatPos = material.MatPos,
                    Code = material.Code,
                    Name = material.Name,
                    Qty = material.Quantity.ToString("0.##", CultureInfo.GetCultureInfo("ru-RU")) + " " + material.Unit,
                });

                foreach (var source in material.Slots)
                {
                    if (!itemByHandle.TryGetValue(source.Handle, out var item))
                        throw new InvalidOperationException("source Line disappeared: " + source.Handle);
                    SetParam(item.Obj, "StableIndex", material.Index);
                    SetParam(item.Obj, "Index", material.Index);
                    SetParam(item.Obj, "MatPos", material.MatPos);
                    changedHandles.Add(item.Handle);
                }
            }

            var table = ObjectReader.FromHandle(tableHandle).GetObject();
            if (table == null) throw new InvalidOperationException("нет таблицы " + tableHandle);

            int totalRows = 2 + plan.Count + 1;
            TableCells.Call(table, "SetRowCountAbs", totalRows);
            TableCells.Call(table, "SetCellText", 0, 0, "Спецификация материалов АТХ");
            TableCells.Call(table, "SetCellText", 1, 0, "Поз.");
            TableCells.Call(table, "SetCellText", 1, 2, "Обозначение");
            TableCells.Call(table, "SetCellText", 1, 3, "Наименование");
            TableCells.Call(table, "SetCellText", 1, 4, "Количество");

            for (int row = 2; row < totalRows; row++)
                foreach (int col in new[] { 0, 2, 3, 4 })
                    TableCells.Call(table, "SetCellText", row, col, "");

            var groupRows = new List<int>();
            var dataRows = new List<int>();
            int currentRow = 2;
            foreach (var row in plan)
            {
                if (row.IsGroup)
                {
                    groupRows.Add(currentRow);
                    TableCells.Call(table, "SetCellText", currentRow, 3, row.GroupTitle);
                }
                else
                {
                    dataRows.Add(currentRow);
                    SetCellTypeName(table, currentRow, 0, "String");
                    TableCells.Call(table, "SetCellText", currentRow, 0, row.MatPos);
                    TableCells.Call(table, "SetCellText", currentRow, 2, row.Code);
                    TableCells.Call(table, "SetCellText", currentRow, 3, row.Name);
                    TableCells.Call(table, "SetCellText", currentRow, 4, row.Qty);
                }
                currentRow++;
            }

            foreach (int row in groupRows) TableCells.Call(table, "SetRowHeight", row, 8.0);
            foreach (int row in dataRows) TableCells.Call(table, "SetRowHeight", row, 7.0);

            foreach (long handle in changedHandles)
            {
                var entity = itemByHandle[handle].Obj;
                var dbEntity = entity.GetType().GetProperty("DbEntity")?.GetValue(entity);
                dbEntity?.GetType().GetMethod("Update", Type.EmptyTypes)?.Invoke(dbEntity, null);
            }

            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["table"] = tableHandle,
                ["groups"] = plan.Count(row => row.IsGroup),
                ["materials"] = plan.Count(row => !row.IsGroup),
                ["objects"] = items.Count,
                ["rows"] = plan.Count,
                ["mode"] = "flat-Line materialized native McTable; rerun specBuild after edits",
            };
        }

        private static decimal ParseQty(string value)
        {
            return CornerSpecLogic.ParseQuantity(value);
        }
    }
}
