SYNTHETIC DATA - assumed model, not FPGA measurements

Graphs (PNG, 200 dpi) and the tables behind them (CSV). Written by python/visualize_gmm_results.py.
graph1_gmm_timeline.png               score vs sample number, threshold, outcome markers
graph2_score_distributions.png        normal vs Trojan-active score distributions, threshold, overlap
graph3_sensor_heatmap_full/zoom.png   raw counts, raw minus normal median, processed feature B
graph4_performance_by_condition.png   precision / recall / F1 / counts per condition
graph4b_recall_by_intensity.png       recall by condition and intensity
graph5_sensor_comparison_raw.png      raw sensor counts, normal vs single Trojans
graph5b_sensor_comparison_featureB.png processed feature B, same comparison
metrics_*.csv, recall_by_condition_and_intensity.csv, sample_scores.csv, sensor_comparison_stats.csv, verification.txt

Ground truth = the 'label' column. T4 has no sensor effect in the synthetic model, so its samples count as missed.
Synthetic results describe the assumed model only. Nothing here locates a Trojan.
