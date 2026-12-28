using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using Multicad;
using Multicad.DatabaseServices;
using Multicad.Objects;

namespace SpdsApiNc
{
    /// <summary>Developer tooling for rebuilding material positions on legacy markers and ATX callouts.</summary>
    internal static class CornerMatRenumber
    {
        private const long FlatLineMcsuid = 6593870141045149810L;

        private sealed class SlotRef
        {
            public long Handle;
            public object Entity;
            public int Slot;
            public bool IsFlat;
            public string Scope;
            public string Prefix;
            public string Group;
            public string Key;
            public string Code;
            public string Name;
            public string OldIndex;
            public string OldPos;
        }

        /// <summary>Renumber ATX CornerMatLine objects, falling back to legacy SPDS markers.</summary>
        public static Dictionary<string, object> RenumberAll(bool dryRun = false)
        {
            var handles = new List<long>();
            foreach (var id in ObjectReader.FindParametric("ATX CornerMatLine", true))
            {
                try { handles.Add(ObjectReader.Handle(id)); } catch { }
            }

            // Preserve the old marker tool path when the document has no ATX slot callouts.
            if (handles.Count == 0)
            {
                var found = ObjectReader.FindObjects(null, "marker");
                if (found.TryGetValue("objects", out var objects) && objects is System.Collections.IEnumerable rows)
                {
                    foreach (var item in rows)
                    {
                        if (item is Dictionary<string, object> row && row.TryGetValue("id", out var value)
                            && long.TryParse(Convert.ToString(value), out long handle) && handle != 0)
                            handles.Add(handle);
                    }
                }
            }
            return RenumberHandles(handles, dryRun);
        }

