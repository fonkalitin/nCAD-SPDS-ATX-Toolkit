// Template 14: Highlight and selection helpers
// Source: METHODS.HighlightByIdsList, IDsCollector

using Multicad;
using Multicad.DatabaseServices;

namespace MyPlugin.Drawing
{
    public static class HighlightHelper
    {
        public static void Highlight(McObjectId id, bool on = true)
        {
            if (id.IsNull) return;
            id.GetObject()?.Highlight(on);
        }

        public static void HighlightMany(IEnumerable<McObjectId> ids, bool on = true)
        {
            foreach (var id in ids)
                Highlight(id, on);
        }

        public static void UnhighlightAll(IEnumerable<McObjectId> ids)
        {
            HighlightMany(ids, false);
        }

        /// <summary>
        /// Подсветка + zoom (плагин HighlightAndShow pattern).
        /// </summary>
        public static void HighlightAndZoom(McObjectId id)
        {
            Highlight(id, true);
            McObjectManager.HighlightAuto(new[] { id });
        }
    }
}
