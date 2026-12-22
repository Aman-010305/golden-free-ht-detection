set out C:/RVCE/AXI4_Lite_Slave_RTL_Design_and_Simulation/reports/vivado_gui_20261209
write_bd_layout -format svg -force $out/block_design.svg
write_bd_layout -format pdf -force $out/block_design.pdf
report_utilization -hierarchical -hierarchical_depth 4 -file $out/utilization_hierarchical.rpt
report_drc -file $out/drc.rpt
report_timing_summary -delay_type min_max -max_paths 10 -file $out/timing_summary_gui.rpt
report_clock_networks -file $out/clock_networks.rpt
report_cdc -details -file $out/cdc_details.rpt
report_methodology -file $out/methodology_gui.rpt
report_timing -delay_type min -max_paths 10 -sort_by slack -nworst 1 -file $out/hold_worst10.rpt
report_timing -delay_type max -max_paths 5 -file $out/setup_worst5.rpt
report_property [current_design] -file $out/design_props.txt
puts "gui reports done"
