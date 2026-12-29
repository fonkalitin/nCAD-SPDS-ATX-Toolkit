// Template 17: Config-driven attribute mapping
// Source: AttributeMappingsStore.cs (ImportMCObjData)

using System.Text.Json;
using System.Text.Json.Serialization;

namespace MyPlugin.Config
{
    public sealed class AttributeMappingEntry
    {
        [JsonPropertyName("sourceAttribute")]
        public string SourceAttribute { get; set; } = "";

        [JsonPropertyName("targetColumn")]
        public string TargetColumn { get; set; } = "";

        [JsonPropertyName("objectType")]
        public string ObjectType { get; set; } = "McParametricObject";
    }

    public sealed class AttributeMappingsConfig
    {
        [JsonPropertyName("mappings")]
        public List<AttributeMappingEntry> Mappings { get; set; } = new();
    }

    public static class AttributeMappingsStore
    {
        public static AttributeMappingsConfig Load(string configPath)
        {
            if (!File.Exists(configPath))
                return new AttributeMappingsConfig();

            string json = File.ReadAllText(configPath);
            return JsonSerializer.Deserialize<AttributeMappingsConfig>(json) ?? new AttributeMappingsConfig();
        }

        public static void Save(string configPath, AttributeMappingsConfig config)
        {
            var options = new JsonSerializerOptions { WriteIndented = true };
            string json = JsonSerializer.Serialize(config, options);
            File.WriteAllText(configPath, json);
        }

        public static string GetConfigPathAdjacentToDll()
        {
            string dir = Path.GetDirectoryName(typeof(AttributeMappingsStore).Assembly.Location) ?? ".";
            return Path.Combine(dir, "myplugin_config.json");
        }
    }
}

// плагин reference: prpr_kipdata_config.json
// Maps grid columns ↔ ParamObj.Public / McUMarker.ObjectProperties / McTable cells
