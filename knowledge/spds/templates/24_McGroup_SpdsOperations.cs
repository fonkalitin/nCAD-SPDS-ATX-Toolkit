// Template 24: McGroup — SPDS groups from element DB
// Sources: GROUPS.cs, SDK McGroup (extends McUMarker)

using Multicad;
using Multicad.Symbols;

namespace MyPlugin.SpdsGroups
{
    public static class McGroupOperations
    {
        /// <summary>
        /// Вставка типовой группы из БД элементов (плагин pattern).
        /// hexUid — из SYSTEM_DICTIONARIES / Мастера объектов.
        /// </summary>
        public static McGroup? PlaceGroupFromBaseHex(string hexUid)
        {
            long uid = Convert.ToInt64(hexUid, 16);
            var group = new McGroup();
            if (!group.LoadFromBase(uid))
                return null;

            group.PlaceObject(); // интерактивное размещение
            return group;
        }

        /// <summary>Программное размещение без PlaceObject (если Origin доступен).</summary>
        public static McGroup? InsertGroupFromBaseHex(string hexUid)
        {
            long uid = Convert.ToInt64(hexUid, 16);
            var group = new McGroup();
            if (!group.LoadFromBase(uid))
                return null;

            group.DbEntity.AddToCurrentDocument();
            return group;
        }

        /// <summary>Создать пустую группу и задать состав объектов.</summary>
        public static McGroup? CreateGroupWithObjects(string groupName, IList<McObjectId> memberIds)
        {
            var group = new McGroup();
            group.CreateGroup(groupName);
            group.SetObjects(memberIds.ToList());
            group.DbEntity.AddToCurrentDocument();
            return group;
        }

        public static IList<McObjectId> GetGroupMembers(McGroup group)
        {
            group.GetObjects(out List<McObjectId>? ids);
            return ids ?? new List<McObjectId>();
        }

        public static bool IsObjectInGroup(McGroup group, McObjectId id, out int membershipType)
        {
            membershipType = 0;
            return group.ObjectInGroup(id, out membershipType);
        }

        public static void RemoveFromGroup(McGroup group, IList<McObjectId> ids)
        {
            group.RemoveObjects(ids.ToList());
        }

        /// <summary>Сериализация состава группы (SDK).</summary>
        public static byte[]? SaveGroupToBytes(McGroup group)
        {
            group.SaveGroupInArray(out byte[]? data);
            return data;
        }

        public static McGroup? LoadGroupFromBytes(byte[] data)
        {
            var group = new McGroup();
            group.LoadGroupFromArray(data);
            return group;
        }

        // плагин example UIDs (SYSTEM_DICTIONARIES.GroupIDs):
        // FILTER1, PUMP1, CONTROLVALVE1, ...
    }
}
