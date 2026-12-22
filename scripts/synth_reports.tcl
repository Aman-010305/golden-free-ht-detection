# Out-of-context synthesis of the controller (several configurations) and of
# the monitor, with a utilization summary.
#   vivado -mode batch -source scripts/synth_reports.tcl -tclargs ?part? ?workdir?
set root [file normalize [file join [file dirname [info script]] ..]]
set part [expr {[llength $argv] > 0 ? [lindex $argv 0] : "xc7z020clg400-1"}]
set rep  [file join $root reports synthesis]
file mkdir $rep

set ctrl_src {sync_fifo register_bank trojan_ctrl trojan_toggle_bank trojan_bram_hammer axi4_lite_slave}
set mon_src  {ro_cell ro_sensor ro_scan_ctrl monitor_axi_slave}
set summary [open [file join $rep summary.txt] w]
puts $summary "Out-of-context synthesis, part $part, [version -short]"
puts $summary "config | LUT | FF | BRAM36 | latches | timing WNS at 10 ns (post-synthesis estimate)"

proc one {name top sources generics} {
    global root part rep summary
    create_project -in_memory -part $part
    foreach s $sources { read_verilog [file join $root rtl $s.v] }
    set args {}
    foreach g $generics { lappend args -generic $g }
    synth_design -top $top -part $part -mode out_of_context {*}$args
    create_clock -period 10.000 [get_ports s_axi_aclk]
    if {$top eq "monitor_axi_slave"} {
        # the oscillator and counter domains are asynchronous to the AXI clock
        set_false_path -through [get_cells -hier -filter {NAME =~ *u_sensor*}]
    }
    report_utilization -file [file join $rep ${name}_utilization.rpt]
    report_timing_summary -file [file join $rep ${name}_timing.rpt]
    set lut [llength [get_cells -hier -quiet -filter {REF_NAME =~ LUT*}]]
    set ff  [llength [get_cells -hier -quiet -filter {REF_NAME =~ FD*}]]
    set br  [llength [get_cells -hier -quiet -filter {REF_NAME =~ RAMB36*}]]
    set lat [llength [get_cells -hier -quiet -filter {REF_NAME =~ LD*}]]
    set u [report_utilization -return_string]
    regexp {Slice LUTs\*?\s+\|\s+(\d+)} $u -> lut
    regexp {Slice Registers\s+\|\s+(\d+)} $u -> ff
    set wns [get_property SLACK [get_timing_paths -max_paths 1 -setup]]
    puts $summary "$name | $lut | $ff | $br | $lat | $wns"
    flush $summary
    close_project
}

one ctrl_trojan_off axi4_lite_slave $ctrl_src {TROJAN_INCLUDE=0}
foreach n {4 8 16 32} {
    one ctrl_trojan_t3_$n axi4_lite_slave $ctrl_src [list TROJAN_INCLUDE=1 TROJAN_FORCE_EN=1 T3_NUM_BRAM=$n]
}
one monitor monitor_axi_slave $mon_src {}
close $summary
