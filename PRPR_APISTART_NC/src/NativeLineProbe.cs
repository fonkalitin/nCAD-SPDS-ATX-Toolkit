using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using Multicad.DataServices;
using Multicad.Objects;
using Multicad.Geometry;
using Multicad.Runtime;
using HostMgd.ApplicationServices;

namespace SpdsApiNc
{
    // Explicit developer operation. No object creation from Initialize.
    internal static class NativeLineProbe
    {
        public const long Mcsuid = 6593870141045149808L;
        private const long LegacyProbeMcsuid = 3135105627224608879L;
        private static McParametricObject _lastCreated;

        private static Dictionary<string, object> ReadPublic(McParametricObject line)
        {
            var fields = new Dictionary<string, object>();
            foreach (var field in line.Public.ToList())
                fields[field.Name] = Convert.ToString(field.Value);
            return fields;
        }

        // Transient initialization only: no AddToCurrentDocument, dialog or graphics.
        public static object Check(long requestedUid = 0)
        {
            var checks = new List<object>();
            foreach (long uid in new[] { requestedUid == 0 ? Mcsuid : requestedUid, 5919313898151290472L })
            {
                var line = new McParametricObject();
                line.Initialize(uid);
                checks.Add(new Dictionary<string, object> {
                    ["mcsuid"] = uid.ToString(),
                    ["public"] = ReadPublic(line),
                    ["name"] = line.Name,
                    ["implementation"] = line.Implementation
                });
            }
            return checks;
        }

        public static object SdkContracts()
        {
            var selected = new HashSet<string> { "Connection", "Element", "Folder", "Document", "McDataBaseObjectManagerBase" };
            return typeof(McParametricObject).Assembly.GetTypes()
                .Where(t => t.Namespace == "Multicad.DataServices" && selected.Contains(t.Name))
                .Select(t => new Dictionary<string, object> {
                    ["type"] = t.FullName,
                    ["members"] = t.GetMembers(System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.DeclaredOnly)
                        .Select(m => m.ToString()).ToArray()
                }).ToArray();
        }

        public static object FormAuthoringTypes()
        {
            var baseType = typeof(McDataBaseObjectManagerBase);
            var types = AppDomain.CurrentDomain.GetAssemblies()
                .SelectMany(a =>
                {
                    try { return a.GetTypes(); }
                    catch (ReflectionTypeLoadException ex) { return ex.Types.Where(t => t != null); }
                    catch { return Enumerable.Empty<Type>(); }
                })
                .Where(t => baseType.IsAssignableFrom(t))
                .Select(t => new Dictionary<string, object>
                {
                    ["type"] = t.FullName,
                    ["assembly"] = t.Assembly.GetName().Name,
                    ["isAbstract"] = t.IsAbstract,
                    ["constructors"] = t.GetConstructors(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)
                        .Select(c => c.ToString()).ToArray(),
                    ["methods"] = t.GetMethods(BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly)
                        .Select(m => m.ToString()).ToArray()
                }).ToArray();
            return new Dictionary<string, object>
            {
                ["base"] = baseType.FullName,
                ["baseIsAbstract"] = baseType.IsAbstract,
                ["types"] = types
            };
        }

        public static object ObjectAuthoringCommands()
        {
            var commandAttribute = typeof(CommandMethodAttribute);
            return AppDomain.CurrentDomain.GetAssemblies()
                .SelectMany(a =>
                {
                    try { return a.GetTypes(); }
                    catch (ReflectionTypeLoadException ex) { return ex.Types.Where(t => t != null); }
                    catch { return Enumerable.Empty<Type>(); }
                })
                .SelectMany(t => t.GetMethods(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static | BindingFlags.Instance)
                    .SelectMany(m => m.GetCustomAttributes(commandAttribute, false)
                        .OfType<CommandMethodAttribute>()
                        .Select(a => new { Type = t, Method = m, Attribute = a })))
                .Where(x =>
                    (x.Attribute.GlobalName ?? "").IndexOf("object", StringComparison.OrdinalIgnoreCase) >= 0 ||
                    (x.Attribute.GlobalName ?? "").IndexOf("master", StringComparison.OrdinalIgnoreCase) >= 0 ||
                    (x.Attribute.GlobalName ?? "").IndexOf("form", StringComparison.OrdinalIgnoreCase) >= 0 ||
                    x.Type.FullName.IndexOf("object", StringComparison.OrdinalIgnoreCase) >= 0 ||
                    x.Type.FullName.IndexOf("master", StringComparison.OrdinalIgnoreCase) >= 0)
                .Select(x => new Dictionary<string, object>
                {
                    ["command"] = x.Attribute.GlobalName,
                    ["group"] = x.Attribute.GroupName,
                    ["type"] = x.Type.FullName,
                    ["method"] = x.Method.Name,
                    ["assembly"] = x.Type.Assembly.GetName().Name
                }).ToArray();
        }

