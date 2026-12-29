// Template 06: McTable operations
// Source: каталог таблиц СПДС.cs, TOOLS.cs

using Multicad.Symbols;

namespace MyPlugin.Tables
{
    public static class McTableOperations
    {
        /// <summary>
        /// Вставка таблицы из базы элементов СПДС по hex UID.
        /// </summary>
        public static McTable InsertFromBaseHex(string hexUid)
        {
            long uid = Convert.ToInt64(hexUid, 16);
            McTable table = new McTable();
            table.LoadFromBase(uid);
            table.PlaceObject(); // интерактивное размещение на чертеже
            return table;
        }

        /// <summary>
        /// Создание без размещения (для программного позиционирования).
        /// </summary>
        public static McTable LoadFromBaseHex(string hexUid)
        {
            long uid = Convert.ToInt64(hexUid, 16);
            McTable table = new McTable();
            table.LoadFromBase(uid);
            return table;
        }

        // плагин predefined UIDs (examples):
        // Equipment spec:  44A92297331E8348
        // Tube export:     49741E74DFA15FD9
        // KIP IDs:         554A06EE45FF5254
    }
}
