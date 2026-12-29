// Template 12: GSMarker constant ranges

namespace MyPlugin.Graphics
{
    /// <summary>
    /// Централизованные диапазоны GSMarker для OnDraw(GeometryBuilder).
    /// Каждый тип интерактивной геометрии — свой диапазон, без пересечений.
    /// </summary>
    public static class GsMarkerRegistry
    {
        private const int DefaultStart = 120598;
        private const int DefaultRange = 50000;
        private const int DefaultVoid = 1;

        public static int UserGeometryStart { get; set; } = DefaultStart;
        public static int UserGeometryEnd => UserGeometryStart + DefaultRange;

        public static int WireStatusStart { get; set; } = UserGeometryEnd + DefaultVoid;
        public static int WireStatusEnd => WireStatusStart + DefaultRange;

        public static int ServiceGeometryStart { get; set; } = WireStatusEnd + DefaultVoid;
        public static int ServiceGeometryEnd => ServiceGeometryStart + DefaultRange;

        public static int EmbeddedFieldStart { get; set; } = ServiceGeometryEnd + DefaultVoid;
        public static int EmbeddedFieldEnd => EmbeddedFieldStart + DefaultRange;

        public static int OsnapMarkerStart { get; set; } = EmbeddedFieldEnd + DefaultVoid;
        public static int OsnapMarkerEnd => OsnapMarkerStart + DefaultRange;

        public static int AuxiliaryGraphicsStart { get; set; } = OsnapMarkerEnd + DefaultVoid;
        public static int AuxiliaryGraphicsEnd => AuxiliaryGraphicsStart + DefaultRange;

        /// <summary>Single marker for interaction points (плагин: 320598).</summary>
        public const int InteractionPoint = 320598;

        public static bool IsUserGeometry(int marker) =>
            marker >= UserGeometryStart && marker < UserGeometryEnd;

        public static bool IsWireStatus(int marker) =>
            marker >= WireStatusStart && marker < WireStatusEnd;
    }
}
