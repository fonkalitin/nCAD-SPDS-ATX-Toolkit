// Template 05: ParamObj / ExValue read-write
// Source: METHODS.cs (FormatNumerator, pipe data, forms sync)

using Multicad;
using Multicad.DatabaseServices;
using Multicad.Objects;

namespace MyPlugin.SpdsParams
{
    public static class ExValueOperations
    {
        public static string GetPublicString(McParametricObject parObj, string paramName, string defaultValue = "")
        {
            ExValue v = parObj.Public.GetOrCreate(paramName);
            return v.Value?.ToString() ?? defaultValue;
        }

        public static bool TrySetPublic(McParametricObject parObj, McEntity entity, string paramName, object value)
        {
            ExValueCollection changes = new ExValueCollection();
            ExValue v = parObj.Public.GetOrCreate(paramName);
            v.Value = value;
            changes.Add(v);
            parObj.Change(changes, false);
            entity.OnEvent(McEntity.Events.Rebuild, null);
            return true;
        }

        public static bool IsEmpty(McParametricObject parObj, string paramName)
        {
            string s = GetPublicString(parObj, paramName);
            return string.IsNullOrWhiteSpace(s) || s == "(пусто)";
        }

        /// <summary>
        /// Batch update from dictionary (UI → object).
        /// </summary>
        public static void ApplyPublicParams(McParametricObject parObj, McEntity entity, IReadOnlyDictionary<string, object> values)
        {
            ExValueCollection changes = new ExValueCollection();
            foreach (var kv in values)
            {
                ExValue v = parObj.Public.GetOrCreate(kv.Key);
                v.Value = kv.Value;
                changes.Add(v);
            }
            if (changes.Count == 0) return;
            parObj.Change(changes, false);
            entity.OnEvent(McEntity.Events.Rebuild, null);
        }
    }
}
