# ============================================================================
# vivado_synth.tcl -- out-of-context synthesis and implementation of the RTL
# ----------------------------------------------------------------------------
#   vivado -mode batch -source scripts/vivado_synth.tcl
#   vivado -mode batch -source scripts/vivado_synth.tcl -tclargs pdct8_core 8 0 3.9
#   vivado -mode batch -source scripts/vivado_synth.tcl -tclargs pdct8_2d 12 0 5.0
#   vivado -mode batch -source scripts/vivado_synth.tcl -tclargs pdct128_paper 8 0 5.3
# Arguments: top, W, MODE, clock period in ns.
#   top   pdct8_core | pdct8_2d (MODE 0: the paper's constants, 1: the fine ones)
#         pdct16_paper | pdct32_paper | pdct64_paper | pdct128_paper and the
#         *_fine variants (rtl/gen; the constant set is in the module, MODE unused)
# The defaults are the configuration of Table 3 of the paper: 8-point, WL = 8,
# 3.9 ns (256 MHz).  For the 32- to 128-point processors, the projected clocks
# (docs/projection.md) are 5.19, 5.26 and 5.32 ns at WL = 8.
# Part: Artix-7 XC7A25T (the device of the paper).
# Reports (utilisation, timing, power with the default switching activity) go
# to build/vivado_<top>_w<W>_m<MODE>/; their figures go into
# artifact/data/fpga_measured.json (template next to it).
# ============================================================================
set root   [file dirname [file dirname [file normalize [info script]]]]
set top    pdct8_core
set w      8
set mode   0
set period 3.9
if {[llength $argv] >= 1} { set top    [lindex $argv 0] }
if {[llength $argv] >= 2} { set w      [lindex $argv 1] }
if {[llength $argv] >= 3} { set mode   [lindex $argv 2] }
if {[llength $argv] >= 4} { set period [lindex $argv 3] }
set part xc7a25tcsg325-1
set out  $root/build/vivado_${top}_w${w}_m${mode}
file mkdir $out

read_verilog [glob $root/rtl/*.v]
if {[string match pdct8_* $top]} {
    synth_design -top $top -part $part -include_dirs $root/rtl -mode out_of_context \
        -generic W=$w -generic MODE=$mode
} else {
    read_verilog $root/rtl/gen/$top.v
    synth_design -top $top -part $part -include_dirs $root/rtl -mode out_of_context \
        -generic W=$w -generic B_IN=8 -generic F_IN=0
}
create_clock -name clk -period $period [get_ports clk]
opt_design
place_design
route_design
report_utilization    -file $out/utilization.rpt
report_timing_summary -file $out/timing.rpt
report_power          -file $out/power.rpt
puts "reports written to $out"
