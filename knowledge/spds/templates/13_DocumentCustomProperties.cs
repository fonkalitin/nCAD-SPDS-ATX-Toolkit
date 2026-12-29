// Template 13: Document CustomProperties
// Source: GLOBALEVENTS, печать форматов ProjectMetadata

using Multicad;
using App = HostMgd.ApplicationServices;

namespace MyPlugin.Document
{
    public static class DocumentPropertiesHelper
    {
        public const string PluginVersionKey = "MYPLUGIN_VERSION";
        public const string ProjectNameKey = "MYPLUGIN_PROJECT";

        public static McDocument? GetActiveDocument()
        {
            return App.Application.DocumentManager.MdiActiveDocument as McDocument;
        }

        public static string? GetCustomProperty(McDocument doc, string key)
        {
            return doc.CustomProperties[key]?.ToString();
        }

        public static void SetCustomProperty(McDocument doc, string key, object value)
        {
            doc.CustomProperties[key] = value;
        }

        public static void EnsurePluginVersion(McDocument doc, string version)
        {
            if (string.IsNullOrEmpty(GetCustomProperty(doc, PluginVersionKey)))
                SetCustomProperty(doc, PluginVersionKey, version);
        }
    }
}
