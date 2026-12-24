param(
    [Parameter(Mandatory=$true)][string]$Baseline,
    [Parameter(Mandatory=$true)][string]$Candidate,
    [Parameter(Mandatory=$true)][string]$Results
)
$ErrorActionPreference = 'Stop'
if (-not [Environment]::Is64BitProcess) { throw 'Use an x64 Developer PowerShell' }
if ((Get-ChildItem 'p2/01-Originale/*.pdf').Count -ne 10) { throw 'Expected ten local PDFs' }
$dir = (New-Item -ItemType Directory -Path $Results).FullName
$previous = @($env:PYTHONPATH,$env:PLANCHECK_P48_PROBE,$env:QT_QPA_PLATFORM)
function Invoke-CheckedPython {
    & python @args
    if ($LASTEXITCODE -ne 0) { throw "Python failed with $LASTEXITCODE" }
}
try {
    $env:QT_QPA_PLATFORM = 'windows'
    Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, TotalVisibleMemorySize | Out-File "$dir/system.txt"
    Get-CimInstance Win32_Processor | Select-Object Name, NumberOfLogicalProcessors | Out-File "$dir/system.txt" -Append
    Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion | Out-File "$dir/system.txt" -Append
    foreach ($item in @(@('old',$Baseline),@('new',$Candidate))) {
        $key = $item[0]
        $root = (Resolve-Path $item[1]).Path
        $env:PYTHONPATH = "$root/src"
        $lab = (New-Item -ItemType Directory -Path "$dir/$key").FullName
        $env:PLANCHECK_P48_PROBE = "$lab/probe.dll"
        Invoke-CheckedPython "$root/tools/performance/p49/build.py" "$lab/probe.dll"
        Invoke-CheckedPython -c 'from plancheck.preview_native import library; assert library().pc_revision() == 49'
        Push-Location $root
        try { Invoke-CheckedPython -m pytest -q } finally { Pop-Location }
        Invoke-CheckedPython "$PSScriptRoot/windows.py" "$lab/gui"
        Push-Location $lab
        try { Invoke-CheckedPython "$root/tools/performance/p48/summary.py" } finally { Pop-Location }
        Push-Location $lab
        try { Invoke-CheckedPython "$PSScriptRoot/statistics_gui.py" } finally { Pop-Location }
    }
} finally {
    $env:PYTHONPATH,$env:PLANCHECK_P48_PROBE,$env:QT_QPA_PLATFORM = $previous
}
