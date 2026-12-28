// Универсальные операции с маркерами СПДС: свойства, native feedback-связи (SetFeedBackAtribute),
// группы. Вызывается из SvpNativeProbe.Run после проверки активного документа.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using Multicad;
using Multicad.DatabaseServices;
using Multicad.Symbols;

namespace SpdsApiNc
{
    internal static class SpdsMarkers
    {
        private static Dictionary<string, object> Obj(object o) => o as Dictionary<string, object> ?? new Dictionary<string, object>();
        private static bool Has(Dictionary<string, object> d, string key) => d != null && d.ContainsKey(key) && d[key] != null;

        public static Dictionary<string, object> Create(Dictionary<string, object> req)
        {
            long mcsuid = Json.Long(req, "mcsuid");
            double x = Json.Dbl(req, "x"), y = Json.Dbl(req, "y");
            var marker = new McUMarker();
            var res = new Dictionary<string, object>
            {
                ["step"] = "markerfull", ["mcsuid"] = mcsuid, ["loaded"] = marker.LoadFromBase(mcsuid),
            };
            if (!(bool)res["loaded"]) return res;
            var log = new List<string>();
            res["origin"] = SvpNativeProbe.SetOrigin(marker.DbEntity, x, y);
            marker.DbEntity.AddToCurrentDocument();
            long id = ObjectReader.Handle(marker.ID);
            res["id"] = id;
            try { marker.TryModify(0); log.Add("TryModify ok"); } catch (Exception ex) { log.Add("TryModify: " + (ex.InnerException?.Message ?? ex.Message)); }
            if (Has(req, "params"))
            {
                var set = SetProps(marker.DbEntity, Obj(req["params"]), log);
                res["paramsSet"] = set["set"];
                res["paramsMissing"] = set["missing"];
                res["paramsErrors"] = set["errors"];
            }
            if (Has(req, "links"))
            {
                var links = new List<object>();
                foreach (var raw in (req["links"] as IEnumerable ?? new object[0]))
                {
                    var link = Obj(raw);
                    try { links.Add(ApplyLink(marker, link)); }
                    catch (Exception ex) { links.Add(new Dictionary<string, object> { ["ok"] = false, ["error"] = ex.InnerException?.Message ?? ex.Message }); }
                }
                res["links"] = links;
            }
            try { marker.DbEntity.Update(); } catch { }
            try { McObjectManager.UpdateObjects(new List<McObjectId> { marker.ID }); } catch (Exception ex) { log.Add("UpdateObjects: " + (ex.InnerException?.Message ?? ex.Message)); }
            res["feedback"] = ObjectReader.ReadFeedBackLinks(marker.ID);
            res["log"] = log;
            return res;
        }

        public static Dictionary<string, object> Set(Dictionary<string, object> req)
        {
            long id = Json.Long(req, "id");
            var obj = ObjectReader.FromHandle(id).GetObject();
            if (obj == null) throw new InvalidOperationException("объект не найден: " + id);
            var ent = obj as McEntity;
            var dbe = ent?.DbEntity ?? obj as McDbEntity
                ?? throw new InvalidOperationException("у объекта нет DbEntity: " + obj.GetType().FullName);
            var log = new List<string>();
            try { if (ent != null) { ent.TryModify(0); log.Add("TryModify ok"); } } catch (Exception ex) { log.Add("TryModify: " + (ex.InnerException?.Message ?? ex.Message)); }
            var result = SetProps(dbe, Has(req, "params") ? Obj(req["params"]) : new Dictionary<string, object>(), log);
            try { dbe.Update(); } catch { }
            try { McObjectManager.UpdateObjects(new List<McObjectId> { ObjectReader.FromHandle(id) }); } catch (Exception ex) { log.Add("UpdateObjects: " + (ex.InnerException?.Message ?? ex.Message)); }
            return new Dictionary<string, object>
            {
                ["ok"] = true, ["step"] = "markerset", ["id"] = id, ["className"] = obj.GetType().FullName,
                ["set"] = result["set"], ["missing"] = result["missing"], ["errors"] = result["errors"], ["log"] = log,
            };
        }

