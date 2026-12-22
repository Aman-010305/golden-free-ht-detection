# Tool ESTIMATE of the extra dynamic power of each payload at full intensity,
# on the routed design, by forcing switching activity. Not a measurement, and
# it says nothing about how strongly a ring oscillator would react.
#   vivado -mode batch -source scripts/power_estimate.tcl -tclargs <routed.dcp>
set root [file normalize [file join [file dirname [info script]] ..]]
set rep  [file join $root reports implementation]
open_checkpoint [lindex $argv 0]

proc nets_of {cells pinfilter} {
    return [get_nets -quiet -of_objects [get_pins -of_objects $cells -filter $pinfilter]]
}
set ff1 [get_cells -hier -filter {NAME =~ *u_t1_bank/*ring_reg* && REF_NAME =~ FD*}]
set ff2 [get_cells -hier -filter {NAME =~ *u_t2_bank/*ring_reg* && REF_NAME =~ FD*}]
set br  [get_cells -hier -filter {NAME =~ *u_t3_hammer/* && REF_NAME =~ RAMB36*}]
set q1 [nets_of $ff1 {REF_PIN_NAME == Q}]
set q2 [nets_of $ff2 {REF_PIN_NAME == Q}]
set ce1 [nets_of $ff1 {REF_PIN_NAME == CE}]
set ce2 [nets_of $ff2 {REF_PIN_NAME == CE}]
set ben [nets_of $br {REF_PIN_NAME =~ EN* || REF_PIN_NAME =~ WEA*}]
set bio [nets_of $br {REF_PIN_NAME =~ DO* || REF_PIN_NAME =~ DIA* || REF_PIN_NAME =~ ADDR*}]
set ben [filter $ben {TYPE != GROUND && TYPE != POWER}]
set bio [filter $bio {TYPE != GROUND && TYPE != POWER}]

proc activity {q ce on} {
    set_switching_activity -static_probability [expr {$on ? 1 : 0}] -toggle_rate 0 $ce
    set_switching_activity -static_probability 0.5 -toggle_rate [expr {$on ? 100 : 0}] $q
}
proc dyn {} {
    set txt [report_power -return_string]
    if {![regexp {Dynamic \(W\)\s+\|\s+([0-9.]+)} $txt -> d]} { error "no power value" }
    return $d
}

set out [open [file join $rep power_by_condition.txt] w]
puts $out "report_power estimate on the routed design, 100 MHz. NOT a measurement."
puts $out "condition | total on-chip dynamic W | increase over all-off mW"
set base ""
foreach {name a b c} {all_off 0 0 0   T1_full 1 0 0   T2_bit_is_1 0 1 0   T3_full 0 0 1   T1_T2_T3 1 1 1} {
    activity $q1 $ce1 $a
    activity $q2 $ce2 $b
    set_switching_activity -static_probability [expr {$c ? 1 : 0}] -toggle_rate 0 $ben
    set_switching_activity -static_probability 0.5 -toggle_rate [expr {$c ? 50 : 0}] $bio
    set d [dyn]
    if {$base eq ""} { set base $d }
    puts $out "$name | $d | [format %.0f [expr {($d - $base) * 1000}]]"
}
puts $out "T4 | not estimated: it adds no switching beyond one XOR gate."
close $out
