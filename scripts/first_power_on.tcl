# First power-on check for the PYNQ-Z2 build. No processor program is needed.
# Run with:   <Vivado>\bin\xsdb.bat scripts\first_power_on.tcl
#
# It initialises the processing system, loads the bitstream, reads the ID
# registers and takes a few sensor scans. The Trojans are NOT armed.
#
# STATUS: written from the generated files; never run on a board.
# Before running: boot jumper JP1 = JTAG, micro-USB connected, board on.

set root [file normalize [file join [file dirname [info script]] ..]]
set bit  [file join $root bd_pynqz2_v2 ht.runs impl_1 system_wrapper.bit]
set init [file join $root bd_pynqz2_v2 ht.gen sources_1 bd system ip system_ps7_0 ps7_init.tcl]
foreach f [list $bit $init] { if {![file exists $f]} { error "missing: $f" } }

connect
targets -set -filter {name =~ "APU*"}
rst -system
after 1000
targets -set -filter {name =~ "xc7z020*"}
fpga -file $bit
targets -set -filter {name =~ "APU*"}
source $init
ps7_init
ps7_post_config
targets -set -filter {name =~ "*Cortex-A9*#0"}

set CTRL 0x43C00000
set MON  0x43C10000
proc rd {a} { return [format 0x%08X [lindex [mrd -force -value $a] 0]] }
proc wr {a v} { mwr -force $a $v }

set fail 0
proc expect {what got want} {
    global fail
    if {$got != $want} { incr fail; puts "FAIL  $what: $got, expected $want" } \
    else { puts "PASS  $what: $got" }
}

expect "monitor ID"             [rd $MON]                  0x4D4F4E02
expect "sensor count"           [rd [expr {$MON + 0x18}]]  8
expect "controller STATUS"      [rd [expr {$CTRL + 0x04}]] 0x4
expect "Trojan logic idle"      [format 0x%08X [expr {[rd [expr {$MON + 0x40}]] & 0x00FFFFFF}]] 0

# FIFO: push two bytes, read them back
wr [expr {$CTRL + 0x08}] 0xA5
wr [expr {$CTRL + 0x08}] 0x3C
expect "FIFO level"             [rd [expr {$CTRL + 0x10}]] 2
expect "FIFO first byte"        [rd [expr {$CTRL + 0x0C}]] 0xA5
expect "FIFO second byte"       [rd [expr {$CTRL + 0x0C}]] 0x3C

puts ""
puts "Sensor scans (window 2^16). A count of 0 means that oscillator did not run."
wr [expr {$MON + 0x0C}] 16
for {set n 1} {$n <= 5} {incr n} {
    wr [expr {$MON + 0x08}] 0x26
    wr [expr {$MON + 0x04}] 0x1
    set t 0
    while {([rd [expr {$MON + 0x08}]] & 0x2) == 0} {
        after 20
        if {[incr t] > 100} { error "no sample: the monitor did not finish a scan" }
    }
    set line "scan $n:"
    for {set i 0} {$i < 8} {incr i} {
        set c [expr {[rd [expr {$MON + 0x20 + 4 * $i}]] + 0}]
        if {$c == 0} { incr fail }
        # count = oscillator periods / 2 in a window of 655.36 us
        append line [format "  ro%d=%d (%.1f MHz)" $i $c [expr {$c * 2.0 / 655.36}]]
    }
    puts $line
}

puts ""
if {$fail == 0} { puts "RESULT: basic checks passed" } else { puts "RESULT: $fail check(s) failed" }
disconnect
