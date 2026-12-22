# Waveform configuration for tb_trojan_all (all four Trojans, natural trigger sequences).
# Use after Run Behavioral Simulation:  source <path>/sim/wave_trojan_all.tcl
set tb /tb_trojan_all

create_wave_config trojan_all

add_wave_divider "Clock and Reset"
add_wave -name aclk                      $tb/aclk
add_wave -name aresetn                   $tb/aresetn
add_wave_divider "Register access (AXI4-Lite)"
add_wave -name awaddr  -radix hex        $tb/awaddr
add_wave -name wdata   -radix hex        $tb/wdata
add_wave -name wvalid                    $tb/wvalid
add_wave -name araddr  -radix hex        $tb/araddr
add_wave -name rdata   -radix hex        $tb/rdata
add_wave -name rvalid                    $tb/rvalid
add_wave_divider "Trojan state (0 off, 1 armed, 2 triggered, 3 active, 4 expired)"
add_wave -name T1_state -radix unsigned  $tb/t1_state
add_wave -name T2_state -radix unsigned  $tb/t2_state
add_wave -name T3_state -radix unsigned  $tb/t3_state
add_wave -name T4_state -radix unsigned  $tb/t4_state
add_wave_divider "Payload active (T4..T1)"
add_wave -name payload_on -radix bin     $tb/payload_on
add_wave -name armed -radix bin          $tb/armed

restart
run all
