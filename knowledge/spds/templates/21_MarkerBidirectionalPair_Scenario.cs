// Template 21: Scenario — two McUMarkers + bidirectional attribute link
// Command demo: place two markers and bind pos ↔ linked_pos (TwoWay FeedBack)
//
// Prerequisites:
// - nanoCAD with SPDS module loaded
// - Marker template in element DB with attributes: "pos", "linked_pos" (or adjust names)
// - Template hex UID (плагин ESC example: 5340D7F4C95B38EE)

using Multicad;
using Multicad.Geometry;
using Multicad.Runtime;
using Multicad.Symbols;
using MyPlugin.Markers.Links;
using App = HostMgd.ApplicationServices;
using Ed = HostMgd.EditorInput;

namespace MyPlugin.Markers.Scenarios
{
    [ContainsCommands]
    public static class MarkerBidirectionalPairScenario
    {
        // Замените на UID вашего шаблона маркера из БД элементов СПДС
        private const string TemplateHexUid = "5340D7F4C95B38EE";

        private const string AttrMaster = "pos";         // атрибут маркера-мастера
        private const string AttrSlave = "linked_pos";   // атрибут маркера-ведомого

        /// <summary>
        /// Сценарий: вставить два маркера, установить двустороннюю связь между их атрибутами.
        /// </summary>
        [CommandMethod("MY_MARKER_PAIR_2WAY", CommandFlags.NoCheck | CommandFlags.NoPrefix | CommandFlags.Modal)]
        public static void PlaceTwoMarkersWithBidirectionalLink()
        {
            var ed = App.Application.DocumentManager.MdiActiveDocument.Editor;

            if (!TryParseTemplateUid(out long templateUid))
            {
                ed.WriteMessage("\nНеверный TemplateHexUid.");
                return;
            }

            // --- Шаг 1: размещение маркера A (мастер) ---
            var markerA = InsertMarkerAt(templateUid, 100.0, 200.0);
            if (markerA?.DbEntity == null)
            {
                ed.WriteMessage("\nНе удалось вставить маркер A. Проверьте UID и модуль СПДС.");
                return;
            }

            McUMarkerFeedBackLinker.TryWriteMarkerProperty(markerA, AttrMaster, "TI-101");
            ed.WriteMessage($"\nМаркер A: ID={markerA.DbEntity.ID}, {AttrMaster}=TI-101");

            // --- Шаг 2: размещение маркера B (ведомый) ---
            var markerB = InsertMarkerAt(templateUid, 250.0, 200.0);
            if (markerB?.DbEntity == null)
            {
                ed.WriteMessage("\nНе удалось вставить маркер B.");
                return;
            }

            ed.WriteMessage($"\nМаркер B: ID={markerB.DbEntity.ID}");

            // --- Шаг 3: двусторонняя native-связь B.linked_pos ↔ A.pos ---
            // SetFeedBackAtribute: приёмник=markerB, источник=markerA
            bool linkedBfromA = McUMarkerFeedBackLinker.TryBindAttribute(
                markerB,
                markerAttributeTag: AttrSlave,
                sourceObjectId: markerA.DbEntity.ID,
                sourcePropertyName: AttrMaster,
                sourcePropertyKind: SourcePropertyKind.Object,
                feedType: MarkerFeedBackLinkType.TwoWay);

            if (!linkedBfromA)
            {
                ed.WriteMessage("\nSetFeedBackAtribute (B←A TwoWay) не выполнен — проверьте имена атрибутов в шаблоне MCDI.");
                return;
            }

            // --- Шаг 4 (опционально): обратная связь A.pos ← B.linked_pos для симметрии ---
            // На практике одной TwoWay-связи может быть достаточно; второй вызов — для явной симметрии API.
            bool linkedAfromB = McUMarkerFeedBackLinker.TryBindAttribute(
                markerA,
                markerAttributeTag: AttrMaster,
                sourceObjectId: markerB.DbEntity.ID,
                sourcePropertyName: AttrSlave,
                sourcePropertyKind: SourcePropertyKind.Object,
                feedType: MarkerFeedBackLinkType.TwoWay);

            ed.WriteMessage(linkedAfromB
                ? "\nДвусторонняя пара связей установлена (B↔A)."
                : "\nОбратная связь A←B не установлена (возможно, достаточно одной TwoWay).");

            // --- Шаг 5: проверка ---
            McUMarkerFeedBackLinker.HighlightLinkedSources(markerB, on: true);
            ed.WriteMessage($"\nB.{AttrSlave} = '{McUMarkerFeedBackLinker.ReadMarkerProperty(markerB, AttrSlave)}'");

            // Изменение мастера должно обновить ведомого (и наоборот при TwoWay)
            McUMarkerFeedBackLinker.TryWriteMarkerProperty(markerA, AttrMaster, "TI-102");
            ed.WriteMessage($"\nПосле смены A.{AttrMaster}→TI-102: B.{AttrSlave}='{McUMarkerFeedBackLinker.ReadMarkerProperty(markerB, AttrSlave)}'");
        }

        /// <summary>
        /// Альтернатива: односторонняя RTF-связь B.linked_pos ← A.pos (без обратного propagation).
        /// </summary>
        [CommandMethod("MY_MARKER_PAIR_RTF", CommandFlags.NoCheck | CommandFlags.NoPrefix | CommandFlags.Modal)]
        public static void PlaceTwoMarkersWithRtfReference()
        {
            var ed = App.Application.DocumentManager.MdiActiveDocument.Editor;
            if (!TryParseTemplateUid(out long templateUid)) return;

            var markerA = InsertMarkerAt(templateUid, 100.0, 350.0);
            var markerB = InsertMarkerAt(templateUid, 250.0, 350.0);
            if (markerA?.DbEntity == null || markerB?.DbEntity == null) return;

            McUMarkerFeedBackLinker.TryWriteMarkerProperty(markerA, AttrMaster, "PI-201");

            if (MarkerPropertyReferenceLinker.TryLinkMarkerToMarker(
                    markerB, AttrSlave, markerA, AttrMaster, out uint refId))
            {
                ed.WriteMessage($"\nRTF-ссылка создана: B.{AttrSlave} ← A.{AttrMaster}, refId={refId}");
            }
            else
            {
                ed.WriteMessage("\nНе удалось создать ReferenceInfo-ссылку.");
            }
        }

        private static McUMarker? InsertMarkerAt(long templateUid, double x, double y)
        {
            var marker = new McUMarker();
            if (!marker.LoadFromBase(templateUid))
                return null;

            marker.DbEntity.AddToCurrentDocument();

            // Перемещение якоря — адаптируйте под ваш helper (см. EscCadGeometryHelper в плагин)
            try
            {
                marker.DbEntity.Origin = new Point3d(x, y, 0);
            }
            catch
            {
                // Fallback: если Origin недоступен — PlaceObject() интерактивно
            }

            return marker;
        }

        private static bool TryParseTemplateUid(out long uid)
        {
            uid = 0;
            try
            {
                uid = Convert.ToInt64(TemplateHexUid, 16);
                return uid != 0;
            }
            catch
            {
                return false;
            }
        }
    }
}
