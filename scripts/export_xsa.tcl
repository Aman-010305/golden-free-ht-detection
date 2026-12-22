# Exports the hardware platform (.xsa, with bitstream) of the PYNQ-Z2 build for Vitis.
#
#   vivado -mode batch -source scripts/export_xsa.tcl [-tclargs <output.xsa>]
#
# It opens the ROUTED CHECKPOINT of bd_pynqz2_v2 (read-only) and writes a new
# file. It does not open or modify the Vivado project or the block design.
# Default output: vitis/ht_pynqz2_v2.xsa
#
# STATUS: see docs/Data_Collection_Guide.md for whether this has been run.

set root [file normalize [file join [file dirname [info script]] ..]]
set impl [file join $root bd_pynqz2_v2 ht.runs impl_1]
set dcp  [file join $impl system_wrapper_routed.dcp]
set bit  [file join $impl system_wrapper.bit]
if {[llength $argv] > 0} { set out [file normalize [lindex $argv 0]] } \
else { set out [file join $root vitis ht_pynqz2_v2.xsa] }

foreach f [list $dcp $bit] { if {![file exists $f]} { error "missing: $f" } }
file mkdir [file dirname $out]

open_checkpoint $dcp
write_hw_platform -fixed -force -include_bit -file $out
close_design
puts "wrote $out"
