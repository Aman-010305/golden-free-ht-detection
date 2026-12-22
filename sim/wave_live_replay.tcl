# Waveform configuration for tb_live_replay (a live PYNQ-Z2 run shown in Vivado xsim).
# Opened automatically by python/live_to_sim.py --gui
set tb /tb_live_replay

create_wave_config live_board_run

add_wave_divider "LIVE BOARD: what was commanded"
add_wave -name board_sample -radix unsigned        $tb/board_sample_no
add_wave -name commanded -radix ascii              $tb/board_commanded_text
add_wave -name board_cmd_mask -radix bin           $tb/board_cmd_mask
add_wave_divider "LIVE BOARD: monitor verdict"
add_wave -name TROJAN_DETECTED                     $tb/board_trojan_detected
add_wave -name which_trojan -radix ascii           $tb/board_detected_text
add_wave -name found_mask_T4T3T2T1 -radix bin      $tb/board_found
add_wave -name alarm_3of5                          $tb/board_alarm_3of5
add_wave -name alarm_slow_3of20                    $tb/board_alarm_slow
add_wave -name raw_anomaly                         $tb/board_raw_anomaly
add_wave -name fifo_data_alarm_T4                  $tb/board_fifo_alarm
add_wave_divider "GMM MODEL OUTPUT (score x10, alarm when below threshold)"
set w [add_wave -name GMM_score_x10 -radix dec     $tb/gmm_score_view_x10]
catch {set_property DISPLAY_STYLE analog $w}
catch {set_property DISPLAY_HEIGHT 110 $w}
set w2 [add_wave -name GMM_threshold_x10 -radix dec $tb/gmm_threshold_x10]
add_wave -name GMM_below_threshold                $tb/gmm_below_threshold
add_wave -name gmm_score_raw_x10 -radix dec       $tb/board_gmm_score_x10
add_wave_divider "LIVE BOARD: hardware Trojan status bits"
add_wave -name board_armed -radix bin              $tb/board_armed
add_wave -name board_payload_on -radix bin         $tb/board_payload
add_wave_divider "SIMULATED RTL (same commands)"
add_wave -name sim_armed -radix bin                $tb/sim_armed
add_wave -name sim_payload_on -radix bin           $tb/sim_payload_on
add_wave -name sim_T1_state -radix unsigned        $tb/sim_t1_state
add_wave -name sim_T2_state -radix unsigned        $tb/sim_t2_state
add_wave -name sim_T3_state -radix unsigned        $tb/sim_t3_state
add_wave -name sim_T4_state -radix unsigned        $tb/sim_t4_state
add_wave -name armed_match_sim_vs_board            $tb/board_armed_match

run all


