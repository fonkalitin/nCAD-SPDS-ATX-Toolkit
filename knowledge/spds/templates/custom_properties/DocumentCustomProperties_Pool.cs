// CustomProperties pool: document + sheet read/write (Habr 226563 pattern)
// Source: https://habr.com/ru/companies/nanosoft/articles/226563/

using Multicad;
using Multicad.Runtime;

namespace MyPlugin.CustomProperties
{
    public static class DocumentCustomPropertiesPool
    {
        [CommandMethod("MY_WRITE_DOC_PROPS", CommandFlags.NoCheck | CommandFlags.NoPrefix)]
        public static void WriteDocumentAndSheetProperties()
        {
            McDocument? sheet = McDocumentsManager.GetActiveSheet();
            if (sheet != null)
                sheet.CustomProperties["Layout Property 1"] = "Value on active layout";

            McDocument? doc = McDocumentsManager.GetActiveDoc();
            if (doc == null)
                return;

            doc.CustomProperties["Document Property 1"] = "Value on document";
            doc.CustomProperties["MYPLUGIN_VERSION"] = "1.0.0";
        }

        [CommandMethod("MY_READ_DOC_PROPS", CommandFlags.NoCheck | CommandFlags.NoPrefix)]
        public static void ReadDocumentAndSheetProperties()
        {
            McDocument? doc = McDocumentsManager.GetActiveDoc();
            McDocument? sheet = McDocumentsManager.GetActiveSheet();
            if (doc == null)
                return;

            string docVal = doc.CustomProperties["Document Property 1"]?.ToString() ?? "(empty)";
            string sheetVal = sheet?.CustomProperties["Layout Property 1"]?.ToString() ?? "(empty)";

            McConsole.WriteLine($"Document: {docVal}");
            McConsole.WriteLine($"Sheet: {sheetVal}");
        }

        public static string? GetString(McDocument doc, string key)
        {
            return doc.CustomProperties[key]?.ToString();
        }

        public static void SetString(McDocument doc, string key, string value)
        {
            doc.CustomProperties[key] = value;
        }

        public static bool HasKey(McDocument doc, string key)
        {
            return doc.CustomProperties[key] != null;
        }
    }
}
