// Универсальное создание блоков с атрибутами (видимыми/скрытыми) и связанными полями ACAD.
// Пишет только в активный документ, совпадающий с documentPath (как tableCreate/formatCreate).
// Поля: outer text-field + дочерние AcObjProp-поля на другие ATTDEF/ATTRIB того же блока.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using HostMgd.ApplicationServices;
using Teigha.DatabaseServices;
using Teigha.Geometry;

namespace SpdsApiNc
{
    internal static class BlocksFields
    {
        private static readonly Regex TokenRx = new Regex(@"\{([A-Za-z_][A-Za-z0-9_]*)\}", RegexOptions.Compiled);

        private static Dictionary<string, object> Obj(object o) => o as Dictionary<string, object> ?? new Dictionary<string, object>();
        private static List<object> List(Dictionary<string, object> d, string key)
            => d != null && d.TryGetValue(key, out var v) && v is List<object> l ? l : new List<object>();
        private static bool Has(Dictionary<string, object> d, string key)
            => d != null && d.ContainsKey(key) && d[key] != null;
        private static Point3d P(double x, double y, double z = 0) => new Point3d(x, y, z);
        private static double Rad(double deg) => deg * Math.PI / 180.0;

        private static Database Db()
        {
            var doc = Application.DocumentManager.MdiActiveDocument
                ?? throw new InvalidOperationException("нет активного документа");
            return doc.Database;
        }

        private static ObjectId EnsureLayer(Transaction tr, Database db, string name, bool create, List<string> log)
        {
            if (string.IsNullOrWhiteSpace(name)) name = "0";
            var layers = (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead);
            if (layers.Has(name)) return layers[name];
            if (!create) throw new InvalidOperationException("слой не найден: " + name);
            layers.UpgradeOpen();
            var rec = new LayerTableRecord { Name = name };
            ObjectId id = layers.Add(rec);
            tr.AddNewlyCreatedDBObject(rec, true);
            log.Add("создан слой " + name);
            return id;
        }

        private static ObjectId ResolveTextStyle(Transaction tr, Database db, string name, List<string> log)
        {
            var styles = (TextStyleTable)tr.GetObject(db.TextStyleTableId, OpenMode.ForRead);
            if (!string.IsNullOrWhiteSpace(name) && styles.Has(name)) return styles[name];
            if (styles.Has("Standard")) return styles["Standard"];
            foreach (ObjectId id in styles)
            {
                try
                {
                    var rec = tr.GetObject(id, OpenMode.ForRead) as TextStyleTableRecord;
                    if (rec != null && !rec.IsErased)
                    {
                        if (!string.IsNullOrWhiteSpace(name)) log.Add("стиль " + name + " не найден, взят " + rec.Name);
                        return id;
                    }
                }
                catch { }
            }
            throw new InvalidOperationException("не найден текстовый стиль " + (name ?? "(пусто)"));
        }

        private static void SetCommon(Entity e, ObjectId layerId, ObjectId byLayer, int? colorIndex)
        {
            e.LayerId = layerId;
            e.ColorIndex = colorIndex ?? 256;
            e.LinetypeId = byLayer;
            e.LineWeight = (LineWeight)(-1);
        }

        private static TextHorizontalMode ParseH(string s)
        {
            switch ((s ?? "").ToLowerInvariant())
            {
                case "center": case "centre": return TextHorizontalMode.TextCenter;
                case "right": return TextHorizontalMode.TextRight;
                case "middle": return TextHorizontalMode.TextMid;
                default: return TextHorizontalMode.TextLeft;
            }
        }

        private static TextVerticalMode ParseV(string s)
        {
            switch ((s ?? "").ToLowerInvariant())
            {
                case "middle": return TextVerticalMode.TextVerticalMid;
                case "top": return TextVerticalMode.TextTop;
                case "bottom": return TextVerticalMode.TextBottom;
                default: return TextVerticalMode.TextBase;
            }
        }

