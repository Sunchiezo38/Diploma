[00:52:37] === SELFMADE_TRANSITION_V6_10 ===
[00:52:37]   seed=43  thresholds=[0.75, 0.8, 0.85]
[00:52:37]   source: selfmade_transition_v6_9_precue_subtle_transition_diagnostics.csv
[00:52:37]   loaded 7 steps from v6.9 diagnostics
[00:52:37] 
--- Baseline v6.9 (threshold=0.60) ---
[00:52:37]   vocal_risk: 7/7  downgrade: 1/7
[00:52:37] 
--- Threshold 0.75 ---
[00:52:37]   vocal_risk: 7/7  downgrade: 1/7
[00:52:37]     step 1: single_phrase_blend -> phrase_fade  A=McEvoy - Wicked Game.mp3  hr=0.892
[00:52:37] 
--- Threshold 0.8 ---
[00:52:37]   vocal_risk: 5/7  downgrade: 1/7
[00:52:37]     step 1: single_phrase_blend -> phrase_fade  A=McEvoy - Wicked Game.mp3  hr=0.892
[00:52:37] 
--- Threshold 0.85 ---
[00:52:37]   vocal_risk: 5/7  downgrade: 1/7
[00:52:37]     step 1: single_phrase_blend -> phrase_fade  A=McEvoy - Wicked Game.mp3  hr=0.892
[00:52:37] 
  saved: selfmade_transition_v6_10_per_step_detail.csv
[00:52:37]   saved: selfmade_transition_v6_10_threshold_comparison.csv
[00:52:37]   saved: selfmade_transition_v6_10_hr_distribution.csv
[00:52:37]   report saved: selfmade_transition_v6_10_report.md
[00:52:37] 
============================================================
[00:52:37]   SELFMADE_TRANSITION_V6_10: РЕЗУЛЬТАТЫ
[00:52:37] ============================================================
[00:52:37]   threshold     vocal_risk  downgrade affected_styles          
[00:52:37]   ------------------------------------------------------------
[00:52:37]   v6.9 baseline         7/7        1/7   step1:single_phrase_blend->phrase_fade  все треки corpus vocal_risk
[00:52:37]   hr>0.75              7/7        1/7   step1:single_phrase_blend->phrase_fade  100% треков vocal_risk, 1 dg
[00:52:37]   hr>0.80              5/7        1/7   step1:single_phrase_blend->phrase_fade  71% треков vocal_risk, 1 dg
[00:52:37]   hr>0.85              5/7        1/7   step1:single_phrase_blend->phrase_fade  71% треков vocal_risk, 1 dg
[00:52:37] ============================================================
[00:52:37] 
  elapsed: 0.1s
[00:52:37] 
  Output files:
[00:52:37]     + E:\Диплом_Claude\outputs\tables\selfmade_transition_v6_10_threshold_comparison.csv
[00:52:37]     + E:\Диплом_Claude\outputs\tables\selfmade_transition_v6_10_per_step_detail.csv
[00:52:37]     + E:\Диплом_Claude\outputs\tables\selfmade_transition_v6_10_hr_distribution.csv
[00:52:37]     + E:\Диплом_Claude\reports\selfmade_transition_v6_10_report.md