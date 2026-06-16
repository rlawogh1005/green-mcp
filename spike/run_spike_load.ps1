# Load-only rerun of the measurement spike (uProf already installed).
# Workload lives at C:\ga_spike\workload.py - a space-free path, because both
# the previous LHM sampler and uProf broke on the space in "Green Agent".
# Run ELEVATED. Writes results\DONE_LOAD.txt when finished.

$ErrorActionPreference = "Continue"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$results = Join-Path $here "results"
Start-Transcript -Path (Join-Path $results "spike_load_log.txt") -Force

$python = "C:\Users\jaehokim\AppData\Local\Programs\Python\Python310\python.exe"
$workload = "C:\ga_spike\workload.py"
$cli = "C:\Program Files\AMD\AMDuProf\bin\AMDuProfCLI.exe"
$sampler = Join-Path $here "lhm_sampler.ps1"
$repeats = 3

for ($i = 1; $i -le $repeats; $i++) {
    Write-Output "LHM load run $i..."
    & powershell -NoProfile -ExecutionPolicy Bypass -File $sampler -Out (Join-Path $results "lhm_load_$i.csv") -Workload "$python $workload"
    Get-Content (Join-Path $here "workload_out.txt") -ErrorAction SilentlyContinue
    Get-Content (Join-Path $here "workload_err.txt") -ErrorAction SilentlyContinue
}
for ($i = 1; $i -le $repeats; $i++) {
    Write-Output "uProf load run $i..."
    & $cli timechart --event power --interval 100 -o (Join-Path $results "uprof_load_$i") $python $workload
}

Stop-Transcript
"done $(Get-Date -Format o)" | Out-File (Join-Path $results "DONE_LOAD.txt") -Encoding utf8
