# Probe McUMarker logic via PRPR_APISTART_NC HTTP API
# Usage:
#   .\probe_marker_logic.ps1
#   .\probe_marker_logic.ps1 -Id 1400
#   .\probe_marker_logic.ps1 -Port 8734 -Out marker1400_logic.json
param(
    [long]$Id = 0,
    [int]$Port = 8734,
    [string]$Out = ""
)
$base = "http://127.0.0.1:$Port"
function Call($path, $body) {
    Invoke-RestMethod -Method POST -Uri "$base$path" -ContentType "application/json; charset=utf-8" -Body ($body | ConvertTo-Json -Compress)
}

$ping = Call "/api/ping" @{}
if (-not $ping.ok -and $ping -ne "pong" -and $ping.value -ne "pong") {
    Write-Error "API not up at $base (NETLOAD PRPR_APISTART_NC.dll after rebuild)"
    exit 1
}

if ($Id -le 0) {
    $found = Call "/api/findObjects" @{ kind = "marker" }
    $objs = $found.value.objects
    if (-not $objs -or $objs.Count -eq 0) { Write-Error "No markers on sheet"; exit 1 }
    $Id = [long]$objs[0].id
    Write-Host "Using first marker id=$Id ($($objs[0].className))"
}

$logic = Call "/api/getMarkerLogic" @{ id = $Id }
if ($logic.ok -eq $false) { Write-Error $logic.error; exit 1 }
$v = if ($logic.value) { $logic.value } else { $logic }

Write-Host "=== $($v.name) / $($v.markerType) ==="
Write-Host "fields=$($v.fields.Count) formulas=$($v.formulaCount) feedback=$(@($v.feedbackLinks).Count) related=$(@($v.related).Count) connected=$(@($v.connected).Count)"
if ($v.summary) { $v.summary | Format-List }

Write-Host "`n--- formulas ---"
foreach ($f in $v.formulas) {
    $refs = if ($f.refs -is [System.Array]) { $f.refs -join ", " } else { $f.refs }
    Write-Host ("[{0}] pattern={1} src-attr refs=[{2}]" -f $f.attr, $f.pattern, $refs)
    $raw = [string]$f.raw
    if ($raw.Length -gt 180) { $raw = $raw.Substring(0, 180) + "…" }
    Write-Host ("  {0}" -f $raw)
}

Write-Host "`n--- feedback ---"
foreach ($l in @($v.feedbackLinks)) {
    Write-Host ("  {0} <- {1}.{2} (feedType={3})" -f $l.dest, $l.sourceId, $l.sourceProp, $l.feedType)
}

Write-Host "`n--- related ---"
foreach ($r in @($v.related)) {
    Write-Host ("  #{0} {1} {2}" -f $r.id, $r.kind, $r.name)
    foreach ($ln in @($r.links)) {
        Write-Host ("     {0} <- .{1} feed={2}" -f $ln.dest, $ln.sourceProp, $ln.feedType)
    }
}

# demo offline parser
$demo = Call "/api/parseFormula" @{
    formula = "{ ceil( iff ( CalculateMat1 == 1; (TraceTotalQt / MountStep) * MaterialQt1_Place; iff ( CalculateMat1 == 2; MaterialQt1_Place;  iff (CalculateMat1 == 3; (TraceTotalQt / TraceSegmentLenght) * MaterialQt1_Place) ; MaterialQt1_Place) ) )}"
    attr = "MaterialQt1"
}
Write-Host "`n--- parseFormula demo ---"
$parsed = if ($null -ne $demo.value) { $demo.value } else { $demo }
$parsed | Format-List pattern, functions, refs, calculateModes

if ($Out) {
    $v | ConvertTo-Json -Depth 8 | Out-File -Encoding utf8 $Out
    Write-Host "`nWrote $Out"
}