        public static Dictionary<string, object> RenumberHandles(IEnumerable<long> handles, bool dryRun = false)
        {
            var slots = new List<SlotRef>();
            var log = new List<string>();
            int readErrors = 0;

            foreach (long handle in (handles ?? Enumerable.Empty<long>()).Distinct())
            {
                try
                {
                    var id = ObjectReader.FromHandle(handle);
                    var entity = id.GetObject();
                    if (entity == null) continue;
                    bool flatLine = ElementId(entity) == FlatLineMcsuid;
                    if (flatLine)
                    {
                        string code = GetProp(entity, "CodeMat") ?? string.Empty;
                        string name = GetProp(entity, "Name") ?? string.Empty;
                        if (string.IsNullOrWhiteSpace(code) && string.IsNullOrWhiteSpace(name)) continue;

                        string prefix = GetProp(entity, "Prefix") ?? string.Empty;
                        string group = GetProp(entity, "GroupName") ?? string.Empty;
                        string scope = GetProp(entity, "ScopeId") ?? string.Empty;
                        if (string.IsNullOrWhiteSpace(prefix) || string.IsNullOrWhiteSpace(group) || string.IsNullOrWhiteSpace(scope))
                        {
                            log.Add("skip " + handle + " flat Line: ScopeId, Prefix and GroupName are required");
                            continue;
                        }

                        slots.Add(new SlotRef
                        {
                            Handle = handle,
                            Entity = entity,
                            Slot = 0,
                            IsFlat = true,
                            Scope = scope.Trim(),
                            Prefix = prefix.Trim(),
                            Group = group.Trim(),
                            Key = CornerSpecLogic.MaterialKey(code, name),
                            Code = code,
                            Name = name,
                            OldIndex = GetProp(entity, "Index") ?? string.Empty,
                            OldPos = GetProp(entity, "MatPos") ?? string.Empty,
                        });
                        continue;
                    }

                    bool atx10 = ObjectReader.ClassName(id).IndexOf("ATX CornerMatLine", StringComparison.OrdinalIgnoreCase) >= 0;
                    int slotCount = atx10 ? 10 : 5;

                    for (int slot = 1; slot <= slotCount; slot++)
                    {
                        string code = GetProp(entity, "codeMat" + slot);
                        string name = GetProp(entity, "Material" + slot);
                        if (string.IsNullOrWhiteSpace(code) && string.IsNullOrWhiteSpace(name)) continue;

                        string prefix = atx10 ? GetProp(entity, "Prefix") : GetProp(entity, "MaterialPos" + slot + "Prefix");
                        if (string.IsNullOrWhiteSpace(prefix)) prefix = GetProp(entity, "Prefix");
                        string group = GetProp(entity, "groupMat" + slot);
                        if (string.IsNullOrWhiteSpace(group)) group = GetProp(entity, "GroupName");
                        if (string.IsNullOrWhiteSpace(prefix))
                        {
                            log.Add("skip " + handle + " slot" + slot + ": prefix is empty");
                            continue;
                        }
                        if (atx10 && string.IsNullOrWhiteSpace(group))
                        {
                            log.Add("skip " + handle + " slot" + slot + ": group is empty");
                            continue;
                        }

                        slots.Add(new SlotRef
                        {
                            Handle = handle,
                            Entity = entity,
                            Slot = slot,
                            Scope = string.Empty,
                            Prefix = (prefix ?? string.Empty).Trim(),
                            Group = (group ?? string.Empty).Trim(),
                            Key = CornerSpecLogic.MaterialKey(code, name),
                            Code = code ?? string.Empty,
                            Name = name ?? string.Empty,
                            OldIndex = GetProp(entity, "MaterialPos" + slot) ?? string.Empty,
                            OldPos = GetProp(entity, "MaterialPos" + slot) ?? string.Empty,
                        });
                    }
                }
                catch (Exception ex)
                {
                    readErrors++;
                    log.Add("read " + handle + ": " + ex.Message);
                }
            }

            var rows = CornerSpecLogic.Aggregate(slots.Select(slot => new CornerSpecLogic.Slot
            {
                Handle = slot.Handle,
                Number = slot.Slot,
                Scope = slot.Scope,
                Prefix = slot.Prefix,
                Group = slot.Group,
                Code = slot.Code,
                Name = slot.Name,
                Unit = slot.IsFlat ? GetProp(slot.Entity, "Unit") : GetProp(slot.Entity, "MaterialUnit" + slot.Slot),
                Quantity = ParseQty(slot.IsFlat ? GetProp(slot.Entity, "Qty") : GetProp(slot.Entity, "MaterialQt" + slot.Slot)),
            }));

            var rowBySlot = new Dictionary<string, CornerSpecLogic.Row>(StringComparer.OrdinalIgnoreCase);
            foreach (var row in rows)
            foreach (var source in row.Slots)
                rowBySlot[SlotId(source.Handle, source.Number)] = row;

            int written = 0, skipped = 0, unified = 0;
            var changes = new List<object>();
            foreach (var slot in slots)
            {
                if (!rowBySlot.TryGetValue(SlotId(slot.Handle, slot.Slot), out var row)) continue;
                string newPos = row.Index.ToString(CultureInfo.InvariantCulture);
                bool same = slot.IsFlat
                    ? string.Equals(slot.OldIndex.Trim(), newPos, StringComparison.Ordinal)
                        && string.Equals(slot.OldPos.Trim(), row.MatPos, StringComparison.Ordinal)
                        && string.Equals(GetProp(slot.Entity, "StableIndex").Trim(), newPos, StringComparison.Ordinal)
                    : string.Equals(slot.OldPos.Trim(), newPos, StringComparison.Ordinal);
                if (row.Slots.Count > 1 && !same) unified++;

                changes.Add(new Dictionary<string, object>
                {
                    ["handle"] = slot.Handle,
                    ["slot"] = slot.Slot,
                    ["schema"] = slot.IsFlat ? "flat-Line" : "slot",
                    ["scope"] = slot.Scope,
                    ["prefix"] = slot.Prefix,
                    ["group"] = slot.Group,
                    ["key"] = slot.Key,
                    ["old"] = slot.OldPos,
                    ["new"] = newPos,
                    ["matPos"] = row.MatPos,
                    ["changed"] = !same,
                });

                if (same) { skipped++; continue; }
                if (dryRun) continue;
                if (slot.IsFlat)
                {
                    try
                    {
                        var line = (McParametricObject)slot.Entity;
                        SpecBuilder.SetParam(line, "StableIndex", row.Index);
                        SpecBuilder.SetParam(line, "Index", row.Index);
                        SpecBuilder.SetParam(line, "MatPos", row.MatPos);
                        written++;
                    }
                    catch (Exception ex) { log.Add("write fail " + slot.Handle + " flat Line: " + ex.Message); }
                }
                else if (SetProp(slot.Entity, "MaterialPos" + slot.Slot, newPos))
                {
                    written++;
                    TouchMatPosDerived(slot.Entity, slot.Slot, slot.Prefix, newPos);
                }
                else log.Add("write fail " + slot.Handle + " slot" + slot.Slot);
            }

            if (!dryRun)
            {
                foreach (var entity in slots.Select(slot => slot.Entity).Distinct())
                {
                    try
                    {
                        var dbEntity = entity.GetType().GetProperty("DbEntity")?.GetValue(entity);
                        dbEntity?.GetType().GetMethod("Update")?.Invoke(dbEntity, null);
                        entity.GetType().GetMethod("OnUpdate", Type.EmptyTypes)?.Invoke(entity, null);
                    }
                    catch { }
                }
            }

            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["dryRun"] = dryRun,
                ["slots"] = slots.Count,
                ["aggregateRows"] = rows.Count,
                ["written"] = written,
                ["skipped"] = skipped,
                ["unifiedPairsHint"] = unified,
                ["readErrors"] = readErrors,
                ["changes"] = changes,
                ["aggregates"] = rows.Select(row => new Dictionary<string, object>
                {
                    ["scope"] = row.Scope,
                    ["prefix"] = row.Prefix,
                    ["group"] = row.Group,
                    ["code"] = row.Code,
                    ["name"] = row.Name,
                    ["unit"] = row.Unit,
                    ["quantity"] = row.Quantity,
                    ["index"] = row.Index,
                    ["matPos"] = row.MatPos,
                    ["sourceSlots"] = row.Slots.Select(s => new { s.Handle, s.Number }).ToList(),
                }).ToList(),
                ["log"] = log,
            };
        }

