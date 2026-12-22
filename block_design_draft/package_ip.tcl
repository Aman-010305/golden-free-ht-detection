# DRAFT. Packages ht_detect_ip as a custom IP in <ipdir>. Sources are copied
# into the IP folder; the project's own files are not changed.
#   vivado -mode batch -source block_design_draft/package_ip.tcl -tclargs <ipdir> ?part?
# Tested with Vivado 2025.2 only.
set here [file normalize [file dirname [info script]]]
set root [file normalize [file join $here ..]]
set ipdir [file normalize [lindex $argv 0]]
set part [expr {[llength $argv] > 1 ? [lindex $argv 1] : "xc7z020clg400-1"}]

file mkdir $ipdir
create_project -force pkg [file join $ipdir _work] -part $part
foreach f {sync_fifo register_bank trojan_ctrl trojan_toggle_bank trojan_bram_hammer
           axi4_lite_slave ro_cell ro_sensor ro_scan_ctrl monitor_axi_slave} {
    add_files -norecurse [file join $root rtl $f.v]
}
add_files -norecurse [file join $here ht_detect_ip.v]
set_property top ht_detect_ip [current_fileset]
update_compile_order -fileset sources_1

set core_dir [file join $ipdir ht_detect_ip]
ipx::package_project -root_dir $core_dir -vendor user.org -library user \
    -taxonomy /UserIP -import_files -force
set core [ipx::current_core]
set_property display_name {HT Detection Experiment IP} $core
set_property description {AXI4-Lite memory controller with research Trojans and RO sensors} $core
foreach bus {s00_axi s01_axi} {
    ipx::associate_bus_interfaces -busif $bus -clock aclk $core
}
ipx::create_xgui_files $core
ipx::update_checksums $core
ipx::save_core $core
set ifs {}
foreach i [ipx::get_bus_interfaces -of_objects $core] { lappend ifs [get_property name $i] }
puts "PACKAGED interfaces: $ifs"
close_project
