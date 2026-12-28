// Операции с документами и копирование объектов между открытыми DWG.
// Агент вызывает их только через MCP; COM снаружи не нужен.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using HostMgd.ApplicationServices;
using Teigha.DatabaseServices;
using Teigha.Geometry;
using Application = HostMgd.ApplicationServices.Application;

namespace SpdsApiNc
{
    internal static class DocumentOps
    {
        public static object OpenDrawing(string path)
        {
            if (string.IsNullOrWhiteSpace(path)) throw new ArgumentException("path is required", nameof(path));
            var manager = Application.DocumentManager;
            if (manager == null) throw new InvalidOperationException("DocumentManager is unavailable");

            var errors = new List<string>();
            foreach (var method in manager.GetType().GetMethods(BindingFlags.Public | BindingFlags.Instance)
                .Where(m => m.Name == "Open").OrderBy(m => m.GetParameters().Length))
            {
                var parameters = method.GetParameters();
                object[] args;
                if (parameters.Length == 1 && parameters[0].ParameterType == typeof(string))
                    args = new object[] { path };
                else if (parameters.Length == 2 && parameters[0].ParameterType == typeof(string)
                    && parameters[1].ParameterType == typeof(bool))
                    args = new object[] { path, false };
                else continue;

                try
                {
                    method.Invoke(manager, args);
                    return new { ok = true, opened = path, method = method.ToString(), active = manager.MdiActiveDocument?.Name };
                }
                catch (Exception ex)
                {
                    errors.Add(method + ": " + (ex.InnerException?.Message ?? ex.Message));
                }
            }
            throw new InvalidOperationException("No supported DocumentManager.Open overload succeeded: " + string.Join(" | ", errors));
        }

        public static Dictionary<string, object> List()
        {
            var docs = new List<object>();
            var active = Application.DocumentManager.MdiActiveDocument;
            foreach (Document doc in Application.DocumentManager)
            {
                docs.Add(new Dictionary<string, object>
                {
                    ["name"] = doc.Name,
                    ["path"] = doc.IsNamedDrawing ? doc.Name : "",
                    ["named"] = doc.IsNamedDrawing,
                    ["active"] = ReferenceEquals(doc, active),
                    ["readOnly"] = doc.IsReadOnly,
                });
            }
            return new Dictionary<string, object> { ["documents"] = docs, ["count"] = docs.Count };
        }

        /// <summary>POST /api/documentClose {path, save, discard}. save=true сохраняет и закрывает. Иначе нужен discard=true.</summary>
        public static Dictionary<string, object> Close(Dictionary<string, object> req)
        {
            string key = Json.Str(req, "path");
            if (string.IsNullOrWhiteSpace(key)) throw new InvalidOperationException("path required");
            bool save = Json.Bool(req, "save", false);
            bool discard = Json.Bool(req, "discard", false);
            if (!save && !discard) throw new InvalidOperationException("для закрытия без сохранения нужен discard=true");
            var doc = Find(key) ?? throw new InvalidOperationException("документ не открыт: " + key);
            string name = doc.Name;
            if (save)
            {
                if (!doc.IsNamedDrawing) throw new InvalidOperationException("неназванный документ нельзя сохранить без пути");
                doc.CloseAndSave(doc.Name);
            }
            else doc.CloseAndDiscard();
            return new Dictionary<string, object> { ["closed"] = name, ["saved"] = save };
        }

        /// <summary>
        /// POST /api/copyObjects {sourcePath, targetPath, ids, dx, dy}.
        /// Копирует объекты исходного документа, включая лист, в модель целевого. Целевой документ должен быть активен.
        /// </summary>
        public static Dictionary<string, object> Copy(Dictionary<string, object> req)
        {
            string sourcePath = Json.Str(req, "sourcePath");
            string targetPath = Json.Str(req, "targetPath");
            SpdsAuthoring.RequireDocument(targetPath);
            var source = Find(sourcePath) ?? throw new InvalidOperationException("исходный документ не открыт: " + sourcePath);
            var target = Find(targetPath) ?? throw new InvalidOperationException("целевой документ не открыт: " + targetPath);
            var handles = Json.Longs(req, "ids");
            if (handles.Count == 0) throw new InvalidOperationException("ids required");
            double dx = Json.Dbl(req, "dx");
            double dy = Json.Dbl(req, "dy");

            var ids = new ObjectIdCollection();
            foreach (long handle in handles)
            {
                if (!source.Database.TryGetObjectId(new Handle(handle), out ObjectId oid) || oid.IsNull || oid.IsErased)
                    throw new InvalidOperationException("в исходном документе нет объекта " + handle);
                ids.Add(oid);
            }

            ObjectId owner = target.Database.CurrentSpaceId;
            var mapping = new IdMapping();
            source.Database.WblockCloneObjects(ids, owner, mapping, DuplicateRecordCloning.Replace, false);

            var copied = new List<object>();
            using (var tr = target.Database.TransactionManager.StartTransaction())
            {
                foreach (long handle in handles)
                {
                    source.Database.TryGetObjectId(new Handle(handle), out ObjectId oldId);
                    IdPair pair = mapping[oldId];
                    if (pair.Value.IsNull) throw new InvalidOperationException("копия не создана для " + handle);
                    var ent = tr.GetObject(pair.Value, OpenMode.ForWrite) as Entity;
                    if (ent != null && (dx != 0 || dy != 0))
                        ent.TransformBy(Matrix3d.Displacement(new Vector3d(dx, dy, 0)));
                    copied.Add(new Dictionary<string, object>
                    {
                        ["source"] = handle,
                        ["id"] = pair.Value.Handle.Value,
                        ["className"] = ent == null ? pair.Value.ObjectClass.Name : ent.GetRXClass().Name,
                    });
                }
                tr.Commit();
            }
            return new Dictionary<string, object> { ["copied"] = copied, ["count"] = copied.Count };
        }

        private static Document Find(string key)
        {
            string full = "";
            try { full = Path.GetFullPath(key); } catch { full = key; }
            foreach (Document doc in Application.DocumentManager)
            {
                if (string.Equals(doc.Name, key, StringComparison.OrdinalIgnoreCase)) return doc;
                if (!doc.IsNamedDrawing) continue;
                string path = doc.Name;
                try { path = Path.GetFullPath(path); } catch { }
                if (string.Equals(path, full, StringComparison.OrdinalIgnoreCase)) return doc;
            }
            return null;
        }
    }
}
