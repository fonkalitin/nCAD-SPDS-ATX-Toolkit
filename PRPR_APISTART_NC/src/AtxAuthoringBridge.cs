using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Xml;
using HostMgd.ApplicationServices;
using App = HostMgd.ApplicationServices.Application;

namespace SpdsApiNc
{
    /// <summary>
    /// Narrow reflection boundary to the loaded PRPR_ATX module. Keeping the API host
    /// independent of the plugin assembly lets the host run when the plugin is absent.
    /// Only the module's validated scheme backend is allowed to perform native writes.
    /// </summary>
    internal static class AtxAuthoringBridge
    {
        private const string ContractsTypeName = "NCadBase.KipPrototype.Transfer.AtxDataContracts";
        private const string RepresentationXmlTypeName = "Prpr.Engineering.Objects.RepresentationXml";
        private const string DefinitionTypeName = "Prpr.Engineering.Objects.RepresentationDefinition";
        private const string PoseTypeName = "Prpr.Engineering.Objects.AssemblyPose";
        private const string PlaceTypeName = "NCadBase.KipPrototype.Transfer.AtxSchemePlace";
        private const string BackendTypeName = "NCadBase.KipPrototype.Transfer.AtxNativeAssemblyBackend";
        private const string MembershipTypeName = "NCadBase.KipPrototype.Transfer.AtxAssemblyMembership";
        private const string AssemblyEntityTypeName = "NCadBase.KipPrototype.Objects.AtxAssemblyEntity";
        private const int MaxXmlCharacters = 8 * 1024 * 1024;

        private static Dictionary<string, object> Obj(params object[] entries)
        {
            var result = new Dictionary<string, object>(StringComparer.Ordinal);
            for (int i = 0; i + 1 < entries.Length; i += 2)
                result[Convert.ToString(entries[i], CultureInfo.InvariantCulture)] = entries[i + 1];
            return result;
        }

        private static Type FindType(string fullName)
        {
            foreach (var assembly in AppDomain.CurrentDomain.GetAssemblies())
            {
                try
                {
                    var found = assembly.GetType(fullName, false, false);
                    if (found != null) return found;
                }
                catch { }
            }
            return null;
        }

        private static Assembly AtxAssembly()
        {
            return AppDomain.CurrentDomain.GetAssemblies()
                .FirstOrDefault(a => string.Equals(a.GetName().Name, "PRPR_ATX_KIPmodule", StringComparison.OrdinalIgnoreCase));
        }

        private static Document ActiveDocument()
        {
            return App.DocumentManager == null ? null : App.DocumentManager.MdiActiveDocument;
        }

        private static string Fingerprint(Document document)
        {
            if (document == null) return "";
            try { return document.Database.FingerprintGuid ?? ""; }
            catch { return ""; }
        }