        private static Dictionary<string, object> SetProps(McDbEntity dbe, Dictionary<string, object> props, List<string> log)
        {
            var set = new List<string>();
            var missing = new List<string>();
            var errors = new List<object>();
            foreach (var kv in props)
            {
                bool done = false;
                string lastError = null;
                foreach (var bagName in new[] { "ObjectProperties", "SystemProperties", "CustomProperties" })
                {
                    object bag;
                    try { bag = dbe.GetType().GetProperty(bagName)?.GetValue(dbe); } catch { bag = null; }
                    if (bag == null) continue;
                    try
                    {
                        object prop = null;
                        var gp = bag.GetType().GetMethod("GetProperty", new[] { typeof(string) });
                        if (gp != null)
                        {
                            try { prop = gp.Invoke(bag, new object[] { kv.Key }); } catch { prop = null; }
                        }
                        if (prop == null)
                        {
                            var gp2 = bag.GetType().GetMethod("GetProps", Type.EmptyTypes);
                            var list = gp2?.Invoke(bag, null) as IEnumerable;
                            if (list != null)
                                foreach (var p in list)
                                {
                                    var nm = p?.GetType().GetProperty("Name")?.GetValue(p) as string;
                                    if (string.Equals(nm, kv.Key, StringComparison.OrdinalIgnoreCase)) { prop = p; break; }
                                }
                        }
                        if (prop == null) continue;
                        object previous = null;
                        try { previous = prop.GetType().GetMethod("GetValue", Type.EmptyTypes)?.Invoke(prop, null); }
                        catch { try { previous = prop.GetType().GetProperty("Value")?.GetValue(prop); } catch { } }
                        var setter = prop.GetType().GetMethod("SetValue", new[] { typeof(object) });
                        if (setter == null) { lastError = "нет SetValue у " + prop.GetType().Name; continue; }
                        try { setter.Invoke(prop, new[] { kv.Value }); }
                        catch (Exception ex1)
                        {
                            try { setter.Invoke(prop, new[] { (object)Convert.ToString(kv.Value, CultureInfo.InvariantCulture) }); }
                            catch (Exception ex2) { throw new InvalidOperationException((ex1.InnerException?.Message ?? ex1.Message) + "; " + (ex2.InnerException?.Message ?? ex2.Message)); }
                        }
                        log.Add(bagName + "." + kv.Key + ": " + Convert.ToString(previous, CultureInfo.InvariantCulture) + " -> " + Convert.ToString(kv.Value, CultureInfo.InvariantCulture));
                        set.Add(kv.Key);
                        done = true;
                        break;
                    }
                    catch (Exception ex)
                    {
                        lastError = ex.InnerException?.Message ?? ex.Message;
                    }
                }
                if (!done)
                {
                    if (lastError == null) missing.Add(kv.Key);
                    else errors.Add(new Dictionary<string, object> { ["name"] = kv.Key, ["error"] = lastError });
                }
            }
            return new Dictionary<string, object> { ["set"] = set, ["missing"] = missing, ["errors"] = errors };
        }

        public static Dictionary<string, object> Link(Dictionary<string, object> req)
        {
            long id = Json.Long(req, "id");
            var obj = ObjectReader.FromHandle(id).GetObject();
            var marker = obj as McUMarker ?? throw new InvalidOperationException("объект " + id + " не McUMarker: " + obj?.GetType().FullName);
            var log = new List<string>();
            try { marker.TryModify(0); log.Add("TryModify ok"); } catch (Exception ex) { log.Add("TryModify: " + (ex.InnerException?.Message ?? ex.Message)); }
            try
            {
                var r = ApplyLink(marker, req);
                r["log"] = log;
                return r;
            }
            finally
            {
                try { marker.DbEntity.Update(); } catch { }
                try { McObjectManager.UpdateObjects(new List<McObjectId> { marker.ID }); } catch { }
            }
        }

