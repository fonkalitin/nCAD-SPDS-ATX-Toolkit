// Нативный импорт/экспорт .mcdi через Multicad.DataServices (Connection/Folder/Element).
// HTTP: POST /api/spdsDbImportMcdi | /api/spdsDbExportMcdi
// Импорт пишет в текущую БД элементов СПДС; экспорт сохраняет бинарный .mcdi элемента по MCSUID.
using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using DConnection = Multicad.DataServices.Connection;
using DElement = Multicad.DataServices.Element;
using DFolder = Multicad.DataServices.Folder;

namespace SpdsApiNc
{
    internal static class SpdsMcdiCommands
    {
        private const long MaxMcdiBytes = 512L * 1024 * 1024;
        private const int MaxScanElements = 50000;

        private static string ResolveMcdiInput(string raw, string label)
        {
            string full = ResolvePath(raw, label);
            if (!string.Equals(Path.GetExtension(full), ".mcdi", StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException(label + " path must point to a .mcdi file: " + full);
            return full;
        }

        private static string ResolveMcdiOutput(string raw)
        {
            string full = ResolvePath(raw, "export");
            if (Directory.Exists(full))
                throw new InvalidOperationException("export path is a directory, expected .mcdi file: " + full);
            if (!string.Equals(Path.GetExtension(full), ".mcdi", StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("export path must end with .mcdi: " + full);
            string dir = Path.GetDirectoryName(full);
            if (string.IsNullOrEmpty(dir) || !Directory.Exists(dir))
                throw new InvalidOperationException("export directory not found: " + (dir ?? "(empty)"));
            return full;
        }

        private static string ResolvePath(string raw, string label)
        {
            if (string.IsNullOrWhiteSpace(raw))
                throw new InvalidOperationException(label + " path is required");
            string text = raw.Trim().Trim('"');
            if (text.Length == 0 || text.IndexOf('\0') >= 0)
                throw new InvalidOperationException(label + " path is invalid");
            try { return Path.GetFullPath(text); }
            catch (Exception ex)
            {
                throw new InvalidOperationException(label + " path is invalid: " + ex.Message);
            }
        }

        private static string Sha256File(string path)
        {
            using (var sha = SHA256.Create())
            using (var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read))
            {
                byte[] hash = sha.ComputeHash(stream);
                var sb = new StringBuilder(hash.Length * 2);
                foreach (byte b in hash) sb.Append(b.ToString("x2"));
                return sb.ToString();
            }
        }

        private static bool IsRootFolder(string folder)
        {
            string trimmed = (folder ?? "").Trim().Trim('/', '\\');
            return trimmed.Length == 0 || string.Equals(trimmed, "root", StringComparison.OrdinalIgnoreCase);
        }

        private static DFolder ResolveFolder(DFolder root, string relative, bool create, List<string> created)
        {
            DFolder current = root;
            foreach (string rawPart in relative.Split(new[] { '/', '\\' }, StringSplitOptions.RemoveEmptyEntries))
            {
                string part = rawPart.Trim();
                if (part.Length == 0) continue;
                if (part == "." || part == "..")
                    throw new InvalidOperationException("folder path must not contain . or ..: " + relative);
                DFolder sub = current.GetSubFolder(part);
                if (sub == null)
                {
                    if (!create)
                        throw new InvalidOperationException("SPDS database folder not found: " + relative);
                    sub = current.CreateSubFolder(part);
                    if (sub == null)
                        throw new InvalidOperationException("failed to create SPDS database folder: " + part);
                    created.Add(part);
                }
                current = sub;
            }
            return current;
        }

        private static int? SafeElementCount(DFolder folder)
        {
            try
            {
                var elements = folder.GetElements();
                return elements == null ? 0 : elements.Count;
            }
            catch { return null; }
        }

        private static DElement FindElement(DConnection connection, long mcsuid, out string lookup)
        {
            DElement direct = connection.GetElement(mcsuid);
            if (direct != null) { lookup = "Connection.GetElement"; return direct; }

            DFolder root = connection.GetRoot();
            if (root == null) { lookup = "GetElement miss; root unavailable"; return null; }
            var stack = new Stack<DFolder>();
            stack.Push(root);
            var seen = new HashSet<int>();
            int scanned = 0;
            while (stack.Count > 0)
            {
                DFolder folder = stack.Pop();
                if (folder == null) continue;
                int folderId;
                try { folderId = folder.ID; } catch { folderId = 0; }
                if (folderId != 0 && !seen.Add(folderId)) continue;
                ICollection<DElement> elements = null;
                try { elements = folder.GetElements(); } catch { }
                if (elements != null)
                {
                    foreach (DElement element in elements)
                    {
                        if (element == null) continue;
                        scanned++;
                        long id = 0;
                        try { id = element.ID; } catch { }
                        long uid = id;
                        try
                        {
                            PropertyInfo prop = element.GetType().GetProperty(
                                "MCSUID", BindingFlags.Public | BindingFlags.Instance | BindingFlags.IgnoreCase);
                            if (prop != null)
                                uid = Convert.ToInt64(prop.GetValue(element));
                        }
                        catch { }
                        if (id == mcsuid || uid == mcsuid)
                        {
                            lookup = "folder scan (scanned=" + scanned + ")";
                            return element;
                        }
                        if (scanned >= MaxScanElements)
                        {
                            lookup = "folder scan stopped at " + MaxScanElements + " elements";
                            return null;
                        }
                    }
                }
                ICollection<DFolder> subFolders = null;
                try { subFolders = folder.SubFolders; } catch { }
                if (subFolders != null)
                    foreach (DFolder sub in subFolders)
                        if (sub != null) stack.Push(sub);
            }
            lookup = "folder scan (scanned=" + scanned + ") not found";
            return null;
        }

        /// <summary>POST /api/spdsDbImportMcdi {path, folder?, createFolder?, confirmDatabase:true}.</summary>
        public static Dictionary<string, object> Import(Dictionary<string, object> req)
        {
            if (!Json.Bool(req, "confirmDatabase", false))
                throw new InvalidOperationException("write refused: spdsDbImportMcdi requires confirmDatabase=true");
            string fullPath = ResolveMcdiInput(Json.Str(req, "path"), "import");
            if (!File.Exists(fullPath))
                throw new FileNotFoundException("MCDI file not found: " + fullPath);
            long bytes = new FileInfo(fullPath).Length;
            if (bytes > MaxMcdiBytes)
                throw new InvalidOperationException("MCDI file is too large: " + bytes + " bytes");
            string folderRaw = (Json.Str(req, "folder") ?? "").Trim();
            bool createFolder = Json.Bool(req, "createFolder", true);
            bool importToRoot = IsRootFolder(folderRaw);
            string sha256 = Sha256File(fullPath);
            var created = new List<string>();
            using (var connection = new DConnection())
            {
                if (!connection.IsOpen)
                    throw new InvalidOperationException("SPDS database connection is not open");
                DFolder root = connection.GetRoot();
                if (root == null)
                    throw new InvalidOperationException("SPDS database root folder is unavailable");
                DFolder target = root;
                string targetPath = "root";
                if (!importToRoot)
                {
                    target = ResolveFolder(root, folderRaw, createFolder, created);
                    var parts = new List<string>();
                    foreach (string part in folderRaw.Split(new[] { '/', '\\' }, StringSplitOptions.RemoveEmptyEntries))
                        parts.Add(part.Trim());
                    targetPath = string.Join("/", parts);
                }
                int? before = SafeElementCount(target);
                bool imported = target.Import(fullPath);
                if (!imported)
                    throw new InvalidOperationException("Folder.Import returned false");
                int? after = SafeElementCount(target);
                return new Dictionary<string, object>
                {
                    ["ok"] = true,
                    ["action"] = "importMcdi",
                    ["path"] = fullPath,
                    ["fileName"] = Path.GetFileName(fullPath),
                    ["folder"] = targetPath,
                    ["createdFolders"] = created,
                    ["bytes"] = bytes,
                    ["sha256"] = sha256,
                    ["imported"] = true,
                    ["elementsBefore"] = before,
                    ["elementsAfter"] = after,
                    ["scope"] = "current SPDS database connection",
                };
            }
        }

        /// <summary>POST /api/spdsDbExportMcdi {mcsuid, path, overwrite?}.</summary>
        public static Dictionary<string, object> Export(Dictionary<string, object> req)
        {
            long mcsuid = Json.Long(req, "mcsuid");
            if (mcsuid <= 0)
                throw new InvalidOperationException("mcsuid must be a positive 64-bit integer");
            string fullPath = ResolveMcdiOutput(Json.Str(req, "path"));
            bool overwrite = Json.Bool(req, "overwrite", false);
            if (File.Exists(fullPath) && !overwrite)
                throw new InvalidOperationException("MCDI file already exists; set overwrite=true: " + fullPath);
            string dir = Path.GetDirectoryName(fullPath);
            string tempPath = Path.Combine(dir, "~" + Path.GetFileNameWithoutExtension(fullPath) + "." +
                Guid.NewGuid().ToString("N") + ".tmp.mcdi");
            try
            {
                using (var connection = new DConnection())
                {
                    if (!connection.IsOpen)
                        throw new InvalidOperationException("SPDS database connection is not open");
                    string lookup;
                    DElement element = FindElement(connection, mcsuid, out lookup);
                    if (element == null)
                        throw new InvalidOperationException("SPDS element not found: MCSUID " + mcsuid + " (" + lookup + ")");
                    string elementName = null;
                    try { elementName = element.Name; } catch { }
                    bool exported = element.Export(tempPath);
                    if (!exported)
                        throw new InvalidOperationException("Element.Export returned false for MCSUID " + mcsuid);
                    if (!File.Exists(tempPath))
                        throw new InvalidOperationException("Element.Export returned true but output file was not created");
                    long bytes = new FileInfo(tempPath).Length;
                    if (bytes <= 0)
                        throw new InvalidOperationException("Element.Export produced an empty file");
                    string sha256 = Sha256File(tempPath);
                    if (File.Exists(fullPath)) File.Delete(fullPath);
                    File.Move(tempPath, fullPath);
                    return new Dictionary<string, object>
                    {
                        ["ok"] = true,
                        ["action"] = "exportMcdi",
                        ["mcsuid"] = mcsuid,
                        ["mcsuidHex"] = mcsuid.ToString("X"),
                        ["elementName"] = elementName,
                        ["path"] = fullPath,
                        ["fileName"] = Path.GetFileName(fullPath),
                        ["bytes"] = bytes,
                        ["sha256"] = sha256,
                        ["exported"] = true,
                        ["overwrite"] = overwrite,
                        ["lookup"] = lookup,
                        ["scope"] = "current SPDS database connection",
                    };
                }
            }
            finally
            {
                try { if (File.Exists(tempPath)) File.Delete(tempPath); } catch { }
            }
        }
    }
}