        public static object CleanupSessionProbes()
        {
            var doc = Application.DocumentManager.MdiActiveDocument;
            if (doc == null || !string.Equals(doc.Name, @"d:\temp\план-маркер.dwg", StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Cleanup is restricted to the original probe drawing");
            var erased = new List<long>();
            foreach (long handle in new[] { 450585L, 450586L, 450587L })
            {
                var line = ObjectReader.FromHandle(handle).GetObject() as McParametricObject;
                if (line == null || line.ElementID != LegacyProbeMcsuid)
                    throw new InvalidOperationException("Probe identity mismatch at handle " + handle);
                line.DbEntity.Erase();
                erased.Add(handle);
            }
            return erased;
        }

        public static void ShowLastDialog()
        {
            if (_lastCreated == null)
                throw new InvalidOperationException("First POST /api/nativeLineCreate on port 8738");
            _lastCreated.CallMethod("OnDialog");
        }

        public static object Runtime()
        {
            return new Dictionary<string, object> {
                ["host"] = System.Diagnostics.Process.GetCurrentProcess().MainModule.FileName,
                ["multicad"] = typeof(McParametricObject).Assembly.Location,
                ["tooling"] = typeof(NativeLineProbe).Assembly.FullName,
                ["mcsuid"] = Mcsuid.ToString()
            };
        }

        public static object Create(double x, double y, long requestedUid = 0)
        {
            long uid = requestedUid == 0 ? Mcsuid : requestedUid;
            if ((uid >> 32) != 0x5B8221F5L)
                throw new InvalidOperationException("Insertion is restricted to the ATX experimental UID family");
            if (Application.DocumentManager.MdiActiveDocument == null)
                throw new InvalidOperationException("No active drawing");
            var line = new McParametricObject();
            line.Initialize(uid);
            var actualFields = ReadPublic(line);
            if (actualFields.Count == 0)
                throw new InvalidOperationException("Native script did not expose any public parameters; drawing was not modified");
            line.Origin = new Point3d(x, y, 0);
            line.SetImplementationAndProcess("Implementation1");
            // Initialization must expose the contract before persisting to a drawing.
            var fields = new[] { "Prefix", "Index", "MatPos", "CodeMat", "Name", "Qty", "Unit", "GroupName", "ScopeId", "OrderKey" };
            foreach (string field in fields)
                if (!actualFields.ContainsKey(field))
                    throw new InvalidOperationException("Native initialization did not expose field " + field);
            line.DbEntity.AddToCurrentDocument();
            // NC26: Origin, выставленный до AddToCurrentDocument, теряется при первом процессе —
            // фиксируем точку вставки ещё раз и пересчитываем.
            try
            {
                line.Origin = new Point3d(x, y, 0);
                line.DbEntity.GetType().GetMethod("Update", Type.EmptyTypes)?.Invoke(line.DbEntity, null);
            }
            catch { }
            _lastCreated = line;
            long handle = ObjectReader.Handle(line.DbEntity.ID);
            return new Dictionary<string, object> {
                ["handle"] = handle,
                ["mcsuid"] = uid.ToString(),
                ["object"] = ObjectReader.GetObject(handle, true),
                ["nativePublic"] = ReadPublic(line),
                ["note"] = "Unnumbered stage-1 prototype; scope Rebuild and custom form are not implemented"
            };
        }
    }
}
