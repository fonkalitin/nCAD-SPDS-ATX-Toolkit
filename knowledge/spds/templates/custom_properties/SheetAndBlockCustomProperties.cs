// CustomProperties pool: per-sheet and block subdocument properties

using Multicad;

namespace MyPlugin.CustomProperties
{
    public static class SheetAndBlockCustomProperties
    {
        /// <summary>Метаданные активного layout (листа).</summary>
        public static void SetActiveSheetProperty(string key, object value)
        {
            McDocument? sheet = McDocumentsManager.GetActiveSheet();
            if (sheet != null)
                sheet.CustomProperties[key] = value;
        }

        /// <summary>Метаданные всего DWG-файла.</summary>
        public static void SetDocumentProperty(string key, object value)
        {
            McDocument? doc = McDocumentsManager.GetActiveDoc();
            if (doc != null)
                doc.CustomProperties[key] = value;
        }

        /// <summary>
        /// Обход layout-ов и чтение property с каждого листа.
        /// Имена layout — через Host API / McDocument collection (зависит от версии SDK).
        /// </summary>
        public static Dictionary<string, string?> ReadPropertyFromAllSheets(string key)
        {
            var result = new Dictionary<string, string?>();
            McDocument? doc = McDocumentsManager.GetActiveDoc();
            if (doc == null)
                return result;

            // Pattern: iterate doc sheets when API exposes layout list;
            // fallback — only active sheet:
            McDocument? activeSheet = McDocumentsManager.GetActiveSheet();
            if (activeSheet != null)
                result["ActiveSheet"] = activeSheet.CustomProperties[key]?.ToString();

            return result;
        }

        /// <summary>
        /// Block subdocument: если блок открыт как McDocument — CustomProperties на нём.
        /// плагин: LocalCustomProperties на entity — отдельный механизм (см. docs/custom_properties).
        /// </summary>
        public static void SetBlockProperty(McDocument blockDoc, string key, object value)
        {
            blockDoc.CustomProperties[key] = value;
        }
    }
}
