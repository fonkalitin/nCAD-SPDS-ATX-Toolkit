// Геометрия примитивов, которые CAD-мост (:5080) отдаёт как type="Unknown":
// PolyFaceMesh, Solid, Trace, Leader, Ole2Frame, Viewport и ImpCurve (прокси объектов СПДС).
using System;
using System.Collections.Generic;
using Teigha.DatabaseServices;
using Teigha.Geometry;

namespace SpdsApiNc
{
    public static class EntityKindReader
    {
        public static Dictionary<string, object> Read(long handle, int maxVertices)
        {
            var db = HostMgd.ApplicationServices.Application.DocumentManager.MdiActiveDocument?.Database
                ?? throw new InvalidOperationException("нет активного документа");
            if (!db.TryGetObjectId(new Handle(handle), out var oid) || oid.IsErased)
                throw new InvalidOperationException("объект " + handle + " не найден");
            using var tr = db.TransactionManager.StartTransaction();
            var e = tr.GetObject(oid, OpenMode.ForRead) as Entity
                ?? throw new InvalidOperationException("объект " + handle + " не примитив");
            var r = new Dictionary<string, object>
            {
                ["id"] = handle,
                ["handle"] = handle.ToString("X"),
                ["runtimeType"] = e.GetType().FullName,
                ["layer"] = e.Layer,
                ["space"] = Space(tr, e),
                ["extents"] = Extents(e),
            };
            switch (e)
            {
                case PolyFaceMesh mesh:
                    r["kind"] = "PolyFaceMesh";
                    r["geometry"] = Mesh(tr, mesh, maxVertices);
                    break;
                case Solid solid:
                    r["kind"] = "Solid2d";
                    r["geometry"] = Quad(solid.GetPointAt, solid.Thickness, solid.Normal);
                    break;
                case Trace trace:
                    r["kind"] = "Trace";
                    r["geometry"] = Quad(trace.GetPointAt, trace.Thickness, trace.Normal);
                    break;
                case Leader leader:
                    r["kind"] = "Leader";
                    r["geometry"] = LeaderGeometry(leader);
                    break;
                case Viewport vp:
                    r["kind"] = "Viewport";
                    r["geometry"] = new Dictionary<string, object>
                    {
                        ["number"] = vp.Number,
                        ["center"] = P(vp.CenterPoint),
                        ["width"] = vp.Width,
                        ["height"] = vp.Height,
                        ["viewCenter"] = new[] { vp.ViewCenter.X, vp.ViewCenter.Y },
                        ["viewHeight"] = vp.ViewHeight,
                        ["customScale"] = vp.CustomScale,
                        ["on"] = vp.On,
                        ["locked"] = vp.Locked,
                    };
                    break;
                case Ole2Frame:
                    r["kind"] = "Ole2Frame";
                    break;
                // Teigha.DatabaseServices.ImpCurve — internal-тип, доступен только по имени.
                case Entity when e.GetType().Name == "ImpCurve":
                    r["kind"] = "SpdsProxy";
                    var id = ObjectReader.FromHandle(handle);
                    r["spdsClass"] = ObjectReader.ClassName(id);
                    r["spdsKind"] = ObjectReader.Kind(id);
                    break;
                default:
                    r["kind"] = "Other";
                    break;
            }
            tr.Commit();
            return r;
        }

        static string Space(Transaction tr, Entity e)
        {
            var owner = tr.GetObject(e.OwnerId, OpenMode.ForRead) as BlockTableRecord;
            if (owner == null || !owner.IsLayout) return "block";
            return owner.Name.Equals(BlockTableRecord.ModelSpace, StringComparison.OrdinalIgnoreCase) ? "model" : "paper";
        }

        static object Extents(Entity e)
        {
            try
            {
                var x = e.GeometricExtents;
                return new { min = P(x.MinPoint), max = P(x.MaxPoint) };
            }
            catch { return null; }
        }

        static object Quad(Func<short, Point3d> at, double thickness, Vector3d normal)
        {
            var pts = new List<double[]>();
            for (short i = 0; i < 4; i++) pts.Add(P(at(i)));
            return new { points = pts, thickness, normal = new[] { normal.X, normal.Y, normal.Z } };
        }

        static object LeaderGeometry(Leader leader)
        {
            var pts = new List<double[]>();
            for (int i = 0; i < leader.NumVertices; i++) pts.Add(P(leader.VertexAt(i)));
            return new
            {
                vertices = pts,
                hasArrowHead = leader.HasArrowHead,
                isSplined = leader.IsSplined,
                annotation = leader.Annotation.IsNull ? null : leader.Annotation.Handle.ToString(),
                dimensionStyle = leader.DimensionStyleName,
            };
        }

        static object Mesh(Transaction tr, PolyFaceMesh mesh, int maxVertices)
        {
            var vertices = new List<double[]>();
            var faces = new List<int[]>();
            int vertexCount = 0, faceCount = 0;
            foreach (ObjectId sub in mesh)
            {
                var o = tr.GetObject(sub, OpenMode.ForRead);
                if (o is PolyFaceMeshVertex v)
                {
                    if (vertexCount++ < maxVertices) vertices.Add(P(v.Position));
                }
                else if (o is FaceRecord f)
                {
                    if (faceCount++ < maxVertices)
                    {
                        var idx = new int[4];
                        for (short i = 0; i < 4; i++) idx[i] = f.GetVertexAt(i);
                        faces.Add(idx);
                    }
                }
            }
            return new { vertexCount, faceCount, truncated = vertexCount > maxVertices || faceCount > maxVertices, vertices, faces };
        }

        static double[] P(Point3d p) => new[] { p.X, p.Y, p.Z };
    }
}
