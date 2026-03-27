[23:59:31] === PRE-CHECK ===
[23:59:31]   SELF_MADE_INDEX exists: True
[23:59:31]   scipy: True
[23:59:31]   anchor seed: 43  variants: ['baseline_expressive', 'precue_subtle']
[23:59:31] === STEP 1: bundle ===
[23:59:31]   ok_df: 60
[23:59:31] === STEP 2: anchor + route ===
[23:59:31]   [chill] McEvoy - Wicked Game.mp3  tempo=112.3
[00:00:02]   7 transitions, mode=smooth
[00:00:02]   exit_t:  [77.0, 54.0, 59.2, 74.4, 47.3, 75.3, 75.9]
[00:00:02]   entry_t: [36.0, 46.7, 47.8, 30.1, 36.9, 21.1, 36.3]
[00:00:02] === STEP 3: policies ===
[00:00:02] === STEP 4: dwell analysis ===
[00:00:02]   bridge: 6  pass: 6  unavoidable: 0  too_short: 0
[00:00:02] === STEP 5: save shared CSVs ===
[00:00:02] === STEP 6: render variants ===
[00:00:02]   -- variant: baseline_expressive  (no precue — control) --
[00:00:12]   WAV: 44.4 MB, ~264s  body: 6  precue: 0/7  continuity: PASS
[00:00:12]     step 1 [single_phrase_blend   ] eff_pre=6.0s  score2=1.200
[00:00:12]     step 2 [phrase_fade           ] eff_pre=1.0s  score2=1.036
[00:00:12]     step 3 [filter_fade           ] eff_pre=1.0s  score2=1.231
[00:00:12]     step 4 [filter_fade           ] eff_pre=6.0s  score2=0.912
[00:00:12]     step 5 [phrase_fade           ] eff_pre=6.0s  score2=1.093
[00:00:12]     step 6 [phrase_fade           ] eff_pre=6.0s  score2=1.212
[00:00:12]     step 7 [phrase_fade           ] eff_pre=6.0s  score2=0.949
[00:00:12]   -- variant: precue_subtle  (duck -1.5dB / 0.5s ramp) --
[00:00:13]   [precue_subtle] [precue] step 1 A=McEvoy - Wicke: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=1.200
[00:00:15]   [precue_subtle] [precue] step 4 A=Mantus - Insel: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=0.912
[00:00:16]   [precue_subtle] [precue] step 5 A=rubchanskii - : duck -1.5dB / 0.5s  eff_pre=6.0s  score2=1.093
[00:00:18]   [precue_subtle] [precue] step 6 A=Tommee Profitt: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=1.212
[00:00:20]   [precue_subtle] [precue] step 7 A=Atilla - В сам: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=0.949
[00:00:21]   WAV: 44.4 MB, ~264s  body: 6  precue: 5/7  continuity: PASS
[00:00:21]     step 1 [single_phrase_blend   ] eff_pre=6.0s  score2=1.200  [duck -1.5dB]
[00:00:21]     step 2 [phrase_fade           ] eff_pre=1.0s  score2=1.036
[00:00:21]     step 3 [filter_fade           ] eff_pre=1.0s  score2=1.231
[00:00:21]     step 4 [filter_fade           ] eff_pre=6.0s  score2=0.912  [duck -1.5dB]
[00:00:21]     step 5 [phrase_fade           ] eff_pre=6.0s  score2=1.093  [duck -1.5dB]
[00:00:21]     step 6 [phrase_fade           ] eff_pre=6.0s  score2=1.212  [duck -1.5dB]
[00:00:21]     step 7 [phrase_fade           ] eff_pre=6.0s  score2=0.949  [duck -1.5dB]
[00:00:21] === STEP 7: report ===