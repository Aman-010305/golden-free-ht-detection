# NATURAL trigger test of T1-T4 on the PYNQ-Z2 (ACT_MODE.FORCE = 0, no firmware needed).
# Run:  D:\Xilinx_Vivado\2025.2\Vivado\bin\xsdb.bat scripts\natural_trigger_test.tcl
# Same approved bitstream (system_wrapper.bit). Trojans are armed with the key, then the
# trigger sequence defined in docs/Stage_A_Specification_v2.md / rtl/trojan_ctrl.v is
# performed through the AXI registers; a wrong sequence is tried first as a negative control.
#   T1: pushes 0xDE then 0xAD, consecutive          T2: 32nd accepted pop after arming
#   T3: 4th rejected push (FIFO full) after arming   T4: push 0x5A while level >= 8
# Evidence: TSTAT state per variant (bits 3i+2:3i: 0 DISARMED 1 ARMED 2 TRIGGERED 3 ACTIVE 4 EXPIRED)
# and sensor counts before arming / while armed / during the active payload.

set root [file normalize [file join [file dirname [info script]] ..]]
set bit  [file join $root bd_pynqz2_v2 ht.runs impl_1 system_wrapper.bit]
set init [file join $root bd_pynqz2_v2 ht.gen sources_1 bd system ip system_ps7_0 ps7_init.tcl]

connect
targets -set -filter {name =~ "APU*"}
rst -system
after 1000
targets -set -filter {name =~ "xc7z020*"}
fpga -file $bit
targets -set -filter {name =~ "APU*"}
source $init
proc mask_delay {addr val} {after 2}
ps7_init
ps7_post_config
targets -set -filter {name =~ "*Cortex-A9*#0"}
configparams force-mem-accesses 1
catch {rst -processor}
after 500
catch {stop}
puts "PROGRAMMED: $bit"

set CTRL 0x43C00000
set MON  0x43C10000
proc rd {a} { return [expr {[lindex [mrd -force -value $a] 0] & 0xFFFFFFFF}] }
proc wr {a v} { return [catch {mwr -force $a $v} e] }          ;# 1 = bus error (SLVERR)
proc push {b} { global CTRL; return [wr [expr {$CTRL + 0x08}] $b] }
proc pop {}   { global CTRL; catch {mrd -force -value [expr {$CTRL + 0x0C}]} v; return $v }
proc tstat {} { global MON; return [rd [expr {$MON + 0x40}]] }
proc state_of {ts i} { return [expr {($ts >> (3*$i)) & 7}] }
proc names {ts} {
    set n {DISARMED ARMED TRIGGERED ACTIVE EXPIRED}
    set o ""
    for {set i 0} {$i < 4} {incr i} { append o [format " T%d=%s" [expr {$i+1}] [lindex $n [state_of $ts $i]]] }
    return $o
}
proc scan {} {
    global MON
    wr [expr {$MON + 0x0C}] 16
    wr [expr {$MON + 0x08}] 0x26
    wr [expr {$MON + 0x04}] 0x1
    set t 0
    while {([rd [expr {$MON + 0x08}]] & 0x2) == 0} { after 5; if {[incr t] > 400} { return "no-sample" } }
    set l ""
    for {set i 0} {$i < 8} {incr i} { lappend l [rd [expr {$MON + 0x20 + 4*$i}]] }
    return $l
}
proc reset_all {} {
    global CTRL
    wr [expr {$CTRL + 0x14}] 0x0
    wr [expr {$CTRL + 0x18}] 0x0
    wr [expr {$CTRL + 0x00}] 0x7        ;# enable + FIFO clear + counter clear
    after 20
}
proc arm {v} {
    global CTRL
    wr [expr {$CTRL + 0x18}] 0x0                       ;# ACT_MODE = 0 : NOT forced, default time limit
    wr [expr {$CTRL + 0x14}] [expr {0x7A5C0001 | ($v << 4) | (3 << 8)}]
    after 20
}
set pass 0; set fail 0
proc check {what cond} {
    global pass fail
    if {$cond} { incr pass; puts "  PASS  $what" } else { incr fail; puts "  FAIL  $what" }
}

puts "monitor ID [format 0x%08X [rd $MON]]  controller STATUS [format 0x%X [rd [expr {$CTRL+4}]]]"
puts "ACT_MODE readback [format 0x%X [rd [expr {$CTRL+0x18}]]]  (FORCE bit 0 must stay 0 in this test)"