        private static Entity MakePrimitive(Dictionary<string, object> spec, Transaction tr, Database db, ObjectId layerId, ObjectId byLayer,
            ObjectId styleId, string defaultStyle, List<string> log)
        {
            string type = (Json.Str(spec, "type") ?? "").Trim().ToLowerInvariant();
            int? color = Has(spec, "color") ? (int?)Json.Long(spec, "color") : null;
            Entity e;
            switch (type)
            {
                case "line":
                    e = new Line(P(Json.Dbl(spec, "x1"), Json.Dbl(spec, "y1")), P(Json.Dbl(spec, "x2"), Json.Dbl(spec, "y2")));
                    break;
                case "circle":
                    e = new Circle(P(Json.Dbl(spec, "cx"), Json.Dbl(spec, "cy")), Vector3d.ZAxis, Json.Dbl(spec, "r"));
                    break;
                case "arc":
                {
                    double cx = Json.Dbl(spec, "cx"), cy = Json.Dbl(spec, "cy"), r = Json.Dbl(spec, "r");
                    double a0 = Rad(Json.Dbl(spec, "startAngle", 0)), a1 = Rad(Json.Dbl(spec, "endAngle", 90));
                    e = new Arc(P(cx, cy), r, a0, a1);
                    break;
                }
                case "polyline":
                {
                    var pl = new Polyline();
                    var pts = List(spec, "points");
                    for (int i = 0; i < pts.Count; i++)
                    {
                        var xy = pts[i] as List<object>;
                        if (xy == null || xy.Count < 2) throw new InvalidOperationException("polyline.points: нужны [x,y] или [x,y,bulge]");
                        double x = Convert.ToDouble(xy[0], CultureInfo.InvariantCulture);
                        double y = Convert.ToDouble(xy[1], CultureInfo.InvariantCulture);
                        double bulge = xy.Count > 2 && xy[2] != null ? Convert.ToDouble(xy[2], CultureInfo.InvariantCulture) : 0.0;
                        pl.AddVertexAt(i, new Point2d(x, y), bulge, 0, 0);
                    }
                    pl.Closed = Json.Bool(spec, "closed", false);
                    pl.Elevation = 0;
                    pl.Normal = Vector3d.ZAxis;
                    e = pl;
                    break;
                }
                case "text":
                {
                    var t = new DBText();
                    t.TextString = Json.Str(spec, "text", "");
                    t.Position = P(Json.Dbl(spec, "x"), Json.Dbl(spec, "y"));
                    t.Height = Json.Dbl(spec, "height", 2.5);
                    t.Rotation = Rad(Json.Dbl(spec, "rotation", 0));
                    t.Normal = Vector3d.ZAxis;
                    t.TextStyleId = !string.IsNullOrWhiteSpace(Json.Str(spec, "style")) ? ResolveTextStyle(tr, db, Json.Str(spec, "style"), log) : styleId;
                    t.HorizontalMode = ParseH(Json.Str(spec, "halign", "left"));
                    t.VerticalMode = ParseV(Json.Str(spec, "valign", "base"));
                    if (t.HorizontalMode != TextHorizontalMode.TextLeft || t.VerticalMode != TextVerticalMode.TextBase)
                        t.AlignmentPoint = Has(spec, "alignX") ? P(Json.Dbl(spec, "alignX"), Json.Dbl(spec, "alignY")) : t.Position;
                    e = t;
                    break;
                }
                default:
                    throw new InvalidOperationException("неизвестный тип примитива блока: " + type + " (line|polyline|circle|arc|text)");
            }
            SetCommon(e, layerId, byLayer, color);
            return e;
        }

        private static AttributeDefinition MakeAttributeDef(Dictionary<string, object> spec, Transaction tr, Database db, ObjectId layerId,
            ObjectId byLayer, ObjectId styleId, List<string> log)
        {
            string tag = (Json.Str(spec, "tag") ?? "").Trim();
            if (string.IsNullOrEmpty(tag)) throw new InvalidOperationException("attributes[].tag обязателен");
            if (!Regex.IsMatch(tag, @"^[A-Za-z_][A-Za-z0-9_]*$"))
                throw new InvalidOperationException("недопустимый tag атрибута: " + tag);
            var a = new AttributeDefinition();
            a.Tag = tag;
            a.Prompt = Json.Str(spec, "prompt", tag);
            a.TextString = Json.Str(spec, "default", "");
            a.Position = P(Json.Dbl(spec, "x"), Json.Dbl(spec, "y"));
            a.Height = Json.Dbl(spec, "height", 2.5);
            a.Rotation = Rad(Json.Dbl(spec, "rotation", 0));
            a.WidthFactor = Json.Dbl(spec, "widthFactor", 1.0);
            a.Oblique = Rad(Json.Dbl(spec, "oblique", 0));
            a.TextStyleId = !string.IsNullOrWhiteSpace(Json.Str(spec, "style")) ? ResolveTextStyle(tr, db, Json.Str(spec, "style"), log) : styleId;
            a.Normal = Vector3d.ZAxis;
            a.HorizontalMode = ParseH(Json.Str(spec, "halign", "left"));
            a.VerticalMode = ParseV(Json.Str(spec, "valign", "base"));
            if (a.HorizontalMode != TextHorizontalMode.TextLeft || a.VerticalMode != TextVerticalMode.TextBase)
                a.AlignmentPoint = Has(spec, "alignX") ? P(Json.Dbl(spec, "alignX"), Json.Dbl(spec, "alignY")) : a.Position;
            a.Invisible = Json.Bool(spec, "invisible", false);
            a.Constant = Json.Bool(spec, "constant", false);
            a.Preset = Json.Bool(spec, "preset", a.Invisible);
            a.Verifiable = Json.Bool(spec, "verify", false);
            a.LockPositionInBlock = Json.Bool(spec, "lock", true);
            SetCommon(a, layerId, byLayer, Has(spec, "color") ? (int?)Json.Long(spec, "color") : null);
            return a;
        }

