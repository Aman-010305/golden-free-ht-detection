# Waveform configuration for tb_sync_fifo.
# Use after Run Behavioral Simulation:  source <path>/sim/wave_fifo.tcl
set tb /tb_sync_fifo

create_wave_config fifo_demo

add_wave -name STEP    -radix ascii    $tb/u_sb/phase
add_wave_divider "Clock and Reset"
add_wave -name clk                     $tb/clk
add_wave -name rst_n                   $tb/rst_n
add_wave_divider "Write Interface"
add_wave -name wr_en                   $tb/wr_en
add_wave -name wr_data -radix hex      $tb/wr_data
add_wave_divider "Read Interface"
add_wave -name rd_en                   $tb/rd_en
add_wave -name rd_data -radix hex      $tb/rd_data
add_wave_divider "FIFO Status"
add_wave -name level   -radix unsigned $tb/level
add_wave -name empty                   $tb/empty
add_wave -name full                    $tb/full

restart
run all
