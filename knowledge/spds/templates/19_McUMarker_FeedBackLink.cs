// Template 19: Native McUMarker attribute feedback links (SetFeedBackAtribute)
// Native C++: IMcUMarker::setFeedBackAtribute(szTag, id, szProp, iPtyType, iFeedType)
// iPtyType = mcsPropertyType (mcPropsObject=0x2000, mcPropsField=0x10000, ...)
// iFeedType = индекс типа связи в UI СПДС (проверено 24.1): 1 двусторонняя, 2 односторонняя («Базовая»)

using Multicad;
using Multicad.DatabaseServices;
using Multicad.Symbols;
using System.Drawing;

namespace MyPlugin.Markers.Links
{
    public enum SourcePropertyKind
    {
        Object = 0x2000,
        Field = 0x10000,
        Project = 0x80000,
    }

    public enum MarkerFeedBackLinkType
    {
        TwoWay = 1,
        OneWay = 2, // «Базовая» в UI СПДС = односторонняя связь
    }

    public static class McUMarkerFeedBackLinker
    {
        public static bool TryBindAttribute(
            McUMarker marker,
            string markerAttributeTag,
            McObjectId sourceObjectId,
            string sourcePropertyName,
            SourcePropertyKind sourcePropertyKind = SourcePropertyKind.Object,
            MarkerFeedBackLinkType feedType = MarkerFeedBackLinkType.OneWay)
        {
            if (marker == null || sourceObjectId.IsNull)
                return false;
            if (string.IsNullOrWhiteSpace(markerAttributeTag) || string.IsNullOrWhiteSpace(sourcePropertyName))
                return false;

            try
            {
                marker.SetFeedBackAtribute(
                    markerAttributeTag,
                    sourceObjectId,
                    sourcePropertyName,
                    (int)sourcePropertyKind,
                    (int)feedType);
                return true;
            }
            catch
            {
                return false;
            }
        }

        public static void HighlightLinkedSources(McUMarker marker, bool on = true, Color? color = null)
        {
            marker.HighLightObjects(on, color ?? Color.Yellow);
        }
    }
}
