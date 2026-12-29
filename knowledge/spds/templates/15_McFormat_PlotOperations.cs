// Template 15: McFormat and plot operations
// Source: печать форматов FormatCollector, PlotService

using Multicad.Symbols;

namespace MyPlugin.Plot
{
    public sealed class FormatCollector
    {
        /// <summary>
        /// Сбор всех McFormat на листе/модели.
        /// </summary>
        public static List<McFormat> CollectNativeFormats(bool includeModelSpace, object? sheetContext)
        {
            List<McFormat>? formats = McFormat.GetAllFormats(includeModelSpace, sheetContext);
            return formats ?? new List<McFormat>();
        }

        /// <summary>
        /// DTO для унификации native + custom плагин formats.
        /// </summary>
        public sealed class PlotTarget
        {
            public string Name { get; init; } = "";
            public McFormat? NativeFormat { get; init; }
            public McObjectId? CustomFormatId { get; init; }
            public bool IsPrprFormat => CustomFormatId.HasValue && !CustomFormatId.Value.IsNull;

            public static PlotTarget FromNative(McFormat format) =>
                new() { Name = format.ToString() ?? "Format", NativeFormat = format };
        }
    }

    // печать форматов commands: PRINT, PRINT_FASTPDF, PRINT_FASTPLOT
    // Plot via COM PlotToFile / PlotToDevice or PlotEnginePlotService fallback
}
