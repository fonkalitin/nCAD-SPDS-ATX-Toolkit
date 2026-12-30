"""MCP adapter for the native nanoCAD host API. No arbitrary URLs or routes."""
import json
import os
import sys
from urllib.parse import urlparse
from urllib.request import Request, build_opener, ProxyHandler

# r = read, w = modifies drawing/host state, t = temporary native insertion.
# Field suffixes: i integer, n number, s string, b boolean, a integer array,
# v JSON value. ! marks a required field. Defaults remain owned by the host.
CATALOG = '''
agentHighlight w ids:a id:i kind:s classNameContains:s
agentHighlightRelease w
agentHighlightClear w
reviewOverlaySync w ids:a! document:s!
reviewOverlayFocus w ids:a! document:s!
reviewOverlayClear w
ping r
nativeRuntime r
nativeLineCheck r mcsuid:i!
nativeSdkContracts r
nativeFormAuthoringTypes r
nativeObjectAuthoringCommands r
nativeLineCleanup w
nativeLineCreate w x:n! y:n! mcsuid:i!
debug r
getState r
findObjects r classNameContains:s kind:s
findObjectsAll r classNameContains:s wholeDocument:b
getObject r id:i! props:b
getProperties r id:i!
getParams r id:i!
getBounds r id:i!
getConnected r id:i!
getGroup r id:i!
getTable r id:i!
getGeometry r id:i!
entityKind r id:i! maxVertices:i
zoomExtents w
tableCreate w documentPath:s! x:n! y:n! columns:v! rows:v! cells:v! merges:v textHeight:n textStyle:s textScale:n columnAlign:v verticalAlign:s wrap:b cellStyle:v borders:v rowBorders:v layer:s title:s
tableCellsSet w documentPath:s! id:i! cells:v!
formatCreate w documentPath:s! x:n! y:n! format:s! horizontal:b multiplicity:i standard:s first:b autonum:b name:s sheet:i sheetCount:i textStyle:s layer:s fields:v template:s donorPath:s
formatFieldsSet w documentPath:s! id:i! x:n y:n name:s sheet:i sheetCount:i layer:s first:b fields:v
formatNames r
blockCreate w documentPath:s! name:s! entities:v attributes:v fields:v baseX:n baseY:n textStyle:s createLayers:b
blockInsert w documentPath:s! name:s! x:n! y:n! scale:n rotation:n layer:s attributes:v
blockSetAttributes w documentPath:s! id:i! attributes:v
blockInspect r id:i name:s
svpNative w step:s! document:s type:s id:i signatures:b mcsuid:i x:n y:n placeFlags:i data:s keepGroup:b points:v start:i end:i placer:b trace:i connector:i row:i max:i ids:a area:s source:i name:s cells:v confirmDatabase:b
getMarkerLogic r id:i!
getMarkersLogic r ids:a id:i kind:s classNameContains:s
parseFormula r formula:s raw:s attr:s
probeMarkerTemplate r mcsuid:i!
probeMarkerStream r stream:s text:s
explainRawFormulas r id:i!
serializeMarker r id:i!
harvestFormulas r id:i!
probeFreshMarker t mcsuid:i!
dumpAll r limit:i props:b
cornerSpecFix w id:i byCodeMat:b
cornerSpecNew w byCodeMat:b x:n y:n mcsuid:i
cornerIndexPoc w id:i!
cornerIndexSave w id:i! name:s!
cornerTableProbe r id:i!
paramSet w id:i! name:s! value:v! updateRelated:b
objectMove w id:i! x:n! y:n!
objectErase w id:i!
parametricTypeProbe r
tableFilterProbe r id:i! maxRows:i
objectClassInfo r id:i!
filterProbe r id:i! row:i maxObjects:i
filterSetClass w id:i! row:i sampleId:i!
filterSetArea w id:i! row:i area:s!
filterAutoFrom w id:i! row:i sampleId:i! addPreset:b
filterPreset w id:i! row:i objectId:i
tableRecalc w id:i!
filterUpdate w id:i! row:i area:s sampleId:i presetAdd:i
typeProbe r id:i! nonPublic:b
tableSetQuery w id:i! query:s!
tableNew w rows:i cols:i x:n y:n
filterObjects r id:i! row:i max:i
filterPrepare w id:i! row:i
tableRows r id:i! max:i
cellValue r id:i! row:i! col:i!
cellFormulaSet w id:i! row:i! col:i! formula:s!
rowHeights r id:i! max:i
rowDelete w id:i! count:i start:i
regen w id:i!
invoke w id:i! method:s! a:s b:s c:s d:s
saveDrawing w path:s
openDrawing w path:s!
documentList r
documentClose w path:s! save:b discard:b
copyObjects w sourcePath:s! targetPath:s! ids:a! dx:n dy:n
invokeRect w id:i! method:s! row:i! col:i!
groupProbe r id:i! row:i
cellAlign w id:i! row:i! col:i! h:s
cellBorder w id:i! row:i! col:i! side:s weight:i
rowBorder w id:i! row:i! side:s weight:i
rowHeightSet w id:i! row:i! h:n!
cellPalette r id:i!
cellColor w id:i! row:i! col:i! mode:s kind:s
entityColor w id:i! mode:s
specBuild w id:i!
specWatch w on:b id:i intervalMs:i
specWatchStatus r
reportPreset w id:i! ids:a idsCsv:s
reportRebuild w id:i!
reportTypeFilter w id:i! ids:a idsCsv:s area:s
reportPresetRows w id:i! rows:a rowsCsv:s ids:a idsCsv:s
filterDump r id:i!
cornerMatRenumber w dryRun:b
cornerSpecHeal w dryRun:b byCodeMat:b
spdsDbReselect w db:s
spdsDbBounce w db:s alt:s
spdsDbImportMcdi w path:s! folder:s createFolder:b confirmDatabase:b!
spdsDbExportMcdi w mcsuid:i! path:s! overwrite:b
'''
TYPES = {'i': {'type': 'integer'}, 'n': {'type': 'number'}, 's': {'type': 'string'},
         'b': {'type': 'boolean'}, 'a': {'type': 'array', 'items': {'type': 'integer'}}, 'v': {}}


