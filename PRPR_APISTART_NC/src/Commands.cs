// Команды nanoCAD: запуск/остановка API реверс-инжиниринга объектов СПДС.
// Независимы от ПромПроектора. CommandFlags: NoCheck | NoPrefix (правило платформы).
using System;
using Multicad.Runtime;
using HostMgd.ApplicationServices;   // Application.ShowAlertDialog / Editor
using HostMgd.EditorInput;

namespace SpdsApiNc
{
    public static class Commands
    {
        private static void Msg(string text)
        {
            try
            {
                Editor ed = Application.DocumentManager?.MdiActiveDocument?.Editor;
                if (ed != null) ed.WriteMessage("\n[SPDS-API] " + text + "\n");
            }
            catch { }
        }

        [CommandMethod("PRPR_APISTART_NC", CommandFlags.NoCheck | CommandFlags.NoPrefix)]
        [CommandMethod("PRPR_APISTART_G", CommandFlags.NoCheck | CommandFlags.NoPrefix)]
        public static void Start()
        {
            try
            {
                ApiHost.Instance.Log -= Msg;
                ApiHost.Instance.Log += Msg;
                ApiHost.Instance.Start();
                Msg($"запущен: http://127.0.0.1:{ApiHost.Instance.Port}  (read-only, geometry)");
                Msg("эндпоинты: … /api/getGeometry /getObject(+geometry) …");
            }
            catch (Exception ex) { Msg("ошибка старта: " + ex.Message); }
        }

        [CommandMethod("PRPR_APISTOP_NC", CommandFlags.NoCheck | CommandFlags.NoPrefix)]
        [CommandMethod("PRPR_APISTOP_G", CommandFlags.NoCheck | CommandFlags.NoPrefix)]
        public static void Stop()
        {
            try { ApiHost.Instance.Stop(); Msg("остановлен."); }
            catch (Exception ex) { Msg("ошибка остановки: " + ex.Message); }
        }

        /// <summary>
        /// Патч живой «Угловой спецификации монтажных…»: номера групп 1..6,
        /// фильтры groupMatN, опционально ключ A=codeMat (схлопывание summ).
        /// Канон: docs/28_SPDS_MCTABLE_FORMULA_AND_GROUPING.md
        /// </summary>
        [CommandMethod("PRPR_CORNER_SPEC_FIX", CommandFlags.NoCheck | CommandFlags.NoPrefix)]
        public static void CornerSpecFix()
        {
            try
            {
                var ed = Application.DocumentManager?.MdiActiveDocument?.Editor;
                bool byCode = true;
                if (ed != null)
                {
                    var opt = new PromptKeywordOptions(
                        "\nКлюч группировки [CodeMat/MatPos] <CodeMat>: ");
                    opt.Keywords.Add("CodeMat");
                    opt.Keywords.Add("MatPos");
                    opt.Keywords.Default = "CodeMat";
                    opt.AllowNone = true;
                    var pr = ed.GetKeywords(opt);
                    if (pr.Status == PromptStatus.OK)
                        byCode = !string.Equals(pr.StringResult, "MatPos", StringComparison.OrdinalIgnoreCase);
                    else if (pr.Status != PromptStatus.None)
                        return;
                }
                var res = CornerSpecFixer.FixByName(byCode);
                object patched, byCodeMat;
                res.TryGetValue("patched", out patched);
                res.TryGetValue("byCodeMat", out byCodeMat);
                Msg("CORNER_SPEC_FIX ok patched=" + patched + " byCodeMat=" + byCodeMat);
            }
            catch (Exception ex) { Msg("CORNER_SPEC_FIX: " + ex.Message); }
        }

        [CommandMethod("PRPR_CORNER_SPEC_NEW", CommandFlags.NoCheck | CommandFlags.NoPrefix)]
        public static void CornerSpecNew()
        {
            try
            {
                var res = CornerSpecFixer.CreateNew(byCodeMat: true, placeX: null, placeY: null);
                object handle, patched;
                res.TryGetValue("newHandle", out handle);
                res.TryGetValue("patched", out patched);
                Msg("CORNER_SPEC_NEW ok handle=" + handle + " patched=" + patched);
            }
            catch (Exception ex) { Msg("CORNER_SPEC_NEW: " + ex.Message); }
        }

        /// <summary>
        /// Детерминированные индексы MaterialPos в пределах prefix + патч колонок таблицы.
        /// Один codeMat → один индекс (лечит 1.1 vs 1.8); B = число для сортировки/правки.
        /// </summary>
        [CommandMethod("PRPR_CORNER_SPEC_HEAL", CommandFlags.NoCheck | CommandFlags.NoPrefix)]
        public static void CornerSpecHeal()
        {
            try
            {
                var ren = CornerMatRenumber.RenumberAll(dryRun: false);
                object written;
                ren.TryGetValue("written", out written);
                var fix = CornerSpecFixer.FixByName(byCodeMat: true);
                object patched;
                fix.TryGetValue("patched", out patched);
                Msg("CORNER_SPEC_HEAL renumberWritten=" + written + " tablePatched=" + patched);
            }
            catch (Exception ex) { Msg("CORNER_SPEC_HEAL: " + ex.Message); }
        }
    }
}
