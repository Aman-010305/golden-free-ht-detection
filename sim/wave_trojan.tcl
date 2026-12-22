# Waveform configuration for tb_trojan.
# Use after Run Behavioral Simulation:  source <path>/sim/wave_trojan.tcl
set tb /tb_trojan

create_wave_config trojan_demo

add_wave_divider "Clock and Reset"
add_wave -name aclk                      $tb/aclk
add_wave -name aresetn                   $tb/aresetn
add_wave_divider "Register Write"
add_wave -name awaddr  -radix hex        $tb/awaddr
add_wave -name wdata   -radix hex        $tb/wdata
add_wave -name wvalid                    $tb/wvalid
add_wave -name bvalid                    $tb/bvalid
add_wave_divider "Trojan Status"
add_wave -name T1_state -radix unsigned  $tb/t1_state
add_wave -name T1_payload_on             $tb/t1_payload
add_wave -name T4_state -radix unsigned  $tb/t4_state
add_wave -name T4_payload_on             $tb/t4_payload
add_wave -name activations -radix unsigned $tb/activations
add_wave_divider "FIFO Read Back"
add_wave -name arvalid                   $tb/arvalid
add_wave -name rvalid                    $tb/rvalid
add_wave -name rdata   -radix hex        $tb/rdata

restart
run all
