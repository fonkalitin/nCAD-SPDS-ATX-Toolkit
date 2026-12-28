// Перевыбор / «пинок» БД элементов СПДС — аналог ручного перевыбора в панели.
// Эталон: nanoCAD_PRPR_importMCDI HandleNonLocalDB → McParamManager.SetParam(dbName, 9).
// HTTP: POST /api/spdsDbBounce | /api/spdsDbReselect
// NC24: namespace Multicad.AplicationServices (опечатка в mapimgd);
// SDK 26+: Multicad.ApplicationServices — берём через reflection.
using System;
using System.Collections.Generic;
using System.Reflection;
using Multicad.Runtime;
using HostMgd.ApplicationServices;
using HostMgd.EditorInput;

namespace SpdsApiNc
{
    public static class SpdsDbCommands
    {
        public const string DefaultDb = "pgsql:localhost:nspds240";
        /// <summary>Несуществующая БД — bounce без реальной подгрузки.</summary>
        public const string BounceAltDb = "pgsql:localhost:nspds99";
        public const int DbParamId = 9;

        private static MethodInfo _setParam;

        private static void Msg(string text)
        {
            try
            {
                Editor ed = Application.DocumentManager?.MdiActiveDocument?.Editor;
                if (ed != null) ed.WriteMessage("\n[SPDS-DB] " + text + "\n");
            }
            catch { }
        }

        private static MethodInfo ResolveSetParam()
        {
            if (_setParam != null) return _setParam;
            foreach (var asm in AppDomain.CurrentDomain.GetAssemblies())
            {
                string name = asm.GetName().Name ?? "";
                if (!name.Equals("mapimgd", StringComparison.OrdinalIgnoreCase)
                    && !name.StartsWith("mapimgd", StringComparison.OrdinalIgnoreCase))
                    continue;
                foreach (var typeName in new[]
                {
                    "Multicad.AplicationServices.McParamManager", // NC24 SPDS
                    "Multicad.ApplicationServices.McParamManager", // SDK 25/26
                })
                {
                    Type t = asm.GetType(typeName, throwOnError: false);
                    if (t == null) continue;
                    MethodInfo mi = t.GetMethod(
                        "SetParam",
                        BindingFlags.Public | BindingFlags.Static,
                        binder: null,
                        types: new[] { typeof(string), typeof(int) },
                        modifiers: null);
                    if (mi != null)
                    {
                        _setParam = mi;
                        Msg("McParamManager via " + typeName);
                        return _setParam;
                    }
                }
            }
            // last chance: scan all loaded types
            foreach (var asm in AppDomain.CurrentDomain.GetAssemblies())
            {
                Type t = null;
                try { t = asm.GetType("Multicad.AplicationServices.McParamManager", false); } catch { }
                if (t == null)
                {
                    try { t = asm.GetType("Multicad.ApplicationServices.McParamManager", false); } catch { }
                }
                if (t == null) continue;
                MethodInfo mi = t.GetMethod(
                    "SetParam",
                    BindingFlags.Public | BindingFlags.Static,
                    binder: null,
                    types: new[] { typeof(string), typeof(int) },
                    modifiers: null);
                if (mi != null)
                {
                    _setParam = mi;
                    Msg("McParamManager via " + t.FullName + " in " + asm.GetName().Name);
                    return _setParam;
                }
            }
            throw new InvalidOperationException(
                "McParamManager.SetParam(string,int) not found (tried AplicationServices + ApplicationServices)");
        }

        private static void SetParam(string db, int id)
        {
            ResolveSetParam().Invoke(null, new object[] { db, id });
        }

        private static string ResolveTarget(string db) =>
            string.IsNullOrWhiteSpace(db)
                ? (Environment.GetEnvironmentVariable("PRPR_SPDS_DB") ?? DefaultDb)
                : db.Trim();

        private static string ResolveAlt(string alt) =>
            string.IsNullOrWhiteSpace(alt)
                ? (Environment.GetEnvironmentVariable("PRPR_SPDS_DB_ALT") ?? BounceAltDb)
                : alt.Trim();

        /// <summary>API / команда: SetParam(db, 9).</summary>
        public static Dictionary<string, object> Reselect(string db = null)
        {
            string target = ResolveTarget(db);
            SetParam(target, DbParamId);
            Msg("SetParam(9) → " + target);
            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["action"] = "reselect",
                ["db"] = target,
                ["paramId"] = DbParamId,
            };
        }

        /// <summary>API / команда: alt → target (жёсткий сброс кэша форм).</summary>
        public static Dictionary<string, object> Bounce(string db = null, string altDb = null)
        {
            string target = ResolveTarget(db);
            string alt = ResolveAlt(altDb);
            Msg("bounce " + alt + " → " + target);
            SetParam(alt, DbParamId);
            SetParam(target, DbParamId);
            Msg("bounce done");
            return new Dictionary<string, object>
            {
                ["ok"] = true,
                ["action"] = "bounce",
                ["alt"] = alt,
                ["db"] = target,
                ["paramId"] = DbParamId,
            };
        }

        [CommandMethod("PRPR_SPDS_DB_RESELECT", CommandFlags.NoCheck | CommandFlags.NoPrefix)]
        public static void ReselectDb()
        {
            try
            {
                string target = DefaultDb;
                var ed = Application.DocumentManager?.MdiActiveDocument?.Editor;
                if (ed != null)
                {
                    var opt = new PromptStringOptions("\nБД элементов [" + DefaultDb + "]: ")
                    {
                        AllowSpaces = true,
                        UseDefaultValue = true,
                        DefaultValue = DefaultDb
                    };
                    var pr = ed.GetString(opt);
                    if (pr.Status == PromptStatus.OK && !string.IsNullOrWhiteSpace(pr.StringResult))
                        target = pr.StringResult.Trim();
                    else if (pr.Status != PromptStatus.None && pr.Status != PromptStatus.OK)
                        return;
                }

                Reselect(target);
            }
            catch (Exception ex)
            {
                Msg("RESELECT failed: " + ex.Message);
            }
        }

        [CommandMethod("PRPR_SPDS_DB_BOUNCE", CommandFlags.NoCheck | CommandFlags.NoPrefix)]
        public static void BounceDb()
        {
            try
            {
                Bounce();
            }
            catch (Exception ex)
            {
                Msg("BOUNCE failed: " + ex.Message);
            }
        }
    }
}
