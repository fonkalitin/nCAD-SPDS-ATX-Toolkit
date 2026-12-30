// Минимальный HTTP/1.1 поверх TcpListener(127.0.0.1) — без urlacl/прав админа.
// Запросы принимаются в фоновых потоках, работа с документом маршалится в главный
// поток (MainThreadDispatcher). Запись — только POST, одной точкой отмены (McUndoPoint).
// Чтение СПДС/PRPR и подтверждаемая вставка ATX-схемы проходят через отдельные маршруты.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using Multicad.DatabaseServices;

namespace SpdsApiNc
{
    internal sealed class ApiServer
    {
        private readonly MainThreadDispatcher _ui;
        private TcpListener _listener;
        private Thread _accept;
        private volatile bool _running;
        public int Port { get; }
        public event Action<string> RequestLog;

        public ApiServer(MainThreadDispatcher ui, int port)
        { _ui = ui; Port = port; }

        public bool IsRunning => _running;

        public void Start()
        {
            if (_running) return;
            _listener = new TcpListener(IPAddress.Loopback, Port);
            _listener.Start();
            _running = true;
            _accept = new Thread(AcceptLoop) { IsBackground = true, Name = "SpdsApiNc.Accept" };
            _accept.Start();
        }

        public void Stop()
        {
            _running = false;
            try { _listener?.Stop(); } catch { }
            _listener = null;
        }

        private void AcceptLoop()
        {
            while (_running)
            {
                TcpClient client = null;
                try { client = _listener.AcceptTcpClient(); }
                catch { if (!_running) break; else continue; }
                ThreadPool.QueueUserWorkItem(_ => HandleClient(client));
            }
        }

        private void HandleClient(TcpClient client)
        {
            try
            {
                using (client)
                using (var stream = client.GetStream())
                {
                    var (method, path, body) = ReadRequest(stream);
                    if (path == null) return;
                    string json;
                    try
                    {
                        object value = Route(method, path, body);
                        json = Json.Write(new Dictionary<string, object> { ["ok"] = true, ["value"] = value });
                        RequestLog?.Invoke($"{method} {path} -> 200");
                    }
                    catch (Exception ex)
                    {
                        json = Json.Write(new Dictionary<string, object> { ["ok"] = false, ["error"] = ex.Message });
                        RequestLog?.Invoke($"{method} {path} -> ERR {ex.Message}");
                    }
                    WriteResponse(stream, 200, json);
                }
            }
            catch { /* клиент отвалился */ }
        }

        // Правки через API вне команды не попадают в стек отмены nanoCAD без McUndoPoint.
        private T Undoable<T>(Func<T> work) => _ui.Invoke(() =>
        {
            var undo = new McUndoPoint();
            undo.Start();
            try { return work(); }
            finally { undo.Stop(); }
        });

        // ------- маршруты -------------------------------------------------------
        private object Route(string method, string path, string body)
        {
            var req = string.IsNullOrEmpty(body) ? new Dictionary<string, object>() : Json.Parse(body);
            long Id() => Json.Long(req, "id");
            // ids: [1400,1401] или id:1400; также kind:"marker" → все маркеры листа
            IEnumerable<long> Ids()
            {
                var list = new List<long>();
                if (req.TryGetValue("ids", out var rawIds) && rawIds is System.Collections.IEnumerable en && !(rawIds is string))
                {
                    foreach (var x in en)
                    {
                        if (x == null) continue;
                        if (long.TryParse(Convert.ToString(x, CultureInfo.InvariantCulture), out long h) && h != 0)
                            list.Add(h);
                    }
                }
                else
                {
                    long one = Json.Long(req, "id");
                    if (one != 0) list.Add(one);
                }
                // удобный bulk: { "kind":"marker" } без ids
                if (list.Count == 0)
                {
                    string kind = Json.Str(req, "kind");
                    if (!string.IsNullOrEmpty(kind))
                    {
                        var found = ObjectReader.FindObjects(Json.Str(req, "classNameContains"), kind);
                        if (found.TryGetValue("objects", out var objs) && objs is System.Collections.IEnumerable oe)
                            foreach (var o in oe)
                            {
                                if (o is Dictionary<string, object> d && d.TryGetValue("id", out var idv)
                                    && long.TryParse(Convert.ToString(idv), out long h) && h != 0)
                                    list.Add(h);
                            }
                    }
                }
                return list;
            }