        private static string SlotId(long handle, int slot) => handle.ToString(CultureInfo.InvariantCulture) + ":" + slot;

        private static long ElementId(object entity)
        {
            try
            {
                var value = entity.GetType().GetProperty("ElementID")?.GetValue(entity);
                return Convert.ToInt64(value, CultureInfo.InvariantCulture);
            }
            catch { return 0; }
        }

        private static decimal ParseQty(string value)
        {
            if (decimal.TryParse(value, NumberStyles.Number, CultureInfo.InvariantCulture, out var qty)) return qty;
            if (decimal.TryParse(value, NumberStyles.Number, CultureInfo.GetCultureInfo("ru-RU"), out qty)) return qty;
            return 0m;
        }

        private static void TouchMatPosDerived(object entity, int slot, string prefix, string pos)
        {
            string shown = CornerSpecLogic.FormatPosition(prefix, int.TryParse(pos, out var index) ? index : 0);
            SetProp(entity, "MatPos" + slot, shown);
            SetProp(entity, "MaterialPos" + slot + "AndSep", shown);
        }

        private static string GetProp(object entity, string name)
        {
            try
            {
                var dbEntity = entity.GetType().GetProperty("DbEntity")?.GetValue(entity);
                var bag = dbEntity?.GetType().GetProperty("ObjectProperties")?.GetValue(dbEntity);
                if (bag == null) return null;
                var item = bag.GetType().GetProperty("Item", new[] { typeof(string) });
                var property = item?.GetValue(bag, new object[] { name });
                if (property == null)
                {
                    var get = bag.GetType().GetMethod("GetValue", new[] { typeof(string) });
                    return get == null ? null : Convert.ToString(get.Invoke(bag, new object[] { name }));
                }
                var value = property.GetType().GetProperty("Value");
                return value == null ? Convert.ToString(property) : Convert.ToString(value.GetValue(property));
            }
            catch { return null; }
        }

        private static bool SetProp(object entity, string name, object value)
        {
            try
            {
                var dbEntity = entity.GetType().GetProperty("DbEntity")?.GetValue(entity);
                var bag = dbEntity?.GetType().GetProperty("ObjectProperties")?.GetValue(dbEntity);
                if (bag == null) return false;
                var set = bag.GetType().GetMethod("SetValue", new[] { typeof(string), typeof(object) });
                if (set != null) { set.Invoke(bag, new object[] { name, value }); return true; }
                var item = bag.GetType().GetProperty("Item", new[] { typeof(string) });
                var property = item?.GetValue(bag, new object[] { name });
                var propertyValue = property?.GetType().GetProperty("Value");
                if (propertyValue != null && propertyValue.CanWrite)
                {
                    propertyValue.SetValue(property, value);
                    return true;
                }
                var setter = bag.GetType().GetMethod("set_Item", new[] { typeof(string), typeof(object) });
                if (setter != null) { setter.Invoke(bag, new object[] { name, value }); return true; }
            }
            catch { }
            return false;
        }
    }
}
