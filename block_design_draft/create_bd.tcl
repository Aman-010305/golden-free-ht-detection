# Approved block design (1 December 2026). Creates a NEW project:
#   Zynq PS7 - AXI Interconnect - ht_detect_ip, plus Processor System Reset.
#   vivado -mode batch -source block_design_draft/create_bd.tcl -tclargs <ipdir> <outdir> ?part? ?synth|impl|none? ?board?
# Tested with Vivado 2025.2 only. NO BOARD PRESET is applied: DDR, MIO (UART)
# and PS input clock must be set for your board before using it.
set ipdir  [file normalize [lindex $argv 0]]
set outdir [file normalize [lindex $argv 1]]
set part  [expr {[llength $argv] > 2 ? [lindex $argv 2] : "xc7z020clg400-1"}]
set synth [expr {[llength $argv] > 3 ? [lindex $argv 3] : ""}]
set board [expr {[llength $argv] > 4 ? [lindex $argv 4] : ""}]   ;# e.g. pynq-z2 (files in board_files/)
set suffix [expr {[llength $argv] > 5 ? [lindex $argv 5] : ""}]  ;# appended to the report folder name

set root [file normalize [file join [file dirname [info script]] ..]]
create_project -force ht $outdir -part $part
if {$board ne ""} {
    set_property board_part_repo_paths [list [file join $root board_files]] [current_project]
    set bp [get_board_parts -quiet -filter "NAME =~ *:${board}:*"]
    if {[llength $bp] != 1} { error "board definition for $board not found ($bp)" }
    set_property board_part $bp [current_project]
    puts "BOARD_PART=$bp"
}
set_property ip_repo_paths $ipdir [current_project]
update_ip_catalog

# -all: some IP (axi_interconnect in 2025.2) is hidden from the default list
proc vlnv {name} {
    set d [lindex [lsort -dictionary [get_ipdefs -all -filter "NAME == $name"]] end]
    if {$d eq ""} { error "IP $name not found" }
    return $d
}

create_bd_design system
set ps  [create_bd_cell -type ip -vlnv [vlnv processing_system7] ps7]
set preset [expr {$board ne "" ? 1 : 0}]
apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 \
    -config [list make_external "FIXED_IO, DDR" apply_board_preset $preset] $ps
set_property -dict [list CONFIG.PCW_USE_M_AXI_GP0 {1} \
    CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ {100}] $ps
if {$board eq ""} {
    # no board definition: generic placeholder, not usable on hardware
    set_property -dict [list CONFIG.PCW_UART1_PERIPHERAL_ENABLE {1} \
        CONFIG.PCW_UART1_UART1_IO {MIO 48 .. 49}] $ps
}
foreach k {PCW_CRYSTAL_PERIPHERAL_FREQMHZ PCW_ACT_FPGA0_PERIPHERAL_FREQMHZ PCW_ACT_APU_PERIPHERAL_FREQMHZ
           PCW_UART0_PERIPHERAL_ENABLE PCW_UART0_UART0_IO PCW_UART1_PERIPHERAL_ENABLE
           PCW_UIPARAM_DDR_PARTNO PCW_UIPARAM_DDR_BUS_WIDTH} {
    puts "PS $k=[get_property CONFIG.$k $ps]"
}

set ic  [create_bd_cell -type ip -vlnv [vlnv axi_interconnect] axi_ic]
set_property -dict [list CONFIG.NUM_SI {1} CONFIG.NUM_MI {2}] $ic
set rst [create_bd_cell -type ip -vlnv [vlnv proc_sys_reset] proc_reset]
set ht  [create_bd_cell -type ip -vlnv [vlnv ht_detect_ip] ht_detect]
set_property -dict [list CONFIG.TROJAN_INCLUDE {1} CONFIG.TROJAN_FORCE_EN {1} \
    CONFIG.T3_NUM_BRAM {32}] $ht

connect_bd_net [get_bd_pins ps7/FCLK_CLK0] [get_bd_pins ps7/M_AXI_GP0_ACLK] \
    [get_bd_pins axi_ic/ACLK] [get_bd_pins axi_ic/S00_ACLK] [get_bd_pins axi_ic/M00_ACLK] \
    [get_bd_pins axi_ic/M01_ACLK] [get_bd_pins proc_reset/slowest_sync_clk] [get_bd_pins ht_detect/aclk]