def catalog():
    result = {}
    for line in CATALOG.strip().splitlines():
        name, mode, *fields = line.split()
        props, required = {}, []
        for field in fields:
            key, typ = field.rstrip('!').split(':')
            props[key] = TYPES[typ]
            if field.endswith('!'):
                required.append(key)
        if mode != 'r':
            props['confirm'] = {'type': 'boolean', 'const': True}
            required.append('confirm')
        schema = {'type': 'object', 'properties': props, 'additionalProperties': False}
        if required:
            schema['required'] = required
        effect = {'r': 'Чтение', 'w': 'Изменяет чертёж или состояние nanoCAD',
                  't': 'Временно вставляет объект для исследования'}[mode]
        result[name] = (mode, {'name': name, 'description': f'{effect}. Нативная операция {name}.',
                               'inputSchema': schema, 'annotations': {'readOnlyHint': mode == 'r'}})
    return result


TOOLS = catalog()
OPENER = build_opener(ProxyHandler({}))


def validate(schema, args):
    if not isinstance(args, dict):
        raise ValueError('Ожидается объект аргументов')
    props = schema['properties']
    if set(args) - set(props) or set(schema.get('required', [])) - set(args):
        raise ValueError('Неизвестные или отсутствующие аргументы')
    for key, value in args.items():
        spec = props[key]
        typ = spec.get('type')
        valid = {'integer': type(value) is int, 'number': type(value) in (int, float),
                 'string': isinstance(value, str), 'boolean': type(value) is bool,
                 'array': isinstance(value, list) and all(type(x) is int for x in value)}
        if typ and not valid[typ] or 'const' in spec and value != spec['const']:
            raise ValueError(f'Некорректный аргумент {key}')


def post(name, args):
    base = os.environ.get('NANOCAD_API_BASE', 'http://127.0.0.1:8734/api').rstrip('/')
    url = urlparse(base)
    if url.scheme != 'http' or url.hostname not in ('127.0.0.1', 'localhost', '::1') or url.query or url.fragment:
        raise ValueError('Разрешён только локальный HTTP API')
    req = Request(base + '/' + name, json.dumps(args, ensure_ascii=False).encode('utf-8'),
                  {'Content-Type': 'application/json'}, method='POST')
    with OPENER.open(req, timeout=180) as response:
        return json.load(response)


def dispatch(message):
    if 'id' not in message:
        return None
    result = {'jsonrpc': '2.0', 'id': message['id']}
    method, params = message.get('method'), message.get('params') or {}
    if method == 'initialize':
        result['result'] = {'protocolVersion': params.get('protocolVersion', '2024-11-05'),
                            'capabilities': {'tools': {}}, 'serverInfo': {'name': 'nanocad-host', 'version': '1.0'}}
    elif method == 'ping':
        result['result'] = {}
    elif method == 'tools/list':
        result['result'] = {'tools': [tool for _, tool in TOOLS.values()]}
    elif method == 'tools/call':
        try:
            name = params['name']
            mode, tool = TOOLS[name]
            args = params.get('arguments') or {}
            validate(tool['inputSchema'], args)
            payload = {k: v for k, v in args.items() if k != 'confirm'}
            data = post(name, payload)
            value = data.get('value')
            failed = not data.get('ok', False) or isinstance(value, dict) and value.get('ok') is False
            result['result'] = {'isError': failed, 'content': [{'type': 'text',
                'text': json.dumps({'writeAttempted': mode != 'r', 'apiResult': data}, ensure_ascii=False)}]}
        except Exception as exc:
            result['result'] = {'isError': True, 'content': [{'type': 'text', 'text': str(exc) +
                '. Проверить состояние nanoCAD перед повтором записи.'}]}
    else:
        result['error'] = {'code': -32601, 'message': 'Method not found'}
    return result


if __name__ == '__main__':
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    for line in sys.stdin:
        try:
            response = dispatch(json.loads(line))
            if response is not None:
                print(json.dumps(response, ensure_ascii=False), flush=True)
        except Exception as exc:
            print(json.dumps({'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': str(exc)}}), flush=True)