        private class FieldTemplate
        {
            public string OuterCode;
            public List<string> SourceTags = new List<string>();
            public bool HasChildren => SourceTags.Count > 0;
        }

        private static FieldTemplate BuildTemplate(string template, IEnumerable<string> knownTags)
        {
            if (string.IsNullOrEmpty(template) || template.IndexOf('{') < 0) return null;
            var known = new HashSet<string>(knownTags, StringComparer.Ordinal);
            var tags = new List<string>();
            var sb = new StringBuilder();
            int pos = 0;
            foreach (Match m in TokenRx.Matches(template))
            {
                string tag = m.Groups[1].Value;
                if (!known.Contains(tag)) throw new InvalidOperationException("поле ссылается на неизвестный атрибут: " + tag);
                tags.Add(tag);
                sb.Append(template, pos, m.Index - pos);
                sb.Append("%<\\_FldIdx ").Append(tags.Count - 1).Append(">%");
                pos = m.Index + m.Length;
            }
            if (tags.Count == 0) return null;
            sb.Append(template, pos, template.Length - pos);
            return new FieldTemplate { OuterCode = sb.ToString(), SourceTags = tags };
        }

        private static long H(ObjectId id) => Convert.ToInt64(id.Handle.Value, CultureInfo.InvariantCulture);

        private static void AttachField(DBObject target, FieldTemplate tpl, Dictionary<string, ObjectId> sourceIds, Database db, List<string> log)
        {
            if (tpl == null || !tpl.HasChildren) return;
            try
            {
                if (target.HasFields) { try { target.RemoveField(); } catch { } }
                var children = new List<Field>();
                for (int i = 0; i < tpl.SourceTags.Count; i++)
                {
                    string tag = tpl.SourceTags[i];
                    if (!sourceIds.TryGetValue(tag, out ObjectId sourceId) || sourceId.IsNull)
                        throw new InvalidOperationException("источник поля не найден: " + tag);
                    Field child = null;
                    try
                    {
                        // Standalone AcObjProp-поле: код с _ObjIdx 0 + объектная ссылка в данных поля.
                        // Именно эта комбинация даёт State=Initialized/Compiled/Evaluated и живое значение.
                        child = new Field("\\AcObjProp.16.2 Object(%<\\_ObjIdx 0>%,1).TextString");
                        child.SetData("ObjectPropertyId", sourceId);
                        child.SetData("ObjectPropertyName", "TextString");
                        child.SetData("ObjectPropertyOption", 1);
                        child.SetData("ObjectPropertyOptionString", "1");
                        child.EvaluationOption = FieldEvaluationOptions.Automatic;
                    }
                    catch (Exception ex) { throw new InvalidOperationException("не создать дочернее поле " + tag + ": " + (ex.InnerException?.Message ?? ex.Message)); }
                    children.Add(child);
                }
                var probe = new Field("x", true);
                var fc = probe.GetFieldCodeWithChildren();
                if (fc == null) throw new InvalidOperationException("GetFieldCodeWithChildren вернул null");
                fc.FieldCode = tpl.OuterCode;
                for (int i = 0; i < children.Count; i++) fc.Add(i, children[i]);
                var outer = new Field(tpl.OuterCode, true);
                outer.SetFieldCodeWithChildren(fc);
                try { outer.EvaluationOption = FieldEvaluationOptions.Automatic; } catch { }
                target.SetField(outer);
                log.Add("поле " + tpl.OuterCode + " <- " + string.Join(",", tpl.SourceTags));
            }
            catch (Exception ex)
            {
                log.Add("ошибка поля " + tpl.OuterCode + ": " + (ex.InnerException?.Message ?? ex.Message));
                throw;
            }
        }