connect_bd_net [get_bd_pins ps7/FCLK_RESET0_N] [get_bd_pins proc_reset/ext_reset_in]
connect_bd_net [get_bd_pins proc_reset/interconnect_aresetn] [get_bd_pins axi_ic/ARESETN]
connect_bd_net [get_bd_pins proc_reset/peripheral_aresetn] [get_bd_pins axi_ic/S00_ARESETN] \
    [get_bd_pins axi_ic/M00_ARESETN] [get_bd_pins axi_ic/M01_ARESETN] [get_bd_pins ht_detect/aresetn]
connect_bd_intf_net [get_bd_intf_pins ps7/M_AXI_GP0] [get_bd_intf_pins axi_ic/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins axi_ic/M00_AXI] [get_bd_intf_pins ht_detect/s00_axi]
connect_bd_intf_net [get_bd_intf_pins axi_ic/M01_AXI] [get_bd_intf_pins ht_detect/s01_axi]

set space [get_bd_addr_spaces ps7/Data]
create_bd_addr_seg -range 4K -offset 0x43C00000 $space [get_bd_addr_segs -of_objects [get_bd_intf_pins ht_detect/s00_axi]] SEG_controller
create_bd_addr_seg -range 4K -offset 0x43C10000 $space [get_bd_addr_segs -of_objects [get_bd_intf_pins ht_detect/s01_axi]] SEG_monitor

validate_bd_design
save_bd_design
foreach s [get_bd_addr_segs -of_objects $space] {
    puts "ADDRESS [get_property NAME $s] offset=[get_property OFFSET $s] range=[get_property RANGE $s]"
}
puts "BD_VALIDATED"

if {$synth eq "synth"} {
    set bd [get_files system.bd]
    set_property synth_checkpoint_mode None $bd
    generate_target all $bd
    add_files -norecurse [make_wrapper -files $bd -top]
    set_property top system_wrapper [current_fileset]
    update_compile_order -fileset sources_1
    synth_design -top system_wrapper -part $part
    puts "SYNTH LUT=[llength [get_cells -hier -filter {REF_NAME =~ LUT*}]] FF=[llength [get_cells -hier -filter {REF_NAME =~ FD*}]] RAMB36=[llength [get_cells -hier -filter {REF_NAME =~ RAMB36*}]]"
    puts "SENSOR_CELLS=[llength [get_cells -hier -regexp {.*g_s\[[0-7]\]\.u_sensor}]]"
}

if {$synth eq "impl"} {
    set bd [get_files system.bd]
    set_property synth_checkpoint_mode None $bd
    generate_target all $bd
    add_files -norecurse [make_wrapper -files $bd -top]
    set_property top system_wrapper [current_fileset]
    update_compile_order -fileset sources_1

    # sensor constraints: Tcl (loops), implementation only, after the IP clocks
    add_files -fileset constrs_1 -norecurse [file join $root constraints ro_sensors.tcl]
    set cons [get_files -of_objects [get_filesets constrs_1] ro_sensors.tcl]
    set_property used_in_synthesis false $cons
    set_property processing_order LATE $cons

    launch_runs synth_1 -jobs 6
    wait_on_run synth_1
    if {[get_property PROGRESS [get_runs synth_1]] ne "100%"} { error "synthesis failed" }
    launch_runs impl_1 -to_step write_bitstream -jobs 6
    wait_on_run impl_1
    if {[get_property PROGRESS [get_runs impl_1]] ne "100%"} { error "implementation failed" }
    open_run impl_1

    set rep [file join $root reports "[expr {$board ne "" ? "block_design_[string map {- {}} $board]" : "block_design"}]$suffix"]
    file mkdir $rep
    report_utilization    -file [file join $rep utilization.rpt]
    report_timing_summary -file [file join $rep timing_summary.rpt]
    report_cdc -details   -file [file join $rep cdc.rpt]
    report_drc            -file [file join $rep drc.rpt]
    report_methodology    -file [file join $rep methodology.rpt]
    report_clock_interaction -file [file join $rep clock_interaction.rpt]
    source [file join $root scripts inspect_sensors.tcl]
    open_bd_design $bd
    if {[catch {write_bd_layout -force -format svg [file join $rep block_design.svg]} msg]} {
        puts "NOTE no diagram export in batch mode: $msg"
    }
    puts "BUILD_COMPLETE bit=[glob -nocomplain [file join $outdir ht.runs impl_1 *.bit]]"
}
