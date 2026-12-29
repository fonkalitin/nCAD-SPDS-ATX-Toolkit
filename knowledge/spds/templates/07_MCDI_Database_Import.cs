// Template 07: MCDI database import
// Source: ImportHandler.cs (nanoCAD_PRPR_importMCDI)

using Multicad.DataServices;
using HostMgd.EditorInput;

namespace MyPlugin.McdiImport
{
    public sealed class McdiImportService
    {
        private readonly Editor _editor;

        public McdiImportService(Editor editor) => _editor = editor;

        /// <summary>
        /// Импорт одного .mcdi файла в подпапку БД элементов.
        /// </summary>
        public bool ImportFile(string mcdiPath, string dbFolderName)
        {
            if (!File.Exists(mcdiPath))
            {
                _editor.WriteMessage($"\nФайл не найден: {mcdiPath}");
                return false;
            }

            Connection conn = new Connection();
            Folder root = conn.GetRoot();

            Folder? target = root.GetSubFolder(dbFolderName);
            if (target == null)
                target = root.CreateSubFolder(dbFolderName);

            target.Import(mcdiPath);
            _editor.WriteMessage($"\nИмпортирован: {Path.GetFileName(mcdiPath)} → {dbFolderName}");
            return true;
        }

        /// <summary>
        /// Проверка структуры папок БД (плагин dbStructure).
        /// </summary>
        public bool ValidateFolderStructure(string rootFolderName, IEnumerable<string> requiredSubfolders)
        {
            Connection conn = new Connection();
            Folder root = conn.GetRoot();
            Folder? main = root.GetSubFolder(rootFolderName);
            if (main == null) return false;

            foreach (string sub in requiredSubfolders)
            {
                if (main.GetSubFolder(sub) == null)
                    return false;
            }
            return true;
        }
    }
}
