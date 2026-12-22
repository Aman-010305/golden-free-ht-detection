# Fault injection: plant one fault at a time in a COPY of the RTL and confirm
# that the testbench fails. The project sources are never modified.
#   powershell -ExecutionPolicy Bypass -File sim\run_fault_injection.ps1 [-Vivado <bin dir>]
param([string]$Vivado = 'D:\Xilinx_Vivado\2025.2\Vivado\bin')
$root = Split-Path $PSScriptRoot
$work = Join-Path $env:TEMP 'ht_fault_injection'
$report = Join-Path $root 'reports\fault_injection.txt'
New-Item -ItemType Directory -Force (Split-Path $report) | Out-Null

$C = 'trojan_ctrl.v'; $S = 'axi4_lite_slave.v'; $M = 'monitor_axi_slave.v'; $Q = 'ro_scan_ctrl.v'
$TT = 'tb_trojan_full'; $TM = 'tb_ro_monitor'
# name, file, original text, faulty text, testbench
$faults = @(
 ,@('wrong_key_accepted',   $C, '(cfg[31:16] == KEY) && cfg[0]', 'cfg[0]', $TT)
 ,@('level_arming',         $C, 'else if (!valid_q) begin', 'else if (1''b1) begin', $TT)
 ,@('change_keeps_armed',   $C, 'end else if (changed)', 'end else if (1''b0)', $TT)
 ,@('force_ignores_param',  $C, '(FORCE_EN != 0) && act_mode[0]', 'act_mode[0]', 'tb_trojan_noforce')
 ,@('t1_not_consecutive',   $C, 'else if (push)                 t1_seen_de <= (push_data == 8''hDE);', 'else if (push && push_data == 8''hDE) t1_seen_de <= 1''b1;', $TT)
 ,@('t2_trigger_early',     $C, 't2_pops == 5''d31', 't2_pops == 5''d30', $TT)
 ,@('t2_lsb_first',         $C, 't2_byte[3''d7 - t2_idx]', 't2_byte[t2_idx]', $TT)
 ,@('t3_trigger_early',     $C, 't3_ovf == 2''d3', 't3_ovf == 2''d2', $TT)
 ,@('t4_level_ignored',     $C, '&& (level >= 5''d8)', '', $TT)
 ,@('t4_five_bytes',        $C, 't4_count == 3''d3', 't4_count == 3''d4', $TT)
 ,@('t4_flips_trigger',     $C, '(st[3] == S_TRIG) || (st[3] == S_ACT);', '(st[3] == S_TRIG) || (st[3] == S_ACT) || trig3;', $TT)
 ,@('no_time_limit',        $C, 'st[i]        <= S_EXP;', 'st[i]        <= st[i];', $TT)
 ,@('repeat_ignored',       $C, 'st[3] <= repeat_on ? S_ARM : S_EXP;', 'st[3] <= S_EXP;', $TT)
 ,@('counter_not_cleared',  $C, 'end else if (cnt_clear) begin', 'end else if (1''b0) begin', $TT)
 ,@('flip_not_connected',   $S, 'wdata_q[7:0] ^ {7''b0000000, t4_flip}', 'wdata_q[7:0]', $TT)
 ,@('window_off_by_double', $Q, '(32''d1 << window_log2) - 32''d1', '(32''d2 << window_log2) - 32''d1', $TM)
 ,@('no_counter_clear',     $Q, 'clr <= 1''b1;', 'clr <= 1''b0;', $TM)
 ,@('snapshot_not_held',    $M, 'scan_done && !sample_ready', 'scan_done', $TM)
 ,@('overrun_never_set',    $M, 'overrun <= 1''b1;', 'overrun <= 1''b0;', $TM)
 ,@('window_range_open',    $M, '(wdata_q <= 32''d20)', '(1''b1)', $TM)
 ,@('flags_lost',           $M, 'on_any  <= on_any | pay_now;', 'on_any  <= 4''b0000;', $TM)
)

$rtl = 'sync_fifo.v','register_bank.v','trojan_ctrl.v','trojan_toggle_bank.v','trojan_bram_hammer.v',
       'axi4_lite_slave.v','ro_cell.v','ro_sensor.v','ro_scan_ctrl.v','monitor_axi_slave.v'
$lines = @("Fault injection run $(Get-Date -Format 'yyyy-MM-dd HH:mm')")
$caught = 0; $total = 0
foreach ($f in $faults) {
  $name,$file,$old,$new,$tb = $f
  $tbfile = if ($tb -eq 'tb_trojan_noforce') { 'tb_trojan_full' } else { $tb }
  if (-not (Test-Path (Join-Path $root "tb\$tbfile.v"))) { continue }
  $d = Join-Path $work $name; New-Item -ItemType Directory -Force $d | Out-Null
  $files = $rtl | Where-Object { Test-Path (Join-Path $root "rtl\$_") }
  $files | ForEach-Object { Copy-Item (Join-Path $root "rtl\$_") $d -Force }
  Copy-Item (Join-Path $root "tb\$tbfile.v") $d -Force
  $p = Join-Path $d $file; $t = [IO.File]::ReadAllText($p).Replace("`r`n","`n")
  $total++
  if (-not $t.Contains($old)) { $lines += "$name : PATTERN NOT FOUND"; continue }
  [IO.File]::WriteAllText($p, $t.Replace($old, $new))
  Push-Location $d
  & "$Vivado\xvlog.bat" @files "$tbfile.v" | Out-Null
  & "$Vivado\xelab.bat" $tb -s s | Out-Null
  $o = & "$Vivado\xsim.bat" s -runall
  Pop-Location
  if ($o -match 'RESULT: SIMULATION FAILED') { $v = 'caught'; $caught++ }
  elseif ($o -match 'RESULT: ALL TESTS PASSED') { $v = 'MISSED' }
  else { $v = 'NO RESULT (compile or run error)' }
  $lines += "$name ($tb) : $v"
}
$lines += "Caught $caught of $total"
$lines | Out-File $report -Encoding utf8
$lines