        private static Dictionary<string, object> ApplyLink(McUMarker marker, Dictionary<string, object> link)
        {
            string tag = Json.Str(link, "tag");
            if (string.IsNullOrWhiteSpace(tag)) throw new InvalidOperationException("tag обязателен");
            long targetHandle = Json.Long(link, "target");
            if (targetHandle == 0) throw new InvalidOperationException("target обязателен");
            string sourceProp = Json.Str(link, "sourceProp", tag);
            string ptyName = Json.Str(link, "propertyType", "Object");
            int pty;
            // mcsPropertyType из IMcObjects.h (см. nCAD_Base templates/19_McUMarker_FeedBackLink.cs):
            // Object=0x2000, Field=0x10000, Project=0x80000. Это НЕ ReferenceInfo.PropertyType!
            switch ((ptyName ?? "").ToLowerInvariant())
            {
                case "field": pty = 0x10000; break;
                case "project": pty = 0x80000; break;
                case "unknown": pty = 0; break;
                default: pty = 0x2000; break;
            }
            int feedType = (int)Json.Long(link, "feedType", 2);
            McObjectId targetId = ObjectReader.FromHandle(targetHandle);
            if (targetId.GetObject() == null) throw new InvalidOperationException("цель ссылки не найдена: " + targetHandle);
            bool setOk = marker.SetFeedBackAtribute(tag, targetId, sourceProp, pty, feedType);
            var allFeedback = ObjectReader.ReadFeedBackLinks(marker.ID);
            var feedback = allFeedback
                .OfType<Dictionary<string, object>>()
                .Where(d => string.Equals(Convert.ToString(d.ContainsKey("dest") ? d["dest"] : ""), tag, StringComparison.OrdinalIgnoreCase))
                .Cast<object>().ToList();
            long self = ObjectReader.Handle(marker.ID);
            var connected = ObjectReader.Connected(marker.ID)
                .OfType<Dictionary<string, object>>()
                .Where(d => d.ContainsKey("Source") && Convert.ToInt64(d["Source"]) == targetHandle)
                .Cast<object>().ToList();
            return new Dictionary<string, object>
            {
                ["ok"] = setOk, ["id"] = self, ["tag"] = tag, ["target"] = targetHandle,
                ["sourceProp"] = sourceProp, ["propertyType"] = pty, ["propertyTypeName"] = ptyName,
                ["feedType"] = feedType, ["nativeResult"] = setOk,
                ["feedback"] = allFeedback,
                ["matched"] = feedback,
                ["connected"] = connected,
            };
        }

        private static string GetPropString(McObjectId objId, string name)
        {
            try
            {
                var obj = objId.GetObject();
                McDbEntity dbe = ObjectReader.GetDbEntity(objId) ?? (obj as McEntity)?.DbEntity;
                if (dbe == null) return "";
                var bag = dbe.GetType().GetProperty("ObjectProperties")?.GetValue(dbe);
                var prop = bag?.GetType().GetMethod("GetProperty", new[] { typeof(string) })?.Invoke(bag, new object[] { name });
                if (prop == null) return "";
                object v = null;
                try { v = prop.GetType().GetMethod("GetValue", Type.EmptyTypes)?.Invoke(prop, null); } catch { }
                if (v == null) { try { v = prop.GetType().GetProperty("Value")?.GetValue(prop); } catch { } }
                return Convert.ToString(v, CultureInfo.InvariantCulture) ?? "";
            }
            catch { return ""; }
        }

        private static string EscapeRtf(string s)
        {
            if (s == null) return "";
            return s.Replace("\\", "\\\\").Replace("{", "\\{").Replace("}", "\\}");
        }

