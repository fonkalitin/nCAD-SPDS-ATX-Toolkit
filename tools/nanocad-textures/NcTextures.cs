// NCTEX<ver> <файл задания> — материалы с диффузной фото-текстурой для активного чертежа.
// Задание: UTF-8, поля через TAB, # — комментарий.
//   DOC   имя_документа   (целевой документ; без строки — активный)
//   MAT   имя  картинка  плитка_x_мм  плитка_y_мм  плитка_z_мм  box|planar|cylinder|sphere
//   LAYER слой  имя_материала
//   ENT   handle  имя_материала
//   DUMP  имя_материала
//   VSTYLE имя_визуального_стиля   (текущий вид; в отчёт — список стилей)
// Отчёт пишется рядом: <задание>.out
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using HostMgd.ApplicationServices;
using HostMgd.EditorInput;
using Teigha.DatabaseServices;
using Teigha.Geometry;
using Teigha.GraphicsInterface;
using Teigha.Runtime;

namespace NcTextures
{
    public static class Commands
    {
        [CommandMethod(Ver.Cmd)]
        public static void Run()
        {
            Document active = Application.DocumentManager.MdiActiveDocument;
            Editor ed = active.Editor;
            var opt = new PromptStringOptions("\nФайл задания NCTEX: ") { AllowSpaces = true };
            PromptResult res = ed.GetString(opt);
            if (res.Status != PromptStatus.OK) return;
            string job = res.StringResult.Trim().Trim('"');
            var log = new StringBuilder();
            try
            {
                string[] lines = File.ReadAllLines(job, Encoding.UTF8);
                Document doc = Target(lines, active);
                log.AppendLine("doc " + doc.Name);
                using (doc.LockDocument())
                    Apply(doc.Database, doc == active ? ed : null, lines, log);
                log.AppendLine("OK");
            }
            catch (System.Exception ex) { log.AppendLine("ERROR " + ex); }
            File.WriteAllText(job + ".out", log.ToString(), new UTF8Encoding(false));
            ed.WriteMessage("\n[NCTEX] " + job + ".out\n");
        }

        // Команда исполняется в активном документе, а активным его может сделать соседняя сессия:
        // DOC в задании адресует документ явно, без совпадения ничего не пишется.
        static Document Target(string[] lines, Document active)
        {
            foreach (string raw in lines)
            {
                string[] f = raw.Split('\t');
                if (f[0] != "DOC") continue;
                foreach (Document d in Application.DocumentManager)
                    if (string.Equals(Path.GetFileName(d.Name), f[1], StringComparison.OrdinalIgnoreCase)
                        || string.Equals(d.Name, f[1], StringComparison.OrdinalIgnoreCase))
                        return d;
                throw new InvalidOperationException("нет открытого документа " + f[1]);
            }
            return active;
        }

        static double D(string s) => double.Parse(s, CultureInfo.InvariantCulture);

        static Projection Proj(string s)
        {
            switch (s.ToLowerInvariant())
            {
                case "planar": return Projection.Planar;
                case "cylinder": return Projection.Cylinder;
                case "sphere": return Projection.Sphere;
                default: return Projection.Box;
            }
        }

        static void Apply(Database db, Editor ed, string[] lines, StringBuilder log)
        {
            using (Transaction tr = db.TransactionManager.StartTransaction())
            {
                var dict = (DBDictionary)tr.GetObject(db.MaterialDictionaryId, OpenMode.ForWrite);
                var mats = new Dictionary<string, ObjectId>(StringComparer.OrdinalIgnoreCase);
                foreach (DBDictionaryEntry e in dict) mats[e.Key] = e.Value;
                int nMat = 0, nLayer = 0, nEnt = 0;

                foreach (string raw in lines)
                {
                    if (raw.Trim().Length == 0 || raw.StartsWith("#")) continue;
                    string[] f = raw.Split('\t');
                    switch (f[0])
                    {
                        case "MAT":
                        {
                            string name = f[1];
                            Material m;
                            if (mats.TryGetValue(name, out ObjectId id))
                                m = (Material)tr.GetObject(id, OpenMode.ForWrite);
                            else
                            {
                                m = new Material { Name = name };
                                mats[name] = dict.SetAt(name, m);
                                tr.AddNewlyCreatedDBObject(m, true);
                            }
                            var scale = new Matrix3d(new[] {
                                1.0 / D(f[3]), 0, 0, 0,
                                0, 1.0 / D(f[4]), 0, 0,
                                0, 0, 1.0 / D(f[5]), 0,
                                0, 0, 0, 1 });
                            var mapper = new Mapper(Proj(f[6]), Tiling.Tile, Tiling.Tile,
                                                    AutoTransform.None, scale);
                            var tex = new ImageFileTexture { SourceFileName = f[2] };
                            var map = new MaterialMap(Source.File, tex, 1.0, mapper);
                            m.Diffuse = new MaterialDiffuseComponent(new MaterialColor(), map);
                            nMat++;
                            break;
                        }
                        case "LAYER":
                        {
                            var lt = (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead);
                            if (!lt.Has(f[1])) { log.AppendLine("no layer " + f[1]); break; }
                            var ltr = (LayerTableRecord)tr.GetObject(lt[f[1]], OpenMode.ForWrite);
                            ltr.MaterialId = mats[f[2]];
                            nLayer++;
                            break;
                        }
                        case "ENT":
                        {
                            long h = Convert.ToInt64(f[1], 16);
                            if (!db.TryGetObjectId(new Handle(h), out ObjectId oid)) { log.AppendLine("no handle " + f[1]); break; }
                            var ent = (Entity)tr.GetObject(oid, OpenMode.ForWrite);
                            ent.MaterialId = mats[f[2]];
                            nEnt++;
                            break;
                        }
                        case "DUMP":
                        {
                            var m = (Material)tr.GetObject(mats[f[1]], OpenMode.ForRead);
                            MaterialMap mm = m.Diffuse.Map;
                            log.AppendLine($"DUMP {f[1]} source={mm?.Source} file={mm?.SourceFileName} " +
                                           $"tex={(mm?.Texture as ImageFileTexture)?.SourceFileName} " +
                                           $"proj={mm?.Mapper?.Projection} auto={mm?.Mapper?.AutoTransform} " +
                                           $"m00={mm?.Mapper?.Transform[0, 0]} color={m.Diffuse.Color?.Method}");
                            break;
                        }
                        case "DOC":
                            break;
                        case "VSTYLE":
                        {
                            if (ed == null) { log.AppendLine("VSTYLE пропущен: документ не активен"); break; }
                            var styles = (DBDictionary)tr.GetObject(db.VisualStyleDictionaryId, OpenMode.ForRead);
                            var names = new List<string>();
                            foreach (DBDictionaryEntry e in styles) names.Add(e.Key);
                            log.AppendLine("styles: " + string.Join(" | ", names));
                            if (!styles.Contains(f[1])) { log.AppendLine("no style " + f[1]); break; }
                            using (ViewTableRecord view = ed.GetCurrentView())
                            {
                                view.VisualStyleId = styles.GetAt(f[1]);
                                ed.SetCurrentView(view);
                            }
                            break;
                        }
                        default:
                            log.AppendLine("skip " + raw);
                            break;
                    }
                }
                tr.Commit();
                log.AppendLine($"materials={nMat} layers={nLayer} entities={nEnt}");
            }
        }
    }
}
