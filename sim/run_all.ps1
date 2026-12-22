# Runs every testbench with the Vivado command-line simulator and writes logs,
# waveform databases and a pass/fail summary under reports/.
#   powershell -ExecutionPolicy Bypass -File sim\run_all.ps1 [-Vivado <bin dir>]
param([string]$Vivado = 'D:\Xilinx_Vivado\2025.2\Vivado\bin')
$root  = Split-Path $PSScriptRoot
$logs  = Join-Path $root 'reports\simulation'
$waves = Join-Path $logs 'waveforms'
$work  = Join-Path $env:TEMP 'ht_sim_run'
New-Item -ItemType Directory -Force $logs, $waves, $work | Out-Null

$base = 'sync_fifo','register_bank','axi4_lite_slave'
$ctrl = 'sync_fifo','register_bank','trojan_ctrl','trojan_toggle_bank','trojan_bram_hammer','axi4_lite_slave'
$mon  = 'ro_cell','ro_sensor','ro_scan_ctrl','monitor_axi_slave'

# name, top, testbench file, RTL list, include trojans by defparam
$runs = @(
 ,@('tb_sync_fifo',            'tb_sync_fifo',            'tb_sync_fifo',            $base, $false)
 ,@('tb_axi4_lite_slave',      'tb_axi4_lite_slave',      'tb_axi4_lite_slave',      $base, $false)
 ,@('tb_sync_fifo_full',       'tb_sync_fifo_full',       'tb_sync_fifo_full',       $base, $false)
 ,@('tb_axi4_lite_slave_full', 'tb_axi4_lite_slave_full', 'tb_axi4_lite_slave_full', $base, $false)
 ,@('axi_demo_trojan_built_in','tb_axi4_lite_slave',      'tb_axi4_lite_slave',      $ctrl, $true)
 ,@('axi_full_trojan_built_in','tb_axi4_lite_slave_full', 'tb_axi4_lite_slave_full', $ctrl, $true)
 ,@('tb_trojan',               'tb_trojan',               'tb_trojan',               $ctrl, $false)
 ,@('tb_trojan_full',          'tb_trojan_full',          'tb_trojan_full',          $ctrl, $false)
 ,@('tb_trojan_noforce',       'tb_trojan_noforce',       'tb_trojan_full',          $ctrl, $false)
 ,@('tb_trojan_off',           'tb_trojan_off',           'tb_trojan_full',          $ctrl, $false)
 ,@('tb_ro_monitor',           'tb_ro_monitor',           'tb_ro_monitor',           $mon,  $false)
 ,@('tb_system',               'tb_system',               'tb_system',               ($ctrl + $mon), $false)
)

$summary = @("Simulation run $(Get-Date -Format 'yyyy-MM-dd HH:mm') (Vivado xsim, behavioural)",
             'name | result | checks | errors | tool warnings')
foreach ($r in $runs) {
  $name,$top,$tb,$rtl,$force = $r
  $d = Join-Path $work $name
  New-Item -ItemType Directory -Force $d | Out-Null
  Push-Location $d
  $files = @($rtl | ForEach-Object { Join-Path $root "rtl\$_.v" }) + (Join-Path $root "tb\$tb.v")
  $tops = @($top)
  if ($force) {
    "``timescale 1ns/1ps`nmodule force_incl; defparam $top.dut.TROJAN_INCLUDE = 1; defparam $top.dut.TROJAN_FORCE_EN = 1; endmodule" |
      Out-File force_incl.v -Encoding ascii
    $files += Join-Path $d 'force_incl.v'
    $tops += 'force_incl'
  }
  "log_wave -r /$top`nrun all`nexit" | Out-File run.tcl -Encoding ascii
  $o  = @(& "$Vivado\xvlog.bat" @files)
  $o += & "$Vivado\xelab.bat" @tops -s s -debug typical
  $sim = & "$Vivado\xsim.bat" s -tclbatch run.tcl -wdb "$name.wdb"
  $o += $sim
  $o | Out-File (Join-Path $logs "$name.log") -Encoding utf8
  if (Test-Path "$name.wdb") { Copy-Item "$name.wdb" $waves -Force }
  Pop-Location
  $checks = ($sim | Select-String 'Checks(?: run)?\s*:\s*(\d+)' | Select-Object -Last 1)
  $errs   = ($sim | Select-String 'Errors\s*:\s*(\d+)' | Select-Object -Last 1)
  $c = if ($checks) { $checks.Matches[0].Groups[1].Value } else { '-' }
  $e = if ($errs)   { $errs.Matches[0].Groups[1].Value } else { '-' }
  $res = if ($sim -match 'RESULT: ALL TESTS PASSED' -and -not ($sim -match 'SIMULATION FAILED')) { 'PASS' } else { 'FAIL' }
  $warn = @($o | Select-String '^(CRITICAL )?WARNING').Count
  $summary += "$name | $res | $c | $e | $warn"
  Write-Host "$name | $res | $c | $e | $warn"
}
$summary | Out-File (Join-Path $logs 'summary.txt') -Encoding utf8
