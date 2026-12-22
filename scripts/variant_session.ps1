# One measurement session for a Trojan position variant (or the golden design) on the PYNQ-Z2.
#   powershell -ExecutionPolicy Bypass -File scripts\variant_session.ps1 -Variant B
# Programs bd_pynqz2_v2_<variant> (A = bd_pynqz2_v2) with the interactive firmware, starts the dashboard
# for that variant, waits for calibration, then: idle 25 s, and for T1..T4 forced: 10 s on, disarm + re-learn.
# The run folder (data/hardware/runs/<time>_board) keeps raw.log and scores.csv for python/variant_compare.py.
param([string]$Variant = 'A')
$root = Split-Path $PSScriptRoot
$dir = @{A='bd_pynqz2_v2'; B='bd_pynqz2_v2_posB'; C='bd_pynqz2_v2_posC'; golden='bd_pynqz2_v2_golden'}[$Variant]
$bit = Join-Path $root "$dir\ht.runs\impl_1\system_wrapper.bit"
$elf = Join-Path $root 'vitis\ws\collect\build\collect_interactive.elf'
Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python' -and $_.CommandLine -match 'board_dashboard' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Start-Sleep 2
$log = Join-Path $env:TEMP "variant_$Variant.txt"
Start-Process python -ArgumentList @('board_dashboard.py','--port','COM6','--board','pynqz2_1','--auto-start','--interactive','--variant',$Variant,'--no-browser') -WorkingDirectory (Join-Path $root 'python') -RedirectStandardOutput $log -RedirectStandardError "$log.err" -WindowStyle Hidden
Start-Sleep 4
& D:\Xilinx_Vivado\2025.2\Vivado\bin\xsdb.bat (Join-Path $root 'scripts\run_interactive.tcl') $bit $elf | Select-Object -Last 1
function S { (Invoke-WebRequest http://127.0.0.1:47654/api/state -UseBasicParsing).Content | ConvertFrom-Json }
function C($c) { (Invoke-WebRequest -Uri http://127.0.0.1:47654/api/cmd -Method Post -Body (@{cmd=$c}|ConvertTo-Json) -UseBasicParsing).Content | Out-Null }
$t0 = Get-Date
do { Start-Sleep 5; $j = S } until (($j.cal_done -and $j.info -match 'streaming') -or ((Get-Date)-$t0).TotalSeconds -gt 240)
"variant $Variant ready: link=$($j.link) cal=$($j.cal_done)"
if (-not $j.cal_done) { 'ABORT: no calibration'; exit 1 }
Start-Sleep 25
foreach ($t in 'F1','F2','F3','F4') {
  $want = 1 -shl ([int]$t.Substring(1) - 1)
  for ($k = 0; $k -lt 4; $k++) { C $t; Start-Sleep 3; if ($Variant -eq 'golden' -or (S).mask -eq $want) { break } }
  Start-Sleep 7
  $j = S; "{0}: mask={1} armed={2} payload={3} alarm={4} likely='{5}' fifo='{6}'" -f $t,$j.mask,$j.armed,$j.payload,$j.alarm,$j.likely,$j.data_alarm
  C 'RECAL'; Start-Sleep 5; do { Start-Sleep 2; $j = S } until ($j.cal_done); Start-Sleep 12
}
(Invoke-WebRequest -Uri http://127.0.0.1:47654/api/save -Method Post -Body '{}' -UseBasicParsing).Content
$run = (Get-ChildItem (Join-Path $root 'data\hardware\runs') -Directory -Filter '*_board' | Sort-Object Name | Select-Object -Last 1).Name
"RUN $Variant $run"





