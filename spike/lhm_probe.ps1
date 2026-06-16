# Quick probe: does LHM load and which power sensors are visible?
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Add-Type -Path (Join-Path $here "lhm\LibreHardwareMonitorLib.dll")
$pc = New-Object LibreHardwareMonitor.Hardware.Computer
$pc.IsCpuEnabled = $true
$pc.Open()
$cpu = $pc.Hardware | Where-Object { $_.HardwareType -eq [LibreHardwareMonitor.Hardware.HardwareType]::Cpu } | Select-Object -First 1
if ($cpu) {
    $cpu.Update()
    Write-Output ("CPU: " + $cpu.Name)
    $ps = $cpu.Sensors | Where-Object { $_.SensorType -eq [LibreHardwareMonitor.Hardware.SensorType]::Power }
    if ($ps) { $ps | ForEach-Object { Write-Output ("PowerSensor: " + $_.Name + " = " + $_.Value) } }
    else { Write-Output "No power sensors visible" }
} else {
    Write-Output "No CPU hardware visible (expected without admin)"
}
$pc.Close()
