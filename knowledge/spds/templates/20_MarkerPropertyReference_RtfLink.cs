// Template 20: Property references via ReferenceInfo + RTF (McDbObject.AddReference)
// SDK: mapimgd.xml — Multicad.DatabaseServices.ReferenceInfo, McDbObject.AddReference
// Direction: always source → receiver (one-way auto-update when source changes)

using Multicad;
using Multicad.DatabaseServices;
using Multicad.Symbols;

namespace MyPlugin.Markers.Links
{
    /// <summary>
    /// Односторонняя связь свойств через ReferenceInfo + RTF-конструкцию &lt;ref id="..."&gt;.
    /// Применимо к McUMarker, McTable, McParametricObject — любому McDbObject со строковым свойством-приёмником.
    /// </summary>
    public static class MarkerPropertyReferenceLinker
    {
        /// <summary>
        /// Шаг 1+2 SDK: регистрация ссылки и запись RTF в свойство-приёмник.
        /// </summary>
        /// <param name="receiver">Объект-приёмник (владелец строкового свойства).</param>
        /// <param name="targetPropertyName">Свойство-приёмник (только string / RTF).</param>
        /// <param name="sourceObjectId">Объект-источник.</param>
        /// <param name="sourcePropertyName">Свойство-источник.</param>
        /// <param name="sourcePropertyType">Object / Field / Project.</param>
        /// <param name="currentSourceValue">Текущее значение источника для вставки в RTF.</param>
        /// <param name="refId">ID ссылки внутри приёмника (для RemoveReference / GetReferenceInfo).</param>
        public static bool TryCreatePropertyReference(
            McDbObject receiver,
            string targetPropertyName,
            McObjectId sourceObjectId,
            string sourcePropertyName,
            ReferenceInfo.PropertyType sourcePropertyType,
            string currentSourceValue,
            out uint refId)
        {
            refId = 0;
            if (receiver == null || sourceObjectId.IsNull)
                return false;

            var info = new ReferenceInfo(
                sourceObjectId,
                sourcePropertyName,
                sourcePropertyType,
                targetPropertyName);

            // Formula по умолчанию — прямая подстановка значения источника
            info.Formula = "$"; // SDK: $ = значение свойства-источника (проверить POC)

            if (!receiver.AddReference(info, out refId) || refId == 0)
                return false;

            string rtf = BuildRefRtf(refId, currentSourceValue);
            receiver.ObjectProperties[targetPropertyName] = rtf;
            return true;
        }

        /// <summary>
        /// RTF-конструкция по требованию SDK (без неё ссылка считается «висящей» и удаляется).
        /// </summary>
        public static string BuildRefRtf(uint refId, string sourceValue)
        {
            // Экранирование минимальное — для production добавить RTF-escape
            return $@"{{\rtf1\ansi <ref id=""{refId}"">{sourceValue}</ref>}}";
        }

        /// <summary>Получить все зарегистрированные ссылки объекта.</summary>
        public static ReferenceInfoCollection? GetReferences(McDbObject obj)
        {
            return obj?.GetReferences();
        }

        /// <summary>Удалить ссылку по refId.</summary>
        public static bool TryRemoveReference(McDbObject obj, uint refId)
        {
            return obj?.RemoveReference(refId) ?? false;
        }

        /// <summary>
        /// Связать атрибут маркера B с атрибутом маркера A (маркер→маркер, односторонняя RTF-ссылка).
        /// </summary>
        public static bool TryLinkMarkerToMarker(
            McUMarker receiverMarker,
            string receiverAttribute,
            McUMarker sourceMarker,
            string sourceAttribute,
            out uint refId)
        {
            refId = 0;
            if (receiverMarker?.DbEntity == null || sourceMarker?.DbEntity == null)
                return false;

            string sourceValue = sourceMarker.DbEntity.ObjectProperties[sourceAttribute]?.ToString() ?? "";

            return TryCreatePropertyReference(
                receiverMarker.DbEntity,
                receiverAttribute,
                sourceMarker.DbEntity.ID,
                sourceAttribute,
                ReferenceInfo.PropertyType.Object,
                sourceValue,
                out refId);
        }
    }
}
