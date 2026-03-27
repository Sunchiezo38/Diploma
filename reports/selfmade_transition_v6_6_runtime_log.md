[23:31:55] === PRE-CHECK ===
[23:31:55]   SELF_MADE_INDEX: E:\Диплом\data\registry\self_made_inspect_v1\index_selfmade.csv  exists=True
[23:31:55]   scipy available: True
[23:31:55]   variant: precue_subtle  —  precue_subtle — short_dwell_fix v6.6
[23:31:55]   fix: too_short_bridge -> post_roll=MIN_POST_ROLL=2.0s, pre_roll=MIN_PRE_ROLL=1.0s
[23:31:55] === STEP 1: bundle ===
[23:31:55]   ok_df: 60  datasets: {'self_made': 60}
[23:31:55] === STEP 2: anchor ===
[23:31:55]   [chill] 7Б - Молодые ветра.mp3  tempo=107.7
[23:31:55] === STEP 3: route ===
[23:32:26]   7 transitions, mode=smooth
[23:32:26]   exit_t:  [69.2, 80.6, 55.8, 44.3, 77.3, 67.9, 49.0]
[23:32:26]   entry_t: [15.7, 45.8, 42.2, 24.8, 44.3, 40.7, 40.1]
[23:32:26] === STEP 4: policies ===
[23:32:26] === STEP 5: dwell analysis (v6.6 fix) ===
[23:32:26]   bridge: 6  pass: 5  unavoidable: 1  too_short: 1
[23:32:26]     [too_short] Lee Tonya - Тебе.mp3  raw_dwell=2.04s  post_roll=2.0s  pre_next=1.0s
[23:32:26] === STEP 6: save shared CSVs ===
[23:32:26] === STEP 7: render ===
[23:32:26]   precue_subtle: precue_subtle — short_dwell_fix v6.6
[23:32:29]   [precue] step 1 A=7Б - Молодые вет: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=1.130
[23:32:31]   [precue] step 2 A=slowme - empty.m: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=1.047
[23:32:31]   [no-body] step 3 B=Lee Tonya - Тебе.mp3: diff=-5.3s
[23:32:31]   [cursor-clamp] step 4 A=Lee Tonya - Тебе.mp3: eff_pre=0.0s [phrase_fade]
[23:32:34]   [precue] step 5 A=Meimuna - Voyage: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=1.011
[23:32:35]   [precue] step 6 A=KXLLSWXTCH - WAS: duck -1.5dB / 0.5s  eff_pre=6.0s  score2=0.974
[23:32:37]   WAV: 41.0 MB, ~244s  body: 5
[23:32:37]   [phrase_fade           ] step 1 7Б - Молодые в -> slowme - empty  fade=5.0s  score2=1.130  eff_pre=6.0s  [duck -1.5dB]
[23:32:37]   [filter_fade           ] step 2 slowme - empty -> M4ND4RIN BE4TS  fade=4.0s  score2=1.047  eff_pre=6.0s  [duck -1.5dB]
[23:32:37]   [phrase_fade           ] step 3 M4ND4RIN BE4TS -> Lee Tonya - Те  fade=5.0s  score2=1.105  eff_pre=1.0s
[23:32:37]   [phrase_fade           ] step 4 Lee Tonya - Те -> Meimuna - Voya  fade=5.0s  score2=1.065  eff_pre=0.0s
[23:32:37]   [filter_fade           ] step 5 Meimuna - Voya -> KXLLSWXTCH - W  fade=4.0s  score2=1.011  eff_pre=6.0s  [duck -1.5dB]
[23:32:37]   [bass_swap             ] step 6 KXLLSWXTCH - W -> alt-J - Intro.  fade=5.0s  score2=0.974  eff_pre=6.0s  [duck -1.5dB]
[23:32:37]   [single_phrase_blend   ] step 7 alt-J - Intro. -> JJ - My Life.m  fade=8.5s  score2=1.286  eff_pre=1.0s
[23:32:37]   precue applied on 4/7 steps
[23:32:37] === STEP 8: report ===