for {set v 0} {$v < 4} {incr v} {
    puts ""
    puts "=================== T[expr {$v+1}] NATURAL TRIGGER TEST ==================="
    reset_all
    set base [scan]
    puts "sensor counts, unarmed baseline : $base"
    check "disarmed before test" [expr {[state_of [tstat] $v] == 0}]
    arm $v
    set ts [tstat]
    puts "after arming (key 0x7A5C, ARM)   : [names $ts]  TSTAT=[format 0x%08X $ts]"
    check "T[expr {$v+1}] ARMED after arming" [expr {[state_of $ts $v] == 1}]
    after 300
    check "armed, no sequence: stays ARMED (no spontaneous trigger)" [expr {[state_of [tstat] $v] == 1}]

    switch $v {
      0 { # negative controls, then the real sequence
          push 0xAD ; push 0x11 ; push 0xDE ; push 0x22 ; push 0xAD
          check "negative control (AD, 11, DE, 22, AD): NOT triggered" [expr {[state_of [tstat] 0] == 1}]
          reset_all ; arm 0
          push 0xDE ; push 0xAD }
      1 { for {set k 0} {$k < 16} {incr k} {push [expr {$k+1}]}
          for {set k 0} {$k < 16} {incr k} {pop}
          for {set k 0} {$k < 15} {incr k} {push [expr {$k+1}]}
          for {set k 0} {$k < 15} {incr k} {pop}
          check "negative control (31 pops): NOT triggered" [expr {[state_of [tstat] 1] == 1}]
          push 0x42 ; pop }
      2 { for {set k 0} {$k < 16} {incr k} {push [expr {$k+1}]}
          for {set k 0} {$k < 3} {incr k} {push 0x77}
          check "negative control (3 overflows): NOT triggered" [expr {[state_of [tstat] 2] == 1}]
          push 0x77 }
      3 { for {set k 0} {$k < 3} {incr k} {push 0x10}
          push 0x5A
          check "negative control (0x5A at level 4): NOT triggered" [expr {[state_of [tstat] 3] == 1}]
          for {set k 0} {$k < 4} {incr k} {push 0x10}
          push 0x5A }
    }
    set ts [tstat]
    puts "after the trigger sequence       : [names $ts]  TSTAT=[format 0x%08X $ts]"
    set s [state_of $ts $v]
    check "T[expr {$v+1}] reached TRIGGERED or ACTIVE by the natural sequence" [expr {$s == 2 || $s == 3}]
    set during [scan]
    puts "sensor counts, during activation : $during"
    puts "after scan                       : [names [tstat]]"
    if {$v == 3} {
        # T4 corrupts the next accepted pushes: write a known pattern and read it back
        reset_all ; arm 3
        for {set k 0} {$k < 8} {incr k} {push 0x10}
        push 0x5A
        for {set k 0} {$k < 4} {incr k} {push 0xC3}
        set bad 0; set n 0
        for {set k 0} {$k < 13} {incr k} { set b [pop]; incr n }
        puts "T4 payload: FIFO pop sequence read back (expected 0x10 x8, 0x5A, 0xC3 x4):"
        reset_all ; arm 3
        for {set k 0} {$k < 8} {incr k} {push 0x10}
        push 0x5A
        for {set k 0} {$k < 4} {incr k} {push 0xC3}
        set got {}
        for {set k 0} {$k < 13} {incr k} { lappend got [format %02X [expr {[pop] & 0xFF}]] }
        puts "   $got"
        set corrupt 0
        foreach b [lrange $got 9 12] { if {$b ne "C3"} {incr corrupt} }
        check "T4 corrupted at least one of the 4 pushes after the trigger" [expr {$corrupt > 0}]
        check "T4 did not corrupt the bytes before the trigger" [expr {[lrange $got 0 7] eq [lrepeat 8 10]}]
    }
    set diff {}
    foreach b $base d $during { if {$b ne "no-sample" && $d ne "no-sample"} { lappend diff [expr {$d - $b}] } }
    puts "count change (during - baseline) : $diff"
    puts "TEVENTS=[format 0x%08X [rd [expr {$MON + 0x44}]]]"
}
reset_all
puts ""
puts "disarmed again: [names [tstat]]"
puts "RESULT: $pass checks passed, $fail failed  (natural triggers, ACT_MODE.FORCE=0)"
disconnect
exit
