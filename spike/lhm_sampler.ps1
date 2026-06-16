# Samples all CPU power sensors via LibreHardwareMonitorLib to CSV.
# Must run elevated (MSR access needs the Ring0 driver).
# Usage: lhm_sampler.ps1 -Seconds 20 -Out idle1.csv [-Workload "python workload.py"]
param(
    [int]$Seconds = 20,
    [Parameter(Mandatory)][string]$Out,
    [string]$Workload = ""
)

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Add-Type -Path (Join-Path $here "lhm\LibreHardwareMonitorLib.dll")

$pc = New-Object LibreHardwareMonitor.Hardware.Computer
$pc.IsCpuEnabled = $true
$pc.Open()

$cpu = $pc.Hardware | Where-Object { $_.HardwareType -eq [LibreHardwareMonitor.Hardware.HardwareType]::Cpu } | Select-Object -First 1
if (-not $cpu) { throw "No CPU hardware found by LHM" }
$cpu.Update()
$powerSensors = $cpu.Sensors | Where-Object { $_.SensorType -eq [LibreHardwareMonitor.Hardware.SensorType]::Power }
if (-not $powerSensors) { throw "No power sensors exposed by LHM on this CPU" }
Write-Output ("Power sensors: " + (($powerSensors | ForEach-Object { $_.Name }) -join ", "))

$proc = $null
if ($Workload -ne "") {
    $parts = $Workload -split " ", 2
    # Argument is quoted defensively; still, keep workload paths space-free.
    $proc = Start-Process -FilePath $parts[0] -ArgumentList ('"' + $parts[1] + '"') -PassThru -NoNewWindow `
        -RedirectStandardOutput (Join-Path $here "workload_out.txt") `
        -RedirectStandardError (Join-Path $here "workload_err.txt")
}

"t_ms,sensor,watts" | Out-File $Out -Encoding utf8
$sw = [Diagnostics.Stopwatch]::StartNew()
$lines = New-Object Collections.Generic.List[string]
while ($true) {
    if ($Workload -ne "") {
        if ($proc.HasExited) { break }
        if ($sw.Elapsed.TotalSeconds -gt 600) { break }  # safety
    } elseif ($sw.Elapsed.TotalSeconds -ge $Seconds) { break }
    $cpu.Update()
    $t = [int]$sw.Elapsed.TotalMilliseconds
    foreach ($s in $powerSensors) {
        if ($null -ne $s.Value) { $lines.Add("$t,$($s.Name),$([math]::Round($s.Value, 3))") }
    }
    Start-Sleep -Milliseconds 100
}
$sw.Stop()
$lines | Out-File $Out -Append -Encoding utf8
$pc.Close()
Write-Output ("Wrote " + $lines.Count + " samples to " + $Out)
