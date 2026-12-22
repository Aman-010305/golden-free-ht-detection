# Loads the bitstream and the short demo firmware onto the PYNQ-Z2 and starts it.
# Run with:   D:\Xilinx_Vivado\2025.2\Vivado\bin\xsdb.bat scripts\run_demo.tcl [path\to\other.elf]
#
# Start python\detect_live.py --auto-start FIRST (it answers the "press any key" prompt),
# then run this script. Default ELF: vitis\ws\collect\build\collect_pilot.elf (PILOT_MODE 1:
# 60 s warm-up, then normal, T1, T2, T3, T4 forced on, 400 samples each, then "I,done").
# Boot jumper JP1 = JTAG, micro-USB in the PROG/UART port.
#
# The start sequence is the one that worked after the flaky start-ups of 2026-12-08:
# a mask_delay override, "rst -processor" and "stop" before "dow", forced memory access.
# If xsdb reports a DAP error (0x30000021 / 0xF0000021), unplug and replug the USB cable and retry.

set root [file normalize [file join [file dirname [info script]] ..]]
set bit  [file join $root bd_pynqz2_v2 ht.runs impl_1 system_wrapper.bit]
set init [file join $root bd_pynqz2_v2 ht.gen sources_1 bd system ip system_ps7_0 ps7_init.tcl]
if {[llength $argv] > 0} { set elf [file normalize [lindex $argv 0]] } \
else { set elf [file join $root vitis ws collect build collect_pilot.elf] }
foreach f [list $bit $init $elf] { if {![file exists $f]} { error "missing: $f" } }

connect
targets -set -filter {name =~ "APU*"}
rst -system
after 1000
targets -set -filter {name =~ "xc7z020*"}
fpga -file $bit
targets -set -filter {name =~ "APU*"}
source $init
proc mask_delay {addr val} {after 2}
ps7_init
ps7_post_config
targets -set -filter {name =~ "*Cortex-A9*#0"}
configparams force-mem-accesses 1
catch {rst -processor} e1; puts "rst-processor: $e1"
after 500
catch {stop} e2; puts "stop: $e2 state=[state]"
dow $elf
con
puts "ELF running: $elf"
disconnect
exit
