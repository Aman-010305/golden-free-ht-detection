# Waveform configuration for tb_axi4_lite_slave.
# Use after Run Behavioral Simulation:  source <path>/sim/wave_axi.tcl
set tb /tb_axi4_lite_slave

create_wave_config axi_demo

add_wave -name STEP    -radix ascii $tb/u_chk/phase
add_wave_divider "Clock and Reset"
add_wave -name ACLK                 $tb/aclk
add_wave -name ARESETn              $tb/aresetn
add_wave_divider "Write Address Channel"
add_wave -name AWADDR  -radix hex   $tb/awaddr
add_wave -name AWVALID              $tb/awvalid
add_wave -name AWREADY              $tb/awready
add_wave_divider "Write Data Channel"
add_wave -name WDATA   -radix hex   $tb/wdata
add_wave -name WSTRB   -radix bin   $tb/wstrb
add_wave -name WVALID               $tb/wvalid
add_wave -name WREADY               $tb/wready
add_wave_divider "Write Response Channel"
add_wave -name BRESP   -radix bin   $tb/bresp
add_wave -name BVALID               $tb/bvalid
add_wave -name BREADY               $tb/bready
add_wave_divider "Read Address Channel"
add_wave -name ARADDR  -radix hex   $tb/araddr
add_wave -name ARVALID              $tb/arvalid
add_wave -name ARREADY              $tb/arready
add_wave_divider "Read Data Channel"
add_wave -name RDATA   -radix hex   $tb/rdata
add_wave -name RRESP   -radix bin   $tb/rresp
add_wave -name RVALID               $tb/rvalid
add_wave -name RREADY               $tb/rready

restart
run all
