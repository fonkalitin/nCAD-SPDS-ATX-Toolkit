// Template 23: McParametricObject — SPDS parametric objects
// Sources: OBJECTS, MAINCOMANDS, SDK mapimgd.xml, MCDI OnConnect

using Multicad;
using Multicad.DatabaseServices;
using Multicad.Geometry;
using Multicad.Objects;

namespace MyPlugin.SpdsParametric
{
    public static class McParametricObjectOperations
    {
        /// <summary>
        /// Создать экземпляр элемента БД по ElementID (long из БД / static ElementId в CustomEntity).
        /// </summary>
        public static McParametricObject? CreateFromElementId(long elementId, Point3d origin, string? implementation = null)
        {
            var par = new McParametricObject();
            par.Initialize(elementId);
            par.Origin = origin;

            if (!string.IsNullOrEmpty(implementation))
                par.SetImplementationAndProcess(implementation);

            par.DbEntity.AddToCurrentDocument();
            return par;
        }

        public static string? GetPublicString(McParametricObject par, string name)
        {
            return par.Public.GetOrCreate(name).Value?.ToString();
        }

        public static void SetPublicAndRebuild(McParametricObject par, string name, object value, bool updateRelated = true)
        {
            ExValue v = par.Public.GetOrCreate(name);
            v.Value = value;
            par.Change(v, updateRelated);
        }

        /// <summary>Вызов OnConnect из MCDI-скрипта программно.</summary>
        public static void ConnectTo(McParametricObject par, IEnumerable<McObjectId> targets, bool updateRelated = false)
        {
            par.ConnectToObjects(targets.ToList(), updateRelated, null);
        }

        /// <summary>Вызов пользовательского метода MCDI-скрипта.</summary>
        public static void CallScriptMethod(McParametricObject par, string methodName)
        {
            par.CallMethod(methodName);
        }

        public static void DisconnectAll(McParametricObject par)
        {
            par.Disconnect();
        }

        /// <summary>Обход графа связей ReferenceItems.</summary>
        public static IEnumerable<McObjectId> GetReferenceObjectIds(McParametricObject par, string? classNameFilter = null)
        {
            if (par.DbEntity?.ReferenceItems == null)
                yield break;

            foreach (ReferenceItem item in par.DbEntity.ReferenceItems)
            {
                if (classNameFilter != null && item.ClassName != classNameFilter)
                    continue;
                if (!item.ObjectId.IsNull)
                    yield return item.ObjectId;
            }
        }
    }
}
