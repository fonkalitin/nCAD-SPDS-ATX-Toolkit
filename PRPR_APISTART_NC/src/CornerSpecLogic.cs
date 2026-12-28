using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;

namespace SpdsApiNc
{
    /// <summary>Pure keying, quantity aggregation and dense position logic for native corner-spec rows.</summary>
    internal static class CornerSpecLogic
    {
        internal sealed class Slot
        {
            public long Handle { get; set; }
            public int Number { get; set; }
            public string Scope { get; set; }
            public string Prefix { get; set; }
            public string Group { get; set; }
            public string Code { get; set; }
            public string Name { get; set; }
            public string Unit { get; set; }
            public decimal Quantity { get; set; }
        }

        internal sealed class Row
        {
            public string Scope { get; set; }
            public string Prefix { get; set; }
            public string Group { get; set; }
            public string Key { get; set; }
            public string Code { get; set; }
            public string Name { get; set; }
            public string Unit { get; set; }
            public decimal Quantity { get; set; }
            public int Index { get; set; }
            public string MatPos { get; set; }
            public List<Slot> Slots { get; set; }
        }

        internal static List<Row> Aggregate(IEnumerable<Slot> source)
        {
            var slots = (source ?? Enumerable.Empty<Slot>())
                .Where(s => s != null && (!string.IsNullOrWhiteSpace(s.Code) || !string.IsNullOrWhiteSpace(s.Name)))
                .ToList();

            var rows = slots.GroupBy(s => new Key(s.Scope, s.Prefix, s.Group, MaterialKey(s.Code, s.Name), s.Unit))
                .Select(g => new Row
                {
                    Scope = FirstText(g.Select(x => x.Scope)),
                    Prefix = FirstText(g.Select(x => x.Prefix)),
                    Group = FirstText(g.Select(x => x.Group)),
                    Key = g.Key.Material,
                    Code = FirstText(g.Select(x => x.Code)),
                    Name = FirstText(g.Select(x => x.Name)),
                    Unit = FirstText(g.Select(x => x.Unit)),
                    Quantity = g.Sum(x => x.Quantity),
                    Slots = g.OrderBy(x => x.Handle).ThenBy(x => x.Number).ToList(),
                })
                .OrderBy(r => r.Scope, StringComparer.OrdinalIgnoreCase)
                .ThenBy(r => r.Prefix, StringComparer.OrdinalIgnoreCase)
                .ThenBy(r => r.Group, StringComparer.OrdinalIgnoreCase)
                .ThenBy(r => r.Key, StringComparer.OrdinalIgnoreCase)
                .ThenBy(r => r.Unit, StringComparer.OrdinalIgnoreCase)
                .ToList();

            foreach (var group in rows.GroupBy(r => new ScopeKey(r.Scope, r.Prefix, r.Group)))
            {
                int index = 0;
                foreach (var row in group.OrderBy(r => r.Group, StringComparer.OrdinalIgnoreCase)
                    .ThenBy(r => r.Key, StringComparer.OrdinalIgnoreCase)
                    .ThenBy(r => r.Unit, StringComparer.OrdinalIgnoreCase))
                {
                    row.Index = ++index;
                    row.MatPos = FormatPosition(row.Prefix, row.Index);
                }
            }
            return rows;
        }

        internal static string MaterialKey(string code, string name)
        {
            var value = string.IsNullOrWhiteSpace(code) ? name : code;
            return (value ?? string.Empty).Trim().ToUpperInvariant();
        }

        internal static decimal ParseQuantity(string value)
        {
            var text = (value ?? "").Trim().Replace(',', '.');
            if (!decimal.TryParse(text, NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint,
                CultureInfo.InvariantCulture, out var quantity) || quantity < 0)
                throw new FormatException("Invalid material quantity: " + value);
            return quantity;
        }

        internal static string FormatPosition(string prefix, int index)
        {
            string displayIndex = index == 10 ? "1O" : index.ToString(CultureInfo.InvariantCulture);
            return Clean(prefix) + "." + displayIndex;
        }

        private static string Clean(string value) => (value ?? string.Empty).Trim();
        private static string FirstText(IEnumerable<string> values) => values
            .Where(v => !string.IsNullOrWhiteSpace(v))
            .Select(v => v.Trim())
            .OrderBy(v => v, StringComparer.OrdinalIgnoreCase)
            .ThenBy(v => v, StringComparer.Ordinal)
            .FirstOrDefault() ?? string.Empty;

        private sealed class Key : IEquatable<Key>
        {
            internal readonly string Prefix;
            internal readonly string Group;
            internal readonly string Material;
            internal readonly string Unit;
            internal readonly string Scope;
            internal Key(string scope, string prefix, string group, string material, string unit)
            {
                Scope = Clean(scope).ToUpperInvariant();
                Prefix = Clean(prefix).ToUpperInvariant();
                Group = Clean(group).ToUpperInvariant();
                Material = material ?? string.Empty;
                Unit = Clean(unit).ToUpperInvariant();
            }
            public bool Equals(Key other) => other != null && Scope == other.Scope && Prefix == other.Prefix && Group == other.Group
                && Material == other.Material && Unit == other.Unit;
            public override bool Equals(object obj) => Equals(obj as Key);
            public override int GetHashCode() => HashCode.Combine(Scope, Prefix, Group, Material, Unit);
        }

        private sealed class ScopeKey : IEquatable<ScopeKey>
        {
            private readonly string Prefix;
            private readonly string Scope;
            internal ScopeKey(string scope, string prefix, string group)
            {
                Scope = Clean(scope).ToUpperInvariant();
                Prefix = Clean(prefix).ToUpperInvariant();
            }
            public bool Equals(ScopeKey other) => other != null && Scope == other.Scope && Prefix == other.Prefix;
            public override bool Equals(object obj) => Equals(obj as ScopeKey);
            public override int GetHashCode() => HashCode.Combine(Scope, Prefix);
        }
    }
}
