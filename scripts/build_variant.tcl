# Builds a variant of the existing project in a SIBLING folder (the original project is not touched).
#   vivado -mode batch -source scripts/build_variant.tcl -tclargs <name> <pos A|B|C> <trojan_include 1|0>
# Example: build_variant.tcl posB B 1   -> bd_pynqz2_v2_posB/ht.xpr, bitstream in its impl_1
set name [lindex $argv 0]
set pos  [lindex $argv 1]
set inc  [lindex $argv 2]
set root [file normalize [file join [file dirname [info script]] ..]]
set src  [file join $root bd_pynqz2_v2]
set dst  [file join $root bd_pynqz2_v2_$name]
if {[file exists $dst]} { error "$dst already exists (refusing to overwrite)" }
set ::env(HT_TROJAN_POS) $pos
file copy $src $dst
open_project [file join $dst ht.xpr]
if {$inc == 0} {
    open_bd_design [get_files system.bd]
    set c [get_bd_cells ht_detect]
    set_property CONFIG.TROJAN_INCLUDE 0 $c
    validate_bd_design
    save_bd_design
    close_bd_design [current_bd_design]
    generate_target all [get_files system.bd]
}
reset_run synth_1
launch_runs impl_1 -to_step write_bitstream -jobs 6
wait_on_run impl_1
puts "STATUS $name synth: [get_property STATUS [get_runs synth_1]]"
puts "STATUS $name impl: [get_property STATUS [get_runs impl_1]]"
exit
