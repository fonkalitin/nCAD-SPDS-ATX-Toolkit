// Template 11: ReferenceItems traversal (KIP / line links)
// Source: METHODS, ImportMCObjData DOCUMENTATION.md

using Multicad;
using Multicad.DatabaseServices;
using Multicad.Objects;

namespace MyPlugin.Links
{
    public static class ReferenceItemsTraversal
    {
        // плагин class names (ReferenceItem.ClassName)
        public const string FuncKipClassName = "[ПРПР] ФУНКЦИЯ КИП";
        public const string LineClassName = "[ПРПР] ЛИНИЯ/ОБОРУДОВАНИЕ";
        public const string PrimeKipGuid = "C6C540F7-AA91-499E-9D47-F39EBF0AA7F0";

        public static IEnumerable<McObjectId> GetLinkedIds(McParametricObject parObj, string? classNameFilter = null)
        {
            if (parObj.DbEntity?.ReferenceItems == null)
                yield break;

            foreach (ReferenceItem item in parObj.DbEntity.ReferenceItems)
            {
                if (classNameFilter != null && item.ClassName != classNameFilter)
                    continue;
                if (!item.ObjectId.IsNull)
                    yield return item.ObjectId;
            }
        }

        public static McParametricObject? GetParentLine(McParametricObject child)
        {
            foreach (McObjectId id in GetLinkedIds(child, LineClassName))
            {
                McObject? obj = id.GetObject();
                if (obj is McParametricObject par)
                    return par;
            }
            return null;
        }

        public static List<McObjectId> CollectFuncKips(McParametricObject primeKip)
        {
            return GetLinkedIds(primeKip, FuncKipClassName).ToList();
        }
    }
}
