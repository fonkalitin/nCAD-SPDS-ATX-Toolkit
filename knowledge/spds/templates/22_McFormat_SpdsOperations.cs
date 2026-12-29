// Template 22: McFormat — SPDS drawing formats
// Sources: печать форматов SpdsFormatHelper, MAINCOMANDS format chain, SDK mapimgd.xml

using Multicad;
using Multicad.DatabaseServices;
using Multicad.Geometry;
using Multicad.Objects;
using Multicad.Symbols;

namespace MyPlugin.SpdsFormats
{
    public static class McFormatOperations
    {
        /// <summary>Все форматы СПДС на активном листе.</summary>
        public static List<McFormat> GetFormatsOnActiveSheet(bool onlyAutonumbered = false)
        {
            McDocument? doc = McDocument.WorkingDocument;
            McDocument? sheet = doc?.ActiveDocSheet;
            if (sheet == null)
                return new List<McFormat>();

            return McFormat.GetAllFormats(onlyAutonumbered, sheet) ?? new List<McFormat>();
        }

        /// <summary>Формат, содержащий точку на листе.</summary>
        public static McFormat? GetFormatAtPoint(Point3d point, McDocument? sheet = null)
        {
            sheet ??= McDocument.WorkingDocument?.ActiveDocSheet;
            if (sheet == null)
                return null;

            return McFormat.GetFormatAtPoint(point, sheet);
        }

        /// <summary>
        /// Создание следующего листа цепочки форматов (нативный SPDS).
        /// Для плагин custom — см. McParametricObject.Initialize + ConnectToObjects.
        /// </summary>
        public static McFormat? CreateNextInChain(McFormat current)
        {
            return current?.CreateNextFormat();
        }

        /// <summary>
        /// Программная цепочка через McParametricObject (плагин pattern).
        /// formatElementId — ElementID из БД (long), не hex UID.
        /// </summary>
        public static McParametricObject AppendLinkedFormat(
            McParametricObject previousFormat,
            long formatElementId,
            double offsetXmm)
        {
            var next = new McParametricObject();
            next.Initialize(formatElementId);
            next.SetImplementationAndProcess(previousFormat.Implementation);

            Point3d prevOrigin = previousFormat.Origin;
            next.Origin = new Point3d(prevOrigin.X + offsetXmm, prevOrigin.Y, prevOrigin.Z);
            next.DbEntity.AddToCurrentDocument();

            next.ConnectToObjects(new[] { previousFormat.ID }, updateRelatedImmediately: false, extraParams: null);
            return next;
        }

        public static bool IsPointInsideFormat(Point3d point, McFormat format)
        {
            return format?.PointInFormat(point) ?? false;
        }
    }
}