        /// <summary>Односторонняя RTF-ссылка свойства (ReferenceInfo + McDbObject.AddReference).</summary>
        public static Dictionary<string, object> Reference(Dictionary<string, object> req)
        {
            long id = Json.Long(req, "id");
            long target = Json.Long(req, "target");
            string tag = Json.Str(req, "tag");
            if (string.IsNullOrWhiteSpace(tag)) throw new InvalidOperationException("tag обязателен");
            string sourceProp = Json.Str(req, "sourceProp", tag);
            if (string.IsNullOrWhiteSpace(sourceProp)) sourceProp = tag;
            string ptyName = Json.Str(req, "propertyType", "Object");
            ReferenceInfo.PropertyType ptype;
            switch ((ptyName ?? "").ToLowerInvariant())
            {
                case "field": ptype = ReferenceInfo.PropertyType.Field; break;
                case "project": ptype = ReferenceInfo.PropertyType.Project; break;
                case "unknown": ptype = ReferenceInfo.PropertyType.Unknown; break;
                default: ptype = ReferenceInfo.PropertyType.Object; break;
            }
            var recvObj = ObjectReader.FromHandle(id).GetObject();
            if (recvObj == null) throw new InvalidOperationException("приёмник не найден: " + id);
            var dbe = (recvObj as McEntity)?.DbEntity ?? recvObj as McDbEntity
                ?? throw new InvalidOperationException("у приёмника нет DbEntity: " + recvObj.GetType().FullName);
            var dbo = dbe as McDbObject ?? throw new InvalidOperationException("DbEntity не McDbObject");
            var srcId = ObjectReader.FromHandle(target);
            if (srcId.GetObject() == null) throw new InvalidOperationException("источник не найден: " + target);
            string logMsg = "";
            var log = new List<string>();
            try { if (recvObj is McEntity me) { me.TryModify(0); log.Add("TryModify ok"); } } catch (Exception ex) { log.Add("TryModify: " + (ex.InnerException?.Message ?? ex.Message)); }
            string srcValue = Json.Str(req, "sourceValue");
            if (srcValue == null) srcValue = GetPropString(srcId, sourceProp);
            var info = new ReferenceInfo(srcId, sourceProp, ptype, tag) { Formula = "$" };
            uint refId = 0;
            bool added = dbo.AddReference(info, out refId);
            if (!added || refId == 0)
                return new Dictionary<string, object> { ["ok"] = false, ["step"] = "markerref", ["id"] = id, ["added"] = added, ["refId"] = refId, ["log"] = log };
            string rtf = "{\\rtf1\\ansi <ref id=\"" + refId + "\">" + EscapeRtf(srcValue) + "</ref>}";
            var bagObj = dbe.GetType().GetProperty("ObjectProperties")?.GetValue(dbe);
            var prop = bagObj?.GetType().GetMethod("GetProperty", new[] { typeof(string) })?.Invoke(bagObj, new object[] { tag });
            if (prop == null) throw new InvalidOperationException("свойство-приёмник не найдено: " + tag);
            var setter = prop.GetType().GetMethod("SetValue", new[] { typeof(object) }) ?? throw new InvalidOperationException("нет SetValue у свойства " + tag);
            setter.Invoke(prop, new object[] { rtf });
            try { dbe.Update(); } catch { }
            try { McObjectManager.UpdateObjects(new List<McObjectId> { ObjectReader.FromHandle(id) }); } catch { }
            return new Dictionary<string, object>
            {
                ["ok"] = true, ["step"] = "markerref", ["id"] = id, ["refId"] = refId, ["tag"] = tag,
                ["target"] = target, ["sourceProp"] = sourceProp, ["propertyType"] = (int)ptype,
                ["sourceValue"] = srcValue, ["rtf"] = rtf, ["added"] = added,
                ["references"] = MarkerLinks.ReadReferenceLinks(ObjectReader.FromHandle(id)),
                ["log"] = log,
            };
        }

        public static Dictionary<string, object> GroupCreate(Dictionary<string, object> req)
        {
            var log = new List<string>();
            var ids = new List<McObjectId>();
            foreach (long h in Json.Longs(req, "ids"))
            {
                var oid = ObjectReader.FromHandle(h);
                if (oid.GetObject() == null) log.Add("пропущен id " + h + ": не найден");
                else ids.Add(oid);
            }
            if (ids.Count == 0) throw new InvalidOperationException("ids: нужен хотя бы один объект");
            var group = new McGroup();
            object setResult = "нет метода SetObjects";
            try
            {
                var m = typeof(McGroup).GetMethods(BindingFlags.Public | BindingFlags.Instance)
                    .FirstOrDefault(x => x.Name == "SetObjects" && x.GetParameters().Length == 1);
                if (m != null)
                {
                    object arg = ids;
                    var pt = m.GetParameters()[0].ParameterType;
                    if (!pt.IsAssignableFrom(ids.GetType()))
                        arg = pt.IsAssignableFrom(typeof(List<McObjectId>)) ? (object)new List<McObjectId>(ids) : ids;
                    setResult = m.Invoke(group, new[] { arg });
                    log.Add("SetObjects=" + setResult);
                }
            }
            catch (Exception ex) { log.Add("SetObjects: " + (ex.InnerException?.Message ?? ex.Message)); }
            log.Add("origin=" + SvpNativeProbe.SetOrigin(group.DbEntity, Json.Dbl(req, "x"), Json.Dbl(req, "y")));
            bool added = group.DbEntity.AddToCurrentDocument();
            log.Add("add=" + added);
            long gid = ObjectReader.Handle(group.ID);
            return new Dictionary<string, object>
            {
                ["ok"] = added, ["step"] = "groupcreate", ["id"] = gid, ["members"] = ObjectReader.GroupMembers(group.ID),
                ["requested"] = ids.Count, ["log"] = log,
            };
        }
    }
}
