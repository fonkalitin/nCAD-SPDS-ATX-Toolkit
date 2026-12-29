// Template 04: Selection and ObjectFilter
// Source: METHODS.IDsCollector, ImportMCObjData

using Multicad;
using Multicad.DatabaseServices;
using HostMgd.EditorInput;
using Teigha.DatabaseServices;
using App = HostMgd.ApplicationServices;

namespace MyPlugin.Drawing
{
    public static class SelectionHelper
    {
        /// <summary>
        /// Pre-selection (pick set) или интерактивный запрос.
        /// На команде обязателен CommandFlags.UsePickSet; SelectImplied() — первым делом в методе.
        /// </summary>
        public static McObjectId[] GetSelectedIds(string prompt = "\nВыберите объекты:")
        {
            var ed = App.Application.DocumentManager.MdiActiveDocument.Editor;
            McObjectId[] result = Array.Empty<McObjectId>();

            PromptSelectionResult implied = ed.SelectImplied();
            if (implied.Status == PromptStatus.OK && implied.Value != null)
            {
                ObjectId[] dbIds = implied.Value.GetObjectIds();
                if (dbIds is { Length: > 0 })
                {
                    result = new McObjectId[dbIds.Length];
                    for (int i = 0; i < dbIds.Length; i++)
                        result[i] = McObjectId.FromOldIdPtr(dbIds[i].OldIdPtr);
                }
            }

            if (result.Length == 0)
                result = McObjectManager.SelectObjects(prompt) ?? Array.Empty<McObjectId>();

            // Сброс pick set обязателен (METHODS.IDsCollector).
            ed.SetImpliedSelection(SelectionSet.FromObjectIds(null));
            return result;
        }

        /// <summary>
        /// Обход документа по GUID кастомного объекта.
        /// </summary>
        public static McObjectId[] FindByExtObjGuid(Guid extObjGuid)
        {
            ObjectFilter filter = ObjectFilter.Create(false);
            filter.AddExtObjGuidConstraint(extObjGuid);
            return filter.GetObjects() ?? Array.Empty<McObjectId>();
        }

        /// <summary>
        /// Получить runtime-объект с проверкой типа.
        /// </summary>
        public static T? GetObjectOfType<T>(McObjectId id) where T : McObject
        {
            if (id.IsNull) return null;
            return id.GetObjectOfType<T>();
        }
    }
}
