# Builds the whole system in a NEW project (your project is not touched):
# Zynq PS + SmartConnect + controller + monitor, then synthesis, placement,
# routing, reports and bitstream.
#   vivado -mode batch -source scripts/build_system.tcl -tclargs ?part? ?outdir?
#
# IMPORTANT: no ZedBoard board preset is applied here. Before running software
# on a board, apply the preset of YOUR board to the processing system (DDR and
# MIO settings), otherwise the processor side is not configured correctly.

set root [file normalize [file join [file dirname [info script]] ..]]
set part [expr {[llength $argv] > 0 ? [lindex $argv 0] : "xc7z020clg400-1"}]
set out  [expr {[llength $argv] > 1 ? [lindex $argv 1] : [file join $root build_system]}]
set rep  [file join $root reports implementation]
file mkdir $out
file mkdir $rep

create_project -force ht_system $out -part $part
foreach f {sync_fifo register_bank trojan_ctrl trojan_toggle_bank trojan_bram_hammer
           axi4_lite_slave ro_cell ro_sensor ro_scan_ctrl monitor_axi_slave} {
    add_files -norecurse [file join $root rtl $f.v]
}
update_compile_order -fileset sources_1

create_bd_design system
set ps [create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7:5.5 ps7]
apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 \
    -config {make_external "FIXED_IO, DDR" apply_board_preset "0"} $ps
set_property -dict [list CONFIG.PCW_USE_M_AXI_GP0 {1} \
    CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ {100} \
    CONFIG.PCW_UART1_PERIPHERAL_ENABLE {1} \
    CONFIG.PCW_UART1_UART1_IO {MIO 48 .. 49}] $ps

set sc  [create_bd_cell -type ip -vlnv xilinx.com:ip:smartconnect:1.0 smartconnect]
set_property -dict [list CONFIG.NUM_SI {1} CONFIG.NUM_MI {2}] $sc
set rst [create_bd_cell -type ip -vlnv xilinx.com:ip:proc_sys_reset:5.0 proc_reset]

set ctrl [create_bd_cell -type module -reference axi4_lite_slave ctrl]
set_property -dict [list CONFIG.ADDR_WIDTH {12} CONFIG.TROJAN_INCLUDE {1} \
    CONFIG.TROJAN_FORCE_EN {1} CONFIG.T3_NUM_BRAM {32}] $ctrl
set mon [create_bd_cell -type module -reference monitor_axi_slave monitor]

set clk [get_bd_pins ps7/FCLK_CLK0]
connect_bd_net $clk [get_bd_pins ps7/M_AXI_GP0_ACLK] [get_bd_pins smartconnect/aclk] \
    [get_bd_pins proc_reset/slowest_sync_clk] [get_bd_pins ctrl/s_axi_aclk] [get_bd_pins monitor/s_axi_aclk]
connect_bd_net [get_bd_pins ps7/FCLK_RESET0_N] [get_bd_pins proc_reset/ext_reset_in]
connect_bd_net [get_bd_pins proc_reset/peripheral_aresetn] [get_bd_pins smartconnect/aresetn] \
    [get_bd_pins ctrl/s_axi_aresetn] [get_bd_pins monitor/s_axi_aresetn]
connect_bd_intf_net [get_bd_intf_pins ps7/M_AXI_GP0] [get_bd_intf_pins smartconnect/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins smartconnect/M00_AXI] [get_bd_intf_pins ctrl/s_axi]
connect_bd_intf_net [get_bd_intf_pins smartconnect/M01_AXI] [get_bd_intf_pins monitor/s_axi]
connect_bd_net [get_bd_pins ctrl/trojan_status] [get_bd_pins monitor/trojan_status]

assign_bd_address
set s_ctrl [get_bd_addr_segs -of_objects [get_bd_addr_spaces ps7/Data] -filter {NAME =~ *ctrl*}]
set s_mon  [get_bd_addr_segs -of_objects [get_bd_addr_spaces ps7/Data] -filter {NAME =~ *monitor*}]
set_property range 4K $s_ctrl
set_property range 4K $s_mon
set_property offset 0x43C00000 $s_ctrl
set_property offset 0x43C10000 $s_mon
validate_bd_design
save_bd_design

set bd [get_files system.bd]
set_property synth_checkpoint_mode None $bd
generate_target all $bd
add_files -norecurse [make_wrapper -files $bd -top]
set_property top system_wrapper [current_fileset]
update_compile_order -fileset sources_1

launch_runs synth_1 -jobs 6
wait_on_run synth_1
if {[get_property PROGRESS [get_runs synth_1]] ne "100%"} { error "synthesis failed" }
open_run synth_1

source [file join $root constraints ro_sensors.tcl]
opt_design
place_design
route_design

report_utilization       -file [file join $rep utilization.rpt]
report_utilization -hierarchical -file [file join $rep utilization_hierarchical.rpt]
report_timing_summary    -file [file join $rep timing_summary.rpt]
report_cdc -details      -file [file join $rep cdc.rpt]
report_clock_interaction -file [file join $rep clock_interaction.rpt]
report_drc               -file [file join $rep drc.rpt]
report_power             -file [file join $rep power_vectorless.rpt]

# ---- inspection of the implemented netlist -------------------------------
source [file join $root scripts inspect_sensors.tcl]

write_checkpoint -force [file join $out system_routed.dcp]
write_bitstream  -force [file join $out system.bit]
puts "BUILD_COMPLETE"