            switch (path)
            {
                // Без UI/Editor: ответ с accept-потока. Лог RequestLog → Msg уже маршалится.
                case "/api/agentHighlight":
                    return _ui.Invoke(() => AgentHighlight.Set(Ids(), Json.Bool(req, "zoom", false)));
                case "/api/agentHighlightRelease":
                    return _ui.Invoke(() => AgentHighlight.Release());
                case "/api/agentHighlightClear":
                    return _ui.Invoke(() => { AgentHighlight.Clear(); return true; });
                case "/api/reviewOverlaySync":
                    return _ui.Invoke(() => ReviewOverlay.Sync(Ids(), Json.Str(req, "document")));
                case "/api/reviewOverlayFocus":
                    return _ui.Invoke(() => ReviewOverlay.Focus(Ids(), Json.Str(req, "document")));
                case "/api/reviewOverlayClear":
                    return _ui.Invoke(() => ReviewOverlay.Clear());
                case "/api/ping": return "pong";
                case "/api/nativeRuntime": return _ui.Invoke(() => NativeLineProbe.Runtime());
                case "/api/nativeLineCheck": return _ui.Invoke(() => NativeLineProbe.Check(Json.Long(req, "mcsuid")));
                case "/api/nativeSdkContracts": return _ui.Invoke(() => NativeLineProbe.SdkContracts());
                case "/api/nativeFormAuthoringTypes": return _ui.Invoke(() => NativeLineProbe.FormAuthoringTypes());
                case "/api/nativeObjectAuthoringCommands": return _ui.Invoke(() => NativeLineProbe.ObjectAuthoringCommands());
                case "/api/atxCapabilities":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return _ui.Invoke(() => AtxAuthoringBridge.Capabilities());
                case "/api/atxSchemeValidate":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return _ui.Invoke(() => AtxAuthoringBridge.Validate(req));
                case "/api/atxSchemeApply":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return _ui.Invoke(() => AtxAuthoringBridge.Apply(req));
                case "/api/nativeLineCleanup":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return _ui.Invoke(() => NativeLineProbe.CleanupSessionProbes());
                case "/api/nativeLineCreate":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return _ui.Invoke(() => NativeLineProbe.Create(Json.Dbl(req, "x"), Json.Dbl(req, "y"), Json.Long(req, "mcsuid")));
                case "/api/debug": return _ui.Invoke(() => ObjectReader.Diag());
                case "/api/getState": return _ui.Invoke(() => ObjectReader.State());
                case "/api/findObjects":
                    return _ui.Invoke(() => ObjectReader.FindObjects(
                        Json.Str(req, "classNameContains"), Json.Str(req, "kind")));
                case "/api/findObjectsAll":
                    return _ui.Invoke(() =>
                    {
                        var ids = ObjectReader.FindParametric(
                            Json.Str(req, "classNameContains", "ATX CornerMatLine"), Json.Bool(req, "wholeDocument", true));
                        var list = new List<object>();
                        foreach (var id in ids)
                        {
                            var d = new Dictionary<string, object> { ["id"] = ObjectReader.Handle(id) };
                            try { var o = id.GetObject(); if (o != null) { d["className"] = o.GetType().GetProperty("ClassName")?.GetValue(o) as string; } } catch { }
                            list.Add(d);
                        }
                        return new Dictionary<string, object> { ["count"] = list.Count, ["objects"] = list };
                    });
                case "/api/getObject":
                    return _ui.Invoke(() => ObjectReader.GetObject(Id(), Json.Bool(req, "props", true)));
                case "/api/getProperties":
                    return _ui.Invoke(() => new Dictionary<string, object> { ["props"] = ObjectReader.ReadAllProps(ObjectReader.FromHandle(Id())) });
                case "/api/getParams":
                    return _ui.Invoke(() => ObjectReader.ReadParams(ObjectReader.FromHandle(Id())));
                case "/api/getBounds":
                    return _ui.Invoke(() => ObjectReader.Bounds(ObjectReader.FromHandle(Id())));
                case "/api/getConnected":
                    return _ui.Invoke(() => new Dictionary<string, object> { ["objects"] = ObjectReader.Connected(ObjectReader.FromHandle(Id())) });
                case "/api/getGroup":
                    return _ui.Invoke(() => new Dictionary<string, object> { ["members"] = ObjectReader.GroupMembers(ObjectReader.FromHandle(Id())) });
                case "/api/getTable":
                    return _ui.Invoke(() => ObjectReader.ReadTable(ObjectReader.FromHandle(Id())));
                case "/api/getGeometry":
                    return _ui.Invoke(() => new Dictionary<string, object>
                    {
                        ["id"] = Id(),
                        ["primitives"] = ObjectReader.ReadGeometry(ObjectReader.FromHandle(Id())),
                    });
                case "/api/paramSet":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => ObjectEditor.SetParam(Id(), Json.Str(req, "name"),
                        req.TryGetValue("value", out var value) ? value : null,
                        Json.Bool(req, "updateRelated", true)));
                case "/api/objectMove":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => ObjectEditor.Move(Id(), Json.Dbl(req, "x"), Json.Dbl(req, "y")));
                case "/api/filterDump":
                    return _ui.Invoke(() => TableCells.FilterDump(Id()));
                case "/api/filterObjects":
                    return _ui.Invoke(() => FilterEditor.FilterObjects(Id(), (int)Json.Long(req, "row"), (int)Json.Long(req, "max", 20)));
                case "/api/rowHeights":
                    return _ui.Invoke(() => TableCells.Heights(Id(), (int)Json.Long(req, "max", 80)));
                case "/api/cellFormulaSet":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => TableCells.Set(Id(), (int)Json.Long(req, "row"), (int)Json.Long(req, "col"), Json.Str(req, "formula", "")));
                case "/api/invoke":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    if (Json.Str(req, "method") != "CopyRow") throw new InvalidOperationException("Only CopyRow is exposed");
                    return Undoable(() => TableCells.Invoke(Id(), Json.Str(req, "method"), Json.Str(req, "a"), Json.Str(req, "b"), Json.Str(req, "c"), Json.Str(req, "d")));
                case "/api/reportRebuild":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => TableCells.ReportRebuild(Id()));
                case "/api/cellValue":
                    return _ui.Invoke(() => TableCells.Get(Id(), (int)Json.Long(req, "row"), (int)Json.Long(req, "col")));
                case "/api/cellPalette":
                    return _ui.Invoke(() => TableCells.CellPalette(Id()));
                case "/api/groupProbe":
                    return _ui.Invoke(() => TableCells.GroupProbe(Id(), (int)Json.Long(req, "row")));
                case "/api/entityKind":
                    return _ui.Invoke(() => EntityKindReader.Read(Id(), (int)Json.Long(req, "maxVertices", 2000)));
                // ids здесь — объекты отчёта, id — таблица; без отката к id, как в Ids().
                case "/api/reportPreset":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    if (!Json.Has(req, "ids")) throw new InvalidOperationException("ids required");
                    return Undoable(() => TableCells.ReportPreset(Id(), Json.Longs(req, "ids")));
                case "/api/reportTypeFilter":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    if (!Json.Has(req, "ids")) throw new InvalidOperationException("ids required");
                    return Undoable(() => TableCells.ReportTypeFilter(Id(), Json.Longs(req, "ids"), Json.Str(req, "area", "Document")));
                case "/api/reportPresetRows":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    if (!Json.Has(req, "rows") || !Json.Has(req, "ids")) throw new InvalidOperationException("rows and ids required");
                    return Undoable(() => TableCells.ReportPresetRows(Id(),
                        Json.Longs(req, "rows").ConvertAll(r => (int)r), Json.Longs(req, "ids")));
                case "/api/cellAlign":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => TableCells.CellAlign(Id(), (int)Json.Long(req, "row"), (int)Json.Long(req, "col"),
                        Json.Str(req, "h", "Center")));
                case "/api/cellBorder":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => TableCells.CellBorder(Id(), (int)Json.Long(req, "row"), (int)Json.Long(req, "col"),
                        Json.Str(req, "side", "All"), (int)Json.Long(req, "weight")));
                case "/api/rowBorder":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => TableCells.RowBorder(Id(), (int)Json.Long(req, "row"),
                        Json.Str(req, "side", "All"), (int)Json.Long(req, "weight")));
                case "/api/rowHeightSet":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    if (!Json.Has(req, "h")) throw new InvalidOperationException("h required");
                    return Undoable(() => TableCells.RowHeightSet(Id(), (int)Json.Long(req, "row"), Json.Dbl(req, "h")));
                case "/api/cellColor":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => TableCells.CellColor(Id(), (int)Json.Long(req, "row"), (int)Json.Long(req, "col"),
                        Json.Str(req, "mode", "ByLayer"), Json.Str(req, "kind")));
                case "/api/entityColor":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => TableCells.EntityColor(Id(), Json.Str(req, "mode", "ByLayer")));
                case "/api/invokeRect":
                    {
                        if (method != "POST") throw new InvalidOperationException("POST required");
                        string rectMethod = Json.Str(req, "method");
                        if (rectMethod != "ExtendCellGroup" && rectMethod != "Regroup")
                            throw new InvalidOperationException("Only ExtendCellGroup and Regroup are exposed");
                        return Undoable(() => TableCells.InvokeRect(Id(), rectMethod, (int)Json.Long(req, "row"), (int)Json.Long(req, "col")));
                    }
                case "/api/rowDelete":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    if (!Json.Has(req, "start")) throw new InvalidOperationException("start required");
                    return Undoable(() => TableCells.DeleteRows(Id(), (int)Json.Long(req, "count", 1), (int)Json.Long(req, "start")));
                case "/api/regen":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => TableCells.Regen(Id()));
                case "/api/zoomExtents":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return _ui.Invoke(() => ObjectEditor.ZoomExtents());
                case "/api/objectErase":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => ObjectEditor.Erase(Id()));
                case "/api/saveDrawing":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return _ui.Invoke(() => TableCells.SaveDrawing(Json.Str(req, "path")));
                case "/api/documentList":
                    return _ui.Invoke(() => DocumentOps.List());
                case "/api/documentClose":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return _ui.Invoke(() => DocumentOps.Close(req));
                case "/api/copyObjects":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => DocumentOps.Copy(req));
                case "/api/tableCreate":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => SpdsAuthoring.TableCreate(req));
                case "/api/tableCellsSet":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => SpdsAuthoring.TableCellsSet(req));
                case "/api/formatCreate":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => SpdsAuthoring.FormatCreate(req));
                case "/api/formatFieldsSet":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => SpdsAuthoring.FormatFieldsSet(req));
                case "/api/formatNames":
                    return _ui.Invoke(() => SpdsAuthoring.FormatNames());
                // --- универсальные блоки с атрибутами/полями ---
                case "/api/blockCreate":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => BlocksFields.Create(req));
                case "/api/blockInsert":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => BlocksFields.Insert(req));
                case "/api/blockSetAttributes":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => BlocksFields.SetAttributes(req));
                case "/api/blockInspect":
                    return _ui.Invoke(() => BlocksFields.Inspect(req));
                // --- маркеры: формулы AutoCalc + FeedBack + Info ---
                case "/api/getMarkerLogic":
                    return _ui.Invoke(() => MarkerLogicReader.ReadMarkerLogic(Id()));
                case "/api/getMarkersLogic":
                    return _ui.Invoke(() => MarkerLogicReader.ReadMarkersLogic(Ids()));
                case "/api/parseFormula":
                    {
                        string raw = Json.Str(req, "formula") ?? Json.Str(req, "raw") ?? "";
                        string attr = Json.Str(req, "attr");
                        return MarkerLogicReader.ParseFormula(raw, attr);
                    }
                // шаблон из БД элементов (MCSUID), без вставки в чертёж
                case "/api/probeMarkerTemplate":
                    return _ui.Invoke(() => MarkerTemplateProbe.ProbeFromBase(Json.Long(req, "mcsuid")));
                // сырые формулы: Deserialize Documents.Marker (body.stream = Text из PG)
                case "/api/probeMarkerStream":
                    {
                        string stream = Json.Str(req, "stream") ?? Json.Str(req, "text") ?? "";
                        return _ui.Invoke(() => MarkerTemplateProbe.ProbeFromSerializedMarker(stream));
                    }
                case "/api/explainRawFormulas":
                    return _ui.Invoke(() => MarkerTemplateProbe.ExplainRawVsEval(Id()));
                case "/api/serializeMarker":
                    return _ui.Invoke(() => MarkerTemplateProbe.SerializeLive(Id()));
                case "/api/harvestFormulas":
                    return _ui.Invoke(() => MarkerTemplateProbe.HarvestLive(Id()));
                // вставить свежий шаблон из БД (временно), снять формулы, удалить
                case "/api/probeFreshMarker":
                    return _ui.Invoke(() => MarkerTemplateProbe.ProbeFreshInsert(Json.Long(req, "mcsuid")));
                case "/api/dumpAll":
                    return DumpAll(Json.Long(req, "limit", 0), Json.Bool(req, "props", false));
                // --- угловая спецификация материалов: патч/новый экземпляр ---
                case "/api/cornerSpecFix":
                    return _ui.Invoke(() =>
                    {
                        bool byCode = Json.Bool(req, "byCodeMat", true);
                        long id = Json.Long(req, "id");
                        return id != 0
                            ? CornerSpecFixer.FixExisting(id, byCode)
                            : CornerSpecFixer.FixByName(byCode);
                    });
                // проба нативной СВП: объекты из БД СПДС и сетевая модель McConnection
                case "/api/svpNative":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return Undoable(() => SvpNativeProbe.Run(req));
                case "/api/cornerSpecNew":
                    return _ui.Invoke(() => CornerSpecFixer.CreateNew(
                        Json.Bool(req, "byCodeMat", true),
                        Json.Has(req, "x") ? (double?)Json.Dbl(req, "x") : null,
                        Json.Has(req, "y") ? (double?)Json.Dbl(req, "y") : null,
                        Json.Long(req, "mcsuid", 0)));
                case "/api/cornerIndexPoc":
                    return _ui.Invoke(() => CornerSpecFixer.PatchCalloutIndex(Json.Long(req, "id")));
                case "/api/cornerIndexSave":
                    return _ui.Invoke(() => CornerSpecFixer.SaveAsTemplate(Json.Long(req, "id"), Json.Str(req, "name")));
                case "/api/cornerTableProbe":
                    return _ui.Invoke(() => CornerSpecFixer.ProbeTable(Json.Long(req, "id")));
                case "/api/parametricTypeProbe":
                    return _ui.Invoke(() => ObjectEditor.ProbeType());
                case "/api/tableFilterProbe":
                    return _ui.Invoke(() => ObjectEditor.TableFilter(
                        Json.Long(req, "id"), (int)Json.Long(req, "maxRows", 3)));
                case "/api/objectClassInfo":
                    return _ui.Invoke(() => FilterEditor.ClassInfo(Json.Long(req, "id")));
                case "/api/filterProbe":
                    return _ui.Invoke(() => FilterEditor.Probe(
                        Json.Long(req, "id"), (int)Json.Long(req, "row", 0), (int)Json.Long(req, "maxObjects", 10)));
                case "/api/filterSetClass":
                    return _ui.Invoke(() => FilterEditor.SetClass(
                        Json.Long(req, "id"), (int)Json.Long(req, "row", 0), Json.Long(req, "sampleId")));
                case "/api/filterSetArea":
                    return _ui.Invoke(() => FilterEditor.SetArea(
                        Json.Long(req, "id"), (int)Json.Long(req, "row", 0), Json.Str(req, "area", "Box")));
                case "/api/filterAutoFrom":
                    return _ui.Invoke(() => FilterEditor.AutoFrom(
                        Json.Long(req, "id"), (int)Json.Long(req, "row", 0), Json.Long(req, "sampleId"), Json.Bool(req, "addPreset", false)));
                case "/api/filterPreset":
                    return _ui.Invoke(() => FilterEditor.Preset(
                        Json.Long(req, "id"), (int)Json.Long(req, "row", 0), Json.Long(req, "objectId", 0)));
                case "/api/tableRecalc":
                    return _ui.Invoke(() => FilterEditor.Recalc(Json.Long(req, "id")));
                case "/api/filterUpdate":
                    return _ui.Invoke(() => FilterEditor.Update(
                        Json.Long(req, "id"), (int)Json.Long(req, "row", 0),
                        Json.Str(req, "area"), Json.Long(req, "sampleId"), Json.Long(req, "presetAdd")));
                case "/api/typeProbe":
                    return _ui.Invoke(() => FilterEditor.TypeProbe(Json.Long(req, "id"), Json.Bool(req, "nonPublic", false)));
                case "/api/tableSetQuery":
                    return _ui.Invoke(() => FilterEditor.SetQuery(Json.Long(req, "id"), Json.Str(req, "query", "")));
                case "/api/tableNew":
                    return _ui.Invoke(() => NewTable.Create(
                        (int)Json.Long(req, "rows", 10), (int)Json.Long(req, "cols", 6),
                        Json.Dbl(req, "x"), Json.Dbl(req, "y")));
                case "/api/filterPrepare":
                    return _ui.Invoke(() => FilterEditor.Prepare(
                        Json.Long(req, "id"), (int)Json.Long(req, "row", 0)));
                case "/api/tableRows":
                    return _ui.Invoke(() => FilterEditor.TableRows(
                        Json.Long(req, "id"), (int)Json.Long(req, "max", 30)));
                case "/api/openDrawing":
                    return _ui.Invoke(() => DocumentOps.OpenDrawing(Json.Str(req, "path")));
                case "/api/specBuild":
                    return _ui.Invoke(() => SpecBuilder.Build(Json.Long(req, "id")));
                case "/api/specWatch":
                    return _ui.Invoke(() => Json.Bool(req, "on", true)
                        ? SpecWatch.Start(Json.Long(req, "id"), (int)Json.Long(req, "intervalMs", 1200))
                        : SpecWatch.Stop());
                case "/api/specWatchStatus":
                    return _ui.Invoke(() => SpecWatch.Status());
                case "/api/cornerMatRenumber":
                    return _ui.Invoke(() => CornerMatRenumber.RenumberAll(Json.Bool(req, "dryRun", false)));
                case "/api/cornerSpecHeal":
                    // Полный цикл: перенумерация индексов на маркерах → патч колонок таблицы.
                    return _ui.Invoke(() =>
                    {
                        bool dry = Json.Bool(req, "dryRun", false);
                        bool byCode = Json.Bool(req, "byCodeMat", true);
                        var ren = CornerMatRenumber.RenumberAll(dry);
                        object fix = null;
                        if (!dry)
                            fix = CornerSpecFixer.FixByName(byCode);
                        return new Dictionary<string, object>
                        {
                            ["ok"] = true,
                            ["renumber"] = ren,
                            ["tableFix"] = fix,
                        };
                    });
                // --- сброс кэша БД элементов (после SQL MainForm) — агент дергает HTTP ---
                case "/api/spdsDbReselect":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return _ui.Invoke(() => SpdsDbCommands.Reselect(Json.Str(req, "db")));
                case "/api/spdsDbBounce":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return _ui.Invoke(() => SpdsDbCommands.Bounce(Json.Str(req, "db"), Json.Str(req, "alt")));
                case "/api/spdsDbImportMcdi":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return _ui.Invoke(() => SpdsMcdiCommands.Import(req));
                case "/api/spdsDbExportMcdi":
                    if (method != "POST") throw new InvalidOperationException("POST required");
                    return _ui.Invoke(() => SpdsMcdiCommands.Export(req));
                default:
                    throw new InvalidOperationException("Неизвестный путь: " + path);
            }
        }

        /// <summary>Список хэндлов из "ids" (массив чисел/строк) или "idsCsv" ("450585,450590").</summary>
        private static List<long> ParseIdList(Dictionary<string, object> req)
        {
            var result = new List<long>();
            if (req == null) return result;
            if (req.TryGetValue("ids", out var raw) && raw != null)
            {
                if (raw is System.Collections.IEnumerable en && !(raw is string))
                {
                    foreach (var it in en)
                        if (it != null && long.TryParse(Convert.ToString(it), out long v)) result.Add(v);
                }
                else if (long.TryParse(Convert.ToString(raw), out long one)) result.Add(one);
            }
            if (result.Count == 0 && req.TryGetValue("idsCsv", out var csv) && csv != null)
            {
                foreach (string part in Convert.ToString(csv).Split(new[] { ',', ';', ' ' }, StringSplitOptions.RemoveEmptyEntries))
                    if (long.TryParse(part, out long v)) result.Add(v);
            }
            return result;
        }

        /// <summary>Список индексов строк из "rows" (массив) или "rowsCsv".</summary>
        private static List<int> ParseRowList(Dictionary<string, object> req)
        {
            var result = new List<int>();
            if (req == null) return result;
            if (req.TryGetValue("rows", out var raw) && raw != null)
            {
                if (raw is System.Collections.IEnumerable en && !(raw is string))
                    foreach (var it in en) { if (it != null && int.TryParse(Convert.ToString(it), out int v)) result.Add(v); }
                else if (int.TryParse(Convert.ToString(raw), out int one)) result.Add(one);
            }
            if (result.Count == 0 && req.TryGetValue("rowsCsv", out var csv) && csv != null)
                foreach (string part in Convert.ToString(csv).Split(new[] { ',', ';', ' ' }, StringSplitOptions.RemoveEmptyEntries))
                    if (int.TryParse(part, out int v)) result.Add(v);
            return result;
        }

        private object DumpAll(long limit, bool props)
        {
            // перечисление + полный разбор каждого объекта (bulk реверс-инжиниринг)
            return _ui.Invoke(() =>
            {
                var found = ObjectReader.FindObjects(null, null);
                var objs = (List<object>)found["objects"];
                var outp = new List<object>();
                int n = 0;
                foreach (var o in objs)
                {
                    if (limit > 0 && n >= limit) break;
                    var d = (Dictionary<string, object>)o;
                    long h = Convert.ToInt64(d["id"]);
                    try { outp.Add(ObjectReader.GetObject(h, props)); } catch { outp.Add(d); }
                    n++;
                }
                return new Dictionary<string, object> { ["count"] = outp.Count, ["objects"] = outp };
            });
        }

        // ------- HTTP I/O --------------------------------------------------------
        private static (string method, string path, string body) ReadRequest(NetworkStream stream)
        {
            var header = new StringBuilder();
            int prev = -1, prev2 = -1, prev3 = -1;
            int b;
            // читаем до конца заголовков (\r\n\r\n)
            while ((b = stream.ReadByte()) != -1)
            {
                header.Append((char)b);
                if (prev3 == '\r' && prev2 == '\n' && prev == '\r' && b == '\n') break;
                prev3 = prev2; prev2 = prev; prev = b;
                if (header.Length > 65536) break;
            }
            string head = header.ToString();
            if (head.Length == 0) return (null, null, null);
            var lines = head.Split(new[] { "\r\n" }, StringSplitOptions.None);
            var parts = lines[0].Split(' ');
            if (parts.Length < 2) return (null, null, null);
            string method = parts[0];
            string path = parts[1];
            int qi = path.IndexOf('?'); if (qi >= 0) path = path.Substring(0, qi);
            int len = 0;
            foreach (var ln in lines)
                if (ln.StartsWith("Content-Length:", StringComparison.OrdinalIgnoreCase))
                    int.TryParse(ln.Substring(15).Trim(), out len);
            string body = null;
            if (len > 0)
            {
                var buf = new byte[len]; int read = 0;
                while (read < len)
                {
                    int r = stream.Read(buf, read, len - read);
                    if (r <= 0) break; read += r;
                }
                body = Encoding.UTF8.GetString(buf, 0, read);
            }
            return (method, path, body);
        }

        private static void WriteResponse(NetworkStream stream, int code, string json)
        {
            var payload = Encoding.UTF8.GetBytes(json);
            var head = $"HTTP/1.1 {code} OK\r\nContent-Type: application/json; charset=utf-8\r\n" +
                       $"Content-Length: {payload.Length}\r\nConnection: close\r\n\r\n";
            var hb = Encoding.ASCII.GetBytes(head);
            stream.Write(hb, 0, hb.Length);
            stream.Write(payload, 0, payload.Length);
            stream.Flush();
        }
    }
}
