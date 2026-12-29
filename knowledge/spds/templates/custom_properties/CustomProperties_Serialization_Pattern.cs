// CustomProperties pool: serialize complex data to XML string property (плагин pattern)

using System.Text;
using System.Xml.Serialization;
using Multicad;

namespace MyPlugin.CustomProperties
{
    public static class CustomPropertiesSerialization
    {
        public const string KeywordHighlightKey = "MYPLUGIN_KEYWORDHIGHLIGHT";
        public const string SubstancesKey = "MYPLUGIN_PROJECTSUBSTANCES";

        public static void SaveKeywordMappings(McDocument doc, List<KeywordColorMapping> mappings)
        {
            doc.CustomProperties[KeywordHighlightKey] = SerializeToXml(mappings);
        }

        public static List<KeywordColorMapping>? LoadKeywordMappings(McDocument doc)
        {
            object? raw = doc.CustomProperties[KeywordHighlightKey];
            if (raw == null)
                return null;

            return DeserializeFromXml<List<KeywordColorMapping>>(raw.ToString()!);
        }

        public static string SerializeToXml<T>(T obj)
        {
            var serializer = new XmlSerializer(typeof(T));
            using var sw = new StringWriter();
            serializer.Serialize(sw, obj);
            return sw.ToString();
        }

        public static T? DeserializeFromXml<T>(string xml) where T : class
        {
            var serializer = new XmlSerializer(typeof(T));
            using var reader = new StringReader(xml);
            return serializer.Deserialize(reader) as T;
        }

        /// <summary>плагин mode stamp — simple string, no serialization.</summary>
        public static void SetDocumentMode(McDocument doc, string mode)
        {
            // плагин: "DESIGNDOCMODE" | "ESTIMATEMODE"
            doc.CustomProperties["MYPLUGIN_CURRENTMODE"] = mode;
        }

        public static string? GetDocumentMode(McDocument doc)
        {
            return doc.CustomProperties["MYPLUGIN_CURRENTMODE"]?.ToString();
        }
    }

    [Serializable]
    public class KeywordColorMapping
    {
        public string Keyword { get; set; } = "";
        public int ColorIndex { get; set; }
    }
}
