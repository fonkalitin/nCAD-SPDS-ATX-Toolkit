// Template 08: McUMarker (SPDS markers)
// Source: EscSpdsMarkerInserter, ImportMCObjData

using Multicad;
using Multicad.Symbols;

namespace MyPlugin.Markers
{
    public static class McUMarkerOperations
    {
        /// <summary>
        /// Вставка маркера из базы элементов по numeric UID.
        /// </summary>
        public static McUMarker? InsertFromBase(long templateUid)
        {
            var marker = new McUMarker();
            marker.LoadFromBase(templateUid);
            marker.DbEntity.AddToCurrentDocument();
            return marker;
        }

        public static McUMarker? InsertFromBaseHex(string hexUid)
        {
            long uid = Convert.ToInt64(hexUid, 16);
            return InsertFromBase(uid);
        }

        /// <summary>
        /// Запись TAGID (ESC / позиционное обозначение).
        /// </summary>
        public static bool TrySetTagId(McUMarker marker, string tagId)
        {
            if (marker.DbEntity == null) return false;
            marker.DbEntity.ObjectProperties["TAGID"] = tagId;
            return true;
        }

        public static string? GetTagId(McUMarker marker)
        {
            return marker.DbEntity?.ObjectProperties["TAGID"]?.ToString();
        }

        /// <summary>
        /// Проверка типа объекта на чертеже.
        /// </summary>
        public static bool IsMarker(McObject? obj) => obj is McUMarker;
    }
}
