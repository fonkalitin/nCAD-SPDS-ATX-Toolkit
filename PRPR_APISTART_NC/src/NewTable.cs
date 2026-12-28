// Создание пустой таблицы McTable «с нуля» (без шаблона 2591).
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using Multicad;
using Multicad.DatabaseServices;

namespace SpdsApiNc
{
    internal static class NewTable
    {
        public static Dictionary<string, object> Create(int rows, int cols, double x, double y)
        {
            Type t = null;
            foreach (var asm in AppDomain.CurrentDomain.GetAssemblies())
            {
                try { t = asm.GetType("Multicad.Symbols.Tables.McTable", false); } catch { }
                if (t != null) break;
            }
            if (t == null) throw new InvalidOperationException("тип McTable не найден");
            object tbl = Activator.CreateInstance(t);
            var log = new List<string>();

            // строки
            try { t.GetMethod("SetRowCountAbs", new[] { typeof(int) })?.Invoke(tbl, new object[] { Math.Max(2, rows) }); log.Add("rows"); }
            catch (Exception ex) { log.Add("rows err: " + ex.Message); }

            // колонки: Columns.Add(...) — сигнатура неизвестна, пробуем варианты
            try
            {
                var colsObj = t.GetProperty("Columns")?.GetValue(tbl);
                var add = colsObj?.GetType().GetMethods().FirstOrDefault(m => m.Name == "Add");
                if (add != null)
                {
                    for (int i = 0; i < cols; i++)
                    {
                        var ps = add.GetParameters();
                        object[] args = new object[ps.Length];
                        for (int k = 0; k < ps.Length; k++)
                            args[k] = ps[k].ParameterType == typeof(int) ? (object)8 : null;
                        add.Invoke(colsObj, args);
                    }
                    log.Add("cols added: " + cols);
                }
                else log.Add("Columns.Add нет");
            }
            catch (Exception ex) { log.Add("cols err: " + ex.Message); }

            // на лист
            try
            {
                var dbe = t.GetProperty("DbEntity")?.GetValue(tbl);
                dbe?.GetType().GetMethod("AddToCurrentDocument", Type.EmptyTypes)?.Invoke(dbe, null);
                try { t.GetProperty("Origin")?.SetValue(tbl, Activator.CreateInstance(typeof(Multicad.Geometry.Point3d), x, y, 0.0)); } catch { }
                log.Add("added");
            }
            catch (Exception ex) { log.Add("add err: " + ex.Message); }

            long handle = 0;
            try
            {
                var idProp = t.GetProperty("ID")?.GetValue(tbl);
                if (idProp is McObjectId mid) handle = ObjectReader.Handle(mid);
            }
            catch { }

            return new Dictionary<string, object> { ["ok"] = handle != 0, ["handle"] = handle, ["log"] = log };
        }
    }
}
