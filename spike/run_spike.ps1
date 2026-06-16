# Measurement spike orchestrator. Run ELEVATED (one UAC approval).
# Installs AMD uProf if needed, then measures idle/load with both LHM and uProf.
# All output lands in spike\results\. Writes results\DONE.txt at the end.

$ErrorActionPreference = "Continue"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$results = Join-Path $here "results"
New-Item -ItemType Directory -Force $results | Out-Null
Start-Transcript -Path (Join-Path $results "spike_log.txt") -Force

$python = "C:\Users\jaehokim\AppData\Local\Programs\Python\Python310\python.exe"
$workload = Join-Path $here "workload.py"
$repeats = 3
$idleSeconds = 20

# ---------- 1. Install uProf if needed ----------
$cliCandidates = @(
    "C:\Program Files\AMD\AMDuProf\bin\AMDuProfCLI.exe",
    "C:\Program Files\AMD uProf\bin\AMDuProfCLI.exe"
)
function Find-UProfCli {
    foreach ($c in $cliCandidates) { if (Test-Path $c) { return $c } }
    $hit = Get-ChildItem "C:\Program Files*" -Recurse -Filter "AMDuProfCLI.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($hit) { return $hit.FullName }
    return $null
}

$cli = Find-UProfCli
if (-not $cli) {
    Write-Output "uProf not found - attempting silent install..."
    $inst = Join-Path $here "AMDuProf-5.3.518.exe"
    $p = Start-Process -FilePath $inst -ArgumentList '/S','/v"/qn"' -PassThru
    if (-not $p.WaitForExit(360000)) {
        Write-Output "Silent install timed out after 6 min; killing and falling back to interactive."
        try { $p.Kill() } catch {}
    }
    $cli = Find-UProfCli
    if (-not $cli) {
        Write-Output "Silent install failed - launching interactive installer. PLEASE CLICK THROUGH THE WIZARD."
        Start-Process -FilePath $inst -Wait
        $cli = Find-UProfCli
    }
}
if ($cli) { Write-Output "uProf CLI: $cli" } else { Write-Output "WARN: uProf unavailable - continuing with LHM only." }

# ---------- 2. LHM measurements ----------
$sampler = Join-Path $here "lhm_sampler.ps1"
for ($i = 1; $i -le $repeats; $i++) {
    Write-Output "LHM idle run $i..."
    & powershell -NoProfile -ExecutionPolicy Bypass -File $sampler -Seconds $idleSeconds -Out (Join-Path $results "lhm_idle_$i.csv")
}
for ($i = 1; $i -le $repeats; $i++) {
    Write-Output "LHM load run $i..."
    & powershell -NoProfile -ExecutionPolicy Bypass -File $sampler -Out (Join-Path $results "lhm_load_$i.csv") -Workload "$python $workload"
}

# ---------- 3. uProf measurements ----------
if ($cli) {
    for ($i = 1; $i -le $repeats; $i++) {
        Write-Output "uProf idle run $i..."
        & $cli timechart --event power --interval 100 --duration $idleSeconds -o (Join-Path $results "uprof_idle_$i")
    }
    for ($i = 1; $i -le $repeats; $i++) {
        Write-Output "uProf load run $i..."
        & $cli timechart --event power --interval 100 -o (Join-Path $results "uprof_load_$i") $python $workload
    }
}

Stop-Transcript
"done $(Get-Date -Format o)" | Out-File (Join-Path $results "DONE.txt") -Encoding utf8
