param([Parameter(Mandatory=$true)][string]$Results)
$ErrorActionPreference = 'Stop'
$prev = @($env:PYTHONPATH,$env:PLANCHECK_P48_PROBE,$env:QT_QPA_PLATFORM)
try {
    $env:QT_QPA_PLATFORM = 'windows'
    $out = (New-Item -ItemType Directory -Path "$Results/cadlog").FullName
    foreach ($r in 1..10) {
        $plans = @(5,9,7,2,6)
        if ($r -le 5) { $plans += @(1,3,4,8,10) }
        $order = @('old','new')
        if ($r%2 -eq 0) { [array]::Reverse($order) }
        foreach ($v in $order) {
            $root = if ($v -eq 'old') { 'alt' } else { 'neu' }
            $env:PYTHONPATH = (Resolve-Path "$root/src").Path
            $env:PLANCHECK_P48_PROBE = (Resolve-Path "$Results/$v/probe.dll").Path
            if ($v -eq 'new') {
                python "$PSScriptRoot/status.py" | Out-File "$out/status-$r.json" -Encoding ASCII
                if ($LASTEXITCODE) { throw "Probe check failed" }
                python -c 'from plancheck.preview_native import library; lib=library(); assert lib.pc_boxes and lib.pc_roots and lib.pc_fills'
                if ($LASTEXITCODE) { throw 'Candidate DLL missing' }
            }
            python "$PSScriptRoot/../p4101/selection.py" @plans | Out-File "$out/$v-$r" -Encoding ASCII
            if ($LASTEXITCODE -or (Get-Content "$out/$v-$r").Count -ne $plans.Count) { throw 'Incomplete run' }
        }
    }
} finally {
    $env:PYTHONPATH,$env:PLANCHECK_P48_PROBE,$env:QT_QPA_PLATFORM = $prev
}
