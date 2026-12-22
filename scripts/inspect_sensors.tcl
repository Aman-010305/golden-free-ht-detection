# Post-route inspection of the implemented netlist. Called by build_system.tcl
# with $rep set; needs an open routed design.
set f [open [file join $rep sensor_inspection.txt] w]
puts $f "Part [get_property PART [current_design]]. Post-route inspection (no hardware measurement)."
puts $f "sensor | LUT stages | LOC/BEL of the stages | loop routing ps | est. period ns | est. MHz"
for {set s 0} {$s < 8} {incr s} {
    set base [get_cells -hier -regexp ".*g_s\\\[$s\\\]\\.u_sensor"]
    set stages [list [get_cells "$base/u_ro/u_nand"]]
    for {set i 1} {$i < 7} {incr i} { lappend stages [get_cells "$base/u_ro/g_inv\[$i\].u_inv"] }
    set sites {}
    set route 0
    set n 0
    set found 0
    foreach c $stages {
        if {[llength $c] != 1} continue
        incr found
        lappend sites "[get_property LOC $c]/[lindex [split [get_property BEL $c] .] end]"
        # route delay from this stage's output to the next stage's input
        set next [lindex $stages [expr {($n + 1) % 7}]]
        set o [get_pins -of_objects $c -filter {DIRECTION == OUT}]
        set net [get_nets -of_objects $o]
        set in_pin [expr {($n + 1) % 7 == 0 ? "I1" : "I0"}]
        set d [get_net_delays -of_objects $net -to [get_pins -of_objects $next -filter "REF_PIN_NAME == $in_pin"]]
        set route [expr {$route + [get_property SLOW_MAX $d]}]
        incr n
    }
    # a full period is two trips round the loop; 124 ps = LUT6 delay, speed -1
    set period [expr {2.0 * ($route + 7 * 124) / 1000.0}]
    puts $f "$s | $found | [join $sites { }] | $route | [format %.2f $period] | [format %.0f [expr {1000.0 / $period}]]"
}
puts $f "The frequency is a rough static estimate, not a measurement."
puts $f ""
puts $f "Toggle bank flip-flops : [llength [get_cells -hier -quiet -filter {NAME =~ *g_trojan.u_t*_bank/*ring_reg* && REF_NAME =~ FD*}]]"
puts $f "T3 hammer RAMB36       : [llength [get_cells -hier -quiet -filter {NAME =~ *u_t3_hammer/* && REF_NAME =~ RAMB36*}]]"
puts $f "Latches                : [llength [get_cells -hier -quiet -filter {REF_NAME =~ LD*}]]"
puts $f "Setup WNS ns           : [get_property SLACK [get_timing_paths -max_paths 1 -setup]]"
puts $f "Hold  WHS ns           : [get_property SLACK [get_timing_paths -max_paths 1 -hold]]"
puts $f "Unrouted nets          : [llength [get_nets -hier -quiet -filter {ROUTE_STATUS == UNROUTED}]]"
set pb [get_pblocks -quiet pb_payload]
if {[llength $pb] > 0} {
    puts $f "Payload pblock         : [get_property GRID_RANGES $pb], [llength [get_cells -quiet -of_objects $pb]] cells assigned"
}
close $f
