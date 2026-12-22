# Fault injection for the gaps closed by tb\tb_gaps.v (added 2026-12-04).
# Plants one fault at a time in a COPY of the RTL and confirms that the gap testbench fails.
# The project sources are never modified.
#   powershell -ExecutionPolicy Bypass -File sim\run_fault_injection_gaps.ps1 [-Vivado <bin dir>]
param([string]$Vivado = 'D:\Xilinx_Vivado\2025.2\Vivado\bin')
$root = Split-Path $PSScriptRoot
$work = Join-Path $env:TEMP 'ht_fault_injection_gaps'
$report = Join-Path $root 'reports\fault_injection_gaps.txt'
New-Item -ItemType Directory -Force (Split-Path $report) | Out-Null

$C = 'trojan_ctrl.v'; $TB = 'trojan_toggle_bank.v'; $BR = 'trojan_bram_hammer.v'
$M = 'monitor_axi_slave.v'; $RS = 'ro_sensor.v'
$GT = 'tb_gaps_trojan'; $GM = 'tb_gaps_monitor'
# name, file, original text, faulty text, top
$faults = @(
 ,@('toggle_intensity2_wrong',    $TB, '(intensity == 2''d2)  ? 8''h0F', '(intensity == 2''d2)  ? 8''h07', $GT)
 ,@('toggle_intensity0_wrong',    $TB, '(intensity == 2''d0)  ? 8''h01', '(intensity == 2''d0)  ? 8''h03', $GT)
 ,@('bram_intensity_wrong',       $BR, '(2''d3 - intensity)', '(2''d2 - intensity)', $GT)
 ,@('limit_min_clamp_removed',    $C,  '(lim_raw < LIMIT_LOG2_MIN)', '(1''b0)', $GT)
 ,@('limit_default_ignored',      $C,  '(lim_raw == 5''d0)', '(1''b0)', $GT)
 ,@('t2_bit_clamp_removed',       $C,  '(bit_raw < T2_BIT_LOG2_MIN)', '(1''b0)', $GT)
 ,@('events_wrap',                $C,  'evt_sum[16] ? 16''hFFFF : evt_sum[15:0]', 'evt_sum[15:0]', $GT)
 ,@('activations_wrap',           $C,  'act_sum[16] ? 16''hFFFF : act_sum[15:0]', 'act_sum[15:0]', $GT)
 ,@('mon_bvalid_drops_early',     $M,  'else if (s_axi_bvalid && s_axi_bready)', 'else if (s_axi_bvalid)', $GM)
 ,@('mon_rvalid_drops_early',     $M,  'else if (s_axi_rvalid && s_axi_rready)', 'else if (s_axi_rvalid)', $GM)
 ,@('mon_aw_accepted_while_b',    $M,  'ready_en & ~aw_held & ~s_axi_bvalid', 'ready_en & ~aw_held', $GM)
 ,@('mon_ar_accepted_while_r',    $M,  'assign s_axi_arready = ready_en & ~s_axi_rvalid;', 'assign s_axi_arready = ready_en;', $GM)
 ,@('sensor_overflow_never_set',  $RS, 'overflow <= 1''b1;', 'overflow <= 1''b0;', $GM)
 ,@('overflow_missing_in_flags',  $M,  '|scan_ovf, any_zero, changed', '1''b0, any_zero, changed', $GM)
 ,@('overflow_no_fault_bit',      $M,  'if (any_zero || |scan_ovf) fault <= 1''b1;', 'if (any_zero) fault <= 1''b1;', $GM)
)

$rtl = 'sync_fifo.v','register_bank.v','trojan_ctrl.v','trojan_toggle_bank.v','trojan_bram_hammer.v',
       'axi4_lite_slave.v','ro_cell.v','ro_sensor.v','ro_scan_ctrl.v','monitor_axi_slave.v'
$lines = @("Gap fault injection run $(Get-Date -Format 'yyyy-MM-dd HH:mm')")
$caught = 0; $total = 0
foreach ($f in $faults) {
  $name,$file,$old,$new,$top = $f
  $d = Join-Path $work $name; New-Item -ItemType Directory -Force $d | Out-Null
  $files = $rtl | Where-Object { Test-Path (Join-Path $root "rtl\$_") }
  $files | ForEach-Object { Copy-Item (Join-Path $root "rtl\$_") $d -Force }
  Copy-Item (Join-Path $root 'tb\tb_gaps.v') $d -Force
  $p = Join-Path $d $file; $t = [IO.File]::ReadAllText($p).Replace("`r`n","`n")
  $total++
  if (-not $t.Contains($old)) { $lines += "$name : PATTERN NOT FOUND"; continue }
  [IO.File]::WriteAllText($p, $t.Replace($old, $new))
  Push-Location $d
  & "$Vivado\xvlog.bat" @files 'tb_gaps.v' | Out-Null
  & "$Vivado\xelab.bat" $top -s s | Out-Null
  $o = & "$Vivado\xsim.bat" s -runall
  Pop-Location
  if ($o -match 'RESULT: SIMULATION FAILED') { $v = 'caught'; $caught++ }
  elseif ($o -match 'RESULT: ALL TESTS PASSED') { $v = 'MISSED' }
  else { $v = 'NO RESULT (compile or run error)' }
  $lines += "$name ($top) : $v"
}
$lines += "Caught $caught of $total"
$lines | Out-File $report -Encoding utf8
$lines
