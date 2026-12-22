# Dumps the placed sites of every group of interest from a routed checkpoint (read-only).
#   vivado -mode batch -source scripts/dump_placement.tcl -tclargs <routed.dcp> <out.csv>
open_checkpoint [lindex $argv 0]
set f [open [lindex $argv 1] w]
puts $f "group,site,rpm_x,rpm_y"
proc dump {f group cells} {
  array set seen {}
  foreach c $cells {
    set s [get_property SITE $c]
    if {$s eq "" || [info exists seen($s)]} continue
    set seen($s) 1
    set st [get_sites -quiet $s]
    if {$st eq ""} continue
    puts $f "$group,$s,[get_property RPM_X $st],[get_property RPM_Y $st]"
  }
}
dump $f T1_bank [get_cells -hier -quiet -filter {NAME =~ *g_trojan.u_t1_bank/* && IS_PRIMITIVE == 1}]
dump $f T2_bank [get_cells -hier -quiet -filter {NAME =~ *g_trojan.u_t2_bank/* && IS_PRIMITIVE == 1}]
dump $f T3_hammer [get_cells -hier -quiet -filter {NAME =~ *g_trojan.u_t3_hammer/* && IS_PRIMITIVE == 1}]
dump $f TROJAN_CTRL [get_cells -hier -quiet -filter {NAME =~ *g_trojan.u_ctrl/* && IS_PRIMITIVE == 1}]
dump $f FIFO [get_cells -hier -quiet -filter {NAME =~ *u_fifo/* && IS_PRIMITIVE == 1}]
dump $f MONITOR [get_cells -hier -quiet -filter {NAME =~ *u_monitor/* && IS_PRIMITIVE == 1 && NAME !~ *g_s*}]
for {set s 0} {$s < 8} {incr s} { dump $f SENSOR$s [get_cells -hier -quiet -regexp ".*g_s\\\[$s\\\]\\.u_sensor/.*"] }
close $f
exit