        private static void EvaluateAndSync(Database db, IEnumerable<ObjectId> ids, List<string> log)
        {
            var list = new List<ObjectId>();
            foreach (var x in ids)
            {
                if (x.IsNull) continue;
                bool duplicate = false;
                foreach (var y in list) if (y == x) { duplicate = true; break; }
                if (!duplicate) list.Add(x);
            }
            if (list.Count == 0) return;
            using var tr = db.TransactionManager.StartTransaction();
            foreach (var id in list)
            {
                try
                {
                    var obj = tr.GetObject(id, OpenMode.ForRead) as DBText;
                    if (obj == null || !obj.HasFields) continue;
                    ObjectId fid = obj.GetField();
                    if (fid.IsNull || !fid.IsValid) continue;
                    var fld = tr.GetObject(fid, OpenMode.ForWrite) as Field;
                    if (fld == null) continue;
                    try { fld.Evaluate(32, db); } catch (Exception ex) { log.Add("Evaluate(" + obj.ObjectId.Handle + "): " + (ex.InnerException?.Message ?? ex.Message)); }
                    string st = "";
                    try { st = fld.EvaluationStatus.Status + "/" + fld.EvaluationStatus.ErrorCode + "/" + fld.EvaluationStatus.ErrorMessage; } catch { }
                    string value = "";
                    try { value = fld.GetStringValue(); } catch { }
                    object valObj = null;
                    try { valObj = fld.Value; } catch { }
                    log.Add("field(" + obj.ObjectId.Handle + "): value='" + value + "' st=" + st);
                    if (string.IsNullOrEmpty(value)) value = Convert.ToString(valObj, CultureInfo.InvariantCulture);
                    if (value != null && !string.Equals(obj.TextString, value, StringComparison.Ordinal))
                    {
                        obj.UpgradeOpen();
                        obj.TextString = value;
                    }
                }
                catch (Exception ex)
                {
                    log.Add("sync поля " + id.Handle + ": " + (ex.InnerException?.Message ?? ex.Message));
                }
            }
            tr.Commit();
        }

        private static Dictionary<string, object> FieldInfo(Transaction tr, DBText text)
        {
            var d = new Dictionary<string, object>();
            try
            {
                d["hasField"] = text.HasFields;
                if (!text.HasFields) return d;
                ObjectId fid = text.GetField();
                d["fieldId"] = H(fid);
                var f = tr.GetObject(fid, OpenMode.ForRead) as Field;
                if (f == null) return d;
                try { d["fieldCode"] = f.GetFieldCode(); } catch { }
                try { d["value"] = f.GetStringValue(); } catch { }
                try
                {
                    var fc = f.GetFieldCodeWithChildren();
                    if (fc != null)
                    {
                        d["outerCode"] = fc.FieldCode;
                        if (fc.Children != null) d["children"] = fc.Children.Length;
                    }
                }
                catch { }
                try { d["childrenCount"] = f.GetChildren()?.Length ?? 0; } catch { }
            }
            catch (Exception ex) { d["error"] = ex.InnerException?.Message ?? ex.Message; }
            return d;
        }

        private static string TagByNumber(string number, Dictionary<ObjectId, string> tagByOid)
        {
            if (!ulong.TryParse(number, NumberStyles.Integer, CultureInfo.InvariantCulture, out ulong n)) return null;
            foreach (var kv in tagByOid)
            {
                try
                {
                    if ((ulong)kv.Key.OldIdPtr.ToInt64() == n || (ulong)kv.Key.Handle.Value == n) return kv.Value;
                }
                catch { }
            }
            return null;
        }

        private static FieldTemplate ReadTemplate(AttributeDefinition ad, Dictionary<ObjectId, string> tagByOid, Transaction tr, List<string> log)
        {
            if (!ad.HasFields) return null;
            try
            {
                ObjectId fid = ad.GetField();
                if (fid.IsNull || !fid.IsValid) return null;
                var f = tr.GetObject(fid, OpenMode.ForRead) as Field;
                if (f == null) return null;
                string code = f.GetFieldCode();
                var children = f.GetChildren() ?? new Field[0];
                var tags = new List<string>();
                var childCodes = new List<string>();
                for (int i = 0; i < children.Length; i++)
                {
                    string childCode = null;
                    try { childCode = children[i].GetFieldCode(); } catch { }
                    childCodes.Add(childCode ?? "");
                    object data = null;
                    try { data = children[i].GetData("ObjectPropertyId"); } catch { }
                    string tag = null;
                    if (data is ObjectId oid && tagByOid.TryGetValue(oid, out string t1)) tag = t1;
                    if (tag == null && data is string ds) tag = TagByNumber(ds, tagByOid);
                    if (tag == null && data is long dl) tag = TagByNumber(dl.ToString(CultureInfo.InvariantCulture), tagByOid);
                    if (tag == null && !string.IsNullOrEmpty(childCode))
                    {
                        var m = Regex.Match(childCode, @"\\_ObjId\s+(\d+)");
                        if (m.Success) tag = TagByNumber(m.Groups[1].Value, tagByOid);
                    }
                    if (tag == null && data != null)
                        log.Add("поле " + ad.Tag + ": источник дочернего поля " + i + " не сопоставлен (" + data.GetType().Name + "=" + data + ", code=" + childCode + ")");
                    if (tag == null)
                    {
                        log.Add("поле " + ad.Tag + ": не удалось прочитать источник дочернего поля " + i);
                        return null;
                    }
                    tags.Add(tag);
                }
                if (tags.Count > 0 && !string.IsNullOrEmpty(code) && code.IndexOf("_FldIdx", StringComparison.Ordinal) < 0)
                {
                    var sb = new StringBuilder();
                    int pos = 0;
                    for (int i = 0; i < childCodes.Count; i++)
                    {
                        string cc = childCodes[i];
                        if (string.IsNullOrEmpty(cc)) { log.Add("поле " + ad.Tag + ": пустой код дочернего поля " + i); return null; }
                        int at = code.IndexOf(cc, pos, StringComparison.Ordinal);
                        if (at < 0) { log.Add("поле " + ad.Tag + ": дочерний код не найден в " + code); return null; }
                        sb.Append(code, pos, at - pos);
                        sb.Append("%<\\_FldIdx ").Append(i).Append(">%");
                        pos = at + cc.Length;
                    }
                    sb.Append(code.Substring(pos));
                    code = sb.ToString();
                }
                if (tags.Count == 0 && !string.IsNullOrEmpty(code) && code.IndexOf("_FldIdx", StringComparison.Ordinal) < 0)
                {
                    // Поле могло вернуть полный код с \_ObjId: переводим в шаблон _FldIdx по тегам.
                    var ms = Regex.Matches(code, @"%<\\AcObjProp[^%]*Object\(%<\\_ObjId\s+(\d+)%[^%]*\)\.[^>]*>%");
                    if (ms.Count > 0)
                    {
                        var sb = new StringBuilder();
                        int pos = 0;
                        int idx = 0;
                        foreach (Match m in ms)
                        {
                            string tag = TagByNumber(m.Groups[1].Value, tagByOid);
                            if (tag == null) throw new InvalidOperationException("не сопоставлен источник поля " + m.Groups[1].Value);
                            tags.Add(tag);
                            sb.Append(code, pos, m.Index - pos);
                            sb.Append("%<\\_FldIdx ").Append(idx++).Append(">%");
                            pos = m.Index + m.Length;
                        }
                        sb.Append(code, pos, code.Length - pos);
                        code = sb.ToString();
                    }
                    if (tags.Count == 0)
                    {
                        log.Add("поле " + ad.Tag + ": неизвестный формат кода " + code);
                        return null;
                    }
                }
                if (tags.Count == 0) return null;
                return new FieldTemplate { OuterCode = code, SourceTags = tags };
            }
            catch (Exception ex)
            {
                log.Add("чтение поля " + ad.Tag + ": " + (ex.InnerException?.Message ?? ex.Message));
                return null;
            }
        }

