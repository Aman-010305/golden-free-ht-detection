# gen_schematics.tcl - export RTL (elaborated) and synthesized schematics of the
# ht_detect_ip top module as PDF, in the same style as Vivado's schematic viewer.
# Needs the GUI (show_schematic / write_schematic), so run:
#   D:\Xilinx_Vivado\2025.2\Vivado\bin\vivado.bat -mode gui -source scripts/gen_schematics.tcl
# Output: reports/schematics/*.pdf
set root [file normalize [file dirname [info script]]/..]
set src  $root/ip_repo_v2/ht_detect_ip/src
set out  $root/reports/schematics
file mkdir $out
set part xc7z020clg400-1
set gens {TROJAN_INCLUDE=1 TROJAN_FORCE_EN=0 T3_NUM_BRAM=32}

proc export {name cells file} {
    if {[llength $cells] == 0} { puts "SCHEM_SKIP: $name (no cells)"; return }
    show_schematic -name $name $cells
    write_schematic -force -format pdf -orientation landscape -scope all -name $name $file
    puts "SCHEM_OK: $file ([llength $cells] cells)"
}

read_verilog [glob $src/*.v]

# ---- 1. RTL (elaborated) schematics
synth_design -rtl -top ht_detect_ip -part $part -generic $gens -name rtl_1
puts "HIER_RTL: [get_cells -hier -filter {IS_PRIMITIVE == 0}]"
export RTL_ht_detect_top      [get_cells]                                                  $out/01a_rtl_schematic_ht_detect_top.pdf
export RTL_controller_blocks  [get_cells -filter {IS_PRIMITIVE == 0} u_controller/*]       $out/01b_rtl_schematic_controller_blocks.pdf
export RTL_controller_full    [get_cells u_controller/*]                                   $out/01c_rtl_schematic_controller_full.pdf
export RTL_monitor_blocks     [get_cells -filter {IS_PRIMITIVE == 0} u_monitor/*]          $out/01d_rtl_schematic_monitor_blocks.pdf
export RTL_monitor_full       [get_cells u_monitor/*]                                      $out/01e_rtl_schematic_monitor_full.pdf
export RTL_ro_scan            [get_cells u_monitor/u_scan/*]                               $out/01f_rtl_schematic_ro_scan_ctrl.pdf
close_design

# ---- 2. synthesized netlist schematics (same parameters as the Trojan bitstream)
synth_design -top ht_detect_ip -part $part -generic $gens -flatten_hierarchy rebuilt -name synth_1
puts "HIER_SYN: [get_cells -hier -filter {IS_PRIMITIVE == 0}]"
export SYNTH_ht_detect_top     [get_cells]                                                 $out/02a_synth_schematic_ht_detect_top.pdf
export SYNTH_controller_blocks [get_cells -filter {IS_PRIMITIVE == 0} u_controller/*]      $out/02b_synth_schematic_controller_blocks.pdf
export SYNTH_monitor_blocks    [get_cells -filter {IS_PRIMITIVE == 0} u_monitor/*]         $out/02c_synth_schematic_monitor_blocks.pdf
export SYNTH_ro_cell           [get_cells -hier -filter {REF_NAME =~ ro_cell*}]            $out/02d_synth_schematic_ro_cells.pdf
set roc [lindex [get_cells -hier -filter {REF_NAME =~ ro_cell*}] 0]
if {$roc ne ""} { export SYNTH_one_ro_cell [get_cells $roc/*] $out/02e_synth_schematic_one_ro_cell.pdf }
close_design
puts "SCHEM_DONE"
exit
