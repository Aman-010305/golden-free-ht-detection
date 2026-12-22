set out C:/RVCE/AXI4_Lite_Slave_RTL_Design_and_Simulation/reports/vivado_gui_20261209
set fh [open $out/bd_verification.txt w]
puts $fh "== project =="
puts $fh "part: [get_property PART [current_project]]  board: [get_property BOARD_PART [current_project]]"
foreach r {synth_1 impl_1} { puts $fh "$r: [get_property STATUS [get_runs $r]]  progress [get_property PROGRESS [get_runs $r]]  stats.elapsed [get_property STATS.ELAPSED [get_runs $r]]" }
puts $fh "\n== block design cells =="
foreach c [get_bd_cells] { puts $fh "[get_property NAME $c]  [get_property VLNV $c]" }
puts $fh "\n== address map =="
foreach s [get_bd_addr_segs -of_objects [get_bd_addr_spaces]] { puts $fh "[get_property PATH $s]  off=[get_property OFFSET $s]  range=[get_property RANGE $s]" }
puts $fh "\n== interface nets =="
foreach n [get_bd_intf_nets] { puts $fh "$n : [get_bd_intf_pins -of_objects $n]" }
puts $fh "\n== key nets =="
foreach n [get_bd_nets] { puts $fh "$n : [get_bd_pins -of_objects $n]" }
puts $fh "\n== ps7 UART/clock config =="
foreach p {CONFIG.PCW_UART0_PERIPHERAL_ENABLE CONFIG.PCW_UART0_UART0_IO CONFIG.PCW_UART0_BAUD_RATE CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ CONFIG.PCW_USE_M_AXI_GP0 CONFIG.PCW_EN_CLK0_PORT} { catch { puts $fh "$p = [get_property $p [get_bd_cells ps7]]" } }
puts $fh "\n== validate =="
if {[catch {validate_bd_design} m]} { puts $fh "validate: FAIL $m" } else { puts $fh "validate: OK" }
close $fh
write_bd_layout -format png -force $out/block_design.png
write_bd_layout -format pdf -force $out/block_design.pdf
puts "bd verification written"
