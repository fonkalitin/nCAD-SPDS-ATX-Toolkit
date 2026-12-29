// Template 09: CustomEntity skeleton
// Source: BaseExtObject, OBJECTS.cs
// WARNING: для самостоятельного порта (без ElementId) используй McCustomBase —
// McCustomNativeBase + свой GUID без нативного TypeID → hang в ctor.

using Multicad;
using Multicad.CustomObjectBase;
using Multicad.DatabaseServices;
using Multicad.Runtime;

namespace MyPlugin.CustomObjects
{
    /// <summary>
    /// Минимальный кастомный объект MultiCAD .NET (ветка плагин / ParamObj).
    /// GUID должен быть уникальным и постоянным между версиями!
    /// </summary>
    [CustomEntity("{00000000-0000-0000-0000-000000000001}", "MY_SAMPLE_OBJ", "[MY] SAMPLE OBJECT")]
    public class MySampleExtObject : McCustomNativeBase
    {
        public override void OnDraw(GeometryBuilder dc)
        {
            base.OnDraw(dc);
            // Каждый интерактивный примитив — свой GSMarker (см. template 12)
            dc.SetGSMarker(GsMarkerRanges.UserGeometryStart);
            // dc.Line(...); dc.Circle(...); dc.Text(...);
        }

        public override bool OnEdit(McEntity ent, McObjectId id)
        {
            // Открыть WPF-диалог редактирования (template 10)
            return true;
        }

        protected override void OnUpdate()
        {
            base.OnUpdate();
            // Пересчёт геометрии / параметров
        }
    }

    /// <summary>
    /// Заглушка диапазона GSMarker — заменить на template 12.
    /// </summary>
    internal static class GsMarkerRanges
    {
        public const int UserGeometryStart = 120598;
    }
}