        private static List<ObjectId> DefinitionAttrIds(BlockTableRecord btr, Transaction tr, Dictionary<ObjectId, AttributeDefinition> byId)
        {
            var ids = new List<ObjectId>();
            foreach (ObjectId id in btr)
            {
                var obj = tr.GetObject(id, OpenMode.ForRead);
                if (obj is AttributeDefinition ad) { ids.Add(id); byId[id] = ad; }
            }
            return ids;
        }

        // ---------------------------------------------------------------- Create
        public static Dictionary<string, object> Create(Dictionary<string, object> req)
        {
            SpdsAuthoring.RequireDocument(Json.Str(req, "documentPath"));
            string name = (Json.Str(req, "name") ?? "").Trim();
            if (string.IsNullOrEmpty(name)) throw new InvalidOperationException("name обязателен");
            var db = Db();
            var log = new List<string>();
            using var tr = db.TransactionManager.StartTransaction();
            var blocks = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
            if (blocks.Has(name)) throw new InvalidOperationException("блок уже существует: " + name);
            blocks.UpgradeOpen();
            var linetypes = (LinetypeTable)tr.GetObject(db.LinetypeTableId, OpenMode.ForRead);
            ObjectId byLayer = linetypes["ByLayer"];
            bool createLayers = Json.Bool(req, "createLayers", true);
            ObjectId defaultStyle = ResolveTextStyle(tr, db, Json.Str(req, "textStyle", "Standard"), log);

            var btr = new BlockTableRecord
            {
                Name = name,
                Origin = P(Json.Dbl(req, "baseX"), Json.Dbl(req, "baseY")),
                Units = UnitsValue.Millimeters,
                BlockScaling = BlockScaling.Any,
                Explodable = true,
            };
            ObjectId btrId = blocks.Add(btr);
            tr.AddNewlyCreatedDBObject(btr, true);

            int primCount = 0;
            foreach (var raw in List(req, "primitives"))
            {
                var spec = Obj(raw);
                ObjectId layerId = EnsureLayer(tr, db, Json.Str(spec, "layer", "0"), createLayers, log);
                Entity e = MakePrimitive(spec, tr, db, layerId, byLayer, defaultStyle, "Standard", log);
                btr.AppendEntity(e);
                tr.AddNewlyCreatedDBObject(e, true);
                primCount++;
            }

            var attrSpecs = List(req, "attributes");
            var knownTags = new List<string>();
            foreach (var raw in attrSpecs)
            {
                var spec = Obj(raw);
                string tag = (Json.Str(spec, "tag") ?? "").Trim();
                if (string.IsNullOrEmpty(tag)) throw new InvalidOperationException("attributes[].tag обязателен");
                if (knownTags.Contains(tag)) throw new InvalidOperationException("дублирующийся tag: " + tag);
                knownTags.Add(tag);
            }
            var attrIds = new List<ObjectId>();
            var attrByTag = new Dictionary<string, ObjectId>();
            var templates = new Dictionary<string, FieldTemplate>();
            var fieldTargetTags = new List<string>();
            int attrCount = 0;
            foreach (var raw in attrSpecs)
            {
                var spec = Obj(raw);
                string tag = Json.Str(spec, "tag").Trim();
                ObjectId layerId = EnsureLayer(tr, db, Json.Str(spec, "layer", "0"), createLayers, log);
                var ad = MakeAttributeDef(spec, tr, db, layerId, byLayer, defaultStyle, log);
                btr.AppendEntity(ad);
                tr.AddNewlyCreatedDBObject(ad, true);
                attrIds.Add(ad.ObjectId);
                attrByTag[tag] = ad.ObjectId;
                attrCount++;
                string ft = Json.Str(spec, "field");
                if (!string.IsNullOrEmpty(ft))
                {
                    var tpl = BuildTemplate(ft, knownTags);
                    if (tpl != null)
                    {
                        // источники должны существовать (в том числе те, что объявлены позже — ObjectId уже есть)
                        templates[tag] = tpl;
                        fieldTargetTags.Add(tag);
                    }
                }
            }
            foreach (string tag in fieldTargetTags)
            {
                var ad = tr.GetObject(attrByTag[tag], OpenMode.ForWrite) as AttributeDefinition;
                AttachField(ad, templates[tag], attrByTag, db, log);
            }
            var fieldAttrIds = new List<ObjectId>();
            foreach (var id in attrIds)
            {
                bool isField = false;
                foreach (string t in fieldTargetTags) if (attrByTag[t] == id) { isField = true; break; }
                if (isField) fieldAttrIds.Add(id);
            }
            tr.Commit();
            EvaluateAndSync(db, fieldAttrIds, log);

            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["name"] = name,
                ["handle"] = H(btrId),
                ["primitives"] = primCount,
                ["attributes"] = attrCount,
                ["fields"] = fieldTargetTags,
                ["log"] = log,
            };
        }

