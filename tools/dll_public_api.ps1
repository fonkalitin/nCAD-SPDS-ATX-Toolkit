param([string]$Path, [string]$TypeFilter = ".", [switch]$Members)
Add-Type -AssemblyName System.Reflection.Metadata
$fs = [IO.File]::OpenRead($Path)
$pe = [System.Reflection.PortableExecutable.PEReader]::new($fs)
$md = [System.Reflection.Metadata.PEReaderExtensions]::GetMetadataReader($pe)
foreach ($h in $md.TypeDefinitions) {
    $t = $md.GetTypeDefinition($h)
    $vis = [int]($t.Attributes -band [Reflection.TypeAttributes]::VisibilityMask)
    if ($vis -ne 1) { continue }
    $name = $md.GetString($t.Namespace) + "." + $md.GetString($t.Name)
    if ($name -notmatch $TypeFilter) { continue }
    $base = ""
    if (-not $t.BaseType.IsNil -and $t.BaseType.Kind -eq "TypeReference") {
        $r = $md.GetTypeReference([System.Reflection.Metadata.TypeReferenceHandle]$t.BaseType)
        $base = $md.GetString($r.Namespace) + "." + $md.GetString($r.Name)
    } elseif (-not $t.BaseType.IsNil -and $t.BaseType.Kind -eq "TypeDefinition") {
        $r = $md.GetTypeDefinition([System.Reflection.Metadata.TypeDefinitionHandle]$t.BaseType)
        $base = $md.GetString($r.Namespace) + "." + $md.GetString($r.Name)
    }
    "$name : $base"
    if ($Members) {
        foreach ($mh in $t.GetMethods()) {
            $m = $md.GetMethodDefinition($mh)
            if (([int]$m.Attributes -band 7) -ne 6) { continue }
            $static = if ($m.Attributes -band [Reflection.MethodAttributes]::Static) { "static " } else { "" }
            $pars = @($m.GetParameters() | ForEach-Object { $md.GetString($md.GetParameter($_).Name) }) -join ", "
            "    $static$($md.GetString($m.Name))($pars)"
        }
    }
}
$pe.Dispose(); $fs.Dispose()
