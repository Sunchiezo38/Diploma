[00:24:19] === PRE-CHECK ===
[00:24:19]   SELF_MADE_INDEX exists: True
[00:24:19]   scipy: True
[00:24:19]   seed: 43  variant: precue_subtle
[00:24:19]   vocal_hr_threshold: 0.6
[00:24:19]   downgrade rules: single_phrase_blend->phrase_fade | bass_swap->filter_fade
[00:24:19] === STEP 1: bundle ===
[00:24:19]   ok_df: 60
[00:24:19] === STEP 2: anchor + route ===
[00:24:19]   [chill] McEvoy - Wicked Game.mp3  tempo=112.3
[00:24:51]   7 transitions, mode=smooth
[00:24:51] === STEP 3: policies ===
[00:24:51] === STEP 4: dwell analysis ===
[00:24:51]   bridge: 6  pass: 6  too_short: 0
[00:24:51] === STEP 5: save shared CSVs ===
[00:24:51] === STEP 6: render ===
[00:24:51]   [vocal_risk] step 1 A=McEvoy - Wicked Game: hr=0.892 > 0.6 => single_phrase_blend -> phrase_fade
[00:24:53]   [precue] step 1 A=McEvoy - Wicke: duck -1.5dB / 0.5s  eff_pre=6.0s
[00:24:56]   [precue] step 4 A=Mantus - Insel: duck -1.5dB / 0.5s  eff_pre=6.0s
[00:24:57]   [precue] step 5 A=rubchanskii - : duck -1.5dB / 0.5s  eff_pre=6.0s
[00:24:59]   [precue] step 6 A=Tommee Profitt: duck -1.5dB / 0.5s  eff_pre=6.0s
[00:25:01]   [precue] step 7 A=Atilla - В сам: duck -1.5dB / 0.5s  eff_pre=6.0s
[00:25:03]   WAV: 44.4 MB, ~264s  body: 6
[00:25:03]   vocal_downgrade: 1/7 steps
[00:25:03]   precue: 5/7 steps
[00:25:03]   step 1 [phrase_fade           ] eff_pre=6.0s  score2=1.200  hr=0.892  [DOWNGRADED single_phrase_blend->phrase_fade]  [duck -1.5dB]
[00:25:03]   step 2 [phrase_fade           ] eff_pre=1.0s  score2=1.036  hr=0.858
[00:25:03]   step 3 [filter_fade           ] eff_pre=1.0s  score2=1.231  hr=0.763
[00:25:03]   step 4 [filter_fade           ] eff_pre=6.0s  score2=0.912  hr=0.862  [duck -1.5dB]
[00:25:03]   step 5 [phrase_fade           ] eff_pre=6.0s  score2=1.093  hr=0.759  [duck -1.5dB]
[00:25:03]   step 6 [phrase_fade           ] eff_pre=6.0s  score2=1.212  hr=0.876  [duck -1.5dB]
[00:25:03]   step 7 [phrase_fade           ] eff_pre=6.0s  score2=0.949  hr=0.882  [duck -1.5dB]
[00:25:03] === STEP 7: report ===