        // ---------------------------------------------------------------- Insert
        public static Dictionary<string, object> Insert(Dictionary<string, object> req)
        {
            SpdsAuthoring.RequireDocument(Json.Str(req, "documentPath"));
            string name = (Json.Str(req, "name") ?? "").Trim();
            if (string.IsNullOrEmpty(name)) throw new InvalidOperationException("name обязателен");
            var db = Db();
            var log = new List<string>();
            using var tr = db.TransactionManager.StartTransaction();
            var blocks = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
            if (!blocks.Has(name)) throw new InvalidOperationException("блок не найден: " + name);
            ObjectId btrId = blocks[name];
            var btr = tr.GetObject(btrId, OpenMode.ForRead) as BlockTableRecord
                ?? throw new InvalidOperationException("не BlockTableRecord: " + name);

            var byId = new Dictionary<ObjectId, AttributeDefinition>();
            var attrDefs = DefinitionAttrIds(btr, tr, byId);
            var tagByOid = new Dictionary<ObjectId, string>();
            foreach (var kv in byId) tagByOid[kv.Key] = kv.Value.Tag;
            var templates = new Dictionary<string, FieldTemplate>();
            foreach (var kv in byId)
            {
                var tpl = ReadTemplate(kv.Value, tagByOid, tr, log);
                if (tpl != null) templates[kv.Value.Tag] = tpl;
            }

            var values = Has(req, "values") ? Obj(req["values"]) : new Dictionary<string, object>();
            double x = Json.Dbl(req, "x"), y = Json.Dbl(req, "y");
            double scale = Json.Dbl(req, "scale", 1.0);
            double rot = Rad(Json.Dbl(req, "rotation", 0));
            string layerName = Json.Str(req, "layer");
            ObjectId layerId;
            if (!string.IsNullOrWhiteSpace(layerName))
            {
                var layers = (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead);
                if (!layers.Has(layerName)) throw new InvalidOperationException("слой не найден: " + layerName);
                layerId = layers[layerName];
            }
            else layerId = db.Clayer;

            ObjectId spaceId = db.CurrentSpaceId;
            var space = (BlockTableRecord)tr.GetObject(spaceId, OpenMode.ForWrite);
            var bref = new BlockReference(P(x, y), btrId)
            {
                Normal = Vector3d.ZAxis,
                Rotation = rot,
                ScaleFactors = new Scale3d(scale),
            };
            var linetypes = (LinetypeTable)tr.GetObject(db.LinetypeTableId, OpenMode.ForRead);
            bref.LayerId = layerId;
            bref.LinetypeId = linetypes["ByLayer"];
            bref.ColorIndex = 256;
            bref.LineWeight = (LineWeight)(-1);
            space.AppendEntity(bref);
            tr.AddNewlyCreatedDBObject(bref, true);

            var attrByTag = new Dictionary<string, ObjectId>();
            var attrIds = new List<ObjectId>();
            var skippedConstant = new List<string>();
            Matrix3d native = bref.BlockTransform;
            foreach (var id in attrDefs)
            {
                var ad = byId[id];
                if (ad.Constant) { skippedConstant.Add(ad.Tag); continue; }
                var ar = new AttributeReference();
                ar.SetAttributeFromBlock(ad, native);
                if (values.TryGetValue(ad.Tag, out object v) && v != null)
                    ar.TextString = Convert.ToString(v, CultureInfo.InvariantCulture);
                ObjectId aid = bref.AttributeCollection.AppendAttribute(ar);
                tr.AddNewlyCreatedDBObject(ar, true);
                attrByTag[ad.Tag] = aid;
                attrIds.Add(aid);
            }
            foreach (var kv in templates)
            {
                if (!attrByTag.TryGetValue(kv.Key, out ObjectId aid)) continue;
                var ar = tr.GetObject(aid, OpenMode.ForWrite) as AttributeReference;
                AttachField(ar, kv.Value, attrByTag, db, log);
            }
            long insertHandle = H(bref.ObjectId);
            tr.Commit();
            EvaluateAndSync(db, attrIds, log);

            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = insertHandle,
                ["name"] = name,
                ["attributes"] = attrIds.Count,
                ["fields"] = templates.Keys.ToList(),
                ["constantSkipped"] = skippedConstant,
                ["log"] = log,
            };
        }

        // ---------------------------------------------------------------- SetAttributes
        public static Dictionary<string, object> SetAttributes(Dictionary<string, object> req)
        {
            SpdsAuthoring.RequireDocument(Json.Str(req, "documentPath"));
            long handle = Json.Long(req, "id");
            var db = Db();
            var log = new List<string>();
            using var tr = db.TransactionManager.StartTransaction();
            if (!db.TryGetObjectId(new Handle(handle), out ObjectId oid) || oid.IsNull || oid.IsErased)
                throw new InvalidOperationException("объект не найден: " + handle);
            var bref = tr.GetObject(oid, OpenMode.ForRead) as BlockReference
                ?? throw new InvalidOperationException("объект " + handle + " не вставка блока");
            var values = Has(req, "values") ? Obj(req["values"]) : new Dictionary<string, object>();
            var attrs = new Dictionary<string, AttributeReference>(StringComparer.OrdinalIgnoreCase);
            var attrByTag = new Dictionary<string, ObjectId>(StringComparer.OrdinalIgnoreCase);
            var attrIds = new List<ObjectId>();
            foreach (ObjectId aid in bref.AttributeCollection)
            {
                var ar = tr.GetObject(aid, OpenMode.ForRead) as AttributeReference;
                if (ar == null) continue;
                attrs[ar.Tag] = ar;
                attrByTag[ar.Tag] = aid;
                attrIds.Add(aid);
            }
            var btr = tr.GetObject(bref.BlockTableRecord, OpenMode.ForRead) as BlockTableRecord;
            var byId = new Dictionary<ObjectId, AttributeDefinition>();
            var templates = new Dictionary<string, FieldTemplate>();
            if (btr != null)
            {
                DefinitionAttrIds(btr, tr, byId);
                var tagByOid = new Dictionary<ObjectId, string>();
                foreach (var kv in byId) tagByOid[kv.Key] = kv.Value.Tag;
                foreach (var kv in byId)
                {
                    var tpl = ReadTemplate(kv.Value, tagByOid, tr, log);
                    if (tpl != null) templates[kv.Value.Tag] = tpl;
                }
            }
            var set = new List<string>();
            var skipped = new List<string>();
            foreach (var kv in values)
            {
                if (!attrs.TryGetValue(kv.Key, out var ar))
                {
                    var ad = FindAttrDef(tr, bref.BlockTableRecord, kv.Key);
                    if (ad != null && ad.Constant) { skipped.Add(kv.Key + ":constant"); continue; }
                    throw new InvalidOperationException("атрибут не найден у вставки: " + kv.Key);
                }
                if (ar.HasFields) { skipped.Add(kv.Key + ":field"); continue; }
                ar.UpgradeOpen();
                ar.TextString = Convert.ToString(kv.Value, CultureInfo.InvariantCulture);
                set.Add(kv.Key);
            }
            var fieldIds = new List<ObjectId>();
            foreach (var kv in templates)
            {
                if (!attrByTag.TryGetValue(kv.Key, out ObjectId aid)) continue;
                var ar = tr.GetObject(aid, OpenMode.ForWrite) as AttributeReference;
                if (ar == null) continue;
                try { if (ar.HasFields) ar.RemoveField(); } catch (Exception ex) { log.Add("RemoveField(" + kv.Key + "): " + (ex.InnerException?.Message ?? ex.Message)); }
                AttachField(ar, kv.Value, attrByTag, db, log);
                fieldIds.Add(aid);
            }
            if (fieldIds.Count == 0)
            {
                foreach (ObjectId aid in attrIds)
                {
                    var ar = tr.GetObject(aid, OpenMode.ForRead) as AttributeReference;
                    if (ar != null && ar.HasFields) fieldIds.Add(aid);
                }
            }
            long insertHandle = H(bref.ObjectId);
            tr.Commit();
            EvaluateAndSync(db, fieldIds.Count > 0 ? fieldIds : attrIds, log);
            var res = new Dictionary<string, object>
            {
                ["ok"] = true,
                ["handle"] = insertHandle,
                ["set"] = set,
                ["skipped"] = skipped,
                ["log"] = log,
            };
            return res;
        }

        private static AttributeDefinition FindAttrDef(Transaction tr, ObjectId btrId, string tag)
        {
            try
            {
                var btr = tr.GetObject(btrId, OpenMode.ForRead) as BlockTableRecord;
                if (btr == null) return null;
                foreach (ObjectId id in btr)
                {
                    var ad = tr.GetObject(id, OpenMode.ForRead) as AttributeDefinition;
                    if (ad != null && string.Equals(ad.Tag, tag, StringComparison.OrdinalIgnoreCase)) return ad;
                }
            }
            catch { }
            return null;
        }

        // ---------------------------------------------------------------- Inspect
        public static Dictionary<string, object> Inspect(Dictionary<string, object> req)
        {
            var db = Db();
            using var tr = db.TransactionManager.StartTransaction();
            var res = new Dictionary<string, object> { ["ok"] = true };
            long handle = Json.Long(req, "id");
            if (handle != 0)
            {
                if (!db.TryGetObjectId(new Handle(handle), out ObjectId oid) || oid.IsNull || oid.IsErased)
                    throw new InvalidOperationException("объект не найден: " + handle);
                if (tr.GetObject(oid, OpenMode.ForRead) is BlockReference bref)
                {
                    res["kind"] = "insert";
                    res["id"] = handle;
                    res["name"] = bref.Name;
                    var attrs = new List<object>();
                    foreach (ObjectId aid in bref.AttributeCollection)
                    {
                        var ar = tr.GetObject(aid, OpenMode.ForRead) as AttributeReference;
                        if (ar == null) continue;
                        var info = new Dictionary<string, object>
                        {
                            ["tag"] = ar.Tag,
                            ["text"] = ar.TextString,
                            ["invisible"] = ar.Invisible,
                            ["handle"] = H(ar.ObjectId),
                        };
                        foreach (var kv in FieldInfo(tr, ar)) info[kv.Key] = kv.Value;
                        attrs.Add(info);
                    }
                    res["attributes"] = attrs;
                }
                else if (tr.GetObject(oid, OpenMode.ForRead) is BlockTableRecord btr && !btr.IsLayout)
                {
                    res["kind"] = "block";
                    res["handle"] = handle;
                    res["name"] = btr.Name;
                    res["attributes"] = DescribeDefinition(tr, btr);
                }
                else throw new InvalidOperationException("объект " + handle + " не блок и не вставка блока");
                tr.Commit();
                return res;
            }
            string name = (Json.Str(req, "name") ?? "").Trim();
            if (string.IsNullOrEmpty(name)) throw new InvalidOperationException("нужен id или name");
            var blocks = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
            if (!blocks.Has(name)) throw new InvalidOperationException("блок не найден: " + name);
            var def = tr.GetObject(blocks[name], OpenMode.ForRead) as BlockTableRecord;
            res["kind"] = "block";
            res["name"] = name;
            res["handle"] = H(blocks[name]);
            res["attributes"] = DescribeDefinition(tr, def);
            tr.Commit();
            return res;
        }

        private static List<object> DescribeDefinition(Transaction tr, BlockTableRecord btr)
        {
            var attrs = new List<object>();
            foreach (ObjectId id in btr)
            {
                var ad = tr.GetObject(id, OpenMode.ForRead) as AttributeDefinition;
                if (ad == null) continue;
                var info = new Dictionary<string, object>
                {
                    ["tag"] = ad.Tag,
                    ["prompt"] = ad.Prompt,
                    ["default"] = ad.TextString,
                    ["invisible"] = ad.Invisible,
                    ["constant"] = ad.Constant,
                    ["preset"] = ad.Preset,
                    ["verify"] = ad.Verifiable,
                    ["handle"] = H(ad.ObjectId),
                };
                foreach (var kv in FieldInfo(tr, ad)) info[kv.Key] = kv.Value;
                attrs.Add(info);
            }
            return attrs;
        }
    }
}
