[01:31:13] === PRE-CHECK ===
[01:31:13]   SELF_MADE_INDEX exists: True
[01:31:13]   scipy: True
[01:31:13]   seed: 43  variants: ['baseline', 'fade_trimmed']
[01:31:13]   vocal_hr_threshold: 0.85
[01:31:13]   downgrade rules: single_phrase_blend->phrase_fade | bass_swap->filter_fade
[01:31:13] === STEP 1: bundle ===
[01:31:48]   ok_df: 60
[01:31:48] === STEP 2: anchor + route ===
[01:31:48]   [chill] McEvoy - Wicked Game.mp3  tempo=112.3
[01:32:20]   7 transitions, mode=smooth
[01:32:20] === STEP 3: policies ===
[01:32:20] === STEP 4: dwell analysis ===
[01:32:20]   bridge: 6  pass: 6  too_short: 0
[01:32:20] === STEP 5: save shared CSVs ===
[01:32:20] === STEP 6: render ===
[01:32:20] 
  --- variant: baseline (trim_fade=False) ---
[01:32:21]   [vocal_risk] step 1 A=McEvoy - Wicked Game: hr=0.892 > 0.85 => single_phrase_blend -> phrase_fade
[01:32:24]   [precue] step 1 A=McEvoy - Wicke: duck -1.5dB / 0.5s  eff_pre=6.0s
[01:32:28]   [precue] step 4 A=Mantus - Insel: duck -1.5dB / 0.5s  eff_pre=6.0s
[01:32:29]   [precue] step 5 A=rubchanskii - : duck -1.5dB / 0.5s  eff_pre=6.0s
[01:32:31]   [precue] step 6 A=Tommee Profitt: duck -1.5dB / 0.5s  eff_pre=6.0s
[01:32:33]   [precue] step 7 A=Atilla - В сам: duck -1.5dB / 0.5s  eff_pre=6.0s
[01:32:35]   WAV: 44.4 MB, ~264s  body: 6
[01:32:35]   trim applied: 0/7  precue: 5/7
[01:32:35]   step 1 [phrase_fade     ] eff_pre=6.0s  [duck -1.5dB]
[01:32:35]   step 2 [phrase_fade     ] eff_pre=1.0s
[01:32:35]   step 3 [filter_fade     ] eff_pre=1.0s
[01:32:35]   step 4 [filter_fade     ] eff_pre=6.0s  [duck -1.5dB]
[01:32:35]   step 5 [phrase_fade     ] eff_pre=6.0s  [duck -1.5dB]
[01:32:35]   step 6 [phrase_fade     ] eff_pre=6.0s  [duck -1.5dB]
[01:32:35]   step 7 [phrase_fade     ] eff_pre=6.0s  [duck -1.5dB]
[01:32:35] 
  --- variant: fade_trimmed (trim_fade=True) ---
[01:32:35]   [vocal_risk] step 1 A=McEvoy - Wicked Game: hr=0.892 > 0.85 => single_phrase_blend -> phrase_fade
[01:32:36]   [precue] step 1 A=McEvoy - Wicke: duck -1.5dB / 0.5s  eff_pre=6.0s
[01:32:36]   [fade_trim] step 2 A=Ma Ria - MORE.mp3: fade 5.0s -> 4.0s  eff_pre=1.0s
[01:32:39]   [precue] step 4 A=Mantus - Insel: duck -1.5dB / 0.5s  eff_pre=6.0s
[01:32:40]   [precue] step 5 A=rubchanskii - : duck -1.5dB / 0.5s  eff_pre=6.0s
[01:32:42]   [precue] step 6 A=Tommee Profitt: duck -1.5dB / 0.5s  eff_pre=6.0s
[01:32:44]   [precue] step 7 A=Atilla - В сам: duck -1.5dB / 0.5s  eff_pre=6.0s
[01:32:46]   WAV: 44.4 MB, ~264s  body: 6
[01:32:46]   trim applied: 1/7  precue: 5/7
[01:32:46]   step 1 [phrase_fade     ] eff_pre=6.0s  [duck -1.5dB]
[01:32:46]   step 2 [phrase_fade     ] eff_pre=1.0s  [TRIMMED 5.0->4.0s]
[01:32:46]   step 3 [filter_fade     ] eff_pre=1.0s
[01:32:46]   step 4 [filter_fade     ] eff_pre=6.0s  [duck -1.5dB]
[01:32:46]   step 5 [phrase_fade     ] eff_pre=6.0s  [duck -1.5dB]
[01:32:46]   step 6 [phrase_fade     ] eff_pre=6.0s  [duck -1.5dB]
[01:32:46]   step 7 [phrase_fade     ] eff_pre=6.0s  [duck -1.5dB]
[01:32:46] 
=== STEP 6b: comparison table ===
[01:32:46]   saved: selfmade_transition_v6_12_fade_trim_comparison.csv
[01:32:46] 
  step  A_title              eff_pre B eff_pre T  fade B  fade T  trim  precue B  precue T
[01:32:46]   ----- -------------------- --------- --------- ------- ------- ----- --------- ---------
[01:32:46]   1     McEvoy - Wicked Game       6.0       6.0     7.0     7.0    no       YES       YES
[01:32:46]   2     Ma Ria - MORE.mp3          1.0       1.0     5.0     4.0   YES        no        no
[01:32:46]   3     PHARAOH - Без ключа.       1.0       1.0     3.0     3.0    no        no        no
[01:32:46]   4     Mantus - Insel.mp3         6.0       6.0     4.0     4.0    no       YES       YES
[01:32:46]   5     rubchanskii - When Y       6.0       6.0     6.0     6.0    no       YES       YES
[01:32:46]   6     Tommee Profitt - In        6.0       6.0     5.0     5.0    no       YES       YES
[01:32:46]   7     Atilla - В самолете.       6.0       6.0     5.0     5.0    no       YES       YES
[01:32:46] === STEP 7: report ===