        private static void RequireDocumentIdentity(string name, string fingerprint)
        {
            var document = ActiveDocument();
            if (document == null) throw new InvalidOperationException("В nanoCAD нет активного DWG.");
            if (!string.Equals(document.Name, name, StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Активный DWG изменился. Повторно запросите atx.catalog.list и preview.");
            var actual = Fingerprint(document);
            if (!Guid.TryParse(actual, out var actualId) || !Guid.TryParse(fingerprint, out var requestedId) ||
                actualId == Guid.Empty || actualId != requestedId)
                throw new InvalidOperationException("Fingerprint активного DWG не совпадает с запросом.");
        }

        public static object Capabilities()
        {
            var document = ActiveDocument();
            var module = AtxAssembly();
            var contractType = FindType(ContractsTypeName);
            var customEntities = new List<object>();
            var profiles = new List<object>();
            var contractClasses = new HashSet<string>(StringComparer.Ordinal);
            if (contractType != null)
            {
                var all = contractType.GetProperty("All", BindingFlags.Public | BindingFlags.Static)?.GetValue(null) as IEnumerable;
                if (all != null)
                {
                    foreach (var contract in all)
                    {
                        if (contract == null) continue;
                        string profile = ReadString(contract, "Profile");
                        string nativeClass = ReadString(contract, "NativeClass");
                        if (nativeClass.Length != 0) contractClasses.Add(nativeClass);
                        var slots = new List<object>();
                        if (ReadProperty(contract, "Slots") is IEnumerable slotItems)
                        {
                            foreach (var slot in slotItems)
                                if (slot != null)
                                    slots.Add(Obj("key", ReadString(slot, "Key"), "kind", ReadString(slot, "Kind"),
                                        "count", ReadInt(slot, "Count")));
                        }
                        profiles.Add(Obj("profile", profile, "nativeClass", nativeClass,
                            "major", ReadInt(contract, "Major"), "dataOnly", ReadBool(contract, "DataOnly"),
                            "hasLink", ReadBool(contract, "HasLink"), "slots", slots));
                    }
                }
            }

            if (module != null)
            {
                foreach (var type in SafeTypes(module).Where(IsCustomEntity).OrderBy(t => t.FullName, StringComparer.Ordinal))
                {
                    var entityAttribute = CustomEntityAttribute(type);
                    string nativeClass = entityAttribute.Item1;
                    string title = entityAttribute.Item2;
                    string state = contractClasses.Contains(type.Name) ? "scheme_profile_adapter" :
                        type.FullName == AssemblyEntityTypeName ? "membership_carrier" : "discover_only";
                    customEntities.Add(Obj("className", type.FullName, "nativeClass", nativeClass,
                        "title", title, "support", state,
                        "constructor", type.GetConstructor(Type.EmptyTypes) != null,
                        "module", module.GetName().Name));
                }
            }

            var ready = contractType != null && FindType(RepresentationXmlTypeName) != null &&
                        FindType(PlaceTypeName) != null && FindType(BackendTypeName) != null;
            return Obj("ok", true, "ready", ready,
                "activeDocument", document == null ? "" : document.Name,
                "documentFingerprint", Fingerprint(document),
                "moduleLoaded", module != null,
                "moduleVersion", module == null ? "" : module.GetName().Version.ToString(),
                "profiles", profiles, "customEntities", customEntities,
                "coverage", Obj("typedAssemblyProfiles", profiles.Count,
                    "discoveredCustomEntities", customEntities.Count,
                    "standaloneCustomEntityCreators", 0,
                    "note", "Схемы с типизированным Assembly создаются штатным транзакционным адаптером. Остальные классы перечислены для адаптации и пока не получают универсальный конструктор."));
        }

        public static object Validate(Dictionary<string, object> request)
        {
            var input = ReadInput(request, false);
            RequireDocumentIdentity(input.DocumentName, input.DocumentFingerprint);
            var prepared = ReadDefinition(input.DefinitionXml, input.X, input.Y, input.Z);
            var plan = ValidatePlan(prepared.Definition, prepared.Pose);
            return PlanSummary(prepared.Definition, prepared.Pose, plan, input.DocumentName, input.DocumentFingerprint);
        }

        public static object Apply(Dictionary<string, object> request)
        {
            var input = ReadInput(request, true);
            if (!input.Confirm) throw new InvalidOperationException("Запись отклонена. Требуется confirm=true.");
            if (!Guid.TryParse(input.OperationId, out var opId) || opId == Guid.Empty)
                throw new InvalidDataException("operationId должен быть непустым UUID.");
            RequireDocumentIdentity(input.DocumentName, input.DocumentFingerprint);
            var requestHash = RequestHash(input);
            var retry = FindReceipt(input.DocumentFingerprint, input.OperationId, requestHash);
            if (retry != null) return retry;

            var prepared = ReadDefinition(input.DefinitionXml, input.X, input.Y, input.Z);
            AddOperationReceipt(prepared.Definition, input.OperationId, requestHash);
            ValidatePlan(prepared.Definition, prepared.Pose);
            var backend = FindType(BackendTypeName) ?? throw new InvalidOperationException("PRPR_ATX не загружен. Сначала загрузите поддерживаемый модуль PRPR_ATX.");
            var method = backend.GetMethod("InsertAutomatic", BindingFlags.Static | BindingFlags.NonPublic,
                null, new[] { prepared.Definition.GetType(), prepared.Pose.GetType() }, null)
                ?? throw new MissingMethodException("В PRPR_ATX нет поддерживаемого метода InsertAutomatic.");
            try { method.Invoke(null, new[] { prepared.Definition, prepared.Pose }); }
            catch (TargetInvocationException ex) { throw new InvalidOperationException("Нативная вставка ATX отменена: " + (ex.InnerException?.Message ?? ex.Message), ex.InnerException ?? ex); }

            var receipt = FindReceipt(input.DocumentFingerprint, input.OperationId, requestHash);
            if (receipt == null)
                throw new InvalidOperationException("Нативная вставка завершилась, но квитанция операции не обнаружена. Проверьте чертёж перед повтором.");
            return receipt;
        }

        private sealed class Input
        {
            public string DefinitionXml;
            public string DocumentName;
            public string DocumentFingerprint;
            public double X, Y, Z;
            public string OperationId;
            public bool Confirm;
        }

        private static Input ReadInput(Dictionary<string, object> request, bool write)
        {
            string xml = Json.Str(request, "definitionXml", "");
            string name = Json.Str(request, "documentName", "");
            string fingerprint = Json.Str(request, "documentFingerprint", "");
            if (xml.Length == 0 || xml.Length > MaxXmlCharacters) throw new InvalidDataException("definitionXml пуст или превышает 8 МБ.");
            if (name.Length == 0 || name.Length > 1024) throw new InvalidDataException("Некорректное имя активного DWG.");
            if (!Guid.TryParse(fingerprint, out var fp) || fp == Guid.Empty) throw new InvalidDataException("Некорректный documentFingerprint.");
            double x = Json.Dbl(request, "x", double.NaN), y = Json.Dbl(request, "y", double.NaN), z = Json.Dbl(request, "z", double.NaN);
            if (double.IsNaN(x) || double.IsInfinity(x) || double.IsNaN(y) || double.IsInfinity(y) ||
                double.IsNaN(z) || double.IsInfinity(z) || Math.Abs(x) > 1000000000 || Math.Abs(y) > 1000000000 || Math.Abs(z) > 1000000000)
                throw new InvalidDataException("Некорректные координаты точки вставки.");
            return new Input { DefinitionXml = xml, DocumentName = name, DocumentFingerprint = fp.ToString("D"),
                X = x, Y = y, Z = z, OperationId = Json.Str(request, "operationId", ""),
                Confirm = Json.Bool(request, "confirm", false) };
        }

        private static (object Definition, object Pose) ReadDefinition(string xml, double x, double y, double z)
        {
            var representationXml = FindType(RepresentationXmlTypeName) ??
                throw new InvalidOperationException("Модуль EngineeringObjects не загружен.");
            var definition = InvokeStatic(representationXml, "ReadDefinition", new[] { typeof(string) }, new object[] { xml });
            var poseType = FindType(PoseTypeName) ?? throw new InvalidOperationException("AssemblyPose не найден.");
            var pose = Activator.CreateInstance(poseType);
            SetProperty(pose, "X", x); SetProperty(pose, "Y", y); SetProperty(pose, "Z", z);
            return (definition, pose);
        }

        private static object ValidatePlan(object definition, object pose)
        {
            var place = FindType(PlaceTypeName) ?? throw new InvalidOperationException("PRPR_ATX не загружен или не содержит AtxSchemePlace.");
            return InvokeStatic(place, "ValidatePlan", new[] { definition.GetType(), pose.GetType() }, new[] { definition, pose });
        }

        private static object PlanSummary(object definition, object pose, object plan, string name, string fingerprint)
        {
            return Obj("ok", true, "valid", true, "documentName", name, "documentFingerprint", fingerprint,
                "definition", Obj("id", ReadString(definition, "Id"), "name", ReadString(definition, "Name"),
                    "typeKey", ReadString(definition, "TypeKey"), "revision", ReadInt(definition, "Revision")),
                "placement", Obj("x", ReadDouble(pose, "X"), "y", ReadDouble(pose, "Y"), "z", ReadDouble(pose, "Z")),
                "members", CountProperty(plan, "Members"), "connections", CountProperty(plan, "Connections"),
                "boundaries", CountProperty(plan, "Boundaries"), "materials", CountProperty(plan, "Materials"),
                "destinationPositionCollisionCheck", "performed again by the native backend during apply");
        }

        private static void AddOperationReceipt(object definition, string operationId, string requestHash)
        {
            var extensionsProperty = definition.GetType().GetProperty("Extensions", BindingFlags.Instance | BindingFlags.Public);
            if (extensionsProperty == null) throw new InvalidOperationException("EngineeringRepresentation не поддерживает durable extensions.");
            var existing = extensionsProperty.GetValue(definition) as XmlElement[] ?? Array.Empty<XmlElement>();
            if (existing.Any(e => string.Equals(e.LocalName, "McpOperation", StringComparison.OrdinalIgnoreCase)))
                throw new InvalidDataException("В шаблоне уже есть зарезервированное расширение McpOperation.");
            var document = new XmlDocument { XmlResolver = null };
            var element = document.CreateElement("McpOperation");
            element.SetAttribute("operationId", operationId);
            element.SetAttribute("requestHash", requestHash);
            extensionsProperty.SetValue(definition, existing.Concat(new[] { element }).ToArray());
        }

        private static string RequestHash(Input input)
        {
            string value = input.DefinitionXml + "\n" + input.DocumentFingerprint + "\n" +
                input.X.ToString("R", CultureInfo.InvariantCulture) + "," +
                input.Y.ToString("R", CultureInfo.InvariantCulture) + "," +
                input.Z.ToString("R", CultureInfo.InvariantCulture);
            using (var sha = SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(value))).Replace("-", "").ToLowerInvariant();
        }

        private static object FindReceipt(string fingerprint, string operationId, string requestHash)
        {
            var entityType = FindType(AssemblyEntityTypeName);
            var membershipType = FindType(MembershipTypeName);
            if (entityType == null || membershipType == null) return null;
            var current = entityType.GetMethod("Current", BindingFlags.Static | BindingFlags.NonPublic);
            var read = membershipType.GetMethod("Read", BindingFlags.Static | BindingFlags.Public, null, new[] { typeof(string) }, null);
            if (current == null || read == null) return null;
            IEnumerable groups;
            try { groups = current.Invoke(null, null) as IEnumerable; }
            catch (TargetInvocationException ex) { throw new InvalidOperationException("Не удалось проверить журнал вставок ATX: " + (ex.InnerException?.Message ?? ex.Message)); }
            if (groups == null) return null;
            foreach (var group in groups)
            {
                if (group == null) continue;
                string json = ReadString(group, "MembershipJson");
                if (json.Length == 0) continue;
                object membership;
                try { membership = read.Invoke(null, new object[] { json }); }
                catch { continue; }
                if (!string.Equals(ReadString(membership, "DrawingFingerprint"), fingerprint, StringComparison.OrdinalIgnoreCase)) continue;
                string template = ReadString(membership, "TemplateXml");
                var receipt = ReadOperation(template, operationId);
                if (receipt == null) continue;
                string savedHash = receipt.Item2;
                if (!string.Equals(savedHash, requestHash, StringComparison.Ordinal))
                    throw new InvalidOperationException("operationId уже зарегистрирован для другого содержимого. Повторная вставка запрещена.");
                var members = new List<object>();
                if (ReadProperty(membership, "Members") is IEnumerable identities)
                {
                    foreach (var item in identities)
                        if (item != null)
                            members.Add(Obj("path", ReadString(item, "Path"), "profile", ReadString(item, "Profile"),
                                "tag", ReadString(item, "Tag"), "handle", ReadLong(item, "Handle")));
                }
                return Obj("ok", true, "applied", true, "alreadyApplied", true,
                    "operationId", operationId, "requestHash", requestHash,
                    "rootUid", ReadString(membership, "RootUid"), "members", members,
                    "carrierHandle", ObjectHandle(group),
                    "documentFingerprint", ReadString(membership, "DrawingFingerprint"));
            }
            return null;
        }

        private static Tuple<string, string> ReadOperation(string xml, string operationId)
        {
            if (string.IsNullOrWhiteSpace(xml)) return null;
            try
            {
                var document = new XmlDocument { XmlResolver = null };
                document.LoadXml(xml);
                foreach (XmlNode node in document.GetElementsByTagName("McpOperation"))
                {
                    if (node is XmlElement element && string.Equals(element.GetAttribute("operationId"), operationId, StringComparison.OrdinalIgnoreCase))
                        return Tuple.Create(operationId, element.GetAttribute("requestHash"));
                }
            }
            catch { }
            return null;
        }

        private static long ObjectHandle(object value)
        {
            try
            {
                var id = ReadProperty(value, "ID");
                return ReadLong(id, "Handle");
            }
            catch { return 0; }
        }

        private static IEnumerable<Type> SafeTypes(Assembly assembly)
        {
            try { return assembly.GetTypes(); }
            catch (ReflectionTypeLoadException ex) { return ex.Types.Where(t => t != null); }
            catch { return Array.Empty<Type>(); }
        }

        private static bool IsCustomEntity(Type type)
        {
            if (type == null || type.IsAbstract || type.IsInterface) return false;
            for (var baseType = type.BaseType; baseType != null; baseType = baseType.BaseType)
                if (string.Equals(baseType.Name, "McCustomBase", StringComparison.Ordinal)) return true;
            return false;
        }

        private static Tuple<string, string> CustomEntityAttribute(Type type)
        {
            try
            {
                var attribute = CustomAttributeData.GetCustomAttributes(type)
                    .FirstOrDefault(a => string.Equals(a.AttributeType.Name, "CustomEntityAttribute", StringComparison.Ordinal) ||
                                         string.Equals(a.AttributeType.Name, "CustomEntity", StringComparison.Ordinal));
                if (attribute == null) return Tuple.Create("", "");
                string command = attribute.ConstructorArguments.Count > 1 ? Convert.ToString(attribute.ConstructorArguments[1].Value, CultureInfo.InvariantCulture) : "";
                string title = attribute.ConstructorArguments.Count > 2 ? Convert.ToString(attribute.ConstructorArguments[2].Value, CultureInfo.InvariantCulture) : "";
                return Tuple.Create(command ?? "", title ?? "");
            }
            catch { return Tuple.Create("", ""); }
        }

        private static object InvokeStatic(Type type, string name, Type[] signature, object[] args)
        {
            var method = type.GetMethod(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static,
                null, signature, null) ?? throw new MissingMethodException(type.FullName, name);
            try { return method.Invoke(null, args); }
            catch (TargetInvocationException ex) { throw new InvalidDataException(ex.InnerException?.Message ?? ex.Message, ex.InnerException ?? ex); }
        }

        private static object ReadProperty(object source, string name)
            => source?.GetType().GetProperty(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)?.GetValue(source);

        private static string ReadString(object source, string name)
            => Convert.ToString(ReadProperty(source, name), CultureInfo.InvariantCulture) ?? "";

        private static int ReadInt(object source, string name)
        {
            try { return Convert.ToInt32(ReadProperty(source, name), CultureInfo.InvariantCulture); }
            catch { return 0; }
        }

        private static long ReadLong(object source, string name)
        {
            try { return Convert.ToInt64(ReadProperty(source, name), CultureInfo.InvariantCulture); }
            catch { return 0; }
        }

        private static double ReadDouble(object source, string name)
        {
            try { return Convert.ToDouble(ReadProperty(source, name), CultureInfo.InvariantCulture); }
            catch { return 0; }
        }

        private static bool ReadBool(object source, string name)
        {
            try { return Convert.ToBoolean(ReadProperty(source, name), CultureInfo.InvariantCulture); }
            catch { return false; }
        }

        private static int CountProperty(object source, string name)
        {
            try { return (ReadProperty(source, name) as ICollection)?.Count ?? 0; }
            catch { return 0; }
        }

        private static void SetProperty(object target, string name, double value)
        {
            var property = target.GetType().GetProperty(name, BindingFlags.Public | BindingFlags.Instance);
            if (property == null || !property.CanWrite) throw new MissingMemberException(target.GetType().FullName, name);
            property.SetValue(target, Convert.ChangeType(value, property.PropertyType, CultureInfo.InvariantCulture));
        }
    }
}
